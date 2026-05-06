"""
download_models.py - Download sentence-transformers model locally
Run once: python download_models.py
"""
import os, sys

MODEL_DIR = os.path.join(os.path.dirname(__file__), 'model', 'st_model')

def main():
    print("=" * 55)
    print("  Downloading: sentence-transformers/all-MiniLM-L6-v2")
    print("  Size: ~90MB  |  Saved to: model/st_model/")
    print("=" * 55)

    if os.path.exists(os.path.join(MODEL_DIR, 'config.json')):
        print(f"[OK] Model already exists at: {MODEL_DIR}")
        return

    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        print("[ERROR] sentence-transformers not installed. Run:")
        print("   pip install sentence-transformers")
        sys.exit(1)

    print("[...] Downloading from HuggingFace...")
    model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
    os.makedirs(MODEL_DIR, exist_ok=True)
    model.save(MODEL_DIR)
    print(f"[OK] Saved to: {MODEL_DIR}")

    # Quick test
    emb = model.encode(["test sentence"])
    print(f"[OK] Embedding test: shape={emb.shape} — model working correctly")
    print("=" * 55)

if __name__ == '__main__':
    main()
