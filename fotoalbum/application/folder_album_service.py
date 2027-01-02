"""Application service creating and tidying albums based on picture folders."""

from __future__ import annotations

import threading
from collections.abc import Sequence
from dataclasses import dataclass

from fotoalbum.domain.folder_albums import (
    AlbumSuggestion,
    CleanupCandidate,
    album_match_key,
    find_cleanup_candidates,
    suggest_folder_albums,
)
from fotoalbum.domain.models import OrganizationSummary, SubfolderAlbumResult
from fotoalbum.domain.protocols import ProgressCallback

from .album_service import AlbumService


@dataclass(frozen=True, slots=True)
class SuggestedAlbum:
    """Suggestion together with its effect on the existing albums."""

    suggestion: AlbumSuggestion
    exists: bool
    missing_count: int


class FolderAlbumService:
    """Suggest, create, and clean up folder-based albums after a preview."""

    def __init__(self, album_service: AlbumService) -> None:
        """Share the repository of ``album_service``, also after a DB switch."""
        self._albums = album_service

    def suggest(self, library: OrganizationSummary) -> tuple[SuggestedAlbum, ...]:
        """Return possible albums that do not exist yet or lack pictures."""
        repository = self._albums.repository
        members = repository.load_album_members()
        existing = {
            album_match_key(album.name): members.get(album.album_id, frozenset())
            for album in repository.list_albums()
        }
        result: list[SuggestedAlbum] = []
        for suggestion in suggest_folder_albums(library.pictures, library.source_dirs):
            content = existing.get(album_match_key(suggestion.name))
            missing = suggestion.picture_ids - (content or frozenset())
            if missing:
                result.append(
                    SuggestedAlbum(suggestion, content is not None, len(missing))
                )
        return tuple(result)

    def create(
        self,
        suggestions: Sequence[AlbumSuggestion],
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> SubfolderAlbumResult:
        """Create the selected albums or add missing pictures to existing ones."""
        repository = self._albums.repository
        total = len(suggestions)
        if progress_callback is not None and total:
            progress_callback(0, total)
        existing = {album_match_key(a.name): a for a in repository.list_albums()}
        created = updated = linked = 0
        cancelled = False
        for completed, suggestion in enumerate(suggestions, start=1):
            if cancel_event is not None and cancel_event.is_set():
                cancelled = True
                break
            key = album_match_key(suggestion.name)
            album = existing.get(key)
            if album is None:
                album = existing[key] = repository.create_album(suggestion.name)
                created += 1
            added = repository.add_pictures_to_album(
                album.album_id, sorted(suggestion.picture_ids)
            )
            updated += added > 0
            linked += added
            if progress_callback is not None:
                progress_callback(completed, total)
        return SubfolderAlbumResult(
            albums_created=created,
            albums_updated=updated,
            pictures_linked=linked,
            subfolder_count=total,
            cancelled=cancelled,
        )

    def find_cleanup(
        self, library: OrganizationSummary
    ) -> tuple[CleanupCandidate, ...]:
        """Return unchanged folder albums that may be deleted."""
        repository = self._albums.repository
        return find_cleanup_candidates(
            repository.list_albums(),
            repository.load_album_members(),
            library.pictures,
            library.source_dirs,
        )

    def clean_up(self, candidates: Sequence[CleanupCandidate]) -> int:
        """Back up the database, then delete the selected albums at once.

        Albums whose pictures changed since the preview are kept. If the backup
        fails, nothing is deleted.
        """
        if not candidates:
            return 0
        repository = self._albums.repository
        repository.create_backup()
        members = repository.load_album_members()
        unchanged = [
            item.album.album_id
            for item in candidates
            if len(members.get(item.album.album_id, ())) == item.album.picture_count
        ]
        return repository.delete_albums(unchanged)
