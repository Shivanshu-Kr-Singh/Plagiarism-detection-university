"""Turn raw text into overlapping shingles (k-grams) for fingerprinting."""

import re


def get_word_shingles(text: str, k: int = 3) -> list[str]:
    """Split prose into overlapping word k-grams.

    Args:
        text: Document text. Case is ignored and punctuation dropped.
        k: Number of words per shingle.

    Returns:
        Shingles such as ``["the quick brown", "quick brown fox"]``. A text
        shorter than ``k`` words yields one shingle; an empty text yields an
        empty list.
    """
    words = re.findall(r"\w+", text.lower())
    if not words:
        return []
    if len(words) < k:
        return [" ".join(words)]
    return [" ".join(words[i : i + k]) for i in range(len(words) - k + 1)]


def get_char_k_grams(text: str, k: int = 15) -> list[str]:
    """Split source code into overlapping character k-grams.

    All whitespace is removed first so reformatting cannot hide a copy.

    Args:
        text: Source code (ideally already normalised).
        k: Number of characters per gram.

    Returns:
        The k-grams. Input shorter than ``k`` yields one gram; empty input
        yields an empty list.
    """
    content = "".join(text.split())
    if not content:
        return []
    if len(content) < k:
        return [content]
    return [content[i : i + k] for i in range(len(content) - k + 1)]
