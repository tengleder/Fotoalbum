"""Tests for distinguishing saved, new, and removed pictures in the album picker."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

from fotoalbum.domain.models import (
    DateRange,
    DateSource,
    OrganizationSummary,
    PictureItem,
)
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.album_add_dialog import AlbumAddPicturesDialog
from fotoalbum.ui.gallery_delegate import resolve_tile_mark
from fotoalbum.ui.gallery_model import IN_ALBUM_ROLE, SAVED_MEMBER_ROLE
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.thumbnail_loader import AsyncThumbnailLoader


def _picture(picture_id: int) -> PictureItem:
    return PictureItem(
        picture_id=picture_id,
        path=Path(f"missing/{picture_id}.jpg"),
        file_name=f"{picture_id}.jpg",
        file_size_bytes=1,
        mtime_ns=picture_id,
        taken_at=datetime(2025, 1, picture_id),
        date_source=DateSource.EXIF,
    )


class AlbumPickerMarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pictures = tuple(_picture(i) for i in (4, 3, 2, 1))
        loader = AsyncThumbnailLoader(
            provider=SqliteThumbnailCache(Path(tmp.name) / "thumbnails.sqlite3")
        )
        self.addCleanup(loader.shutdown)
        self.dialog = AlbumAddPicturesDialog(
            album_name="Urlaub",
            query_pictures=self._query,
            member_ids=frozenset({1, 2}),
            loader=loader,
            translator=Translator("de"),
        )
        self.addCleanup(self.dialog.close)

    def _query(self, date_range: DateRange | None) -> OrganizationSummary:
        pictures = self.pictures if date_range is None else self.pictures[:2]
        return OrganizationSummary(
            source_dirs=(),
            pictures=pictures,
            total_bytes=0,
            earliest_date=None,
            latest_date=None,
            total_catalog_count=len(self.pictures),
        )

    def _click(self, picture_id: int) -> None:
        row = [p.picture_id for p in self.pictures].index(picture_id)
        panel = self.dialog.preview_panel
        panel._on_item_clicked(panel._model.index(row, 0))

    def _mark(self, picture_id: int) -> str | None:
        row = [p.picture_id for p in self.pictures].index(picture_id)
        index = self.dialog.preview_panel._model.index(row, 0)
        return resolve_tile_mark(
            "add",
            marked=bool(index.data(IN_ALBUM_ROLE)),
            saved=bool(index.data(SAVED_MEMBER_ROLE)),
        )

    def test_mark_resolution_keeps_other_modes_unchanged(self) -> None:
        self.assertEqual(resolve_tile_mark("add", marked=True, saved=False), "add")
        self.assertEqual(
            resolve_tile_mark("remove", marked=True, saved=False), "remove"
        )
        self.assertIsNone(resolve_tile_mark("remove", marked=False, saved=False))

    def test_states_and_summary_follow_clicks(self) -> None:
        self.assertEqual(
            [self._mark(i) for i in (1, 2, 3, 4)], ["saved"] * 2 + [None] * 2
        )
        self.assertEqual(
            self.dialog.summary_label.text(),
            "Bereits im Album: 2  ·  Neu: 0  ·  Wird entfernt: 0",
        )

        self._click(1)
        self._click(3)
        self.assertEqual(
            [self._mark(i) for i in (1, 2, 3, 4)], ["remove", "saved", "add", None]
        )
        self.assertEqual(
            self.dialog.summary_label.text(),
            "Bereits im Album: 1  ·  Neu: 1  ·  Wird entfernt: 1",
        )
        self.assertEqual(self.dialog.selected_member_ids(), frozenset({2, 3}))

        # Clicking again undoes both decisions.
        self._click(1)
        self._click(3)
        self.assertEqual(self._mark(1), "saved")
        self.assertIsNone(self._mark(3))
        self.assertEqual(self.dialog.selected_member_ids(), frozenset({1, 2}))

    def test_date_filter_keeps_marks_and_hidden_selection(self) -> None:
        self._click(1)
        self._click(3)
        day = datetime(2025, 1, 3).date()
        self.dialog._load_range(DateRange(start=day, end=None))
        self.assertEqual(self.dialog.preview_panel._model.rowCount(), 2)
        self.assertEqual(self._mark(3), "add")
        self.dialog._load_range(None)
        self.assertEqual(self._mark(1), "remove")
        self.assertEqual(self.dialog.selected_member_ids(), frozenset({2, 3}))

    def test_each_state_is_painted_differently(self) -> None:
        self._click(1)
        self._click(3)
        self.dialog.show()
        panel = self.dialog.preview_panel
        panel.list_view.clearSelection()
        panel.list_view.setCurrentIndex(panel._model.index(-1, 0))
        QApplication.processEvents()
        image = panel.list_view.viewport().grab().toImage()
        ratio = image.devicePixelRatio()
        colors: list[str] = []
        for row in range(4):
            rect = panel.list_view.visualRect(panel._model.index(row, 0))
            x, y = rect.left() + 3, rect.center().y()
            colors.append(QColor(image.pixel(int(x * ratio), int(y * ratio))).name())
        self.assertEqual(len(set(colors)), 4, colors)

    def test_viewer_deletion_mode_ignores_saved_members(self) -> None:
        panel = self.dialog.preview_panel
        panel.set_album_selection_mode(False)
        index = panel._model.index(3, 0)
        self.assertFalse(index.data(SAVED_MEMBER_ROLE))


if __name__ == "__main__":
    unittest.main()
