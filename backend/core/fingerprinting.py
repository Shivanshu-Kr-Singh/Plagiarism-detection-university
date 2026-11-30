"""Document fingerprinting with k-gram hashing and winnowing.

Winnowing (Schleimer, Wilkerson & Aiken, 2003 - the algorithm behind MOSS)
keeps the minimum hash of every sliding window. Two documents that share a
substring of at least ``k + window - 1`` characters are guaranteed to share
at least one fingerprint, while the stored fingerprint set stays small.
"""

import hashlib

from core.config import (
    CODE_KGRAM_SIZE,
    CODE_WINNOW_WINDOW,
    TEXT_SHINGLE_SIZE,
    TEXT_WINNOW_WINDOW,
)
from core.shingling import get_char_k_grams, get_word_shingles
from core.similarity_metrics import jaccard_similarity


def hash_shingle(shingle: str) -> int:
    """Hash a shingle to a deterministic 64-bit integer.

    ``hash()`` is salted per process, so a stable digest is used instead.

    Args:
        shingle: The k-gram to hash.

    Returns:
        An unsigned 64-bit integer.
    """
    digest = hashlib.blake2b(shingle.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big")


def winnowing(hashes: list[int], window_size: int = 4) -> set[int]:
    """Select fingerprints by keeping the minimum hash of each sliding window.

    Only hash values are kept, not their positions. Positions would make the
    comparison fail as soon as a block of code is moved or a line is inserted.

    Args:
        hashes: Hashes of consecutive shingles.
        window_size: Number of hashes per window.

    Returns:
        The set of selected hash values.
    """
    if not hashes:
        return set()
    if len(hashes) <= window_size:
        return {min(hashes)}

    fingerprints: set[int] = set()
    for i in range(len(hashes) - window_size + 1):
        fingerprints.add(min(hashes[i : i + window_size]))
    return fingerprints


def get_file_fingerprints(text: str, is_code: bool = False) -> set[int]:
    """Fingerprint a document using the strategy suited to its type.

    Args:
        text: Document text (normalised source code, or cleaned prose).
        is_code: ``True`` for character k-grams, ``False`` for word shingles.

    Returns:
        The winnowed fingerprint set; empty for an empty document.
    """
    if is_code:
        shingles = get_char_k_grams(text, k=CODE_KGRAM_SIZE)
        window = CODE_WINNOW_WINDOW
    else:
        shingles = get_word_shingles(text, k=TEXT_SHINGLE_SIZE)
        window = TEXT_WINNOW_WINDOW
    return winnowing([hash_shingle(s) for s in shingles], window)


def calculate_similarity(f1: set[int], f2: set[int]) -> float:
    """Jaccard similarity of two fingerprint sets.

    Args:
        f1: Fingerprints of the first document.
        f2: Fingerprints of the second document.

    Returns:
        A value in ``[0.0, 1.0]``.
    """
    return jaccard_similarity(f1, f2)
