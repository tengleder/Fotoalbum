"""Tests for the Albums Slideshow (Diashow) tab, crossfade, and audio port."""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QKeyEvent
from PySide6.QtWidgets import QApplication

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.domain.models import AppConfig
from fotoalbum.domain.slideshow_models import (
    DEFAULT_SLIDESHOW_SPEED,
    SLIDESHOW_SPEED_SECONDS,
    MusicTrack,
    PreparedAudioBackend,
)
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.ui.i18n import Translator
from fotoalbum.ui.slideshow_canvas import CrossfadeCanvas
from fotoalbum.ui.slideshow_tab import SlideshowTab
from main import create_main_window


def _write_jpeg(path: Path, day: int, color: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (320, 240), color).save(path, "JPEG")
    ts = datetime(2025, 6, day, 12, 0).timestamp()
    os.utime(path, (ts, ts))


class SlideshowDomainTests(unittest.TestCase):
    def test_music_track_validation_and_prepared_audio_backend(self) -> None:
        with self.assertRaises(ValueError):
            MusicTrack(path=Path("song.mp3"), title="   ")
        backend = PreparedAudioBackend()
        self.assertFalse(backend.is_available)
        track = MusicTrack(path=Path("song.mp3"), title="song")
        backend.load_tracks((track,))
        self.assertEqual(backend.loaded_tracks, (track,))
        backend.play()
        self.assertEqual(backend.state, "playing")
        backend.pause()
        self.assertEqual(backend.state, "paused")
        backend.stop()
        self.assertEqual(backend.state, "stopped")
        self.assertEqual(SLIDESHOW_SPEED_SECONDS[DEFAULT_SLIDESHOW_SPEED], 5)


class SlideshowWidgetAndWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_crossfade_canvas_animation_and_clear(self) -> None:
        canvas = CrossfadeCanvas()
        img1 = QImage(100, 80, QImage.Format.Format_RGB32)
        img1.fill(Qt.GlobalColor.red)
        img2 = QImage(100, 80, QImage.Format.Format_RGB32)
        img2.fill(Qt.GlobalColor.blue)
        canvas.set_image(img1, animate=False)
        self.assertEqual(canvas.blend_alpha, 1.0)
        canvas.set_image(img2, animate=True)
        self.assertEqual(canvas.blend_alpha, 0.0)
        canvas.stop_animation()
        self.assertEqual(canvas.blend_alpha, 1.0)
        canvas.clear()
        self.assertEqual(canvas.blend_alpha, 1.0)
        canvas.deleteLater()

    def test_slideshow_tab_controls_music_queue_and_wrap_around(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p1, p2 = root / "p1.jpg", root / "p2.jpg"
            _write_jpeg(p1, 1, (200, 80, 80))
            _write_jpeg(p2, 2, (80, 80, 200))
            db_path = root / "data" / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(root,))
            )
            pics = catalog.query_pictures()
            audio = PreparedAudioBackend()
            tab = SlideshowTab(Translator("de"), audio_backend=audio)
            try:
                tab.set_pictures(pics)
                self.assertEqual(tab.current_index, 0)
                self.assertFalse(tab.is_playing)
                self.assertEqual(tab.play_pause_button.text(), "► Abspielen")

                # Forward & backward wrap around smoothly.
                tab.step(1)
                self.assertEqual(tab.current_index, 1)
                tab.step(1)
                self.assertEqual(tab.current_index, 0)
                tab.step(-1)
                self.assertEqual(tab.current_index, 1)

                # Space toggles play/pause.
                space = QKeyEvent(
                    QKeyEvent.Type.KeyPress,
                    Qt.Key.Key_Space,
                    Qt.KeyboardModifier.NoModifier,
                )
                tab.keyPressEvent(space)
                self.assertTrue(tab.is_playing)
                self.assertEqual(tab.play_pause_button.text(), "Pause")

                # Music queuing filters unsupported files, skips cloud, deduplicates.
                song1 = root / "a.mp3"
                song2 = root / "b.wav"
                bad = root / "notes.txt"
                song1.write_bytes(b"mp3")
                song2.write_bytes(b"wav")
                bad.write_bytes(b"txt")
                with patch(
                    "fotoalbum.ui.slideshow_tab_layout.is_cloud_only_file",
                    side_effect=lambda p: p.name == "b.wav",
                ):
                    added = tab.add_music_files([song1, song1, song2, bad])
                self.assertEqual(added, 1)
                self.assertEqual(len(tab.music_tracks), 1)
                self.assertEqual(audio.loaded_tracks[0].title, "a")
                self.assertTrue(tab.clear_music_button.isEnabled())
                tab.clear_music_files()
                self.assertEqual(tab.music_tracks, ())
                self.assertFalse(tab.clear_music_button.isEnabled())

                # Retranslate updates buttons cleanly.
                tab.retranslate_ui(Translator("en"))
                self.assertEqual(tab.play_pause_button.text(), "Pause")
                tab.pause()
                self.assertEqual(tab.play_pause_button.text(), "► Play")
            finally:
                tab.shutdown()
                tab.deleteLater()

    def test_main_window_slideshow_tab_sync_and_auto_pause(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos, data_dir = root / "photos", root / "data"
            _write_jpeg(photos / "a.jpg", 1, (100, 180, 120))
            _write_jpeg(photos / "b.jpg", 2, (120, 100, 180))
            catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            albums = AlbumService(SqliteAlbumRepository(data_dir / "catalog.sqlite3"))
            album = albums.create_album("Sommer")
            albums.add_pictures(album.album_id, catalog.query_pictures())

            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                self.assertEqual(window.tabs.tabText(3), "Diashow")
                self.assertEqual(window.tabs.tabText(4), "Einstellungen")
                window.tabs.setCurrentIndex(3)
                self.assertEqual(window.slideshow_tab.album_combo.count(), 1)
                self.assertEqual(window.slideshow_tab.current_index, 0)
                window.slideshow_tab.play()
                self.assertTrue(window.slideshow_tab.is_playing)

                # Leaving the Diashow tab pauses playback automatically.
                window.tabs.setCurrentIndex(0)
                self.assertFalse(window.slideshow_tab.is_playing)
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
