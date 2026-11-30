from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core import config
from core.engine import PlagiarismEngine


def pct(value: str) -> float:
    return float(value.rstrip("%"))


class TestIdenticalFiles:
    def test_identical_python_is_about_100_percent(self, make_engine, py_original, py_identical):
        result = make_engine(semantic_value=1.0).compare_two_files(py_original, py_identical)

        assert pct(result["overall_similarity"]) == pytest.approx(100.0, abs=0.01)
        assert pct(result["ast_match"]) == pytest.approx(100.0)
        assert pct(result["fingerprint_match"]) == pytest.approx(100.0)
        assert result["verdict"] == "High - Plagiarism Likely"

    def test_identical_text_is_about_100_percent(self, make_engine, txt_a, txt_b):
        result = make_engine(semantic_value=1.0).compare_two_files(txt_a, txt_b)

        assert pct(result["overall_similarity"]) == pytest.approx(100.0, abs=0.01)
        assert result["ast_match"] == "N/A"
        assert result["type"] == "text"

    def test_score_never_exceeds_100_percent(self, make_engine, py_original, py_identical):
        # 0.5 + 0.5 + 0.2 would be 120% without clipping
        result = make_engine(semantic_value=1.0).compare_two_files(py_original, py_identical)
        assert pct(result["overall_similarity"]) <= 100.0

    def test_renamed_variables_and_changed_comments_are_still_caught(self, make_engine, py_original, py_disguised):
        result = make_engine(semantic_value=0.9).compare_two_files(py_original, py_disguised)

        assert pct(result["overall_similarity"]) >= 95.0
        assert result["verdict"].startswith("High")


class TestEmptyFiles:
    def test_two_empty_python_files_score_zero(self, make_engine, py_empty, write):
        other = write("other_empty.py", "")
        # Even a (wrongly) high semantic score must not matter.
        result = make_engine(semantic_value=0.95).compare_two_files(py_empty, other)

        assert result["overall_similarity"] == "0.0%"
        assert result["verdict"].startswith("Low")

    def test_two_empty_text_files_score_zero(self, make_engine, txt_empty, write):
        other = write("other_empty.txt", "")
        result = make_engine(semantic_value=0.95).compare_two_files(txt_empty, other)

        assert result["overall_similarity"] == "0.0%"

    def test_empty_versus_real_file_scores_zero(self, make_engine, py_empty, py_original):
        result = make_engine(semantic_value=0.95).compare_two_files(py_empty, py_original)
        assert result["overall_similarity"] == "0.0%"


class TestDifferentFileTypes:
    def test_different_programming_languages_skip_ast(self, make_engine, cpp_a, java_b):
        result = make_engine(semantic_value=0.9).compare_two_files(cpp_a, java_b)

        assert "error" not in result
        assert result["type"] == "code"
        assert result["ast_match"] == "N/A"

    def test_python_versus_cpp_skips_ast(self, make_engine, py_original, cpp_a):
        result = make_engine(semantic_value=0.9).compare_two_files(py_original, cpp_a)
        assert result["ast_match"] == "N/A"

    def test_identical_non_python_code_can_still_reach_100_percent(self, make_engine, cpp_a, write):
        copy = write("copy.cpp", Path(cpp_a).read_text())
        result = make_engine(semantic_value=1.0).compare_two_files(cpp_a, copy)
        assert pct(result["overall_similarity"]) == pytest.approx(100.0, abs=0.01)

    def test_prose_versus_code_is_rejected(self, make_engine, txt_a, py_original):
        result = make_engine().compare_two_files(txt_a, py_original)
        assert "Cannot compare" in result["error"]

    def test_unsupported_extension_returns_error(self, make_engine, write, txt_a):
        result = make_engine().compare_two_files(write("notes.xyz", "hello"), txt_a)
        assert "Unsupported file type" in result["error"]

    def test_missing_file_returns_error(self, make_engine, txt_a, tmp_path):
        result = make_engine().compare_two_files(str(tmp_path / "nope.txt"), txt_a)
        assert "error" in result

    def test_corrupt_pdf_returns_error_instead_of_garbage_text(self, make_engine, write, txt_a):
        result = make_engine().compare_two_files(write("broken.pdf", "not a pdf"), write("b.pdf", "also not"))
        assert "error" in result


class TestSemanticGate:
    def test_gate_zeroes_semantic_when_all_structural_signals_are_low(self):
        assert PlagiarismEngine.score_code(ast_score=0.05, fingerprint_score=0.05, semantic_score=0.95) == pytest.approx(
            0.5 * 0.05 + 0.5 * 0.05
        )

    def test_gate_opens_when_ast_is_at_the_threshold(self):
        # 0.1 is not "< 0.1", so the semantic bonus applies
        score = PlagiarismEngine.score_code(ast_score=0.1, fingerprint_score=0.0, semantic_score=1.0)
        assert score == pytest.approx(0.5 * 0.1 + 0.2 * 1.0)

    def test_gate_opens_when_only_fingerprint_is_high(self):
        score = PlagiarismEngine.score_code(ast_score=0.0, fingerprint_score=0.5, semantic_score=0.5)
        assert score == pytest.approx(0.5 * 0.5 + 0.2 * 0.5)

    def test_gate_without_ast_depends_on_fingerprint_only(self):
        assert PlagiarismEngine.score_code(None, 0.05, 0.99) == pytest.approx(0.8 * 0.05)

    def test_unrelated_code_cannot_be_flagged_by_embeddings_alone(self, make_engine, cpp_a, java_b):
        result = make_engine(semantic_value=0.99).compare_two_files(cpp_a, java_b)

        assert result["overall_similarity"] == "0.0%"
        assert result["semantic_match"] == "99.0%"  # raw value is still reported
        assert result["verdict"].startswith("Low")

    def test_text_scoring_has_no_gate(self):
        assert PlagiarismEngine.score_text(0.0, 1.0) == pytest.approx(config.TEXT_SEMANTIC_WEIGHT)


class TestVerdict:
    @pytest.mark.parametrize(
        ("score", "prefix"),
        [(0.61, "High"), (0.6, "Medium"), (0.31, "Medium"), (0.3, "Low"), (0.0, "Low")],
    )
    def test_boundaries(self, score, prefix):
        assert PlagiarismEngine.get_verdict(score).startswith(prefix)


class TestConstruction:
    def test_default_constructor_builds_a_semantic_comparator(self):
        with patch("core.engine.SemanticComparator") as comparator_cls:
            comparator_cls.return_value = MagicMock()
            engine = PlagiarismEngine()

        comparator_cls.assert_called_once_with()
        assert engine.semantic_comp is comparator_cls.return_value
