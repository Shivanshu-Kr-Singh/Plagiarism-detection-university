import random

import pytest

from core.exceptions import IndexingError
from core.minhash_lsh import MinHashLSHIndex, char_shingles


def synthetic_document(seed: int, length: int = 600) -> str:
    """Random letters: two different seeds share almost no character 5-grams."""
    rng = random.Random(seed)
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz ") for _ in range(length))


class TestShingles:
    def test_whitespace_is_ignored(self):
        assert char_shingles("ab cd", k=2) == char_shingles("abcd", k=2)

    def test_short_and_empty_input(self):
        assert char_shingles("ab", k=5) == {"ab"}
        assert char_shingles("   ", k=5) == set()


class TestIndex:
    def test_query_returns_the_similar_document(self):
        index = MinHashLSHIndex(threshold=0.5)
        base = synthetic_document(1)
        index.add_submission(1, base)
        index.add_submission(2, synthetic_document(2))
        index.add_submission(3, base + " extra words added at the end")

        results = index.query_similar(base, exclude_id=1)

        assert [sid for sid, _ in results] == [3]
        assert 0.7 < results[0][1] <= 1.0

    def test_identical_documents_score_one(self):
        index = MinHashLSHIndex()
        text = synthetic_document(5)
        index.add_submission(1, text)
        index.add_submission(2, text)
        assert index.estimate_jaccard(1, 2) == pytest.approx(1.0)
        assert dict(index.query_similar(text))[2] == pytest.approx(1.0)

    def test_completely_different_documents_score_near_zero(self):
        index = MinHashLSHIndex()
        index.add_submission(1, "a" * 200)
        index.add_submission(2, "".join(chr(97 + (i * 7) % 26) for i in range(200)) + "zqxjkv" * 20)
        assert index.estimate_jaccard(1, 2) < 0.1
        assert index.query_similar("a" * 200, exclude_id=1) == []

    def test_results_are_sorted_and_limited(self):
        index = MinHashLSHIndex(threshold=0.3)
        base = synthetic_document(7)
        index.add_submission(1, base)
        index.add_submission(2, base + " one")
        index.add_submission(3, base + " one two three four five six seven eight nine ten")
        results = index.query_similar(base, top_k=2)
        assert len(results) == 2
        assert results[0][1] >= results[1][1]

    def test_bulk_index_100_documents(self):
        index = MinHashLSHIndex(threshold=0.5)
        documents = [(i, synthetic_document(i)) for i in range(100)]
        documents.append((100, documents[0][1] + " tiny change"))

        index.bulk_index(documents)

        assert len(index) == 101
        hits = index.query_similar(documents[0][1], exclude_id=0)
        assert [sid for sid, _ in hits] == [100]
        assert hits[0][1] > 0.9

    def test_re_adding_replaces_the_entry(self):
        index = MinHashLSHIndex()
        index.add_submission(1, synthetic_document(1))
        index.add_submission(1, synthetic_document(2))
        assert len(index) == 1
        assert index.query_similar(synthetic_document(2), exclude_id=None)[0][0] == 1

    def test_remove_submission(self):
        index = MinHashLSHIndex()
        text = synthetic_document(3)
        index.add_submission(1, text)
        index.remove_submission(1)
        index.remove_submission(99)  # unknown IDs are ignored
        assert 1 not in index
        assert index.query_similar(text) == []

    def test_empty_content_is_not_indexed(self):
        index = MinHashLSHIndex()
        index.add_submission(1, "   ")
        assert len(index) == 0
        assert index.query_similar("   ") == []

    @pytest.mark.parametrize("kwargs", [{"threshold": 0.0}, {"threshold": 1.5}, {"num_perm": 4}])
    def test_invalid_parameters(self, kwargs):
        with pytest.raises(IndexingError):
            MinHashLSHIndex(**kwargs)
