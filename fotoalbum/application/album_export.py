"""Application service for copying album pictures into a target folder."""

from __future__ import annotations

import contextlib
import shutil
import threading
from collections.abc import Sequence
from pathlib import Path

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.errors import AlbumExportTargetError
from fotoalbum.domain.models import AlbumExportResult, PictureItem
from fotoalbum.domain.protocols import ProgressCallback

_ILLEGAL_CHARS = frozenset('<>:"/\\|?*')
_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def _is_reserved_windows_name(name: str) -> bool:
    stem = name.split(".", 1)[0].strip().upper()
    return stem in _WINDOWS_RESERVED_NAMES


def sanitize_folder_name(name: str, *, fallback: str = "Album") -> str:
    """Convert an arbitrary album name into a safe cross-platform folder name."""
    cleaned_chars = [
        "_" if (ch in _ILLEGAL_CHARS or ord(ch) < 0x20) else ch for ch in name.strip()
    ]
    cleaned = "".join(cleaned_chars).rstrip(". ")
    if not cleaned:
        return fallback
    if _is_reserved_windows_name(cleaned):
        cleaned = f"{cleaned}_"
    return cleaned


def is_valid_folder_name(name: str) -> bool:
    """Return ``True`` if ``name`` is a safe single-segment directory name."""
    stripped = name.strip()
    if not stripped or stripped in {".", ".."}:
        return False
    if "/" in stripped or "\\" in stripped:
        return False
    if any(ch in _ILLEGAL_CHARS or ord(ch) < 0x20 for ch in stripped):
        return False
    if stripped.endswith("."):
        return False
    return not _is_reserved_windows_name(stripped)


def _resolve_unique_destination(
    dest_dir: Path,
    file_name: str,
    reserved_keys: set[str],
) -> Path:
    """Pick a collision-free path inside ``dest_dir`` without overwriting files."""
    safe_name = Path(file_name).name or "image"
    base_path = Path(safe_name)
    stem = base_path.stem or "image"
    suffix = base_path.suffix
    candidate = dest_dir / f"{stem}{suffix}"
    counter = 2
    while candidate.name.casefold() in reserved_keys or candidate.exists():
        candidate = dest_dir / f"{stem} ({counter}){suffix}"
        counter += 1
    reserved_keys.add(candidate.name.casefold())
    return candidate


def export_album_pictures(
    pictures: Sequence[PictureItem],
    target_dir: Path,
    *,
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
) -> AlbumExportResult:
    """Copy ``pictures`` into ``target_dir`` while keeping originals read-only.

    Cloud-only placeholders (e.g. OneDrive Files On-Demand) are detected via
    metadata only and skipped without opening or downloading them.
    """
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise AlbumExportTargetError(target_dir) from error

    total = len(pictures)
    copied = 0
    missing: list[Path] = []
    cloud_skipped: list[Path] = []
    failed: list[Path] = []
    reserved_keys: set[str] = set()

    for idx, picture in enumerate(pictures, start=1):
        if cancel_event is not None and cancel_event.is_set():
            return AlbumExportResult(
                target_dir=target_dir,
                total_count=total,
                copied_count=copied,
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
            dest = _resolve_unique_destination(
                target_dir, picture.file_name, reserved_keys
            )
            try:
                shutil.copy2(src, dest)
                copied += 1
            except OSError:
                with contextlib.suppress(OSError):
                    dest.unlink(missing_ok=True)
                failed.append(src)

        if progress_callback is not None:
            progress_callback(idx, total)

    return AlbumExportResult(
        target_dir=target_dir,
        total_count=total,
        copied_count=copied,
        missing_paths=tuple(missing),
        cloud_skipped_paths=tuple(cloud_skipped),
        failed_paths=tuple(failed),
        cancelled=False,
    )
