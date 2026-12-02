import numpy as np
import pytest

from core.clustering import NOISE_LABEL, SubmissionClusterer
from core.exceptions import PlagiarismEngineError


def unit(*values: float) -> list[float]:
    vector = np.array(values, dtype=float)
    return list(vector / np.linalg.norm(vector))


@pytest.fixture
def embeddings():
    # two tight groups (ids 1-3 and 4-5) and two clearly different outliers
    rows = [
        unit(1, 0.02, 0, 0), unit(1, 0.0, 0.03, 0), unit(1, 0.04, 0, 0.01),
        unit(0, 1, 0.02, 0), unit(0.01, 1, 0, 0.02),
        unit(0, 0, 1, 0),
        unit(0, 0, 0, 1),
    ]  # fmt: skip
    return [1, 2, 3, 4, 5, 6, 7], np.array(rows)


def test_similar_embeddings_are_grouped(embeddings):
    ids, matrix = embeddings
    result = SubmissionClusterer(eps=0.1, min_samples=2).cluster(ids, matrix)
    assert result[1] == result[2] == result[3] != NOISE_LABEL
    assert result[4] == result[5] != NOISE_LABEL
    assert result[1] != result[4]


def test_different_embeddings_are_noise(embeddings):
    ids, matrix = embeddings
    result = SubmissionClusterer(eps=0.1, min_samples=2).cluster(ids, matrix)
    assert result[6] == NOISE_LABEL
    assert result[7] == NOISE_LABEL


def test_suspicious_groups_exclude_noise(embeddings):
    ids, matrix = embeddings
    clusterer = SubmissionClusterer(eps=0.1, min_samples=2)
    groups = clusterer.get_suspicious_groups(clusterer.cluster(ids, matrix))
    assert groups == [[1, 2, 3], [4, 5]]
    assert all(6 not in g and 7 not in g for g in groups)


def test_summary_stats(embeddings):
    ids, matrix = embeddings
    clusterer = SubmissionClusterer(eps=0.1, min_samples=2)
    stats = clusterer.summary_stats(clusterer.cluster(ids, matrix))
    assert stats["cluster_count"] == 2
    assert stats["largest_cluster_size"] == 3
    assert stats["noise_ratio"] == pytest.approx(2 / 7)


def test_empty_input():
    clusterer = SubmissionClusterer()
    assert clusterer.cluster([], np.zeros((0, 4))) == {}
    assert clusterer.summary_stats({}) == {
        "cluster_count": 0, "largest_cluster_size": 0, "noise_ratio": 0.0, "total_submissions": 0,
    }  # fmt: skip


def test_shape_mismatch_raises():
    with pytest.raises(PlagiarismEngineError):
        SubmissionClusterer().cluster([1, 2], np.zeros((3, 4)))
