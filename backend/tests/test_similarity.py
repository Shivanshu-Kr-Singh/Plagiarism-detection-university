from collections import Counter

import pytest

from code_analysis.ast_compare import ASTComparator
from core.fingerprinting import calculate_similarity, get_file_fingerprints, hash_shingle, winnowing
from core.shingling import get_char_k_grams, get_word_shingles
from core.similarity_metrics import containment_score, jaccard_similarity, weighted_jaccard_similarity


class TestJaccard:
    def test_identical_sets(self):
        assert jaccard_similarity({1, 2, 3}, {1, 2, 3}) == 1.0

    def test_disjoint_sets(self):
        assert jaccard_similarity({1, 2}, {3, 4}) == 0.0

    def test_partial_overlap(self):
        assert jaccard_similarity({1, 2, 3}, {2, 3, 4}) == pytest.approx(0.5)

    def test_empty_inputs_are_not_similar(self):
        assert jaccard_similarity(set(), set()) == 0.0
        assert jaccard_similarity({1}, set()) == 0.0

    def test_accepts_lists_and_ignores_duplicates(self):
        assert jaccard_similarity([1, 1, 2], [2, 2, 3]) == pytest.approx(1 / 3)


class TestWeightedJaccard:
    def test_identical_counters(self):
        c = Counter("aabbc")
        assert weighted_jaccard_similarity(c, Counter(c)) == 1.0

    def test_respects_multiplicity(self):
        # min = 1 + 1 = 2, max = 3 + 1 = 4
        assert weighted_jaccard_similarity(Counter({"a": 3, "b": 1}), Counter({"a": 1, "b": 1})) == pytest.approx(0.5)

    def test_disjoint_and_empty(self):
        assert weighted_jaccard_similarity(Counter("ab"), Counter("cd")) == 0.0
        assert weighted_jaccard_similarity(Counter(), Counter("a")) == 0.0


class TestContainment:
    def test_snippet_fully_contained(self):
        assert containment_score({1, 2}, {1, 2, 3, 4, 5}) == 1.0

    def test_is_asymmetric(self):
        assert containment_score({1, 2, 3, 4}, {1, 2}) == pytest.approx(0.5)
        assert containment_score({1, 2}, {1, 2, 3, 4}) == 1.0

    def test_empty_small_set(self):
        assert containment_score(set(), {1, 2}) == 0.0


class TestShingling:
    def test_word_shingles(self):
        assert get_word_shingles("The quick brown fox", k=2) == ["the quick", "quick brown", "brown fox"]

    def test_short_text_yields_single_shingle(self):
        assert get_word_shingles("hi there", k=5) == ["hi there"]

    def test_empty_text_yields_no_shingles(self):
        assert get_word_shingles("   ", k=3) == []
        assert get_char_k_grams("  \n ", k=3) == []

    def test_char_grams_ignore_whitespace(self):
        assert get_char_k_grams("a b\nc d", k=3) == ["abc", "bcd"]


class TestFingerprinting:
    def test_hash_is_deterministic(self):
        assert hash_shingle("abc") == hash_shingle("abc")
        assert hash_shingle("abc") != hash_shingle("abd")

    def test_winnowing_empty(self):
        assert winnowing([]) == set()

    def test_winnowing_selects_window_minimum(self):
        assert winnowing([5, 3, 8, 9, 1, 7], window_size=3) == {3, 1}

    def test_identical_documents(self):
        f = get_file_fingerprints("the quick brown fox jumps over the lazy dog again and again", is_code=False)
        assert calculate_similarity(f, f) == 1.0

    def test_empty_documents_are_not_similar(self):
        empty = get_file_fingerprints("", is_code=True)
        assert calculate_similarity(empty, empty) == 0.0

    def test_moving_a_block_keeps_most_fingerprints(self):
        # Fingerprints must not depend on position, otherwise reordering defeats detection.
        block_a = " ".join(f"alpha{i}" for i in range(60))
        block_b = " ".join(f"beta{i}" for i in range(60))
        original = get_file_fingerprints(block_a + " " + block_b, is_code=False)
        swapped = get_file_fingerprints(block_b + " " + block_a, is_code=False)
        assert calculate_similarity(original, swapped) > 0.9

    def test_unrelated_documents_score_zero(self):
        a = get_file_fingerprints(" ".join(f"apple{i}" for i in range(50)), is_code=False)
        b = get_file_fingerprints(" ".join(f"zebra{i}" for i in range(50)), is_code=False)
        assert calculate_similarity(a, b) == 0.0


class TestASTComparator:
    def setup_method(self):
        self.ast = ASTComparator()

    def test_same_structure_different_names(self):
        a = "def f(x):\n    return x * 2\n"
        b = "def totally_different(value):\n    return value * 2\n"
        assert self.ast.calculate_ast_similarity(a, b) == 1.0

    def test_different_structure_scores_lower(self):
        loop = "for i in range(3):\n    print(i)\n"
        cls = "class A:\n    def m(self):\n        return {1: 2}\n"
        assert self.ast.calculate_ast_similarity(loop, cls) < 0.3

    def test_invalid_python_scores_zero(self):
        assert self.ast.calculate_ast_similarity("int main() { return 0; }", "def f(): pass") == 0.0

    def test_empty_source_scores_zero(self):
        assert self.ast.calculate_ast_similarity("", "") == 0.0
