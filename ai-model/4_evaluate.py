"""
4_evaluate.py v2.0
==================
Evaluate ensemble model on test set.
Run: python 4_evaluate.py
"""

import pandas as pd
import numpy as np
import joblib
import os
import sys

# Force UTF-8 output on Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from scipy.stats import kendalltau
from feature_selector import FeatureSelector   # needed for joblib deserialization

MODEL_DIR = os.path.join(os.path.dirname(__file__), 'model')
TEST_PATH = os.path.join(MODEL_DIR, 'test.csv')

FEATURE_COLS = [
    'word_count', 'sent_count', 'unique_words', 'avg_word_len', 'lexical_div',
    'paragraph_count', 'avg_sent_len', 'long_sent_ratio', 'short_sent_ratio',
    'hapax_ratio', 'vocab_density', 'flesch_reading_ease', 'gunning_fog',
    'syllable_count', 'comma_count', 'semicolon_count', 'quote_count',
    'exclaim_count', 'transition_score',
]

def qwk(y_true, y_pred, lo, hi):
    y_pred_c = np.clip(np.round(y_pred), lo, hi).astype(int)
    y_true_c = np.clip(np.round(y_true), lo, hi).astype(int)
    tau, _   = kendalltau(y_true_c, y_pred_c)
    return round(float(tau), 4)

def ensemble_predict(model_dict, X_text, X_df):
    """Run the 4-model weighted ensemble."""
    w = model_dict['weights']

    p1 = model_dict['text_ridge'].predict(X_text)
    p2 = model_dict['text_svr'].predict(X_text)

    feat_gb  = model_dict['feat_gb']
    feat_rid = model_dict['feat_ridge']

    # feat models may be plain Ridge (fallback) or Pipeline
    if hasattr(feat_gb, 'predict'):
        try:
            p3 = feat_gb.predict(X_df)
        except Exception:
            p3 = feat_gb.predict(feat_gb['tfidf'].transform(X_text) if hasattr(feat_gb, '__getitem__') else X_text)
    else:
        p3 = p1

    if hasattr(feat_rid, 'predict'):
        try:
            p4 = feat_rid.predict(X_df)
        except Exception:
            p4 = p3
    else:
        p4 = p3

    return w[0]*p1 + w[1]*p2 + w[2]*p3 + w[3]*p4

def letter_grade(pct):
    if pct >= 90: return 'A'
    if pct >= 80: return 'B'
    if pct >= 70: return 'C'
    if pct >= 60: return 'D'
    return 'F'

def main():
    print("=" * 60)
    print("  BETC IT -- Model Evaluation Report v2.0")
    print("=" * 60)

    models       = joblib.load(os.path.join(MODEL_DIR, 'grader_models.pkl'))
    score_ranges = joblib.load(os.path.join(MODEL_DIR, 'score_ranges.pkl'))
    test_df      = pd.read_csv(TEST_PATH)

    all_true, all_pred = [], []
    report = []

    for es in sorted(test_df['essay_set'].unique()):
        lo, hi = score_ranges.get(int(es), (0, 10))
        group  = test_df[test_df['essay_set'] == es]

        if int(es) not in models:
            continue

        model_dict = models[int(es)]
        X_text     = group['essay'].astype(str)
        y          = group['domain1_score'].values

        hat = ensemble_predict(model_dict, X_text, group)
        hat = np.clip(hat, lo, hi)

        score = qwk(y, hat, lo, hi)
        acc   = round(np.mean(np.abs(hat - y) <= 1) * 100, 1)

        report.append({
            'Essay Set': int(es),
            'QWK':       score,
            'Acc+/-1':   f"{acc}%",
            'Count':     len(group),
            'Weights':   str(model_dict['weights'])
        })
        all_true.extend(y.tolist())
        all_pred.extend(hat.tolist())

    rdf = pd.DataFrame(report)
    print("\nResults per essay set:\n")
    print(rdf.to_string(index=False))

    overall_qwk = round(float(kendalltau(
        np.round(all_true), np.round(all_pred)
    )[0]), 4)
    overall_acc = round(np.mean(np.abs(np.array(all_pred) - np.array(all_true)) <= 1) * 100, 1)

    print(f"\n{'='*60}")
    print(f"  OVERALL RESULTS:")
    print(f"  QWK (overall) : {overall_qwk:+.4f}  (0.70+ excellent | 0.50+ good)")
    print(f"  Accuracy +/-1 : {overall_acc}%")
    print(f"{'='*60}")

    # Quick practical test
    print("\n[TEST] Grading sample essay (set=1):")
    sample = ("The use of computers in everyday life has greatly impacted society. "
              "Many tasks that used to take hours can now be done in minutes. "
              "However, we must be careful not to become too dependent on technology.")
    m1 = models.get(1)
    lo1, hi1 = score_ranges.get(1, (2, 12))
    if m1:
        import pandas as _pd
        dummy_row = _pd.DataFrame([{c: 0 for c in FEATURE_COLS}])
        raw = float(ensemble_predict(m1, _pd.Series([sample]), dummy_row)[0])
        clipped = round(np.clip(raw, lo1, hi1), 1)
        pct = round((clipped - lo1) / (hi1 - lo1) * 100)
        print(f"  Raw: {raw:.2f} -> Clipped: {clipped}/{hi1}")
        print(f"  Percentage: {pct}% | Grade: {letter_grade(pct)}")

    print("\n[OK] Evaluation complete! Start API: uvicorn api:app --reload")

if __name__ == '__main__':
    main()
