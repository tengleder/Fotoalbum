"""Borderless window showing the slideshow stage on the whole screen."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .slideshow_canvas import CrossfadeCanvas

POINTER_TIMEOUT_MS: int = 3000
_MIN_MOVE: int = 6


class SlideshowFullscreenWindow(QWidget):
    """Host the slideshow canvas until the user leaves the full screen."""

    exit_requested = Signal()
    key_pressed = Signal(QKeyEvent)

    def __init__(self, owner: QWidget, canvas: CrossfadeCanvas, hint: str) -> None:
        """Take over ``canvas`` and cover the screen on which ``owner`` is shown."""
        super().__init__(
            owner, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        )
        self.setObjectName("slideshowFullscreen")
        self.setWindowTitle(owner.window().windowTitle())
        self._canvas, self._hint = canvas, hint
        self._last_pointer: QPoint | None = None
        self._pointer_timer = QTimer(self)
        self._pointer_timer.setSingleShot(True)
        self._pointer_timer.setInterval(POINTER_TIMEOUT_MS)
        self._pointer_timer.timeout.connect(self._hide_pointer)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(canvas)
        self.setMouseTracking(True)
        canvas.setMouseTracking(True)
        canvas.set_full_screen(True)
        screen = owner.window().screen()
        self.setScreen(screen)
        self.setGeometry(screen.geometry())

    def open(self) -> None:
        """Show the window and explain briefly how to leave it."""
        self.showFullScreen()
        self._canvas.show()
        self.activateWindow()
        self.setFocus()
        self._show_pointer()

    def release_canvas(self) -> CrossfadeCanvas:
        """Return the canvas to its normal appearance before closing."""
        self._pointer_timer.stop()
        self._canvas.setMouseTracking(False)
        self._canvas.set_full_screen(False)
        return self._canvas

    def _show_pointer(self) -> None:
        self.unsetCursor()
        self._canvas.set_hint(self._hint)
        self._pointer_timer.start()

    def _hide_pointer(self) -> None:
        self.setCursor(Qt.CursorShape.BlankCursor)
        self._canvas.set_hint("")

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        """Show the pointer again only when the mouse really moved."""
        position = event.globalPosition().toPoint()
        if self._last_pointer is None:
            self._last_pointer = position
        elif (position - self._last_pointer).manhattanLength() >= _MIN_MOVE:
            self._last_pointer = position
            self._show_pointer()

    def mouseDoubleClickEvent(self, _event: QMouseEvent) -> None:  # noqa: N802
        """Leave the full screen with a double-click."""
        self.exit_requested.emit()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        """Leave with Esc or F11 and forward all playback keys."""
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_F11):
            self.exit_requested.emit()
        else:
            self.key_pressed.emit(event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Return to the normal window instead of losing the canvas (Alt+F4)."""
        event.ignore()
        self.exit_requested.emit()

    def event(self, event: QEvent) -> bool:
        """Leave the full screen when a dialog of the main window needs an answer."""
        if event.type() == QEvent.Type.WindowBlocked:
            QTimer.singleShot(0, self.exit_requested.emit)
        return super().event(event)
