import numpy as np
import pytest

from core.exceptions import ModelNotFittedError
from core.tfidf_lsa import TFIDFLSAFilter

CORPUS = [
    "database normalization reduces redundancy in relational tables",
    "relational database tables normalization avoids duplicated data",
    "the french revolution changed the political order of europe",
    "napoleon rose to power after the french revolution in europe",
    "sorting algorithms such as quicksort and mergesort compare elements",
    "mergesort and quicksort are comparison based sorting algorithms",
]


@pytest.fixture
def fitted() -> TFIDFLSAFilter:
    lsa = TFIDFLSAFilter(n_components=3, similarity_threshold=0.3)
    lsa.fit(CORPUS)
    return lsa


def test_fit_and_transform_shape_and_normalisation(fitted):
    vectors = fitted.transform(CORPUS)
    assert vectors.shape == (len(CORPUS), 3)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-6)


def test_components_are_reduced_for_small_corpora():
    lsa = TFIDFLSAFilter(n_components=100)
    lsa.fit(CORPUS)
    assert lsa.transform(CORPUS).shape[1] < 100


def test_similarity_is_a_float_in_unit_interval(fitted):
    for a in CORPUS:
        for b in CORPUS:
            value = fitted.similarity(a, b)
            assert isinstance(value, float)
            assert 0.0 <= value <= 1.0


def test_related_documents_score_higher_than_unrelated(fitted):
    related = fitted.similarity(CORPUS[0], CORPUS[1])
    unrelated = fitted.similarity(CORPUS[0], CORPUS[2])
    assert related > unrelated


def test_get_candidates_returns_the_right_indices(fitted):
    candidates = fitted.get_candidates(CORPUS[0], CORPUS, top_k=2)
    indices = [i for i, _ in candidates]
    assert indices[0] == 0
    assert 1 in indices
    assert all(score >= 0.3 for _, score in candidates)
    assert [s for _, s in candidates] == sorted((s for _, s in candidates), reverse=True)


def test_transform_before_fit_raises():
    with pytest.raises(ModelNotFittedError):
        TFIDFLSAFilter().transform(["x"])


@pytest.mark.parametrize("corpus", [["only one"], ["", " "]])
def test_fit_rejects_unusable_corpora(corpus):
    with pytest.raises(ModelNotFittedError):
        TFIDFLSAFilter().fit(corpus)


def test_empty_candidate_corpus(fitted):
    assert fitted.get_candidates("database", [], top_k=3) == []
