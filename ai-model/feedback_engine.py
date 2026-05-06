"""
feedback_engine.py — Template-based feedback generator (AR + EN)
No LLM required. Rules-driven from scores and text features.
"""

import random, hashlib
from typing import List, Dict, Optional

# Essay-set average word counts (from dataset analysis)
SET_AVG_WORDS = {1: 350, 2: 350, 3: 109, 4: 115, 5: 150, 6: 150, 7: 250, 8: 606}
DEFAULT_AVG   = 250

# ─────────────────────────────────────────────
#  CRITERION-LEVEL TEMPLATES
# ─────────────────────────────────────────────
CRITERION_TEMPLATES = {
    'ar': {
        'very_low': [
            "لم يتناول الطالب {criterion} بشكل واضح في إجابته.",
            "غاب عنصر {criterion} عن الإجابة أو ذُكر بشكل عابر جداً.",
            "الإجابة تفتقر إلى معالجة {criterion} بالشكل المطلوب.",
        ],
        'low': [
            "تناول الطالب {criterion} بشكل محدود؛ الإجابة تحتاج توسعاً وتعمقاً أكبر.",
            "المعيار {criterion} حاضر جزئياً لكن يفتقر إلى التفصيل والدعم الكافيين.",
            "إجابة ناقصة في {criterion}، يُنصح بمراجعة المفهوم وإعادة الصياغة.",
        ],
        'medium': [
            "الطالب يُظهر فهماً معقولاً لـ {criterion}، مع بعض الجوانب التي تحتاج تطوير.",
            "تناول مقبول لـ {criterion}، لكن يمكن تعزيز الحجج وإضافة أمثلة داعمة.",
            "إجابة متوسطة المستوى في {criterion}؛ الفكرة موجودة لكنها تحتاج دعماً أقوى.",
        ],
        'good': [
            "أجاب الطالب على {criterion} بشكل جيد مع أدلة واضحة من النص.",
            "تناول قوي لـ {criterion} مع توضيح مناسب وحجج مدعومة.",
            "إجابة جيدة في {criterion}، تعكس فهماً واضحاً للمطلوب.",
        ],
        'excellent': [
            "تناول الطالب {criterion} باحترافية وعمق ممتازين.",
            "إجابة متميزة في {criterion} مع دعم قوي ومنطق واضح ومتسق.",
            "أداء استثنائي في {criterion}، يُظهر تمكناً حقيقياً من المادة.",
        ],
    },
    'en': {
        'very_low': [
            "The student did not clearly address {criterion} in the response.",
            "{criterion} was absent or only mentioned in passing.",
            "The answer lacks any meaningful engagement with {criterion}.",
        ],
        'low': [
            "The student addressed {criterion} in a limited way; more depth and detail are needed.",
            "{criterion} is partially present but lacks sufficient detail and supporting evidence.",
            "The response shows minimal understanding of {criterion}; a deeper approach is recommended.",
        ],
        'medium': [
            "The student shows reasonable understanding of {criterion}, though some aspects need development.",
            "Acceptable treatment of {criterion}, but arguments could be strengthened with more examples.",
            "Mid-level response for {criterion}; the core idea is present but needs stronger support.",
        ],
        'good': [
            "The student answered {criterion} well with clear evidence from the text.",
            "Strong coverage of {criterion} with appropriate justification.",
            "Good response for {criterion}, reflecting clear understanding of the requirement.",
        ],
        'excellent': [
            "The student addressed {criterion} with exceptional depth and professionalism.",
            "Outstanding response for {criterion} with strong, consistent reasoning and support.",
            "Excellent mastery of {criterion}, demonstrating thorough command of the subject matter.",
        ],
    },
}

def _tier(ratio: float) -> str:
    if ratio < 0.25: return 'very_low'
    if ratio < 0.50: return 'low'
    if ratio < 0.70: return 'medium'
    if ratio < 0.90: return 'good'
    return 'excellent'

def _stable_choice(templates: list, seed_str: str) -> str:
    """Pick consistently from a list using a stable seed."""
    idx = int(hashlib.md5(seed_str.encode()).hexdigest(), 16) % len(templates)
    return templates[idx]

def criterion_feedback(criterion_text: str, score: float, max_score: float,
                       evidence: str, lang: str) -> str:
    """Generate feedback string for one rubric criterion."""
    ratio = score / max_score if max_score else 0
    tier  = _tier(ratio)
    tmpl  = CRITERION_TEMPLATES.get(lang, CRITERION_TEMPLATES['en'])[tier]
    seed  = criterion_text + str(round(ratio, 1))
    text  = _stable_choice(tmpl, seed).format(criterion=criterion_text)

    # Append evidence citation if similarity was meaningful
    if evidence and ratio >= 0.25:
        snippet = evidence.strip()[:150]
        if lang == 'ar':
            text += f' (الإجابة تتضمن: "{snippet}...")'
        else:
            text += f' (Essay includes: "{snippet}...")'

    return text

# ─────────────────────────────────────────────
#  OVERALL FEEDBACK ENGINE
# ─────────────────────────────────────────────
OVERALL_TEMPLATES = {
    'ar': {
        'D': [
            "أداء استثنائي — الطالب أتقن جميع متطلبات الإجابة بشكل كامل ومتميز.",
            "إجابة متكاملة في جميع الجوانب، تُعبّر عن مستوى تحصيل ممتاز.",
        ],
        'M': [
            "أداء جيد جداً — الطالب أجاب على معظم متطلبات الروبريك بمستوى عالٍ.",
            "إجابة متميزة في معظمها مع بعض الجوانب القابلة للتحسين.",
        ],
        'P': [
            "أداء مقبول — الطالب أجاب على الحد الأدنى من المتطلبات مع وجود ثغرات ملحوظة.",
            "الإجابة تكشف عن فهم أساسي للمادة، لكن تحتاج مزيداً من العمق والتفصيل.",
        ],
        'U': [
            "الإجابة لا تستوفي المتطلبات الأساسية للتقييم — يُنصح بمراجعة شاملة للمادة.",
            "الأداء دون المستوى المطلوب؛ المفاهيم الجوهرية غائبة أو غير واضحة.",
        ],
    },
    'en': {
        'D': [
            "Exceptional performance — the student mastered all rubric requirements comprehensively.",
            "A complete, outstanding response across all assessed dimensions.",
        ],
        'M': [
            "Very good performance — the student addressed most rubric criteria at a high level.",
            "A strong response overall, with minor areas for improvement.",
        ],
        'P': [
            "Satisfactory performance — the student met minimum requirements but notable gaps remain.",
            "The response demonstrates basic understanding but requires more depth and detail.",
        ],
        'U': [
            "The response does not meet the basic grading requirements — a comprehensive review is recommended.",
            "Performance is below the required standard; key concepts are absent or unclear.",
        ],
    },
}

def pct_to_grade(pct: float) -> str:
    if pct >= 80: return 'D'
    if pct >= 55: return 'M'
    if pct >= 35: return 'P'
    return 'U'

class FeedbackEngine:

    def overall_feedback(self, breakdown: List[Dict], features: Dict,
                         lang: str, total: float, max_score: int,
                         essay_set: int = 0) -> Dict:
        """Generate overallFeedback, strengths, improvements."""
        pct    = round((total / max_score) * 100, 1) if max_score else 0
        grade  = pct_to_grade(pct)
        tmpl   = OVERALL_TEMPLATES.get(lang, OVERALL_TEMPLATES['en'])[grade]
        seed   = str(round(pct)) + str(len(breakdown))
        overall = _stable_choice(tmpl, seed)

        strengths    = self._strengths(breakdown, features, lang, essay_set)
        improvements = self._improvements(breakdown, features, lang, essay_set)

        return {
            'overallFeedback': overall,
            'strengths':       ' '.join(strengths[:3])   if strengths    else ('لا توجد ملاحظات' if lang == 'ar' else 'N/A'),
            'improvements':    ' '.join(improvements[:3]) if improvements else ('لا توجد ملاحظات' if lang == 'ar' else 'N/A'),
        }

    # ── Strengths rules ──
    def _strengths(self, breakdown, features, lang, essay_set) -> List[str]:
        pts  = []
        isAr = lang == 'ar'
        avg  = SET_AVG_WORDS.get(essay_set, DEFAULT_AVG)
        wc   = features.get('word_count', 0)
        ld   = features.get('lexical_div', 0)
        fl   = features.get('flesch_reading_ease', 50)
        pc   = features.get('paragraph_count', 1)
        ts   = features.get('transition_score', 0)

        if wc > avg * 1.2:
            pts.append('الإجابة مفصلة وتُظهر جهداً واضحاً في الطرح.' if isAr
                       else 'Detailed answer showing strong effort and thoroughness.')
        if ld > 0.65:
            pts.append('ثروة لغوية واسعة وتنوع ملحوظ في المفردات.' if isAr
                       else 'Rich vocabulary and strong lexical diversity.')
        if fl > 60:
            pts.append('أسلوب كتابي واضح وسهل الفهم.' if isAr
                       else 'Clear and readable writing style.')
        if pc >= 3:
            pts.append('تنظيم جيد للأفكار في فقرات متمايزة.' if isAr
                       else 'Well-organized response with distinct paragraphs.')
        if ts > 3:
            pts.append('استخدام جيد لأدوات الربط والتسلسل المنطقي.' if isAr
                       else 'Good use of transitional language and logical flow.')

        # Best criterion
        if breakdown:
            best = max(breakdown, key=lambda b: b['score'] / max(b['maxScore'], 1))
            ratio = best['score'] / max(best['maxScore'], 1)
            if ratio >= 0.85:
                pts.append(
                    f'تميّز واضح في معيار "{best["question"]}".' if isAr
                    else f'Excellent handling of "{best["question"]}".'
                )
        return pts

    # ── Improvements rules ──
    def _improvements(self, breakdown, features, lang, essay_set) -> List[str]:
        pts  = []
        isAr = lang == 'ar'
        avg  = SET_AVG_WORDS.get(essay_set, DEFAULT_AVG)
        wc   = features.get('word_count', 0)
        ld   = features.get('lexical_div', 0)
        fl   = features.get('flesch_reading_ease', 50)
        pc   = features.get('paragraph_count', 1)
        ts   = features.get('transition_score', 0)

        if wc < avg * 0.7:
            pts.append('الإجابة قصيرة — يُنصح بتوسيعها وإضافة تفاصيل ودعم نظري.' if isAr
                       else 'Answer is too brief — expand with more detail and evidence.')
        if ld < 0.45:
            pts.append('تنويع المفردات يُحسّن جودة الكتابة وتأثيرها.' if isAr
                       else 'Diversifying vocabulary would improve writing quality.')
        if pc < 2:
            pts.append('تقسيم الإجابة إلى فقرات يُحسّن التنظيم والوضوح.' if isAr
                       else 'Breaking the answer into paragraphs improves organization.')
        if ts == 0:
            pts.append('إضافة أدوات ربط يُقوّي تدفق الأفكار ومنطقها.' if isAr
                       else 'Adding transitional phrases would strengthen logical flow.')
        if fl < 30:
            pts.append('تبسيط الجمل الطويلة يُحسّن وضوح الطرح ومقروئيته.' if isAr
                       else 'Simplifying complex sentences would improve readability.')

        # Worst criterion
        if breakdown:
            worst = min(breakdown, key=lambda b: b['score'] / max(b['maxScore'], 1))
            ratio = worst['score'] / max(worst['maxScore'], 1)
            if ratio < 0.50:
                pts.append(
                    f'يحتاج تحسيناً ملحوظاً في معيار "{worst["question"]}".' if isAr
                    else f'"{worst["question"]}" needs significant improvement.'
                )
        return pts
