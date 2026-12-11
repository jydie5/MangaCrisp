import pytest

from mangacrisp_app.vertical_layout import PageAnchor, VerticalLayout


def test_visible_edges_and_gaps():
    layout = VerticalLayout(3, 100, gap=10)
    assert layout.height == 470
    assert list(layout.visible(0, 150)) == [0]
    assert list(layout.visible(150, 10)) == []
    assert layout.requests(150, 10) == (1, 0)
    assert list(layout.visible(149, 12)) == [0, 1]
    assert layout.requests(160, 150) == (1, 2, 0)
    assert layout.requests(320, 150) == (2, 1)
    assert list(layout.visible(470, 90)) == []


def test_unknown_sizes_resize_and_correction_preserve_anchor():
    layout = VerticalLayout(5, 200)
    anchor = layout.anchor(308 + 75)
    assert anchor == PageAnchor(1, 0.25)
    y = layout.update(anchor, width=400, sizes={0: (400, 200), 1: (100, 200)})
    assert y == 408
    assert layout.anchor(y) == anchor
    assert layout.update(anchor, width=400, sizes={1: (200, 400)}) == y
    gap = layout.anchor(206)
    assert layout.update(gap, width=200, sizes={}) == 106


def test_invalid_batch_does_not_partially_change_layout():
    layout = VerticalLayout(2, 100)
    with pytest.raises(ValueError):
        layout.update(layout.anchor(0), width=400, sizes={0: (1, 4), 1: (0, 2)})
    assert layout.width == 100 and layout.bounds(1) == (158, 308)
    with pytest.raises(IndexError):
        layout.bounds(-1)


@pytest.mark.parametrize("count", [100, 10_000])
def test_synthetic_source_only_materializes_window_and_neighbors(count):
    layout = VerticalLayout(count, 600)
    cache = {}
    loads = []

    def materialize(index):
        loads.append(index)
        return object()

    for index in (0, 1, 2, count // 2, count - 1):
        top, _ = layout.bounds(index)
        requests = layout.requests(top, 1000)
        assert requests[0] == index
        assert len(requests) <= 4
        cache = {i: cache[i] if i in cache else materialize(i) for i in requests}
        assert len(cache) <= 4
    assert len(loads) == 11


def test_mixed_aspects_match_brute_force_intersections():
    layout = VerticalLayout(90, 123, gap=3)
    layout.update(layout.anchor(0), width=123, sizes={i: (i + 1, 43) for i in range(90)})
    for y in range(-10, layout.height + 1, 47):
        expected = [i for i in range(90) if layout.bounds(i)[0] < y + 237 and layout.bounds(i)[1] > y]
        assert list(layout.visible(y, 237)) == expected
