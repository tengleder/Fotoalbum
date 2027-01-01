"""Slideshow (Diashow) tab with smooth crossfade and prepared music queue."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QKeyEvent, QResizeEvent
from PySide6.QtWidgets import QWidget

from fotoalbum.domain.models import Album, PictureItem
from fotoalbum.domain.slideshow_models import (
    DEFAULT_SLIDESHOW_SPEED,
    SLIDESHOW_SPEED_SECONDS,
    AudioPlaybackBackend,
    MusicTrack,
    PreparedAudioBackend,
)

from .full_image_loader import AsyncOriginalLoader
from .gallery_model import format_picture_date
from .i18n import Translator
from .slideshow_tab_layout import (
    apply_slideshow_retranslate,
    build_slideshow_tab_ui,
    choose_music_files,
    format_music_status,
    merge_music_tracks,
    sync_slideshow_controls,
)
from .styles import DEFAULT_FONT_POINT_SIZE, SLIDESHOW_TAB_STYLE, clamp_font_size


class SlideshowTab(QWidget):
    """Play any album as a smooth crossfading slideshow with queued music."""

    album_selected = Signal(object)
    music_prepared = Signal(int)

    def __init__(
        self,
        translator: Translator,
        *,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        audio_backend: AudioPlaybackBackend | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize controls, crossfade stage, timer, and audio port."""
        super().__init__(parent)
        self.setObjectName("slideshowTab")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(SLIDESHOW_TAB_STYLE)
        self._translator = translator
        self._font_point_size = clamp_font_size(font_point_size)
        self._audio: AudioPlaybackBackend = (
            audio_backend if audio_backend is not None else PreparedAudioBackend()
        )
        self._albums: tuple[Album, ...] = ()
        self._selected_album_id: int | None = None
        self._updating_albums = False
        self._pictures: tuple[PictureItem, ...] = ()
        self._index = -1
        self._playing = False
        self._animate_next = False
        self._active_request_id = 0
        self._speed_key = DEFAULT_SLIDESHOW_SPEED
        self._tracks: list[MusicTrack] = []
        self._loader = AsyncOriginalLoader(self)
        self._loader.image_ready.connect(self._on_image_ready)
        self._timer = QTimer(self)
        self._timer.setInterval(SLIDESHOW_SPEED_SECONDS[self._speed_key] * 1000)
        self._timer.timeout.connect(lambda: self.step(1))

        w = build_slideshow_tab_ui(self)
        self.badge_label, self.album_label = w.badge_label, w.album_label
        self.album_combo, self.prev_button = w.album_combo, w.prev_button
        self.play_pause_button, self.next_button = w.play_pause_button, w.next_button
        self.speed_label, self.speed_combo = w.speed_label, w.speed_combo
        self.position_label = w.position_label
        self.add_music_button, self.clear_music_button = (
            w.add_music_button,
            w.clear_music_button,
        )
        self.music_status_label, self.canvas = w.music_status_label, w.canvas
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.album_combo.currentIndexChanged.connect(self._on_album_combo_changed)
        self.prev_button.clicked.connect(lambda: self.step(-1))
        self.play_pause_button.clicked.connect(self.toggle_play_pause)
        self.next_button.clicked.connect(lambda: self.step(1))
        self.speed_combo.currentIndexChanged.connect(self._on_speed_combo_changed)
        self.add_music_button.clicked.connect(self._choose_music_files)
        self.clear_music_button.clicked.connect(self.clear_music_files)
        self.retranslate_ui(translator)

    @property
    def is_playing(self) -> bool:
        """Return ``True`` while automatic slideshow advancement is running."""
        return self._playing

    @property
    def current_index(self) -> int:
        """Return zero-based index of the active slide, or ``-1`` if empty."""
        return self._index

    @property
    def music_tracks(self) -> tuple[MusicTrack, ...]:
        """Return audio tracks queued for future slideshow playback."""
        return tuple(self._tracks)

    def selected_album_id(self) -> int | None:
        """Return the active album ID, or ``None`` when no albums exist."""
        data = self.album_combo.currentData()
        return data if isinstance(data, int) else None

    def set_albums(self, albums: tuple[Album, ...]) -> None:
        """Populate the album selector while preserving the current choice."""
        self._albums, target = albums, self._selected_album_id
        self._updating_albums = True
        try:
            self.album_combo.clear()
            selected_idx = 0
            for idx, album in enumerate(albums):
                label = f"{album.name} ({album.picture_count})"
                self.album_combo.addItem(label, album.album_id)
                if target is not None and album.album_id == target:
                    selected_idx = idx
            if albums:
                self.album_combo.setCurrentIndex(selected_idx)
        finally:
            self._updating_albums = False
        self._selected_album_id = self.selected_album_id()
        self._update_empty_message()

    def set_pictures(self, pictures: tuple[PictureItem, ...]) -> None:
        """Load ``pictures`` for the selected album without clearing music."""
        if pictures == self._pictures and self._index >= 0:
            self._sync_controls()
            return
        self.pause()
        self._pictures = pictures
        if not pictures:
            self._index = -1
            self.canvas.clear()
            self._update_empty_message()
            self._sync_controls()
            return
        self._index, self._animate_next = 0, False
        self._request_current_and_prefetch()
        self._sync_controls()

    def set_speed(self, speed_key: str) -> None:
        """Update per-slide interval (``slow`` / ``normal`` / ``fast``)."""
        if speed_key in SLIDESHOW_SPEED_SECONDS:
            self._speed_key = speed_key
            self._timer.setInterval(SLIDESHOW_SPEED_SECONDS[speed_key] * 1000)

    def play(self) -> None:
        """Start auto-advancing slides and notify the prepared audio backend."""
        if not self._pictures:
            return
        self._playing = True
        self._timer.start()
        if self._tracks:
            self._audio.play()
        self._sync_controls()

    def pause(self) -> None:
        """Pause auto-advancing slides and notify the prepared audio backend."""
        self._playing = False
        self._timer.stop()
        if self._tracks:
            self._audio.pause()
        self._sync_controls()

    def toggle_play_pause(self) -> None:
        """Toggle between running and paused slideshow states."""
        self.pause() if self._playing else self.play()

    def step(self, delta: int) -> None:
        """Move backward or forward with smooth crossfade and wrap-around."""
        if not self._pictures:
            return
        self._index = (self._index + delta) % len(self._pictures)
        self._animate_next = True
        self._request_current_and_prefetch()
        if self._playing:
            self._timer.start()
        self._sync_controls()

    def add_music_files(self, paths: Sequence[Path]) -> int:
        """Queue supported local audio files (skipping cloud-only & dupes)."""
        added = merge_music_tracks(self._tracks, paths)
        self._audio.load_tracks(tuple(self._tracks))
        self.music_status_label.setText(
            format_music_status(self._tracks, self._translator)
        )
        self.clear_music_button.setEnabled(bool(self._tracks))
        if added > 0:
            self.music_prepared.emit(added)
        return added

    def clear_music_files(self) -> None:
        """Remove all queued music tracks and stop the prepared audio port."""
        self._tracks.clear()
        self._audio.stop()
        self._audio.load_tracks(())
        self.music_status_label.setText(format_music_status((), self._translator))
        self.clear_music_button.setEnabled(False)

    def set_font_point_size(self, point_size: int) -> None:
        """Store accessible font point size for future layout updates."""
        self._font_point_size = clamp_font_size(point_size)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all buttons, presets, music status, and slide position."""
        self._translator = translator
        apply_slideshow_retranslate(self, translator, self._speed_key)
        self._update_empty_message()
        self.music_status_label.setText(format_music_status(self._tracks, translator))
        self._sync_controls()

    def _request_current_and_prefetch(self) -> None:
        if not (0 <= self._index < len(self._pictures)):
            return
        dpr = max(1.0, self.devicePixelRatioF())
        sz = self.canvas.size()
        target = QSize(
            round(max(400, sz.width() - 20) * dpr),
            round(max(300, sz.height() - 20) * dpr),
        )
        self._active_request_id = self._loader.request(
            self._pictures[self._index].path, target
        )
        if len(self._pictures) > 1:
            nxt = self._pictures[(self._index + 1) % len(self._pictures)]
            self._loader.request(nxt.path, target)

    def _on_image_ready(self, req_id: int, _path: str, image: object) -> None:
        if req_id == self._active_request_id and isinstance(image, QImage):
            self.canvas.set_image(image, animate=self._animate_next)
            self._animate_next = False

    def _sync_controls(self) -> None:
        has_pics, pos = bool(self._pictures), ""
        if has_pics and 0 <= self._index < len(self._pictures):
            pic = self._pictures[self._index]
            date_str = format_picture_date(pic, self._translator.language)
            pos = self._translator.t(
                "slideshow.position", current=self._index + 1,
                total=len(self._pictures), name=pic.file_name, date=date_str,
            )  # fmt: skip
        sync_slideshow_controls(
            self, self._translator, has_pics=has_pics,
            can_step=len(self._pictures) > 1, playing=self._playing, position_text=pos,
        )  # fmt: skip

    def _update_empty_message(self) -> None:
        key = "slideshow.empty_album" if self._albums else "slideshow.empty_no_albums"
        self.canvas.set_empty_text(self._translator.t(key))

    def _on_album_combo_changed(self) -> None:
        if not self._updating_albums:
            self._selected_album_id = self.selected_album_id()
            self.album_selected.emit(self._selected_album_id)

    def _on_speed_combo_changed(self) -> None:
        if isinstance(data := self.speed_combo.currentData(), str):
            self.set_speed(data)

    def _choose_music_files(self) -> None:
        if paths := choose_music_files(self, self._translator):
            self.add_music_files(paths)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        """Reload current frame cleanly when the slideshow stage resizes."""
        super().resizeEvent(event)
        if self.isVisible() and 0 <= self._index < len(self._pictures):
            self._animate_next = False
            self._request_current_and_prefetch()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        """Support Space (play/pause) and Left/Right arrow slide navigation."""
        key = event.key()
        if key == Qt.Key.Key_Space:
            self.toggle_play_pause()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.step(-1 if key == Qt.Key.Key_Left else 1)
        else:
            super().keyPressEvent(event)

    def shutdown(self) -> None:
        """Stop timers, animations, prepared audio, and original loader."""
        self.pause()
        self._audio.stop()
        self.canvas.stop_animation()
        self._loader.shutdown()
