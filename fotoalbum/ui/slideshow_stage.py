"""Display options and full screen of the Slideshow (Diashow) tab."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QDate, QLocale, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QKeySequence, QShortcut

from fotoalbum.domain.capture_date import date_from_file_name
from fotoalbum.domain.models import DateSource, PictureItem
from fotoalbum.domain.slideshow_models import (
    SLIDESHOW_SPEED_SECONDS,
    SlideshowOptions,
)

from .i18n import Translator
from .screen_awake import keep_screen_on
from .slideshow_canvas import CROSSFADE_DURATION_MS
from .slideshow_fullscreen import SlideshowFullscreenWindow

if TYPE_CHECKING:
    from .slideshow_tab import SlideshowTab

_RESIZE_DELAY_MS = 60


def format_slide_date(picture: PictureItem, language: str) -> str:
    """Return the date taken in words, or an empty text if it is unknown.

    The date of the file itself is not shown, because it is often the day on which
    the picture was copied.
    """
    taken = picture.taken_at
    if picture.date_source != DateSource.EXIF:
        named = date_from_file_name(picture.file_name, taken)
        if named is None or named.date() != taken.date():
            return ""
    if language == "de":
        locale, pattern = QLocale(QLocale.Language.German), "d. MMMM yyyy"
    else:
        locale, pattern = QLocale(QLocale.Language.English), "MMMM d, yyyy"
    return locale.toString(QDate(taken.year, taken.month, taken.day), pattern)


class SlideshowStage(QObject):
    """Apply the display options and move the canvas to the full screen and back."""

    options_changed = Signal(object)

    def __init__(self, tab: SlideshowTab) -> None:
        """Connect the option controls and the canvas of ``tab``."""
        super().__init__(tab)
        self._tab = tab
        self._options = SlideshowOptions()
        self._language, self._hint = "de", ""
        self._window: SlideshowFullscreenWindow | None = None
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.setInterval(_RESIZE_DELAY_MS)
        self._resize_timer.timeout.connect(tab.reload_slide)
        tab.canvas.resized.connect(self._resize_timer.start)
        tab.dynamic_checkbox.toggled.connect(self._on_toggled)
        tab.show_date_checkbox.toggled.connect(self._on_toggled)
        tab.fullscreen_button.clicked.connect(self.toggle_fullscreen)
        shortcut = QShortcut(QKeySequence(Qt.Key.Key_F11), tab)
        shortcut.activated.connect(self.toggle_fullscreen)

    @property
    def options(self) -> SlideshowOptions:
        """Return the active display options."""
        return self._options

    @property
    def window(self) -> SlideshowFullscreenWindow | None:
        """Return the full-screen window while it is open."""
        return self._window

    def set_options(self, options: SlideshowOptions) -> None:
        """Apply saved ``options`` without reporting them as a change."""
        for box, checked in (
            (self._tab.dynamic_checkbox, options.dynamic),
            (self._tab.show_date_checkbox, options.show_date),
        ):
            box.blockSignals(True)
            box.setChecked(checked)
            box.blockSignals(False)
        self._apply(options)

    def _on_toggled(self) -> None:
        self._apply(
            SlideshowOptions(
                dynamic=self._tab.dynamic_checkbox.isChecked(),
                show_date=self._tab.show_date_checkbox.isChecked(),
            )
        )
        self.options_changed.emit(self._options)

    def _apply(self, options: SlideshowOptions) -> None:
        motion_changed = options.dynamic != self._options.dynamic
        self._options = options
        canvas = self._tab.canvas
        canvas.set_dynamic(options.dynamic)
        canvas.set_caption_visible(options.show_date)
        self.sync_playback()
        if motion_changed:
            self._tab.reload_slide()

    def sync_playback(self) -> None:
        """Let movement and screen saver follow the playback state."""
        tab = self._tab
        seconds = SLIDESHOW_SPEED_SECONDS[tab.speed_key]
        tab.canvas.set_motion_duration(seconds * 1000 + CROSSFADE_DURATION_MS)
        tab.canvas.set_running(tab.is_playing)
        keep_screen_on(tab.is_playing and self._window is not None)

    def retranslate(self, translator: Translator) -> None:
        """Use the language of ``translator`` for the date and the hint."""
        self._language = translator.language
        self._hint = translator.t("slideshow.fullscreen_hint")
        self._tab.canvas.set_caption(self._current_date())

    def show_image(self, image: QImage, *, animate: bool) -> None:
        """Display ``image`` together with the date of the current picture."""
        canvas = self._tab.canvas
        canvas.set_image(image, animate=animate, caption=self._current_date())

    def _current_date(self) -> str:
        picture = self._tab.current_picture
        return "" if picture is None else format_slide_date(picture, self._language)

    def toggle_fullscreen(self) -> None:
        """Open or leave the full screen."""
        if self._window is None:
            self.enter_fullscreen()
        else:
            self.exit_fullscreen()

    def enter_fullscreen(self) -> None:
        """Show only the picture on the whole screen and start the playback."""
        tab = self._tab
        if self._window is not None or tab.current_index < 0:
            return
        window = SlideshowFullscreenWindow(tab, tab.canvas, self._hint)
        window.exit_requested.connect(self.exit_fullscreen)
        window.key_pressed.connect(tab.keyPressEvent)
        self._window = window
        window.open()
        tab.play()

    def exit_fullscreen(self) -> None:
        """Return the canvas to the tab; the playback continues unchanged."""
        window, self._window = self._window, None
        if window is None:
            return
        canvas = window.release_canvas()
        layout = self._tab.layout()
        if layout is not None:
            layout.addWidget(canvas)
        canvas.show()
        window.hide()
        window.deleteLater()
        self.sync_playback()
        self._tab.window().activateWindow()
        self._tab.setFocus()

    def shutdown(self) -> None:
        """Leave the full screen and stop pending work."""
        self.exit_fullscreen()
        self._resize_timer.stop()
        keep_screen_on(False)
