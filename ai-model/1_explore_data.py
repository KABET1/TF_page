"""
1_explore_data.py
=================
استكشاف وتحليل بيانات Kaggle AES
شغّل: python 1_explore_data.py
"""

import pandas as pd
import numpy as np
import os

DATA_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'essays', 'training_set_rel3.tsv')

def main():
    print("=" * 60)
    print("  BETC IT — استكشاف بيانات تصحيح المقالات")
    print("=" * 60)

    df = pd.read_csv(DATA_PATH, sep='\t', encoding='ISO-8859-1')
    print(f"\n✅ تم تحميل البيانات: {len(df)} مقال\n")

    print("📋 الأعمدة المتاحة:")
    print(df.columns.tolist())

    print(f"\n📊 إحصائيات عامة:")
    print(f"  - عدد المقالات: {len(df)}")
    print(f"  - عدد مجموعات الأسئلة: {df['essay_set'].nunique()}")
    print(f"  - توزيع المجموعات:\n{df['essay_set'].value_counts().sort_index()}")

    print(f"\n📈 إحصائيات العلامات (domain1_score):")
    print(df.groupby('essay_set')['domain1_score'].describe().round(2))

    print(f"\n📝 مثال على مقال (essay_set=1):")
    sample = df[df['essay_set'] == 1].iloc[0]
    print(f"  علامة: {sample['domain1_score']}")
    print(f"  النص (أول 200 حرف): {str(sample['essay'])[:200]}...")

    print(f"\n📏 إحصائيات طول المقالات:")
    df['word_count'] = df['essay'].astype(str).apply(lambda x: len(x.split()))
    print(df.groupby('essay_set')['word_count'].describe()[['mean','min','max']].round(0))

    print("\n✅ الاستكشاف اكتمل! شغّل الخطوة التالية: python 2_prepare_data.py")

if __name__ == '__main__':
    main()
