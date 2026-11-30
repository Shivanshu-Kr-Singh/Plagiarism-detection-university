"""Source-code normalisation: strip comments and neutralise identifiers.

The goal is that two programs differing only in comments, whitespace or
variable names normalise to the same string.
"""

import keyword
import re

_IDENTIFIER = re.compile(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b")

_COMMON_KEYWORDS: frozenset[str] = frozenset(
    {
        # C / C++ / Java
        "int", "float", "double", "char", "void", "bool", "long", "short",
        "do", "switch", "case", "default", "break", "continue", "public",
        "private", "protected", "static", "final", "package", "include", "std",
        "using", "namespace", "catch", "throw", "printf", "cout", "cin",
        "scanf", "String", "System", "out", "println", "new", "this", "const",
        "struct", "enum", "extends", "implements", "interface", "boolean",
        # Python builtins that carry structure rather than a user-chosen name
        "self", "print", "range", "len",
    }
)  # fmt: skip


def get_keywords() -> set[str]:
    """Return identifiers that must survive normalisation.

    Returns:
        Python keywords plus common C, C++ and Java keywords and library names.
    """
    return set(keyword.kwlist) | _COMMON_KEYWORDS


def remove_comments(code: str) -> str:
    """Remove ``#``, ``//`` and ``/* ... */`` comments.

    This is a regex heuristic and does not understand string literals.

    Args:
        code: Source code.

    Returns:
        The code without comments.
    """
    code = re.sub(r"/\*[\s\S]*?\*/", "", code)
    code = re.sub(r"#.*", "", code)
    code = re.sub(r"//.*", "", code)
    return code


def normalize_variables(code: str) -> str:
    """Replace every user-defined identifier with the placeholder ``v``.

    Numbering identifiers by first appearance (``v1``, ``v2``, ...) would make
    the output depend on declaration order, so moving a function to another
    place in the file would change every later name and defeat fingerprinting.
    A single placeholder keeps the structure and is order-independent.

    Args:
        code: Source code (comments already removed).

    Returns:
        The code with all non-keyword identifiers replaced by ``v``.
    """
    keywords = get_keywords()
    return _IDENTIFIER.sub(lambda m: m.group(0) if m.group(0) in keywords else "v", code)


def normalize_code(code: str) -> str:
    """Fully normalise source code for comparison.

    Removes comments, replaces identifiers with a placeholder and collapses whitespace.

    Args:
        code: Raw source code.

    Returns:
        The normalised, single-line string.
    """
    code = remove_comments(code)
    code = normalize_variables(code)
    return re.sub(r"\s+", " ", code).strip()
