"""Layout builder for the royal-purple Slideshow (Diashow) tab."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.cloud_files import is_cloud_only_file
from fotoalbum.domain.slideshow_models import SUPPORTED_AUDIO_EXTENSIONS, MusicTrack

from .i18n import Translator
from .slideshow_canvas import CrossfadeCanvas
from .styles import (
    SECONDARY_BUTTON_STYLE,
    SLIDESHOW_PANEL_STYLE,
    SLIDESHOW_PRIMARY_BUTTON_STYLE,
)

_SLIDESHOW_COMBO_STYLE = (
    "QComboBox { border: 2px solid #6d28d9; border-radius: 4px; "
    "background-color: #ffffff; color: #4c1d95; font-weight: bold; padding: 4px 8px; }"
)


@dataclass(frozen=True, slots=True)
class SlideshowTabWidgets:
    """Typed widget handles owned by :class:`SlideshowTab`."""

    badge_label: QLabel
    album_label: QLabel
    album_combo: QComboBox
    prev_button: QPushButton
    play_pause_button: QPushButton
    next_button: QPushButton
    speed_label: QLabel
    speed_combo: QComboBox
    position_label: QLabel
    add_music_button: QPushButton
    clear_music_button: QPushButton
    music_status_label: QLabel
    canvas: CrossfadeCanvas


def build_slideshow_tab_ui(parent: QWidget) -> SlideshowTabWidgets:
    """Assemble the purple Slideshow control card and dark crossfade canvas."""
    badge_label = QLabel()
    badge_label.setStyleSheet(
        "color: #6d28d9; font-weight: bold; letter-spacing: 0.5px;"
    )
    album_label = QLabel()
    album_label.setStyleSheet("color: #4c1d95; font-weight: bold;")
    album_combo = QComboBox()
    album_combo.setMinimumWidth(220)
    album_combo.setStyleSheet(_SLIDESHOW_COMBO_STYLE)

    prev_button = QPushButton()
    prev_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    play_pause_button = QPushButton()
    play_pause_button.setStyleSheet(SLIDESHOW_PRIMARY_BUTTON_STYLE)
    next_button = QPushButton()
    next_button.setStyleSheet(SECONDARY_BUTTON_STYLE)

    speed_label = QLabel()
    speed_combo = QComboBox()
    speed_combo.setMinimumWidth(148)
    speed_combo.addItem("", "slow")
    speed_combo.addItem("", "normal")
    speed_combo.addItem("", "fast")
    speed_combo.setCurrentIndex(1)

    position_label = QLabel()
    position_label.setWordWrap(True)
    position_label.setStyleSheet("color: #4c1d95; font-weight: bold;")

    add_music_button = QPushButton()
    add_music_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    clear_music_button = QPushButton()
    clear_music_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    clear_music_button.setEnabled(False)
    music_status_label = QLabel()
    music_status_label.setStyleSheet("color: #5b21b6;")

    row1 = QHBoxLayout()
    row1.setSpacing(10)
    row1.addWidget(badge_label)
    row1.addWidget(album_label)
    row1.addWidget(album_combo)
    row1.addSpacing(8)
    row1.addWidget(prev_button)
    row1.addWidget(play_pause_button)
    row1.addWidget(next_button)
    row1.addSpacing(8)
    row1.addWidget(speed_label)
    row1.addWidget(speed_combo)
    row1.addStretch()

    row2 = QHBoxLayout()
    row2.setSpacing(10)
    row2.addWidget(position_label, stretch=1)
    row2.addWidget(music_status_label)
    row2.addWidget(add_music_button)
    row2.addWidget(clear_music_button)

    panel = QFrame(parent)
    panel.setObjectName("panel")
    panel.setStyleSheet(SLIDESHOW_PANEL_STYLE)
    panel_layout = QVBoxLayout(panel)
    panel_layout.setContentsMargins(12, 10, 12, 10)
    panel_layout.setSpacing(8)
    panel_layout.addLayout(row1)
    panel_layout.addLayout(row2)

    canvas = CrossfadeCanvas(parent)

    root = QVBoxLayout(parent)
    root.setContentsMargins(6, 8, 6, 6)
    root.setSpacing(8)
    root.addWidget(panel)
    root.addWidget(canvas, stretch=1)

    return SlideshowTabWidgets(
        badge_label=badge_label,
        album_label=album_label,
        album_combo=album_combo,
        prev_button=prev_button,
        play_pause_button=play_pause_button,
        next_button=next_button,
        speed_label=speed_label,
        speed_combo=speed_combo,
        position_label=position_label,
        add_music_button=add_music_button,
        clear_music_button=clear_music_button,
        music_status_label=music_status_label,
        canvas=canvas,
    )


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


def apply_slideshow_retranslate(
    tab: object,
    translator: Translator,
    speed_key: str,
) -> None:
    """Refresh Slideshow tab labels, buttons, and speed dropdown items."""
    from typing import Any

    w: Any = tab
    t = translator.t
    w.badge_label.setText(t("slideshow.badge"))
    w.album_label.setText(t("label.slideshow_album"))
    w.prev_button.setText(t("button.slideshow_prev"))
    w.next_button.setText(t("button.slideshow_next"))
    w.speed_label.setText(t("label.slideshow_speed"))
    w.add_music_button.setText(t("button.slideshow_add_music"))
    w.clear_music_button.setText(t("button.slideshow_clear_music"))
    w.speed_combo.blockSignals(True)
    try:
        for i, key in enumerate(("slow", "normal", "fast")):
            w.speed_combo.setItemText(i, t(f"slideshow.speed_{key}"))
        idx = w.speed_combo.findData(speed_key)
        if idx >= 0:
            w.speed_combo.setCurrentIndex(idx)
    finally:
        w.speed_combo.blockSignals(False)


def sync_slideshow_controls(
    tab: object,
    translator: Translator,
    *,
    has_pics: bool,
    can_step: bool,
    playing: bool,
    position_text: str,
) -> None:
    """Update Slideshow playback button states, labels, and slide caption."""
    from typing import Any

    w: Any = tab
    w.play_pause_button.setEnabled(has_pics)
    w.prev_button.setEnabled(can_step)
    w.next_button.setEnabled(can_step)
    key = "button.slideshow_pause" if playing else "button.slideshow_play"
    w.play_pause_button.setText(translator.t(key))
    w.position_label.setText(position_text)
