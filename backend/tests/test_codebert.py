"""CodeBERT tests use fakes: the real model is never downloaded."""

import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from core.codebert_similarity import CodeBERTComparator  # noqa: E402
from core.exceptions import ModelLoadError  # noqa: E402

HIDDEN = 768


class FakeTokenizer:
    """Turns text into one 'chunk' per 20 characters, with deterministic token ids."""

    def __call__(self, code, **kwargs):
        chunks = [code[i : i + 20] for i in range(0, len(code), 20)] or [""]
        width = 20
        ids = torch.zeros(len(chunks), width, dtype=torch.long)
        mask = torch.zeros(len(chunks), width, dtype=torch.long)
        for row, chunk in enumerate(chunks):
            for col, char in enumerate(chunk):
                ids[row, col] = ord(char)
                mask[row, col] = 1
        return {"input_ids": ids, "attention_mask": mask}


class FakeModel:
    """Maps each token id to a fixed random vector, so equal text gives equal embeddings."""

    def __init__(self):
        generator = torch.Generator().manual_seed(0)
        self.table = torch.randn(512, HIDDEN, generator=generator)
        self.config = SimpleNamespace(hidden_size=HIDDEN)

    def __call__(self, input_ids, attention_mask):
        return SimpleNamespace(last_hidden_state=self.table[input_ids])


@pytest.fixture
def comparator() -> CodeBERTComparator:
    instance = CodeBERTComparator(cosine_baseline=0.0)
    instance._tokenizer = FakeTokenizer()
    instance._model = FakeModel()
    instance._device = torch.device("cpu")
    return instance


def test_encode_returns_a_768_vector(comparator):
    embedding = comparator.encode("def add(a, b):\n    return a + b\n" * 3)
    assert isinstance(embedding, np.ndarray)
    assert embedding.shape == (768,)
    assert embedding.dtype == np.float32


def test_encode_blank_code_is_the_zero_vector(comparator):
    assert not comparator.encode("   ").any()


def test_long_inputs_are_chunked_and_pooled(comparator):
    assert comparator.encode("x = 1\n" * 200).shape == (768,)


def test_similarity_is_a_float_in_unit_interval(comparator):
    value = comparator.similarity("def f(): return 1", "def g(): return 2")
    assert isinstance(value, float)
    assert 0.0 <= value <= 1.0


def test_identical_code_scores_one_and_blank_scores_zero(comparator):
    assert comparator.similarity("print('hi')", "print('hi')") == pytest.approx(1.0, abs=1e-5)
    assert comparator.similarity("", "print('hi')") == 0.0


def test_batch_similarity_handles_empty_list(comparator):
    assert comparator.batch_similarity([]) == []


def test_batch_similarity_matches_single_calls_and_encodes_each_text_once(comparator):
    pairs = [("a = 1", "b = 2"), ("a = 1", "c = 3"), ("", "x")]
    comparator._reference_centre()  # encode the reference programs up front so they are not counted
    with patch.object(comparator, "encode", wraps=comparator.encode) as encode:
        scores = comparator.batch_similarity(pairs)
    assert scores[:2] == pytest.approx([comparator.similarity(*p) for p in pairs[:2]])
    assert scores[2] == 0.0
    assert encode.call_count == 4  # "a = 1" is shared by two pairs but encoded once; plus "b = 2", "c = 3", "x"


def test_calibration_rescales_and_clips():
    comp = CodeBERTComparator(cosine_baseline=0.8)
    assert comp._calibrate(0.8) == 0.0
    assert comp._calibrate(0.9) == pytest.approx(0.5)
    assert comp._calibrate(1.0) == 1.0
    assert comp._calibrate(0.2) == 0.0


def test_loading_failure_is_wrapped():
    fake_transformers = MagicMock()
    fake_transformers.AutoTokenizer.from_pretrained.side_effect = OSError("no network")
    with patch.dict(sys.modules, {"transformers": fake_transformers}), pytest.raises(ModelLoadError, match="no network"):
        CodeBERTComparator().encode("x = 1")


def test_nothing_is_loaded_at_construction():
    comp = CodeBERTComparator()
    assert comp._model is None and comp._tokenizer is None
