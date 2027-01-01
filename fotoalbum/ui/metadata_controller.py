"""Controller coordinating picture rotation, details, and notes across all views."""

from __future__ import annotations

from functools import partial
from typing import Any

from PySide6.QtCore import QObject

from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.metadata_service import PictureMetadataService
from fotoalbum.domain.metadata_models import PictureMetadataRepository
from fotoalbum.domain.models import PictureItem


class MetadataController(QObject):
    """Persist rotations and notes and broadcast them to all Fotoalbum views."""

    def __init__(
        self,
        window: Any,
        metadata_service: PictureMetadataService | None,
        album_service: AlbumService | None = None,
    ) -> None:
        """Bind rotate, info, and note signals of all single-picture views."""
        super().__init__(window)
        self._win = window
        self._service = metadata_service
        self._albums = album_service
        self._views = (
            window.preview_panel.single_view,
            window.people_tab.preview_panel.single_view,
            window.album_tab.single_view,
        )

        for panel in (window.preview_panel, window.people_tab.preview_panel):
            panel.rotate_requested.connect(self.rotate_picture)
        window.album_tab.single_view.rotate_requested.connect(self.rotate_picture)
        for view in self._views:
            view.info_requested.connect(partial(self.show_info, view))
            view.note_save_requested.connect(partial(self.save_note, view))
            view.favorite_toggled.connect(partial(self._refresh_album_names, view))
        self.sync_rotations()

    def replace_backend(self, repository: PictureMetadataRepository | None) -> None:
        """Swap backing repository after storage switch, reset, or restore."""
        if self._service is not None:
            self._service.replace_repository(repository)
        # Picture IDs of the previous database must never reach the new one.
        for view in self._views:
            view.info_panel.clear_details()
        self.sync_rotations()

    def sync_rotations(self) -> None:
        """Push persisted non-zero rotations to every grid, viewer, and slideshow."""
        rotations = (
            self._service.load_all_rotations() if self._service is not None else {}
        )
        w = self._win
        w.preview_panel.set_rotations(rotations)
        w.people_tab.preview_panel.set_rotations(rotations)
        w.album_tab._model.set_rotations(rotations)
        w.album_tab.single_view.set_rotations(rotations)
        w.slideshow_tab.set_rotations(rotations)

    def rotate_picture(self, picture: object, delta_deg: int = 90) -> int | None:
        """Persist a ``delta_deg`` clockwise rotation and update all views."""
        if (
            self._service is None
            or not isinstance(picture, PictureItem)
            or picture.picture_id is None
        ):
            return None
        new_deg = self._service.rotate_picture(picture.picture_id, delta_deg)
        w = self._win
        w.preview_panel.set_picture_rotation(picture.picture_id, new_deg)
        w.people_tab.preview_panel.set_picture_rotation(picture.picture_id, new_deg)
        w.album_tab._model.set_picture_rotation(picture.picture_id, new_deg)
        w.album_tab.single_view.set_picture_rotation(picture.picture_id, new_deg)
        w.slideshow_tab.set_rotations(self._service.load_all_rotations())
        for view in self._views:
            shown = view.info_panel.current_picture
            if shown is not None and shown.picture_id == picture.picture_id:
                view.info_panel.set_rotation(new_deg)
        w._set_status("status.picture_rotated", {"angle": new_deg})
        return new_deg

    def show_info(self, view: Any, picture: object) -> None:
        """Fill the Info & Note panel of ``view`` with details of ``picture``."""
        if not isinstance(picture, PictureItem):
            return
        pic_id = picture.picture_id
        rotation, note = 0, ""
        if self._service is not None and pic_id is not None:
            metadata = self._service.get_metadata(pic_id)
            rotation, note = metadata.rotation_deg, metadata.note
        view.info_panel.show_details(
            picture,
            rotation_deg=rotation,
            album_names=self._album_names(picture),
            note=note,
        )

    def save_note(self, view: Any, picture: object, note: str) -> bool:
        """Persist ``note`` for ``picture`` and report success or failure."""
        if (
            self._service is None
            or not isinstance(picture, PictureItem)
            or picture.picture_id is None
        ):
            return False
        try:
            self._service.save_note(picture.picture_id, note)
        except Exception:
            self._win._show_error("error.note_not_saved")
            return False
        view.info_panel.confirm_note_saved(note)
        self._win._set_status("status.note_saved", {"name": picture.file_name})
        return True

    def _album_names(self, picture: PictureItem) -> tuple[str, ...]:
        if self._albums is None or picture.picture_id is None:
            return ()
        return self._albums.list_picture_album_names(picture.picture_id)

    def _refresh_album_names(self, view: Any, _picture: object) -> None:
        shown = view.info_panel.current_picture
        if shown is not None:
            view.info_panel.set_album_names(self._album_names(shown))


def create_metadata_controller(
    window: Any,
    metadata_service: PictureMetadataService | None,
    album_service: AlbumService | None = None,
) -> MetadataController:
    """Create and attach a :class:`MetadataController` to ``window``."""
    return MetadataController(window, metadata_service, album_service)
