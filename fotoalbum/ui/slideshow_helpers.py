"""Pure UI helper functions for the Slideshow (Diashow) tab."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QComboBox, QFileDialog, QWidget

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.metadata_models import normalize_rotation_deg
from fotoalbum.domain.models import Album
from fotoalbum.domain.slideshow_models import SUPPORTED_AUDIO_EXTENSIONS, MusicTrack

from .i18n import Translator


def merge_music_tracks(
    existing_tracks: list[MusicTrack],
    paths: Sequence[Path],
) -> int:
    """Append supported local, non-cloud, unique audio files to ``existing_tracks``."""
    seen = {str(track.path).casefold() for track in existing_tracks}
    added = 0
    for path in paths:
        if path.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
            continue
        if is_cloud_only_file(path):
            continue
        key = str(path).casefold()
        if key in seen:
            continue
        seen.add(key)
        existing_tracks.append(MusicTrack(path=path, title=path.stem or path.name))
        added += 1
    return added


def format_music_status(
    tracks: Sequence[MusicTrack],
    translator: Translator,
) -> str:
    """Format a concise localized summary of queued slideshow music tracks."""
    t = translator.t
    if not tracks:
        return t("slideshow.music_none")
    names = ", ".join(track.title for track in tracks[:2])
    if len(tracks) > 2:
        names += f" (+{len(tracks) - 2})"
    return t("slideshow.music_selected", count=len(tracks), names=names)


def choose_music_files(parent: QWidget, translator: Translator) -> list[Path]:
    """Open an OS file dialog filtered to supported slideshow audio formats."""
    patterns = " ".join(f"*{ext}" for ext in sorted(SUPPORTED_AUDIO_EXTENSIONS))
    selected, _ = QFileDialog.getOpenFileNames(
        parent,
        translator.t("dialog.slideshow_choose_music_title"),
        "",
        f"Audio ({patterns})",
    )
    return [Path(p) for p in selected]


def compute_canvas_target_size(canvas: QWidget, dpr: float) -> QSize:
    """Return physical HiDPI pixel size matching ``canvas`` minus stage padding."""
    scale = max(1.0, dpr)
    sz = canvas.size()
    return QSize(
        round(max(400, sz.width() - 20) * scale),
        round(max(300, sz.height() - 20) * scale),
    )


def clean_slideshow_rotations(rotations: dict[int, int]) -> dict[int, int]:
    """Return normalized non-zero ``{picture_id: rotation_deg}`` mappings."""
    out: dict[int, int] = {}
    for pic_id, raw_deg in rotations.items():
        deg = normalize_rotation_deg(raw_deg)
        if deg != 0:
            out[pic_id] = deg
    return out


def populate_album_combo(
    combo: QComboBox,
    albums: tuple[Album, ...],
    target_id: int | None,
) -> None:
    """Fill ``combo`` with ``albums`` preserving ``target_id`` when present."""
    combo.clear()
    selected_idx = 0
    for idx, album in enumerate(albums):
        combo.addItem(f"{album.name} ({album.picture_count})", album.album_id)
        if target_id is not None and album.album_id == target_id:
            selected_idx = idx
    if albums:
        combo.setCurrentIndex(selected_idx)


def request_slide_and_next(tab: object) -> int:
    """Queue loading current slide and prefetching the next slide."""
    w: Any = tab
    if not (0 <= w._index < len(w._pictures)):
        return 0
    target = compute_canvas_target_size(w.canvas, w.devicePixelRatioF())
    cur = w._pictures[w._index]
    req_id: int = w._loader.request(
        cur.path, target, extra_rotation_deg=w._rotation_for(cur)
    )
    if len(w._pictures) > 1:
        nxt = w._pictures[(w._index + 1) % len(w._pictures)]
        w._loader.request(nxt.path, target, extra_rotation_deg=w._rotation_for(nxt))
    return req_id
