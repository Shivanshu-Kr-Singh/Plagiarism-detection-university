"""Structural comparison of Python programs through their abstract syntax trees."""

import ast
import logging
from collections import Counter

from core.similarity_metrics import weighted_jaccard_similarity

logger = logging.getLogger(__name__)


class ASTComparator:
    """Compare the control-flow and expression structure of two Python programs.

    Identifier names, literals and formatting never appear in the signature, so
    renaming variables or reformatting code does not change the score.
    """

    @staticmethod
    def _edge_profile(tree: ast.AST) -> Counter[tuple[str, str]]:
        """Count ``(parent node type, child node type)`` pairs in a tree.

        Plain node-type sets are nearly identical for any two Python programs
        (every program has ``Name``, ``Assign``, ``Call``...). Parent-child
        edges encode structure, e.g. ``(For, Call)`` versus ``(While, Compare)``,
        and keep their multiplicity.

        Args:
            tree: A parsed module.

        Returns:
            Frequencies of each edge.
        """
        edges: Counter[tuple[str, str]] = Counter()
        for parent in ast.walk(tree):
            parent_name = type(parent).__name__
            for child in ast.iter_child_nodes(parent):
                edges[(parent_name, type(child).__name__)] += 1
        return edges

    def calculate_ast_similarity(self, code1: str, code2: str) -> float:
        """Compute the structural similarity of two Python sources.

        Args:
            code1: Source of the first program.
            code2: Source of the second program.

        Returns:
            A score in ``[0.0, 1.0]``. ``0.0`` if either source is not valid
            Python (the AST layer only supports Python).
        """
        try:
            tree1 = ast.parse(code1)
            tree2 = ast.parse(code2)
        except (SyntaxError, ValueError):
            # ValueError: source contains null bytes
            logger.debug("AST comparison skipped: input is not valid Python")
            return 0.0

        return weighted_jaccard_similarity(self._edge_profile(tree1), self._edge_profile(tree2))
