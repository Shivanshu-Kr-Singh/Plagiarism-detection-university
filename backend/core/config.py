"""Tunable constants for the plagiarism engine.

Every threshold, weight and window size used by the scoring pipeline lives
here so it can be reviewed and calibrated in one place.
"""

# --- Verdict thresholds (applied to the final score in [0, 1]) -----------
VERDICT_HIGH_THRESHOLD: float = 0.6
VERDICT_MEDIUM_THRESHOLD: float = 0.3

# --- Source code scoring -------------------------------------------------
# Python files (AST available):
#   final = min(1, AST_W * ast + FP_W * fingerprint + SEM_W * semantic)
CODE_AST_WEIGHT: float = 0.5
CODE_FINGERPRINT_WEIGHT: float = 0.5
CODE_SEMANTIC_WEIGHT: float = 0.2  # bonus term; the sum is clipped to 1.0

# Code without an AST parser (C, C++, Java, ...): the AST share is
# redistributed so identical files can still reach 100%.
#   final = min(1, FP_W * fingerprint + SEM_W * semantic)
CODE_NO_AST_FINGERPRINT_WEIGHT: float = 0.8
CODE_NO_AST_SEMANTIC_WEIGHT: float = 0.2

# Semantic gate: if every structural signal is below this value, embeddings
# are ignored. SBERT scores any two programs as "somewhat similar", and that
# noise must not be able to flag unrelated code.
SEMANTIC_GATE_THRESHOLD: float = 0.1

# --- Prose (PDF / DOCX / TXT) scoring -----------------------------------
TEXT_SEMANTIC_WEIGHT: float = 0.7
TEXT_FINGERPRINT_WEIGHT: float = 0.3

# --- Fingerprinting ------------------------------------------------------
CODE_KGRAM_SIZE: int = 25
CODE_WINNOW_WINDOW: int = 8
TEXT_SHINGLE_SIZE: int = 5
TEXT_WINNOW_WINDOW: int = 3

# --- Semantic model ------------------------------------------------------
SEMANTIC_MODEL_NAME: str = "all-MiniLM-L6-v2"
# all-MiniLM-L6-v2 truncates input at 256 word-pieces, so long documents are
# split into chunks of roughly this many words and the embeddings averaged.
SEMANTIC_CHUNK_WORDS: int = 180

# --- File type registry --------------------------------------------------
TEXT_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".docx", ".txt"})
CODE_EXTENSIONS: frozenset[str] = frozenset(
    {".py", ".cpp", ".c", ".java", ".js", ".ts", ".go", ".rs"}
)
AST_EXTENSIONS: frozenset[str] = frozenset({".py"})

# --- Phase 1: candidate retrieval -----------------------------------------
MINHASH_SHINGLE_SIZE: int = 5
MINHASH_NUM_PERM: int = 128
MINHASH_LSH_THRESHOLD: float = 0.4
LSA_COMPONENTS: int = 100
LSA_SIMILARITY_THRESHOLD: float = 0.3
LSA_CANDIDATES_TOP_K: int = 10
# Up to this many submissions, every pair is compared. Pruning only pays off
# on larger classes and can only lose true matches, so small classes skip it.
BRUTE_FORCE_MAX_SUBMISSIONS: int = 25

# --- Phase 1: clustering ---------------------------------------------------
DBSCAN_EPS: float = 0.35
DBSCAN_MIN_SAMPLES: int = 2

# --- Phase 2: collusion graph ----------------------------------------------
GRAPH_EDGE_THRESHOLD: float = 0.4
BATCH_FLAG_THRESHOLD: float = 0.6
COLLUSION_HIGH_SIZE: int = 4
COLLUSION_HIGH_AVG_SIMILARITY: float = 0.75
COLLUSION_MEDIUM_AVG_SIMILARITY: float = 0.5

# --- Phase 3: deep models (all optional) ------------------------------------
CODEBERT_MODEL_NAME: str = "microsoft/codebert-base"
CODEBERT_MAX_TOKENS: int = 512
# Cosine after centring on reference programs. Measured on a handful of sample
# programs: unrelated ~0.65, different algorithm ~0.94, copies ~1.0. Scores are
# rescaled: (cos - baseline) / (1 - baseline). Re-measure on your own data.
CODEBERT_COSINE_BASELINE: float = 0.65
GNN_HIDDEN_DIM: int = 64
# Tuned on five hand-made cases only; NOT validated on real submissions.
GNN_COSINE_BASELINE: float = 0.6

# --- Phase 4: explainability -----------------------------------------------
# Typical feature values of unrelated submissions; the reference point that
# Shapley contributions are measured against.
EXPLAIN_BASELINE_CODE: dict[str, float] = {"semantic": 0.65, "fingerprint": 0.0, "ast": 0.15}
EXPLAIN_BASELINE_TEXT: dict[str, float] = {"semantic": 0.05, "fingerprint": 0.0, "ast": 0.0}
EXPLAIN_DOMINANT_SHARE: float = 0.4
EXPLAIN_EXACT_COPY_VALUE: float = 0.5
