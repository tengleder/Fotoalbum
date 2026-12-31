"""Unit tests for pure domain models, date ranges, and validation rules."""

from __future__ import annotations

import unittest
from datetime import date, datetime
from pathlib import Path

from fotoalbum.domain.errors import (
    InvalidDateRangeError,
    MissingSourceFolderError,
    SourceFolderNotFoundError,
    SourcePathNotDirectoryError,
)
from fotoalbum.domain.models import (
    DEFAULT_IMAGE_EXTENSIONS,
    AppConfig,
    DateRange,
    DateSource,
    OrganizationSummary,
    PictureItem,
    ScanPhase,
    ScanStatus,
)


def _pic(name: str, when: datetime, size: int = 100) -> PictureItem:
    return PictureItem(
        path=Path(name),
        file_name=name,
        file_size_bytes=size,
        mtime_ns=0,
        taken_at=when,
        date_source=DateSource.EXIF,
    )


class DomainModelTests(unittest.TestCase):
    def test_app_config_defaults_and_extension_validation(self) -> None:
        config = AppConfig()
        self.assertEqual(config.source_dirs, ())
        self.assertTrue(config.recursive)
        self.assertEqual(config.allowed_extensions, DEFAULT_IMAGE_EXTENSIONS)

        with self.assertRaises(ValueError):
            AppConfig(allowed_extensions=frozenset({"jpg"}))
        with self.assertRaises(ValueError):
            AppConfig(allowed_extensions=frozenset({".JPG"}))

    def test_date_range_validation(self) -> None:
        self.assertFalse(DateRange().is_active)
        active = DateRange(start=date(2024, 1, 1), end=date(2024, 12, 31))
        self.assertTrue(active.is_active)
        with self.assertRaises(InvalidDateRangeError):
            DateRange(start=date(2025, 1, 1), end=date(2024, 1, 1))

    def test_picture_item_and_summary(self) -> None:
        with self.assertRaises(ValueError):
            _pic("bad.jpg", datetime(2024, 1, 1), size=-5)

        items = (
            _pic("a.jpg", datetime(2024, 1, 2), size=100),
            _pic("b.png", datetime(2024, 5, 3), size=250),
        )
        summary = OrganizationSummary(
            source_dirs=(Path("album"),),
            pictures=items,
            total_bytes=350,
            earliest_date=date(2024, 1, 2),
            latest_date=date(2024, 5, 3),
        )
        self.assertEqual(summary.picture_count, 2)
        self.assertEqual(summary.total_bytes, 350)

    def test_scan_status_and_domain_errors(self) -> None:
        status = ScanStatus(phase=ScanPhase.INDEXING, picture_count=4)
        self.assertEqual(status.phase, ScanPhase.INDEXING)
        self.assertIsInstance(MissingSourceFolderError(), Exception)
        self.assertEqual(SourceFolderNotFoundError(Path("x")).path, Path("x"))
        self.assertEqual(SourcePathNotDirectoryError(Path("y")).path, Path("y"))


if __name__ == "__main__":
    unittest.main()
