"""Extract plain text (or raw source code) from supported file formats."""

import logging
import os
import re
from typing import TypedDict

from core.config import CODE_EXTENSIONS, TEXT_EXTENSIONS
from core.exceptions import ExtractionError, UnsupportedFileTypeError

logger = logging.getLogger(__name__)


class ExtractedFile(TypedDict):
    """Result of :func:`extract_file`."""

    type: str  # "text" or "code"
    extension: str
    content: str


def clean_text(text: str) -> str:
    """Lowercase text, replace punctuation with spaces and collapse whitespace.

    Args:
        text: Raw extracted text.

    Returns:
        The cleaned, single-spaced string.
    """
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_pdf(file_path: str) -> str:
    """Extract and clean the text of every page of a PDF.

    Args:
        file_path: Path to the ``.pdf`` file.

    Returns:
        The cleaned text.

    Raises:
        ExtractionError: If the file is missing, corrupt or encrypted.
    """
    try:
        import pymupdf  # imported lazily because it is a heavy dependency

        with pymupdf.open(file_path) as doc:
            text = "\n".join(page.get_text() for page in doc)
    except Exception as exc:  # PyMuPDF raises several unrelated exception types
        raise ExtractionError(f"Could not extract PDF '{os.path.basename(file_path)}': {exc}") from exc
    return clean_text(text)


def extract_docx(file_path: str) -> str:
    """Extract and clean the paragraph text of a Word document.

    Args:
        file_path: Path to the ``.docx`` file.

    Returns:
        The cleaned text.

    Raises:
        ExtractionError: If the file is missing or not a valid DOCX.
    """
    try:
        from docx import Document

        document = Document(file_path)
        text = "\n".join(p.text for p in document.paragraphs)
    except Exception as exc:  # python-docx raises several unrelated exception types
        raise ExtractionError(f"Could not extract DOCX '{os.path.basename(file_path)}': {exc}") from exc
    return clean_text(text)


def _read_text_file(file_path: str) -> str:
    """Read a file as UTF-8, ignoring undecodable bytes."""
    try:
        with open(file_path, encoding="utf-8", errors="ignore") as handle:
            return handle.read()
    except OSError as exc:
        raise ExtractionError(f"Could not read '{os.path.basename(file_path)}': {exc}") from exc


def extract_txt(file_path: str) -> str:
    """Read and clean a plain-text file.

    Args:
        file_path: Path to the ``.txt`` file.

    Returns:
        The cleaned text.

    Raises:
        ExtractionError: If the file cannot be read.
    """
    return clean_text(_read_text_file(file_path))


def extract_code_raw(file_path: str) -> str:
    """Read a source file without cleaning it.

    Cleaning happens later in :mod:`core.preprocessing`, and the AST parser
    needs the untouched source.

    Args:
        file_path: Path to the source file.

    Returns:
        The file content.

    Raises:
        ExtractionError: If the file cannot be read.
    """
    return _read_text_file(file_path)


MAX_DISPLAY_CHARS = 200_000


def extract_display_text(file_path: str) -> str:
    """Return a submission's text as a person would read it.

    Unlike :func:`extract_file`, nothing is lowercased or stripped of punctuation,
    so headings, paragraphs and code keep their shape.

    Args:
        file_path: Path to a supported file.

    Returns:
        The text, cut to ``MAX_DISPLAY_CHARS`` characters.

    Raises:
        UnsupportedFileTypeError: If the extension is not supported.
        ExtractionError: If the file cannot be read or parsed.
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        try:
            import pymupdf

            with pymupdf.open(file_path) as doc:
                text = "\n".join(page.get_text() for page in doc)
        except Exception as exc:  # PyMuPDF raises several unrelated exception types
            raise ExtractionError(f"Could not read PDF '{os.path.basename(file_path)}': {exc}") from exc
    elif ext == ".docx":
        try:
            from docx import Document

            text = "\n".join(p.text for p in Document(file_path).paragraphs)
        except Exception as exc:  # python-docx raises several unrelated exception types
            raise ExtractionError(f"Could not read DOCX '{os.path.basename(file_path)}': {exc}") from exc
    elif ext == ".txt" or ext in CODE_EXTENSIONS:
        text = _read_text_file(file_path)
    else:
        raise UnsupportedFileTypeError(f"Unsupported file type '{ext or '(none)'}'")
    return text[:MAX_DISPLAY_CHARS]


def extract_file(file_path: str) -> ExtractedFile:
    """Extract content from any supported file, dispatching on its extension.

    Args:
        file_path: Path to a PDF, DOCX, TXT or source-code file.

    Returns:
        A dict with ``type`` (``"text"`` or ``"code"``), the lowercase
        ``extension`` and the extracted ``content``.

    Raises:
        UnsupportedFileTypeError: If the extension is not supported.
        ExtractionError: If the file cannot be read or parsed.
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        content, file_type = extract_pdf(file_path), "text"
    elif ext == ".docx":
        content, file_type = extract_docx(file_path), "text"
    elif ext == ".txt":
        content, file_type = extract_txt(file_path), "text"
    elif ext in CODE_EXTENSIONS:
        content, file_type = extract_code_raw(file_path), "code"
    else:
        supported = ", ".join(sorted(TEXT_EXTENSIONS | CODE_EXTENSIONS))
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{ext or '(none)'}'. Supported: {supported}"
        )

    logger.debug("Extracted %d characters from %s", len(content), os.path.basename(file_path))
    return {"type": file_type, "extension": ext, "content": content}
