"""UI coordinator connecting ActiveAlbumBar, AlbumViewerTab, and preview grid."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QWidget

from fotoalbum.application.album_service import AlbumService
from fotoalbum.domain.errors import FotoalbumError
from fotoalbum.domain.models import Album, PictureItem, SubfolderAlbumResult
from fotoalbum.domain.protocols import AlbumRepository, SettingsStore

from .album_add_dialog import (
    album_error_key,
    confirm_delete_album,
    prompt_new_album_name,
    prompt_rename_album,
    run_add_pictures_dialog,
)
from .album_bar import ActiveAlbumBar
from .album_viewer_tab import AlbumViewerTab
from .controller import LibraryController
from .i18n import Translator
from .preview_panel import PicturePreviewPanel
from .thumbnail_loader import AsyncThumbnailLoader


class AlbumCoordinator(QObject):
    """Manage active default album, click-to-add toggling, and album CRUD."""

    def __init__(
        self,
        *,
        parent_widget: QWidget,
        album_service: AlbumService,
        controller: LibraryController,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        album_bar: ActiveAlbumBar,
        album_tab: AlbumViewerTab,
        preview_panel: PicturePreviewPanel,
        settings_store: SettingsStore | None,
        get_font_size: Callable[[], int],
        on_status: Callable[[str, dict[str, object]], None],
        on_error: Callable[[str], None],
        on_open_album_tab: Callable[[], None],
    ) -> None:
        """Initialize the coordinator and connect all album-related Qt signals."""
        super().__init__(parent_widget)
        self._parent_widget, self._service = parent_widget, album_service
        self._controller, self._loader = controller, loader
        self._translator, self._album_bar = translator, album_bar
        self._album_tab, self._preview_panel = album_tab, preview_panel
        self._settings_store, self._get_font_size = settings_store, get_font_size
        self._on_status, self._on_error = on_status, on_error
        self._on_open_album_tab = on_open_album_tab
        self._active_album_id: int | None = None
        self._selected_album_id: int | None = None

        self._connect_signals()
        self.load_from_backend()

    def _connect_signals(self) -> None:
        bar, tab = self._album_bar, self._album_tab
        bar.active_album_changed.connect(self.set_active_album)
        bar.create_album_requested.connect(self.create_album)
        bar.open_album_requested.connect(self._open_album_in_tab)
        self._preview_panel.picture_clicked.connect(self.handle_preview_click)
        tab.album_selected.connect(self._on_tab_album_selected)
        tab.create_album_requested.connect(self.create_album)
        tab.generate_from_folders_requested.connect(
            self.generate_albums_from_subfolders
        )
        tab.rename_album_requested.connect(self.rename_album)
        tab.delete_album_requested.connect(self.delete_album)
        tab.set_default_requested.connect(self.set_active_album)
        tab.add_pictures_requested.connect(self.open_add_pictures_dialog)
        tab.remove_picture_requested.connect(self.remove_picture_from_album)

    @property
    def active_album_id(self) -> int | None:
        """Return the currently active default album ID, or ``None``."""
        return self._active_album_id

    def _choose_selected_id(self, albums: tuple[Album, ...]) -> int | None:
        valid_ids = {album.album_id for album in albums}
        if self._active_album_id not in valid_ids:
            self._active_album_id = None
        if self._selected_album_id in valid_ids:
            return self._selected_album_id
        return self._active_album_id or (albums[0].album_id if albums else None)

    def load_from_backend(self) -> None:
        """Load albums and restore the persisted active default album."""
        saved = (
            self._settings_store.load_active_album_id()
            if self._settings_store is not None
            else None
        )
        albums = self._service.list_albums()
        self._active_album_id = saved
        self._selected_album_id = self._choose_selected_id(albums)
        if saved is not None and self._active_album_id is None:
            self._persist_active(None)
        self.refresh()

    def replace_backend(
        self, repository: AlbumRepository, settings_store: SettingsStore
    ) -> None:
        """Swap backend references after switching the SQLite database folder."""
        self._service.set_repository(repository)
        self._settings_store = settings_store
        self._selected_album_id = None
        self.load_from_backend()

    def refresh(self) -> None:
        """Reload album counts, active badge highlights, and viewer pictures."""
        albums = self._service.list_albums()
        self._selected_album_id = self._choose_selected_id(albums)
        self._album_bar.set_albums(albums, self._active_album_id)
        self._album_tab.set_albums(
            albums, self._active_album_id, self._selected_album_id
        )
        if self._active_album_id is not None:
            member_ids = self._service.get_album_picture_ids(self._active_album_id)
            self._preview_panel.set_album_selection_mode(True, member_ids)
        else:
            self._preview_panel.set_album_selection_mode(False)
        selected = self._find_album(albums, self._selected_album_id)
        pics = self._service.get_album_pictures(selected.album_id) if selected else ()
        self._album_tab.set_album_pictures(selected, pics)

    def set_active_album(self, album_id: object) -> None:
        """Set or clear the default active album and persist the choice."""
        target = album_id if isinstance(album_id, int) else None
        self._active_album_id = target
        self._persist_active(target)
        self.refresh()
        if target is not None:
            album = self._find_album(self._service.list_albums(), target)
            if album is not None:
                self._on_status("status.album_default_set", {"name": album.name})

    def create_album(self) -> Album | None:
        """Prompt for an album name, create it, and set it as active default."""
        name = prompt_new_album_name(self._parent_widget, self._translator)
        if name is None:
            return None
        try:
            album = self._service.create_album(name)
        except FotoalbumError as error:
            self._on_error(album_error_key(error))
            return None
        self._active_album_id = self._selected_album_id = album.album_id
        self._persist_active(album.album_id)
        self.refresh()
        self._on_status("status.album_created", {"name": album.name})
        return album

    def _persist_active(self, album_id: int | None) -> None:
        if self._settings_store is not None:
            self._settings_store.save_active_album_id(album_id)

    def generate_albums_from_subfolders(self) -> SubfolderAlbumResult:
        """Create or update albums named after picture subfolders."""
        summary = self._controller.service.query_library()
        result = self._service.generate_albums_from_subfolders(
            summary.pictures, summary.source_dirs
        )
        self.refresh()
        if result.subfolder_count == 0:
            self._on_status("status.albums_from_subfolders_none", {})
        elif result.albums_created == 0 and result.pictures_linked == 0:
            self._on_status("status.albums_from_subfolders_unchanged", {})
        else:
            self._on_status(
                "status.albums_from_subfolders_done",
                {"created": result.albums_created, "linked": result.pictures_linked},
            )
        return result

    def _require_album(self, album_id: int) -> Album | None:
        album = self._find_album(self._service.list_albums(), album_id)
        if album is None:
            self._on_error("error.album_not_found")
        return album

    def rename_album(self, album_id: int) -> None:
        """Prompt for a new name and rename ``album_id``."""
        album = self._require_album(album_id)
        if album is None:
            return
        new_name = prompt_rename_album(
            self._parent_widget, self._translator, album.name
        )
        if new_name is None:
            return
        try:
            updated = self._service.rename_album(album_id, new_name)
        except FotoalbumError as error:
            self._on_error(album_error_key(error))
            return
        self.refresh()
        self._on_status("status.album_renamed", {"name": updated.name})

    def delete_album(self, album_id: int) -> None:
        """Confirm and delete an album without deleting original image files."""
        album = self._require_album(album_id)
        if album is None:
            return
        if not confirm_delete_album(self._parent_widget, self._translator, album.name):
            return
        self._service.delete_album(album_id)
        if self._active_album_id == album_id:
            self._active_album_id = None
            self._persist_active(None)
        if self._selected_album_id == album_id:
            self._selected_album_id = None
        self.refresh()
        self._on_status("status.album_deleted", {"name": album.name})

    def handle_preview_click(self, picture: object) -> None:
        """Toggle ``picture`` in the active default album when one is selected."""
        if self._active_album_id is None or not isinstance(picture, PictureItem):
            return
        if picture.picture_id is None:
            self._on_error("error.album_picture_not_indexed")
            return
        added = self._service.toggle_picture(self._active_album_id, picture)
        album = self._find_album(self._service.list_albums(), self._active_album_id)
        self.refresh()
        if album is not None:
            k = f"status.album_picture_{'added' if added else 'removed'}"
            self._on_status(k, {"file": picture.file_name, "album": album.name})

    def open_add_pictures_dialog(self, album_id: int) -> None:
        """Open the visual 4:3 picker dialog to add/remove album references."""
        album = self._require_album(album_id)
        if album is None:
            return

        def on_toggle(picture: PictureItem) -> frozenset[int]:
            if picture.picture_id is None:
                self._on_error("error.album_picture_not_indexed")
            else:
                self._service.toggle_picture(album_id, picture)
            return self._service.get_album_picture_ids(album_id)

        run_add_pictures_dialog(
            album_name=album.name,
            pictures=self._controller.service.query_library().pictures,
            member_ids=self._service.get_album_picture_ids(album_id),
            loader=self._loader,
            translator=self._translator,
            on_toggle=on_toggle,
            font_point_size=self._get_font_size(),
            parent=self._parent_widget,
        )
        self.refresh()

    def remove_picture_from_album(self, album_id: int, picture: object) -> None:
        """Remove a single picture reference from ``album_id``."""
        if not isinstance(picture, PictureItem) or picture.picture_id is None:
            self._on_error("error.album_picture_not_indexed")
            return
        self._service.remove_picture(album_id, picture)
        album = self._find_album(self._service.list_albums(), album_id)
        self.refresh()
        if album is not None:
            self._on_status(
                "status.album_picture_removed",
                {"file": picture.file_name, "album": album.name},
            )

    def _on_tab_album_selected(self, album_id: object) -> None:
        self._selected_album_id = album_id if isinstance(album_id, int) else None
        album = self._find_album(self._service.list_albums(), self._selected_album_id)
        pictures = (
            self._service.get_album_pictures(album.album_id)
            if album is not None
            else ()
        )
        self._album_tab.set_album_pictures(album, pictures)

    def _open_album_in_tab(self, album_id: int) -> None:
        self._selected_album_id = album_id
        self.refresh()
        self._album_tab.select_album(album_id)
        self._on_open_album_tab()

    @staticmethod
    def _find_album(albums: tuple[Album, ...], album_id: int | None) -> Album | None:
        if album_id is None:
            return None
        return next((a for a in albums if a.album_id == album_id), None)
