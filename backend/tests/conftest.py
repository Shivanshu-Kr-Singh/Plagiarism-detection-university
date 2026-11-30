"""Shared fixtures. The SBERT model is never loaded: the semantic comparator is stubbed."""

import os
from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Must be set before anything imports the API package.
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret-123456")
os.environ.setdefault("BCRYPT_ROUNDS", "4")  # keep hashing fast in tests

from code_analysis.ast_compare import ASTComparator  # noqa: E402
from core.engine import PlagiarismEngine  # noqa: E402

FIBONACCI = '''\
def fibonacci(n):
    # Return the n-th Fibonacci number
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)


def main():
    for i in range(10):
        print(fibonacci(i))
'''

# Same program: renamed identifiers, different comments and spacing.
FIBONACCI_DISGUISED = '''\
def calc(k):
    # compute the k-th term
    if k < 2:
        return k
    return calc(k - 1) + calc(k - 2)

def run():
    for idx in range(10):
        print(calc(idx))
'''

CSV_READER = '''\
import csv


class Reader:
    def __init__(self, path):
        self.path = path
        self.rows = []

    def load(self):
        with open(self.path) as handle:
            for row in csv.reader(handle):
                self.rows.append(row)
        return self.rows
'''

ESSAY = (
    "Database normalization reduces redundancy by organizing data into related tables, "
    "so that each fact is stored exactly once and updates stay consistent across the system."
)

CPP_A = "#include <iostream>\nint main() { int total = 0; for (int i = 0; i < 10; i++) total += i; std::cout << total; }\n"
CPP_B = "class Greeter { public: void hello() { System.out.println(\"hello world from java\"); } };\n"


@pytest.fixture
def write(tmp_path: Path) -> Callable[[str, str], str]:
    """Return a helper that writes a file into ``tmp_path`` and returns its path."""

    def _write(name: str, content: str) -> str:
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        return str(path)

    return _write


@pytest.fixture
def py_original(write) -> str:
    return write("original.py", FIBONACCI)


@pytest.fixture
def py_identical(write) -> str:
    return write("identical.py", FIBONACCI)


@pytest.fixture
def py_disguised(write) -> str:
    return write("disguised.py", FIBONACCI_DISGUISED)


@pytest.fixture
def py_unrelated(write) -> str:
    return write("unrelated.py", CSV_READER)


@pytest.fixture
def py_empty(write) -> str:
    return write("empty.py", "")


@pytest.fixture
def txt_a(write) -> str:
    return write("a.txt", ESSAY)


@pytest.fixture
def txt_b(write) -> str:
    return write("b.txt", ESSAY)


@pytest.fixture
def txt_empty(write) -> str:
    return write("empty.txt", "")


@pytest.fixture
def cpp_a(write) -> str:
    return write("a.cpp", CPP_A)


@pytest.fixture
def java_b(write) -> str:
    return write("b.java", CPP_B)


@pytest.fixture
def make_engine() -> Callable[[float], PlagiarismEngine]:
    """Build an engine whose semantic score is a fixed value (0 for blank text, like the real one)."""

    def _make(semantic_value: float = 0.0) -> PlagiarismEngine:
        semantic = MagicMock()
        semantic.calculate_semantic_similarity.side_effect = (
            lambda a, b: semantic_value if a.strip() and b.strip() else 0.0
        )
        return PlagiarismEngine(semantic_comp=semantic, ast_comp=ASTComparator())

    return _make
