"""Timeline tick calculation for Year/Month scrollbar navigation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .models import PictureItem


@dataclass(frozen=True, slots=True)
class TimelineTick:
    """Position marker for a year or month boundary inside a sorted collection.

    Attributes:
        year: Four-digit calendar year.
        month: Calendar month number (1–12).
        first_index: Zero-based index of the first picture in this month.
        fraction: Normalized scroll position in ``[0.0, 1.0]``.
        is_year_start: ``True`` for the first tick and whenever the year changes.
    """

    year: int
    month: int
    first_index: int
    fraction: float
    is_year_start: bool


def build_timeline_ticks(pictures: tuple[PictureItem, ...]) -> tuple[TimelineTick, ...]:
    """Compute Year and Month tick positions for date-sorted pictures.

    Args:
        pictures: Pictures already ordered chronologically by ``taken_at``.

    Returns:
        Tuple of :class:`TimelineTick` markers in chronological order.
    """
    total = len(pictures)
    if total == 0:
        return ()

    denominator = max(1, total - 1)
    ticks: list[TimelineTick] = []
    previous_year: int | None = None
    seen_month: tuple[int, int] | None = None

    for index, picture in enumerate(pictures):
        year = picture.taken_at.year
        month = picture.taken_at.month
        key = (year, month)
        if key == seen_month:
            continue
        seen_month = key
        is_year_start = previous_year is None or year != previous_year
        previous_year = year
        ticks.append(
            TimelineTick(
                year=year,
                month=month,
                first_index=index,
                fraction=index / denominator,
                is_year_start=is_year_start,
            )
        )

    return tuple(ticks)


def index_for_fraction(total_items: int, fraction: float) -> int:
    """Map a normalized scroll fraction in ``[0.0, 1.0]`` to a valid item index.

    Args:
        total_items: Number of items in the displayed collection.
        fraction: Normalized position; values outside ``[0.0, 1.0]`` are clamped.

    Returns:
        Zero-based item index in ``[0, max(0, total_items - 1)]``.
    """
    if total_items <= 1:
        return 0
    clamped = max(0.0, min(1.0, fraction))
    return round(clamped * (total_items - 1))


def date_at_fraction(
    pictures: tuple[PictureItem, ...],
    fraction: float,
) -> date | None:
    """Return the capture date of the picture at normalized ``fraction``."""
    if not pictures:
        return None
    return pictures[index_for_fraction(len(pictures), fraction)].taken_at.date()
