"""
api.py — BETC IT Grader API v7.0  (Local ML + Google Gemini AI)
شغّل: python -m uvicorn api:app --reload
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import joblib, json, re, os, io, sys, httpx, asyncio

from docx import Document

# Add ai-model dir to path so local modules resolve
sys.path.insert(0, os.path.dirname(__file__))

from rubric_scorer  import RubricParser, SemanticRubricScorer
from feedback_engine import FeedbackEngine, criterion_feedback, pct_to_grade
from sklearn.feature_extraction.text import TfidfVectorizer
from feature_selector import FeatureSelector   # must match the module used during training

# ───────── CONFIG ─────────
MODEL_DIR       = os.path.join(os.path.dirname(__file__), 'model')
MAX_ESSAY_CHARS = 20000
MAX_FILE_MB     = 10

# Groq AI (OpenAI-compatible, LPU-accelerated — ~0.3s response)
GROQ_API_KEY  = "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"
GROQ_MODELS   = [
    "llama-3.1-8b-instant",   # 30,000 TPM free — only model used (70b has lower limits)
]
GROQ_BASE_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_ENABLED  = bool(GROQ_API_KEY)

# ───────── LOAD ARTIFACTS ─────────
models, score_ranges, few_shots = None, {}, {}
_semantic_scorer: Optional[SemanticRubricScorer] = None

def load_artifacts():
    global models, score_ranges, few_shots
    mp = os.path.join(MODEL_DIR, 'grader_models.pkl')
    sp = os.path.join(MODEL_DIR, 'score_ranges.pkl')
    fp = os.path.join(MODEL_DIR, 'few_shots.json')
    if os.path.exists(mp): models       = joblib.load(mp)
    if os.path.exists(sp): score_ranges = joblib.load(sp)
    if os.path.exists(fp):
        with open(fp, 'r', encoding='utf-8') as f:
            few_shots = json.load(f)

load_artifacts()

rubric_parser   = RubricParser()
feedback_engine = FeedbackEngine()

def get_semantic_scorer() -> SemanticRubricScorer:
    global _semantic_scorer
    if _semantic_scorer is None:
        _semantic_scorer = SemanticRubricScorer()
        # warm-up
        _semantic_scorer.model.encode(["warm up"], normalize_embeddings=True)
    return _semantic_scorer

# ───────── GROQ AI ─────────
# Persistent HTTP client — reuses SSL connection, avoids per-request handshake overhead
_groq_client: Optional[httpx.AsyncClient] = None

def get_groq_client() -> httpx.AsyncClient:
    global _groq_client
    if _groq_client is None or _groq_client.is_closed:
        _groq_client = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=5.0, read=10.0, write=5.0, pool=5.0)
        )
    return _groq_client

async def call_gemini(prompt: str, max_tokens: int = 400) -> Optional[str]:
    """Call Groq API (OpenAI-compatible). Returns text or None on failure."""
    if not GROQ_ENABLED:
        return None
    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    client  = get_groq_client()
    for model in GROQ_MODELS:
        try:
            payload = {
                "model":       model,
                "messages":    [{"role": "user", "content": prompt}],
                "max_tokens":  max_tokens,
                "temperature": 0.7,
            }
            resp = await client.post(GROQ_BASE_URL, json=payload, headers=headers)
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()

            if resp.status_code == 429:
                # Parse "Please try again in X.Xs" from Groq error body
                try:
                    err_body = resp.json()
                    err_msg  = str(err_body.get("error", {}).get("message", ""))
                    m = re.search(r'try again in\s+([\d.]+)s', err_msg, re.IGNORECASE)
                    wait = float(m.group(1)) if m else 5.0
                except Exception:
                    wait = 5.0
                # If wait > 8s → skip Groq entirely, fall back to local templates (fast UX)
                if wait > 8.0:
                    return None
                await asyncio.sleep(wait)
                # Retry same model once after waiting
                resp2 = await client.post(GROQ_BASE_URL, json=payload, headers=headers)
                if resp2.status_code == 200:
                    return resp2.json()["choices"][0]["message"]["content"].strip()
                # Still failing → return None (use local templates)
            # other errors → try next model
        except Exception:
            continue
    return None

async def gemini_feedback(breakdown: list, features: dict, lang: str,
                          total: float, max_score: int) -> Optional[dict]:
    """Use Gemini to generate rich overall feedback. Returns {overall, strengths, improvements} or None."""
    pct = round((total / max_score) * 100, 1) if max_score else 0
    breakdown_str = "\n".join(
        f"- {b['question']}: {b['score']}/{b['maxScore']} pts" for b in breakdown
    )
    wc = features.get('word_count', 0)
    ld = round(features.get('lexical_div', 0), 2)

    if lang == 'ar':
        prompt = (
            f"مصحح أكاديمي. النسبة: {pct}% | كلمات: {wc} | تنوع: {ld}\n"
            f"المعايير:\n{breakdown_str}\n"
            f'JSON فقط: {{"overall":"جملتان","strengths":"نقطتان","improvements":"نقطتان"}}'
        )
    else:
        prompt = (
            f"Academic grader. Score: {pct}% | Words: {wc} | Diversity: {ld}\n"
            f"Criteria:\n{breakdown_str}\n"
            f'JSON only: {{"overall":"1-2 sentences","strengths":"two strengths","improvements":"two improvements"}}'
        )

    result = await call_gemini(prompt, max_tokens=280)
    if result:
        try:
            m = re.search(r'\{[^{}]+\}', result, re.DOTALL)
            if m:
                return json.loads(m.group())
        except Exception:
            pass
    return None

async def groq_grade_full(criteria: list, essay_text: str, lang: str, model_answer: str = "") -> Optional[dict]:
    """
    Groq reads rubric criteria + essay and scores each criterion based on
    whether the student actually addressed it — NOT keyword/similarity matching.
    Returns {"breakdown": [{question, score, maxScore, feedback}], "overall", "strengths", "improvements"}
    or None on failure (caller falls back to semantic scoring).
    """
    crit_lines = "\n".join(
        f"[{i+1}] {c['text']} — Max: {c['max_score']} pts"
        for i, c in enumerate(criteria[:12])
    )
    essay_excerpt = essay_text[:6000]

    # JSON template matching actual criteria
    bd_tpl = ', '.join(
        f'{{"q":{i+1},"score":0,"maxScore":{c["max_score"]},"found":false,"feedback":"..."}}'
        for i, c in enumerate(criteria[:8])
    )

    model_section_ar = (
        f"=== نموذج الإجابة الصحيحة (مرجع التصحيح) ===\n{model_answer[:3000]}\n\n"
        if model_answer and model_answer.strip() else ""
    )
    model_section_en = (
        f"=== Model Answer (Grading Reference) ===\n{model_answer[:3000]}\n\n"
        if model_answer and model_answer.strip() else ""
    )

    if lang == 'ar':
        prompt = (
            "أنت جامع معلومات أكاديمي. مهمتك البحث والتجميع فقط، لا تحكم على جودة الكتابة أو الأسلوب.\n"
            "الخطوة 1: اقرأ دليل المواصفات بالكامل وحدّد كل معيار فيه (العناوين والرموز والنقاط)\n"
            "الخطوة 2: اقرأ تقرير الطالب بالكامل وحدّد كل عناوينه وأقسامه ومحتواه\n"
            "الخطوة 3: لكل معيار، ابحث في التقرير عن أي صلة — سواء كانت جملة أو كلمة أو عنوان أو فكرة مشابهة\n"
            "الخطوة 4: حدّد الدرجة:\n"
            "  • وُجد المحتوى بوضوح في التقرير → score: الدرجة الكاملة و found: true\n"
            "  • وُجد المحتوى بشكل جزئي أو ضمني أو غير مباشر → score: 80% من الدرجة و found: true\n"
            "  • صفر (0) فقط إذا: الموضوع غائب غياباً تاماً ولا توجد أي كلمة أو فكرة ذات صلة في كامل التقرير\n"
            "قاعدة حاسمة: الشك يُحسب دائماً لصالح الطالب. أعطِ درجة إذا وجدت أي صلة ولو بعيدة.\n"
            "لا تنظر إلى جودة الكتابة — فقط: هل الموضوع حاضر بأي شكل؟\n\n"
            f"{model_section_ar}"
            f"دليل المواصفات (المعايير المطلوبة):\n{crit_lines}\n\n"
            f"تقرير الطالب:\n{essay_excerpt}\n\n"
            f'أرجع JSON فقط (لا تكتب أي شيء خارج JSON):\n{{"breakdown":[{bd_tpl}],"overall":"جملتان شاملتان عن أداء الطالب","strengths":"نقطتا قوة رئيسيتان","improvements":"نقطتا تحسين رئيسيتان"}}'
        )
    else:
        prompt = (
            "You are an academic content collector. SEARCH and COLLECT only — never judge writing quality or style.\n"
            "Step 1: Read the full specification guide and identify every criterion\n"
            "Step 2: Read the full student report and identify all its headings, sections and content\n"
            "Step 3: For each criterion, search the report for ANY connection — a sentence, word, heading, or similar idea\n"
            "Step 4: Assign score:\n"
            "  • Criterion content clearly found in report → score: full marks, found: true\n"
            "  • Criterion content partially, implicitly, or indirectly present → score: 80% of marks, found: true\n"
            "  • Zero (0) ONLY IF: topic is completely absent with no related word or idea anywhere in the full report\n"
            "Critical rule: doubt always favours the student. Give marks if ANY connection exists, even a distant one.\n"
            "Do NOT judge writing quality — only ask: is this topic present in any form?\n\n"
            f"{model_section_en}"
            f"Specification Guide (Required Criteria):\n{crit_lines}\n\n"
            f"Student Report:\n{essay_excerpt}\n\n"
            f'Return JSON only (no text outside JSON):\n{{"breakdown":[{bd_tpl}],"overall":"2 comprehensive sentences on student performance","strengths":"two key strengths","improvements":"two key improvements"}}'
        )

    result = await call_gemini(prompt, max_tokens=900)
    if not result:
        return None
    try:
        m = re.search(r'\{.*"breakdown".*\}', result, re.DOTALL)
        if m:
            data = json.loads(m.group())
            bd   = data.get('breakdown', [])
            if len(bd) == len(criteria):
                for i, (b, c) in enumerate(zip(bd, criteria)):
                    b['score']    = max(0.0, min(float(b.get('score', 0)), float(c['max_score'])))
                    b['maxScore'] = float(c['max_score'])
                    b['question'] = c['text']   # full original criterion text
                    # feedback: mention if criterion was missing
                    if not b.get('found', True) and b['score'] == 0:
                        miss = 'لم تتناول هذا المعيار في إجابتك.' if lang == 'ar' else 'This criterion was not addressed in the answer.'
                        b['feedback'] = miss
                return data
    except Exception:
        pass
    return None


async def gemini_feedback_early(criteria: list, features: dict, lang: str,
                                max_score: int) -> Optional[dict]:
    """
    Parallel-friendly Gemini call — runs WITHOUT breakdown scores.
    Called concurrently with semantic scoring to save ~2s.
    Prompt uses only rubric criteria names + essay features.
    """
    wc = features.get('word_count', 0)
    ld = round(features.get('lexical_div', 0), 2)
    crit_names = ", ".join(c['text'] for c in criteria[:6])  # max 6 to keep prompt short

    if lang == 'ar':
        prompt = (
            f"مصحح أكاديمي. معايير التقييم: {crit_names}\n"
            f"عدد الكلمات: {wc} | تنوع المفردات: {ld}\n"
            f'JSON فقط: {{"overall":"جملتان تقييميتان","strengths":"نقطتان","improvements":"نقطتان"}}'
        )
    else:
        prompt = (
            f"Academic grader. Criteria: {crit_names}\n"
            f"Words: {wc} | Lexical diversity: {ld}\n"
            f'JSON only: {{"overall":"1-2 sentences","strengths":"two strengths","improvements":"two improvements"}}'
        )

    result = await call_gemini(prompt, max_tokens=250)
    if result:
        try:
            m = re.search(r'\{[^{}]+\}', result, re.DOTALL)
            if m:
                return json.loads(m.group())
        except Exception:
            pass
    return None

async def gemini_criterion_feedback(criterion: str, score: float, max_score: float,
                                    evidence: str, lang: str) -> Optional[str]:
    """Use Gemini for per-criterion feedback (called only when criterion confidence is low)."""
    ratio = score / max_score if max_score else 0
    pct   = round(ratio * 100)
    snippet = evidence[:120] if evidence else ""

    if lang == 'ar':
        prompt = f"""اكتب تعليقاً أكاديمياً قصيراً (جملة واحدة) على معيار التصحيح التالي باللغة العربية:
المعيار: {criterion}
الدرجة: {score}/{max_score} ({pct}%)
مقتطف من الإجابة: "{snippet}"
اكتب جملة واحدة فقط:"""
    else:
        prompt = f"""Write a single concise academic comment (one sentence) for this grading criterion in English:
Criterion: {criterion}
Score: {score}/{max_score} ({pct}%)
Essay excerpt: "{snippet}"
Write one sentence only:"""

    result = await call_gemini(prompt, max_tokens=100)
    return result.strip() if result else None

# ───────── APP ─────────
app = FastAPI(title="BETC IT Grader API (Gemini + Local ML)", version="7.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ───────── SCHEMAS ─────────
class GradeRequest(BaseModel):
    essay_text:    str
    rubric:        Optional[str] = ""
    teacher_notes: Optional[str] = ""
    model_answer:  Optional[str] = ""   # دليل المواصفات / نموذج الإجابة
    max_score:     Optional[int] = 100
    student_name:  Optional[str] = ""
    subject:       Optional[str] = ""
    essay_set:     Optional[int] = 1
    lang:          Optional[str] = "ar"
    multi_pass:    Optional[bool] = False   # kept for API compat, not used

class BreakdownItem(BaseModel):
    question:   str
    score:      float
    maxScore:   float
    feedback:   str
    confidence: Optional[str] = "high"

class GradeResponse(BaseModel):
    totalScore:      float
    maxScore:        int
    percentage:      float
    letterGrade:     str
    breakdown:       List[BreakdownItem]
    overallFeedback: str
    strengths:       str
    improvements:    str
    studentName:     str
    subject:         str
    rubricSummary:   Optional[str] = ""
    consistencyFlag: Optional[bool] = False

# ───────── LANGUAGE DETECTION ─────────
def detect_lang(text: str) -> str:
    arabic = sum(1 for c in text if '؀' <= c <= 'ۿ')
    return 'ar' if arabic / max(len(text), 1) > 0.15 else 'en'

# ───────── FEATURE EXTRACTION (matches 2_prepare_data.py) ─────────
import re as _re, string as _string, numpy as _np

_TRANSITION_WORDS = {
    'however', 'therefore', 'moreover', 'furthermore', 'although',
    'nevertheless', 'consequently', 'additionally', 'meanwhile',
    'similarly', 'conversely', 'specifically', 'notably', 'thus',
    'hence', 'accordingly', 'subsequently', 'nonetheless', 'indeed',
    'ultimately', 'overall', 'in conclusion', 'in summary', 'for example',
    'for instance', 'in addition', 'in contrast', 'on the other hand',
    'as a result', 'in fact'
}

def _count_syllables(word):
    word  = word.lower().strip(_string.punctuation)
    if not word: return 1
    vowels = 'aeiouy'; count = 0; prev_v = False
    for ch in word:
        is_v = ch in vowels
        if is_v and not prev_v: count += 1
        prev_v = is_v
    if word.endswith('e') and count > 1: count -= 1
    return max(1, count)

def extract_features(text: str) -> dict:
    words     = text.split()
    sentences = [s.strip() for s in _re.split(r'[.!?]+', text) if s.strip()]
    unique    = set(w.lower().strip(_string.punctuation) for w in words if w.strip(_string.punctuation))
    paras     = [p.strip() for p in text.split('\n\n') if p.strip()]

    n_w = len(words); n_s = max(len(sentences), 1)
    sl  = [len(s.split()) for s in sentences]

    syllables = sum(_count_syllables(w) for w in words)
    flesch = max(0.0, min(100.0,
        206.835 - 1.015 * (n_w / n_s) - 84.6 * (syllables / max(n_w, 1))
    ))

    word_freq = {}
    for w in words:
        wc = w.lower().strip(_string.punctuation)
        if wc: word_freq[wc] = word_freq.get(wc, 0) + 1

    return {
        'word_count':          n_w,
        'sent_count':          n_s,
        'unique_words':        len(unique),
        'avg_word_len':        round(_np.mean([len(w) for w in words]) if words else 0, 2),
        'lexical_div':         round(len(unique) / n_w if n_w else 0, 3),
        'paragraph_count':     max(len(paras), 1),
        'avg_sent_len':        round(_np.mean(sl) if sl else 0, 2),
        'long_sent_ratio':     round(sum(1 for x in sl if x > 25) / n_s, 3),
        'short_sent_ratio':    round(sum(1 for x in sl if x < 5)  / n_s, 3),
        'hapax_ratio':         round(sum(1 for v in word_freq.values() if v == 1) / max(len(word_freq), 1), 3),
        'vocab_density':       round(len(unique) / max(_np.sqrt(2 * n_w), 1), 3),
        'flesch_reading_ease': round(flesch, 2),
        'gunning_fog':         0.0,
        'syllable_count':      syllables,
        'comma_count':         text.count(','),
        'semicolon_count':     text.count(';'),
        'quote_count':         text.count('"') + text.count("'"),
        'exclaim_count':       text.count('!'),
        'transition_score':    sum(1 for tw in _TRANSITION_WORDS if tw in text.lower()),
    }

# ───────── ML PREDICT ─────────
FEATURE_COLS = [
    'word_count', 'sent_count', 'unique_words', 'avg_word_len', 'lexical_div',
    'paragraph_count', 'avg_sent_len', 'long_sent_ratio', 'short_sent_ratio',
    'hapax_ratio', 'vocab_density', 'flesch_reading_ease', 'gunning_fog',
    'syllable_count', 'comma_count', 'semicolon_count', 'quote_count',
    'exclaim_count', 'transition_score',
]

def ml_predict(essay_text: str, features: dict, essay_set: int) -> Optional[float]:
    """Return ML predicted score (0-100 normalised) or None."""
    if models is None:
        return None
    m = models.get(int(essay_set))
    if m is None:
        return None

    try:
        import pandas as pd
        feat_row = pd.DataFrame([features])

        if isinstance(m, dict):
            # Ensemble model (v2.0)
            weights   = m.get('weights', [0.4, 0.2, 0.2, 0.2])
            preds = []
            for key in ('text_ridge', 'text_svr'):
                pipe = m.get(key)
                if pipe is not None:
                    preds.append(pipe.predict([essay_text])[0])
                else:
                    preds.append(0)
            for key in ('feat_gb', 'feat_ridge'):
                pipe = m.get(key)
                if pipe is not None:
                    preds.append(pipe.predict(feat_row)[0])
                else:
                    preds.append(0)
            raw = sum(w * p for w, p in zip(weights, preds))
            lo, hi = m.get('lo', 0), m.get('hi', 10)
        else:
            # Legacy single pipeline
            raw = m.predict([essay_text])[0]
            lo, hi = score_ranges.get(int(essay_set), (0, 10))

        pct = round((raw - lo) / max(hi - lo, 1) * 100, 1)
        return max(0.0, min(100.0, pct))

    except Exception:
        return None

# ───────── TEACHER NOTES BOOST ─────────
def apply_teacher_notes(breakdown: list, teacher_notes: str) -> list:
    """
    Simple keyword-based boost/penalty based on teacher instructions.
    E.g. "deduct 10% for plagiarism", "add 5 marks for structure".
    """
    if not teacher_notes.strip():
        return breakdown
    text_lower = teacher_notes.lower()

    # Detect global deduction keywords
    deduct_pct = 0.0
    for phrase in ['deduct 10', 'minus 10', '-10%', 'خصم 10']:
        if phrase in text_lower:
            deduct_pct = 0.10; break
    for phrase in ['deduct 20', 'minus 20', '-20%', 'خصم 20']:
        if phrase in text_lower:
            deduct_pct = 0.20; break

    if deduct_pct > 0:
        for b in breakdown:
            b['score'] = round(b['score'] * (1 - deduct_pct), 1)

    return breakdown

# ───────── MAIN GRADING ─────────
async def smart_grade(essay_text: str, rubric: str, max_score: int,
                      student_name: str, subject: str, lang: str,
                      teacher_notes: str = "", essay_set: int = 1,
                      model_answer: str = "") -> GradeResponse:

    # Auto-detect language
    detected = detect_lang(essay_text)
    if detected == 'ar':
        lang = 'ar'
    isAr = lang == 'ar'

    # 1. Parse rubric
    criteria = rubric_parser.parse(rubric, max_score)
    rubric_sum = rubric_parser.summary(criteria)

    # 2. Extract text features
    features = extract_features(essay_text)

    # 3. ML score (0-100 %)
    ml_pct = ml_predict(essay_text, features, essay_set)

    # 4. Groq (criterion-based grading) + Semantic (fallback) run IN PARALLEL
    scorer    = get_semantic_scorer()
    feat_dict = {k: features.get(k, 0) for k in features}

    def _str(v):
        if isinstance(v, list): return ' '.join(str(x) for x in v)
        return str(v) if v else ''

    groq_result, sem_items = await asyncio.gather(
        groq_grade_full(criteria, essay_text, lang, model_answer),
        asyncio.to_thread(scorer.grade, criteria, essay_text),
    )

    # 5. Build breakdown
    # Groq: grades by checking if each criterion is actually addressed (accurate)
    # Semantic: fallback if Groq unavailable
    breakdown = []
    groq_used = False

    if groq_result and groq_result.get('breakdown') and len(groq_result['breakdown']) == len(criteria):
        groq_used = True
        for b in groq_result['breakdown']:
            breakdown.append(BreakdownItem(
                question   = b['question'],
                score      = round(float(b['score']), 1),
                maxScore   = float(b['maxScore']),
                feedback   = _str(b.get('feedback', '')),
                confidence = 'high' if b.get('found', True) else 'low',
            ))
        overall_fb   = _str(groq_result.get('overall',      ''))
        strengths_fb = _str(groq_result.get('strengths',    ''))
        improve_fb   = _str(groq_result.get('improvements', ''))
    else:
        # Fallback: semantic similarity
        for item in sem_items:
            fb = criterion_feedback(
                item['question'], item['score'], item['maxScore'],
                item.get('evidence', ''), lang
            )
            breakdown.append(BreakdownItem(
                question=item['question'], score=item['score'],
                maxScore=item['maxScore'], feedback=fb,
                confidence=item['confidence'],
            ))
        fb_out = feedback_engine.overall_feedback(
            [b.dict() for b in breakdown], feat_dict, lang, 0, max_score, essay_set
        )
        overall_fb   = fb_out['overallFeedback']
        strengths_fb = fb_out['strengths']
        improve_fb   = fb_out['improvements']

    # Apply teacher notes
    bd_dicts  = [b.dict() for b in breakdown]
    bd_dicts  = apply_teacher_notes(bd_dicts, teacher_notes)
    breakdown = [BreakdownItem(**b) for b in bd_dicts]

    # 6. Blend criterion scores + ML
    crit_total = sum(b.score for b in breakdown)
    if ml_pct is not None:
        ml_raw = ml_pct / 100 * max_score
        # Groq grades by actual content → trust it 92%.
        # ML was trained on generic AES datasets, not BETC rubrics → minimal weight.
        total = round((0.92 * crit_total + 0.08 * ml_raw) if groq_used
                      else (0.70 * crit_total + 0.30 * ml_raw), 1)
    else:
        total = round(crit_total, 1)
    total  = min(float(max_score), max(0.0, total))

    pct    = round((total / max_score) * 100, 1) if max_score else 0
    letter = pct_to_grade(pct)

    return GradeResponse(
        totalScore=total,
        maxScore=max_score,
        percentage=pct,
        letterGrade=letter,
        breakdown=breakdown,
        overallFeedback=overall_fb,
        strengths=strengths_fb,
        improvements=improve_fb,
        studentName=student_name or "",
        subject=subject or "",
        rubricSummary=rubric_sum,
        consistencyFlag=False,
    )

# ───────── ENDPOINTS ─────────
@app.get("/health")
def health():
    st_ready = os.path.exists(os.path.join(MODEL_DIR, 'st_model', 'config.json'))
    return {
        "status":         "ok",
        "version":        "8.0",
        "mode":           "groq+local",
        "ml_loaded":      models is not None,
        "st_model_ready": st_ready,
        "groq_enabled":   GROQ_ENABLED,
        "few_shots":      bool(few_shots),
    }

@app.post("/grade", response_model=GradeResponse)
async def grade(req: GradeRequest):
    text = req.essay_text.strip()
    if len(text) < 10:
        raise HTTPException(400, "النص قصير جداً")
    if len(text) > MAX_ESSAY_CHARS:
        text = text[:MAX_ESSAY_CHARS]
    return await smart_grade(
        text, req.rubric or "", req.max_score,
        req.student_name or "", req.subject or "", req.lang,
        req.teacher_notes or "", req.essay_set or 1,
        req.model_answer or "",
    )

@app.post("/grade-file", response_model=GradeResponse)
async def grade_file(
    file:          UploadFile = File(...),
    rubric:        str = Form(""),
    max_score:     int = Form(100),
    student_name:  str = Form(""),
    subject:       str = Form(""),
    essay_set:     int = Form(1),
    lang:          str = Form("ar"),
    teacher_notes: str = Form(""),
    multi_pass:    str = Form("false"),
):
    if not file.filename.lower().endswith((".docx", ".doc")):
        raise HTTPException(400, "يُقبل ملف Word فقط (.docx)")
    content = await file.read()
    if len(content) > MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(400, f"حجم الملف يتجاوز {MAX_FILE_MB}MB")
    try:
        doc  = Document(io.BytesIO(content))
        text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception as e:
        raise HTTPException(422, f"تعذّر قراءة الملف: {e}")
    if len(text.strip()) < 10:
        raise HTTPException(400, "الملف فارغ")
    return await smart_grade(
        text[:MAX_ESSAY_CHARS], rubric, max_score,
        student_name, subject, lang, teacher_notes, essay_set
    )

# ───────── PLAGIARISM ─────────
class PlagiarismRequest(BaseModel):
    essays: List[dict]

class PlagiarismResult(BaseModel):
    student1: str; student2: str; similarity: float; risk: str

class PlagiarismResponse(BaseModel):
    results: List[PlagiarismResult]; flagged: int

@app.post("/plagiarism", response_model=PlagiarismResponse)
async def plagiarism_check(req: PlagiarismRequest):
    from sklearn.metrics.pairwise import cosine_similarity
    if len(req.essays) < 2:
        raise HTTPException(400, "يلزم إجابتان على الأقل")
    names = [e.get("name", f"Student {i+1}") for i, e in enumerate(req.essays)]
    texts = [e.get("text", "") for e in req.essays]
    try:
        vec  = TfidfVectorizer(min_df=1)
        sims = cosine_similarity(vec.fit_transform(texts))
    except Exception as e:
        raise HTTPException(500, str(e))

    results, flagged = [], 0
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            sim = float(sims[i][j])
            risk = "high" if sim >= 0.85 else ("medium" if sim >= 0.60 else "low")
            if sim >= 0.85: flagged += 1
            if sim >= 0.40:
                results.append(PlagiarismResult(
                    student1=names[i], student2=names[j],
                    similarity=round(sim * 100, 1), risk=risk))
    results.sort(key=lambda x: x.similarity, reverse=True)
    return PlagiarismResponse(results=results, flagged=flagged)

# ───────── LOCAL CHAT ─────────
class ChatMsg(BaseModel):
    role: str; content: str

class ChatRequest(BaseModel):
    message: str
    history: Optional[List[ChatMsg]] = []
    context: Optional[dict] = {}
    lang:    Optional[str] = "ar"

class ChatResponse(BaseModel):
    reply: str

_CHAT_PATTERNS_AR = [
    (r'كيف.*(حسن|رفع|تطور|أحسن)', "لتحسين درجتك، ركّز على نقاط التحسين الواردة في التقرير. اقرأ الـ rubric بعناية وتأكد من تغطية كل معيار بأدلة واضحة من النص."),
    (r'لماذا.*(درجة|نتيجة|علامة)',  "الدرجة محسوبة بناءً على مدى تغطية إجابتك لكل معيار من معايير التصحيح (Rubric). راجع تفاصيل كل معيار في قسم التفصيل."),
    (r'(شرح|اشرح|وضّح|فسّر)',       "يمكنني شرح أي معيار من معايير التصحيح. أخبرني أيّ معيار تريد توضيحه وسأفيدك."),
    (r'(نقاط القوة|ايجابيات)',       "نقاط قوتك مذكورة في قسم 'نقاط القوة' في التقرير. اضغط على قسم التفاصيل لرؤيتها."),
    (r'(تحسين|ضعف|نقص)',             "جوانب التحسين مذكورة في التقرير. ركّز عليها في المرة القادمة وتأكد من توسيع إجابتك وإضافة الأدلة."),
    (r'(مرحبا|هلا|السلام|أهلا)',     "مرحباً! أنا مساعدك الأكاديمي. كيف يمكنني مساعدتك في فهم نتائج التصحيح؟"),
]
_CHAT_PATTERNS_EN = [
    (r'how.*(improve|raise|better)',  "To improve your grade, focus on the improvement points in the report. Read the rubric carefully and ensure each criterion is addressed with clear evidence."),
    (r'why.*(grade|score|mark)',      "Your grade is calculated based on how well your answer covers each rubric criterion. Review the breakdown section for criterion-level details."),
    (r'(explain|clarify|describe)',   "I can explain any grading criterion. Tell me which one you'd like clarified."),
    (r'(strength|positive|good)',     "Your strengths are listed in the 'Strengths' section of the report."),
    (r'(improve|weak|gap|miss)',      "Areas for improvement are noted in the report. Focus on expanding your answer and adding evidence next time."),
    (r'(hello|hi|hey)',               "Hello! I'm your academic assistant. How can I help you understand your grading results?"),
]
_FALLBACK_AR = "شكراً على سؤالك. للمزيد من التفاصيل حول تصحيح المقالة، راجع تقرير الدرجات أو تواصل مع مدرّسك."
_FALLBACK_EN = "Thank you for your question. For more details about your essay grading, please review the grade report or contact your instructor."

@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    isAr = req.lang == 'ar'
    msg  = req.message
    ctx  = req.context or {}

    # Build rich context string including per-criterion breakdown
    ctx_lines = []
    if ctx.get("result"):
        r = ctx["result"]
        ctx_lines.append(f"الطالب: {r.get('studentName','غير محدد')}")
        ctx_lines.append(f"الدرجة: {r.get('totalScore',0)}/{r.get('maxScore',0)} ({r.get('percentage',0)}%) — تقدير: {r.get('letterGrade','')}")
        if r.get('overallFeedback'):
            ctx_lines.append(f"التقييم العام: {str(r.get('overallFeedback',''))[:300]}")
        if r.get('strengths'):
            ctx_lines.append(f"نقاط القوة: {str(r.get('strengths',''))[:200]}")
        if r.get('improvements'):
            ctx_lines.append(f"جوانب التحسين: {str(r.get('improvements',''))[:200]}")
        breakdown = r.get('breakdown') or []
        if breakdown:
            ctx_lines.append("تفاصيل المعايير:")
            for b in breakdown[:8]:
                ctx_lines.append(f"  • {b.get('question','')}: {b.get('score',0)}/{b.get('maxScore',0)} — {str(b.get('feedback',''))[:120]}")
    if ctx.get("essayText"):
        ctx_lines.append(f"مقتطف من إجابة الطالب: {str(ctx['essayText'])[:400]}")
    ctx_str = "\n".join(ctx_lines)

    # Try Groq
    if GROQ_ENABLED:
        if isAr:
            prompt = (
                f"أنت مساعد أكاديمي خبير لمنصة BETC IT. أجب بالعربية بشكل مفيد ومختصر (2-3 جمل).\n\n"
                f"سياق التصحيح:\n{ctx_str if ctx_str else 'لا توجد نتيجة'}\n\n"
                f"سؤال المعلم: {msg}\n\nإجابتك:"
            )
        else:
            prompt = (
                f"You are an expert academic assistant for BETC IT. Answer helpfully and concisely (2-3 sentences).\n\n"
                f"Grading context:\n{ctx_str if ctx_str else 'No result available'}\n\n"
                f"Teacher question: {msg}\n\nYour answer:"
            )

        groq_reply = await call_gemini(prompt, max_tokens=250)
        if groq_reply:
            return ChatResponse(reply=groq_reply.strip())

    # Fallback to pattern matching
    patterns = _CHAT_PATTERNS_AR if isAr else _CHAT_PATTERNS_EN
    prefix = ""
    if ctx.get("result"):
        r = ctx["result"]
        if isAr:
            prefix = f"نتيجة الطالب: {r.get('totalScore',0)}/{r.get('maxScore',0)} ({r.get('percentage',0)}%) — تقدير {r.get('letterGrade','')}. "
        else:
            prefix = f"Student result: {r.get('totalScore',0)}/{r.get('maxScore',0)} ({r.get('percentage',0)}%) — {r.get('letterGrade','')}. "
    for pattern, response in patterns:
        if re.search(pattern, msg, re.IGNORECASE):
            return ChatResponse(reply=prefix + response)
    return ChatResponse(reply=prefix + (_FALLBACK_AR if isAr else _FALLBACK_EN))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
