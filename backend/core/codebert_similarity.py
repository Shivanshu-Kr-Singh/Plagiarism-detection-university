"""Code similarity with CodeBERT embeddings (optional, heavy).

Why CodeBERT instead of a general sentence model for code
---------------------------------------------------------
``microsoft/codebert-base`` was pre-trained on millions of function and
documentation pairs across six languages. Its tokenizer splits identifiers
into sub-words (``getUserName`` -> ``get``, ``User``, ``Name``) and the model
learned how code tokens relate to each other, so it represents what a snippet
*does* better than a model trained on prose such as MiniLM.

Two honest caveats:

* The base model is not fine-tuned for similarity. Measured on sample
  programs, the raw cosine of *unrelated* programs was 0.98 and of copies
  0.999 (the embedding space is anisotropic). So each embedding is centred by
  subtracting the mean embedding of a few reference programs, and the cosine
  is rescaled with a baseline, ``(cos - baseline) / (1 - baseline)`` (see
  ``CODEBERT_COSINE_BASELINE``). After this, unrelated programs scored about
  0.65 before rescaling and copies about 1.0. The baseline comes from a
  handful of cases, so re-measure it on your own submissions.
* It is robust to renamed variables and changed comments, but not immune to
  them. Normalise code first and treat the score as one signal among several.
"""

import logging
from typing import Any

import numpy as np

from core import config
from core.exceptions import ModelLoadError
from core.reference_code import REFERENCE_PROGRAMS

logger = logging.getLogger(__name__)

_CHUNK_BATCH_SIZE = 8


class CodeBERTComparator:
    """Embed code with CodeBERT and compare embeddings by cosine similarity."""

    def __init__(
        self,
        model_name: str = config.CODEBERT_MODEL_NAME,
        device: str = "auto",
        cosine_baseline: float = config.CODEBERT_COSINE_BASELINE,
    ) -> None:
        """Configure the comparator. Nothing is downloaded until first use.

        Args:
            model_name: HuggingFace model ID.
            device: ``"auto"`` (CUDA if available, else CPU), ``"cpu"`` or ``"cuda"``.
            cosine_baseline: Raw cosine that corresponds to "unrelated" code.
        """
        self.model_name = model_name
        self.device_name = device
        self.cosine_baseline = cosine_baseline
        self._tokenizer: Any = None
        self._model: Any = None
        self._device: Any = None
        self._centre: np.ndarray | None = None

    def _ensure_loaded(self) -> None:
        """Download (first time) and load the tokenizer and model.

        Raises:
            ModelLoadError: If the model cannot be loaded.
        """
        if self._model is not None:
            return
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer

            if self.device_name == "auto":
                self._device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            else:
                self._device = torch.device(self.device_name)
            logger.info("Loading %s on %s", self.model_name, self._device)
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self._model = AutoModel.from_pretrained(self.model_name).to(self._device).eval()
        except Exception as exc:  # network, disk, version and CUDA errors all end up here
            self._model = None
            raise ModelLoadError(f"Could not load {self.model_name}: {exc}") from exc

    def encode(self, code: str) -> np.ndarray:
        """Embed one code snippet as a fixed-size vector.

        Snippets longer than the model window are split into 512-token chunks.
        Each chunk is mean-pooled over its tokens, and the chunk vectors are
        averaged, weighted by their token counts.

        Args:
            code: Source code.

        Returns:
            A float32 vector of shape ``(hidden_size,)`` (768 for CodeBERT).
            A blank snippet gives the zero vector.

        Raises:
            ModelLoadError: If the model cannot be loaded.
        """
        self._ensure_loaded()
        import torch

        hidden_size = int(self._model.config.hidden_size)
        if not code.strip():
            return np.zeros(hidden_size, dtype=np.float32)

        encoded = self._tokenizer(
            code,
            max_length=config.CODEBERT_MAX_TOKENS,
            truncation=True,
            stride=0,
            return_overflowing_tokens=True,
            padding=True,
            return_tensors="pt",
        )
        input_ids, attention_mask = encoded["input_ids"], encoded["attention_mask"]

        sums, count = torch.zeros(hidden_size, device=self._device), 0.0
        with torch.no_grad():
            for start in range(0, input_ids.shape[0], _CHUNK_BATCH_SIZE):
                ids = input_ids[start : start + _CHUNK_BATCH_SIZE].to(self._device)
                mask = attention_mask[start : start + _CHUNK_BATCH_SIZE].to(self._device)
                hidden = self._model(input_ids=ids, attention_mask=mask).last_hidden_state
                weights = mask.unsqueeze(-1).to(hidden.dtype)
                sums += (hidden * weights).sum(dim=(0, 1))
                count += float(weights.sum())
        return (sums / max(count, 1.0)).cpu().numpy().astype(np.float32)

    @staticmethod
    def _cosine(a: np.ndarray, b: np.ndarray) -> float:
        """Cosine similarity of two vectors; 0.0 if either has zero length."""
        norm = float(np.linalg.norm(a) * np.linalg.norm(b))
        return float(a @ b) / norm if norm > 0 else 0.0

    def _reference_centre(self) -> np.ndarray:
        """Mean embedding of the reference programs (computed once)."""
        if self._centre is None:
            self._centre = np.mean([self.encode(code) for code in REFERENCE_PROGRAMS], axis=0)
        return self._centre

    def _centred_cosine(self, a: np.ndarray, b: np.ndarray) -> float:
        """Cosine similarity after removing the shared component of all code embeddings."""
        centre = self._reference_centre()
        return self._cosine(a - centre, b - centre)

    def _calibrate(self, raw_cosine: float) -> float:
        """Rescale a raw cosine so the 'unrelated' baseline maps to 0."""
        scaled = (raw_cosine - self.cosine_baseline) / (1.0 - self.cosine_baseline)
        return float(min(1.0, max(0.0, scaled)))

    def similarity(self, code1: str, code2: str) -> float:
        """Calibrated similarity of two code snippets.

        Args:
            code1: First snippet.
            code2: Second snippet.

        Returns:
            A score in ``[0, 1]``; ``0.0`` if either snippet is blank.

        Raises:
            ModelLoadError: If the model cannot be loaded.
        """
        if not code1.strip() or not code2.strip():
            return 0.0
        return self._calibrate(self._centred_cosine(self.encode(code1), self.encode(code2)))

    def batch_similarity(self, pairs: list[tuple[str, str]]) -> list[float]:
        """Score many pairs, encoding each distinct snippet only once.

        Args:
            pairs: ``(code1, code2)`` pairs.

        Returns:
            One score per pair, in order. Empty input gives an empty list.

        Raises:
            ModelLoadError: If the model cannot be loaded.
        """
        if not pairs:
            return []
        embeddings: dict[str, np.ndarray] = {}
        for text in {t for pair in pairs for t in pair if t.strip()}:
            embeddings[text] = self.encode(text)
        return [
            self._calibrate(self._centred_cosine(embeddings[a], embeddings[b])) if a.strip() and b.strip() else 0.0
            for a, b in pairs
        ]
