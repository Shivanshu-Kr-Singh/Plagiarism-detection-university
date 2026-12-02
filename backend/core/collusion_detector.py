"""Find groups of students who copied from each other, and who copied from whom."""

import logging
from datetime import datetime
from typing import Any

import networkx as nx
from networkx.algorithms import community as nx_community

from core import config
from core.exceptions import GraphBuildError
from core.similarity_graph import SimilarityGraph

logger = logging.getLogger(__name__)


class CollusionDetector:
    """Community detection and copy-chain reconstruction on a similarity graph."""

    def __init__(self, graph: SimilarityGraph, seed: int = 42) -> None:
        """Wrap a similarity graph.

        Args:
            graph: The graph to analyse.
            seed: Random seed so Louvain gives the same answer on every run.
        """
        self.graph = graph
        self.seed = seed

    def detect_communities(self) -> dict[int, int]:
        """Partition submissions into communities with the Louvain algorithm.

        Louvain greedily moves nodes between groups to maximise *modularity*:
        the density of edges inside groups compared with what a random graph
        with the same degrees would have. It then collapses each group into a
        single node and repeats. Densely connected subgraphs, meaning students
        whose work is mutually similar, end up in one community, and no group
        count has to be chosen in advance. Edge weights (similarity) are used,
        so strong links bind tighter than weak ones.

        Returns:
            ``{submission_id: community_id}``. A submission with no similar
            partner is alone in its community.
        """
        nx_graph = self.graph.get_graph()
        if nx_graph.number_of_nodes() == 0:
            return {}
        communities = nx_community.louvain_communities(nx_graph, weight="weight", seed=self.seed)
        mapping = {
            node: community_id
            for community_id, members in enumerate(sorted(communities, key=lambda c: min(c)))
            for node in members
        }
        logger.info("Louvain found %d communities", len(set(mapping.values())))
        return mapping

    def get_collusion_groups(self, min_size: int = 2) -> list[list[int]]:
        """Return communities with at least ``min_size`` members.

        Args:
            min_size: Smallest group worth reporting.

        Returns:
            Groups of submission IDs, largest first.
        """
        groups: dict[int, list[int]] = {}
        for node, community_id in self.detect_communities().items():
            groups.setdefault(community_id, []).append(node)
        return sorted((sorted(g) for g in groups.values() if len(g) >= min_size), key=lambda g: (-len(g), g))

    def find_source_submission(self, community: list[int], timestamps: dict[int, datetime]) -> int:
        """Pick the likely original document of a group: the earliest submitted.

        This is a heuristic. The earliest file is the best available evidence of
        the source, but a student who submitted early may also simply have been
        copied from a draft.

        Args:
            community: Submission IDs in the group.
            timestamps: Submission time of each submission.

        Returns:
            The ID with the earliest timestamp (lowest ID breaks ties).

        Raises:
            GraphBuildError: If no member has a timestamp.
        """
        dated = [(timestamps[s], s) for s in community if s in timestamps and timestamps[s] is not None]
        if not dated:
            raise GraphBuildError("No submission in the community has a timestamp")
        return min(dated)[1]

    def build_copy_chain(self, community: list[int], timestamps: dict[int, datetime]) -> nx.DiGraph:
        """Reconstruct the most likely copy propagation inside a group.

        The edges kept are those of a *maximum* spanning tree of the community
        by similarity (a minimum spanning tree over distance ``1 - similarity``).
        A spanning tree is the smallest set of links that still connects the
        whole group, and picking the strongest ones gives the simplest story
        that explains the similarity: each copy is attached to the document it
        resembles most, instead of to every other copy. Each edge is then
        directed from the earlier to the later submission, which turns the
        undirected "these are alike" relation into "this was copied from that".

        Args:
            community: Submission IDs in the group.
            timestamps: Submission time of each submission. Members without a
                timestamp are treated as the latest.

        Returns:
            A directed graph whose edges carry a ``similarity`` attribute.
        """
        subgraph = self.graph.get_graph().subgraph(community)
        distance = nx.Graph()
        distance.add_nodes_from(subgraph.nodes)
        for a, b, data in subgraph.edges(data=True):
            distance.add_edge(a, b, distance=1.0 - data["weight"], similarity=data["weight"])
        tree = nx.minimum_spanning_tree(distance, weight="distance")

        latest = datetime.max
        chain = nx.DiGraph()
        for node in tree.nodes:
            chain.add_node(node, submitted_at=timestamps.get(node))
        for a, b, data in tree.edges(data=True):
            earlier, later = sorted((a, b), key=lambda n: (timestamps.get(n) or latest, n))
            chain.add_edge(earlier, later, similarity=data["similarity"])
        return chain

    def summarize(self, community: list[int], timestamps: dict[int, datetime]) -> dict[str, Any]:
        """Produce a JSON-serialisable report for one suspected group.

        Args:
            community: Submission IDs in the group.
            timestamps: Submission time of each submission.

        Returns:
            ``community_size``, ``members``, ``source_submission_id``,
            ``source_submitted_at`` (ISO 8601), ``copy_chain`` (list of
            ``{"from", "to", "similarity"}``), ``average_similarity`` and
            ``risk_level`` (``HIGH``, ``MEDIUM`` or ``LOW``).
        """
        source = self.find_source_submission(community, timestamps)
        chain = self.build_copy_chain(community, timestamps)
        edges = [
            {"from": u, "to": v, "similarity": round(data["similarity"], 4)}
            for u, v, data in sorted(chain.edges(data=True), key=lambda e: (e[0], e[1]))
        ]
        subgraph = self.graph.get_graph().subgraph(community)
        weights = [d["weight"] for _, _, d in subgraph.edges(data=True)]
        average = sum(weights) / len(weights) if weights else 0.0
        return {
            "community_size": len(community),
            "members": sorted(community),
            "source_submission_id": source,
            "source_submitted_at": timestamps[source].isoformat(),
            "copy_chain": edges,
            "average_similarity": round(average, 4),
            "risk_level": self._risk_level(len(community), average),
        }

    @staticmethod
    def _risk_level(size: int, average_similarity: float) -> str:
        """Classify a group from its size and mean internal similarity."""
        if average_similarity >= config.COLLUSION_HIGH_AVG_SIMILARITY or (
            size >= config.COLLUSION_HIGH_SIZE and average_similarity >= config.COLLUSION_MEDIUM_AVG_SIMILARITY
        ):
            return "HIGH"
        if average_similarity >= config.COLLUSION_MEDIUM_AVG_SIMILARITY:
            return "MEDIUM"
        return "LOW"
