"""Pure rules for the slow pan and zoom of the dynamic slideshow."""

from __future__ import annotations

from dataclasses import dataclass
from random import Random

MIN_ZOOM: float = 1.03
"""Smallest magnification; the spare border leaves room for the drift."""

_ZOOM_CHANGE: tuple[float, float] = (0.04, 0.10)
_MAX_DRIFT: float = 0.8

MAX_ZOOM: float = MIN_ZOOM + _ZOOM_CHANGE[1]
"""Largest magnification; pictures are decoded this much larger to stay sharp."""

Rect = tuple[float, float, float, float]
"""Left, top, width, and height."""


@dataclass(frozen=True, slots=True)
class PanZoom:
    """Linear movement of one picture from a start to an end position.

    Drift values are fractions of the spare border around the original position, so
    that the moving picture always covers the place of the unmoved picture.
    """

    zoom: tuple[float, float]
    drift_x: tuple[float, float]
    drift_y: tuple[float, float]

    def rect_at(self, progress: float, fitted: Rect) -> Rect:
        """Return the picture rectangle at ``progress`` between 0 and 1."""
        p = max(0.0, min(1.0, progress))
        zoom, drift_x, drift_y = (
            start + (end - start) * p
            for start, end in (self.zoom, self.drift_x, self.drift_y)
        )
        left, top, width, height = fitted
        spare_x, spare_y = width * (zoom - 1) / 2, height * (zoom - 1) / 2
        return (
            left - spare_x + drift_x * spare_x,
            top - spare_y + drift_y * spare_y,
            width * zoom,
            height * zoom,
        )


def create_pan_zoom(random: Random) -> PanZoom:
    """Create a slight random movement that zooms either in or out."""
    zoom = (MIN_ZOOM, MIN_ZOOM + random.uniform(*_ZOOM_CHANGE))
    if random.random() < 0.5:
        zoom = (zoom[1], zoom[0])
    start_x, start_y, end_x, end_y = (
        random.uniform(-_MAX_DRIFT, _MAX_DRIFT) for _ in range(4)
    )
    return PanZoom(zoom=zoom, drift_x=(start_x, end_x), drift_y=(start_y, end_y))
