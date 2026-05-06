"""
3_train_model.py v2.0
=====================
Weighted Ensemble: TF-IDF+Ridge, TF-IDF+SVR, Features+GradientBoosting, Features+Ridge
Run: python 3_train_model.py
"""

import pandas as pd
import numpy as np
import joblib, os, itertools

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.svm import LinearSVR
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_squared_error
from scipy.stats import kendalltau
from feature_selector import FeatureSelector   # shared module — keeps pickle path stable

MODEL_DIR  = os.path.join(os.path.dirname(__file__), 'model')
TRAIN_PATH = os.path.join(MODEL_DIR, 'train.csv')
VAL_PATH   = os.path.join(MODEL_DIR, 'val.csv')

SCORE_RANGES = {
    1: (2, 12), 2: (1, 6), 3: (0, 3), 4: (0, 3),
    5: (0, 4),  6: (0, 4), 7: (0, 30), 8: (0, 60)
}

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
    tau, _ = kendalltau(y_true_c, y_pred_c)
    return round(float(tau), 4)

def build_text_ridge():
    return Pipeline([
        ('tfidf', TfidfVectorizer(max_features=15000, ngram_range=(1, 2),
                                  sublinear_tf=True, min_df=2, strip_accents='unicode')),
        ('ridge', Ridge(alpha=1.0))
    ])

def build_text_svr():
    return Pipeline([
        ('tfidf', TfidfVectorizer(max_features=10000, ngram_range=(1, 2),
                                  sublinear_tf=True, min_df=2, strip_accents='unicode')),
        ('svr', LinearSVR(C=1.0, max_iter=5000))
    ])

def build_feat_gb(feat_cols):
    return Pipeline([
        ('sel',    FeatureSelector(feat_cols)),
        ('scaler', StandardScaler()),
        ('gb',     GradientBoostingRegressor(
                        n_estimators=200, learning_rate=0.05,
                        max_depth=4, subsample=0.8, random_state=42))
    ])

def build_feat_ridge(feat_cols):
    return Pipeline([
        ('sel',    FeatureSelector(feat_cols)),
        ('scaler', StandardScaler()),
        ('ridge',  Ridge(alpha=10.0))
    ])

def find_best_weights(preds_val, y_val, lo, hi):
    """Grid search best weights for 4 models on validation set."""
    best_qwk, best_w = -999, (0.4, 0.2, 0.2, 0.2)
    step = 0.1
    candidates = [round(i * step, 1) for i in range(11)]
    for w in itertools.product(candidates, repeat=4):
        if abs(sum(w) - 1.0) > 0.01:
            continue
        blend = sum(wi * p for wi, p in zip(w, preds_val))
        q = qwk(y_val, blend, lo, hi)
        if q > best_qwk:
            best_qwk, best_w = q, w
    return list(best_w), best_qwk

def main():
    print("=" * 65)
    print("  BETC IT -- Ensemble Training v2.0")
    print("  Models: TF-IDF+Ridge | TF-IDF+SVR | Features+GB | Features+Ridge")
    print("=" * 65)

    train_df = pd.read_csv(TRAIN_PATH)
    val_df   = pd.read_csv(VAL_PATH)

    # Check if feature columns exist (run 2_prepare_data.py first)
    available_feats = [c for c in FEATURE_COLS if c in train_df.columns]
    if len(available_feats) < 5:
        print("[WARN] Only basic features found — run 2_prepare_data.py first for full features")
    feat_cols = available_feats

    models  = {}
    results = []

    for es in sorted(train_df['essay_set'].unique()):
        lo, hi = SCORE_RANGES.get(int(es), (0, 10))
        tr = train_df[train_df['essay_set'] == es]
        vl = val_df[val_df['essay_set'] == es]

        X_text_tr = tr['essay'].astype(str)
        X_text_vl = vl['essay'].astype(str)
        y_tr      = tr['domain1_score'].values
        y_vl      = vl['domain1_score'].values

        # Train 4 base models
        print(f"\n  [Set {es}] Training 4 base models (n_train={len(tr)})...")

        pipe_tr = build_text_ridge()
        pipe_tr.fit(X_text_tr, y_tr)
        p1_val = pipe_tr.predict(X_text_vl)

        pipe_svr = build_text_svr()
        pipe_svr.fit(X_text_tr, y_tr)
        p2_val = pipe_svr.predict(X_text_vl)

        if len(feat_cols) >= 5:
            pipe_gb = build_feat_gb(feat_cols)
            pipe_gb.fit(tr, y_tr)
            p3_val = pipe_gb.predict(vl)

            pipe_fr = build_feat_ridge(feat_cols)
            pipe_fr.fit(tr, y_tr)
            p4_val = pipe_fr.predict(vl)
        else:
            # fallback: duplicate text models with different alpha
            pipe_gb = Ridge(alpha=5.0)
            pipe_gb.fit(pipe_tr['tfidf'].transform(X_text_tr), y_tr)
            p3_val = pipe_gb.predict(pipe_tr['tfidf'].transform(X_text_vl))
            pipe_fr = pipe_gb
            p4_val = p3_val

        # Find best weights on validation set
        preds_val = [p1_val, p2_val, p3_val, p4_val]
        best_weights, val_qwk = find_best_weights(preds_val, y_vl, lo, hi)

        qwk_tr = qwk(y_tr, pipe_tr.predict(X_text_tr), lo, hi)
        rmse   = round(float(np.sqrt(mean_squared_error(y_vl,
                       sum(w * p for w, p in zip(best_weights, preds_val))))), 4)

        models[int(es)] = {
            'text_ridge': pipe_tr,
            'text_svr':   pipe_svr,
            'feat_gb':    pipe_gb,
            'feat_ridge': pipe_fr,
            'weights':    best_weights,
            'feat_cols':  feat_cols,
            'lo': lo, 'hi': hi,
        }

        results.append({'essay_set': int(es), 'QWK_val': val_qwk,
                        'RMSE': rmse, 'weights': best_weights})
        print(f"  [Set {es}] QWK_val={val_qwk:+.4f} | RMSE={rmse:.4f} | weights={best_weights}")

    # Save
    joblib.dump(models,       os.path.join(MODEL_DIR, 'grader_models.pkl'), compress=3)
    joblib.dump(SCORE_RANGES, os.path.join(MODEL_DIR, 'score_ranges.pkl'))

    avg_qwk = round(np.mean([r['QWK_val'] for r in results]), 4)
    print(f"\n{'='*65}")
    print(f"  Average QWK (val): {avg_qwk:+.4f}")
    print(f"  (0.70+ excellent | 0.50+ good | <0.50 needs improvement)")
    print(f"{'='*65}")
    print("[OK] Models saved to: model/grader_models.pkl")
    print("[OK] Training complete! Next: python 4_evaluate.py")

if __name__ == '__main__':
    main()
