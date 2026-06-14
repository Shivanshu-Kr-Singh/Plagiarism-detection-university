import hashlib
from core.shingling import get_word_shingles, get_char_k_grams
from core.similarity_metrics import jaccard_similarity

def hash_shingle(shingle):
    """Converts a string shingle into a numeric hash."""
    return int(hashlib.md5(shingle.encode('utf-8')).hexdigest(), 16)

def winnowing(hashes, window_size=4):
    """The core algorithm to select specific fingerprints from hashes."""
    fingerprints = set()
    if not hashes: return fingerprints
    if len(hashes) <= window_size:
        return set((h, i) for i, h in enumerate(hashes))

    min_pos = -1
    for i in range(len(hashes) - window_size + 1):
        window = hashes[i:i + window_size]
        min_val = min(window)
        min_idx = window.index(min_val) + i
        if min_idx != min_pos:
            fingerprints.add((min_val, min_idx))
            min_pos = min_idx
    return fingerprints

def get_file_fingerprints(text, is_code=False):
    """Generates fingerprints based on whether the input is code or text."""
    if is_code:
        shingles = get_char_k_grams(text, k=25)
        window = 8
    else:
        shingles = get_word_shingles(text, k=5)
        window = 3
        
    hashes = [hash_shingle(s) for s in shingles]
    return winnowing(hashes, window)

def calculate_similarity(f1, f2):
    return jaccard_similarity(f1, f2)