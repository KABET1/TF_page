// ================================================================
// BETC IT — AI Assistant Engine v3.0
// Plain script — no ES modules
// ================================================================

const API_BASE_URL = "http://localhost:8000";

// Groq direct — used as fallback when local server is offline
const GROQ_API_KEY = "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";
const GROQ_URL     = "https://api.groq.com/openai/v1/chat/completions";

// Model fallback chain — tries each in order until one succeeds
const GROQ_MODELS = ["llama-3.1-8b-instant"]; // 30k TPM — 70b has lower limits, don't use as fallback

// Truncate text to avoid exceeding context limits
function safeText(str, maxChars) {
  if (!str) return '';
  return str.length > maxChars ? str.substring(0, maxChars) + '\n...[مقتطع]' : str;
}

// ----------------------------------------------------------------
// Auto language detection (Arabic Unicode U+0600–U+06FF)
// ----------------------------------------------------------------
function detectLang(text) {
  if (!text) return 'en';
  var arabic = 0;
  for (var i = 0; i < text.length; i++) {
    var code = text.charCodeAt(i);
    if (code >= 0x0600 && code <= 0x06FF) arabic++;
  }
  return (arabic / Math.max(text.length, 1)) > 0.15 ? 'ar' : 'en';
}

// ----------------------------------------------------------------
// Groq direct call with model fallback chain (OpenAI-compatible)
// ----------------------------------------------------------------
async function callGroqDirect(system, user, maxTokens, temperature) {
  temperature = temperature !== undefined ? temperature : 0.1;
  var lastErr = null;
  for (var mi = 0; mi < GROQ_MODELS.length; mi++) {
    try {
      const res = await fetch(GROQ_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + GROQ_API_KEY },
        body: JSON.stringify({
          model:       GROQ_MODELS[mi],
          max_tokens:  maxTokens || 2048,
          temperature: temperature,
          messages: [
            { role: 'system', content: system },
            { role: 'user',   content: user   }
          ]
        })
      });
      if (res.ok) {
        return (await res.json()).choices[0].message.content;
      }
      const e = await res.json().catch(function() { return {}; });
      const errMsg = (typeof e.error === 'string') ? e.error
                   : (e.error && e.error.message)  ? e.error.message
                   : (e.message || ('Groq Error ' + res.status));
      lastErr = new Error(errMsg);
      // توقف فوراً إذا المفتاح خاطئ أو منتهي
      if (res.status === 401 || res.status === 403 || /api key|invalid key|incorrect/i.test(errMsg)) {
        throw new Error('مفتاح Groq غير صالح أو منتهي — احصل على مفتاح جديد من console.groq.com');
      }
    } catch (fetchErr) {
      if (!lastErr) lastErr = fetchErr;
      if (!/400|404|model/i.test(fetchErr.message)) throw fetchErr;
    }
  }
  throw lastErr || new Error('جميع موديلات Groq فشلت');
}

// ----------------------------------------------------------------
// Safe JSON parser — cleans control characters that break JSON.parse
// ----------------------------------------------------------------
function safeJsonParse(str, isAr) {
  // Pass 1 — try raw parse
  try { return JSON.parse(str); } catch (_) {}

  // Pass 2 — replace bare control chars INSIDE string values only
  // Strategy: walk char by char, track if we're inside a string
  var cleaned = '';
  var inStr   = false;
  var escaped = false;
  for (var i = 0; i < str.length; i++) {
    var ch   = str[i];
    var code = str.charCodeAt(i);
    if (escaped) {
      cleaned += ch;
      escaped  = false;
      continue;
    }
    if (ch === '\\' && inStr) { cleaned += ch; escaped = true; continue; }
    if (ch === '"')            { inStr = !inStr; cleaned += ch; continue; }
    if (inStr && code < 0x20) {
      // Replace bare control chars with safe escape sequences
      if (ch === '\n') { cleaned += '\\n'; continue; }
      if (ch === '\r') { cleaned += '\\r'; continue; }
      if (ch === '\t') { cleaned += '\\t'; continue; }
      continue; // drop other control chars
    }
    cleaned += ch;
  }

  // Pass 3 — try cleaned string
  try { return JSON.parse(cleaned); } catch (_) {}

  // Pass 4 — nuclear option: strip everything outside outermost { }
  var start = cleaned.indexOf('{');
  var end   = cleaned.lastIndexOf('}');
  if (start !== -1 && end > start) {
    try { return JSON.parse(cleaned.slice(start, end + 1)); } catch (_) {}
  }

  throw new Error(isAr ? 'فشل تحليل رد الذكاء الاصطناعي — حاول مرة أخرى' : 'Failed to parse AI response — please retry');
}

function pctToGrade(pct) {
  if (pct >= 80) return 'D';
  if (pct >= 55) return 'M';
  if (pct >= 35) return 'P';
  return 'U';
}

// ----------------------------------------------------------------
// Parse rubric text → structured criteria with individual scores
// ----------------------------------------------------------------
function parseRubricCriteria(rubricText, totalMax) {
  if (!rubricText || !rubricText.trim()) {
    return [{ text: 'الجودة العامة للإجابة', maxScore: totalMax }];
  }

  var lines   = rubricText.split('\n').map(function(l) { return l.trim(); }).filter(Boolean);
  var parsed  = [];
  var extTotal = 0;

  // Patterns that capture a point/score value at the end or in parens/brackets
  var scorePatterns = [
    /\((\d+(?:\.\d+)?)\s*(?:pts?|points?|نقطة|علامة|درجة|marks?)\s*\)/i,
    /\[(\d+(?:\.\d+)?)\s*(?:pts?|points?|نقطة|علامة|درجة|marks?)?\s*\]/i,
    /[-–:]\s*(\d+(?:\.\d+)?)\s*(?:pts?|points?|نقطة|علامة|درجة|marks?)\s*$/i,
    /\|\s*(\d+(?:\.\d+)?)\s*$/,
    /(\d+(?:\.\d+)?)\s*\/\s*\d+\s*$/,
  ];
  // Strip leading numbers/bullets: "1.", "1-", "١.", "-", "•"
  var bulletRx = /^[\d١٢٣٤٥٦٧٨٩٠]+[\.\-\)]\s*|^[-•*]\s*/;

  lines.forEach(function(line) {
    var score = null;
    var text  = line;

    // Try each score pattern
    for (var pi = 0; pi < scorePatterns.length; pi++) {
      var m = line.match(scorePatterns[pi]);
      if (m) {
        score = parseFloat(m[1]);
        // Remove matched part from text
        text  = line.replace(scorePatterns[pi], '').replace(bulletRx, '').trim();
        break;
      }
    }
    if (!score) {
      // No score pattern — strip bullet only
      text = line.replace(bulletRx, '').trim();
    }

    if (text.length > 2) {
      parsed.push({ text: text, maxScore: score });
      if (score) extTotal += score;
    }
  });

  if (parsed.length === 0) {
    return [{ text: 'الجودة العامة للإجابة', maxScore: totalMax }];
  }

  // If no scores extracted → distribute equally
  if (extTotal === 0) {
    var perCrit = Math.round((totalMax / parsed.length) * 10) / 10;
    parsed.forEach(function(c) { c.maxScore = perCrit; });
  } else if (Math.abs(extTotal - totalMax) > 1 && totalMax > 0) {
    // Scale extracted scores to match totalMax
    var scale = totalMax / extTotal;
    parsed.forEach(function(c) { c.maxScore = Math.round(c.maxScore * scale * 10) / 10; });
  }

  return parsed;
}

// ----------------------------------------------------------------
// PHASE 1 — Read rubric criteria DIRECTLY from file (no AI, no hallucination)
// Converts parseRubricCriteria output to the {point, marks, expect} shape
// ----------------------------------------------------------------
function extractRubricCriteriaLocal(rubricText, max) {
  var parsed = parseRubricCriteria(rubricText, max).slice(0, 18);
  return parsed.map(function(c) {
    return { point: c.text, marks: c.maxScore, expect: '' };
  });
}

// ----------------------------------------------------------------
// PHASE 2 — Grade the student essay against the ACTUAL rubric criteria
// Uses simple parallel-array JSON → immune to special-char crashes
// rubricText:    full raw rubric sent as context
// criteria:      locally-parsed [{point, marks}] from the actual file
// scenarioText:  optional assignment scenario for richer AI context
// ----------------------------------------------------------------
async function gradeEssayAgainstCriteria(criteria, answerText, settings, isAr, rubricText, modelAnswerText, scenarioText) {
  var modelAnswer  = modelAnswerText || '';
  var scenarioCtx  = scenarioText   || '';
  // ── Default fallback — zero scores if anything fails ──
  function _defaultResult() {
    return {
      breakdown: (criteria || []).map(function(c) {
        return { question: c.point, score: 0, maxScore: c.marks, feedback: '', found: false };
      }),
      overallFeedback: '', strengths: '', improvements: '',
    };
  }

  var max   = settings.totalMarks || 100;
  var name  = settings.studentName || (isAr ? 'غير محدد' : 'N/A');
  var notes = settings.teacherNotes || '';

  var safeRubric   = safeText(rubricText  || '', 3000);
  var safeAnswer   = safeText(answerText,         6000);
  var safeScenario = scenarioCtx.trim().length > 10 ? safeText(scenarioCtx, 1500) : '';

  // Numbered criteria list — plain text, no JSON embedding
  var criteriaList = criteria.map(function(c, i) {
    return (i + 1) + '. ' + c.point +
           (isAr ? ' — الدرجة: ' : ' — Marks: ') + c.marks;
  }).join('\n');

  // Numbered placeholder arrays — include criterion index comments to prevent mis-ordering
  var n = criteria.length;
  var scoresPlaceholder   = criteria.map(function(c, i) { return '0 /*' + (i+1) + '*/'; }).join(', ');
  var feedbackPlaceholder = criteria.map(function(c, i) { return '"" /*' + (i+1) + '*/'; }).join(', ');

  var hasModelAnswer = modelAnswer && modelAnswer.trim().length > 20;
  var safeModel = hasModelAnswer ? safeText(modelAnswer, 3000) : '';

  var sys = isAr
    ? (notes ? 'ملاحظة المعلم: ' + safeText(notes, 100) + '\n' : '') +
      (safeScenario ? 'السيناريو (الواجب الذي طُلب من الطالب): سيظهر في قسم السيناريو أدناه — استخدمه لفهم المطلوب.\n' : '') +
      'أنت جامع معلومات أكاديمي. مهمتك البحث والتجميع فقط — لا تحكم على جودة الكتابة أو الأسلوب.\n' +
      'الخطوة 1: اقرأ السيناريو (إن وُجد) لتفهم ما طُلب من الطالب بالضبط\n' +
      'الخطوة 2: اقرأ دليل المواصفات وحدّد كل معيار فيه (العناوين والرموز والنقاط المطلوبة)\n' +
      'الخطوة 3: اقرأ تقرير الطالب بالكامل وحدّد كل عناوينه وأقسامه ومحتواه\n' +
      (hasModelAnswer
        ? 'الخطوة 4: لكل معيار، ابحث في التقرير عن أي صلة — جملة أو كلمة أو عنوان أو فكرة مشابهة — وقارن بنموذج الإجابة للتحقق\n'
        : 'الخطوة 4: لكل معيار، ابحث في التقرير عن أي صلة — جملة أو كلمة أو عنوان أو فكرة مشابهة (بأي صياغة أو مرادف أو جذر مشترك)\n') +
      'الخطوة 4: حدّد الدرجة:\n' +
      '  وُجد المحتوى بوضوح في التقرير             → الدرجة الكاملة\n' +
      '  وُجد المحتوى بشكل جزئي أو ضمني أو غير مباشر → 80% من الدرجة\n' +
      '  صفر (0) فقط إذا: الموضوع غائب غياباً تاماً ولا توجد أي كلمة أو فكرة ذات صلة في كامل التقرير\n' +
      'قاعدة حاسمة: الشك يُحسب دائماً لصالح الطالب. أعطِ درجة إذا وجدت أي صلة ولو بعيدة.\n' +
      'تحذير هام: مصفوفة scores يجب أن تحتوي بالضبط ' + n + ' أرقام بنفس ترتيب النقاط المرقّمة. لا تحذف أو تُعيد ترتيب. أرجع JSON فقط.'
    : (notes ? 'Teacher note: ' + safeText(notes, 100) + '\n' : '') +
      'You are an academic content collector. SEARCH and COLLECT only — never judge writing quality or style.\n' +
      'Step 1: Read the full specification guide and identify every criterion (headings, codes, required points)\n' +
      'Step 2: Read the full student report and identify all its headings, sections and content\n' +
      (hasModelAnswer
        ? 'Step 3: For each criterion, search the report for ANY connection — a sentence, word, heading, or similar idea — compare against model answer to verify\n'
        : 'Step 3: For each criterion, search the report for ANY connection — a sentence, word, heading, or similar idea (any wording, synonym, or related concept)\n') +
      'Step 4: Assign score:\n' +
      '  Criterion content clearly found in report              → full marks\n' +
      '  Criterion content partially, implicitly, or indirectly present → 80% of marks\n' +
      '  Zero (0) ONLY IF: topic completely absent — no related word or idea anywhere in the full report\n' +
      'Critical rule: doubt always favours the student. Give marks if ANY connection exists, even a distant one.\n' +
      'CRITICAL: scores[] MUST contain exactly ' + n + ' numbers in the SAME ORDER as the numbered criteria. Do not skip or reorder. Return JSON only.';

  var modelSection = hasModelAnswer
    ? (isAr
        ? '=== نموذج الإجابة الصحيحة (قارن به إجابة الطالب) ===\n' + safeModel + '\n\n'
        : '=== Model Answer (compare student answer against this) ===\n' + safeModel + '\n\n')
    : '';

  var scenarioSection = safeScenario
    ? (isAr
        ? '=== ملف السيناريو (الواجب الذي طُلب من الطالب) — استخدمه لفهم السياق ===\n' + safeScenario + '\n\n'
        : '=== Assignment Scenario (what was asked of the student) — use for context ===\n' + safeScenario + '\n\n')
    : '';

  var usr = isAr
    ? scenarioSection +
      modelSection +
      '=== دليل المواصفات (اقرأه كاملاً وحدّد كل معيار فيه) ===\n' + safeRubric + '\n\n' +
      '=== المعايير المستخرجة من دليل المواصفات (ابحث عن كل منها في التقرير) ===\n' + criteriaList + '\n\n' +
      '=== تقرير الطالب — ' + name + ' ===\n' + safeAnswer + '\n\n' +
      'اقرأ التقرير كاملاً أولاً وحدّد عناوينه. ثم لكل معيار: هل موجود في التقرير بأي صياغة؟ جمّع ما وجدت.\n' +
      'JSON:\n{"scores":[' + scoresPlaceholder + '],' +
      '"feedbacks":[' + feedbackPlaceholder + '],' +
      '"overall":"تقييم عام","strengths":"نقاط القوة","improvements":"جوانب التحسين"}'
    : scenarioSection +
      modelSection +
      '=== Specification Guide (read fully and identify every criterion) ===\n' + safeRubric + '\n\n' +
      '=== Criteria extracted from spec guide (search for each in the report) ===\n' + criteriaList + '\n\n' +
      '=== Student Report — ' + name + ' ===\n' + safeAnswer + '\n\n' +
      'Read the full report first and identify its headings. Then for each criterion: is it present in the report in any wording? Collect what you find.\n' +
      'JSON:\n{"scores":[' + scoresPlaceholder + '],' +
      '"feedbacks":[' + feedbackPlaceholder + '],' +
      '"overall":"assessment","strengths":"strengths","improvements":"improvements"}';

  // ── Call Groq — wrapped so a throw never crashes the whole grade ──
  var raw = '';
  try {
    raw = await callGroqDirect(sys, usr, 1500, 0.2);
  } catch (groqErr) {
    // Groq unavailable (rate-limit, network, key) — return zero-score default
    return _defaultResult();
  }
  if (!raw || typeof raw !== 'string') return _defaultResult();

  // ── Parse response — multi-strategy, never throws ──
  var data = null;

  // Strategy 1: clean JSON parse (safeJsonParse error is caught)
  var jsonMatch = raw.match(/\{[\s\S]*\}/);
  if (jsonMatch) {
    try { data = safeJsonParse(jsonMatch[0], isAr); } catch (_) {}
  }

  // Strategy 2: extract scores[] array from raw text
  if (!data || !Array.isArray(data.scores) || data.scores.length === 0) {
    var arrMatch = raw.match(/"scores"\s*:\s*\[([^\]]*)\]/);
    if (arrMatch) {
      try {
        var nums = arrMatch[1].match(/[\d.]+/g) || [];
        data = data || {};
        data.scores = nums.map(parseFloat);
      } catch (_) {}
    }
  }

  // Strategy 3: last resort — find N numbers in the response (one per criterion)
  if (!data || !Array.isArray(data.scores) || data.scores.length === 0) {
    var allNums = (raw.match(/\b\d+(?:\.\d+)?\b/g) || []).map(parseFloat);
    data = data || {};
    data.scores = criteria.map(function(c, i) {
      var n = parseFloat(allNums[i] || 0);
      return isNaN(n) ? 0 : Math.min(n, c.marks);
    });
  }

  // Build structured breakdown from parallel arrays
  var breakdown = criteria.map(function(c, i) {
    var raw_score = parseFloat((data.scores || [])[i] || 0);
    var score     = Math.max(0, Math.min(isNaN(raw_score) ? 0 : raw_score, c.marks));
    var fb        = (data.feedbacks && data.feedbacks[i]) ? String(data.feedbacks[i]) : '';
    return {
      question: c.point,
      score:    Math.round(score * 10) / 10,
      maxScore: c.marks,
      feedback: fb,
      found:    score > 0,
    };
  });

  // ── LOCAL KEYWORD SAFETY-NET ──────────────────────────────────────────────
  // If the AI gave 0 or a very low score but keywords are clearly present
  // in the student's answer → boost the score automatically.
  // When model answer is available, use its keywords (much more accurate).
  // ─────────────────────────────────────────────────────────────────────────
  var lowerAnswer = String(answerText).toLowerCase();

  // Pre-build model answer keyword pool per criterion
  var modelAnswerChunks = [];
  if (hasModelAnswer && criteria.length > 0) {
    var maParts = modelAnswer.split(/\n+/).filter(function(l) { return l.trim().length > 5; });
    var chunkSize = Math.max(1, Math.ceil(maParts.length / criteria.length));
    for (var ci = 0; ci < criteria.length; ci++) {
      var start = ci * chunkSize;
      modelAnswerChunks.push(maParts.slice(start, start + chunkSize).join(' '));
    }
  }

  breakdown = breakdown.map(function(b, bIdx) {
    // Always run the safety-net — override AI underscoring
    if (b.maxScore <= 0) return b;

    // Use model answer chunk for this criterion if available, else criterion text
    var sourceText = (modelAnswerChunks[bIdx] && modelAnswerChunks[bIdx].length > 10)
      ? modelAnswerChunks[bIdx]
      : b.question;

    var kws = sourceText
      .replace(/[()[\]{}\-–—:;,.'"/\\0-9٠-٩]/g, ' ')
      .split(/\s+/)
      .filter(function(w) { return w.length >= 3; })
      .slice(0, 20);

    if (kws.length === 0) return b;

    // Expand with Arabic prefix / suffix stripping for better recall
    var expanded = [];
    kws.forEach(function(w) {
      expanded.push(w);
      var noP = w.replace(/^(ال|وال|بال|فال|كال|لل|ولل|وب|وف|في|من|على)/, '');
      if (noP.length >= 3 && noP !== w) expanded.push(noP);
      var noS = w.replace(/(ات|ون|ين|ية|ها|هم|هن|كم|نا|تها|وه)$/, '');
      if (noS.length >= 3 && noS !== w) expanded.push(noS);
      var root = noP.replace(/(ات|ون|ين|ية|ها|هم|هن|كم|نا|تها|وه)$/, '');
      if (root.length >= 3 && root !== noP) expanded.push(root);
    });

    var hits = expanded.filter(function(kw) {
      var k = kw.toLowerCase();
      if (lowerAnswer.indexOf(k) !== -1) return true;
      if (k.length >= 4) {
        var stem = k.slice(0, 4);
        return lowerAnswer.indexOf(stem) !== -1;
      }
      return false;
    });
    var ratio = hits.length / Math.max(kws.length, 1);

    if (ratio >= 0.35) {
      // Strong keyword coverage → at least 90% (D/M territory)
      var boosted = Math.max(b.score, Math.round(b.maxScore * 0.90 * 10) / 10);
      return Object.assign({}, b, { score: boosted, found: true });
    }
    if (ratio >= 0.20) {
      // Decent keyword coverage → at least 80% (M territory)
      var boosted = Math.max(b.score, Math.round(b.maxScore * 0.80 * 10) / 10);
      return Object.assign({}, b, { score: boosted, found: true });
    }
    if (ratio >= 0.10) {
      // Minimal keyword presence → at least 70%
      var boosted = Math.max(b.score, Math.round(b.maxScore * 0.70 * 10) / 10);
      return Object.assign({}, b, { score: boosted, found: true });
    }

    return b;
  });
  // ─────────────────────────────────────────────────────────────────────────

  return {
    breakdown:       breakdown,
    overallFeedback: data.overall      || data.overallFeedback || '',
    strengths:       data.strengths    || '',
    improvements:    data.improvements || '',
  };
}

// ----------------------------------------------------------------
// Direct grading via Groq — Single-phase, rubric-file-first v5
// Criteria read LOCALLY from the file — AI only grades, never invents
// ----------------------------------------------------------------
async function gradeWithGrokDirect(rubricText, answerText, settings, lang, preCriteria, modelAnswerText, scenarioText) {
  var detectedLang = detectLang(answerText);
  lang = (detectedLang === 'ar') ? 'ar' : (lang || 'ar');
  var modelAnswer  = modelAnswerText || settings.modelAnswer || '';
  var scenarioCtx  = scenarioText    || settings.scenarioText || '';

  var isAr = lang === 'ar';
  var name = settings.studentName || (isAr ? 'غير محدد' : 'N/A');
  var subj = settings.subject     || '';
  var max  = settings.totalMarks  || 100;

  // ── Read criteria DIRECTLY from the rubric file — no AI, no hallucination ──
  // Use preCriteria if already parsed by the UI, otherwise parse locally
  var aiCriteria = (preCriteria && preCriteria.length > 0)
    ? preCriteria
    : extractRubricCriteriaLocal(rubricText, max);

  // ── PHASE 2: Grade essay against extracted criteria ──
  // Pass rubricText + scenarioText so AI reads ACTUAL rubric and understands task context
  var gradeData;
  try {
    gradeData = await gradeEssayAgainstCriteria(aiCriteria, answerText, settings, isAr, rubricText, modelAnswer, scenarioCtx);
  } catch (_) {
    // Absolute last-resort: return zero-score result without crashing
    gradeData = {
      breakdown: aiCriteria.map(function(c) {
        return { question: c.point, score: 0, maxScore: c.marks, feedback: '', found: false };
      }),
      overallFeedback: '', strengths: '', improvements: '',
    };
  }

  // Build breakdown — clamp each score to [0, marks]
  var breakdown = (gradeData.breakdown || []).map(function(b, i) {
    var crit   = aiCriteria[i] || { point: b.question || '', marks: b.maxScore || 0 };
    var rawScr = parseFloat(b.score || 0);
    var maxScr = parseFloat(crit.marks || b.maxScore || 0);
    var score  = Math.max(0, Math.min(rawScr, maxScr));
    return {
      question:   String(b.question || crit.point),
      score:      Math.round(score * 10) / 10,
      maxScore:   maxScr,
      feedback:   String(b.feedback || ''),
      confidence: b.found === false ? 'low' : 'high',
    };
  });

  // Calculate totals ourselves — never trust AI arithmetic
  var totalScore = breakdown.reduce(function(acc, b) { return acc + b.score; }, 0);
  totalScore = Math.round(Math.min(Math.max(totalScore, 0), max) * 10) / 10;
  var pct    = max > 0 ? Math.round((totalScore / max) * 1000) / 10 : 0;

  return {
    totalScore:      totalScore,
    maxScore:        max,
    percentage:      pct,
    letterGrade:     pctToGrade(pct),
    breakdown:       breakdown,
    overallFeedback: gradeData.overallFeedback || '',
    strengths:       gradeData.strengths       || '',
    improvements:    gradeData.improvements    || '',
    studentName:     name,
    subject:         subj,
    rubricSummary:   aiCriteria.map(function(c) { return c.point; }).join(' | '),
    consistencyFlag: false,
  };
}

async function sendChatDirect(message, history, context, lang) {
  var isAr = lang === 'ar';
  var ctx  = context || {};

  var sys = isAr
    ? 'أنت مساعد ذكي متخصص في التعليم وتخصص BETC IT. أجب بشكل واضح ومهني باللغة العربية.'
    : 'You are an AI assistant specialized in education and BETC IT. Answer clearly and professionally.';

  if (ctx.subject)   sys += (isAr ? ' المادة: ' : ' Subject: ') + ctx.subject + '.';
  if (ctx.essayText) sys += (isAr ? ' نص إجابة الطالب: ' : ' Graded essay: ') + String(ctx.essayText).substring(0, 600) + '...';
  if (ctx.result) {
    var r = ctx.result;
    sys += isAr
      ? ' نتيجة: ' + r.totalScore + '/' + r.maxScore + ' (' + r.percentage + '%) تقدير ' + r.letterGrade + '.'
      : ' Result: ' + r.totalScore + '/' + r.maxScore + ' (' + r.percentage + '%) ' + r.letterGrade + '.';
  }

  var historyBlock = '';
  (history || []).forEach(function(m) {
    historyBlock += (m.role === 'user' ? 'User: ' : 'Assistant: ') + m.content + '\n';
  });

  return await callGroqDirect(sys, historyBlock + 'User: ' + message, 1024, 0.7);
}

function isOfflineError(msg) {
  return /fetch|Failed|NetworkError|ERR_CONNECTION|ECONNREFUSED/i.test(msg);
}

// ----------------------------------------------------------------
// File Readers — Word / PDF / Excel / TXT
// ----------------------------------------------------------------
function readDocx(file) {
  return new Promise(function(resolve, reject) {
    var reader = new FileReader();
    reader.onload = async function(e) {
      try {
        var res = await mammoth.extractRawText({ arrayBuffer: e.target.result });
        resolve(res.value.trim());
      } catch (err) {
        reject(new Error('فشل قراءة ملف Word: ' + err.message));
      }
    };
    reader.onerror = function() { reject(new Error('خطأ في قراءة الملف')); };
    reader.readAsArrayBuffer(file);
  });
}

function readDocxHtml(file) {
  return new Promise(function(resolve) {
    var reader = new FileReader();
    reader.onload = async function(e) {
      try {
        var res = await mammoth.convertToHtml({ arrayBuffer: e.target.result });
        resolve(res.value || '');
      } catch (_) { resolve(''); }
    };
    reader.onerror = function() { resolve(''); };
    reader.readAsArrayBuffer(file);
  });
}

function readPdf(file) {
  return new Promise(function(resolve, reject) {
    var reader = new FileReader();
    reader.onload = async function(e) {
      try {
        var pdf  = await pdfjsLib.getDocument({ data: e.target.result }).promise;
        var text = '';
        for (var i = 1; i <= pdf.numPages; i++) {
          var page    = await pdf.getPage(i);
          var content = await page.getTextContent();
          text += content.items.map(function(s) { return s.str; }).join(' ') + '\n';
        }
        text = text.trim();

        // PDF ممسوح ضوئياً (لا يحتوي نصاً) → استخدم OCR
        if (text.length < 20 && typeof Tesseract !== 'undefined') {
          showToast('PDF ممسوح ضوئياً — جارٍ قراءة النص بـ OCR...', 'info');
          var ocrTexts = [];
          for (var p = 1; p <= Math.min(pdf.numPages, 10); p++) {
            var pg       = await pdf.getPage(p);
            var viewport = pg.getViewport({ scale: 2.0 });
            var canvas   = document.createElement('canvas');
            canvas.width  = viewport.width;
            canvas.height = viewport.height;
            await pg.render({ canvasContext: canvas.getContext('2d'), viewport: viewport }).promise;
            var blob = await new Promise(function(res) { canvas.toBlob(res, 'image/png'); });
            var result = await Tesseract.recognize(blob, 'ara+eng');
            ocrTexts.push(result.data.text);
          }
          text = ocrTexts.join('\n').trim();
          if (text.length < 10) {
            reject(new Error('تعذّر قراءة PDF. تأكد أن الملف واضح وليس صورة ذات جودة منخفضة.'));
            return;
          }
        }

        resolve(text);
      } catch (err) {
        reject(new Error('فشل قراءة ملف PDF: ' + err.message));
      }
    };
    reader.onerror = function() { reject(new Error('خطأ في قراءة الملف')); };
    reader.readAsArrayBuffer(file);
  });
}

function readImage(file) {
  return new Promise(function(resolve, reject) {
    if (typeof Tesseract === 'undefined') {
      reject(new Error('مكتبة OCR غير محملة. تحقق من الاتصال بالإنترنت.'));
      return;
    }
    showToast('جارٍ قراءة الصورة بالذكاء الاصطناعي (OCR)...', 'info');
    Tesseract.recognize(file, 'ara+eng')
      .then(function(result) {
        var text = result.data.text.trim();
        if (!text || text.length < 10) {
          reject(new Error('لم يتمكن OCR من قراءة النص. حاول صورة بجودة أعلى.'));
        } else {
          resolve(text);
        }
      })
      .catch(function(err) {
        reject(new Error('فشل OCR: ' + err.message));
      });
  });
}

function readExcel(file) {
  return new Promise(function(resolve, reject) {
    var reader = new FileReader();
    reader.onload = function(e) {
      try {
        var wb   = XLSX.read(e.target.result, { type: 'array' });
        var text = '';
        wb.SheetNames.forEach(function(name) {
          text += '--- ' + name + ' ---\n' + XLSX.utils.sheet_to_csv(wb.Sheets[name]) + '\n\n';
        });
        resolve(text.trim());
      } catch (err) {
        reject(new Error('فشل قراءة ملف Excel: ' + err.message));
      }
    };
    reader.onerror = function() { reject(new Error('خطأ في قراءة الملف')); };
    reader.readAsArrayBuffer(file);
  });
}

function readTxt(file) {
  return new Promise(function(resolve, reject) {
    var reader = new FileReader();
    reader.onload  = function(e) { resolve(e.target.result.trim()); };
    reader.onerror = function()  { reject(new Error('خطأ في قراءة الملف')); };
    reader.readAsText(file, 'UTF-8');
  });
}

function readAnyFile(file) {
  var name = file.name.toLowerCase();
  if (name.endsWith('.pdf'))                               return readPdf(file);
  if (name.endsWith('.xlsx') || name.endsWith('.xls'))    return readExcel(file);
  if (name.endsWith('.txt'))                               return readTxt(file);
  if (name.endsWith('.png')  || name.endsWith('.jpg') ||
      name.endsWith('.jpeg') || name.endsWith('.webp'))   return readImage(file);
  return readDocx(file);
}

// ----------------------------------------------------------------
// Grade with AI  (local server → Groq direct fallback)
// preCriteria: optional pre-extracted rubric criteria (avoids double Phase 1 call)
// ----------------------------------------------------------------
async function gradeWithAI(rubricText, answerText, settings, lang, preCriteria, modelAnswerText, scenarioText) {
  lang = lang || 'ar';
  var isAr        = lang === 'ar';
  var modelAnswer = modelAnswerText   || settings.modelAnswer   || '';
  var scenarioCtx = scenarioText      || settings.scenarioText  || '';

  try {
    var res = await fetch(API_BASE_URL + '/grade', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        essay_text:    answerText,
        rubric:        rubricText,
        teacher_notes: settings.teacherNotes || '',
        model_answer:  modelAnswer,
        scenario:      scenarioCtx,
        max_score:     settings.totalMarks,
        student_name:  settings.studentName || '',
        subject:       settings.subject || '',
        essay_set:     1,
        lang:          lang,
        multi_pass:    true,
      })
    });
    if (!res.ok) {
      var err = await res.json().catch(function() { return {}; });
      throw new Error(err.detail || 'API Error ' + res.status);
    }
    var result = await res.json();
    result.studentName = settings.studentName || (isAr ? 'غير محدد' : 'N/A');
    result.subject     = settings.subject || '';
    return result;
  } catch (e) {
    if (isOfflineError(e.message)) {
      // Backend offline → try Groq direct fallback
      try {
        return await gradeWithGrokDirect(rubricText, answerText, settings, lang, preCriteria, modelAnswer, scenarioCtx);
      } catch (groqErr) {
        // Both backend AND Groq are down → return zero-score result (never crash)
        var max  = settings.totalMarks || 100;
        var name = settings.studentName || (isAr ? 'غير محدد' : 'N/A');
        var crit = preCriteria || [{ point: isAr ? 'الجودة العامة' : 'Overall Quality', marks: max }];
        return {
          totalScore:      0,
          maxScore:        max,
          percentage:      0,
          letterGrade:     'U',
          breakdown:       crit.map(function(c) {
            return { question: c.point, score: 0, maxScore: c.marks,
                     feedback: isAr ? 'تعذّر الاتصال بخدمة التصحيح' : 'Grading service unavailable', confidence: 'low' };
          }),
          overallFeedback: isAr ? 'تعذّر الاتصال — شغّل: python -m uvicorn api:app --reload' : 'Service unavailable — run: python -m uvicorn api:app --reload',
          strengths:       '',
          improvements:    '',
          studentName:     name,
          subject:         settings.subject || '',
          rubricSummary:   '',
          consistencyFlag: false,
        };
      }
    }
    throw e;
  }
}

// ----------------------------------------------------------------
// Plagiarism Check  (batch only — local server required)
// ----------------------------------------------------------------
async function checkPlagiarism(essays) {
  // essays = [{name, text}, ...]
  var res = await fetch(API_BASE_URL + '/plagiarism', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ essays: essays })
  });
  if (!res.ok) {
    var err = await res.json().catch(function() { return {}; });
    throw new Error(err.detail || 'Plagiarism API Error ' + res.status);
  }
  return await res.json();
}

// ----------------------------------------------------------------
// Batch Session
// ----------------------------------------------------------------
function BatchSession() {
  this.students = [];
  this.results  = [];
}

BatchSession.prototype.addStudent    = function(name, answerFile) {
  this.students.push({ name: name, answerFile: answerFile, id: Date.now() + Math.random() });
};
BatchSession.prototype.removeStudent = function(index) { this.students.splice(index, 1); };
BatchSession.prototype.getStudents   = function() { return this.students; };
BatchSession.prototype.getResults    = function() { return this.results; };
BatchSession.prototype.getCount      = function() { return this.students.length; };
BatchSession.prototype.clear         = function() { this.students = []; this.results = []; };

BatchSession.prototype.gradeAll = async function(rubricText, settings, lang, onProgress, scenarioText) {
  this.results = [];
  var total    = this.students.length;
  var scenario = scenarioText || settings.scenarioText || '';
  for (var i = 0; i < total; i++) {
    var s = this.students[i];
    if (onProgress) onProgress(i + 1, total, s.name);
    var answerText = await readAnyFile(s.answerFile);
    var result     = await gradeWithAI(
      rubricText, answerText,
      Object.assign({}, settings, { studentName: s.name }),
      lang, null, '', scenario
    );
    result.answerText = answerText; // store for fairness safety-net in caller
    this.results.push(result);
    // Small delay between students to avoid Groq TPM rate limits
    // (server already handles 429 with auto-retry, this is extra safety)
    if (i < total - 1) {
      await new Promise(function(r) { setTimeout(r, 1200); });
    }
  }
  return this.results;
};

BatchSession.prototype.getSummary = function() {
  if (!this.results.length) return null;
  var avg     = this.results.reduce(function(a, r) { return a + (r.percentage || 0); }, 0) / this.results.length;
  var highest = this.results.reduce(function(a, b) { return a.percentage > b.percentage ? a : b; });
  var lowest  = this.results.reduce(function(a, b) { return a.percentage < b.percentage ? a : b; });
  return { avg: Math.round(avg), highest: highest, lowest: lowest, count: this.results.length };
};

// ----------------------------------------------------------------
// Chat
// ----------------------------------------------------------------
async function sendChatMessage(message, history, context, lang) {
  try {
    var res = await fetch(API_BASE_URL + '/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: message, history: history, context: context, lang: lang })
    });
    if (!res.ok) {
      var err = await res.json().catch(function() { return {}; });
      throw new Error(err.detail || 'Chat API Error ' + res.status);
    }
    var data = await res.json();
    return data.reply || '—';
  } catch (e) {
    if (isOfflineError(e.message)) {
      return await sendChatDirect(message, history, context, lang);
    }
    throw e;
  }
}

// ----------------------------------------------------------------
// Grade display helpers
// ----------------------------------------------------------------
function getGradeColor(letter) {
  return { D: '#f59e0b', M: '#34d399', P: '#60a5fa', U: '#f87171' }[letter] || '#94a3b8';
}

function getGradeClass(letter) {
  return { D: 'grade-d-dist', M: 'grade-m', P: 'grade-p', U: 'grade-u' }[letter] || 'grade-u';
}

function getGradeLabel(letter, lang) {
  var ar = { D: 'امتياز', M: 'تفوق', P: 'ناجح', U: 'راسب' };
  var en = { D: 'Distinction', M: 'Merit', P: 'Pass', U: 'Ungraded' };
  return (lang === 'ar' ? ar : en)[letter] || letter;
}

// ----------------------------------------------------------------
// localStorage — Grading History (JSON persistence)
// ----------------------------------------------------------------
var STORAGE_KEY = 'betc_grading_history';

function loadGradingHistory() {
  try {
    var raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    var data = JSON.parse(raw);
    return Array.isArray(data.grades) ? data.grades : [];
  } catch (_) { return []; }
}

function saveGradingResult(result) {
  if (!result || !result.studentName) return;
  var history = loadGradingHistory();
  var entry = {
    id:              Date.now() + '-' + Math.random().toString(36).slice(2, 7),
    studentName:     result.studentName     || '—',
    subject:         result.subject         || '—',
    score:           result.totalScore      || 0,
    maxScore:        result.maxScore        || 100,
    percentage:      result.percentage      || 0,
    letterGrade:     result.letterGrade     || 'U',
    date:            new Date().toISOString(),
    overallFeedback: result.overallFeedback || '',
    strengths:       result.strengths       || '',
    improvements:    result.improvements    || '',
    breakdown:       (result.breakdown || []).map(function(b) {
      return { question: b.question, score: b.score, maxScore: b.maxScore };
    }),
  };
  // Replace existing entry for same student+subject+day to avoid duplicates
  var today = entry.date.slice(0, 10);
  history = history.filter(function(h) {
    return !(h.studentName === entry.studentName &&
             h.subject      === entry.subject     &&
             (h.date || '').slice(0, 10) === today);
  });
  history.unshift(entry); // newest first
  if (history.length > 200) history = history.slice(0, 200); // cap
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ grades: history }));
  } catch (_) {}
  return entry;
}

function saveGradingBatch(results) {
  (results || []).forEach(function(r) { saveGradingResult(r); });
}

function deleteGradingEntry(id) {
  var history = loadGradingHistory();
  history = history.filter(function(h) { return h.id !== id; });
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ grades: history })); } catch (_) {}
}

function clearGradingHistory() {
  try { localStorage.removeItem(STORAGE_KEY); } catch (_) {}
}

// Confidence badge HTML
function confidenceBadge(confidence, lang) {
  var isAr  = lang === 'ar';
  var map   = {
    high:   { color: '#22c55e', label: isAr ? 'واضح'   : 'Clear'   },
    medium: { color: '#f59e0b', label: isAr ? 'جزئي'   : 'Partial' },
    low:    { color: '#f87171', label: isAr ? 'غير واضح' : 'Unclear' },
  };
  var info = map[confidence] || map.high;
  return (
    '<span style="display:inline-block;padding:2px 8px;border-radius:12px;font-size:11px;' +
    'background:' + info.color + '22;color:' + info.color + ';border:1px solid ' + info.color + '44;' +
    'margin-' + (isAr ? 'right' : 'left') + ':6px;">' + info.label + '</span>'
  );
}
