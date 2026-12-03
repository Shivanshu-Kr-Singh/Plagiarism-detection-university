"""Semantic (meaning-level) similarity using Sentence-BERT embeddings."""

import hashlib
import logging
import threading
from collections import OrderedDict
from typing import Any

from core.config import SEMANTIC_CHUNK_WORDS, SEMANTIC_MODEL_NAME

logger = logging.getLogger(__name__)

_CACHE_SIZE = 512


class SemanticComparator:
    """Compare two texts by the cosine similarity of their SBERT embeddings."""

    def __init__(self, model_name: str = SEMANTIC_MODEL_NAME) -> None:
        """Load the sentence-transformer model.

        The import is deferred so modules that only need the deterministic
        detectors (and the test suite) do not have to import PyTorch.

        Args:
            model_name: Any model name accepted by ``SentenceTransformer``.
        """
        from sentence_transformers import SentenceTransformer

        logger.info("Loading semantic model %s", model_name)
        self.model: Any = SentenceTransformer(model_name)
        self._cache: OrderedDict[str, Any] = OrderedDict()
        self._cache_lock = threading.Lock()  # background comparison jobs run in parallel threads

    @staticmethod
    def _chunk(text: str, words_per_chunk: int = SEMANTIC_CHUNK_WORDS) -> list[str]:
        """Split text into word chunks that fit the model's input window."""
        words = text.split()
        return [
            " ".join(words[i : i + words_per_chunk])
            for i in range(0, len(words), words_per_chunk)
        ]

    def _embed(self, text: str) -> Any:
        """Embed a document as the mean of its chunk embeddings.

        Results are cached by content hash. In a batch run every document is
        compared with many others, so this turns O(pairs) encodings into
        O(documents).
        """
        key = hashlib.sha1(text.encode("utf-8"), usedforsecurity=False).hexdigest()
        with self._cache_lock:
            cached = self._cache.get(key)
            if cached is not None:
                self._cache.move_to_end(key)
                return cached
        embedding = self.model.encode(self._chunk(text), convert_to_tensor=True).mean(dim=0)
        with self._cache_lock:
            self._cache[key] = embedding
            while len(self._cache) > _CACHE_SIZE:
                self._cache.popitem(last=False)
        return embedding

    def calculate_semantic_similarity(self, text1: str, text2: str) -> float:
        """Compute the cosine similarity between two documents.

        Long documents are split into chunks because the model only reads the
        first ~256 word-pieces of its input; the chunk embeddings are averaged.

        Args:
            text1: First document.
            text2: Second document.

        Returns:
            A score clipped to ``[0.0, 1.0]``. Returns ``0.0`` if either text
            is blank.
        """
        if not text1.strip() or not text2.strip():
            return 0.0

        from sentence_transformers import util

        score = float(util.cos_sim(self._embed(text1), self._embed(text2))[0][0])
        return max(0.0, min(1.0, score))
