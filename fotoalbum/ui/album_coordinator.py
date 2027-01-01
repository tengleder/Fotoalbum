"""UI coordinator connecting ViewerSourceBar and AlbumViewerTab editing."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QProgressBar, QPushButton, QWidget

from fotoalbum.application.album_service import AlbumService
from fotoalbum.domain.errors import FotoalbumError
from fotoalbum.domain.models import Album, DateRange, OrganizationSummary, PictureItem
from fotoalbum.domain.protocols import AlbumRepository

from . import album_add_dialog as dlg
from .album_viewer_layout import connect_album_signals
from .album_viewer_tab import AlbumViewerTab
from .controller import LibraryController
from .i18n import Translator
from .subfolder_album_controller import create_album_workers
from .thumbnail_loader import AsyncThumbnailLoader
from .viewer_bar import ViewerSourceBar


class AlbumCoordinator(QObject):
    """Manage Album tab CRUD, staged Cancel/Apply picker, and Viewer source."""

    def __init__(
        self,
        *,
        parent_widget: QWidget,
        album_service: AlbumService,
        controller: LibraryController,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        viewer_bar: ViewerSourceBar,
        album_tab: AlbumViewerTab,
        get_font_size: Callable[[], int],
        on_status: Callable[[str, dict[str, object]], None],
        on_error: Callable[[str], None],
        on_viewer_source_changed: Callable[[], None],
        progress_bar: QProgressBar | None = None,
        cancel_button: QPushButton | None = None,
    ) -> None:
        """Initialize the coordinator and connect Viewer + Albums signals."""
        super().__init__(parent_widget)
        self._parent_widget, self._service = parent_widget, album_service
        self._controller, self._loader = controller, loader
        self._translator, self._viewer_bar = translator, viewer_bar
        self._album_tab, self._get_font_size = album_tab, get_font_size
        self._on_status, self._on_error = on_status, on_error
        self._on_viewer_source_changed = on_viewer_source_changed
        self._viewer_album_id: int | None = None
        self._selected_album_id: int | None = None
        self._last_removed: tuple[int, tuple[PictureItem, ...]] | None = None
        self._exporter, self._subfolder_gen = create_album_workers(
            parent_widget=parent_widget, album_service=album_service,
            controller=controller, loader=loader, translator=translator,
            album_tab=album_tab, get_font_size=get_font_size,
            on_status=on_status, on_error=on_error,
            on_subfolders_completed=self._on_subfolders_completed,
            progress_bar=progress_bar, cancel_button=cancel_button,
        )  # fmt: skip
        connect_album_signals(self, viewer_bar, album_tab)
        self.refresh()

    @property
    def is_export_busy(self) -> bool:
        """Return ``True`` while an album export is running in background."""
        return self._exporter.is_busy

    @property
    def is_subfolder_busy(self) -> bool:
        """Return ``True`` while creating albums from subfolders."""
        return self._subfolder_gen.is_busy

    @property
    def is_busy(self) -> bool:
        """Return ``True`` while any background album operation is active."""
        return self._exporter.is_busy or self._subfolder_gen.is_busy

    @property
    def viewer_album_id(self) -> int | None:
        """Return the album ID currently viewed in Tab 0, or ``None`` (All)."""
        return self._viewer_album_id

    def _choose_selected_id(self, albums: tuple[Album, ...]) -> int | None:
        valid = {album.album_id for album in albums}
        if self._viewer_album_id not in valid:
            self._viewer_album_id = None
        sel = self._selected_album_id
        return sel if sel in valid else (albums[0].album_id if albums else None)

    def _clear_undo(self) -> None:
        self._last_removed = None
        self._album_tab.set_undo_available(False)

    def replace_backend(self, repository: AlbumRepository) -> None:
        """Swap album repository after switching the SQLite database folder."""
        self._service.set_repository(repository)
        self._viewer_album_id, self._selected_album_id = None, None
        self._clear_undo()
        self.refresh()

    def refresh(self) -> None:
        """Reload album counts in ViewerSourceBar and AlbumViewerTab."""
        albums = self._service.list_albums()
        prev_viewer_id = self._viewer_album_id
        self._selected_album_id = self._choose_selected_id(albums)
        self._viewer_bar.set_albums(albums, self._viewer_album_id)
        self._album_tab.set_albums(albums, self._selected_album_id)
        sel_id = self._selected_album_id
        selected = next((a for a in albums if a.album_id == sel_id), None)
        pics = self._service.get_album_pictures(selected.album_id) if selected else ()
        self._album_tab.set_album_pictures(selected, pics)
        if prev_viewer_id != self._viewer_album_id:
            self._on_viewer_source_changed()

    def query_viewer_summary(
        self, date_range: DateRange | None = None
    ) -> OrganizationSummary:
        """Query either all catalog pictures or the selected Viewer album."""
        if self._viewer_album_id is None:
            return self._controller.service.query_library(date_range=date_range)
        return self._service.query_album_summary(self._viewer_album_id, date_range)

    def set_viewer_album(self, album_id: object) -> None:
        """Switch the Bildbetrachter source between All pictures and an album."""
        target = album_id if isinstance(album_id, int) else None
        self._viewer_album_id = target
        self._on_viewer_source_changed()
        if target is None:
            total = self._controller.service.query_library().picture_count
            self._on_status("status.viewer_all_pictures", {"count": total})
        elif (album := self._find_album(target)) is not None:
            self._on_status(
                "status.viewer_album_selected",
                {"name": album.name, "count": album.picture_count},
            )

    def create_album(self) -> Album | None:
        """Prompt for an album name and create it inside the Albums tab."""
        name = dlg.prompt_new_album_name(self._parent_widget, self._translator)
        if name is None:
            return None
        try:
            album = self._service.create_album(name)
        except FotoalbumError as error:
            self._on_error(dlg.album_error_key(error))
            return None
        self._selected_album_id = album.album_id
        self.refresh()
        self._on_status("status.album_created", {"name": album.name})
        return album

    def generate_albums_from_subfolders(self) -> bool:
        """Create or update albums named after picture subfolders."""
        return self._subfolder_gen.start()

    def _on_subfolders_completed(self) -> None:
        self.refresh()
        if self._viewer_album_id is not None:
            self._on_viewer_source_changed()

    def _find_album(self, album_id: int | None) -> Album | None:
        if album_id is None:
            return None
        albums = self._service.list_albums()
        return next((a for a in albums if a.album_id == album_id), None)

    def _require_album(self, album_id: int) -> Album | None:
        if (album := self._find_album(album_id)) is None:
            self._on_error("error.album_not_found")
        return album

    def _refresh_status(
        self, album_id: int, key: str, extra: dict[str, object]
    ) -> None:
        self.refresh()
        if self._viewer_album_id == album_id:
            self._on_viewer_source_changed()
        if (album := self._find_album(album_id)) is not None:
            self._on_status(key, {**extra, "album": album.name})

    def rename_album(self, album_id: int) -> None:
        """Prompt for a new name and rename ``album_id``."""
        if (album := self._require_album(album_id)) is None:
            return
        name = dlg.prompt_rename_album(
            self._parent_widget, self._translator, album.name
        )
        if name is None:
            return
        try:
            updated = self._service.rename_album(album_id, name)
        except FotoalbumError as error:
            self._on_error(dlg.album_error_key(error))
            return
        self.refresh()
        self._on_status("status.album_renamed", {"name": updated.name})

    def export_album(self, album_id: int) -> None:
        """Prompt for a destination folder and copy album pictures to disk."""
        if (album := self._require_album(album_id)) is None:
            return
        self._exporter.start_export(album, self._service.get_album_pictures(album_id))

    def cancel_export(self) -> bool:
        """Request cooperative cancellation of an active album export."""
        return self._exporter.cancel_export()

    def cancel_active_operation(self) -> bool:
        """Cancel whichever background album operation is currently active."""
        if self._exporter.is_busy:
            return self._exporter.cancel_export()
        return self._subfolder_gen.cancel() if self._subfolder_gen.is_busy else False

    def wait_for_export_idle(self, timeout_ms: int = 2000) -> bool:
        """Wait for any running album export thread to stop."""
        return self._exporter.wait_for_idle(timeout_ms)

    def wait_for_subfolders_idle(self, timeout_ms: int = 2000) -> bool:
        """Wait for any running subfolder album worker to stop."""
        return self._subfolder_gen.wait_for_idle(timeout_ms)

    def shutdown(self, timeout_ms: int = 2000) -> None:
        """Stop active album background workers cleanly during window close."""
        self._exporter.shutdown(timeout_ms)
        self._subfolder_gen.shutdown(timeout_ms)

    def delete_album(self, album_id: int) -> None:
        """Confirm and delete an album without deleting original image files."""
        if (album := self._require_album(album_id)) is None:
            return
        p, tr = self._parent_widget, self._translator
        if not dlg.confirm_delete_album(p, tr, album.name):
            return
        self._service.delete_album(album_id)
        if self._selected_album_id == album_id:
            self._selected_album_id = None
        if self._last_removed and self._last_removed[0] == album_id:
            self._clear_undo()
        self.refresh()
        self._on_status("status.album_deleted", {"name": album.name})

    def open_add_pictures_dialog(self, album_id: int) -> None:
        """Open the staged Cancel/Apply picker reusing Viewer navigation."""
        if (album := self._require_album(album_id)) is None:
            return
        selected_ids = dlg.run_add_pictures_dialog(
            album_name=album.name,
            query_pictures=self._controller.service.query_library,
            member_ids=self._service.get_album_picture_ids(album_id),
            loader=self._loader, translator=self._translator,
            font_point_size=self._get_font_size(), parent=self._parent_widget,
        )  # fmt: skip
        if selected_ids is None:
            return
        self._service.set_album_picture_ids(album_id, selected_ids)
        self.refresh()
        if self._viewer_album_id == album_id:
            self._on_viewer_source_changed()
        data: dict[str, object] = {"name": album.name, "count": len(selected_ids)}
        self._on_status("status.album_updated", data)

    def remove_pictures_from_album(self, album_id: int, pictures: object) -> None:
        """Bulk-remove marked picture references and enable single-step Undo."""
        if not isinstance(pictures, (tuple, list)):
            return
        items = tuple(p for p in pictures if isinstance(p, PictureItem))
        removed = self._service.remove_pictures(album_id, items)
        if not removed:
            return
        self._last_removed = (album_id, removed)
        self._album_tab.set_undo_available(True)
        self._refresh_status(
            album_id, "status.album_pictures_removed", {"count": len(removed)}
        )

    def undo_last_removal(self) -> None:
        """Restore the most recently removed batch of album picture references."""
        if self._last_removed is None:
            return
        album_id, removed = self._last_removed
        self._clear_undo()
        if self._require_album(album_id) is None:
            return
        restored = self._service.add_pictures(album_id, removed)
        self._selected_album_id = album_id
        self._refresh_status(
            album_id, "status.album_undo_restored", {"count": restored}
        )

    def _on_tab_album_selected(self, album_id: object) -> None:
        self._selected_album_id = album_id if isinstance(album_id, int) else None
        album = self._find_album(self._selected_album_id)
        pics = self._service.get_album_pictures(album.album_id) if album else ()
        self._album_tab.set_album_pictures(album, pics)
