"""The demo-class generator must be deterministic and produce full-length, distinct papers."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "demo_data"))

import papers  # noqa: E402


def test_same_seed_gives_identical_papers():
    first = [p.text() for p in papers.generate_class(seed=11)]
    second = [p.text() for p in papers.generate_class(seed=11)]
    assert first == second
    assert first != [p.text() for p in papers.generate_class(seed=12)]


def test_fifty_distinct_research_papers_of_realistic_length():
    class_ = papers.generate_class(seed=11)
    texts = [p.text() for p in class_]
    assert len(class_) == 50 and len(set(texts)) == 50
    assert all(400 <= len(t.split()) <= 560 for t in texts)
    assert all(section in texts[0] for section in papers.SECTIONS) and "References" in texts[0]


def test_each_topic_has_an_original_author_and_copiers_come_after_their_source():
    class_ = papers.generate_class(seed=11)
    originals = [p for p in class_ if p.parent is None]
    assert len(originals) == 5
    by_index = {p.index: p for p in class_}
    for p in class_:
        if p.parent is not None:
            assert p.parent < p.index and by_index[p.parent].topic == p.topic
            assert 0 < p.copy_fraction <= papers.MAX_COPY
