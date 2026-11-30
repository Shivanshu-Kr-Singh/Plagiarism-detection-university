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
