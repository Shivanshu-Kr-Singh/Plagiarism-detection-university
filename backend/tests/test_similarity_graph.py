import pytest

from core.exceptions import GraphBuildError
from core.similarity_graph import SimilarityGraph


def test_graph_builds_from_similarity_matrix():
    graph = SimilarityGraph(0.4)
    graph.build([(1, 2, 0.9), (2, 3, 0.5), (1, 3, 0.7)])
    nx_graph = graph.get_graph()
    assert set(nx_graph.nodes) == {1, 2, 3}
    assert nx_graph.number_of_edges() == 3
    assert nx_graph[1][2]["weight"] == 0.9


def test_edges_below_threshold_are_excluded():
    graph = SimilarityGraph(0.4)
    graph.build([(1, 2, 0.39), (2, 3, 0.4)])
    nx_graph = graph.get_graph()
    assert not nx_graph.has_edge(1, 2)
    assert nx_graph.has_edge(2, 3)


def test_to_dict_structure():
    graph = SimilarityGraph(0.4)
    graph.add_node(1, student_name="Asha")
    graph.build([(1, 2, 0.8)])
    graph.add_node(1, student_name="Asha")
    data = graph.to_dict()
    assert set(data) == {"nodes", "edges"}
    assert {n["id"] for n in data["nodes"]} == {1, 2}
    assert next(n for n in data["nodes"] if n["id"] == 1)["student_name"] == "Asha"
    assert data["edges"] == [{"source": 1, "target": 2, "weight": 0.8}]


def test_build_replaces_previous_contents():
    graph = SimilarityGraph()
    graph.build([(1, 2, 0.9)])
    graph.build([(3, 4, 0.9)])
    assert set(graph.get_graph().nodes) == {3, 4}


def test_duplicate_pair_keeps_highest_weight():
    graph = SimilarityGraph()
    graph.add_edge(1, 2, 0.5)
    graph.add_edge(2, 1, 0.9)
    graph.add_edge(1, 2, 0.6)
    assert graph.get_graph()[1][2]["weight"] == 0.9


@pytest.mark.parametrize("score", [-0.1, 1.2, float("nan")])
def test_invalid_scores_raise(score):
    with pytest.raises(GraphBuildError):
        SimilarityGraph().add_edge(1, 2, score)


def test_self_pair_raises():
    with pytest.raises(GraphBuildError):
        SimilarityGraph().add_edge(1, 1, 0.9)
