"""Controller connecting the Albums repository to the Diashow/Slideshow tab."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject

from fotoalbum.application.album_service import AlbumService
from fotoalbum.domain.slideshow_models import SlideshowOptions


class SlideshowController(QObject):
    """Keep Slideshow album choices and pictures synchronized with storage."""

    def __init__(
        self,
        window: Any,
        album_service: AlbumService | None,
    ) -> None:
        """Bind ``album_service`` to ``window.slideshow_tab``."""
        super().__init__(window)
        self._win = window
        self._service = album_service
        tab = window.slideshow_tab
        tab.album_selected.connect(self._on_album_selected)
        tab.music_prepared.connect(self._on_music_prepared)
        tab.stage.options_changed.connect(self._save_options)
        self.refresh()

    def refresh(self) -> None:
        """Reload album list and current album pictures in the Slideshow tab."""
        tab = self._win.slideshow_tab
        if (store := self._win._settings_store) is not None:
            tab.stage.set_options(store.load_slideshow_options())
        albums = self._service.list_albums() if self._service is not None else ()
        tab.set_albums(albums)
        self._load_pictures(tab.selected_album_id())

    def pause(self) -> None:
        """Pause any active slideshow playback (e.g., when switching tabs)."""
        self._win.slideshow_tab.pause()

    def handle_tab_changed(self, index: int) -> None:
        """Refresh on entering Diashow tab (3); pause on leaving it."""
        if index == 3:
            self.refresh()
        else:
            self.pause()

    def refresh_all_dependent_tabs(self) -> None:
        """Refresh Albums, People, Slideshow, and Favorites after mutations."""
        w = self._win
        if w.album_coordinator is not None:
            w.album_coordinator.refresh()
        w.people_controller.refresh()
        self.refresh()
        w.favorites_controller.sync_favorites()
        w.metadata_controller.sync_rotations()

    def _on_album_selected(self, album_id: object) -> None:
        target = album_id if isinstance(album_id, int) else None
        self._load_pictures(target)

    def _load_pictures(self, album_id: int | None) -> None:
        pics = (
            self._service.get_album_pictures(album_id)
            if self._service is not None and album_id is not None
            else ()
        )
        self._win.slideshow_tab.set_pictures(pics)

    def _save_options(self, options: object) -> None:
        store = self._win._settings_store
        if store is not None and isinstance(options, SlideshowOptions):
            store.save_slideshow_options(options)

    def _on_music_prepared(self, count: int) -> None:
        self._win._set_status("status.slideshow_music_prepared", {"count": count})


def create_slideshow_controller(
    window: Any,
    album_service: AlbumService | None,
) -> SlideshowController:
    """Create and attach a :class:`SlideshowController` to ``window``."""
    return SlideshowController(window, album_service)
