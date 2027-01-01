"""Tests for local offline face detection, SQLite queries, and People tab."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from PySide6.QtWidgets import QApplication

from fotoalbum.application.face_service import FaceLibraryService
from fotoalbum.application.library_service import PictureLibraryService
from fotoalbum.application.runtime_paths import default_face_model_path
from fotoalbum.domain.face_models import (
    MAX_FACES_SLIDER_ANY,
    DetectedFace,
    FaceFilterCriteria,
)
from fotoalbum.domain.models import AppConfig
from fotoalbum.infrastructure.face_detector import YuNetFaceDetector
from fotoalbum.infrastructure.filesystem_scanner import FileSystemPictureScanner
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_faces import SqliteFaceRepository
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from main import create_main_window


def _write_jpeg(path: Path, day: int = 10) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (320, 240), (90, 140, 180)).save(path, "JPEG")
    ts = datetime(2025, 4, day, 12, 0).timestamp()
    os.utime(path, (ts, ts))


class _FakeDetector:
    """Deterministic test double mapping filename stems to detected faces."""

    def __init__(self, mapping: dict[str, tuple[DetectedFace, ...]]) -> None:
        self._mapping = mapping
        self.calls = 0

    def detect_faces_from_bytes(self, image_bytes: bytes) -> tuple[DetectedFace, ...]:
        self.calls += 1
        return self._mapping.get("bytes", ())

    def detect_faces_from_path(self, path: Path) -> tuple[DetectedFace, ...]:
        self.calls += 1
        return self._mapping.get(path.stem, ())


class FaceDomainAndRepositoryTests(unittest.TestCase):
    def test_criteria_validation_and_thresholds(self) -> None:
        c = FaceFilterCriteria(min_face_width_pct=12, max_faces=3, strictness="strict")
        self.assertAlmostEqual(c.min_confidence, 0.90)
        self.assertAlmostEqual(c.min_rel_width, 0.12)
        with self.assertRaises(ValueError):
            FaceFilterCriteria(strictness="unknown")
        with self.assertRaises(ValueError):
            FaceFilterCriteria(max_faces=-1)
        with self.assertRaises(ValueError):
            FaceFilterCriteria(album_id=0)

    def test_sqlite_face_repo_filtering_and_cascade_delete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            _write_jpeg(photos / "portrait.jpg", day=1)
            _write_jpeg(photos / "group.jpg", day=2)
            _write_jpeg(photos / "crowd.jpg", day=3)

            db_path = root / "data" / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            pics = {p.path.stem: p for p in catalog.query_pictures()}
            repo = SqliteFaceRepository(db_path)

            portrait_id = pics["portrait"].picture_id
            group_id = pics["group"].picture_id
            crowd_id = pics["crowd"].picture_id
            assert portrait_id is not None and group_id is not None
            assert crowd_id is not None

            repo.save_scan_batch(
                [
                    (
                        portrait_id,
                        pics["portrait"].mtime_ns,
                        (DetectedFace(0.95, 0.22, 0.28, 0.06),),
                    ),
                    (
                        group_id,
                        pics["group"].mtime_ns,
                        (
                            DetectedFace(0.85, 0.10, 0.12, 0.012),
                            DetectedFace(0.82, 0.11, 0.13, 0.014),
                        ),
                    ),
                    (
                        crowd_id,
                        pics["crowd"].mtime_ns,
                        tuple(DetectedFace(0.70, 0.05, 0.06, 0.003) for _ in range(5)),
                    ),
                ]
            )
            self.assertEqual(repo.count_scanned_pictures(), 3)

            # Loose + small min size matches all 3.
            loose = repo.query_matching_pictures(
                FaceFilterCriteria(
                    min_face_width_pct=4, max_faces=0, strictness="loose"
                )
            )
            self.assertEqual(len(loose), 3)

            # Normal + min width 8% matches portrait and group (excludes crowd).
            normal = repo.query_matching_pictures(
                FaceFilterCriteria(
                    min_face_width_pct=8, max_faces=0, strictness="normal"
                )
            )
            self.assertEqual({p.path.stem for p in normal}, {"portrait", "group"})

            # Strict + min width 15% + max 1 face matches portrait only.
            strict = repo.query_matching_pictures(
                FaceFilterCriteria(
                    min_face_width_pct=15, max_faces=1, strictness="strict"
                )
            )
            self.assertEqual([p.path.stem for p in strict], ["portrait"])

            # Album filter restricts results strictly to pictures in that album.
            from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository

            album_repo = SqliteAlbumRepository(db_path)
            fav_album = album_repo.create_album("Favorites")
            album_repo.add_pictures_to_album(fav_album.album_id, [group_id])
            in_album = repo.query_matching_pictures(
                FaceFilterCriteria(
                    min_face_width_pct=4,
                    max_faces=0,
                    strictness="loose",
                    album_id=fav_album.album_id,
                )
            )
            self.assertEqual([p.path.stem for p in in_album], ["group"])

            # Deleting picture cascades face rows and scan marker.
            catalog.delete_pictures([portrait_id])
            self.assertEqual(repo.count_scanned_pictures(), 2)

    def test_face_service_incremental_cache_cloud_skip_and_cancel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            _write_jpeg(photos / "a.jpg", day=1)
            _write_jpeg(photos / "b.jpg", day=2)
            _write_jpeg(photos / "cloud.jpg", day=3)

            db_path = root / "data" / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            pics = catalog.query_pictures()
            detector = _FakeDetector(
                {
                    "a": (DetectedFace(0.92, 0.20, 0.25, 0.05),),
                    "b": (),
                }
            )
            repo = SqliteFaceRepository(db_path)
            service = FaceLibraryService(repo, detector)

            def fake_cloud(path: Path) -> bool:
                return path.stem == "cloud"

            with patch(
                "fotoalbum.application.face_service.is_cloud_only_file",
                side_effect=fake_cloud,
            ):
                first = service.scan_pictures(pics, max_workers=1)
                self.assertEqual(first.scanned_count, 2)
                self.assertEqual(first.skipped_unavailable, 1)
                self.assertEqual(first.faces_found_pictures, 1)
                self.assertEqual(detector.calls, 2)

                # Second scan skips already-cached a & b, still skips cloud.
                second = service.scan_pictures(pics, max_workers=1)
                self.assertEqual(second.scanned_count, 0)
                self.assertEqual(second.skipped_cached, 2)
                self.assertEqual(second.skipped_unavailable, 1)

            cancel = threading.Event()
            cancel.set()
            cancelled = service.scan_pictures(pics, cancel_event=cancel, max_workers=1)
            self.assertTrue(cancelled.cancelled)

    def test_bundled_yunet_model_loads_and_detects_safely(self) -> None:
        model_path = default_face_model_path()
        self.assertTrue(model_path.is_file(), f"Missing ONNX model: {model_path}")
        self.assertGreater(model_path.stat().st_size, 100_000)
        detector = YuNetFaceDetector(model_path)
        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "blank.jpg"
            _write_jpeg(img_path)
            faces = detector.detect_faces_from_path(img_path)
            self.assertEqual(faces, ())
            self.assertEqual(
                detector.detect_faces_from_bytes(img_path.read_bytes()), ()
            )

            # Verify EXIF orientation (Orientation=6 -> 270 deg transpose) succeeds.
            rotated_path = Path(tmp) / "rotated.jpg"
            img = Image.new("RGB", (640, 480), (90, 140, 180))
            exif = img.getexif()
            exif[0x0112] = 6
            img.save(rotated_path, "JPEG", exif=exif)
            self.assertEqual(detector.detect_faces_from_path(rotated_path), ())

    def test_face_service_multicore_sliding_window_progress_and_commits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            count = 110
            for idx in range(count):
                _write_jpeg(photos / f"pic_{idx:03d}.jpg", day=1 + (idx % 28))

            db_path = root / "data" / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            pics = catalog.query_pictures()
            detector = _FakeDetector(
                {
                    f"pic_{idx:03d}": (
                        (DetectedFace(0.92, 0.20, 0.25, 0.05),) if idx % 2 == 0 else ()
                    )
                    for idx in range(count)
                }
            )
            repo = SqliteFaceRepository(db_path)
            service = FaceLibraryService(repo, detector)
            progress_events: list[tuple[int, int]] = []

            summary = service.scan_pictures(
                pics,
                progress_callback=lambda done, total: progress_events.append(
                    (done, total)
                ),
                max_workers=4,
            )
            self.assertEqual(summary.scanned_count, count)
            self.assertEqual(summary.faces_found_pictures, count // 2)
            self.assertEqual(summary.skipped_unavailable, 0)
            self.assertFalse(summary.cancelled)
            self.assertEqual(repo.count_scanned_pictures(), count)
            self.assertGreaterEqual(len(progress_events), 3)
            self.assertEqual(progress_events[-1], (count, count))
            completed_values = [done for done, _total in progress_events]
            self.assertEqual(completed_values, sorted(completed_values))


class PeopleTabWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication([])

    def test_people_tab_live_sliders_scan_save_album_and_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            photos = root / "photos"
            data_dir = root / "data"
            _write_jpeg(photos / "solo.jpg", day=1)
            _write_jpeg(photos / "duo.jpg", day=2)
            _write_jpeg(photos / "empty.jpg", day=3)

            catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
            PictureLibraryService(FileSystemPictureScanner(), catalog).sync_library(
                AppConfig(source_dirs=(photos,))
            )
            thumbs = SqliteThumbnailCache(data_dir / "thumbnails.sqlite3")
            thumbs.close()

            window = create_main_window(
                language="de",
                data_dir=data_dir,
                load_cached=True,
                check_references=False,
            )
            try:
                assert window.people_controller._service is not None
                assert window.album_coordinator is not None
                # Force deterministic path-based fake detection regardless of
                # background thumbnail pre-warming timing.
                window.people_controller._service._thumbnails = None
                window.people_controller._service._detector = _FakeDetector(
                    {
                        "solo": (DetectedFace(0.95, 0.25, 0.30, 0.075),),
                        "duo": (
                            DetectedFace(0.86, 0.12, 0.15, 0.018),
                            DetectedFace(0.84, 0.11, 0.14, 0.015),
                        ),
                        "empty": (),
                    }
                )
                window.tabs.setCurrentIndex(2)
                self.assertEqual(window.tabs.tabText(2), "Personen")
                self.assertEqual(window.people_tab.min_size_slider.value(), 5)
                self.assertEqual(window.people_tab.min_size_value_label.text(), "5 %")
                self.assertEqual(
                    window.people_tab.max_faces_slider.value(), MAX_FACES_SLIDER_ANY
                )
                self.assertEqual(window.people_tab.max_faces_value_label.text(), "Alle")
                self.assertFalse(window.people_tab.save_album_button.isEnabled())

                # Trigger background face scan.
                window.people_tab.scan_button.click()
                self.assertTrue(window.people_controller.wait_for_idle(5000))
                self.application.processEvents()

                self.assertEqual(window.people_tab.preview_panel._model.rowCount(), 2)
                self.assertTrue(window.people_tab.save_album_button.isEnabled())

                # Move min face size slider -> instant filtering to solo only.
                window.people_tab.min_size_slider.setValue(20)
                self.assertEqual(window.people_tab.preview_panel._model.rowCount(), 1)
                self.assertEqual(window.people_tab.min_size_value_label.text(), "20 %")

                # Reset size slider & limit max faces to 1 -> solo only.
                window.people_tab.min_size_slider.setValue(6)
                window.people_tab.max_faces_slider.setValue(1)
                self.assertEqual(window.people_tab.preview_panel._model.rowCount(), 1)

                # Reset max faces to Any -> both pictures return.
                window.people_tab.max_faces_slider.setValue(MAX_FACES_SLIDER_ANY)
                self.assertEqual(window.people_tab.preview_panel._model.rowCount(), 2)

                # Save filtered matches to a new album "Personen".
                with patch(
                    "fotoalbum.ui.people_album_save.QInputDialog.getText",
                    return_value=("Personen", True),
                ):
                    window.people_tab.save_album_button.click()
                albums = window.album_coordinator._service.list_albums()
                self.assertEqual([a.name for a in albums], ["Personen"])
                self.assertEqual(albums[0].picture_count, 2)

                # Filter People tab by existing albums.
                indexed = {
                    p.path.stem: p.picture_id
                    for p in window._controller.service.query_library().pictures
                    if p.picture_id is not None
                }
                vacation = window.album_coordinator._service.create_album("Urlaub")
                window.album_coordinator._service.set_album_picture_ids(
                    vacation.album_id, frozenset({indexed["solo"]})
                )
                family = window.album_coordinator._service.create_album("Familie")
                window.album_coordinator._service.set_album_picture_ids(
                    family.album_id, frozenset({indexed["duo"]})
                )
                window.people_controller.refresh()
                self.assertEqual(window.people_tab.album_filter_combo.count(), 4)
                self.assertFalse(window.people_tab.show_all_albums_button.isEnabled())

                vac_idx = window.people_tab.album_filter_combo.findData(
                    vacation.album_id
                )
                window.people_tab.album_filter_combo.setCurrentIndex(vac_idx)
                self.assertEqual(window.people_tab.preview_panel._model.rowCount(), 1)
                self.assertTrue(window.people_tab.show_all_albums_button.isEnabled())

                # Show-all button resets back to All pictures.
                window.people_tab.show_all_albums_button.click()
                self.assertIsNone(window.people_tab.selected_album_id())
                self.assertEqual(window.people_tab.preview_panel._model.rowCount(), 2)
                self.assertFalse(window.people_tab.show_all_albums_button.isEnabled())

                # Deleting selected album falls back safely to All pictures.
                window.people_tab.album_filter_combo.setCurrentIndex(vac_idx)
                window.album_coordinator._service.delete_album(vacation.album_id)
                window.people_controller.refresh()
                self.assertIsNone(window.people_tab.selected_album_id())
                self.assertEqual(window.people_tab.preview_panel._model.rowCount(), 2)

                # Live hint note and tooltips exist and translate cleanly.
                self.assertEqual(
                    window.people_tab.min_size_label.text(), "Mindest-Gesichtsgröße:"
                )
                self.assertIn("Album", window.people_tab.filter_hint_label.text())
                self.assertTrue(window.people_tab.album_filter_combo.toolTip())
                self.assertTrue(window.people_tab.min_size_slider.toolTip())
                self.assertTrue(window.people_tab.max_faces_slider.toolTip())
                self.assertTrue(window.people_tab.strictness_combo.toolTip())

                # Live language switch translates People tab cleanly.
                window.language_selector.setCurrentIndex(
                    window.language_selector.findData("en")
                )
                self.assertEqual(window.tabs.tabText(2), "People")
                self.assertEqual(window.people_tab.scan_button.text(), "Find people")
                self.assertEqual(
                    window.people_tab.album_filter_combo.itemText(0), "All pictures"
                )
                self.assertEqual(
                    window.people_tab.min_size_label.text(), "Min. face size:"
                )
                self.assertIn("crowds", window.people_tab.filter_hint_label.text())
            finally:
                window.close()


if __name__ == "__main__":
    unittest.main()
