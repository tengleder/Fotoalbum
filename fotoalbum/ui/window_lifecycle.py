"""Lifecycle helpers for attaching feature controllers and shutting down MainWindow."""

from __future__ import annotations

from typing import Any

from .backup_controller import BackupRestoreController, create_backup_controller
from .favorites_controller import FavoritesController, create_favorites_controller
from .metadata_controller import MetadataController, create_metadata_controller
from .people_controller import PeopleController, create_people_controller
from .slideshow_controller import SlideshowController, create_slideshow_controller


def attach_feature_controllers(
    window: object,
    *,
    backup_service: object,
    catalog_installer: object,
    album_service: object,
    face_service: object,
    metadata_service: object,
) -> tuple[
    BackupRestoreController,
    PeopleController,
    SlideshowController,
    FavoritesController,
    MetadataController,
]:
    """Instantiate and return backup, people, slideshow, favorites, and metadata."""
    win: Any = window
    backup = create_backup_controller(
        win,
        backup_service,  # type: ignore[arg-type]
        catalog_installer,  # type: ignore[arg-type]
    )
    people = create_people_controller(
        win,
        face_service,  # type: ignore[arg-type]
    )
    slideshow = create_slideshow_controller(
        win,
        album_service,  # type: ignore[arg-type]
    )
    favorites = create_favorites_controller(
        win,
        album_service,  # type: ignore[arg-type]
    )
    metadata = create_metadata_controller(
        win,
        metadata_service,  # type: ignore[arg-type]
        album_service,  # type: ignore[arg-type]
    )
    return backup, people, slideshow, favorites, metadata


def shutdown_main_window(window: object, event: object) -> None:
    """Hide ``window``, cancel workers with bounded waits, and accept the event."""
    w: Any = window
    ev: Any = event
    w.hide()
    if w._controller.is_busy:
        w._controller.cancel_sync()
        w._controller.wait_for_idle(2000)
    if w.album_coordinator is not None:
        w.album_coordinator.shutdown(2000)
    w.backup_controller.shutdown(2000)
    w.people_controller.shutdown(2000)
    w._ref_checker.cancel_pending()
    w._ref_checker.wait_for_idle(1000)
    w.album_tab.shutdown()
    w.people_tab.shutdown()
    w.slideshow_tab.shutdown()
    w.preview_panel.shutdown()
    w._loader.shutdown(2000)
    ev.accept()
