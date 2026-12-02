"""MinHash signatures and an LSH index for fast candidate retrieval.

Why this is O(n) per query instead of O(n^2) overall
----------------------------------------------------
Comparing every pair of ``n`` submissions needs ``n(n-1)/2`` comparisons, and
each full comparison (fingerprints, AST, embeddings) is expensive.

MinHash compresses each document's set of character shingles into a short
fixed-size signature (``num_perm`` integers). The probability that two
signatures agree at one position equals the Jaccard similarity of the two
shingle sets, so signatures can be compared in O(``num_perm``) regardless of
document size.

LSH then splits each signature into ``b`` bands of ``r`` rows and hashes every
band into a bucket. Two documents become *candidates* when at least one band
matches, which happens with probability ``1 - (1 - s^r)^b`` for true Jaccard
``s``. That S-curve is steep around the chosen threshold: similar pairs almost
always collide, dissimilar pairs almost never do. Querying means hashing
``b`` bands and reading ``b`` buckets: expected O(1) per document plus the size
of the result, so retrieving candidates for all ``n`` documents costs about
O(n) instead of O(n^2).

This index is a *retrieval* step only. Shingle Jaccard is a poor similarity
score for paraphrased prose, so callers must score candidates with the full
pipeline and combine this index with a semantic retriever for text.
"""

import logging
from collections.abc import Iterable

from datasketch import MinHash, MinHashLSH

from core import config
from core.exceptions import IndexingError

logger = logging.getLogger(__name__)


def char_shingles(content: str, k: int = config.MINHASH_SHINGLE_SIZE) -> set[str]:
    """Split ``content`` into the set of its overlapping character k-grams.

    Whitespace is removed first so formatting changes do not matter.

    Args:
        content: Document text or source code.
        k: Shingle length in characters.

    Returns:
        The set of distinct k-grams. A document shorter than ``k`` yields one
        shingle; an empty document yields an empty set.
    """
    squeezed = "".join(content.split())
    if not squeezed:
        return set()
    if len(squeezed) < k:
        return {squeezed}
    return {squeezed[i : i + k] for i in range(len(squeezed) - k + 1)}


class MinHashLSHIndex:
    """Index submissions by MinHash signature and retrieve similar candidates."""

    def __init__(
        self,
        threshold: float = config.MINHASH_LSH_THRESHOLD,
        num_perm: int = config.MINHASH_NUM_PERM,
        shingle_size: int = config.MINHASH_SHINGLE_SIZE,
    ) -> None:
        """Create an empty index.

        Args:
            threshold: Approximate Jaccard similarity above which two
                documents should collide in the index (0 < threshold <= 1).
            num_perm: Number of hash permutations per signature. More gives
                a more accurate estimate at a higher memory cost.
            shingle_size: Character k-gram length (5 by default).

        Raises:
            IndexingError: If ``threshold`` or ``num_perm`` is invalid.
        """
        if not 0.0 < threshold <= 1.0:
            raise IndexingError(f"threshold must be in (0, 1], got {threshold}")
        if num_perm < 16:
            raise IndexingError(f"num_perm must be at least 16, got {num_perm}")
        self.threshold = threshold
        self.num_perm = num_perm
        self.shingle_size = shingle_size
        self._lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
        self._signatures: dict[int, MinHash] = {}

    def __len__(self) -> int:
        """Return the number of indexed submissions."""
        return len(self._signatures)

    def __contains__(self, submission_id: object) -> bool:
        """Return True if ``submission_id`` is indexed."""
        return submission_id in self._signatures

    def _signature(self, content: str) -> MinHash | None:
        """Compute the MinHash of ``content``; ``None`` if it has no shingles."""
        shingles = char_shingles(content, self.shingle_size)
        if not shingles:
            return None
        signature = MinHash(num_perm=self.num_perm)
        for shingle in shingles:
            signature.update(shingle.encode("utf-8"))
        return signature

    def add_submission(self, submission_id: int, content: str) -> None:
        """Index one submission, replacing any earlier entry with the same ID.

        Args:
            submission_id: Unique submission ID.
            content: Document text or (normalised) source code.

        Raises:
            IndexingError: If the signature cannot be inserted.
        """
        signature = self._signature(content)
        if signature is None:
            logger.debug("Submission %s is empty; not indexed", submission_id)
            return
        if submission_id in self._signatures:
            self.remove_submission(submission_id)
        try:
            self._lsh.insert(submission_id, signature)
        except ValueError as exc:
            raise IndexingError(f"Could not index submission {submission_id}: {exc}") from exc
        self._signatures[submission_id] = signature

    def bulk_index(self, submissions: Iterable[tuple[int, str]]) -> None:
        """Index many submissions through datasketch's batched insertion session.

        Args:
            submissions: ``(submission_id, content)`` pairs.

        Raises:
            IndexingError: If an insertion fails.
        """
        pending: list[tuple[int, MinHash]] = []
        for submission_id, content in submissions:
            signature = self._signature(content)
            if signature is None:
                logger.debug("Submission %s is empty; not indexed", submission_id)
                continue
            if submission_id in self._signatures:
                self.remove_submission(submission_id)
            pending.append((submission_id, signature))
        try:
            with self._lsh.insertion_session() as session:
                for submission_id, signature in pending:
                    session.insert(submission_id, signature)
        except ValueError as exc:
            raise IndexingError(f"Bulk indexing failed: {exc}") from exc
        self._signatures.update(pending)
        logger.info("Indexed %d submissions (%d total)", len(pending), len(self._signatures))

    def query_similar(
        self, content: str, top_k: int = 10, exclude_id: int | None = None
    ) -> list[tuple[int, float]]:
        """Find indexed submissions likely to be similar to ``content``.

        Args:
            content: Query document.
            top_k: Maximum number of results.
            exclude_id: A submission ID to leave out (usually the query itself).

        Returns:
            ``(submission_id, estimated_jaccard)`` pairs sorted by similarity,
            highest first. Empty if the query has no shingles.
        """
        signature = self._signature(content)
        if signature is None:
            return []
        scored = [
            (candidate, float(signature.jaccard(self._signatures[candidate])))
            for candidate in self._lsh.query(signature)
            if candidate != exclude_id
        ]
        scored.sort(key=lambda item: (-item[1], item[0]))
        return scored[:top_k]

    def estimate_jaccard(self, id_a: int, id_b: int) -> float:
        """Estimate the Jaccard similarity of two indexed submissions.

        Args:
            id_a: First submission ID.
            id_b: Second submission ID.

        Returns:
            The estimate in ``[0, 1]``, or ``0.0`` if either is not indexed.
        """
        if id_a not in self._signatures or id_b not in self._signatures:
            return 0.0
        return float(self._signatures[id_a].jaccard(self._signatures[id_b]))

    def remove_submission(self, submission_id: int) -> None:
        """Remove a submission from the index. Unknown IDs are ignored.

        Args:
            submission_id: ID to remove.
        """
        if submission_id not in self._signatures:
            return
        self._lsh.remove(submission_id)
        del self._signatures[submission_id]
