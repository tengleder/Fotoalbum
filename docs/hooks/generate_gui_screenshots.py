"""Generate bilingual screenshots for all five tabs and the full-size view."""

from __future__ import annotations

import os
import tempfile
import time
from datetime import datetime
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from mkdocs.config import Config
from PIL import Image, ImageDraw
from PySide6.QtCore import QDate
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from fotoalbum.domain.face_models import DetectedFace
from fotoalbum.domain.protocols import ScannedFile
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_faces import SqliteFaceRepository
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.main_window import MainWindow
from main import create_main_window

_application: QApplication | None = None

_SAMPLES: tuple[tuple[str, tuple[int, int], tuple[int, int, int], datetime], ...] = (
    ("Sommer_2022.jpg", (800, 540), (72, 168, 224), datetime(2022, 7, 14, 15, 0)),
    ("Herbst_2022.jpg", (540, 800), (214, 130, 62), datetime(2022, 10, 8, 11, 30)),
    ("Fruehling_2023.jpg", (800, 600), (104, 184, 112), datetime(2023, 4, 22, 14, 0)),
    ("Urlaub_2023.jpg", (900, 520), (54, 138, 194), datetime(2023, 8, 5, 17, 15)),
    ("Garten_2024.jpg", (560, 800), (132, 176, 82), datetime(2024, 5, 19, 10, 45)),
    ("Geburtstag_2024.jpg", (800, 600), (216, 108, 132), datetime(2024, 9, 12, 18, 0)),
    ("Winter_2025.jpg", (800, 540), (124, 148, 196), datetime(2025, 1, 28, 9, 30)),
    ("Familie_2025.jpg", (600, 800), (168, 120, 196), datetime(2025, 6, 3, 16, 20)),
)


def _set_rendering_font(application: QApplication) -> None:
    families = QFontDatabase.families()
    if not families:
        for font_path in (
            Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        ):
            if font_path.is_file():
                font_id = QFontDatabase.addApplicationFont(str(font_path))
                families = QFontDatabase.applicationFontFamilies(font_id)
                if families:
                    break
    if not families:
        raise RuntimeError("No usable font is available for GUI screenshots.")
    family = "Segoe UI" if "Segoe UI" in families else families[0]
    application.setFont(QFont(family, 10))


def _create_sample_library(data_dir: Path, photos_dir: Path) -> None:
    photos_dir.mkdir(parents=True, exist_ok=True)
    catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
    thumbnails = SqliteThumbnailCache(data_dir / "thumbnails.sqlite3")
    try:
        scanned: list[ScannedFile] = []
        for name, size, color, taken_at in _SAMPLES:
            path = photos_dir / name
            image = Image.new("RGB", size, color)
            draw = ImageDraw.Draw(image)
            w, h = size
            draw.ellipse(
                (w // 6, h // 6, w * 5 // 6, h * 5 // 6),
                fill=(
                    min(255, color[0] + 45),
                    min(255, color[1] + 45),
                    min(255, color[2] + 45),
                ),
            )
            draw.rectangle((0, h * 3 // 4, w, h), fill=(45, 75, 55))
            image.save(path, format="JPEG", quality=88)
            ts = taken_at.timestamp()
            os.utime(path, (ts, ts))
            stat = path.stat()
            scanned.append(
                ScannedFile(
                    path=path, file_size_bytes=stat.st_size, mtime_ns=stat.st_mtime_ns
                )
            )
        catalog.save_folders((photos_dir,), recursive=True)
        catalog.sync_scanned_files(tuple(scanned))
        indexed = catalog.query_pictures()
        thumbnails.prewarm_thumbnails(indexed)
        albums = SqliteAlbumRepository(data_dir / "catalog.sqlite3")
        album = albums.create_album("Familienhighlights")
        albums.add_pictures_to_album(
            album.album_id,
            [p.picture_id for p in indexed[:3] if p.picture_id is not None],
        )
        favs = albums.create_album("Meine Favoriten")
        albums.add_pictures_to_album(
            favs.album_id,
            [p.picture_id for p in indexed[:2] if p.picture_id is not None],
        )
        faces_repo = SqliteFaceRepository(data_dir / "catalog.sqlite3")
        sample_faces: tuple[tuple[DetectedFace, ...], ...] = (
            (DetectedFace(0.95, 0.24, 0.30, 0.072),),
            (DetectedFace(0.91, 0.18, 0.22, 0.040),),
            (
                DetectedFace(0.88, 0.14, 0.17, 0.024),
                DetectedFace(0.85, 0.13, 0.16, 0.021),
            ),
            (
                DetectedFace(0.84, 0.09, 0.11, 0.010),
                DetectedFace(0.82, 0.08, 0.10, 0.008),
                DetectedFace(0.81, 0.09, 0.10, 0.009),
                DetectedFace(0.83, 0.10, 0.12, 0.012),
            ),
        )
        records: list[tuple[int, int, tuple[DetectedFace, ...]]] = []
        for idx, pic in enumerate(indexed):
            if pic.picture_id is None:
                continue
            detected = sample_faces[idx] if idx < len(sample_faces) else ()
            records.append((pic.picture_id, pic.mtime_ns, detected))
        faces_repo.save_scan_batch(records)
    finally:
        thumbnails.close()


def _show_neutral_paths(window: MainWindow) -> None:
    """Hide the temporary paths, which contain the Windows user name."""
    folder_list = window.folder_panel.folder_list
    for row in range(folder_list.count()):
        folder_list.item(row).setText(r"D:\Familienfotos")
    window.database_panel.path_edit.setText(r"D:\Fotoalbum-Daten")


def _pump(application: QApplication) -> None:
    for _ in range(8):
        application.processEvents()
        time.sleep(0.02)


def _capture(
    output_path: Path,
    application: QApplication,
    *,
    language: str,
    data_dir: Path,
    albums_tab: bool = False,
    people_tab: bool = False,
    slideshow_tab: bool = False,
    settings_tab: bool = False,
    filter_2023_2024: bool = False,
    open_viewer: bool = False,
) -> None:
    window = create_main_window(
        language=language,
        data_dir=data_dir,
        load_cached=True,
        check_references=False,
    )
    window.resize(1360, 760) if settings_tab else window.resize(1160, 740)
    if albums_tab:
        window.tabs.setCurrentIndex(1)
    elif people_tab:
        window.tabs.setCurrentIndex(2)
    elif slideshow_tab:
        window.tabs.setCurrentIndex(3)
    elif settings_tab:
        window.tabs.setCurrentIndex(4)
    if filter_2023_2024:
        window.date_filter_bar.from_edit.setDate(QDate(2023, 1, 1))
        window.date_filter_bar.to_edit.setDate(QDate(2024, 12, 31))
        window.date_filter_bar.enable_checkbox.setChecked(True)
    window.show()
    _pump(application)
    window._loader.wait_for_done(2000)
    _pump(application)
    if open_viewer:
        window.preview_panel.open_single_view(1)
        window.preview_panel.single_view._loader.wait_for_done(2000)
        _pump(application)
    _show_neutral_paths(window)
    try:
        if not window.grab().save(str(output_path)):
            raise OSError(f"Could not save GUI screenshot to {output_path}")
    finally:
        window.close()
        application.processEvents()


def on_pre_build(config: Config) -> None:
    """Regenerate all 12 bilingual GUI screenshots (6 DE + 6 EN)."""
    global _application
    instance = QApplication.instance()
    application = (
        instance
        if isinstance(instance, QApplication)
        else QApplication(["mkdocs-screenshots"])
    )
    application.setQuitOnLastWindowClosed(False)
    _set_rendering_font(application)
    _application = application

    image_dir = Path(config.docs_dir) / "images"
    image_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        data_dir = root / "data"
        _create_sample_library(data_dir, root / "Familienfotos")
        _capture(
            image_dir / "gui-main-de.png", application, language="de", data_dir=data_dir
        )
        _capture(
            image_dir / "gui-viewer-de.png",
            application,
            language="de",
            data_dir=data_dir,
            open_viewer=True,
        )
        _capture(
            image_dir / "gui-albums-de.png",
            application,
            language="de",
            data_dir=data_dir,
            albums_tab=True,
        )
        _capture(
            image_dir / "gui-people-de.png",
            application,
            language="de",
            data_dir=data_dir,
            people_tab=True,
        )
        _capture(
            image_dir / "gui-slideshow-de.png",
            application,
            language="de",
            data_dir=data_dir,
            slideshow_tab=True,
        )
        _capture(
            image_dir / "gui-settings-de.png",
            application,
            language="de",
            data_dir=data_dir,
            settings_tab=True,
        )
        _capture(
            image_dir / "gui-main-en.png",
            application,
            language="en",
            data_dir=data_dir,
            filter_2023_2024=True,
        )
        _capture(
            image_dir / "gui-viewer-en.png",
            application,
            language="en",
            data_dir=data_dir,
            open_viewer=True,
        )
        _capture(
            image_dir / "gui-albums-en.png",
            application,
            language="en",
            data_dir=data_dir,
            albums_tab=True,
        )
        _capture(
            image_dir / "gui-people-en.png",
            application,
            language="en",
            data_dir=data_dir,
            people_tab=True,
        )
        _capture(
            image_dir / "gui-slideshow-en.png",
            application,
            language="en",
            data_dir=data_dir,
            slideshow_tab=True,
        )
        _capture(
            image_dir / "gui-settings-en.png",
            application,
            language="en",
            data_dir=data_dir,
            settings_tab=True,
        )
