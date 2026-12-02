"""TF-IDF + Latent Semantic Analysis: a fast, CPU-only pre-filter.

Why LSA is faster than a transformer
------------------------------------
A Sentence-BERT forward pass runs a 22M-parameter network over every chunk of
every document. LSA is one sparse matrix factorisation fitted once for the
whole corpus; afterwards each document is a sparse-times-dense product and a
comparison is a dot product of ~100 numbers. It is typically two to three
orders of magnitude cheaper and needs no model download.

When to prefer it: ranking many documents against one query, so only the top
few candidates need the expensive model. When not to: LSA only knows the
vocabulary of the corpus it was fitted on and has no notion of word order or
unseen synonyms, so it is a *ranking aid*, not a verdict. A low LSA score must
never be used to reject a pair outright, because a paraphrase can share few
words yet mean the same thing. Use it to choose candidates, not to exclude.
"""

import logging

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from core import config
from core.exceptions import ModelNotFittedError

logger = logging.getLogger(__name__)


class TFIDFLSAFilter:
    """TF-IDF vectoriser followed by truncated SVD (LSA)."""

    def __init__(
        self,
        n_components: int = config.LSA_COMPONENTS,
        similarity_threshold: float = config.LSA_SIMILARITY_THRESHOLD,
    ) -> None:
        """Create an unfitted filter.

        Args:
            n_components: Target dimensionality of the LSA space. It is
                reduced automatically for small corpora.
            similarity_threshold: Minimum cosine similarity for a document to
                be returned by :meth:`get_candidates`.
        """
        self.n_components = n_components
        self.similarity_threshold = similarity_threshold
        self._vectorizer: TfidfVectorizer | None = None
        self._svd: TruncatedSVD | None = None

    @property
    def is_fitted(self) -> bool:
        """True once :meth:`fit` has succeeded."""
        return self._vectorizer is not None and self._svd is not None

    def fit(self, corpus: list[str]) -> None:
        """Fit the vectoriser and SVD on a corpus.

        Args:
            corpus: Documents to learn the vocabulary and latent topics from.

        Raises:
            ModelNotFittedError: If the corpus has fewer than two documents or
                no usable vocabulary.
        """
        if len(corpus) < 2:
            raise ModelNotFittedError("LSA needs at least two documents to fit")
        vectorizer = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b", sublinear_tf=True, lowercase=True)
        try:
            matrix = vectorizer.fit_transform(corpus)
        except ValueError as exc:  # "empty vocabulary"
            raise ModelNotFittedError(f"Could not fit TF-IDF: {exc}") from exc

        components = min(self.n_components, matrix.shape[1] - 1, matrix.shape[0] - 1)
        if components < 1:
            raise ModelNotFittedError("Corpus is too small or uniform for LSA")
        svd = TruncatedSVD(n_components=components, random_state=0)
        svd.fit(matrix)
        self._vectorizer, self._svd = vectorizer, svd
        logger.info("Fitted LSA: %d docs, %d terms, %d components", *matrix.shape[:1], matrix.shape[1], components)

    def transform(self, documents: list[str]) -> np.ndarray:
        """Project documents into the L2-normalised LSA space.

        Args:
            documents: Documents to embed.

        Returns:
            An array of shape ``(len(documents), k)`` with unit-length rows.

        Raises:
            ModelNotFittedError: If called before :meth:`fit`.
        """
        if self._vectorizer is None or self._svd is None:
            raise ModelNotFittedError("TFIDFLSAFilter.fit() must be called before transform()")
        if not documents:
            return np.zeros((0, self._svd.n_components))
        reduced = self._svd.transform(self._vectorizer.transform(documents))
        return normalize(reduced)

    def similarity(self, doc1: str, doc2: str) -> float:
        """Cosine similarity of two documents in LSA space.

        Args:
            doc1: First document.
            doc2: Second document.

        Returns:
            A value clipped to ``[0, 1]``.
        """
        vectors = self.transform([doc1, doc2])
        return float(np.clip(vectors[0] @ vectors[1], 0.0, 1.0))

    def candidates_from_matrix(
        self, query_vector: np.ndarray, matrix: np.ndarray, top_k: int = config.LSA_CANDIDATES_TOP_K
    ) -> list[tuple[int, float]]:
        """Rank the rows of an already-embedded corpus against one query vector.

        Args:
            query_vector: Unit vector of shape ``(k,)``.
            matrix: Unit vectors of shape ``(n, k)``.
            top_k: Maximum number of results.

        Returns:
            ``(row_index, cosine)`` pairs at or above the threshold, best first.
        """
        if matrix.shape[0] == 0 or top_k <= 0:
            return []
        scores = matrix @ query_vector
        order = np.argsort(-scores, kind="stable")[:top_k]
        return [(int(i), float(scores[i])) for i in order if scores[i] >= self.similarity_threshold]

    def get_candidates(
        self, query_doc: str, corpus_docs: list[str], top_k: int = config.LSA_CANDIDATES_TOP_K
    ) -> list[tuple[int, float]]:
        """First-pass retrieval: the corpus documents most similar to a query.

        This is a pre-filter that decides which pairs deserve the expensive
        Sentence-Transformer comparison.

        Args:
            query_doc: The document to match.
            corpus_docs: Candidate documents.
            top_k: Maximum number of results.

        Returns:
            ``(index_into_corpus_docs, cosine)`` pairs, best first.

        Raises:
            ModelNotFittedError: If called before :meth:`fit`.
        """
        query = self.transform([query_doc])[0]
        return self.candidates_from_matrix(query, self.transform(corpus_docs), top_k)
