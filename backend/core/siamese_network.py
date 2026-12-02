"""A small trainable similarity head on top of frozen embeddings.

The self-improving loop
-----------------------
1. The engine flags a suspicious pair.
2. An instructor confirms or rejects the flag.
3. Confirmed pairs become positive training examples.
4. Rejected pairs become negative training examples.
5. Periodically retrain on the collected pairs: the model adapts to this
   institution's assignments, boilerplate and cohort, so false positives from
   shared starter code fall over time.

Two copies of the same branch (shared weights) map each embedding to a
unit-length vector, and the cosine between the two outputs is the similarity.
Training uses a contrastive loss: positives are pulled toward cosine 1,
negatives are pushed below a margin.

Until it has been trained on real labelled pairs its output is meaningless;
the ``is_trained`` flag says so, and the engine does not use it by default.
"""

import logging
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F  # noqa: N812

from core.exceptions import ModelLoadError, PlagiarismEngineError

logger = logging.getLogger(__name__)


class _Branch(nn.Module):
    """One tower: Linear -> ReLU -> Dropout -> Linear -> L2-normalise."""

    def __init__(self, embedding_dim: int, hidden_dim: int) -> None:
        """Build the tower.

        Args:
            embedding_dim: Size of the input embedding (768 for CodeBERT).
            hidden_dim: Size of the output vector.
        """
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(embedding_dim, embedding_dim),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(embedding_dim, hidden_dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Embed a batch of vectors into unit-length vectors."""
        return F.normalize(self.net(x), dim=-1)


class SiamesePlagiarismDetector:
    """Weight-sharing two-branch network that scores a pair of embeddings."""

    def __init__(
        self,
        embedding_dim: int = 768,
        hidden_dim: int = 256,
        model_path: str | None = None,
        margin: float = 0.3,
        seed: int = 0,
    ) -> None:
        """Create the network, optionally loading saved weights.

        Args:
            embedding_dim: Input embedding size.
            hidden_dim: Output vector size.
            model_path: Weights saved with :meth:`save`; random if omitted.
            margin: Cosine below which a negative pair is considered separated.
            seed: Seed for the random initialisation.

        Raises:
            ModelLoadError: If ``model_path`` cannot be loaded.
        """
        self.embedding_dim = embedding_dim
        self.hidden_dim = hidden_dim
        self.margin = margin
        torch.manual_seed(seed)
        self.branch = _Branch(embedding_dim, hidden_dim)
        self.is_trained = False
        if model_path:
            self.load(model_path)

    def _pair_cosine(self, left: torch.Tensor, right: torch.Tensor) -> torch.Tensor:
        """Cosine similarity of the two branch outputs (same weights for both)."""
        return (self.branch(left) * self.branch(right)).sum(dim=-1)

    def _loss(self, cosine: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
        """Contrastive loss: pull positives to 1, push negatives below the margin."""
        positive = labels * (1.0 - cosine).pow(2)
        negative = (1.0 - labels) * F.relu(cosine - self.margin).pow(2)
        return (positive + negative).mean()

    def train(
        self,
        positive_pairs: list[tuple[np.ndarray, np.ndarray]],
        negative_pairs: list[tuple[np.ndarray, np.ndarray]],
        epochs: int = 10,
        lr: float = 1e-4,
        batch_size: int = 32,
    ) -> dict[str, list[float]]:
        """Fit the network on labelled pairs.

        Args:
            positive_pairs: Embedding pairs of confirmed plagiarism (label 1).
            negative_pairs: Embedding pairs of original work (label 0).
            epochs: Passes over the data.
            lr: Adam learning rate.
            batch_size: Mini-batch size.

        Returns:
            ``{"loss": [...], "accuracy": [...]}`` with one value per epoch;
            accuracy uses a 0.5 decision threshold on the similarity.

        Raises:
            PlagiarismEngineError: If either list is empty or a vector has
                the wrong size.
        """
        if not positive_pairs or not negative_pairs:
            raise PlagiarismEngineError("Training needs both positive and negative pairs")
        pairs = positive_pairs + negative_pairs
        try:
            left = torch.tensor(np.stack([p[0] for p in pairs]), dtype=torch.float32)
            right = torch.tensor(np.stack([p[1] for p in pairs]), dtype=torch.float32)
        except ValueError as exc:
            raise PlagiarismEngineError(f"Embeddings have inconsistent shapes: {exc}") from exc
        if left.shape[1] != self.embedding_dim or right.shape[1] != self.embedding_dim:
            raise PlagiarismEngineError(f"Expected embeddings of size {self.embedding_dim}")
        labels = torch.tensor([1.0] * len(positive_pairs) + [0.0] * len(negative_pairs))

        optimizer = torch.optim.Adam(self.branch.parameters(), lr=lr)
        history: dict[str, list[float]] = {"loss": [], "accuracy": []}
        generator = torch.Generator().manual_seed(0)
        self.branch.train()
        for epoch in range(epochs):
            order = torch.randperm(len(labels), generator=generator)
            total_loss = 0.0
            for start in range(0, len(order), batch_size):
                idx = order[start : start + batch_size]
                optimizer.zero_grad()
                loss = self._loss(self._pair_cosine(left[idx], right[idx]), labels[idx])
                loss.backward()
                optimizer.step()
                total_loss += loss.item() * len(idx)
            self.branch.eval()
            with torch.no_grad():
                predictions = self._pair_cosine(left, right).clamp(0, 1) >= 0.5
                accuracy = float((predictions == (labels >= 0.5)).float().mean())
            self.branch.train()
            history["loss"].append(total_loss / len(labels))
            history["accuracy"].append(accuracy)
            logger.debug("epoch %d: loss=%.4f acc=%.3f", epoch + 1, history["loss"][-1], accuracy)
        self.branch.eval()
        self.is_trained = True
        return history

    def predict(self, emb1: np.ndarray, emb2: np.ndarray) -> float:
        """Similarity of two embeddings.

        Args:
            emb1: First embedding, shape ``(embedding_dim,)``.
            emb2: Second embedding.

        Returns:
            A score in ``[0, 1]``.
        """
        if not self.is_trained:
            logger.warning("SiamesePlagiarismDetector has not been trained; scores are not meaningful")
        self.branch.eval()
        with torch.no_grad():
            left = torch.tensor(emb1, dtype=torch.float32).unsqueeze(0)
            right = torch.tensor(emb2, dtype=torch.float32).unsqueeze(0)
            return float(self._pair_cosine(left, right).clamp(0, 1)[0])

    def save(self, path: str) -> None:
        """Write the weights and shape settings to ``path``.

        Args:
            path: Destination file; parent directories are created.
        """
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        torch.save(
            {
                "state_dict": self.branch.state_dict(),
                "embedding_dim": self.embedding_dim,
                "hidden_dim": self.hidden_dim,
                "is_trained": self.is_trained,
            },
            target,
        )

    def load(self, path: str) -> None:
        """Load weights written by :meth:`save`.

        Args:
            path: Saved file.

        Raises:
            ModelLoadError: If the file is missing, corrupt or has other dimensions.
        """
        try:
            payload = torch.load(path, map_location="cpu", weights_only=True)
            if (payload["embedding_dim"], payload["hidden_dim"]) != (self.embedding_dim, self.hidden_dim):
                raise ValueError(
                    f"saved dims {payload['embedding_dim']}/{payload['hidden_dim']} "
                    f"!= {self.embedding_dim}/{self.hidden_dim}"
                )
            self.branch.load_state_dict(payload["state_dict"])
            self.is_trained = bool(payload.get("is_trained", True))
        except (OSError, KeyError, ValueError, RuntimeError) as exc:
            raise ModelLoadError(f"Could not load Siamese model from {path}: {exc}") from exc
        self.branch.eval()
