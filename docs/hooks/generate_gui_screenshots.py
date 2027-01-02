"""Generate bilingual screenshots for all five tabs and the full-size view."""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from mkdocs.config import Config
from PySide6.QtCore import QDate
from PySide6.QtGui import QFont, QFontDatabase, QImage
from PySide6.QtWidgets import QApplication

from fotoalbum.application.face_service import FaceLibraryService
from fotoalbum.application.runtime_paths import default_face_model_path
from fotoalbum.domain.protocols import ScannedFile
from fotoalbum.infrastructure.face_detector import YuNetFaceDetector
from fotoalbum.infrastructure.sqlite_albums import SqliteAlbumRepository
from fotoalbum.infrastructure.sqlite_catalog import SqlitePictureCatalog
from fotoalbum.infrastructure.sqlite_faces import SqliteFaceRepository
from fotoalbum.infrastructure.thumbnail_cache import SqliteThumbnailCache
from fotoalbum.ui.main_window import MainWindow
from fotoalbum.ui.slideshow_canvas import CrossfadeCanvas
from fotoalbum.ui.slideshow_stage import format_slide_date
from main import create_main_window

_application: QApplication | None = None
DEMO_PICTURES_DIR: Path = (
    Path(__file__).resolve().parents[2] / "assets" / "demo_pictures"
)
_HIGHLIGHT_NAMES: frozenset[str] = frozenset(
    {
        "Oma_Opa_Enkel_2025.jpg",
        "Familie_im_Park_2024.jpg",
        "Sonnenblumen_2023.jpg",
        "Bergsee_2019.jpg",
    }
)
_FULL_SCREEN_NAME: str = "Bergsee_2019.jpg"
_FAVORITE_NAMES: frozenset[str] = frozenset(
    {
        "Oma_Opa_Enkel_2025.jpg",
        "Sonnenblumen_2023.jpg",
        "Bergsee_2019.jpg",
    }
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
        sources = sorted(DEMO_PICTURES_DIR.glob("*.jpg"))
        if not sources:
            raise FileNotFoundError(f"No demo pictures found in {DEMO_PICTURES_DIR}")
        scanned: list[ScannedFile] = []
        for source in sources:
            target = photos_dir / source.name
            shutil.copy2(source, target)
            stat = target.stat()
            scanned.append(
                ScannedFile(
                    path=target, file_size_bytes=stat.st_size, mtime_ns=stat.st_mtime_ns
                )
            )
        catalog.save_folders((photos_dir,), recursive=True)
        catalog.sync_scanned_files(tuple(scanned))
        indexed = catalog.query_pictures()
        thumbnails.prewarm_thumbnails(indexed)

        albums = SqliteAlbumRepository(data_dir / "catalog.sqlite3")
        highlights = albums.create_album("Familienhighlights")
        albums.add_pictures_to_album(
            highlights.album_id,
            [
                p.picture_id
                for p in indexed
                if p.picture_id is not None and p.file_name in _HIGHLIGHT_NAMES
            ],
        )
        favs = albums.create_album("Meine Favoriten")
        albums.add_pictures_to_album(
            favs.album_id,
            [
                p.picture_id
                for p in indexed
                if p.picture_id is not None and p.file_name in _FAVORITE_NAMES
            ],
        )

        faces_repo = SqliteFaceRepository(data_dir / "catalog.sqlite3")
        detector = YuNetFaceDetector(default_face_model_path())
        FaceLibraryService(faces_repo, detector, thumbnails).scan_pictures(indexed)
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
        window.slideshow_tab.show_date_checkbox.setChecked(True)
    elif settings_tab:
        window.tabs.setCurrentIndex(4)
    if filter_2023_2024:
        window.date_filter_bar.from_edit.setDate(QDate(2023, 1, 1))
        window.date_filter_bar.to_edit.setDate(QDate(2024, 12, 31))
        window.date_filter_bar.enable_checkbox.setChecked(True)
    window.show()
    _pump(application)
    window._loader.wait_for_done(2000)
    window.slideshow_tab._loader.wait_for_done(2000)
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


def _capture_full_screen(output_path: Path, *, language: str, data_dir: Path) -> None:
    """Draw one picture as in the full-screen slideshow with its date."""
    catalog = SqlitePictureCatalog(data_dir / "catalog.sqlite3")
    picture = next(
        p for p in catalog.query_pictures() if p.file_name == _FULL_SCREEN_NAME
    )
    canvas = CrossfadeCanvas()
    canvas.resize(1160, 652)
    canvas.set_full_screen(True)
    canvas.set_caption_visible(True)
    canvas.set_image(
        QImage(str(picture.path)),
        animate=False,
        caption=format_slide_date(picture, language),
    )
    if not canvas.grab().save(str(output_path)):
        raise OSError(f"Could not save GUI screenshot to {output_path}")
    canvas.deleteLater()


def on_pre_build(config: Config) -> None:
    """Regenerate all 14 bilingual GUI screenshots (7 DE + 7 EN)."""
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
        for code in ("de", "en"):
            _capture_full_screen(
                image_dir / f"gui-fullscreen-{code}.png",
                language=code,
                data_dir=data_dir,
            )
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
