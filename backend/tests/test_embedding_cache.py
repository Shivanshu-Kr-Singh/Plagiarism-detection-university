"""The embedding cache is shared by parallel background jobs, so it must be thread-safe."""

import threading
from unittest.mock import MagicMock, patch

import pytest

torch = pytest.importorskip("torch")

from core import embedding_similarity  # noqa: E402


@pytest.fixture
def comparator():
    fake_module = MagicMock()
    fake_module.SentenceTransformer.return_value.encode.side_effect = lambda chunks, convert_to_tensor: torch.ones(len(chunks), 4)
    with patch.dict("sys.modules", {"sentence_transformers": fake_module}):
        yield embedding_similarity.SemanticComparator()


def test_same_text_is_encoded_once(comparator):
    comparator._embed("alpha beta gamma")
    comparator._embed("alpha beta gamma")
    assert comparator.model.encode.call_count == 1


def test_cache_is_bounded_and_survives_many_threads(comparator, monkeypatch):
    monkeypatch.setattr(embedding_similarity, "_CACHE_SIZE", 8)
    errors: list[Exception] = []

    def work(offset: int) -> None:
        try:
            for i in range(200):
                comparator._embed(f"document number {(i + offset) % 40}")
        except Exception as exc:  # any KeyError/RuntimeError here is the bug being guarded against
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert len(comparator._cache) <= 8
