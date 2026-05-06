# مجلد البيانات — BETC IT AI

## كيفية تحميل الـ Datasets من Kaggle

### 1. Dataset الرئيسي — تصحيح المقالات والإجابات
**الاسم**: Learning Agency Lab — Automated Essay Scoring 2.0
**الرابط**: https://www.kaggle.com/competitions/learning-agency-lab-automated-essay-scoring-2/data
**احفظ الملفات في**: `data/essays/`
- train.csv
- test.csv

### 2. Dataset ثانوي — أداء الطلاب
**الاسم**: Students Performance & Behavior Dataset
**الرابط**: https://www.kaggle.com/datasets/mahmoudelhemaly/students-grading-dataset
**احفظ الملفات في**: `data/performance/`
- students_grading_dataset.csv

### 3. مجلد الروبريك التجريبي
**المسار**: `data/rubrics/`
ضع هنا ملفات Word (.docx) تجريبية تحتوي على معايير التصحيح لاختبار النظام.

---
## كيف تُستخدم هذه البيانات في النظام
1. **اختبار**: ارفع إجابات من train.csv كملفات نصية لتجربة نظام التصحيح
2. **Few-shot**: النظام يستخدم أمثلة مدمجة من البيانات لتحسين دقة التصحيح
