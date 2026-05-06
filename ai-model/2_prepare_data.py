"""
2_prepare_data.py v2.0
======================
Data cleaning, feature engineering (19 features), and splitting.
Run: python 2_prepare_data.py
"""

import pandas as pd
import numpy as np
import json, os, re, string

from sklearn.model_selection import train_test_split

DATA_PATH    = os.path.join(os.path.dirname(__file__), '..', 'data', 'essays', 'training_set_rel3.tsv')
OUTPUT_DIR   = os.path.join(os.path.dirname(__file__), 'model')
FEW_SHOT_OUT = os.path.join(OUTPUT_DIR, 'few_shots.json')

os.makedirs(OUTPUT_DIR, exist_ok=True)

SCORE_RANGES = {
    1: (2, 12), 2: (1, 6), 3: (0, 3), 4: (0, 3),
    5: (0, 4),  6: (0, 4), 7: (0, 30), 8: (0, 60)
}

# Discourse / transition markers
TRANSITION_WORDS = {
    'however', 'therefore', 'moreover', 'furthermore', 'although',
    'nevertheless', 'consequently', 'additionally', 'meanwhile',
    'similarly', 'conversely', 'specifically', 'notably', 'thus',
    'hence', 'accordingly', 'subsequently', 'nonetheless', 'indeed',
    'ultimately', 'overall', 'in conclusion', 'in summary', 'for example',
    'for instance', 'in addition', 'in contrast', 'on the other hand',
    'as a result', 'in fact'
}

def clean_text(text):
    text = str(text).strip()
    text = ' '.join(text.split())
    return text

def normalize_score(score, essay_set):
    lo, hi = SCORE_RANGES.get(essay_set, (0, 10))
    return round((score - lo) / (hi - lo) * 100, 2)

def get_readability(text, words, sentences):
    """Compute Flesch Reading Ease and Gunning Fog without textstat dependency."""
    if not words or not sentences:
        return 50.0, 10.0, 0

    # syllable count (simple heuristic)
    def count_syllables(word):
        word = word.lower().strip(string.punctuation)
        if not word:
            return 1
        vowels = 'aeiouy'
        count  = 0
        prev_v = False
        for ch in word:
            is_v = ch in vowels
            if is_v and not prev_v:
                count += 1
            prev_v = is_v
        if word.endswith('e') and count > 1:
            count -= 1
        return max(1, count)

    syllables    = sum(count_syllables(w) for w in words)
    n_words      = len(words)
    n_sents      = len(sentences)
    n_syllables  = syllables

    # Flesch Reading Ease
    flesch = 206.835 - 1.015 * (n_words / n_sents) - 84.6 * (n_syllables / n_words)
    flesch = max(0.0, min(100.0, flesch))

    # Gunning Fog (complex = 3+ syllables)
    complex_words = sum(1 for w in words if count_syllables(w) >= 3)
    fog = 0.4 * ((n_words / n_sents) + 100 * (complex_words / n_words))

    return round(flesch, 2), round(fog, 2), n_syllables

def extract_features(text):
    """Extract 19 linguistic features from essay text."""
    words     = text.split()
    sentences = [s.strip() for s in re.split(r'[.!?]+', text) if s.strip()]
    unique    = set(w.lower().strip(string.punctuation) for w in words if w.strip(string.punctuation))
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

    n_words = len(words)
    n_sents = max(len(sentences), 1)

    # --- Original 5 ---
    word_count   = n_words
    sent_count   = n_sents
    unique_words = len(unique)
    avg_word_len = round(np.mean([len(w) for w in words]) if words else 0, 2)
    lexical_div  = round(len(unique) / n_words if n_words else 0, 3)

    # --- Structural 4 ---
    paragraph_count = max(len(paragraphs), 1)
    sent_lengths    = [len(s.split()) for s in sentences]
    avg_sent_len    = round(np.mean(sent_lengths) if sent_lengths else 0, 2)
    long_sent_ratio  = round(sum(1 for sl in sent_lengths if sl > 25) / n_sents, 3)
    short_sent_ratio = round(sum(1 for sl in sent_lengths if sl < 5)  / n_sents, 3)

    # --- Vocabulary richness 2 ---
    word_freq  = {}
    for w in words:
        w_clean = w.lower().strip(string.punctuation)
        if w_clean:
            word_freq[w_clean] = word_freq.get(w_clean, 0) + 1
    hapax_ratio   = round(sum(1 for v in word_freq.values() if v == 1) / max(len(word_freq), 1), 3)
    vocab_density = round(unique_words / max(np.sqrt(2 * n_words), 1), 3)  # Herdan's C

    # --- Readability 3 ---
    flesch_reading_ease, gunning_fog, syllable_count = get_readability(text, words, sentences)

    # --- Punctuation 4 ---
    comma_count     = text.count(',')
    semicolon_count = text.count(';')
    quote_count     = text.count('"') + text.count("'")
    exclaim_count   = text.count('!')

    # --- Discourse 1 ---
    text_lower       = text.lower()
    transition_score = sum(1 for tw in TRANSITION_WORDS if tw in text_lower)

    return {
        # original
        'word_count':         word_count,
        'sent_count':         sent_count,
        'unique_words':       unique_words,
        'avg_word_len':       avg_word_len,
        'lexical_div':        lexical_div,
        # structural
        'paragraph_count':    paragraph_count,
        'avg_sent_len':       avg_sent_len,
        'long_sent_ratio':    long_sent_ratio,
        'short_sent_ratio':   short_sent_ratio,
        # vocabulary
        'hapax_ratio':        hapax_ratio,
        'vocab_density':      vocab_density,
        # readability
        'flesch_reading_ease': flesch_reading_ease,
        'gunning_fog':         gunning_fog,
        'syllable_count':      syllable_count,
        # punctuation
        'comma_count':        comma_count,
        'semicolon_count':    semicolon_count,
        'quote_count':        quote_count,
        'exclaim_count':      exclaim_count,
        # discourse
        'transition_score':   transition_score,
    }

# Feature columns used by ML models
FEATURE_COLS = [
    'word_count', 'sent_count', 'unique_words', 'avg_word_len', 'lexical_div',
    'paragraph_count', 'avg_sent_len', 'long_sent_ratio', 'short_sent_ratio',
    'hapax_ratio', 'vocab_density', 'flesch_reading_ease', 'gunning_fog',
    'syllable_count', 'comma_count', 'semicolon_count', 'quote_count',
    'exclaim_count', 'transition_score',
]

def main():
    print("=" * 60)
    print("  BETC IT -- Data Preparation v2.0 (19 features)")
    print("=" * 60)

    df = pd.read_csv(DATA_PATH, sep='\t', encoding='ISO-8859-1')
    df['essay'] = df['essay'].apply(clean_text)
    df = df[df['essay'].str.len() > 50].copy()
    df['score_normalized'] = df.apply(
        lambda r: normalize_score(r['domain1_score'], r['essay_set']), axis=1
    )

    print("[...] Extracting 19 features per essay (may take ~1 min)...")
    features = df['essay'].apply(extract_features).apply(pd.Series)
    df = pd.concat([df, features], axis=1)
    print(f"[OK] Essays after cleaning: {len(df)}")

    # 70 / 15 / 15 split
    train_df, temp_df = train_test_split(df, test_size=0.30, random_state=42, stratify=df['essay_set'])
    val_df,  test_df  = train_test_split(temp_df, test_size=0.50, random_state=42, stratify=temp_df['essay_set'])

    train_df.to_csv(os.path.join(OUTPUT_DIR, 'train.csv'), index=False)
    val_df.to_csv(  os.path.join(OUTPUT_DIR, 'val.csv'),   index=False)
    test_df.to_csv( os.path.join(OUTPUT_DIR, 'test.csv'),  index=False)
    print(f"[OK] Split: Train={len(train_df)} | Val={len(val_df)} | Test={len(test_df)}")

    # Few-shot examples
    few_shots = {}
    for es in sorted(df['essay_set'].unique()):
        group  = df[df['essay_set'] == es].copy()
        lo, hi = SCORE_RANGES.get(es, (0, 10))
        mid    = (lo + hi) / 2

        best  = group.nlargest(1, 'domain1_score').iloc[0]
        mid_r = group.iloc[(group['domain1_score'] - mid).abs().argsort()[:1]].iloc[0]
        worst = group.nsmallest(1, 'domain1_score').iloc[0]

        few_shots[str(es)] = [
            {"essay": str(best['essay'])[:400],  "score": int(best['domain1_score']),
             "max": hi, "pct": round(normalize_score(best['domain1_score'], es)),  "label": "excellent"},
            {"essay": str(mid_r['essay'])[:400], "score": int(mid_r['domain1_score']),
             "max": hi, "pct": round(normalize_score(mid_r['domain1_score'], es)), "label": "average"},
            {"essay": str(worst['essay'])[:400], "score": int(worst['domain1_score']),
             "max": hi, "pct": round(normalize_score(worst['domain1_score'], es)), "label": "weak"},
        ]

    with open(FEW_SHOT_OUT, 'w', encoding='utf-8') as f:
        json.dump(few_shots, f, ensure_ascii=False, indent=2)

    print("[OK] few_shots.json saved")
    print("[OK] Data preparation complete! Next: python 3_train_model.py")

if __name__ == '__main__':
    main()
