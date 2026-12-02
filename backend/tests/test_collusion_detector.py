from datetime import datetime, timedelta
from unittest.mock import patch

import networkx as nx
import pytest

from core.collusion_detector import CollusionDetector
from core.exceptions import GraphBuildError
from core.similarity_graph import SimilarityGraph

T0 = datetime(2026, 4, 18, 9, 0, 0)


def at(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


@pytest.fixture
def graph() -> SimilarityGraph:
    g = SimilarityGraph(0.4)
    # a 3-node clique (1, 2, 3), a separate pair (10, 11), and a weak link between the groups
    g.build([(1, 2, 0.9), (2, 3, 0.85), (1, 3, 0.8), (10, 11, 0.95), (3, 10, 0.41)])
    return g


def test_three_node_clique_is_one_community(graph):
    communities = CollusionDetector(graph).detect_communities()
    assert communities[1] == communities[2] == communities[3]
    assert communities[10] == communities[11]
    assert communities[1] != communities[10]


def test_louvain_is_mocked_for_determinism(graph):
    with patch(
        "core.collusion_detector.nx_community.louvain_communities", return_value=[{1, 2}, {3, 10, 11}]
    ) as louvain:
        result = CollusionDetector(graph, seed=7).detect_communities()
    louvain.assert_called_once()
    assert louvain.call_args.kwargs == {"weight": "weight", "seed": 7}
    assert result == {1: 0, 2: 0, 3: 1, 10: 1, 11: 1}


def test_empty_graph_has_no_communities():
    assert CollusionDetector(SimilarityGraph()).detect_communities() == {}


def test_collusion_groups_exclude_singletons():
    g = SimilarityGraph(0.4)
    g.build([(1, 2, 0.9)])
    g.add_node(99)
    assert CollusionDetector(g).get_collusion_groups() == [[1, 2]]


def test_find_source_returns_earliest_timestamp(graph):
    stamps = {1: at(5), 2: at(1), 3: at(3)}
    assert CollusionDetector(graph).find_source_submission([1, 2, 3], stamps) == 2


def test_find_source_breaks_ties_by_id_and_requires_a_timestamp(graph):
    detector = CollusionDetector(graph)
    assert detector.find_source_submission([3, 1], {1: at(1), 3: at(1)}) == 1
    with pytest.raises(GraphBuildError):
        detector.find_source_submission([1, 2], {})


def test_copy_chain_is_a_directed_tree_oriented_by_time(graph):
    stamps = {1: at(5), 2: at(1), 3: at(3)}
    chain = CollusionDetector(graph).build_copy_chain([1, 2, 3], stamps)

    assert isinstance(chain, nx.DiGraph)
    assert chain.number_of_edges() == 2  # a spanning tree of 3 nodes
    assert nx.is_directed_acyclic_graph(chain)
    for source, target in chain.edges:
        assert stamps[source] < stamps[target]


def test_copy_chain_keeps_the_strongest_links(graph):
    stamps = {1: at(1), 2: at(2), 3: at(3)}
    chain = CollusionDetector(graph).build_copy_chain([1, 2, 3], stamps)
    # similarities are 0.9 (1-2), 0.85 (2-3), 0.8 (1-3): the weakest (1-3) is dropped
    assert set(chain.edges) == {(1, 2), (2, 3)}


def test_summarize_is_json_serialisable_and_complete(graph):
    import json

    stamps = {1: at(5), 2: at(1), 3: at(3), 10: at(2), 11: at(4)}
    summary = CollusionDetector(graph).summarize([1, 2, 3], stamps)
    json.dumps(summary)
    assert summary["community_size"] == 3
    assert summary["source_submission_id"] == 2
    assert summary["source_submitted_at"] == at(1).isoformat()
    assert {(e["from"], e["to"]) for e in summary["copy_chain"]} == {(2, 1), (2, 3)} or len(summary["copy_chain"]) == 2
    assert summary["risk_level"] == "HIGH"
    assert summary["average_similarity"] == pytest.approx(0.85, abs=1e-3)


@pytest.mark.parametrize(
    ("size", "average", "expected"),
    [(2, 0.9, "HIGH"), (5, 0.55, "HIGH"), (2, 0.55, "MEDIUM"), (2, 0.42, "LOW")],
)
def test_risk_levels(size, average, expected):
    assert CollusionDetector._risk_level(size, average) == expected
