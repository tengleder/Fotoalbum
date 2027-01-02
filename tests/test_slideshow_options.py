"""Tests for the dynamic view, the date overlay, and the full-screen slideshow."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from random import Random
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fotoalbum.domain.models import DateSource, PictureItem
from fotoalbum.domain.slideshow_models import SlideshowOptions
from fotoalbum.domain.slideshow_motion import MAX_ZOOM, MIN_ZOOM, create_pan_zoom
from fotoalbum.infrastructure.exif_reader import resolve_capture_date
from fotoalbum.infrastructure.sqlite_settings import SqliteSettingsStore
from fotoalbum.ui import slideshow_stage
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.slideshow_canvas import CrossfadeCanvas
from fotoalbum.ui.slideshow_stage import format_slide_date
from fotoalbum.ui.slideshow_tab import SlideshowTab
from main import create_main_window

DEMO_DIR = Path(__file__).resolve().parents[1] / "assets" / "demo_pictures"


def _picture(
    name: str, taken: datetime, source: DateSource, folder: Path = Path(".")
) -> PictureItem:
    return PictureItem(
        picture_id=1,
        path=folder / name,
        file_name=name,
        file_size_bytes=1,
        mtime_ns=1,
        taken_at=taken,
        date_source=source,
    )


def _image(color: str, width: int = 800, height: int = 600) -> QImage:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(color))
    return image


class MotionRuleTests(unittest.TestCase):
    def test_movement_is_slight_and_always_covers_the_original_place(self) -> None:
        left, top, width, height = fitted = (10.0, 20.0, 900.0, 600.0)
        directions = set()
        for seed in range(200):
            motion = create_pan_zoom(Random(seed))
            change = abs(motion.zoom[1] - motion.zoom[0])
            self.assertTrue(0.04 <= change <= 0.10 + 1e-9)
            directions.add(motion.zoom[1] > motion.zoom[0])
            for step in range(11):
                x, y, w, h = motion.rect_at(step / 10, fitted)
                self.assertTrue(MIN_ZOOM - 1e-9 <= w / width <= MAX_ZOOM + 1e-9)
                self.assertAlmostEqual(w / h, width / height)
                self.assertLessEqual(x, left)
                self.assertLessEqual(y, top)
                self.assertGreaterEqual(x + w, left + width)
                self.assertGreaterEqual(y + h, top + height)
        self.assertEqual(directions, {True, False})

    def test_progress_outside_the_range_stops_at_the_ends(self) -> None:
        motion = create_pan_zoom(Random(1))
        fitted = (0.0, 0.0, 100.0, 100.0)
        self.assertEqual(motion.rect_at(-1, fitted), motion.rect_at(0, fitted))
        self.assertEqual(motion.rect_at(5, fitted), motion.rect_at(1, fitted))


class SlideDateTests(unittest.TestCase):
    def test_date_in_words_only_if_the_date_taken_is_known(self) -> None:
        taken = datetime(2014, 5, 14, 10, 0)
        camera = _picture("a.jpg", taken, DateSource.EXIF)
        self.assertEqual(format_slide_date(camera, "de"), "14. Mai 2014")
        self.assertEqual(format_slide_date(camera, "en"), "May 14, 2014")
        unknown = _picture("a.jpg", taken, DateSource.FILE_MTIME)
        self.assertEqual(format_slide_date(unknown, "de"), "")

    def test_date_from_the_file_name_counts_as_known(self) -> None:
        name = "IMG-20200506-WA0001.jpg"
        named = _picture(name, datetime(2020, 5, 6, 12), DateSource.FILE_MTIME)
        self.assertEqual(format_slide_date(named, "de"), "6. Mai 2020")
        # The catalog still contains the file date: do not show a wrong day.
        stale = _picture(name, datetime(2023, 1, 1, 12), DateSource.FILE_MTIME)
        self.assertEqual(format_slide_date(stale, "de"), "")


class SlideshowOptionWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        patcher = patch.object(slideshow_stage, "keep_screen_on")
        self.screen_on = patcher.start()
        self.addCleanup(patcher.stop)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def _tab(self) -> SlideshowTab:
        pictures = []
        for index, color in enumerate(("red", "blue")):
            picture = _picture(
                f"{index}.jpg",
                datetime(2014, 5, 14 + index),
                DateSource.EXIF,
                self.root,
            )
            Image.new("RGB", (320, 240), color).save(picture.path)
            pictures.append(picture)
        tab = SlideshowTab(Translator("de"))
        self.addCleanup(tab.deleteLater)
        self.addCleanup(tab.shutdown)
        tab.resize(1000, 700)
        tab.set_pictures(tuple(pictures))
        tab.show()
        self._load(tab)
        return tab

    def _load(self, tab: SlideshowTab) -> None:
        QTest.qWait(90)
        tab._loader.wait_for_done(3000)
        QApplication.processEvents()

    def _canvas(self) -> CrossfadeCanvas:
        canvas = CrossfadeCanvas()
        self.addCleanup(canvas.deleteLater)
        canvas.resize(820, 620)
        return canvas

    def test_picture_moves_only_while_dynamic_playback_runs(self) -> None:
        canvas = self._canvas()
        canvas.set_running(True)
        self.assertFalse(canvas.is_moving)
        plain = canvas.target_size(1.0)
        canvas.set_dynamic(True)
        self.assertGreater(canvas.target_size(1.0).width(), plain.width())
        image = _image("#808080")
        for x in range(0, 800, 40):
            for y in range(600):
                image.setPixelColor(x, y, QColor("white"))
        canvas.set_image(image, animate=False)
        first = canvas.grab().toImage()
        self.assertEqual(canvas.grab().toImage(), first)
        canvas.advance_motion(2500)
        self.assertNotEqual(canvas.grab().toImage(), first)
        canvas.set_running(True)
        self.assertTrue(canvas.is_moving)
        canvas.set_running(False)
        self.assertFalse(canvas.is_moving)

    def test_date_is_readable_in_the_bottom_left_corner(self) -> None:
        for color in ("white", "black"):
            canvas = self._canvas()
            canvas.set_image(_image(color), animate=False, caption="14. Mai 2014")
            self.assertEqual(canvas.caption, "")
            hidden = canvas.grab().toImage()
            canvas.set_caption_visible(True)
            self.assertEqual(canvas.caption, "14. Mai 2014")
            shown = canvas.grab().toImage()
            ratio = shown.devicePixelRatio()
            changed = [
                (x, y)
                for x in range(0, shown.width(), 2)
                for y in range(0, shown.height(), 2)
                if shown.pixel(x, y) != hidden.pixel(x, y)
            ]
            self.assertTrue(changed)
            self.assertLess(max(x for x, _ in changed), 410 * ratio)
            self.assertGreater(min(y for _, y in changed), 500 * ratio)
            values = [QColor(shown.pixel(x, y)).value() for x, y in changed]
            if color == "black":
                self.assertGreater(max(values), 240)
            else:
                self.assertLess(min(values), 110)

    def test_full_screen_takes_the_canvas_and_gives_it_back(self) -> None:
        for leave in ("escape", "f11", "double_click", "close", "dialog"):
            with self.subTest(leave):
                tab = self._tab()
                self.assertFalse(tab.is_playing)
                tab.fullscreen_button.click()
                window = tab.stage.window
                assert window is not None
                self.assertIs(tab.canvas.window(), window)
                self.assertTrue(window.isFullScreen())
                self.assertTrue(tab.is_playing)
                self.screen_on.assert_called_with(True)
                QTest.keyClick(window, Qt.Key.Key_Space)
                self.assertFalse(tab.is_playing)
                self.screen_on.assert_called_with(False)
                QTest.keyClick(window, Qt.Key.Key_Right)
                self.assertEqual(tab.current_index, 1)
                if leave == "escape":
                    QTest.keyClick(window, Qt.Key.Key_Escape)
                elif leave == "f11":
                    QTest.keyClick(window, Qt.Key.Key_F11)
                elif leave == "double_click":
                    QTest.mouseDClick(tab.canvas, Qt.MouseButton.LeftButton)
                elif leave == "close":
                    window.close()
                else:
                    QApplication.sendEvent(window, QEvent(QEvent.Type.WindowBlocked))
                    QApplication.processEvents()
                self.assertIsNone(tab.stage.window)
                self.assertIs(tab.canvas.window(), tab)
                self.assertTrue(tab.canvas.isVisible())
                self.assertFalse(window.isVisible())
                self.assertEqual(tab.current_index, 1)

    def test_pointer_and_hint_disappear_until_the_mouse_moves(self) -> None:
        tab = self._tab()
        tab.stage.enter_fullscreen()
        window = tab.stage.window
        assert window is not None
        blank = Qt.CursorShape.BlankCursor
        self.assertNotEqual(window.cursor().shape(), blank)
        self.assertIn("Esc", tab.canvas._hint)
        window._hide_pointer()
        self.assertEqual(window.cursor().shape(), blank)
        self.assertEqual(tab.canvas._hint, "")
        QTest.mouseMove(tab.canvas, QPoint(50, 50))
        QTest.mouseMove(tab.canvas, QPoint(52, 51))
        self.assertEqual(window.cursor().shape(), blank)
        QTest.mouseMove(tab.canvas, QPoint(200, 200))
        self.assertNotEqual(window.cursor().shape(), blank)

    def test_full_screen_needs_pictures_and_ends_on_shutdown(self) -> None:
        empty = SlideshowTab(Translator("de"))
        self.addCleanup(empty.deleteLater)
        self.assertFalse(empty.fullscreen_button.isEnabled())
        empty.stage.toggle_fullscreen()
        self.assertIsNone(empty.stage.window)
        empty.shutdown()

        tab = self._tab()
        tab.stage.toggle_fullscreen()
        tab.shutdown()
        self.assertIsNone(tab.stage.window)
        self.screen_on.assert_called_with(False)

    def test_date_follows_the_picture_and_the_language(self) -> None:
        tab = self._tab()
        tab.show_date_checkbox.setChecked(True)
        self.assertEqual(tab.canvas.caption, "14. Mai 2014")
        tab.step(1)
        self._load(tab)
        self.assertEqual(tab.canvas.caption, "15. Mai 2014")
        tab.retranslate_ui(Translator("en"))
        self.assertEqual(tab.canvas.caption, "May 15, 2014")
        self.assertEqual(tab.fullscreen_button.text(), "Full screen")

    def test_demo_pictures_play_with_their_capture_dates(self) -> None:
        entries = json.loads((DEMO_DIR / "manifest.json").read_text(encoding="utf-8"))
        pictures = []
        for index, entry in enumerate(entries):
            path = DEMO_DIR / entry["file"]
            found = resolve_capture_date(path, path.stat().st_mtime_ns)
            pictures.append(
                PictureItem(
                    picture_id=index + 1,
                    path=path,
                    file_name=path.name,
                    file_size_bytes=path.stat().st_size,
                    mtime_ns=path.stat().st_mtime_ns,
                    taken_at=found.taken_at,
                    date_source=found.detail.source,
                )
            )
        tab = SlideshowTab(Translator("en"))
        self.addCleanup(tab.deleteLater)
        self.addCleanup(tab.shutdown)
        tab.resize(1000, 700)
        tab.stage.set_options(SlideshowOptions(dynamic=True, show_date=True))
        tab.set_pictures(tuple(pictures))
        tab.show()
        self._load(tab)
        frames = set()
        for entry in entries:
            expected = datetime.fromisoformat(entry["taken_at"])
            text = f"{expected:%B} {expected.day}, {expected.year}"
            self.assertEqual(tab.canvas.caption, text)
            tab.canvas.stop_animation()
            frame = tab.canvas.grab().toImage()
            frames.add(bytes(frame.constBits()))
            tab.step(1)
            self._load(tab)
        self.assertEqual(len(frames), len(entries))
        self.assertEqual(tab.current_index, 0)

    def test_options_are_off_at_first_and_remembered(self) -> None:
        store = SqliteSettingsStore(self.root / "data" / "catalog.sqlite3")
        self.assertEqual(store.load_slideshow_options(), SlideshowOptions())
        for expected in (SlideshowOptions(True, True), SlideshowOptions(False, True)):
            window = create_main_window(
                language="de",
                data_dir=self.root / "data",
                load_cached=True,
                check_references=False,
            )
            try:
                tab = window.slideshow_tab
                tab.dynamic_checkbox.setChecked(expected.dynamic)
                tab.show_date_checkbox.setChecked(expected.show_date)
                self.assertEqual(store.load_slideshow_options(), expected)
            finally:
                window.close()
            reopened = create_main_window(
                language="de",
                data_dir=self.root / "data",
                load_cached=True,
                check_references=False,
            )
            try:
                self.assertEqual(reopened.slideshow_tab.stage.options, expected)
                box = reopened.slideshow_tab.dynamic_checkbox
                self.assertEqual(box.isChecked(), expected.dynamic)
            finally:
                reopened.close()


if __name__ == "__main__":
    unittest.main()
