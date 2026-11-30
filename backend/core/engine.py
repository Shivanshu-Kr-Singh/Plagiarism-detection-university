"""Hybrid plagiarism engine: fingerprints + AST structure + semantic embeddings."""

import logging
import os

from code_analysis.ast_compare import ASTComparator
from core import config
from core.embedding_similarity import SemanticComparator
from core.exceptions import IncomparableFilesError, PlagiarismEngineError
from core.extraction import extract_file
from core.fingerprinting import calculate_similarity, get_file_fingerprints
from core.preprocessing import normalize_code

logger = logging.getLogger(__name__)


def _pct(score: float) -> str:
    """Format a ``[0, 1]`` score as a percentage string such as ``"87.5%"``."""
    return f"{round(score * 100, 2)}%"


class PlagiarismEngine:
    """Score how similar two submissions are and classify the result.

    Prose is scored as ``0.7 * semantic + 0.3 * fingerprint``. Source code is
    scored from structure first, and embeddings may only add a small bonus when
    structure already agrees (see :meth:`score_code`).
    """

    def __init__(
        self,
        semantic_comp: SemanticComparator | None = None,
        ast_comp: ASTComparator | None = None,
    ) -> None:
        """Create an engine.

        Args:
            semantic_comp: Embedding comparator. Loads the SBERT model when
                omitted; pass a stub to avoid that (used by the tests).
            ast_comp: AST comparator. A default instance is created if omitted.
        """
        self.semantic_comp = semantic_comp if semantic_comp is not None else SemanticComparator()
        self.ast_comp = ast_comp if ast_comp is not None else ASTComparator()

    # ------------------------------------------------------------------ scoring
    @staticmethod
    def score_code(ast_score: float | None, fingerprint_score: float, semantic_score: float) -> float:
        """Combine the three signals for source code.

        With an AST (Python)::

            0.5 * ast + 0.5 * fingerprint + 0.2 * semantic, clipped to 1.0

        Without one (C, Java, ...)::

            0.8 * fingerprint + 0.2 * semantic, clipped to 1.0

        Semantic gate: if every structural signal is below
        ``SEMANTIC_GATE_THRESHOLD`` (0.1), the semantic term is zeroed.
        Embedding models rate any two programs as somewhat similar, and that
        noise must never be able to flag unrelated code.

        Args:
            ast_score: Structural similarity, or ``None`` if no AST is available.
            fingerprint_score: Winnowing fingerprint similarity.
            semantic_score: Raw embedding cosine similarity.

        Returns:
            The final score in ``[0.0, 1.0]``.
        """
        structural = [fingerprint_score] if ast_score is None else [ast_score, fingerprint_score]
        if all(s < config.SEMANTIC_GATE_THRESHOLD for s in structural):
            semantic_score = 0.0

        if ast_score is None:
            score = (
                config.CODE_NO_AST_FINGERPRINT_WEIGHT * fingerprint_score
                + config.CODE_NO_AST_SEMANTIC_WEIGHT * semantic_score
            )
        else:
            score = (
                config.CODE_AST_WEIGHT * ast_score
                + config.CODE_FINGERPRINT_WEIGHT * fingerprint_score
                + config.CODE_SEMANTIC_WEIGHT * semantic_score
            )
        return min(1.0, score)

    @staticmethod
    def score_text(fingerprint_score: float, semantic_score: float) -> float:
        """Combine fingerprint and semantic similarity for prose.

        Args:
            fingerprint_score: Winnowing fingerprint similarity.
            semantic_score: Raw embedding cosine similarity.

        Returns:
            ``0.7 * semantic + 0.3 * fingerprint`` in ``[0.0, 1.0]``.
        """
        score = (
            config.TEXT_SEMANTIC_WEIGHT * semantic_score
            + config.TEXT_FINGERPRINT_WEIGHT * fingerprint_score
        )
        return min(1.0, score)

    @staticmethod
    def get_verdict(score: float) -> str:
        """Map a final score to a human-readable verdict.

        Args:
            score: Final similarity in ``[0.0, 1.0]``.

        Returns:
            One of three verdict labels.
        """
        if score > config.VERDICT_HIGH_THRESHOLD:
            return "High - Plagiarism Likely"
        if score > config.VERDICT_MEDIUM_THRESHOLD:
            return "Medium - Suspicious Paraphrasing"
        return "Low - Original Content"

    # --------------------------------------------------------------- comparison
    def compare_two_files(self, file1_path: str, file2_path: str) -> dict[str, str]:
        """Compare two submissions.

        Args:
            file1_path: Path to the first file.
            file2_path: Path to the second file.

        Returns:
            On success, a dict with ``file1``, ``file2``, ``type``,
            ``overall_similarity``, ``semantic_match``, ``fingerprint_match``,
            ``ast_match`` (``"N/A"`` unless both files are Python) and
            ``verdict``. Percentages are strings such as ``"87.5%"``.
            On an expected failure (unreadable, unsupported or incomparable
            files), a dict with a single ``error`` key.
        """
        try:
            data1 = extract_file(file1_path)
            data2 = extract_file(file2_path)

            if data1["type"] != data2["type"]:
                raise IncomparableFilesError(
                    f"Cannot compare a {data1['type']} file ({data1['extension']}) "
                    f"with a {data2['type']} file ({data2['extension']})"
                )

            is_code = data1["type"] == "code"
            content1 = normalize_code(data1["content"]) if is_code else data1["content"]
            content2 = normalize_code(data2["content"]) if is_code else data2["content"]

            fingerprint_score = calculate_similarity(
                get_file_fingerprints(content1, is_code=is_code),
                get_file_fingerprints(content2, is_code=is_code),
            )
            semantic_score = self.semantic_comp.calculate_semantic_similarity(content1, content2)

            ast_score: float | None = None
            if (
                is_code
                and data1["extension"] in config.AST_EXTENSIONS
                and data2["extension"] in config.AST_EXTENSIONS
            ):
                ast_score = self.ast_comp.calculate_ast_similarity(data1["content"], data2["content"])

            if is_code:
                final_score = self.score_code(ast_score, fingerprint_score, semantic_score)
            else:
                final_score = self.score_text(fingerprint_score, semantic_score)

        except PlagiarismEngineError as exc:
            logger.warning("Comparison of %s and %s failed: %s", file1_path, file2_path, exc)
            return {"error": str(exc)}

        verdict = self.get_verdict(final_score)
        logger.info(
            "Compared %s vs %s: overall=%s verdict=%s",
            os.path.basename(file1_path),
            os.path.basename(file2_path),
            _pct(final_score),
            verdict,
        )
        return {
            "file1": os.path.basename(file1_path),
            "file2": os.path.basename(file2_path),
            "type": data1["type"],
            "overall_similarity": _pct(final_score),
            "semantic_match": _pct(semantic_score),
            "fingerprint_match": _pct(fingerprint_score),
            "ast_match": _pct(ast_score) if ast_score is not None else "N/A",
            "verdict": verdict,
        }
