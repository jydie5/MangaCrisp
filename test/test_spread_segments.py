from __future__ import annotations

from pathlib import Path

from mangacrisp_app.spread_segments import (
    book_segment_key,
    load_segment_starts,
    page_groups,
    save_segment_starts,
)


def test_segments_keep_earlier_pairs_and_landscape_solo() -> None:
    assert page_groups(9, (5,), {3, 6}, False) == [(0, 1), (2,), (3,), (4,), (5,), (6,), (7, 8)]


def test_segments_are_local_to_a_hashed_book_key_and_persist(tmp_path) -> None:
    path = tmp_path / "settings.json"
    key = book_segment_key([Path("a/001.png"), Path("a/002.png")])
    save_segment_starts(path, key, (3, 7))
    assert load_segment_starts(path, key, 10) == (3, 7)
    assert load_segment_starts(path, "other", 10) == ()
