"""Repository protocol for reference-only picture albums."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .models import Album, PictureItem


class AlbumRepository(Protocol):
    """Port for creating, managing, and populating reference-only albums."""

    def list_albums(self) -> tuple[Album, ...]:
        """Return all albums in alphabetical order with picture counts."""
        ...

    def create_album(self, name: str) -> Album:
        """Create and return a new named album."""
        ...

    def rename_album(self, album_id: int, new_name: str) -> Album:
        """Rename an existing album and return its updated record."""
        ...

    def delete_album(self, album_id: int) -> None:
        """Delete an album and its references without touching original files."""
        ...

    def list_album_pictures(self, album_id: int) -> tuple[PictureItem, ...]:
        """Return pictures referenced by ``album_id`` sorted newest-first."""
        ...

    def list_album_picture_ids(self, album_id: int) -> frozenset[int]:
        """Return all indexed picture IDs currently referenced by ``album_id``."""
        ...

    def list_picture_album_names(self, picture_id: int) -> tuple[str, ...]:
        """Return alphabetically sorted names of albums containing a picture."""
        ...

    def add_picture_to_album(self, album_id: int, picture_id: int) -> bool:
        """Add a picture reference; return ``True`` if newly inserted."""
        ...

    def add_pictures_to_album(self, album_id: int, picture_ids: Sequence[int]) -> int:
        """Bulk-link picture references; return the count of newly inserted rows."""
        ...

    def remove_picture_from_album(self, album_id: int, picture_id: int) -> bool:
        """Remove a picture reference; return ``True`` if a row was deleted."""
        ...

    def remove_pictures_from_album(
        self, album_id: int, picture_ids: Sequence[int]
    ) -> int:
        """Bulk-remove picture references; return the count of deleted rows."""
        ...

    def load_album_members(self) -> dict[int, frozenset[int]]:
        """Return ``{album_id: picture_ids}`` of all albums that have pictures."""
        ...

    def delete_albums(self, album_ids: Sequence[int]) -> int:
        """Delete several albums in one transaction and return their number."""
        ...

    def create_backup(self) -> None:
        """Save a copy of the database, raising ``OSError`` if that fails."""
        ...
