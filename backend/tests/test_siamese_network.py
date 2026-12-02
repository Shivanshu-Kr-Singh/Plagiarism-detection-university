import numpy as np
import pytest

pytest.importorskip("torch")

from core.exceptions import ModelLoadError, PlagiarismEngineError  # noqa: E402
from core.siamese_network import SiamesePlagiarismDetector  # noqa: E402

DIM = 32


def make_pairs(count: int, similar: bool, seed: int) -> list[tuple[np.ndarray, np.ndarray]]:
    rng = np.random.default_rng(seed)
    pairs = []
    for _ in range(count):
        base = rng.normal(size=DIM)
        other = base + rng.normal(scale=0.05, size=DIM) if similar else rng.normal(size=DIM)
        pairs.append((base, other))
    return pairs


@pytest.fixture
def detector() -> SiamesePlagiarismDetector:
    return SiamesePlagiarismDetector(embedding_dim=DIM, hidden_dim=16)


def test_predict_is_in_unit_interval_and_flags_untrained(detector):
    value = detector.predict(np.ones(DIM), np.arange(DIM, dtype=float))
    assert 0.0 <= value <= 1.0
    assert detector.is_trained is False


def test_training_reduces_loss_and_improves_accuracy(detector):
    positives, negatives = make_pairs(40, True, 1), make_pairs(40, False, 2)
    history = detector.train(positives, negatives, epochs=40, lr=1e-2)

    assert set(history) == {"loss", "accuracy"}
    assert len(history["loss"]) == 40
    assert history["loss"][-1] < history["loss"][0]
    assert history["accuracy"][-1] > 0.9
    assert detector.is_trained


def test_trained_model_separates_new_pairs(detector):
    detector.train(make_pairs(60, True, 1), make_pairs(60, False, 2), epochs=40, lr=1e-2)
    similar = np.mean([detector.predict(a, b) for a, b in make_pairs(20, True, 7)])
    different = np.mean([detector.predict(a, b) for a, b in make_pairs(20, False, 8)])
    assert similar > different + 0.3


def test_save_and_load_round_trip(detector, tmp_path):
    detector.train(make_pairs(20, True, 1), make_pairs(20, False, 2), epochs=5, lr=1e-2)
    path = str(tmp_path / "models" / "siamese.pt")
    detector.save(path)

    restored = SiamesePlagiarismDetector(embedding_dim=DIM, hidden_dim=16, model_path=path)
    a, b = make_pairs(1, True, 3)[0]
    assert restored.is_trained
    assert restored.predict(a, b) == pytest.approx(detector.predict(a, b), abs=1e-6)


def test_loading_a_missing_file_or_wrong_dimensions_fails(detector, tmp_path):
    with pytest.raises(ModelLoadError):
        SiamesePlagiarismDetector(embedding_dim=DIM, hidden_dim=16, model_path=str(tmp_path / "missing.pt"))
    path = str(tmp_path / "s.pt")
    detector.save(path)
    with pytest.raises(ModelLoadError):
        SiamesePlagiarismDetector(embedding_dim=DIM + 1, hidden_dim=16, model_path=path)


def test_training_requires_both_classes_and_matching_dimensions(detector):
    with pytest.raises(PlagiarismEngineError):
        detector.train([], make_pairs(2, False, 1))
    with pytest.raises(PlagiarismEngineError):
        detector.train([(np.ones(DIM + 3), np.ones(DIM + 3))], make_pairs(2, False, 1))
