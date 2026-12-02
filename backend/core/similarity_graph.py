"""Weighted similarity graph over the submissions of one assignment."""

import logging
import math
from typing import Any

import networkx as nx

from core import config
from core.exceptions import GraphBuildError

logger = logging.getLogger(__name__)


class SimilarityGraph:
    """Undirected graph: nodes are submissions, edge weights are similarities in [0, 1]."""

    def __init__(self, similarity_threshold: float = config.GRAPH_EDGE_THRESHOLD) -> None:
        """Create an empty graph.

        Args:
            similarity_threshold: Pairs scoring below this are not connected.
        """
        self.similarity_threshold = similarity_threshold
        self._graph: nx.Graph = nx.Graph()

    def build(self, similarity_matrix: list[tuple[int, int, float]]) -> None:
        """Replace the graph contents with edges from pairwise scores.

        Args:
            similarity_matrix: ``(submission_id_a, submission_id_b, score)``
                triples. Pairs below the threshold are ignored.

        Raises:
            GraphBuildError: If a score is not a number in ``[0, 1]`` or a
                pair refers to the same submission twice.
        """
        self._graph = nx.Graph()
        self.add_edges(similarity_matrix)

    def add_edges(self, similarity_matrix: list[tuple[int, int, float]]) -> None:
        """Add many scored pairs without clearing existing nodes or edges.

        Args:
            similarity_matrix: ``(submission_id_a, submission_id_b, score)`` triples.

        Raises:
            GraphBuildError: On an invalid score or a self-pair.
        """
        for id_a, id_b, score in similarity_matrix:
            self.add_edge(id_a, id_b, score)
        logger.info(
            "Built similarity graph: %d nodes, %d edges (threshold %.2f)",
            self._graph.number_of_nodes(),
            self._graph.number_of_edges(),
            self.similarity_threshold,
        )

    def add_node(self, node_id: int, /, **attributes: Any) -> None:
        """Add a submission node (or update its attributes).

        Args:
            node_id: Submission ID. Positional-only, so ``submission_id`` can
                also be stored as an attribute.
            **attributes: Extra data stored on the node, e.g. ``student_name``.
        """
        self._graph.add_node(node_id, **attributes)

    def add_edge(self, id_a: int, id_b: int, score: float) -> None:
        """Connect two submissions if their similarity reaches the threshold.

        If the pair already has an edge, the higher weight is kept.

        Args:
            id_a: First submission ID.
            id_b: Second submission ID.
            score: Similarity in ``[0, 1]``.

        Raises:
            GraphBuildError: On an invalid score or a self-pair.
        """
        if id_a == id_b:
            raise GraphBuildError(f"Cannot compare submission {id_a} with itself")
        if not isinstance(score, int | float) or math.isnan(score) or not 0.0 <= score <= 1.0:
            raise GraphBuildError(f"Similarity must be in [0, 1], got {score!r}")
        if score < self.similarity_threshold:
            return
        existing = self._graph.get_edge_data(id_a, id_b)
        if existing is None or score > existing["weight"]:
            self._graph.add_edge(id_a, id_b, weight=float(score))

    def get_graph(self) -> nx.Graph:
        """Return the underlying NetworkX graph."""
        return self._graph

    def to_dict(self) -> dict[str, Any]:
        """Serialise for the frontend (D3.js / Cytoscape.js).

        Returns:
            ``{"nodes": [{"id": ..., ...attributes}],
            "edges": [{"source": ..., "target": ..., "weight": ...}]}``.
        """
        nodes = [{"id": node, **attrs} for node, attrs in self._graph.nodes(data=True)]
        edges = [
            {"source": a, "target": b, "weight": data["weight"]} for a, b, data in self._graph.edges(data=True)
        ]
        return {"nodes": nodes, "edges": edges}
