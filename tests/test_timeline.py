"""Unit tests for newest-first Year/Month timeline ticks and date mapping."""

from __future__ import annotations

import unittest
from datetime import date, datetime
from pathlib import Path

from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.timeline import (
    build_timeline_ticks,
    date_at_fraction,
    index_for_fraction,
)


def _pic(name: str, year: int, month: int, day: int = 1) -> PictureItem:
    return PictureItem(
        path=Path(name),
        file_name=name,
        file_size_bytes=10,
        mtime_ns=0,
        taken_at=datetime(year, month, day, 12, 0),
    )


class TimelineTests(unittest.TestCase):
    def test_empty_collection_returns_no_ticks(self) -> None:
        self.assertEqual(build_timeline_ticks(()), ())
        self.assertIsNone(date_at_fraction((), 0.5))
        self.assertEqual(index_for_fraction(0, 0.5), 0)

    def test_ticks_and_dates_follow_latest_first_order(self) -> None:
        pictures = (
            _pic("5.jpg", 2025, 6, 10),
            _pic("4.jpg", 2024, 11, 2),
            _pic("3.jpg", 2024, 3, 5),
            _pic("2.jpg", 2022, 6, 8),
            _pic("1.jpg", 2022, 1, 4),
        )
        ticks = build_timeline_ticks(pictures)
        self.assertEqual(
            [(t.year, t.month, t.first_index, t.is_year_start) for t in ticks],
            [
                (2025, 6, 0, True),
                (2024, 11, 1, True),
                (2024, 3, 2, False),
                (2022, 6, 3, True),
                (2022, 1, 4, False),
            ],
        )
        self.assertEqual(date_at_fraction(pictures, 0.0), date(2025, 6, 10))
        self.assertEqual(date_at_fraction(pictures, 1.0), date(2022, 1, 4))

    def test_index_for_fraction_clamps_bounds(self) -> None:
        self.assertEqual(index_for_fraction(10, -0.5), 0)
        self.assertEqual(index_for_fraction(10, 1.5), 9)


if __name__ == "__main__":
    unittest.main()
