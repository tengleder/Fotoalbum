"""Helpers for cleanly swapping active SQLite storage backends in the UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from fotoalbum.domain.models import OrganizationSummary
from fotoalbum.domain.protocols import StorageBackend, StorageBackendFactory

from .controller import LibraryController
from .database_folder_bar import DatabaseFolderPanel
from .date_filter_bar import DateFilterBar
from .folder_bar import FolderSelectionPanel
from .thumbnail_loader import AsyncThumbnailLoader

if TYPE_CHECKING:
    from .album_coordinator import AlbumCoordinator


@dataclass(frozen=True, slots=True)
class StorageSwitchOutcome:
    """Result returned after attempting to switch the active database folder."""

    backend: StorageBackend | None = None
    summary: OrganizationSummary | None = None
    status_key: str | None = None
    status_params: dict[str, object] = field(default_factory=dict)
    error_key: str | None = None
    new_dir: Path | None = None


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
    database_panel.set_data_dir(backend.data_dir)
    if album_coordinator is not None:
        album_coordinator.replace_backend(backend.albums, backend.settings_store)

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
) -> StorageSwitchOutcome | None:
    """Validate, open, and apply a new database directory with safe rollback."""
    if not isinstance(target_dir, Path) or controller.is_busy:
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
    )
