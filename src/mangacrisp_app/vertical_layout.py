"""Continuous reading geometry. No Qt, page provider access or eager decoding."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class PageAnchor:
    index: int
    fraction: float
    gap_offset: float = 0


class VerticalLayout:
    """Physical page order, half-open pixel intervals, provisional portrait sizes."""

    def __init__(self, count: int, width: int, *, gap: int = 8):
        if count < 1 or width < 1 or gap < 0:
            raise ValueError("invalid layout dimensions")
        self.width = width
        self.gap = gap
        self._ratios = [1.5] * count
        self._tops = [0] * count
        self._bottoms = [0] * count
        self._reflow(0)

    def _reflow(self, start: int) -> None:
        top = self._bottoms[start - 1] + self.gap if start else 0
        for index in range(start, len(self._ratios)):
            self._tops[index] = top
            self._bottoms[index] = top + max(1, round(self.width * self._ratios[index]))
            top = self._bottoms[index] + self.gap

    @property
    def height(self) -> int:
        return self._bottoms[-1]

    def bounds(self, index: int) -> tuple[int, int]:
        if not 0 <= index < len(self._tops):
            raise IndexError(index)
        return self._tops[index], self._bottoms[index]

    def visible(self, scroll: float, viewport: int) -> range:
        if viewport <= 0 or not isfinite(scroll):
            raise ValueError("invalid viewport")
        return range(bisect_right(self._bottoms, scroll), bisect_left(self._tops, scroll + viewport))

    def requests(self, scroll: float, viewport: int, *, margin: int = 1) -> tuple[int, ...]:
        """Replace the previous request set; prioritize visible pages over neighbors."""
        if margin < 0:
            raise ValueError("negative margin")
        visible = self.visible(scroll, viewport)
        after = range(visible.stop, min(len(self._tops), visible.stop + margin))
        before = range(visible.start - 1, max(-1, visible.start - margin - 1), -1)
        return (*visible, *after, *before)

    def anchor(self, y: float) -> PageAnchor:
        if not isfinite(y):
            raise ValueError("invalid anchor")
        y = min(self.height, max(0, y))
        index = bisect_right(self._tops, y) - 1
        top, bottom = self.bounds(index)
        return PageAnchor(index, min(1, (y - top) / (bottom - top)), max(0, y - bottom))

    def update(
        self,
        anchor: PageAnchor,
        *,
        width: int,
        sizes: Mapping[int, tuple[int, int]],
    ) -> float:
        """Reflow once per batch. Return the new document y of the same reading point."""
        self.bounds(anchor.index)
        if width < 1 or not 0 <= anchor.fraction <= 1 or not 0 <= anchor.gap_offset <= self.gap:
            raise ValueError("invalid layout update")
        changed = {}
        for index, (w, h) in sizes.items():
            self.bounds(index)
            if w < 1 or h < 1 or not isfinite(h / w):
                raise ValueError("invalid page size")
            if self._ratios[index] != h / w:
                changed[index] = h / w
        start = 0 if width != self.width else min(changed, default=len(self._tops))
        self.width = width
        for index, ratio in changed.items():
            self._ratios[index] = ratio
        self._reflow(start)
        top, bottom = self.bounds(anchor.index)
        return top + anchor.fraction * (bottom - top) + anchor.gap_offset
