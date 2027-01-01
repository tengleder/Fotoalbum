"""Application service managing non-destructive picture rotation and notes."""

from __future__ import annotations

from fotoalbum.domain.metadata_models import (
    PictureMetadata,
    PictureMetadataRepository,
    normalize_rotation_deg,
)


class PictureMetadataService:
    """Read and update display rotation angles and notes without altering files."""

    def __init__(self, repository: PictureMetadataRepository | None = None) -> None:
        """Bind an optional :class:`PictureMetadataRepository` backend."""
        self._repository = repository

    def replace_repository(self, repository: PictureMetadataRepository | None) -> None:
        """Swap the backing repository after a storage switch, reset, or restore."""
        self._repository = repository

    def load_all_rotations(self) -> dict[int, int]:
        """Return ``{picture_id: rotation_deg}`` for all rotated pictures."""
        if self._repository is None:
            return {}
        return self._repository.load_all_rotations()

    def get_metadata(self, picture_id: int) -> PictureMetadata:
        """Return rotation and note metadata for ``picture_id``."""
        if self._repository is None:
            return PictureMetadata(picture_id=picture_id)
        return self._repository.get_metadata(picture_id)

    def rotate_picture(self, picture_id: int, delta_deg: int = 90) -> int:
        """Rotate ``picture_id`` by ``delta_deg`` clockwise and return new angle."""
        if self._repository is None:
            return 0
        current = self._repository.get_metadata(picture_id).rotation_deg
        new_deg = normalize_rotation_deg(current + delta_deg)
        return self._repository.set_rotation(picture_id, new_deg)

    def save_note(self, picture_id: int, note: str) -> str:
        """Persist a free-text note for ``picture_id`` and return stored text."""
        if self._repository is None:
            return ""
        return self._repository.set_note(picture_id, note)
