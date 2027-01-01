"""Application service coordinating reference-only picture albums."""

from __future__ import annotations

import os
import threading
from collections.abc import Sequence
from pathlib import Path

from fotoalbum.domain.errors import InvalidAlbumNameError
from fotoalbum.domain.models import (
    FAVORITES_ALBUM_NAME,
    Album,
    DateRange,
    OrganizationSummary,
    PictureItem,
    SubfolderAlbumResult,
)
from fotoalbum.domain.protocols import AlbumRepository, ProgressCallback
from fotoalbum.domain.reference_check import normalize_path_key


def _extract_subfolder_name(
    picture_path: Path,
    root_keys: tuple[str, ...],
) -> str | None:
    """Return the immediate subfolder name using precomputed normalized roots."""
    parent_key = normalize_path_key(picture_path.parent)
    for root_key in root_keys:
        try:
            common = os.path.commonpath([root_key, parent_key])
        except ValueError:
            continue
        if common == root_key and parent_key != root_key:
            name = picture_path.parent.name.strip()
            return name or None
    return None


def extract_subfolder_album_name(
    picture_path: Path,
    source_dirs: tuple[Path, ...],
) -> str | None:
    """Return the picture's immediate folder name if strictly inside a subfolder."""
    root_keys = tuple(normalize_path_key(root) for root in source_dirs)
    return _extract_subfolder_name(picture_path, root_keys)


class AlbumService:
    """Manage named albums and picture reference membership without disk copies."""

    def __init__(self, repository: AlbumRepository) -> None:
        """Initialize the service with an injected :class:`AlbumRepository`."""
        self._repository = repository

    def set_repository(self, repository: AlbumRepository) -> None:
        """Swap the active :class:`AlbumRepository` after a DB folder switch."""
        self._repository = repository

    def list_albums(self) -> tuple[Album, ...]:
        """Return all albums ordered newest-first with picture counts."""
        return self._repository.list_albums()

    def create_album(self, name: str) -> Album:
        """Validate ``name`` and create a new empty album."""
        cleaned = name.strip()
        if not cleaned:
            raise InvalidAlbumNameError("album name must not be empty")
        return self._repository.create_album(cleaned)

    def rename_album(self, album_id: int, new_name: str) -> Album:
        """Validate ``new_name`` and rename the specified album."""
        cleaned = new_name.strip()
        if not cleaned:
            raise InvalidAlbumNameError("album name must not be empty")
        return self._repository.rename_album(album_id, cleaned)

    def delete_album(self, album_id: int) -> None:
        """Delete an album and its references without touching original images."""
        self._repository.delete_album(album_id)

    def get_album_pictures(self, album_id: int) -> tuple[PictureItem, ...]:
        """Return indexed pictures belonging to ``album_id`` sorted newest-first."""
        return self._repository.list_album_pictures(album_id)

    def get_album_picture_ids(self, album_id: int) -> frozenset[int]:
        """Return IDs of indexed pictures belonging to ``album_id``."""
        return self._repository.list_album_picture_ids(album_id)

    def list_picture_album_names(self, picture_id: int) -> tuple[str, ...]:
        """Return alphabetically sorted names of albums containing a picture."""
        return self._repository.list_picture_album_names(picture_id)

    def add_picture(self, album_id: int, picture: PictureItem) -> bool:
        """Add a reference to ``picture`` in ``album_id``."""
        if picture.picture_id is None:
            raise ValueError("picture must have a persisted picture_id")
        return self._repository.add_picture_to_album(album_id, picture.picture_id)

    def remove_picture(self, album_id: int, picture: PictureItem) -> bool:
        """Remove the reference to ``picture`` from ``album_id``."""
        if picture.picture_id is None:
            raise ValueError("picture must have a persisted picture_id")
        return self._repository.remove_picture_from_album(album_id, picture.picture_id)

    def add_pictures(self, album_id: int, pictures: Sequence[PictureItem]) -> int:
        """Bulk-add references for indexed ``pictures`` to ``album_id``."""
        ids = [pic.picture_id for pic in pictures if pic.picture_id is not None]
        return self._repository.add_pictures_to_album(album_id, ids)

    def remove_pictures(
        self, album_id: int, pictures: Sequence[PictureItem]
    ) -> tuple[PictureItem, ...]:
        """Bulk-remove references and return only the pictures that were removed."""
        candidates = [pic for pic in pictures if pic.picture_id is not None]
        if not candidates:
            return ()
        existing = self._repository.list_album_picture_ids(album_id)
        removed = tuple(
            pic
            for pic in candidates
            if pic.picture_id is not None and pic.picture_id in existing
        )
        if not removed:
            return ()
        self._repository.remove_pictures_from_album(
            album_id,
            [pic.picture_id for pic in removed if pic.picture_id is not None],
        )
        return removed

    def toggle_picture(self, album_id: int, picture: PictureItem) -> bool:
        """Toggle ``picture`` in ``album_id``; return ``True`` if now included."""
        if picture.picture_id is None:
            raise ValueError("picture must have a persisted picture_id")
        if self._repository.remove_picture_from_album(album_id, picture.picture_id):
            return False
        self._repository.add_picture_to_album(album_id, picture.picture_id)
        return True

    def find_favorites_album(self) -> Album | None:
        """Return the automatic Favorites album if it already exists."""
        target = FAVORITES_ALBUM_NAME.casefold()
        return next(
            (a for a in self._repository.list_albums() if a.name.casefold() == target),
            None,
        )

    def ensure_favorites_album(self) -> Album:
        """Return the automatic Favorites album, creating it if missing."""
        existing = self.find_favorites_album()
        return (
            existing
            if existing is not None
            else self._repository.create_album(FAVORITES_ALBUM_NAME)
        )

    def list_favorite_picture_ids(self) -> frozenset[int]:
        """Return picture IDs currently inside the automatic Favorites album."""
        fav = self.find_favorites_album()
        return (
            self._repository.list_album_picture_ids(fav.album_id)
            if fav is not None
            else frozenset()
        )

    def toggle_favorite(self, picture: PictureItem) -> bool:
        """Toggle ``picture`` in ``Meine Favoriten`` (auto-creating if needed)."""
        fav = self.ensure_favorites_album()
        return self.toggle_picture(fav.album_id, picture)

    def set_album_picture_ids(
        self, album_id: int, target_ids: frozenset[int]
    ) -> tuple[int, int]:
        """Apply a staged set of picture IDs to ``album_id`` and return deltas."""
        current = self._repository.list_album_picture_ids(album_id)
        to_add = sorted(target_ids - current)
        to_remove = sorted(current - target_ids)
        added = (
            self._repository.add_pictures_to_album(album_id, to_add) if to_add else 0
        )
        removed = (
            self._repository.remove_pictures_from_album(album_id, to_remove)
            if to_remove
            else 0
        )
        return (added, removed)

    def query_album_summary(
        self,
        album_id: int,
        date_range: DateRange | None = None,
    ) -> OrganizationSummary:
        """Return an :class:`OrganizationSummary` scoped to ``album_id``."""
        all_pics = self._repository.list_album_pictures(album_id)
        earliest = min((p.taken_at.date() for p in all_pics), default=None)
        latest = max((p.taken_at.date() for p in all_pics), default=None)
        if date_range is not None:
            filtered = tuple(
                p
                for p in all_pics
                if (date_range.start is None or p.taken_at.date() >= date_range.start)
                and (date_range.end is None or p.taken_at.date() <= date_range.end)
            )
        else:
            filtered = all_pics
        total_bytes = sum(p.file_size_bytes for p in filtered)
        return OrganizationSummary(
            source_dirs=(),
            pictures=filtered,
            total_bytes=total_bytes,
            earliest_date=earliest,
            latest_date=latest,
            total_catalog_count=len(all_pics),
        )

    def generate_albums_from_subfolders(
        self,
        pictures: tuple[PictureItem, ...],
        source_dirs: tuple[Path, ...],
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> SubfolderAlbumResult:
        """Create or update albums named after each picture's subfolder."""
        root_keys = tuple(normalize_path_key(root) for root in source_dirs)
        grouped: dict[str, tuple[str, list[int]]] = {}
        for idx, picture in enumerate(pictures):
            if cancel_event is not None and idx % 256 == 0 and cancel_event.is_set():
                return SubfolderAlbumResult(cancelled=True)
            if picture.picture_id is None:
                continue
            folder_name = _extract_subfolder_name(picture.path, root_keys)
            if folder_name is None:
                continue
            key = folder_name.casefold()
            if key not in grouped:
                grouped[key] = (folder_name, [])
            grouped[key][1].append(picture.picture_id)

        if not grouped:
            return SubfolderAlbumResult()

        total = len(grouped)
        if progress_callback is not None:
            progress_callback(0, total)

        existing_by_key = {
            album.name.casefold(): album for album in self._repository.list_albums()
        }
        created = 0
        updated = 0
        linked = 0
        for completed, (key, (display_name, pic_ids)) in enumerate(
            sorted(grouped.items()), start=1
        ):
            if cancel_event is not None and cancel_event.is_set():
                return SubfolderAlbumResult(
                    albums_created=created,
                    albums_updated=updated,
                    pictures_linked=linked,
                    subfolder_count=total,
                    cancelled=True,
                )
            album = existing_by_key.get(key)
            if album is None:
                album = self._repository.create_album(display_name)
                existing_by_key[key] = album
                created += 1
            added = self._repository.add_pictures_to_album(album.album_id, pic_ids)
            if added > 0:
                updated += 1
                linked += added
            if progress_callback is not None:
                progress_callback(completed, total)

        return SubfolderAlbumResult(
            albums_created=created,
            albums_updated=updated,
            pictures_linked=linked,
            subfolder_count=total,
        )
