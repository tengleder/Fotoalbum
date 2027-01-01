"""Controller coordinating one-click Favorites and 'Meine Favoriten' album."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject

from fotoalbum.application.album_service import AlbumService
from fotoalbum.domain.models import PictureItem


class FavoritesController(QObject):
    """Toggle favorites across Viewer, Albums, and People with live badges."""

    def __init__(
        self,
        window: Any,
        album_service: AlbumService | None,
    ) -> None:
        """Bind ``album_service`` favorites actions to ``MainWindow`` panels."""
        super().__init__(window)
        self._win = window
        self._service = album_service
        self._pending_viewer_reload = False

        for panel in (window.preview_panel, window.people_tab.preview_panel):
            panel.favorite_toggle_requested.connect(self.toggle_favorite)
        window.album_tab.single_view.favorite_toggled.connect(self.toggle_favorite)
        window.preview_panel.single_view.back_requested.connect(
            self._on_viewer_single_closed
        )
        window.viewer_bar.favorites_requested.connect(self.open_favorites_in_viewer)
        self.sync_favorites()

    def sync_favorites(self) -> None:
        """Push current favorite picture IDs to all gallery/single views."""
        fav_ids = (
            self._service.list_favorite_picture_ids()
            if self._service is not None
            else frozenset()
        )
        w = self._win
        w.preview_panel.set_favorite_ids(fav_ids)
        w.people_tab.preview_panel.set_favorite_ids(fav_ids)
        w.album_tab._model.set_favorite_ids(fav_ids)
        w.album_tab.single_view.set_favorite_ids(fav_ids)

    def toggle_favorite(self, picture: object) -> bool:
        """Toggle ``picture`` in ``Meine Favoriten`` and refresh UI views."""
        if (
            self._service is None
            or not isinstance(picture, PictureItem)
            or picture.picture_id is None
        ):
            return False
        w = self._win
        is_fav = self._service.toggle_favorite(picture)
        self.sync_favorites()
        ac = w.album_coordinator
        viewing_fav = False
        if ac is not None:
            fav = self._service.find_favorites_album()
            viewing_fav = fav is not None and ac.viewer_album_id == fav.album_id
            ac.refresh()
        w.people_controller.refresh_albums()
        w.slideshow_controller.refresh()
        if viewing_fav:
            if w.preview_panel.is_single_view:
                self._pending_viewer_reload = True
            else:
                w._reload_viewer()
        w._set_status(
            "status.favorite_added" if is_fav else "status.favorite_removed", {}
        )
        return is_fav

    def open_favorites_in_viewer(self) -> bool:
        """Switch the Viewer source dropdown to ``Meine Favoriten``."""
        w = self._win
        ac = w.album_coordinator
        if self._service is None or ac is None:
            return False
        fav = self._service.find_favorites_album()
        if fav is None:
            return False
        idx = w.viewer_bar.source_combo.findData(fav.album_id)
        if idx >= 0:
            w.viewer_bar.source_combo.setCurrentIndex(idx)
            return True
        ac.set_viewer_album(fav.album_id)
        return True

    def _on_viewer_single_closed(self) -> None:
        if self._pending_viewer_reload:
            self._pending_viewer_reload = False
            self._win._reload_viewer()


def create_favorites_controller(
    window: Any,
    album_service: AlbumService | None,
) -> FavoritesController:
    """Create and attach a :class:`FavoritesController` to ``window``."""
    return FavoritesController(window, album_service)
