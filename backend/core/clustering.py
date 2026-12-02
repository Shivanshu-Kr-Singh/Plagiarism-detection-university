"""Group near-duplicate submissions with DBSCAN."""

import logging
from typing import Any

import numpy as np
from sklearn.cluster import DBSCAN

from core import config
from core.exceptions import PlagiarismEngineError

logger = logging.getLogger(__name__)

NOISE_LABEL = -1


class SubmissionClusterer:
    """Cluster submission embeddings and report suspicious groups.

    Why DBSCAN rather than K-Means
    ------------------------------
    * K-Means needs the number of clusters up front. Nobody knows how many
      groups of copied work a class contains.
    * K-Means assigns *every* point to a cluster, so an original submission is
      forced into some group. DBSCAN labels points that have no close
      neighbours as noise (``-1``), which is exactly "original work".
    * K-Means finds convex, similarly sized blobs. DBSCAN follows chains of
      neighbours, so a copy-of-a-copy-of-a-copy chain stays one cluster.
    Distances use cosine, because the direction of an embedding carries the
    meaning, not its length.
    """

    def __init__(self, eps: float = config.DBSCAN_EPS, min_samples: int = config.DBSCAN_MIN_SAMPLES) -> None:
        """Configure the clusterer.

        Args:
            eps: Maximum cosine *distance* (1 - similarity) between two
                submissions in the same neighbourhood.
            min_samples: Minimum neighbourhood size to form a cluster.
        """
        self.eps = eps
        self.min_samples = min_samples

    def cluster(self, submission_ids: list[int], embeddings: np.ndarray) -> dict[int, int]:
        """Cluster submissions by embedding similarity.

        Args:
            submission_ids: One ID per row of ``embeddings``.
            embeddings: Array of shape ``(n, d)``.

        Returns:
            ``{submission_id: cluster_label}``; label ``-1`` means the
            submission belongs to no cluster (original work).

        Raises:
            PlagiarismEngineError: If the shapes do not match.
        """
        if embeddings.ndim != 2 or embeddings.shape[0] != len(submission_ids):
            raise PlagiarismEngineError(
                f"Expected {len(submission_ids)} embedding rows, got array of shape {embeddings.shape}"
            )
        if not submission_ids:
            return {}
        labels = DBSCAN(eps=self.eps, min_samples=self.min_samples, metric="cosine").fit_predict(embeddings)
        result = {sid: int(label) for sid, label in zip(submission_ids, labels, strict=True)}
        logger.info("Clustered %d submissions into %d groups", len(result), len(set(labels) - {NOISE_LABEL}))
        return result

    def get_suspicious_groups(self, cluster_map: dict[int, int]) -> list[list[int]]:
        """Return the members of every cluster, leaving out noise points.

        Args:
            cluster_map: Output of :meth:`cluster`.

        Returns:
            Groups of submission IDs, largest group first.
        """
        groups: dict[int, list[int]] = {}
        for submission_id, label in cluster_map.items():
            if label != NOISE_LABEL:
                groups.setdefault(label, []).append(submission_id)
        return sorted((sorted(g) for g in groups.values()), key=lambda g: (-len(g), g))

    def summary_stats(self, cluster_map: dict[int, int]) -> dict[str, Any]:
        """Summarise a clustering.

        Args:
            cluster_map: Output of :meth:`cluster`.

        Returns:
            ``cluster_count``, ``largest_cluster_size``, ``noise_ratio`` and
            ``total_submissions``.
        """
        groups = self.get_suspicious_groups(cluster_map)
        total = len(cluster_map)
        noise = sum(1 for label in cluster_map.values() if label == NOISE_LABEL)
        return {
            "cluster_count": len(groups),
            "largest_cluster_size": len(groups[0]) if groups else 0,
            "noise_ratio": (noise / total) if total else 0.0,
            "total_submissions": total,
        }
