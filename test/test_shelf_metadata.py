from __future__ import annotations

from dataclasses import dataclass

from mangacrisp_app.shelf_metadata import (
    ShelfEntry,
    ShelfMetadataStore,
    inferred_series_name,
    inferred_volume,
)


@dataclass(frozen=True)
class _Book:
    id: str
    title: str


def test_infers_only_clear_final_volume_markers():
    assert inferred_series_name("作品 第3巻") == "作品"
    assert inferred_volume("作品 第3巻") == 3
    assert inferred_series_name("Journey v2") == "Journey"
    assert inferred_volume("Journey v2") == 2
    assert inferred_series_name("20世紀少年") == "20世紀少年"
    assert inferred_volume("20世紀少年") is None


def test_manual_series_and_order_survive_a_new_store(tmp_path):
    path = tmp_path / "state" / "shelf-metadata.json"
    store = ShelfMetadataStore(path)
    store.set_entry("later", ShelfEntry(series_name="連載", volume_order=2, hide_from_continue=True))
    store.set_entry("first", ShelfEntry(series_name="連載", volume_order=1))
    store.set_preferences(columns=3, theme="light")

    restored = ShelfMetadataStore(path)
    books = [_Book("later", "anything"), _Book("first", "anything else")]
    assert [book.id for book in restored.ordered_series(books, "連載")] == ["first", "later"]
    assert restored.entry("later").hide_from_continue is True
    assert restored.preferences.columns == 3
    assert restored.preferences.theme == "light"


def test_next_book_stays_in_inferred_or_manual_series(tmp_path):
    store = ShelfMetadataStore(tmp_path / "shelf.json")
    volume_one = _Book("one", "Clouds 第1巻")
    volume_two = _Book("two", "Clouds 第2巻")
    unrelated = _Book("other", "Other 第1巻")
    assert store.next_book(volume_one, [volume_one, unrelated, volume_two]) == volume_two
    assert store.next_book(volume_two, [volume_one, unrelated, volume_two]) is None

    store.set_entry("other", ShelfEntry(series_name="Clouds", volume_order=3))
    assert store.next_book(volume_two, [volume_one, unrelated, volume_two]) == unrelated
