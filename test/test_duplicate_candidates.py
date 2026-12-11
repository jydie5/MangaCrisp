from mangacrisp_app.bookshelf import duplicate_candidates
from mangacrisp_app.library import Book


def test_duplicate_candidates_use_known_counts_and_preserve_shelf_order():
    books = [
        Book(str(i), title, "", f"missing/{i}", "external", "folder", count)
        for i, (title, count) in enumerate([
            (" Ａ　巻１", 12), ("A 巻2", 12), ("a  巻1 ", 12), ("A 巻1", 14),
            ("B", None), ("B", None), ("", 3), (" ", 3), ("C", 0), ("C", 0),
        ])
    ]
    assert duplicate_candidates(iter(books)) == [[books[0], books[2]]]
    assert books[0].title == " Ａ　巻１"
    assert duplicate_candidates([]) == []
