"""Safe validator and restorer for multi-part Fotoalbum ``.tar`` backups."""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import sqlite3
import tarfile
import threading
from pathlib import Path, PurePosixPath

from fotoalbum.domain.errors import (
    BackupTargetError,
    InvalidBackupArchiveError,
    MissingBackupPartsError,
    SyncCancelledError,
)
from fotoalbum.domain.models import BackupArchiveInfo, RestoreBackupResult
from fotoalbum.domain.protocols import ProgressCallback

from .full_backup import (
    BACKUP_FORMAT_VERSION,
    CATALOG_MEMBER,
    MANIFEST_MEMBER,
    PICTURES_PREFIX,
)
from .restore_catalog import (
    raise_if_cancelled,
    remap_restored_catalog,
    resolve_restored_roots,
)

_PART_SUFFIX_RE = re.compile(r"^(?P<base>.+)-part\d{3}$", re.IGNORECASE)


def _strip_part_suffix(stem: str) -> str:
    match = _PART_SUFFIX_RE.match(stem)
    return match.group("base") if match is not None else stem


def _validate_member_relpath(member: tarfile.TarInfo) -> Path:
    """Validate that a tar member is a safe regular file inside destination."""
    if not member.isfile():
        raise InvalidBackupArchiveError(f"unsupported tar entry: {member.name}")
    raw = member.name.replace("\\", "/")
    posix = PurePosixPath(raw)
    if posix.is_absolute() or ":" in raw:
        raise InvalidBackupArchiveError(f"unsafe absolute tar entry: {member.name}")
    if any(part == ".." for part in posix.parts):
        raise InvalidBackupArchiveError(f"unsafe parent traversal: {member.name}")
    return Path(*posix.parts)


def _validate_part_filename(name: object) -> str:
    if not isinstance(name, str) or not name:
        raise InvalidBackupArchiveError("invalid part name in manifest")
    if "/" in name or "\\" in name or name in {".", ".."}:
        raise InvalidBackupArchiveError(f"unsafe part name in manifest: {name}")
    return name


def _has_manifest(path: Path) -> bool:
    try:
        with tarfile.open(path, mode="r:") as tar:
            return MANIFEST_MEMBER in tar.getnames()
    except (tarfile.TarError, OSError):
        return False


def _resolve_primary_archive(archive_path: Path) -> Path:
    if not archive_path.is_file():
        raise InvalidBackupArchiveError(f"archive not found: {archive_path}")
    if _has_manifest(archive_path):
        return archive_path
    match = _PART_SUFFIX_RE.match(archive_path.stem)
    if match is not None:
        candidate = archive_path.parent / f"{match.group('base')}-part001.tar"
        if candidate.is_file() and _has_manifest(candidate):
            return candidate
    raise InvalidBackupArchiveError(f"missing manifest in archive: {archive_path}")


def _read_manifest_and_validate(primary: Path) -> tuple[dict[str, object], list[Path]]:
    try:
        with tarfile.open(primary, mode="r:") as tar:
            names = set(tar.getnames())
            if MANIFEST_MEMBER not in names or CATALOG_MEMBER not in names:
                raise InvalidBackupArchiveError("archive missing manifest or catalog")
            extracted = tar.extractfile(MANIFEST_MEMBER)
            if extracted is None:
                raise InvalidBackupArchiveError("manifest could not be read")
            data = json.loads(extracted.read().decode("utf-8"))
    except (tarfile.TarError, OSError, UnicodeDecodeError, json.JSONDecodeError) as err:
        raise InvalidBackupArchiveError(str(err)) from err

    if not isinstance(data, dict):
        raise InvalidBackupArchiveError("manifest root must be a JSON object")
    if data.get("format_version") != BACKUP_FORMAT_VERSION:
        raise InvalidBackupArchiveError("unsupported backup format version")

    raw_parts = data.get("parts")
    if not isinstance(raw_parts, list) or not raw_parts:
        raise InvalidBackupArchiveError("manifest contains no archive parts")
    part_paths: list[Path] = []
    missing: list[str] = []
    for raw_name in raw_parts:
        name = _validate_part_filename(raw_name)
        part_path = primary.parent / name
        if not part_path.is_file():
            missing.append(name)
        else:
            part_paths.append(part_path)
    if missing:
        raise MissingBackupPartsError(tuple(missing))
    return data, part_paths


def inspect_tar_backup(archive_path: Path) -> BackupArchiveInfo:
    """Validate a single- or multi-part ``.tar`` backup and return metadata."""
    primary = _resolve_primary_archive(archive_path)
    manifest, part_paths = _read_manifest_and_validate(primary)
    estimated = 0
    try:
        for part in part_paths:
            with tarfile.open(part, mode="r:") as tar:
                for member in tar.getmembers():
                    if member.name.startswith(PICTURES_PREFIX):
                        _validate_member_relpath(member)
                        estimated += member.size
    except (tarfile.TarError, OSError) as err:
        raise InvalidBackupArchiveError(str(err)) from err

    return BackupArchiveInfo(
        archive_path=primary,
        part_paths=tuple(part_paths),
        created_at=str(manifest.get("created_at", "")),
        app_version=str(manifest.get("app_version", "")),
        picture_count=int(str(manifest.get("picture_count", 0))),
        album_count=int(str(manifest.get("album_count", 0))),
        estimated_bytes=estimated,
    )


def _unique_restore_dir(parent_dir: Path, base_name: str) -> Path:
    """Create and return a folder that did not exist before this restore."""
    candidate = parent_dir / base_name
    counter = 2
    while True:
        try:
            candidate.mkdir()
            return candidate
        except FileExistsError:
            candidate = parent_dir / f"{base_name} ({counter})"
            counter += 1


def _discard_restore(restore_dir: Path, staged_db: Path) -> None:
    """Remove the files of an unfinished restore (never the chosen parent)."""
    shutil.rmtree(restore_dir, ignore_errors=True)
    with contextlib.suppress(OSError):
        staged_db.unlink(missing_ok=True)


def restore_tar_backup(
    archive_path: Path,
    restore_parent_dir: Path,
    data_dir: Path,
    *,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> RestoreBackupResult:
    """Extract backup pictures into a new subfolder and stage a remapped catalog.

    A cancelled or failed restore removes its own subfolder and staged catalog.
    """
    primary = _resolve_primary_archive(archive_path)
    manifest, part_paths = _read_manifest_and_validate(primary)
    raw_entries = manifest.get("picture_entries")
    if not isinstance(raw_entries, dict):
        raise InvalidBackupArchiveError("manifest missing picture_entries map")
    arc_to_originals: dict[str, list[str]] = {}
    for orig_key, arc_val in raw_entries.items():
        if isinstance(orig_key, str) and isinstance(arc_val, str):
            arc_to_originals.setdefault(arc_val, []).append(orig_key)

    base_name = _strip_part_suffix(primary.stem)
    try:
        restore_parent_dir.mkdir(parents=True, exist_ok=True)
        restore_dir = _unique_restore_dir(restore_parent_dir, base_name)
    except OSError as err:
        raise BackupTargetError(restore_parent_dir) from err

    staged_db = data_dir / "catalog.sqlite3.restore.tmp"
    done, skipped = 0, 0
    path_map: dict[str, Path] = {}
    completed = False

    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        resolved_root = restore_dir.resolve()
        total = int(str(manifest.get("picture_count", 0)))
        for part in part_paths:
            with tarfile.open(part, mode="r:") as tar:
                for member in tar.getmembers():
                    if not member.name.startswith(PICTURES_PREFIX):
                        continue
                    raise_if_cancelled(cancel_event)
                    rel = _validate_member_relpath(member)
                    dest = (restore_dir / rel).resolve()
                    if not dest.is_relative_to(resolved_root):
                        raise InvalidBackupArchiveError(f"path escape: {member.name}")
                    src_file = tar.extractfile(member)
                    if src_file is None:
                        skipped += 1
                        continue
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with src_file, dest.open("wb") as out:
                        shutil.copyfileobj(src_file, out, length=1024 * 1024)
                    with contextlib.suppress(OSError):
                        os.utime(dest, (member.mtime, member.mtime))
                    for orig_key in arc_to_originals.get(member.name, ()):
                        path_map[orig_key] = dest
                    done += 1
                    if progress_callback is not None:
                        progress_callback(done, max(done, total))

        raise_if_cancelled(cancel_event)
        with tarfile.open(primary, mode="r:") as tar:
            cat_member = tar.getmember(CATALOG_MEMBER)
            _validate_member_relpath(cat_member)
            cat_src = tar.extractfile(cat_member)
            if cat_src is None:
                raise InvalidBackupArchiveError("catalog missing inside archive")
            with cat_src, staged_db.open("wb") as out:
                shutil.copyfileobj(cat_src, out, length=1024 * 1024)

        restored_roots = resolve_restored_roots(
            staged_db,
            manifest.get("roots"),
            resolved_root / "pictures",
            path_map.values(),
        )
        restored_pics, restored_albums = remap_restored_catalog(
            staged_db, restored_roots, path_map, cancel_event
        )
        raise_if_cancelled(cancel_event)
        completed = True
        return RestoreBackupResult(
            restore_dir=restore_dir,
            staged_catalog_path=staged_db,
            restored_pictures=restored_pics,
            restored_albums=restored_albums,
            skipped_entries=skipped,
            cancelled=False,
        )
    except SyncCancelledError:
        return RestoreBackupResult(restore_dir=restore_dir, cancelled=True)
    except (tarfile.TarError, OSError, sqlite3.Error) as err:
        raise BackupTargetError(restore_dir) from err
    finally:
        if not completed:
            _discard_restore(restore_dir, staged_db)
