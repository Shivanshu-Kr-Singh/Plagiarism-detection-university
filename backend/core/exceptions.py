"""Custom exception hierarchy for the plagiarism detection engine."""


class PlagiarismEngineError(Exception):
    """Base class for every error raised intentionally by the engine."""


class ExtractionError(PlagiarismEngineError):
    """A file could not be read or its text could not be extracted."""


class UnsupportedFileTypeError(ExtractionError, ValueError):
    """The file extension is not supported by the extraction layer.

    Also derives from ``ValueError`` so older callers that caught
    ``ValueError`` for unsupported types keep working.
    """


class IncomparableFilesError(PlagiarismEngineError):
    """Two files cannot be meaningfully compared (e.g. prose vs. source code)."""


class IndexingError(PlagiarismEngineError):
    """A document could not be added to, or removed from, a similarity index."""


class ModelNotFittedError(PlagiarismEngineError):
    """A model that must be fitted first (e.g. TF-IDF/LSA) was used before ``fit``."""


class ModelLoadError(PlagiarismEngineError):
    """A pretrained model or its weights could not be loaded."""


class GraphBuildError(PlagiarismEngineError):
    """A similarity graph or program-dependence graph could not be built."""


class ExplanationError(PlagiarismEngineError):
    """A score explanation could not be produced."""
