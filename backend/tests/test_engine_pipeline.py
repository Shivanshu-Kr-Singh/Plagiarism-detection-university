"""Unified engine: result objects, the explanation hook and the batch pipeline."""

from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from core.engine import BatchResult, ComparisonResult, EngineConfig, PlagiarismEngine
from core.exceptions import IncomparableFilesError

T0 = datetime(2026, 4, 18, 9, 0)

SORT = """
def bubble(items):
    n = len(items)
    for i in range(n):
        for j in range(n - i - 1):
            if items[j] > items[j + 1]:
                items[j], items[j + 1] = items[j + 1], items[j]
    return items

if __name__ == "__main__":
    print(bubble([3, 1, 2]))
"""
SORT_RENAMED = SORT.replace("bubble", "order").replace("items", "arr").replace("# x", "")
SORT_WITH_EXTRA = SORT + "\nprint('done')\n"
INVENTORY = """
import json
class Inventory:
    def __init__(self, path):
        self.path = path
        self.items = {}
    def load(self):
        with open(self.path) as fh:
            self.items = json.load(fh)
    def total(self):
        return sum(i["qty"] * i["price"] for i in self.items.values())
"""
FIBONACCI = """
def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)

values = [fib(k) for k in range(10)]
print(values)
"""
CLOCK = """
import time
while True:
    try:
        stamp = time.strftime("%H:%M:%S")
        print(stamp)
        time.sleep(1)
    except KeyboardInterrupt:
        break
"""


class TestComparisonResult:
    def test_compare_returns_a_dataclass_with_an_explanation(self, make_engine, py_original, py_identical):
        result = make_engine(1.0).compare(py_original, py_identical)

        assert isinstance(result, ComparisonResult)
        assert result.overall_similarity == pytest.approx(1.0)
        assert result.ast_available is True
        assert result.verdict.startswith("High")
        assert result.dominant_signal == "EXACT_COPY"
        assert result.explanation["feature_contributions"]
        assert result.processing_time_ms > 0

    def test_shap_can_be_switched_off(self, py_original, py_identical):
        engine = PlagiarismEngine(
            EngineConfig(use_shap=False), semantic_comp=MagicMock(calculate_semantic_similarity=lambda a, b: 1.0)
        )
        assert engine.compare(py_original, py_identical).explanation == {}

    def test_legacy_dict_keeps_the_percentage_format(self, make_engine, py_original, py_identical, txt_a):
        legacy = make_engine(1.0).compare_two_files(py_original, py_identical)
        assert legacy["overall_similarity"] == "100.0%"
        assert legacy["ast_match"] == "100.0%"
        assert make_engine(1.0).compare_two_files(py_original, txt_a)["error"].startswith("Cannot compare")

    def test_to_dict_is_json_serialisable(self, make_engine, py_original, py_identical):
        import json

        json.dumps(make_engine(0.9).compare(py_original, py_identical).to_dict())

    def test_prose_versus_code_raises_from_compare(self, make_engine, py_original, txt_a):
        with pytest.raises(IncomparableFilesError):
            make_engine().compare(py_original, txt_a)


class TestOptionalModels:
    def test_codebert_replaces_the_sentence_model_for_code(self, py_original, py_identical):
        sbert = MagicMock(calculate_semantic_similarity=MagicMock(return_value=0.1))
        codebert = MagicMock(similarity=MagicMock(return_value=0.9))
        engine = PlagiarismEngine(EngineConfig(use_codebert=True), semantic_comp=sbert, codebert=codebert)

        result = engine.compare(py_original, py_identical)

        assert result.semantic_match == 0.9
        codebert.similarity.assert_called_once()
        sbert.calculate_semantic_similarity.assert_not_called()

    def test_codebert_is_not_used_for_prose(self, txt_a, txt_b):
        sbert = MagicMock(calculate_semantic_similarity=MagicMock(return_value=0.8))
        codebert = MagicMock()
        engine = PlagiarismEngine(EngineConfig(use_codebert=True), semantic_comp=sbert, codebert=codebert)
        assert engine.compare(txt_a, txt_b).semantic_match == 0.8
        codebert.similarity.assert_not_called()

    def test_gnn_score_is_combined_with_ast_using_max(self, py_original, py_unrelated):
        sbert = MagicMock(calculate_semantic_similarity=MagicMock(return_value=0.0))
        gnn = MagicMock(similarity=MagicMock(return_value=0.99))
        engine = PlagiarismEngine(EngineConfig(use_gnn=True), semantic_comp=sbert, gnn=gnn)
        assert engine.compare(py_original, py_unrelated).ast_match == 0.99

    def test_heavy_models_are_off_by_default(self, make_engine):
        engine = make_engine()
        assert engine.codebert is None and engine.gnn is None


@pytest.fixture
def class_files(write):
    """Eight submissions: a copy ring (1, 2, 3), a student with different work, and a bad file."""
    return {
        1: write("s1.py", SORT),
        2: write("s2.py", SORT_RENAMED),
        3: write("s3.py", SORT_WITH_EXTRA),
        4: write("s4.py", INVENTORY),
        5: write("s5.py", FIBONACCI),
        6: write("s6.py", CLOCK),
        7: write("s7.py", INVENTORY.replace("Inventory", "Stock").replace("total", "value")),
    }


def submissions(files, missing=None):
    # submission 1 is the earliest; 3 the latest of the copy ring
    hours = {1: 0, 2: 2, 3: 4, 4: 1, 5: 3, 6: 5, 7: 6}
    rows = [(sid, path, T0 + timedelta(hours=hours[sid])) for sid, path in files.items()]
    if missing:
        rows.append((99, missing, T0))
    return rows


class TestBatch:
    def test_batch_finds_the_copy_ring_and_its_source(self, make_engine, class_files, tmp_path):
        result = make_engine(0.5).compare_assignment_batch(7, submissions(class_files, str(tmp_path / "gone.py")))

        assert isinstance(result, BatchResult)
        assert result.assignment_id == 7
        assert result.total_submissions == 7
        assert 99 in result.skipped

        flagged = {frozenset((r.submission_id_a, r.submission_id_b)) for r in result.flagged_pairs}
        assert frozenset((1, 2)) in flagged and frozenset((1, 3)) in flagged

        ring = next(c for c in result.collusion_communities if 1 in c["members"])
        assert set(ring["members"]) >= {1, 2, 3}
        assert ring["source_submission_id"] == 1
        assert all(edge["from"] != 3 or edge["to"] != 1 for edge in ring["copy_chain"])
        assert ring["risk_level"] in {"HIGH", "MEDIUM", "LOW"}

    def test_graph_data_is_ready_for_the_frontend(self, make_engine, class_files):
        result = make_engine(0.5).compare_assignment_batch(7, submissions(class_files))
        ids = {n["id"] for n in result.graph_data["nodes"]}
        assert ids == set(class_files)
        assert all({"source", "target", "weight"} <= set(e) for e in result.graph_data["edges"])
        assert set(result.cluster_map) == set(class_files)

    def test_small_classes_compare_every_pair(self, make_engine, class_files):
        result = make_engine(0.5).compare_assignment_batch(7, submissions(class_files))
        assert result.comparisons_run == 7 * 6 // 2

    def test_pruning_runs_fewer_comparisons_but_still_finds_copies(self, class_files):
        semantic = MagicMock(calculate_semantic_similarity=lambda a, b: 0.5)
        engine = PlagiarismEngine(EngineConfig(brute_force_max=3, use_lsa_filter=False), semantic_comp=semantic)

        result = engine.compare_assignment_batch(7, submissions(class_files))

        assert result.comparisons_run < 7 * 6 // 2
        flagged = {frozenset((r.submission_id_a, r.submission_id_b)) for r in result.flagged_pairs}
        assert {frozenset((1, 2)), frozenset((1, 3)), frozenset((4, 7))} <= flagged

    def test_prose_and_code_are_never_paired(self, make_engine, class_files, txt_a, txt_b):
        rows = submissions(class_files) + [(20, txt_a, T0), (21, txt_b, T0 + timedelta(hours=1))]
        result = make_engine(0.9).compare_assignment_batch(7, rows)
        for r in result.all_results:
            assert (r.submission_id_a in (20, 21)) == (r.submission_id_b in (20, 21))
        assert any({r.submission_id_a, r.submission_id_b} == {20, 21} for r in result.flagged_pairs)

    def test_empty_assignment(self, make_engine):
        result = make_engine().compare_assignment_batch(1, [])
        assert result.total_submissions == 0 and result.comparisons_run == 0
        assert result.collusion_communities == [] and result.cluster_map == {}
