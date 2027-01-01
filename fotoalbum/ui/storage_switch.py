"""Helpers for cleanly swapping active SQLite storage backends in the UI."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QWidget

from fotoalbum.domain.models import OrganizationSummary
from fotoalbum.domain.protocols import StorageBackend, StorageBackendFactory

from .controller import LibraryController
from .danger_zone_panel import confirm_reset_databases
from .database_folder_bar import DatabaseFolderPanel
from .date_filter_bar import DateFilterBar
from .folder_bar import FolderSelectionPanel
from .i18n import Translator
from .thumbnail_loader import AsyncThumbnailLoader
from .viewer_deletion import reset_busy_status_key

if TYPE_CHECKING:
    from .album_coordinator import AlbumCoordinator
    from .album_viewer_tab import AlbumViewerTab
    from .preview_panel import PicturePreviewPanel
    from .reference_checker import ReferenceCheckCoordinator


@dataclass(frozen=True, slots=True)
class StorageSwitchOutcome:
    """Result returned after attempting to switch the active database folder."""

    backend: StorageBackend | None = None
    summary: OrganizationSummary | None = None
    status_key: str | None = None
    status_params: dict[str, object] = field(default_factory=dict)
    error_key: str | None = None
    new_dir: Path | None = None
    allow_deletion: bool = False


def apply_storage_backend(
    backend: StorageBackend,
    *,
    font_point_size: int,
    language: str,
    date_filter_bar: DateFilterBar,
    loader: AsyncThumbnailLoader,
    controller: LibraryController,
    folder_panel: FolderSelectionPanel,
    database_panel: DatabaseFolderPanel,
    album_coordinator: AlbumCoordinator | None = None,
) -> tuple[OrganizationSummary, str, dict[str, object]]:
    """Bind ``backend`` to UI components and return summary plus status key."""
    if backend.settings_store.load_font_size() is None:
        backend.settings_store.save_font_size(font_point_size)
    if backend.settings_store.load_language() is None:
        backend.settings_store.save_language(language)

    date_filter_bar.blockSignals(True)
    date_filter_bar.enable_checkbox.setChecked(False)
    date_filter_bar.blockSignals(False)

    loader.replace_provider(backend.thumbnails)
    summary = controller.replace_catalog(backend.catalog)
    folder_panel.set_folders(controller.load_initial_folders())
    folder_panel.recursive_checkbox.setChecked(controller.load_recursive())
    database_panel.set_data_dir(backend.data_dir)
    if album_coordinator is not None:
        album_coordinator.replace_backend(backend.albums)

    if summary.picture_count > 0:
        return (
            summary,
            "status.database_changed_found",
            {"count": summary.picture_count},
        )
    return (
        summary,
        "status.database_changed",
        {"path": str(backend.data_dir)},
    )


def switch_storage_folder(
    target_dir: object,
    *,
    current_dir: Path,
    storage_switcher: StorageBackendFactory | None,
    font_point_size: int,
    language: str,
    date_filter_bar: DateFilterBar,
    loader: AsyncThumbnailLoader,
    controller: LibraryController,
    folder_panel: FolderSelectionPanel,
    database_panel: DatabaseFolderPanel,
    album_coordinator: AlbumCoordinator | None = None,
    is_backup_busy: bool = False,
    is_people_busy: bool = False,
) -> StorageSwitchOutcome | None:
    """Validate, open, and apply a new database directory with safe rollback."""
    if not isinstance(target_dir, Path) or controller.is_busy:
        return None
    if album_coordinator is not None and album_coordinator.is_busy:
        return None
    if is_backup_busy or is_people_busy:
        return None
    if target_dir.resolve() == current_dir.resolve():
        return None
    if storage_switcher is None:
        database_panel.set_data_dir(target_dir)
        return StorageSwitchOutcome(new_dir=target_dir)
    try:
        backend = storage_switcher(target_dir)
    except OSError:
        database_panel.set_data_dir(current_dir)
        return StorageSwitchOutcome(error_key="error.database_folder_unwritable")

    summary, status_key, status_params = apply_storage_backend(
        backend,
        font_point_size=font_point_size,
        language=language,
        date_filter_bar=date_filter_bar,
        loader=loader,
        controller=controller,
        folder_panel=folder_panel,
        database_panel=database_panel,
        album_coordinator=album_coordinator,
    )
    return StorageSwitchOutcome(
        backend=backend,
        summary=summary,
        status_key=status_key,
        status_params=status_params,
        new_dir=backend.data_dir,
        allow_deletion=backend.settings_store.load_allow_picture_deletion(),
    )


def reset_storage_databases(
    *,
    parent: QWidget,
    translator: Translator,
    current_dir: Path,
    storage_resetter: StorageBackendFactory | None,
    storage_switcher: StorageBackendFactory | None,
    font_point_size: int,
    language: str,
    date_filter_bar: DateFilterBar,
    loader: AsyncThumbnailLoader,
    controller: LibraryController,
    ref_checker: ReferenceCheckCoordinator,
    folder_panel: FolderSelectionPanel,
    database_panel: DatabaseFolderPanel,
    preview_panel: PicturePreviewPanel,
    album_tab: AlbumViewerTab,
    album_coordinator: AlbumCoordinator | None,
    on_status: Callable[[str, dict[str, object]], None],
    is_backup_busy: bool = False,
    is_people_busy: bool = False,
) -> StorageSwitchOutcome | None:
    """Confirm twice, wipe SQLite DB files, clear caches, and rebind empty DB."""
    busy_key = reset_busy_status_key(
        controller=controller,
        album_coordinator=album_coordinator,
        is_backup_busy=is_backup_busy,
        is_people_busy=is_people_busy,
    )
    if busy_key is not None:
        on_status(busy_key, {})
        return None
    if storage_resetter is None or not confirm_reset_databases(parent, translator):
        return None
    ref_checker.cancel_pending()
    ref_checker.wait_for_idle(2000)
    loader.release_provider()
    try:
        backend = storage_resetter(current_dir)
    except OSError:
        if storage_switcher is not None:
            try:
                reopened = storage_switcher(current_dir)
                loader.replace_provider(reopened.thumbnails)
            except OSError:
                pass
        return StorageSwitchOutcome(error_key="error.database_reset_failed")

    preview_panel.clear_image_cache()
    album_tab.clear_image_cache()
    backend.settings_store.save_default_pictures_seeded(True)
    summary, _key, _params = apply_storage_backend(
        backend,
        font_point_size=font_point_size,
        language=language,
        date_filter_bar=date_filter_bar,
        loader=loader,
        controller=controller,
        folder_panel=folder_panel,
        database_panel=database_panel,
        album_coordinator=album_coordinator,
    )
    folder_panel.set_folders(())
    return StorageSwitchOutcome(
        backend=backend,
        summary=summary,
        status_key="status.database_reset",
        new_dir=backend.data_dir,
        allow_deletion=False,
    )


def switch_window_storage(window: object, target_dir: object) -> None:
    """Switch the active database directory for :class:`MainWindow`."""
    from typing import Any

    w: Any = window
    outcome = switch_storage_folder(
        target_dir,
        current_dir=w._data_dir,
        storage_switcher=w._storage_switcher,
        font_point_size=w._font_point_size,
        language=w._translator.language,
        date_filter_bar=w.date_filter_bar,
        loader=w._loader,
        controller=w._controller,
        folder_panel=w.folder_panel,
        database_panel=w.database_panel,
        album_coordinator=w.album_coordinator,
        is_backup_busy=w.backup_controller.is_busy,
        is_people_busy=w.people_controller.is_busy,
    )
    apply_storage_switch_to_window(w, outcome)


def reset_window_databases(window: object) -> None:
    """Confirm twice, wipe all databases & caches, and update :class:`MainWindow`."""
    from typing import Any

    w: Any = window
    outcome = reset_storage_databases(
        parent=w,
        translator=w._translator,
        current_dir=w._data_dir,
        storage_resetter=w._storage_resetter,
        storage_switcher=w._storage_switcher,
        font_point_size=w._font_point_size,
        language=w._translator.language,
        date_filter_bar=w.date_filter_bar,
        loader=w._loader,
        controller=w._controller,
        ref_checker=w._ref_checker,
        folder_panel=w.folder_panel,
        database_panel=w.database_panel,
        preview_panel=w.preview_panel,
        album_tab=w.album_tab,
        album_coordinator=w.album_coordinator,
        on_status=w._set_status,
        is_backup_busy=w.backup_controller.is_busy,
        is_people_busy=w.people_controller.is_busy,
    )
    apply_storage_switch_to_window(w, outcome)


def apply_storage_switch_to_window(
    window: object,
    outcome: StorageSwitchOutcome | None,
) -> None:
    """Apply a :class:`StorageSwitchOutcome` to :class:`MainWindow` state."""
    from typing import Any

    if outcome is None:
        return
    win: Any = window
    if outcome.error_key is not None:
        win._show_error(outcome.error_key)
        return
    win._data_dir = outcome.new_dir or win._data_dir
    if outcome.backend is None:
        return
    win._ref_checker.cancel_pending()
    win._ref_checker.reset_dismissed()
    win.warning_banner.setVisible(False)
    win._settings_store = outcome.backend.settings_store
    win._deletion.set_settings_store(outcome.backend.settings_store)
    win.settings_tab.set_allow_deletion(outcome.allow_deletion)
    win._deletion.set_allowed(outcome.allow_deletion)
    b = outcome.backend
    win.people_controller.replace_backend(b.faces, b.thumbnails)
    win.slideshow_controller.refresh()
    win.favorites_controller.sync_favorites()
    win.metadata_controller.replace_backend(b.metadata)
    if outcome.status_key is not None:
        win._set_status(outcome.status_key, outcome.status_params)
    if outcome.summary is not None and outcome.summary.picture_count > 0:
        win.check_references_async()
