"""Explain a similarity score: which signals raised it, and by how much.

Why explainability matters for academic integrity
-------------------------------------------------
A plagiarism score alone is not defensible in a disciplinary hearing. These
explanations make the system auditable: an instructor can say exactly *which*
signals triggered the flag and *why*, and the student can see the same
evidence.

Shapley values, computed exactly
--------------------------------
The final score is a function ``f(semantic, fingerprint, ast)`` of three
numbers. A Shapley value is each feature's average marginal contribution over
every order in which the features could be "switched on", starting from a
reference of typical unrelated submissions. With only three features there are
just eight feature subsets, so the values are computed *exactly* by
enumeration. That makes them deterministic and fast, and it avoids the
sampling noise, background-set cost and extra dependency of ``shap``'s
``KernelExplainer``, which approximates the same quantity.

The values obey additivity: ``base_value + sum(shap) == final_score``.
"""

import itertools
import logging
import math
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from core import config
from core.exceptions import ExplanationError

if TYPE_CHECKING:
    from core.engine import PlagiarismEngine

logger = logging.getLogger(__name__)

FEATURES: tuple[str, ...] = ("semantic", "fingerprint", "ast")
FEATURE_LABELS: dict[str, str] = {
    "semantic": "semantic_similarity",
    "fingerprint": "fingerprint_match",
    "ast": "ast_structural_match",
}
_NEUTRAL_BAND = 0.005


def exact_shapley_values(
    function: Callable[[dict[str, float]], float],
    instance: dict[str, float],
    background: Sequence[dict[str, float]],
    features: Sequence[str],
) -> tuple[dict[str, float], float]:
    """Compute exact Shapley values of ``function`` at ``instance``.

    The value of a feature subset ``S`` is the average of ``function`` over the
    background rows, with the features in ``S`` fixed to the instance's values
    and the others taken from the background row.

    Args:
        function: Maps a feature dict to a score.
        instance: The feature values being explained.
        background: Reference rows (typical unrelated submissions).
        features: The features that take part. Others stay at the background value.

    Returns:
        ``(shapley_values, base_value)`` where ``base_value`` is the mean
        score of the background, so ``base_value + sum(values) == function(instance)``.

    Raises:
        ExplanationError: If the background is empty.
    """
    if not background:
        raise ExplanationError("Background set must contain at least one row")
    n = len(features)

    def coalition_value(subset: frozenset[str]) -> float:
        total = 0.0
        for row in background:
            mixed = {name: (instance[name] if name in subset else row[name]) for name in row}
            total += function(mixed)
        return total / len(background)

    cache: dict[frozenset[str], float] = {}

    def value(subset: frozenset[str]) -> float:
        if subset not in cache:
            cache[subset] = coalition_value(subset)
        return cache[subset]

    shapley: dict[str, float] = dict.fromkeys(FEATURES, 0.0)
    for feature in features:
        others = [f for f in features if f != feature]
        for size in range(n):
            weight = math.factorial(size) * math.factorial(n - size - 1) / math.factorial(n)
            for combo in itertools.combinations(others, size):
                subset = frozenset(combo)
                shapley[feature] += weight * (value(subset | {feature}) - value(subset))
    return shapley, value(frozenset())


class PlagiarismExplainer:
    """Explain the scores produced by a :class:`~core.engine.PlagiarismEngine`."""

    def __init__(
        self,
        engine: "PlagiarismEngine",
        background: Sequence[dict[str, float]] | None = None,
    ) -> None:
        """Create an explainer.

        Args:
            engine: The engine whose scoring formula is explained.
            background: Reference rows with ``semantic``, ``fingerprint`` and
                ``ast`` values of unrelated pairs (about 50 is typical). If
                omitted, typical values from ``core.config`` are used.
        """
        self.engine = engine
        self.background = list(background) if background else None

    def _background_for(self, is_code: bool) -> list[dict[str, float]]:
        """The reference rows for code or prose."""
        if self.background:
            return self.background
        return [dict(config.EXPLAIN_BASELINE_CODE if is_code else config.EXPLAIN_BASELINE_TEXT)]

    def explain_values(
        self, semantic: float, fingerprint: float, ast_score: float | None, is_code: bool
    ) -> dict[str, Any]:
        """Explain a score from its three signals.

        Args:
            semantic: Semantic similarity in ``[0, 1]``.
            fingerprint: Fingerprint similarity in ``[0, 1]``.
            ast_score: Structural similarity, or ``None`` if not applicable
                (prose, or code without an AST).
            is_code: ``True`` for source code.

        Returns:
            The explanation dict described in :meth:`explain_score`.

        Raises:
            ExplanationError: If the background set is empty.
        """
        engine_cls = self.engine
        if is_code and ast_score is not None:
            active = FEATURES

            def function(row: dict[str, float]) -> float:
                return engine_cls.score_code(row["ast"], row["fingerprint"], row["semantic"])
        elif is_code:
            active = ("semantic", "fingerprint")

            def function(row: dict[str, float]) -> float:
                return engine_cls.score_code(None, row["fingerprint"], row["semantic"])
        else:
            active = ("semantic", "fingerprint")

            def function(row: dict[str, float]) -> float:
                return engine_cls.score_text(row["fingerprint"], row["semantic"])

        instance = {"semantic": semantic, "fingerprint": fingerprint, "ast": ast_score or 0.0}
        shap_values, base_value = exact_shapley_values(function, instance, self._background_for(is_code), active)
        final_score = function(instance)

        contributions: dict[str, dict[str, Any]] = {}
        for feature in FEATURES:
            shap_value = shap_values[feature]
            if feature not in active:
                impact = "neutral"
            elif shap_value > _NEUTRAL_BAND:
                impact = "increases"
            elif shap_value < -_NEUTRAL_BAND:
                impact = "decreases"
            else:
                impact = "neutral"
            contributions[FEATURE_LABELS[feature]] = {
                "value": round(instance[feature], 4),
                "shap": round(shap_value, 4),
                "impact": impact,
                "applicable": feature in active,
            }

        return {
            "final_score": round(final_score, 4),
            "verdict": engine_cls.get_verdict(final_score),
            "base_value": round(base_value, 4),
            "feature_contributions": contributions,
            "explanation_text": self.generate_explanation_text(contributions, final_score),
            "dominant_signal": self.classify_dominant_signal(contributions, final_score),
        }

    def explain_score(self, file1_path: str, file2_path: str) -> dict[str, Any]:
        """Compare two files and explain the resulting score.

        Args:
            file1_path: First file.
            file2_path: Second file.

        Returns:
            ``final_score`` (0-1), ``verdict``, ``base_value``,
            ``feature_contributions`` (per feature: ``value``, ``shap``,
            ``impact``, ``applicable``), ``explanation_text`` and
            ``dominant_signal`` (``EXACT_COPY``, ``STRUCTURAL_COPY``,
            ``PARAPHRASE``, ``MIXED`` or ``ORIGINAL``).

        Raises:
            PlagiarismEngineError: If the files cannot be read or compared.
        """
        result = self.engine.compare(file1_path, file2_path, explain=False)
        return self.explain_values(
            semantic=result.semantic_match,
            fingerprint=result.fingerprint_match,
            ast_score=result.ast_match if result.ast_available else None,
            is_code=result.file_type == "code",
        )

    @staticmethod
    def _positive_shares(contributions: dict[str, dict[str, Any]]) -> dict[str, float]:
        """Each feature's share of the total positive contribution."""
        positive = {k: max(v["shap"], 0.0) for k, v in contributions.items() if v.get("applicable", True)}
        total = sum(positive.values())
        return {k: (v / total if total > 0 else 0.0) for k, v in positive.items()}

    def classify_dominant_signal(
        self, feature_contributions: dict[str, dict[str, Any]], final_score: float | None = None
    ) -> str:
        """Name the kind of similarity that drives the score.

        Substantial literal overlap (fingerprint similarity of at least
        ``EXPLAIN_EXACT_COPY_VALUE``) is always ``EXACT_COPY``: it is direct
        evidence, and the semantic model scoring the same text highly must not
        relabel it as paraphrase. Otherwise a feature is dominant when it
        carries at least ``EXPLAIN_DOMINANT_SHARE`` (40%) of the total positive
        contribution. Shares are used instead of absolute SHAP values because a
        feature can never contribute more than its weight, so a fixed absolute
        cut-off would leave most real cases unclassified. Ties go to
        fingerprint, then structure, then semantics.

        Args:
            feature_contributions: The ``feature_contributions`` dict.
            final_score: The final score, used to decide ``ORIGINAL``.

        Returns:
            ``EXACT_COPY``, ``STRUCTURAL_COPY``, ``PARAPHRASE``, ``MIXED`` or ``ORIGINAL``.
        """
        total_positive = sum(max(v["shap"], 0.0) for v in feature_contributions.values())
        if final_score is not None:
            if final_score <= config.VERDICT_MEDIUM_THRESHOLD:
                return "ORIGINAL"
        elif total_positive < 0.1:
            return "ORIGINAL"

        fingerprint_value = feature_contributions.get("fingerprint_match", {}).get("value", 0.0)
        if fingerprint_value >= config.EXPLAIN_EXACT_COPY_VALUE:
            return "EXACT_COPY"

        shares = self._positive_shares(feature_contributions)
        threshold = config.EXPLAIN_DOMINANT_SHARE
        for label, signal in (
            ("EXACT_COPY", "fingerprint_match"),
            ("STRUCTURAL_COPY", "ast_structural_match"),
            ("PARAPHRASE", "semantic_similarity"),
        ):
            if shares.get(signal, 0.0) >= threshold:
                return label
        return "MIXED"

    def generate_explanation_text(
        self, feature_contributions: dict[str, dict[str, Any]], final_score: float | None = None
    ) -> str:
        """Write a plain-English reason for the score.

        Args:
            feature_contributions: The ``feature_contributions`` dict (each
                entry needs ``value`` and ``shap``).
            final_score: The final score, if known.

        Returns:
            One or two sentences naming the signals responsible.
        """
        signal = self.classify_dominant_signal(feature_contributions, final_score)
        fp = feature_contributions.get("fingerprint_match", {}).get("value", 0.0)
        ast_value = feature_contributions.get("ast_structural_match", {}).get("value", 0.0)
        sem = feature_contributions.get("semantic_similarity", {}).get("value", 0.0)

        if signal == "ORIGINAL":
            return (
                "No signal is strong enough to suggest copying: fingerprint overlap is "
                f"{fp:.0%}, structural overlap {ast_value:.0%} and semantic similarity {sem:.0%}. "
                "The submissions look independently written."
            )
        if signal == "EXACT_COPY":
            return f"Flagged primarily due to exact text matches across {fp:.0%} of content (after normalisation)."
        if signal == "STRUCTURAL_COPY":
            return (
                f"Code structure is {ast_value:.0%} similar although the text differs "
                f"(fingerprint overlap {fp:.0%}). This pattern can result from refactoring, "
                "or from solving the same task in the same way."
            )
        if signal == "PARAPHRASE":
            return (
                f"Documents are semantically similar ({sem:.0%}) with limited literal overlap "
                f"({fp:.0%}). This pattern can result from paraphrasing, or from writing about the same topic."
            )
        return (
            "Multiple signals indicate plagiarism: "
            f"fingerprint overlap {fp:.0%}, structural overlap {ast_value:.0%}, semantic similarity {sem:.0%}."
        )
