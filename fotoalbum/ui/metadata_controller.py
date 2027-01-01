"""Controller coordinating non-destructive picture rotation across all views."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject

from fotoalbum.application.metadata_service import PictureMetadataService
from fotoalbum.domain.metadata_models import PictureMetadataRepository
from fotoalbum.domain.models import PictureItem


class MetadataController(QObject):
    """Persist and broadcast display rotations across all Fotoalbum views."""

    def __init__(
        self,
        window: Any,
        metadata_service: PictureMetadataService | None,
    ) -> None:
        """Bind rotate signals from single-picture views to ``metadata_service``."""
        super().__init__(window)
        self._win = window
        self._service = metadata_service

        for panel in (window.preview_panel, window.people_tab.preview_panel):
            panel.rotate_requested.connect(self.rotate_picture)
        window.album_tab.single_view.rotate_requested.connect(self.rotate_picture)
        self.sync_rotations()

    def replace_backend(self, repository: PictureMetadataRepository | None) -> None:
        """Swap backing repository after storage switch, reset, or restore."""
        if self._service is not None:
            self._service.replace_repository(repository)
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
        w._set_status("status.picture_rotated", {"angle": new_deg})
        return new_deg


def create_metadata_controller(
    window: Any,
    metadata_service: PictureMetadataService | None,
) -> MetadataController:
    """Create and attach a :class:`MetadataController` to ``window``."""
    return MetadataController(window, metadata_service)
