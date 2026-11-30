"""Centralised set / multiset similarity maths used by every detector."""

from collections import Counter
from collections.abc import Collection, Hashable


def jaccard_similarity(set1: Collection[Hashable], set2: Collection[Hashable]) -> float:
    """Compute the Jaccard index (intersection over union) of two collections.

    Args:
        set1: First collection of hashable items.
        set2: Second collection of hashable items.

    Returns:
        A value in ``[0.0, 1.0]``. Returns ``0.0`` if either input is empty, so
        two empty documents are never reported as identical.
    """
    if not set1 or not set2:
        return 0.0
    a, b = set(set1), set(set2)
    return len(a & b) / len(a | b)


def weighted_jaccard_similarity(counts1: Counter[Hashable], counts2: Counter[Hashable]) -> float:
    """Compute the weighted (multiset) Jaccard index of two ``Counter`` objects.

    Defined as ``sum(min(a, b)) / sum(max(a, b))`` over all keys. Unlike the
    plain set version it respects how often an item occurs.

    Args:
        counts1: Item frequencies of the first document.
        counts2: Item frequencies of the second document.

    Returns:
        A value in ``[0.0, 1.0]``; ``0.0`` if either counter is empty.
    """
    if not counts1 or not counts2:
        return 0.0
    keys = counts1.keys() | counts2.keys()
    numerator = sum(min(counts1[k], counts2[k]) for k in keys)
    denominator = sum(max(counts1[k], counts2[k]) for k in keys)
    return numerator / denominator if denominator else 0.0


def containment_score(set_small: Collection[Hashable], set_large: Collection[Hashable]) -> float:
    """Measure how much of ``set_small`` is contained in ``set_large``.

    Useful for catching a small snippet pasted into a much larger file, where
    Jaccard would be diluted by the size difference.

    Args:
        set_small: The (usually smaller) collection to look for.
        set_large: The collection to search in.

    Returns:
        ``|small ∩ large| / |small|`` in ``[0.0, 1.0]``; ``0.0`` if
        ``set_small`` is empty.
    """
    if not set_small:
        return 0.0
    small = set(set_small)
    return len(small & set(set_large)) / len(small)
