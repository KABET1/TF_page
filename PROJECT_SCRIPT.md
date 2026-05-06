# سكربت مشروع TF BETC AI — وثيقة تفصيلية شاملة
> وثيقة مرجعية كاملة للمشروع — مُعدَّة لتقرير AI تفصيلي

---

## 1. نظرة عامة على المشروع (Project Overview)

**اسم المشروع:** TF BETC AI — منصة إدارة طلاب ذكية  
**النوع:** تطبيق ويب (Web Application) — Frontend فقط + Backend Python محلي  
**الهدف الأساسي:** بناء نظام متكامل لإدارة طلاب تخصص تقنية المعلومات (BETC IT) مع مساعد ذكاء اصطناعي يصحّح مقالات الطلاب ويعطي تغذية راجعة تفصيلية  
**المستخدم المستهدف:** المدرّس/الأستاذ فقط — النظام مقيّد بتسجيل دخول  
**اللغات:** ثنائي اللغة كامل (عربي RTL + إنجليزي LTR)  
**الحالة:** نظام عامل بالكامل  

---

## 2. البنية التقنية الكاملة (Full Technical Architecture)

```
┌─────────────────────────────────────────────────────────────────┐
│                        المستخدم (المدرّس)                        │
└────────────────────────────────┬────────────────────────────────┘
                                 │ Browser
          ┌──────────────────────▼──────────────────────┐
          │              FRONTEND (HTML/CSS/JS)          │
          │  6 صفحات HTML + CSS موحّد + 7 ملفات JS       │
          │  Font: Cairo (AR) + Inter (EN)               │
          │  Icons: Font Awesome 6.4                     │
          └───────────────┬──────────────┬──────────────┘
                          │              │
             ┌────────────▼───┐    ┌─────▼──────────────┐
             │  Firebase       │    │  Local Python API   │
             │  (Firestore +   │    │  FastAPI v7.0       │
             │  Storage +      │    │  Port 8000          │
             │  Auth)          │    │  localhost only      │
             └────────────────┘    └─────────────────────┘
                                          │
                          ┌───────────────▼────────────────┐
                          │        AI Engine (محلي)         │
                          │  - ML Ensemble (QWK=0.8983)    │
                          │  - Semantic Scorer (MiniLM)    │
                          │  - Feedback Engine (AR/EN)     │
                          │  - Groq API (Llama 3.1 8B)     │
                          └────────────────────────────────┘
```

---

## 3. هيكل الملفات (File Structure)

```
TF/
├── index.html              # الصفحة الرئيسية
├── login.html              # تسجيل دخول الأستاذ
├── students.html           # إدارة الطلاب
├── grades.html             # سجل العلامات
├── ai-assistant.html       # المساعد الذكي (أهم صفحة)
├── support.html            # الدعم الفني
│
├── css/
│   └── style.css           # ملف CSS موحّد لجميع الصفحات (~1200 سطر)
│
├── js/
│   ├── ai-assistant.js     # محرك AI الرئيسي (~800 سطر)
│   ├── firebase-config.js  # إعداد Firebase
│   ├── auth.js             # نظام المصادقة
│   ├── students.js         # CRUD الطلاب
│   ├── grades.js           # منطق العلامات
│   ├── i18n.js             # نظام الترجمة
│   └── config.js           # إعدادات عامة
│
└── ai-model/               # Backend Python
    ├── api.py              # FastAPI Server (المدخل الرئيسي)
    ├── rubric_scorer.py    # تحليل دليل المواصفات دلالياً
    ├── feedback_engine.py  # توليد التغذية الراجعة
    ├── feature_selector.py # مختار ميزات النموذج
    ├── 1_explore_data.py   # استكشاف البيانات
    ├── 2_prepare_data.py   # تحضير 19 ميزة نصية
    ├── 3_train_model.py    # تدريب Ensemble Model
    ├── 4_evaluate.py       # تقييم النموذج
    └── download_models.py  # تحميل sentence-transformers
```

---

## 4. الصفحات التفصيلية (Pages — Detailed)

---

### 4.1 الصفحة الرئيسية `index.html`

**الوظيفة:** بوابة المنصة وعرض المعلومات العامة

**المكوّنات:**
| المكوّن | التفاصيل |
|---------|-----------|
| Navbar | شعار + 6 روابط + زر الوضع الليلي + زر اللغة + زر خروج + hamburger |
| Hero Section | عنوان المنصة + وصف + زرّي CTA (عرض الطلاب / العلامات) |
| Stats Bar | 4 أرقام ديناميكية: عدد الطلاب، العلامات، المواد (12+)، السنوات (2) |
| About Platform | 4 بطاقات: إدارة الطلاب، تتبع العلامات، وصول آمن، ثنائي اللغة |
| About BETC IT | نص تعريفي + قائمة مميزات + visual card |
| Grades System | 4 بطاقات: D امتياز (100%)، M تفوق (80-99%)، P ناجح (60-79%)، U راسب (<60%) |
| Toast | نظام إشعارات سريعة (نجاح/خطأ) |

**البيانات الديناميكية:**
- عدد الطلاب: من Firebase `collection('students')` → `getCountFromServer`
- عدد العلامات: من Firebase `collection('grades')` → `getCountFromServer`

**التقنيات:** Firebase Firestore، ES Modules، i18n

---

### 4.2 صفحة تسجيل الدخول `login.html`

**الوظيفة:** مصادقة المدرّس — النظام مقيّد بالمدرّس فقط

**المكوّنات:**
| المكوّن | التفاصيل |
|---------|-----------|
| Login Card | بطاقة مركزية بشعار + حقل بريد + حقل كلمة مرور |
| Error Alert | رسالة خطأ تظهر عند فشل تسجيل الدخول |
| Submit Button | يتحوّل إلى spinner أثناء المعالجة |
| Back Link | رابط للعودة للرئيسية |

**المنطق:**
- `login(email, password)` → Firebase Authentication
- عند النجاح: toast ثم redirect لـ `index.html` بعد 800ms
- عند الفشل: alert يظهر مع رسالة "بيانات غير صحيحة"

**Auth Flow:**
```
المدرّس → بريد + كلمة مرور → Firebase Auth
→ نجاح → applyAuthUI(true) → إظهار أزرار الإدارة في جميع الصفحات
→ فشل → رسالة خطأ
```

---

### 4.3 صفحة الطلاب `students.html`

**الوظيفة:** إدارة كاملة (CRUD) لبيانات الطلاب

**المكوّنات:**
| المكوّن | التفاصيل |
|---------|-----------|
| Page Header | عنوان + زر "إضافة طالب" (يظهر للمدرّس فقط) |
| Search Box | بحث فوري بالاسم العربي/الإنجليزي أو الرقم الجامعي |
| Students Grid | شبكة بطاقات (student-card) — responsive |
| Student Card | صورة الطالب (أو avatar placeholder) + اسم + رقم جامعي + أزرار تعديل/حذف |
| Add/Edit Modal | نموذج: اسم عربي + اسم إنجليزي + رقم جامعي + رفع صورة مع preview |
| Loading Spinner | يظهر أثناء جلب البيانات |

**بيانات كل طالب:**
```javascript
{
  id: "firebase_doc_id",
  name: "اسم عربي",
  nameEn: "English Name",
  studentNumber: "12345",
  photoURL: "https://firebase-storage-url..."
}
```

**العمليات:**
- `listenStudents()` → Firestore real-time listener
- `addStudent(data, photoFile)` → رفع صورة لـ Firebase Storage + Firestore
- `updateStudent(id, data, photoFile, oldPhotoURL)` → تحديث + حذف صورة قديمة
- `deleteStudent(id, photoURL)` → حذف من Firestore + Storage

**الصلاحيات:** أزرار التعديل/الحذف تظهر فقط عندما `isAdmin = true`

---

### 4.4 صفحة العلامات `grades.html`

**الوظيفة:** عرض وإدارة سجل نتائج التصحيح + تقارير AI

**المكوّنات:**
| المكوّن | التفاصيل |
|---------|-----------|
| Page Header | عنوان + زر "إضافة يدوياً" + زر "مسح الكل" |
| Toolbar | بحث نصي + فلتر بالمادة + فلتر بالتقدير (D/M/P/U) |
| Stats Bar | 6 بطاقات: إجمالي، معدل النسبة، عدد D/M/P/U |
| Grades Table | 7 أعمدة: الطالب، المادة، العلامة، التقدير، التاريخ، التقرير، حذف |
| Progress Bar | شريط ملوّن داخل خانة العلامة |
| Report Button | زر "تقرير" يفتح modal تفصيلي |
| Empty State | رسالة + رابط للمساعد الذكي عند عدم وجود علامات |
| Manual Add Modal | نموذج: اسم + مادة + علامة + علامة كاملة + تاريخ |
| AI Report Modal | تقرير كامل: علامة + نسبة + تقدير + تفصيل per criterion + strengths + improvements |

**نظام التقديرات:**
| التقدير | الرمز | النسبة | اللون |
|---------|-------|--------|-------|
| امتياز | D | 80%+ | ذهبي #f59e0b |
| تفوق | M | 55-79% | أخضر #34d399 |
| ناجح | P | 35-54% | أزرق #60a5fa |
| راسب | U | <35% | أحمر #f87171 |

**التخزين:** `localStorage` بمفتاح `betc_grading_history`
```javascript
{
  grades: [
    {
      id: "timestamp-random",
      studentName: "اسم الطالب",
      subject: "المادة",
      score: 75,
      maxScore: 100,
      percentage: 75,
      letterGrade: "M",
      date: "2026-05-05",
      overallFeedback: "نص تقييم AI",
      strengths: "نقاط القوة",
      improvements: "نقاط التحسين",
      breakdown: [
        { question: "نص المعيار", score: 8, maxScore: 10, feedback: "..." }
      ]
    }
  ]
}
```

**الاستماع للتغييرات:** `window.addEventListener('storage')` — يتحدّث تلقائياً عند إضافة علامة من صفحة المساعد الذكي

**Report Modal — ما يعرضه:**
1. بطاقة ملخص: العلامة، النسبة، رمز التقدير، المادة
2. تفصيل المعايير: كل معيار + شريط تقدم + علامة + feedback
3. تقييم AI النصي الشامل (overallFeedback)
4. شبكة نقطتين: نقاط القوة (خضراء) + يحتاج تحسين (صفراء)

---

### 4.5 المساعد الذكي `ai-assistant.html` ← **الصفحة الأهم**

**الوظيفة:** نظام تصحيح ذكي متكامل — يقرأ ملفات الطالب ودليل المواصفات ويعطي تقريراً تفصيلياً

#### أ) الإعدادات (Settings Panel)

| الإعداد | النوع | الوظيفة |
|---------|-------|---------|
| اسم الطالب | Text Input | يُحفظ مع النتيجة |
| المادة | Text Input | اسم المادة الدراسية |
| ملف دليل المواصفات | File Input | PDF/DOCX/TXT/Image — يُقرأ ويُحلَّل |
| ملف تقرير الطالب | File Input | PDF/DOCX/TXT/Image — النص المُقيَّم |
| العلامة الكاملة | Number Input | الحد الأقصى للعلامة |
| **فلتر هدف التعلم** | Buttons (أ/ب/ج/د/ه/الكل) | يقتطع قسم محدد من دليل المواصفات |
| Single Panel | Checkbox | وضع عرض مفرد بدل Split View |

#### ب) فلتر هدف التعلم (Learning Objective Filter) — ميزة متقدمة

```
دليل المواصفات BETC يحتوي على:
هدف التعلم (أ): ...
  (1أ) معيار أول ...
  (2أ) معيار ثاني ...
هدف التعلم (ب): ...
  (1ب) معيار أول ...
  ...
```

- المدرّس يختار "هدف ب" → النظام يستخرج قسم (ب) فقط → يصحح عليه فقط
- `filterRubricByLO(fullText, letter)` تستخدم regex لاستخراج القسم:
  - Pattern رئيسي: `هدف[\s\S]{0,20}[\(\[（]ب[\)\]）]`
  - Fallback: فلترة الأسطر التي تحتوي `(1ب)`, `(2ب)`, إلخ

#### ج) دعم أنواع الملفات

| النوع | المكتبة | التفاصيل |
|-------|---------|---------|
| `.docx` | Mammoth.js v1.6 | استخراج نص مع الحفاظ على البنية |
| `.pdf` | PDF.js v3.11 | قراءة صفحة بصفحة + دمج النص |
| `.xlsx/.xls` | SheetJS v0.18.5 | تحويل جداول لنص |
| `.txt` | FileReader API | قراءة مباشرة |
| صور (JPG/PNG) | Tesseract.js v5 | OCR كامل |

#### د) واجهة Split View (العرض المنقسم)

```
┌─────────────────────────────────────────────────────┐
│              SPLIT VIEW (rv-split)                   │
│                                                      │
│  ┌──────────────────┐  ┌──────────────────────────┐ │
│  │  دليل المواصفات  │  │    تقرير الطالب          │ │
│  │  (rv-rubric-pane)│  │    (rv-report-pane)       │ │
│  │                  │  │                           │ │
│  │  ┌────────────┐  │  │  نص التقرير مع           │ │
│  │  │ rvc-0 🟠  │  │  │  تظليل الكلمات المفتاحية │ │
│  │  │ المعيار 1  │  │  │  بألوان مختلفة           │ │
│  │  └────────────┘  │  │                           │ │
│  │  ┌────────────┐  │  │  <mark class="rv-hl-green">│ │
│  │  │ rvc-1 🟢  │  │  │  كلمة مُجابة</mark>      │ │
│  │  └────────────┘  │  │                           │ │
│  │  ┌────────────┐  │  │  <mark class="rv-hl-red"> │ │
│  │  │ rvc-2 🔴  │  │  │  كلمة مفقودة</mark>      │ │
│  │  └────────────┘  │  │                           │ │
│  └──────────────────┘  └──────────────────────────┘ │
└─────────────────────────────────────────────────────┘
```

#### هـ) أنيميشن التصحيح التسلسلي (Sequential Animation)

**الخوارزمية:**
```
لكل معيار (i من 0 إلى n-1):
  1. تلوين المعيار بالبرتقالي + نبضة (rv-checking)
  2. استخراج الكلمات المفتاحية من نص المعيار
  3. تظليل هذه الكلمات في تقرير الطالب بالبرتقالي
  4. انتظار 750ms (يرى المستخدم البحث)
  5. تلوين المعيار بلون نهائي:
     - 🟢 أخضر: score/maxScore >= 85%
     - 🟡 أصفر: score/maxScore >= 35%
     - 🔴 أحمر: score/maxScore < 35%
  6. تحديث لون التظليل في التقرير وفق النتيجة
  7. انتظار 420ms ثم الانتقال للمعيار التالي
```

**استخراج الكلمات المفتاحية:**
```javascript
extractCritKeywords(text) → max 5 كلمات
// يُقصي: stop words عربية وإنجليزية (مجموعة 80+ كلمة)
// يُبقي: كلمات محتوى > 3 أحرف
// يرتّب: حسب الطول (أطول أولاً)
```

**ألوان التظليل في التقرير:**
- `<mark class="rv-hl-orange">` → قيد البحث
- `<mark class="rv-hl-green">` → معيار مُجاب
- `<mark class="rv-hl-yellow">` → معيار مُجاب جزئياً
- لا تظليل → معيار مفقود (لا يلوّن الكلمات للإشارة للغياب)

#### و) لوحة تفكير ChatGPT (Thinking Animation)

```
┌──────────────────────────────────────────────────┐
│  ● يُفكّر الذكاء الاصطناعي ...             ▼   │
├──────────────────────────────────────────────────┤
│  ✓ قراءة دليل المواصفات                         │
│  ✓ تحليل 8 معايير تصحيح                         │
│  ✓ قراءة تقرير الطالب (847 كلمة)               │
│  ⟳ تقييم المعايير بالذكاء الاصطناعي ...        │
└──────────────────────────────────────────────────┘
```
- الهيدر يضغط/ينبسط (collapsible)
- نقطة نبّاضة أثناء التفكير، تتحول خضراء عند الانتهاء
- كل خطوة تظهر بأنيميشن `th-appear` (fade + slide)

#### ز) نتيجة التصحيح (Results Panel)

```
┌──────────────────────────────────────────────────┐
│  نتيجة التصحيح                                   │
│                                                  │
│  العلامة: 76/100  [دائري ملوّن]  M تفوق         │
│                                                  │
│  ┌─────────────────────────────────────────────┐ │
│  │ المعيار الأول        ████████░░  8/10  🟢  │ │
│  │ feedback نصي...                             │ │
│  ├─────────────────────────────────────────────┤ │
│  │ المعيار الثاني       ████░░░░░░  4/10  🟡  │ │
│  ├─────────────────────────────────────────────┤ │
│  │ المعيار الثالث       ░░░░░░░░░░  0/10  🔴  │ │
│  └─────────────────────────────────────────────┘ │
│                                                  │
│  🤖 تقييم شامل: "الإجابة تناولت..."            │
│                                                  │
│  ✅ نقاط القوة       💡 يحتاج تحسين            │
│  - أسلوب واضح       - يفتقر التفصيل            │
│  - تنظيم جيد        - المفردات محدودة           │
└──────────────────────────────────────────────────┘
```

#### ح) الحفظ التلقائي في سجل العلامات

بعد اكتمال التصحيح مباشرة:
```javascript
saveGradeToHistory(result) {
  // يبني كائن كامل بكل البيانات
  // يحفظه في localStorage['betc_grading_history']
  // grades.html يستمع لـ storage event ويتحدّث تلقائياً
}
```

---

### 4.6 صفحة الدعم الفني `support.html`

**المكوّنات:**
| المكوّن | التفاصيل |
|---------|---------|
| Support Hero | عنوان + وصف + badge "دعم فني" |
| Quick Links | 4 بطاقات: كيف أصحح؟، مشكلة في الملف، إعداد الخادم، معلومات التواصل |
| FAQ Accordion | 6+ أسئلة شائعة قابلة للطي/البسط |
| Contact Cards | بطاقات تواصل (بريد / واتساب / إلخ) |

**ثنائية اللغة:** كل محتوى يتغيّر بين عربي وإنجليزي

---

## 5. نظام الـ Backend — Python FastAPI (ai-model/api.py)

### 5.1 نظرة عامة

```
Server: FastAPI v0.100+ على uvicorn
Port: 8000 (localhost فقط)
تشغيل: python -m uvicorn api:app --port 8000
```

### 5.2 الـ Endpoints

| Method | Path | الوظيفة |
|--------|------|---------|
| GET | `/` | معلومات API |
| GET | `/health` | حالة الخادم + النموذج |
| POST | `/grade` | تصحيح مقالة (JSON) |
| POST | `/grade-file` | تصحيح من ملف (multipart) |
| POST | `/chat` | دردشة مع سياق النتيجة |
| POST | `/extract-text` | استخراج نص من ملف |

### 5.3 Request/Response Schema

**طلب التصحيح `/grade`:**
```json
{
  "essay_text": "نص مقالة الطالب...",
  "rubric": "1. المحتوى (10 علامات)\n2. البنية (5 علامات)",
  "max_score": 15,
  "essay_set": 1,
  "student_name": "اسم الطالب",
  "subject": "المادة"
}
```

**استجابة التصحيح:**
```json
{
  "totalScore": 11,
  "maxScore": 15,
  "percentage": 73.3,
  "letterGrade": "M",
  "breakdown": [
    {
      "question": "المحتوى",
      "score": 7,
      "maxScore": 10,
      "feedback": "تناول الموضوع بشكل جيد...",
      "confidence": "high"
    }
  ],
  "overallFeedback": "إجابة متوازنة تظهر فهماً جيداً...",
  "strengths": "- ثروة لغوية جيدة\n- تنظيم واضح",
  "improvements": "- يحتاج أمثلة أكثر",
  "rubricSummary": "ملخص دليل المواصفات",
  "consistencyFlag": false
}
```

### 5.4 خط أنابيب التصحيح (Grading Pipeline)

```
essay_text + rubric
        │
        ▼
┌───────────────────┐
│  RubricParser     │ ← يستخرج المعايير بـ regex
│  regex patterns   │   مثل: "1. Content (10 marks)"
└────────┬──────────┘
         │ criteria = [{text, max_score}]
         ▼
┌───────────────────────────────────┐
│  Groq API (Llama 3.1 8B)         │ ← الأولوية الأولى
│  OpenAI-compatible format         │   ~0.3-0.5 ثانية
│  30,000 TPM free tier             │
└────────────────┬──────────────────┘
                 │ إذا فشل ↓
┌────────────────▼──────────────────┐
│  SemanticRubricScorer             │ ← sentence-transformers
│  all-MiniLM-L6-v2 (~90MB)        │   cosine similarity
│  batch encoding للسرعة            │   لكل معيار مع كل فقرة
└────────────────┬──────────────────┘
                 │
        ┌────────▼─────────┐
        │   ML Ensemble    │ ← تدريب على 12,978 مقالة
        │   (QWK=0.8983)   │   Ridge + SVR + GradientBoosting
        └────────┬─────────┘
                 │
        ┌────────▼──────────┐
        │  FeedbackEngine   │ ← قوالب AR/EN
        │  Strengths Rules  │   بناءً على features النص
        │  Improvements     │
        └───────────────────┘
```

### 5.5 نموذج ML — Ensemble

**البيانات:** 12,978 مقالة من Kaggle ASAP Essay Scoring dataset

**الميزات (19 feature):**
```
Structural:   word_count, sent_count, paragraph_count, avg_sent_len
              long_sent_ratio, short_sent_ratio
Vocabulary:   unique_words, lexical_div, hapax_ratio, vocab_density
Readability:  flesch_reading_ease, gunning_fog, syllable_count
Punctuation:  comma_count, semicolon_count, quote_count, exclaim_count
Discourse:    transition_score, avg_word_len
```

**النماذج:**
```
[1] TF-IDF(15k bigrams) + Ridge(α=1.0)        → weight ~0.35
[2] TF-IDF(10k bigrams) + SVR(RBF, C=10)      → weight ~0.25
[3] 19 features + GradientBoosting(200, lr=0.05) → weight ~0.25
[4] 19 features + Ridge(α=10)                  → weight ~0.15
```

**الدقة:** QWK (Quadratic Weighted Kappa) = **0.8983** — ممتاز

---

## 6. نظام الـ Frontend JavaScript

### 6.1 ai-assistant.js — المحرك الرئيسي

**دوال القراءة:**
```javascript
readAnyFile(file)           // يوزّع الملف ويستدعي المحلّل المناسب
readDocx(file)              // Mammoth.js → نص عادي
readPdf(file)               // PDF.js → نص مدمج من كل الصفحات
readExcel(file)             // SheetJS → نص CSV-like
readImage(file)             // Tesseract.js → OCR
```

**دوال التصحيح:**
```javascript
gradeWithAI(rubricText, answerText, settings, lang, criteria)
  → يجرّب Backend أولاً (localhost:8000/grade)
  → إذا فشل (CORS/offline): يجرّب gradeWithGrokDirect
  → إذا فشل كل شيء: يعيد نتيجة فارغة مع رسالة "تعذّر الاتصال"

gradeWithGrokDirect(rubricText, answerText, settings, lang, preCriteria)
  → يستدعي Groq API مباشرة من المتصفح
  → يستدعي gradeEssayAgainstCriteria

gradeEssayAgainstCriteria(criteria, essayText, settings, isAr, rubricText)
  → يبني prompt منظّم
  → يستدعي callGroqDirect
  → يحلّل JSON بـ 4 استراتيجيات fallback
```

**استراتيجيات تحليل JSON (4 مستويات):**
```javascript
// Strategy 1: JSON مباشر بين ```json ... ```
// Strategy 2: أول { ... } في النص
// Strategy 3: تنظيف وإصلاح JSON مكسور
// Strategy 4: استخراج الأرقام بـ regex
// إذا فشل كل شيء: _defaultResult() → درجات صفر
```

**دوال العرض:**
```javascript
renderSingleResult(result)  // يرسم بطاقة النتيجة الكاملة
rvColorCriteria(breakdown)  // أنيميشن تلوين المعايير تسلسلياً
rebuildReportHL()           // إعادة بناء HTML التقرير مع التظليلات
scrollReportToHL()          // التمرير لأول تظليل
```

### 6.2 firebase-config.js

```javascript
// Firebase v10.12.2
const firebaseConfig = {
  apiKey: "...",
  authDomain: "...",
  projectId: "...",
  storageBucket: "...",
  messagingSenderId: "...",
  appId: "..."
};
```

### 6.3 auth.js

```javascript
initAuth(onLogin, onLogout)  // مراقبة حالة المصادقة
login(email, password)       // Firebase signInWithEmailAndPassword
logout()                     // Firebase signOut
applyAuthUI(isLoggedIn)      // إظهار/إخفاء عناصر الإدارة
```

### 6.4 i18n.js — نظام الترجمة

```javascript
// ثنائية لغة كاملة AR ↔ EN
// يُغيّر dir="rtl/ltr" على <html>
// يُغيّر lang="ar/en" على <body>
// يُطلق event 'langChange' لكل المستمعين
// يحفظ التفضيل في localStorage
```

---

## 7. نظام CSS (css/style.css)

### 7.1 متغيرات CSS (CSS Variables)

```css
:root {
  /* الوضع الفاتح */
  --bg-primary: #ffffff;
  --bg-secondary: #f8fafc;
  --bg-card: #ffffff;
  --border: #e2e8f0;
  --text-primary: #1e293b;
  --text-secondary: #475569;
  --text-muted: #94a3b8;
  --accent: #2563eb;          /* اللون الرئيسي — أزرق */
  --accent-light: #7c3aed;    /* أرجواني للروابط الذكاء */
  --shadow: rgba(0,0,0,0.06);
}

[data-theme="dark"] {
  /* الوضع الليلي — نفس المتغيرات بقيم مختلفة */
  --bg-primary: #0f172a;
  --bg-secondary: #1e293b;
  /* ... */
}
```

### 7.2 المكوّنات الرئيسية

| المكوّن | CSS Class | الوصف |
|---------|-----------|-------|
| Navbar | `.navbar`, `.navbar-brand`, `.navbar-links` | شريط تنقل ثابت (sticky) |
| Buttons | `.btn`, `.btn-primary`, `.btn-outline`, `.btn-danger`, `.btn-sm` | زراير متعددة |
| Cards | `.card`, `.student-card`, `.grade-badge` | بطاقات بظلال ناعمة |
| Modal | `.modal-overlay`, `.modal`, `.modal-header`, `.modal-close` | نوافذ منبثقة |
| Forms | `.form-group`, `.form-label`, `.form-control`, `.form-actions` | نماذج موحّدة |
| Toast | `.toast-container`, `.toast`, `.toast-success`, `.toast-error` | إشعارات سريعة |
| Split View | `.rv-split`, `.rv-rubric-pane`, `.rv-report-pane` | العرض المنقسم |
| Criteria | `.rv-criterion`, `.rv-checking`, `.rv-found`, `.rv-partial`, `.rv-missing` | معايير ملوّنة |
| Highlights | `mark.rv-hl-orange/green/yellow/red` | تظليل نص التقرير |
| LO Filter | `.lo-filter-row`, `.lo-btn`, `.lo-btn.lo-active` | أزرار أهداف التعلم |
| Thinking | `.ai-thinking-panel`, `.thinking-steps-wrap`, `.th-step` | لوحة التفكير |
| Spinner | `.spinner`, `.loading-wrap` | مؤشر التحميل |

### 7.3 Responsive Design

```css
/* Breakpoints */
@media (max-width: 768px) → mobile layout
@media (max-width: 480px) → small mobile

/* Split View على mobile: تصبح عمود واحد */
/* Navbar: hamburger menu */
/* Grid: من multi-column لـ single column */
```

### 7.4 أنيميشنات CSS

| الأنيميشن | الوصف |
|-----------|-------|
| `rv-checking` pulse | نبضة برتقالية على المعيار قيد الفحص |
| `tp-beat` / `tp-ring` | نبضة النقطة في لوحة التفكير |
| `th-appear` | ظهور خطوات التفكير (fade + slide up) |
| Toast `.show` | ظهور/اختفاء الإشعارات |
| Modal `.open` | فتح/إغلاق النوافذ |
| Card hover | رفع البطاقات عند hover |

---

## 8. تدفق البيانات الكامل (Full Data Flow)

### 8.1 تدفق التصحيح

```
المدرّس يختار ملفين (دليل + تقرير)
        ↓
readAnyFile() → نص خام
        ↓
filterRubricByLO(rubricText, selectedLO)
        ↓ (نص دليل المواصفات المُقلَّص)
gradeWithAI(rubricText, essayText, settings)
        ↓
    ┌───┴───┐
    │ Backend │ → POST /grade → GradeResponse
    │ offline │ → gradeWithGrokDirect
    └───────┘
        ↓
renderSingleResult(result) → عرض النتيجة
        ↓ (في نفس الوقت)
rvColorCriteria(breakdown) → أنيميشن ملوّن
        ↓
saveGradeToHistory(result) → localStorage
        ↓
grades.html يستمع → يتحدّث تلقائياً
```

### 8.2 تدفق Firebase

```
Firestore:
  /students/{id} → { name, nameEn, studentNumber, photoURL }
  /grades/{id}   → علامات Firebase (مختلف عن localStorage)

Storage:
  /students/{id}/photo.jpg → صور الطلاب

Auth:
  1 حساب مدرّس فقط (Firebase Auth)
```

---

## 9. مخططات فيجما المطلوبة (Figma Diagrams)

> **ملاحظة للمصمم:** المخططات التالية يجب تصميمها في Figma لتوثيق المشروع بصرياً

---

### مخطط 1: User Flow الكامل

```
[Figma: User Flow Diagram]

┌─────────────────────────────────────────────────────────────────┐
│                    USER FLOW — BETC IT AI                        │
│                                                                  │
│  [زائر] ──→ [index.html] ──→ [login.html] ──→ [يسجّل دخول]   │
│                │                                    │            │
│                ↓                               [مدرّس]          │
│         [students.html]                            │            │
│         [grades.html]          ┌───────────────────┤            │
│         [ai-assistant.html]    ↓                   ↓            │
│         [support.html]   [يُضيف طلاب]      [يصحّح مقالات]      │
│                                │                   │            │
│                           [Firebase]         [AI Report]        │
│                                                    │            │
│                                              [grades.html]      │
│                                              [يعرض التقرير]     │
└─────────────────────────────────────────────────────────────────┘
```

**في Figma:** رسم User Journey كامل بـ Nodes و Arrows، مع تمييز المسارات:
- مسار زائر (بدون تسجيل)
- مسار مدرّس (بعد تسجيل)
- حالة offline (Backend غير متاح)

---

### مخطط 2: معمارية النظام (System Architecture)

```
[Figma: Architecture Diagram]

3 طبقات رئيسية:
┌─────────────────┐
│  Presentation   │ → 6 HTML pages + CSS + JS
│  Layer          │
└────────┬────────┘
         │
┌────────▼────────┐
│  Business Logic │ → ai-assistant.js + Firebase SDK
│  Layer          │
└────────┬────────┘
         │
┌────────▼────────┐
│  Data Layer     │ → Firebase + localStorage + Python API
└─────────────────┘
```

**في Figma:** صناديق ملوّنة لكل طبقة مع أسهم اتصال، badges للتقنيات المستخدمة

---

### مخطط 3: Grading Pipeline التفصيلي

```
[Figma: AI Grading Pipeline]

يُصمَّم كـ Flowchart عمودي:

[ملف المدرّس] → [ملف الطالب]
        ↓
[قراءة الملفات: DOCX/PDF/OCR]
        ↓
[فلتر هدف التعلم (أ/ب/ج/د)]
        ↓
[إرسال لـ Backend API]
   ↙         ↘
[نجح]      [فشل — offline]
   ↓              ↓
[ML Ensemble]  [Groq Direct]
   ↓              ↓
[Semantic]   [Parse JSON]
Scorer            ↓
   ↓         [4 Strategies]
[Feedback]
Engine
   ↓
[GradeResponse JSON]
        ↓
[عرض النتيجة + أنيميشن]
        ↓
[حفظ في grades.html]
```

**في Figma:** Swimlane diagram بـ 3 lanes: Frontend / Backend / AI

---

### مخطط 4: هيكل الصفحات (Site Map)

```
[Figma: Site Map]

                    [TF BETC AI]
                         │
        ┌────────┬────────┼────────┬────────┐
        ↓        ↓        ↓        ↓        ↓
   [الرئيسية] [الطلاب] [العلامات] [AI] [الدعم]
   index.html students grades  ai-asst support
                  │       │      │
            [إضافة]  [تقرير] [تصحيح]
            [تعديل]  [يدوي]  [Split View]
            [حذف]             [LO Filter]
```

**في Figma:** شجرة تنقلية (Navigation Tree) مع تمييز الصفحات حسب النوع

---

### مخطط 5: مكوّنات واجهة المساعد الذكي (Component Breakdown)

```
[Figma: ai-assistant.html Component Map]

ai-assistant.html
├── Navbar (مشترك)
├── Settings Panel
│   ├── Student Name Input
│   ├── Subject Input
│   ├── Rubric File Input
│   ├── Answer File Input
│   ├── Max Score Input
│   ├── LO Filter Buttons (أ/ب/ج/د/ه/الكل)
│   ├── Single Panel Checkbox
│   └── Grade Button (CTA)
├── Thinking Panel (ChatGPT-style)
│   ├── Header (pulse ring + title + chevron)
│   └── Steps List (th-step × n)
├── Split View
│   ├── Rubric Pane
│   │   └── rv-criterion × n (🟠/🟢/🟡/🔴)
│   └── Report Pane
│       └── نص مع <mark> highlights
└── Results Panel
    ├── Score Summary (دائري)
    ├── Breakdown Table (per criterion)
    ├── Overall Feedback
    ├── Strengths Card
    └── Improvements Card
```

**في Figma:** Wireframe تفصيلي مُرقَّم لكل مكوّن، مع states مختلفة (loading / done / error)

---

### مخطط 6: نظام الألوان والتصميم (Design System)

```
[Figma: Design System / Style Guide]

Colors:
  Primary Blue:   #2563eb  → أزرار رئيسية
  Purple:         #7c3aed  → روابط AI
  Success Green:  #34d399  → نجاح / D grade
  Warning Amber:  #f59e0b  → تحذير / D badge
  Info Blue:      #60a5fa  → معلومات / P grade
  Error Red:      #f87171  → خطأ / U grade
  
  Dark Mode equivalents

Typography:
  Cairo (AR): 400/600/700/800
  Inter (EN): 400/600/700/800
  
Spacing: 0.25rem increments
Border Radius: 8px / 12px / 14px / 99px
Shadows: 0 2px 12px rgba(0,0,0,.06)
```

**في Figma:** Color Swatches، Typography Scale، Component Library

---

### مخطط 7: تدفق بيانات العلامات (Grades Data Flow)

```
[Figma: Data Flow — Grades]

ai-assistant.html
    ↓ (بعد التصحيح)
saveGradeToHistory(result)
    ↓
localStorage['betc_grading_history']
    ↓ (storage event)
grades.html (تلقائي)
    ↓
loadHistory() → renderTable()
    ↓
[جدول العلامات] ← openReport(id) ← [Modal التقرير]
```

**في Figma:** Sequence Diagram مع timestamps وأحداث البيانات

---

## 10. الميزات المميزة للمشروع (Unique Features)

| الميزة | الوصف | الأثر |
|--------|-------|-------|
| **فلتر هدف التعلم** | استخراج قسم محدد (أ/ب/ج/د) من دليل المواصفات | يوفّر وقت المدرّس ويزيد الدقة |
| **أنيميشن التصحيح التسلسلي** | كل معيار يتحوّل بصرياً من برتقالي → أخضر/أصفر/أحمر | تجربة مستخدم تفاعلية فريدة |
| **تظليل التقرير** | الكلمات المفتاحية لكل معيار تُظلَّل في نص الطالب | يرى المدرّس أين وُجد الدليل |
| **Offline Fallback** | إذا البيكند متوقف → Groq مباشرة → نتيجة فارغة | لا يتوقف النظام أبداً |
| **OCR متكامل** | يقرأ الصور بـ Tesseract.js | يدعم تقارير مُسوّحة ضوئياً |
| **Multi-format** | PDF + DOCX + Excel + صور | مرونة كاملة في أنواع الملفات |
| **QWK 0.8983** | نموذج ML مدرّب على 13k مقالة | دقة عالية مدعومة بالبيانات |
| **Bilingual AI** | يكتشف تلقائياً هل الإجابة عربية أو إنجليزية | يُلائم نظام التعليق |
| **Real-time Sync** | grades.html يتحدّث تلقائياً عبر storage events | بدون تحديث يدوي |
| **Collapsible Thinking** | لوحة تفكير قابلة للطي كـ ChatGPT | تجربة مستخدم مألوفة |

---

## 11. التقنيات المستخدمة (Technologies Stack)

### Frontend
| التقنية | الإصدار | الاستخدام |
|---------|---------|-----------|
| HTML5 | - | هيكل الصفحات |
| CSS3 | - | تنسيق + Animations |
| JavaScript (ES6+) | - | منطق التطبيق |
| Font Awesome | 6.4.0 | الأيقونات |
| Google Fonts | - | Cairo + Inter |
| Mammoth.js | 1.6.0 | قراءة DOCX |
| PDF.js | 3.11.174 | قراءة PDF |
| SheetJS (XLSX) | 0.18.5 | قراءة Excel |
| Tesseract.js | 5.x | OCR الصور |

### Backend (Python)
| التقنية | الاستخدام |
|---------|-----------|
| FastAPI | إطار الـ API |
| uvicorn | ASGI Server |
| sentence-transformers | MiniLM Semantic Scoring |
| scikit-learn | ML models (Ridge/SVR/GB) |
| python-docx | قراءة DOCX في البيكند |
| httpx | HTTP Client لـ Groq |
| joblib | تحميل النماذج المدرّبة |
| textstat | حساب Readability |

### Cloud / External
| الخدمة | الاستخدام |
|--------|-----------|
| Firebase Auth | مصادقة المدرّس |
| Firebase Firestore | قاعدة بيانات الطلاب |
| Firebase Storage | صور الطلاب |
| Groq API | Llama 3.1 8B — تصحيح النصوص |

### التخزين المحلي
| المخزن | البيانات |
|--------|---------|
| localStorage | سجل العلامات + إعداد اللغة + الثيم |
| IndexedDB (Tesseract) | نموذج OCR |
| Python .pkl files | نماذج ML المدرّبة |

---

## 12. نقاط القوة والتحديات (Strengths & Challenges)

### نقاط القوة
- ✅ يعمل offline بالكامل (Backend محلي + نماذج محلية)
- ✅ لا يعتمد على API مدفوع (Groq مجاني 30k TPM)
- ✅ دقة ML عالية (QWK = 0.8983)
- ✅ تجربة مستخدم متطورة (أنيميشن + split view)
- ✅ ثنائي اللغة كامل
- ✅ يدعم 4 أنواع ملفات + OCR
- ✅ متوافق مع نظام BETC IT الأردني

### التحديات
- ⚠ يحتاج تشغيل Python Backend محلياً
- ⚠ أول تشغيل يحمّل نموذج MiniLM (90MB)
- ⚠ OCR بطيء على الصور الكبيرة
- ⚠ Groq TPM محدود (30k/دقيقة للمجاني)

---

## 13. معلومات البيئة (Environment Info)

```
OS: Windows
Path: C:\Users\Admin\Desktop\TF\
Python: 3.9+
Node: غير مطلوب (كل JS في المتصفح)
Browser: Chrome/Edge (Chromium-based مُفضَّل)

لتشغيل Backend:
  cd C:\Users\Admin\Desktop\TF\ai-model
  python -m uvicorn api:app --port 8000

لفتح الموقع:
  فتح index.html مباشرة في المتصفح
  (أو Live Server)
```

---

## 14. ملخص الصفحات — جدول مرجعي سريع

| الصفحة | الملف | الوظيفة الرئيسية | التقنيات |
|--------|-------|-------------------|---------|
| الرئيسية | `index.html` | بوابة + إحصاءات | Firebase Firestore |
| تسجيل الدخول | `login.html` | مصادقة المدرّس | Firebase Auth |
| الطلاب | `students.html` | CRUD الطلاب + صور | Firebase All |
| العلامات | `grades.html` | سجل نتائج + تقارير | localStorage |
| المساعد الذكي | `ai-assistant.html` | تصحيح ذكي متكامل | AI Engine كامل |
| الدعم الفني | `support.html` | FAQ + تواصل | Static |

---

*انتهت الوثيقة — إجمالي: 14 قسماً رئيسياً، 7 مخططات Figma، تغطية 100% لكل مكوّنات المشروع*
