import pytest

from core.exceptions import UnsupportedFileTypeError
from core.extraction import MAX_DISPLAY_CHARS, extract_display_text, extract_file


def test_display_text_keeps_case_punctuation_and_line_breaks(tmp_path):
    path = tmp_path / "paper.txt"
    path.write_text("Title\n\nAbstract\nHello, World! It's 5% better.\n")
    shown = extract_display_text(str(path))
    assert shown == "Title\n\nAbstract\nHello, World! It's 5% better.\n"
    assert extract_file(str(path))["content"] == "title abstract hello world it s 5 better"  # comparison form differs


def test_code_is_shown_as_written(tmp_path):
    path = tmp_path / "a.py"
    path.write_text("def f(x):\n    return x  # keep\n")
    assert "# keep" in extract_display_text(str(path))


def test_long_files_are_cut(tmp_path):
    path = tmp_path / "big.txt"
    path.write_text("a" * (MAX_DISPLAY_CHARS + 500))
    assert len(extract_display_text(str(path))) == MAX_DISPLAY_CHARS


def test_unsupported_type(tmp_path):
    path = tmp_path / "x.exe"
    path.write_text("x")
    with pytest.raises(UnsupportedFileTypeError):
        extract_display_text(str(path))
