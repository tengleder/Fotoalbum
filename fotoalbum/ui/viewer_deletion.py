"""Helper managing opt-in permanent picture deletion in the Viewer tab."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from PySide6.QtWidgets import QProgressBar, QWidget

from fotoalbum.application.config import build_config
from fotoalbum.domain.models import DateRange, OrganizationSummary, PictureItem
from fotoalbum.domain.protocols import SettingsStore

from .controller import LibraryController
from .date_filter_bar import DateFilterBar
from .folder_bar import FolderSelectionPanel
from .i18n import Translator
from .preview_panel import PicturePreviewPanel
from .reference_check_dialog import confirm_clear_catalog
from .reference_checker import ReferenceCheckCoordinator
from .thumbnail_loader import AsyncThumbnailLoader
from .viewer_bar import ViewerSourceBar, confirm_delete_pictures


def reset_busy_status_key(
    *,
    controller: LibraryController,
    album_coordinator: object,
    is_backup_busy: bool,
    is_people_busy: bool,
) -> str | None:
    """Return localization key when a background task blocks DB reset."""
    from .album_coordinator import AlbumCoordinator

    if controller.is_busy:
        return "status.busy"
    ac = album_coordinator if isinstance(album_coordinator, AlbumCoordinator) else None
    if ac is not None and ac.is_busy:
        return (
            "status.albums_from_subfolders_busy"
            if ac.is_subfolder_busy
            else "status.export_busy"
        )
    if is_backup_busy:
        return "status.backup_busy"
    return "status.faces_busy" if is_people_busy else None


def start_window_sync(
    *,
    parent: QWidget,
    translator: Translator,
    folder_panel: FolderSelectionPanel,
    date_filter_bar: DateFilterBar,
    controller: LibraryController,
    ref_checker: ReferenceCheckCoordinator,
    album_coordinator: object,
    on_status: Callable[[str, dict[str, object]], None],
    on_error: Callable[[str], None],
    is_backup_busy: bool = False,
    is_people_busy: bool = False,
) -> None:
    """Validate folder/date inputs, confirm clearing if empty, and start sync."""
    from .album_coordinator import AlbumCoordinator

    ac = album_coordinator if isinstance(album_coordinator, AlbumCoordinator) else None
    if ac is not None and ac.is_busy:
        key = (
            "status.albums_from_subfolders_busy"
            if ac.is_subfolder_busy
            else "status.export_busy"
        )
        on_status(key, {})
        return
    if is_backup_busy:
        on_status("status.backup_busy", {})
        return
    if is_people_busy:
        on_status("status.faces_busy", {})
        return
    cfg = build_config(
        folder_panel.selected_folders(),
        recursive=folder_panel.recursive_checkbox.isChecked(),
    )
    try:
        date_range = date_filter_bar.current_range()
    except Exception:
        on_error("error.invalid_date_range")
        return
    allow_empty = False
    if not cfg.source_dirs and controller.service.has_catalog_data():
        if not confirm_clear_catalog(parent, translator):
            return
        allow_empty = True
    ref_checker.cancel_pending()
    controller.start_sync(cfg, date_range=date_range, allow_empty=allow_empty)


def apply_busy_state(
    progress_bar: QProgressBar,
    folder_panel: FolderSelectionPanel,
    translator: Translator,
    status_text: str,
) -> None:
    """Switch bottom and inline folder-card progress bars into scanning state."""
    fmt = translator.t("progress.scanning")
    progress_bar.setRange(0, 0)
    progress_bar.setFormat(fmt)
    folder_panel.set_progress(0, 0, status_text, fmt)


def apply_progress_update(
    progress_bar: QProgressBar,
    folder_panel: FolderSelectionPanel,
    translator: Translator,
    status_text: str,
    completed: int,
    total: int,
) -> None:
    """Update top/bottom and inline folder-card progress bars consistently."""
    t = translator.t
    if total <= 0:
        fmt = (
            t("progress.scanning_count", count=completed)
            if completed > 0
            else t("progress.scanning")
        )
        progress_bar.setRange(0, 0)
        progress_bar.setFormat(fmt)
        folder_panel.set_progress(0, 0, status_text, fmt)
        return
    pct = int((completed * 100) / total)
    fmt = t("progress.indexing", completed=completed, total=total, percent=pct)
    progress_bar.setRange(0, total)
    progress_bar.setValue(completed)
    progress_bar.setFormat(fmt)
    folder_panel.set_progress(completed, total, status_text, fmt)


def parse_filter_date_range(bounds: object) -> tuple[DateRange | None, bool]:
    """Parse date-filter signal payload into ``(range_or_none, is_valid)``."""
    if isinstance(bounds, tuple) and len(bounds) == 2:
        start, end = bounds
        if isinstance(start, date) and isinstance(end, date):
            if start > end:
                return (None, False)
            return (DateRange(start=start, end=end), True)
    return (None, True)


def apply_viewer_date_filter(
    bounds: object,
    *,
    album_coordinator: object,
    controller: LibraryController,
    on_apply: Callable[[OrganizationSummary], None],
    on_status: Callable[[str, dict[str, object]], None],
    on_error: Callable[[str], None],
) -> None:
    """Apply a date-range filter to either the whole catalog or viewed album."""
    from .album_coordinator import AlbumCoordinator

    ac = album_coordinator if isinstance(album_coordinator, AlbumCoordinator) else None
    if ac is None or ac.viewer_album_id is None:
        controller.apply_date_filter(bounds)  # type: ignore[arg-type]
        return
    date_range, valid = parse_filter_date_range(bounds)
    if not valid:
        on_error("error.invalid_date_range")
        return
    summary = ac.query_viewer_summary(date_range)
    on_apply(summary)
    key = "status.filtered" if date_range is not None else "status.found"
    on_status(key, {"count": summary.picture_count})


class ViewerDeletionController:
    """Coordinate opt-in multi-select and single-view permanent deletion."""

    def __init__(
        self,
        *,
        parent: QWidget,
        controller: LibraryController,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        viewer_bar: ViewerSourceBar,
        preview_panel: PicturePreviewPanel,
        settings_store: SettingsStore | None,
        initial_allowed: bool,
        get_current_summary: Callable[[], OrganizationSummary],
        on_after_delete: Callable[[], None],
        on_status: Callable[[str, dict[str, object]], None],
    ) -> None:
        """Bind Viewer delete state, bars, and persistence handles."""
        self._parent = parent
        self._controller = controller
        self._loader = loader
        self._translator = translator
        self._viewer_bar = viewer_bar
        self._preview_panel = preview_panel
        self._settings_store = settings_store
        self._allowed = initial_allowed
        self._active = False
        self._marked_ids: set[int] = set()
        self._get_current_summary = get_current_summary
        self._on_after_delete = on_after_delete
        self._on_status = on_status

    def set_settings_store(self, settings_store: SettingsStore | None) -> None:
        """Swap the persisted settings store after a database folder switch."""
        self._settings_store = settings_store

    def set_allowed(self, allowed: bool) -> None:
        """Persist and apply the Settings opt-in deletion flag."""
        self._allowed = allowed
        if self._settings_store is not None:
            self._settings_store.save_allow_picture_deletion(allowed)
        self._viewer_bar.set_delete_allowed(allowed)
        self._preview_panel.set_single_delete_enabled(allowed)
        if not allowed:
            self.set_mode(False)

    def set_mode(self, active: bool) -> None:
        """Enable or disable red-cross multi-select deletion mode in Viewer."""
        effective = active and self._allowed
        self._active = effective
        self._marked_ids.clear()
        self._viewer_bar.set_delete_mode(effective)
        self._viewer_bar.set_marked_count(0)
        self._preview_panel.set_delete_selection_mode(effective, frozenset())

    def handle_picture_click(self, picture: object) -> None:
        """Toggle ``picture`` in the red-cross deletion selection when active."""
        if not self._active or not isinstance(picture, PictureItem):
            return
        if picture.picture_id is None:
            return
        if picture.picture_id in self._marked_ids:
            self._marked_ids.discard(picture.picture_id)
        else:
            self._marked_ids.add(picture.picture_id)
        self._preview_panel.set_delete_selection_mode(True, frozenset(self._marked_ids))
        self._viewer_bar.set_marked_count(len(self._marked_ids))

    def delete_marked(self) -> None:
        """Prompt and permanently delete all marked pictures in the Viewer."""
        summary = self._get_current_summary()
        items = tuple(
            pic for pic in summary.pictures if pic.picture_id in self._marked_ids
        )
        self.confirm_and_delete(items)

    def confirm_and_delete(self, pictures: object) -> None:
        """Confirm (no undo) and delete files, DB rows, album links, and thumbs."""
        if not self._allowed or not isinstance(pictures, (tuple, list)):
            return
        items = tuple(pic for pic in pictures if isinstance(pic, PictureItem))
        if not items or not confirm_delete_pictures(
            self._parent, self._translator, items
        ):
            return
        was_single = self._preview_panel.is_single_view
        prev_index = self._preview_panel.single_view.current_index
        self._preview_panel.single_view.clear_cache()
        self._loader.evict_pictures(items)
        result = self._controller.service.delete_pictures(items)
        self.set_mode(False)
        self._on_after_delete()
        if was_single:
            remaining = self._preview_panel._model.rowCount()
            if remaining > 0:
                target = max(0, min(prev_index, remaining - 1))
                self._preview_panel.open_single_view(target)
        if result.failed_paths:
            self._on_status(
                "status.pictures_delete_partial",
                {"deleted": result.deleted_count, "failed": len(result.failed_paths)},
            )
            return
        self._on_status("status.pictures_deleted", {"count": result.deleted_count})
