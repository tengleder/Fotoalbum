"""Tests validating the bundled AI-generated demo pictures and their EXIF/faces."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from PIL import Image

from fotoalbum.application.face_service import FaceLibraryService
from fotoalbum.application.runtime_paths import default_face_model_path
from fotoalbum.domain.face_models import FaceFilterCriteria
from fotoalbum.domain.models import DateSource
from fotoalbum.domain.protocols import ScannedFile
from fotoalbum.infrastructure.exif_reader import read_embedded_date
from fotoalbum.infrastructure.face_detector import YuNetFaceDetector
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_faces import SqliteFaceRepository
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEMO_DIR = PROJECT_ROOT / "assets" / "demo_pictures"
MANIFEST_PATH = DEMO_DIR / "manifest.json"


class DemoPicturesTests(unittest.TestCase):
    def test_manifest_exif_dates_and_orientations(self) -> None:
        self.assertTrue(MANIFEST_PATH.is_file(), "Missing demo pictures manifest.json")
        entries = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(entries), 10)

        for entry in entries:
            path = DEMO_DIR / str(entry["file"])
            self.assertTrue(path.is_file(), f"Missing demo picture {path}")
            self.assertGreater(path.stat().st_size, 10_000)

            capture = read_embedded_date(path)
            assert capture is not None, f"No embedded date in {path.name}"
            self.assertEqual(capture.detail.source, DateSource.EXIF)
            expected_dt = datetime.fromisoformat(str(entry["taken_at"]))
            self.assertEqual(capture.taken_at, expected_dt)

            with Image.open(path) as img:
                width, height = img.size
            if entry["orientation"] == "portrait":
                self.assertGreater(height, width, path.name)
            else:
                self.assertGreater(width, height, path.name)

    def test_indexing_thumbnails_and_yunet_face_detection(self) -> None:
        entries = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        expected_people = {
            str(e["file"]) for e in entries if bool(e.get("people", False))
        }
        self.assertEqual(len(expected_people), 3)

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            db_path = data_dir / "catalog.sqlite3"
            catalog = SqlitePictureCatalog(db_path)
            thumbnails = SqliteThumbnailCache(data_dir / "thumbnails.sqlite3")
            try:
                scanned = tuple(
                    ScannedFile(
                        path=DEMO_DIR / str(e["file"]),
                        file_size_bytes=(DEMO_DIR / str(e["file"])).stat().st_size,
                        mtime_ns=(DEMO_DIR / str(e["file"])).stat().st_mtime_ns,
                    )
                    for e in entries
                )
                catalog.save_folders((DEMO_DIR,), recursive=False)
                catalog.sync_scanned_files(scanned)
                indexed = catalog.query_pictures()
                self.assertEqual(len(indexed), 10)
                thumbnails.prewarm_thumbnails(indexed)

                faces_repo = SqliteFaceRepository(db_path)
                detector = YuNetFaceDetector(default_face_model_path())
                summary = FaceLibraryService(
                    faces_repo, detector, thumbnails
                ).scan_pictures(indexed)
                self.assertEqual(summary.scanned_count, 10)

                matched = faces_repo.query_matching_pictures(
                    FaceFilterCriteria(min_face_width_pct=5, max_faces=0)
                )
                self.assertEqual({p.file_name for p in matched}, expected_people)

                party_faces = len(
                    detector.detect_faces_from_path(DEMO_DIR / "Gartenfest_2025.jpg")
                )
                gp_faces = len(
                    detector.detect_faces_from_path(DEMO_DIR / "Oma_Opa_Enkel_2025.jpg")
                )
                self.assertGreater(party_faces, gp_faces)
            finally:
                thumbnails.close()

    def test_pyinstaller_spec_excludes_demo_pictures(self) -> None:
        spec_text = (PROJECT_ROOT / "packaging" / "fotoalbum.spec").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("demo_pictures", spec_text)


if __name__ == "__main__":
    unittest.main()
