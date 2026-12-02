from unittest.mock import MagicMock

import pytest

from core.engine import ComparisonResult, PlagiarismEngine
from core.exceptions import ExplanationError
from core.explainer import PlagiarismExplainer, exact_shapley_values


@pytest.fixture
def engine() -> MagicMock:
    """A mocked engine that still uses the real scoring formula."""
    mock = MagicMock()
    mock.score_code = PlagiarismEngine.score_code
    mock.score_text = PlagiarismEngine.score_text
    mock.get_verdict = PlagiarismEngine.get_verdict
    return mock


@pytest.fixture
def explainer(engine) -> PlagiarismExplainer:
    return PlagiarismExplainer(engine)


def contribution(value: float, shap: float, applicable: bool = True) -> dict:
    return {"value": value, "shap": shap, "impact": "increases", "applicable": applicable}


def test_explain_score_returns_the_documented_keys(engine, explainer):
    engine.compare.return_value = ComparisonResult(
        "a.py", "b.py", "code", 0.9, 0.8, 0.9, 0.95, "High - Plagiarism Likely", ast_available=True
    )
    result = explainer.explain_score("a.py", "b.py")

    assert set(result) == {
        "final_score", "verdict", "base_value", "feature_contributions", "explanation_text", "dominant_signal",
    }  # fmt: skip
    assert set(result["feature_contributions"]) == {"semantic_similarity", "fingerprint_match", "ast_structural_match"}
    for entry in result["feature_contributions"].values():
        assert set(entry) == {"value", "shap", "impact", "applicable"}
        assert entry["impact"] in {"increases", "decreases", "neutral"}
    engine.compare.assert_called_once_with("a.py", "b.py", explain=False)


@pytest.mark.parametrize(
    ("semantic", "fingerprint", "ast_score", "is_code"),
    [(0.9, 0.9, 0.95, True), (0.3, 0.0, 0.1, True), (0.99, 0.0, None, True), (0.8, 0.6, None, False), (0.0, 0.0, None, False)],
)
def test_shap_values_sum_to_the_final_score(explainer, semantic, fingerprint, ast_score, is_code):
    """Shapley additivity: base value + sum of contributions == the score."""
    result = explainer.explain_values(semantic, fingerprint, ast_score, is_code)
    total = result["base_value"] + sum(c["shap"] for c in result["feature_contributions"].values())
    assert total == pytest.approx(result["final_score"], abs=1e-3)


def test_exact_shapley_matches_a_hand_computed_linear_case():
    values, base = exact_shapley_values(
        lambda r: 0.5 * r["semantic"] + 0.3 * r["fingerprint"],
        {"semantic": 1.0, "fingerprint": 1.0, "ast": 0.0},
        [{"semantic": 0.0, "fingerprint": 0.0, "ast": 0.0}],
        ("semantic", "fingerprint"),
    )
    assert base == 0.0
    assert values["semantic"] == pytest.approx(0.5)
    assert values["fingerprint"] == pytest.approx(0.3)
    assert values["ast"] == 0.0


def test_empty_background_is_rejected():
    with pytest.raises(ExplanationError):
        exact_shapley_values(lambda r: 0.0, {"semantic": 1.0}, [], ("semantic",))


def test_the_semantic_gate_removes_the_semantic_contribution(explainer):
    result = explainer.explain_values(semantic=0.99, fingerprint=0.0, ast_score=0.0, is_code=True)
    # the gate zeroes the semantic term, so a high embedding score alone cannot raise the score
    assert result["final_score"] == 0.0
    assert result["dominant_signal"] == "ORIGINAL"
    assert result["feature_contributions"]["semantic_similarity"]["shap"] < 0.1


def test_text_without_ast_marks_the_ast_feature_not_applicable(explainer):
    entry = explainer.explain_values(0.8, 0.2, None, is_code=False)["feature_contributions"]["ast_structural_match"]
    assert entry["applicable"] is False
    assert entry["shap"] == 0.0 and entry["impact"] == "neutral"


def test_custom_background_changes_the_reference(engine):
    explainer = PlagiarismExplainer(engine, background=[{"semantic": 0.1, "fingerprint": 0.0, "ast": 0.0}] * 3)
    assert explainer.explain_values(0.9, 0.9, 0.9, True)["base_value"] == pytest.approx(0.0)


class TestClassification:
    @pytest.mark.parametrize(
        ("contributions", "final", "expected"),
        [
            ({"fingerprint_match": contribution(0.9, 0.45), "ast_structural_match": contribution(0.2, 0.05),
              "semantic_similarity": contribution(0.5, 0.02)}, 0.7, "EXACT_COPY"),
            ({"fingerprint_match": contribution(0.1, 0.0), "ast_structural_match": contribution(0.9, 0.4),
              "semantic_similarity": contribution(0.5, 0.03)}, 0.5, "STRUCTURAL_COPY"),
            ({"fingerprint_match": contribution(0.0, 0.0), "ast_structural_match": contribution(0.0, 0.0, False),
              "semantic_similarity": contribution(0.9, 0.6)}, 0.63, "PARAPHRASE"),
            # near-verbatim text: high semantic share must not turn literal overlap into "paraphrase"
            ({"fingerprint_match": contribution(0.71, 0.21), "ast_structural_match": contribution(0.0, 0.0, False),
              "semantic_similarity": contribution(1.0, 0.66)}, 0.91, "EXACT_COPY"),
            ({"fingerprint_match": contribution(0.3, 0.1), "ast_structural_match": contribution(0.3, 0.1),
              "semantic_similarity": contribution(0.3, 0.1)}, 0.45, "MIXED"),
            ({"fingerprint_match": contribution(0.0, 0.0), "ast_structural_match": contribution(0.1, 0.0),
              "semantic_similarity": contribution(0.1, 0.01)}, 0.05, "ORIGINAL"),
        ],
    )  # fmt: skip
    def test_each_category(self, explainer, contributions, final, expected):
        assert explainer.classify_dominant_signal(contributions, final) == expected

    def test_without_a_final_score_small_contributions_are_original(self, explainer):
        small = {"fingerprint_match": contribution(0.1, 0.02), "semantic_similarity": contribution(0.1, 0.02)}
        assert explainer.classify_dominant_signal(small) == "ORIGINAL"


class TestExplanationText:
    @pytest.mark.parametrize("semantic", [0.0, 0.5, 1.0])
    def test_text_is_never_empty(self, explainer, semantic):
        result = explainer.explain_values(semantic, 0.5, 0.5, True)
        assert isinstance(result["explanation_text"], str) and result["explanation_text"].strip()

    def test_wording_matches_the_signal(self, explainer):
        exact = explainer.generate_explanation_text(
            {"fingerprint_match": contribution(0.9, 0.45), "semantic_similarity": contribution(0.5, 0.0)}, 0.8
        )
        structural = explainer.generate_explanation_text(
            {"fingerprint_match": contribution(0.1, 0.0), "ast_structural_match": contribution(0.9, 0.45)}, 0.6
        )
        paraphrase = explainer.generate_explanation_text(
            {"fingerprint_match": contribution(0.0, 0.0), "semantic_similarity": contribution(0.9, 0.6)}, 0.63
        )
        assert "exact text matches across 90%" in exact
        assert "refactoring" in structural
        assert "paraphras" in paraphrase
        assert "little" not in paraphrase and "nearly identical" not in structural
