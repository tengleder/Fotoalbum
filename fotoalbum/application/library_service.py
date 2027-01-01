"""Application service coordinating multi-folder sync and date-range queries."""

from __future__ import annotations

import threading
from collections.abc import Sequence
from pathlib import Path

from fotoalbum.domain.errors import MissingSourceFolderError, SyncCancelledError
from fotoalbum.domain.models import (
    DEFAULT_IMAGE_EXTENSIONS,
    AppConfig,
    DateRange,
    DeletePicturesResult,
    OrganizationSummary,
    PictureItem,
    ScanPhase,
    ScanStatus,
)
from fotoalbum.domain.protocols import (
    PictureCatalog,
    PictureScanner,
    ProgressCallback,
    SettingsStore,
    StatusCallback,
)
from fotoalbum.domain.reference_check import (
    ReferenceCheckResult,
    compare_catalog_references,
    normalize_path_key,
)

from .config import default_pictures_dir


class PictureLibraryService:
    """Orchestrate scanning, incremental SQLite indexing, and catalog queries."""

    def __init__(
        self,
        scanner: PictureScanner,
        catalog: PictureCatalog,
    ) -> None:
        """Initialize the service with injected scanner and catalog ports.

        Args:
            scanner: Filesystem adapter implementing :class:`PictureScanner`.
            catalog: Persistent catalog implementing :class:`PictureCatalog`.
        """
        self._scanner = scanner
        self._catalog = catalog

    def set_catalog(self, catalog: PictureCatalog) -> None:
        """Swap the active :class:`PictureCatalog` adapter."""
        self._catalog = catalog

    def load_saved_folders(self) -> tuple[Path, ...]:
        """Return persisted source folders directly without fallback defaults."""
        return self._catalog.load_folders()

    def load_recursive(self) -> bool:
        """Return the persisted "also search subfolders" setting."""
        return self._catalog.load_recursive()

    def load_initial_folders(self) -> tuple[Path, ...]:
        """Return persisted folders, falling back to the OS Pictures folder."""
        saved = self._catalog.load_folders()
        if saved:
            return saved
        pictures_dir = default_pictures_dir()
        if pictures_dir.is_dir():
            return (pictures_dir,)
        return ()

    def ensure_default_pictures_folder(self, settings_store: SettingsStore) -> bool:
        """Seed the OS default Pictures folder once into the saved folder list."""
        if settings_store.load_default_pictures_seeded():
            return False
        pictures_dir = default_pictures_dir()
        settings_store.save_default_pictures_seeded(True)
        if not pictures_dir.is_dir():
            return False
        saved = self._catalog.load_folders()
        existing_keys = {normalize_path_key(path) for path in saved}
        if normalize_path_key(pictures_dir) in existing_keys:
            return False
        self._catalog.save_folders(
            (*saved, pictures_dir), recursive=self._catalog.load_recursive()
        )
        return True

    def has_catalog_data(self) -> bool:
        """Return ``True`` when the catalog has saved folders or pictures."""
        return bool(self._catalog.load_folders()) or self._catalog.count_pictures() > 0

    def count_pictures(self) -> int:
        """Return the total number of indexed pictures ignoring filters."""
        return self._catalog.count_pictures()

    def delete_pictures(self, pictures: Sequence[PictureItem]) -> DeletePicturesResult:
        """Delete files from disk and remove corresponding catalog rows."""
        deleted_ids: list[int] = []
        failed_paths: list[Path] = []
        for picture in pictures:
            try:
                picture.path.unlink(missing_ok=True)
            except OSError:
                failed_paths.append(picture.path)
                continue
            if picture.picture_id is not None:
                deleted_ids.append(picture.picture_id)
        if deleted_ids:
            self._catalog.delete_pictures(deleted_ids)
        return DeletePicturesResult(
            deleted_count=len(deleted_ids),
            failed_paths=tuple(failed_paths),
        )

    def check_references(
        self,
        *,
        expected_folders: tuple[Path, ...] | None = None,
        recursive: bool = True,
        allowed_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS,
        cancel_event: threading.Event | None = None,
    ) -> ReferenceCheckResult:
        """Compare existing catalog references against current folders and files."""
        saved_folders = self._catalog.load_folders()
        indexed_pictures = self._catalog.query_pictures()
        if not saved_folders and not indexed_pictures:
            return ReferenceCheckResult()

        target_folders = (
            expected_folders if expected_folders is not None else saved_folders
        )
        missing_folders = tuple(path for path in target_folders if not path.is_dir())
        existing_folders = tuple(path for path in target_folders if path.is_dir())
        scanned_files = (
            self._scanner.scan_folders(
                existing_folders,
                recursive=recursive,
                allowed_extensions=allowed_extensions,
                cancel_event=cancel_event,
            )
            if existing_folders
            else ()
        )
        return compare_catalog_references(
            saved_folders=saved_folders,
            target_folders=target_folders,
            missing_folders=missing_folders,
            indexed_pictures=indexed_pictures,
            scanned_files=scanned_files,
        )

    def sync_library(
        self,
        config: AppConfig,
        *,
        date_range: DateRange | None = None,
        status_callback: StatusCallback | None = None,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
        allow_empty: bool = False,
    ) -> OrganizationSummary:
        """Scan folders, update the SQLite index incrementally, and query results.

        Args:
            config: Validated folder selection and extension rules.
            date_range: Optional inclusive date bounds applied to the result.
            status_callback: Optional callback receiving :class:`ScanStatus`.
            progress_callback: Optional callback receiving ``(completed, total)``.
            cancel_event: Optional cooperative cancellation flag.
            allow_empty: When ``True``, allow an empty ``source_dirs`` list to
                clear saved folders and indexed picture rows.

        Returns:
            Immutable :class:`OrganizationSummary` ordered by capture date.

        Raises:
            MissingSourceFolderError: If ``config.source_dirs`` is empty and
                ``allow_empty`` is ``False``.
            SyncCancelledError: If ``cancel_event`` is set during sync.
        """
        if not config.source_dirs and not allow_empty:
            raise MissingSourceFolderError("at least one source folder is required")

        if status_callback is not None:
            status_callback(ScanStatus(phase=ScanPhase.SCANNING))

        scanned = (
            self._scanner.scan_folders(
                config.source_dirs,
                recursive=config.recursive,
                allowed_extensions=config.allowed_extensions,
                progress_callback=progress_callback,
                cancel_event=cancel_event,
            )
            if config.source_dirs
            else ()
        )
        if cancel_event is not None and cancel_event.is_set():
            raise SyncCancelledError("sync cancelled")
        self._catalog.save_folders(config.source_dirs, recursive=config.recursive)

        if status_callback is not None:
            status_callback(ScanStatus(phase=ScanPhase.INDEXING))

        self._catalog.sync_scanned_files(
            scanned,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
        )
        summary = self.query_library(date_range=date_range)

        if status_callback is not None:
            status_callback(
                ScanStatus(
                    phase=ScanPhase.COMPLETED,
                    picture_count=summary.picture_count,
                )
            )
        return summary

    def query_library(
        self,
        date_range: DateRange | None = None,
    ) -> OrganizationSummary:
        """Query the persisted catalog instantly without rescanning disk."""
        folders = self._catalog.load_folders()
        pictures = self._catalog.query_pictures(date_range)
        earliest, latest = self._catalog.get_date_bounds()
        total_catalog_count = self._catalog.count_pictures()
        total_bytes = sum(item.file_size_bytes for item in pictures)
        return OrganizationSummary(
            source_dirs=folders,
            pictures=pictures,
            total_bytes=total_bytes,
            earliest_date=earliest,
            latest_date=latest,
            total_catalog_count=total_catalog_count,
        )
