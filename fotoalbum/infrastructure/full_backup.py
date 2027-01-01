"""Uncompressed 3.5 GB multi-part POSIX PAX ``.tar`` full backup writer."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import tarfile
import threading
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.errors import BackupTargetError
from fotoalbum.domain.models import (
    BackupArchiveInfo,
    FullBackupResult,
    PictureItem,
    RestoreBackupResult,
)
from fotoalbum.domain.protocols import ProgressCallback
from fotoalbum.domain.reference_check import normalize_path_key

from .backup_paths import (
    BACKUP_FORMAT_VERSION,
    CATALOG_MEMBER,
    DEFAULT_MAX_PART_BYTES,
    MANIFEST_MEMBER,
    PICTURES_PREFIX,
    TAR_HEADER_ALLOWANCE,
    archive_path_for_picture,
    build_root_slugs,
    cleanup_files,
    final_part_paths,
    part_tmp_path,
    snapshot_catalog,
)

__all__ = [
    "BACKUP_FORMAT_VERSION",
    "CATALOG_MEMBER",
    "DEFAULT_MAX_PART_BYTES",
    "MANIFEST_MEMBER",
    "PICTURES_PREFIX",
    "TarBackupService",
    "create_tar_backup",
    "estimate_backup_bytes",
]

_MANIFEST_RESERVE_BYTES: int = 4 * 1024 * 1024


def estimate_backup_bytes(data_dir: Path, pictures: Sequence[PictureItem]) -> int:
    """Estimate total uncompressed ``.tar`` bytes excluding thumbnail cache."""
    total = sum(p.file_size_bytes + TAR_HEADER_ALLOWANCE for p in pictures)
    catalog_path = data_dir / "catalog.sqlite3"
    with contextlib.suppress(OSError):
        if catalog_path.is_file():
            total += catalog_path.stat().st_size + TAR_HEADER_ALLOWANCE
    return total


def _append_manifest(part1_tmp: Path, manifest: dict[str, object]) -> None:
    payload = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
    info = tarfile.TarInfo(name=MANIFEST_MEMBER)
    info.size = len(payload)
    info.mtime = int(datetime.now().timestamp())
    with tarfile.open(part1_tmp, mode="a", format=tarfile.PAX_FORMAT) as tar:
        tar.addfile(info, io.BytesIO(payload))


def create_tar_backup(
    archive_path: Path,
    data_dir: Path,
    source_folders: tuple[Path, ...],
    pictures: tuple[PictureItem, ...],
    album_count: int,
    *,
    app_version: str,
    max_part_bytes: int = DEFAULT_MAX_PART_BYTES,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> FullBackupResult:
    """Create a standalone single- or multi-part ``.tar`` backup archive."""
    if max_part_bytes <= 0:
        raise ValueError("max_part_bytes must be positive")
    try:
        archive_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise BackupTargetError(archive_path) from error

    reserve = min(_MANIFEST_RESERVE_BYTES, max(1, max_part_bytes // 4))
    roots = build_root_slugs(source_folders)
    snapshot_path = archive_path.parent / f".catalog-snapshot-{os.getpid()}.sqlite3.tmp"
    tmp_parts: list[Path] = [part_tmp_path(archive_path, 1)]
    active_tar: tarfile.TarFile | None = None
    missing: list[Path] = []
    cloud_skipped: list[Path] = []
    failed: list[Path] = []
    picture_entries: dict[str, str] = {}
    used_keys: set[str] = set()
    backed_up = 0
    total = len(pictures)

    try:
        with contextlib.ExitStack() as stack:
            active_tar = stack.enter_context(
                tarfile.open(tmp_parts[0], mode="w", format=tarfile.PAX_FORMAT)
            )
            current_bytes = reserve
            if snapshot_catalog(data_dir, snapshot_path):
                snap_size = snapshot_path.stat().st_size + TAR_HEADER_ALLOWANCE
                active_tar.add(snapshot_path, arcname=CATALOG_MEMBER, recursive=False)
                current_bytes += snap_size
                cleanup_files((snapshot_path,))

            part_has_picture = False
            for idx, picture in enumerate(pictures, start=1):
                if cancel_event is not None and cancel_event.is_set():
                    stack.close()
                    active_tar = None
                    cleanup_files((*tmp_parts, snapshot_path))
                    return FullBackupResult(
                        archive_path=archive_path,
                        total_pictures=total,
                        backed_up_pictures=backed_up,
                        missing_paths=tuple(missing),
                        cloud_skipped_paths=tuple(cloud_skipped),
                        failed_paths=tuple(failed),
                        cancelled=True,
                    )

                src = picture.path
                if is_cloud_only_file(src):
                    cloud_skipped.append(src)
                elif not src.is_file():
                    missing.append(src)
                else:
                    try:
                        entry_size = src.stat().st_size + TAR_HEADER_ALLOWANCE
                    except OSError:
                        failed.append(src)
                    else:
                        if (
                            part_has_picture
                            and current_bytes + entry_size > max_part_bytes
                        ):
                            stack.close()
                            next_tmp = part_tmp_path(archive_path, len(tmp_parts) + 1)
                            tmp_parts.append(next_tmp)
                            active_tar = stack.enter_context(
                                tarfile.open(
                                    next_tmp, mode="w", format=tarfile.PAX_FORMAT
                                )
                            )
                            current_bytes = 0
                            part_has_picture = False

                        arc_path = archive_path_for_picture(picture, roots, used_keys)
                        try:
                            active_tar.add(src, arcname=arc_path, recursive=False)
                            picture_entries[normalize_path_key(src)] = arc_path
                            current_bytes += entry_size
                            part_has_picture = True
                            backed_up += 1
                        except OSError:
                            failed.append(src)

                if progress_callback is not None:
                    progress_callback(idx, total)

        active_tar = None

        final_parts = final_part_paths(archive_path, len(tmp_parts))
        manifest: dict[str, object] = {
            "format_version": BACKUP_FORMAT_VERSION,
            "app_version": app_version,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "parts": [p.name for p in final_parts],
            "picture_count": backed_up,
            "album_count": album_count,
            "missing_count": len(missing),
            "cloud_skipped_count": len(cloud_skipped),
            "failed_count": len(failed),
            "roots": [
                {"slug": slug, "original_path": str(root)} for slug, root in roots
            ],
            "picture_entries": picture_entries,
        }
        _append_manifest(tmp_parts[0], manifest)

        for tmp_path, final_path in zip(tmp_parts, final_parts, strict=True):
            tmp_path.replace(final_path)
        total_size = sum(p.stat().st_size for p in final_parts)
        return FullBackupResult(
            archive_path=final_parts[0],
            part_paths=tuple(final_parts),
            total_pictures=total,
            backed_up_pictures=backed_up,
            missing_paths=tuple(missing),
            cloud_skipped_paths=tuple(cloud_skipped),
            failed_paths=tuple(failed),
            archive_size_bytes=total_size,
            cancelled=False,
        )
    except (OSError, sqlite3.Error, tarfile.TarError) as error:
        if active_tar is not None:
            with contextlib.suppress(tarfile.TarError, OSError):
                active_tar.close()
        cleanup_files((*tmp_parts, snapshot_path))
        raise BackupTargetError(archive_path) from error


class TarBackupService:
    """Adapter implementing :class:`BackupService` using multi-part ``.tar``."""

    def estimate_backup_bytes(
        self,
        data_dir: Path,
        pictures: Sequence[PictureItem],
    ) -> int:
        """Estimate uncompressed backup archive size in bytes."""
        return estimate_backup_bytes(data_dir, pictures)

    def create_backup(
        self,
        archive_path: Path,
        data_dir: Path,
        source_folders: tuple[Path, ...],
        pictures: tuple[PictureItem, ...],
        album_count: int,
        *,
        app_version: str,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> FullBackupResult:
        """Write a single- or multi-part uncompressed ``.tar`` backup."""
        return create_tar_backup(
            archive_path,
            data_dir,
            source_folders,
            pictures,
            album_count,
            app_version=app_version,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
        )

    def inspect_backup(self, archive_path: Path) -> BackupArchiveInfo:
        """Validate a backup archive and verify all parts are present."""
        from .full_restore import inspect_tar_backup

        return inspect_tar_backup(archive_path)

    def restore_backup(
        self,
        archive_path: Path,
        restore_parent_dir: Path,
        data_dir: Path,
        *,
        progress_callback: ProgressCallback | None = None,
        cancel_event: threading.Event | None = None,
    ) -> RestoreBackupResult:
        """Extract pictures to a new subfolder and stage a remapped catalog."""
        from .full_restore import restore_tar_backup

        return restore_tar_backup(
            archive_path,
            restore_parent_dir,
            data_dir,
            progress_callback=progress_callback,
            cancel_event=cancel_event,
        )
