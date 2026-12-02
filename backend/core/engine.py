"""Unified plagiarism pipeline: retrieval, scoring, graph analysis and explanation.

Pairwise comparison (:meth:`PlagiarismEngine.compare`)::

    extract -> normalise -> fingerprints -> semantic (CodeBERT or SBERT)
            -> structure (AST, optionally max with GNN) -> weighted score
            -> exact Shapley explanation

Whole-assignment analysis (:meth:`PlagiarismEngine.compare_assignment_batch`)::

    prepare all -> LSH (+ LSA) candidate pairs -> full comparison of candidates
                -> similarity graph -> Louvain communities + copy chains
                -> DBSCAN clusters
"""

import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from itertools import combinations
from typing import Any

import numpy as np

from code_analysis.ast_compare import ASTComparator
from core import config
from core.clustering import NOISE_LABEL, SubmissionClusterer
from core.collusion_detector import CollusionDetector
from core.embedding_similarity import SemanticComparator
from core.exceptions import IncomparableFilesError, PlagiarismEngineError
from core.extraction import extract_file
from core.fingerprinting import calculate_similarity, get_file_fingerprints
from core.minhash_lsh import MinHashLSHIndex
from core.preprocessing import normalize_code
from core.similarity_graph import SimilarityGraph
from core.tfidf_lsa import TFIDFLSAFilter

logger = logging.getLogger(__name__)


def _pct(score: float) -> str:
    """Format a ``[0, 1]`` score as a percentage string such as ``"87.5%"``."""
    return f"{round(score * 100, 2)}%"


@dataclass(frozen=True)
class EngineConfig:
    """Switches and parameters of the pipeline.

    Attributes:
        use_codebert: Use CodeBERT instead of Sentence-BERT for code (heavy).
        use_gnn: Add a PDG graph-network structural signal for Python (heavy).
        use_lsh: Use MinHash LSH to choose candidate pairs in batch runs.
        use_lsa_filter: Add TF-IDF/LSA nearest neighbours to the candidates.
            It only *adds* candidates; it never rejects a pair.
        use_shap: Attach a Shapley explanation to every result.
        flag_threshold: Batch results at or above this score are "flagged".
        graph_threshold: Minimum score for an edge in the similarity graph.
        brute_force_max: Classes up to this size compare every pair.
        lsh_threshold: MinHash LSH similarity threshold.
        lsa_top_k: Neighbours per submission retrieved with LSA.
    """

    use_codebert: bool = False
    use_gnn: bool = False
    use_lsh: bool = True
    use_lsa_filter: bool = True
    use_shap: bool = True
    flag_threshold: float = config.BATCH_FLAG_THRESHOLD
    graph_threshold: float = config.GRAPH_EDGE_THRESHOLD
    brute_force_max: int = config.BRUTE_FORCE_MAX_SUBMISSIONS
    lsh_threshold: float = config.MINHASH_LSH_THRESHOLD
    lsa_top_k: int = config.LSA_CANDIDATES_TOP_K


@dataclass
class ComparisonResult:
    """Outcome of comparing two documents. All scores are fractions in ``[0, 1]``.

    Attributes:
        file1: Base name of the first file.
        file2: Base name of the second file.
        file_type: ``"code"`` or ``"text"``.
        overall_similarity: Final weighted score.
        semantic_match: Semantic similarity (CodeBERT or Sentence-BERT).
        fingerprint_match: Winnowing fingerprint similarity.
        ast_match: Structural similarity (0 if not applicable, see ``ast_available``).
        verdict: Human-readable verdict.
        explanation: Shapley explanation (empty if ``use_shap`` is off).
        dominant_signal: ``EXACT_COPY``, ``STRUCTURAL_COPY``, ``PARAPHRASE``,
            ``MIXED`` or ``ORIGINAL``.
        processing_time_ms: Time spent on this comparison.
        ast_available: True when both files are Python and a structural score exists.
        submission_id_a: Submission ID of the first file, in batch runs.
        submission_id_b: Submission ID of the second file, in batch runs.
    """

    file1: str
    file2: str
    file_type: str
    overall_similarity: float
    semantic_match: float
    fingerprint_match: float
    ast_match: float
    verdict: str
    explanation: dict[str, Any] = field(default_factory=dict)
    dominant_signal: str = "ORIGINAL"
    processing_time_ms: float = 0.0
    ast_available: bool = False
    submission_id_a: int | None = None
    submission_id_b: int | None = None

    def to_legacy_dict(self) -> dict[str, str]:
        """Return the percentage-string format used by the API and report generator."""
        return {
            "file1": self.file1,
            "file2": self.file2,
            "type": self.file_type,
            "overall_similarity": _pct(self.overall_similarity),
            "semantic_match": _pct(self.semantic_match),
            "fingerprint_match": _pct(self.fingerprint_match),
            "ast_match": _pct(self.ast_match) if self.ast_available else "N/A",
            "verdict": self.verdict,
        }

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serialisable dict with numeric scores."""
        return {
            "file1": self.file1,
            "file2": self.file2,
            "file_type": self.file_type,
            "overall_similarity": round(self.overall_similarity, 4),
            "semantic_match": round(self.semantic_match, 4),
            "fingerprint_match": round(self.fingerprint_match, 4),
            "ast_match": round(self.ast_match, 4) if self.ast_available else None,
            "verdict": self.verdict,
            "explanation": self.explanation,
            "dominant_signal": self.dominant_signal,
            "processing_time_ms": round(self.processing_time_ms, 2),
            "submission_id_a": self.submission_id_a,
            "submission_id_b": self.submission_id_b,
        }


@dataclass
class BatchResult:
    """Outcome of analysing every submission of an assignment.

    Attributes:
        assignment_id: The assignment analysed.
        total_submissions: Submissions that could be read.
        comparisons_run: Full comparisons performed (far below ``n(n-1)/2`` on big classes).
        flagged_pairs: Comparisons at or above ``EngineConfig.flag_threshold``.
        collusion_communities: One ``CollusionDetector.summarize`` dict per suspected group.
        graph_data: ``{"nodes": [...], "edges": [...]}`` for the frontend.
        cluster_map: ``{submission_id: cluster_id}``; ``-1`` means no cluster.
        processing_time_ms: Total time.
        skipped: ``{submission_id: reason}`` for files that could not be read.
        all_results: Every comparison that was run.
    """

    assignment_id: int
    total_submissions: int
    comparisons_run: int
    flagged_pairs: list[ComparisonResult]
    collusion_communities: list[dict[str, Any]]
    graph_data: dict[str, Any]
    cluster_map: dict[int, int]
    processing_time_ms: float
    skipped: dict[int, str] = field(default_factory=dict)
    all_results: list[ComparisonResult] = field(default_factory=list)


@dataclass
class PreparedDocument:
    """A document after extraction, normalisation and fingerprinting."""

    path: str
    name: str
    file_type: str
    extension: str
    raw_content: str
    content: str
    fingerprints: set[int]


class PlagiarismEngine:
    """Score how similar submissions are, and analyse whole assignments."""

    def __init__(
        self,
        config: EngineConfig | None = None,
        semantic_comp: SemanticComparator | None = None,
        ast_comp: ASTComparator | None = None,
        codebert: Any = None,
        gnn: Any = None,
    ) -> None:
        """Create an engine.

        Args:
            config: Pipeline switches; defaults are used if omitted.
            semantic_comp: Sentence-BERT comparator. Loads the model when
                omitted; pass a stub to avoid that (used by the tests).
            ast_comp: AST comparator. A default instance is created if omitted.
            codebert: A CodeBERT comparator to use instead of building one.
            gnn: A GNN similarity model to use instead of building one.
        """
        self.config = config if config is not None else EngineConfig()
        self.semantic_comp = semantic_comp if semantic_comp is not None else SemanticComparator()
        self.ast_comp = ast_comp if ast_comp is not None else ASTComparator()

        self.codebert = codebert
        if self.config.use_codebert and self.codebert is None:
            from core.codebert_similarity import CodeBERTComparator

            self.codebert = CodeBERTComparator()
        self.gnn = gnn
        if self.config.use_gnn and self.gnn is None:
            from core.pdg_gnn import GNNSimilarityModel

            self.gnn = GNNSimilarityModel()

    # ------------------------------------------------------------------ scoring
    @staticmethod
    def score_code(ast_score: float | None, fingerprint_score: float, semantic_score: float) -> float:
        """Combine the three signals for source code.

        With a structural score (Python)::

            0.5 * structure + 0.5 * fingerprint + 0.2 * semantic, clipped to 1.0

        Without one (C, Java, ...)::

            0.8 * fingerprint + 0.2 * semantic, clipped to 1.0

        Semantic gate: if every structural signal is below
        ``SEMANTIC_GATE_THRESHOLD`` (0.1), the semantic term is zeroed.
        Embedding models rate any two programs as somewhat similar, and that
        noise must never be able to flag unrelated code.

        Args:
            ast_score: Structural similarity, or ``None`` if unavailable.
            fingerprint_score: Winnowing fingerprint similarity.
            semantic_score: Embedding similarity.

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
            semantic_score: Embedding similarity.

        Returns:
            ``0.7 * semantic + 0.3 * fingerprint`` in ``[0.0, 1.0]``.
        """
        score = (
            config.TEXT_SEMANTIC_WEIGHT * semantic_score + config.TEXT_FINGERPRINT_WEIGHT * fingerprint_score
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

    # -------------------------------------------------------------- comparison
    def prepare(self, file_path: str) -> PreparedDocument:
        """Extract, normalise and fingerprint one file.

        Args:
            file_path: Path to a supported file.

        Returns:
            The prepared document.

        Raises:
            PlagiarismEngineError: If the file cannot be read or is unsupported.
        """
        data = extract_file(file_path)
        is_code = data["type"] == "code"
        content = normalize_code(data["content"]) if is_code else data["content"]
        return PreparedDocument(
            path=file_path,
            name=os.path.basename(file_path),
            file_type=data["type"],
            extension=data["extension"],
            raw_content=data["content"],
            content=content,
            fingerprints=get_file_fingerprints(content, is_code=is_code),
        )

    def _semantic_score(self, a: PreparedDocument, b: PreparedDocument) -> float:
        """Semantic similarity: CodeBERT for code when enabled, else Sentence-BERT."""
        if a.file_type == "code" and self.codebert is not None:
            return self.codebert.similarity(a.content, b.content)
        return self.semantic_comp.calculate_semantic_similarity(a.content, b.content)

    def _structural_score(self, a: PreparedDocument, b: PreparedDocument) -> float | None:
        """AST similarity (max with the GNN score if enabled); ``None`` if not Python."""
        if not (
            a.file_type == "code"
            and a.extension in config.AST_EXTENSIONS
            and b.extension in config.AST_EXTENSIONS
        ):
            return None
        score = self.ast_comp.calculate_ast_similarity(a.raw_content, b.raw_content)
        if self.gnn is not None:
            score = max(score, self.gnn.similarity(a.raw_content, b.raw_content))
        return score

    def compare_prepared(
        self,
        a: PreparedDocument,
        b: PreparedDocument,
        explain: bool | None = None,
    ) -> ComparisonResult:
        """Compare two prepared documents.

        Pairwise comparison has no early exit on a cheap first-pass score. A
        TF-IDF/LSA similarity needs a corpus to be meaningful, and it would
        reject paraphrases (few shared words, same meaning), the very case the
        semantic model exists for. Cheap filtering is therefore used only to
        choose which pairs to compare in a batch.

        Args:
            a: First document.
            b: Second document.
            explain: Attach a Shapley explanation; defaults to ``config.use_shap``.

        Returns:
            The comparison result.

        Raises:
            IncomparableFilesError: If one is prose and the other source code.
        """
        started = time.perf_counter()
        if a.file_type != b.file_type:
            raise IncomparableFilesError(
                f"Cannot compare a {a.file_type} file ({a.extension}) with a {b.file_type} file ({b.extension})"
            )
        is_code = a.file_type == "code"
        fingerprint_score = calculate_similarity(a.fingerprints, b.fingerprints)
        semantic_score = self._semantic_score(a, b)
        structural = self._structural_score(a, b)

        if is_code:
            final_score = self.score_code(structural, fingerprint_score, semantic_score)
        else:
            final_score = self.score_text(fingerprint_score, semantic_score)

        explanation: dict[str, Any] = {}
        dominant = "ORIGINAL"
        if self.config.use_shap if explain is None else explain:
            from core.explainer import PlagiarismExplainer

            explanation = PlagiarismExplainer(self).explain_values(
                semantic_score, fingerprint_score, structural, is_code
            )
            dominant = explanation["dominant_signal"]

        result = ComparisonResult(
            file1=a.name,
            file2=b.name,
            file_type=a.file_type,
            overall_similarity=final_score,
            semantic_match=semantic_score,
            fingerprint_match=fingerprint_score,
            ast_match=structural if structural is not None else 0.0,
            verdict=self.get_verdict(final_score),
            explanation=explanation,
            dominant_signal=dominant,
            processing_time_ms=(time.perf_counter() - started) * 1000.0,
            ast_available=structural is not None,
        )
        logger.info(
            "Compared %s vs %s: overall=%s verdict=%s", a.name, b.name, _pct(final_score), result.verdict
        )
        return result

    def compare(self, file1_path: str, file2_path: str, explain: bool | None = None) -> ComparisonResult:
        """Compare two files.

        Args:
            file1_path: Path to the first file.
            file2_path: Path to the second file.
            explain: Attach a Shapley explanation; defaults to ``config.use_shap``.

        Returns:
            The comparison result.

        Raises:
            PlagiarismEngineError: If a file cannot be read, is unsupported, or
                the two cannot be compared.
        """
        return self.compare_prepared(self.prepare(file1_path), self.prepare(file2_path), explain)

    def compare_two_files(self, file1_path: str, file2_path: str) -> dict[str, str]:
        """Compare two files and return the legacy percentage-string dict.

        This is the format used by the API, the report generator and the
        background job.

        Args:
            file1_path: Path to the first file.
            file2_path: Path to the second file.

        Returns:
            On success ``file1``, ``file2``, ``type``, ``overall_similarity``,
            ``semantic_match``, ``fingerprint_match``, ``ast_match`` (``"N/A"``
            unless both files are Python) and ``verdict``. On an expected
            failure, a dict with a single ``error`` key.
        """
        try:
            return self.compare(file1_path, file2_path, explain=False).to_legacy_dict()
        except PlagiarismEngineError as exc:
            logger.warning("Comparison of %s and %s failed: %s", file1_path, file2_path, exc)
            return {"error": str(exc)}

    # ------------------------------------------------------------------- batch
    def _candidate_pairs(self, documents: dict[int, PreparedDocument]) -> set[tuple[int, int]]:
        """Choose which pairs get a full comparison.

        Small classes compare every pair: pruning can only lose true matches
        and saves little. Larger classes use MinHash LSH (shared character
        shingles, good for code and copied text) united with TF-IDF/LSA nearest
        neighbours (shared vocabulary, catches reworded text). Only documents
        of the same type are paired.
        """
        pairs: set[tuple[int, int]] = set()
        by_type: dict[str, list[int]] = {}
        for submission_id, document in documents.items():
            by_type.setdefault(document.file_type, []).append(submission_id)

        for ids in by_type.values():
            ids.sort()
            use_pruning = len(documents) > self.config.brute_force_max and (
                self.config.use_lsh or self.config.use_lsa_filter
            )
            if not use_pruning:
                pairs.update(combinations(ids, 2))
                continue

            if self.config.use_lsh:
                index = MinHashLSHIndex(threshold=self.config.lsh_threshold)
                index.bulk_index((i, documents[i].content) for i in ids)
                for i in ids:
                    for other, _ in index.query_similar(documents[i].content, top_k=len(ids), exclude_id=i):
                        pairs.add((min(i, other), max(i, other)))

            if self.config.use_lsa_filter and len(ids) >= 3:
                lsa = TFIDFLSAFilter()
                try:
                    lsa.fit([documents[i].content for i in ids])
                    matrix = lsa.transform([documents[i].content for i in ids])
                except PlagiarismEngineError as exc:
                    logger.warning("LSA candidate retrieval skipped: %s", exc)
                    continue
                for row, i in enumerate(ids):
                    for other_row, _ in lsa.candidates_from_matrix(matrix[row], matrix, self.config.lsa_top_k + 1):
                        if other_row != row:
                            j = ids[other_row]
                            pairs.add((min(i, j), max(i, j)))
        return pairs

    def _cluster(self, documents: dict[int, PreparedDocument]) -> dict[int, int]:
        """Cluster documents on their LSA embeddings; everything is noise if LSA cannot be fitted."""
        ids = sorted(documents)
        noise = dict.fromkeys(ids, NOISE_LABEL)
        if len(ids) < 3:
            return noise
        lsa = TFIDFLSAFilter()
        try:
            lsa.fit([documents[i].content for i in ids])
            embeddings = lsa.transform([documents[i].content for i in ids])
        except PlagiarismEngineError as exc:
            logger.warning("Clustering skipped: %s", exc)
            return noise
        return SubmissionClusterer().cluster(ids, np.asarray(embeddings))

    def compare_assignment_batch(
        self,
        assignment_id: int,
        submission_paths: list[tuple[int, str, datetime]],
    ) -> BatchResult:
        """Analyse every submission of an assignment.

        Args:
            assignment_id: The assignment being analysed.
            submission_paths: ``(submission_id, file_path, submitted_at)`` triples.

        Returns:
            Comparisons, flagged pairs, suspected collusion groups with copy
            chains, graph data for the frontend and a cluster map.
        """
        started = time.perf_counter()
        documents: dict[int, PreparedDocument] = {}
        timestamps: dict[int, datetime] = {}
        skipped: dict[int, str] = {}
        for submission_id, path, submitted_at in submission_paths:
            try:
                documents[submission_id] = self.prepare(path)
                timestamps[submission_id] = submitted_at
            except PlagiarismEngineError as exc:
                logger.warning("Skipping submission %s: %s", submission_id, exc)
                skipped[submission_id] = str(exc)

        results: list[ComparisonResult] = []
        for id_a, id_b in sorted(self._candidate_pairs(documents)):
            try:
                result = self.compare_prepared(documents[id_a], documents[id_b])
            except PlagiarismEngineError as exc:
                logger.warning("Skipping pair %s/%s: %s", id_a, id_b, exc)
                continue
            result.submission_id_a, result.submission_id_b = id_a, id_b
            results.append(result)

        graph = SimilarityGraph(self.config.graph_threshold)
        for submission_id, document in documents.items():
            graph.add_node(
                submission_id,
                submission_id=submission_id,
                file=document.name,
                submitted_at=timestamps[submission_id].isoformat(),
            )
        graph.add_edges([(r.submission_id_a, r.submission_id_b, r.overall_similarity) for r in results])

        detector = CollusionDetector(graph)
        communities = [detector.summarize(group, timestamps) for group in detector.get_collusion_groups()]

        total = len(documents)
        logger.info(
            "Batch %s: %d submissions, %d of %d possible comparisons",
            assignment_id,
            total,
            len(results),
            total * (total - 1) // 2,
        )
        return BatchResult(
            assignment_id=assignment_id,
            total_submissions=total,
            comparisons_run=len(results),
            flagged_pairs=[r for r in results if r.overall_similarity >= self.config.flag_threshold],
            collusion_communities=communities,
            graph_data=graph.to_dict(),
            cluster_map=self._cluster(documents),
            processing_time_ms=(time.perf_counter() - started) * 1000.0,
            skipped=skipped,
            all_results=results,
        )
