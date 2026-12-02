import pytest

torch = pytest.importorskip("torch")
nx = pytest.importorskip("networkx")

from core.exceptions import GraphBuildError  # noqa: E402
from core.pdg_gnn import NODE_FEATURE_DIM, GNNSimilarityModel, PDGBuilder  # noqa: E402

SUM_LOOP = """
def total(values):
    result = 0
    for v in values:
        if v > 0:
            result = result + v
    return result
"""

SUM_RENAMED = SUM_LOOP.replace("total", "add_up").replace("values", "numbers").replace("result", "acc").replace(" v ", " n ").replace("v >", "n >").replace("+ v", "+ n")

UNRELATED = """
class Inventory:
    def __init__(self, path):
        self.path = path
        self.items = {}
    def load(self):
        with open(self.path) as handle:
            self.items = handle.read()
"""


def edges_of_kind(graph, kind):
    return {(u, v) for u, v, d in graph.edges(data=True) if d[kind]}


class TestPDGBuilder:
    def test_nodes_carry_attributes(self):
        graph = PDGBuilder().build_pdg("x = 1\ny = x + 2\n")
        assert graph.number_of_nodes() == 2
        first = graph.nodes[0]
        assert first["node_type"] == "Assign"
        assert first["line_number"] == 1
        assert first["variables_defined"] == ["x"]
        assert graph.nodes[1]["variables_used"] == ["x"]

    def test_data_dependency_edge_follows_the_variable(self):
        graph = PDGBuilder().build_pdg("x = 1\ny = x + 2\nz = 5\n")
        assert edges_of_kind(graph, "data") == {(0, 1)}

    def test_control_edges_connect_a_statement_to_its_body(self):
        graph = PDGBuilder().build_pdg("for i in range(3):\n    print(i)\n    if i:\n        pass\n")
        control = edges_of_kind(graph, "control")
        assert (0, 1) in control and (0, 2) in control and (2, 3) in control

    def test_method_call_counts_as_a_definition(self):
        graph = PDGBuilder().build_pdg("items = []\nitems.append(1)\nprint(items)\n")
        assert (1, 2) in edges_of_kind(graph, "data")

    def test_invalid_python_raises(self):
        with pytest.raises(GraphBuildError):
            PDGBuilder().build_pdg("def broken(:")

    def test_empty_program_has_no_nodes(self):
        assert PDGBuilder().build_pdg("").number_of_nodes() == 0


class TestGNN:
    @pytest.fixture(scope="class")
    def model(self):
        return GNNSimilarityModel()

    def test_encode_graph_returns_a_tensor(self, model):
        embedding = model.encode_graph(PDGBuilder().build_pdg(SUM_LOOP))
        assert isinstance(embedding, torch.Tensor)
        assert embedding.ndim == 1
        assert embedding.shape[0] == 2 * model.hidden_dim + 2 * NODE_FEATURE_DIM

    def test_empty_graph_cannot_be_embedded(self, model):
        with pytest.raises(GraphBuildError):
            model.encode_graph(nx.DiGraph())

    def test_identical_and_renamed_programs_match(self, model):
        assert model.similarity(SUM_LOOP, SUM_LOOP) == pytest.approx(1.0, abs=1e-5)
        assert model.similarity(SUM_LOOP, SUM_RENAMED) == pytest.approx(1.0, abs=1e-5)

    def test_unrelated_program_scores_much_lower(self, model):
        assert model.similarity(SUM_LOOP, UNRELATED) < 0.5

    def test_scores_are_in_unit_interval_and_invalid_code_scores_zero(self, model):
        assert 0.0 <= model.similarity(SUM_LOOP, UNRELATED) <= 1.0
        assert model.similarity("def broken(:", SUM_LOOP) == 0.0
        assert model.similarity("", SUM_LOOP) == 0.0

    def test_scores_are_reproducible(self):
        assert GNNSimilarityModel(seed=3).similarity(SUM_LOOP, UNRELATED) == GNNSimilarityModel(seed=3).similarity(
            SUM_LOOP, UNRELATED
        )
