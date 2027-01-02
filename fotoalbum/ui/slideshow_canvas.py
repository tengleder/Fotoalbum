"""Cinema canvas painting crossfades, slow movement, and the date of a photo."""

from __future__ import annotations

from dataclasses import dataclass
from random import Random
from time import monotonic

from PySide6.QtCore import (
    QEasingCurve,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPaintEvent,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from fotoalbum.domain.slideshow_motion import MAX_ZOOM, PanZoom, create_pan_zoom

from .gallery_delegate import fit_rect

CROSSFADE_DURATION_MS: int = 650
_FRAME_INTERVAL_MS: int = 16
_STAGE_PADDING: int = 10


@dataclass(slots=True)
class _Slide:
    """One displayed picture with its date and movement."""

    pixmap: QPixmap
    caption: str
    motion: PanZoom | None
    elapsed_ms: float = 0.0


class CrossfadeCanvas(QWidget):
    """Display one picture centered on a dark stage with smooth crossfading."""

    resized = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize empty dark canvas and crossfade opacity animation."""
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(320, 220)
        self._previous: _Slide | None = None
        self._current: _Slide | None = None
        self._empty_text: str = ""
        self._hint: str = ""
        self._alpha: float = 1.0
        self._dynamic = False
        self._caption_visible = False
        self._full_screen = False
        self._motion_ms = 5000.0
        self._random = Random()
        self._last_frame = 0.0
        self._frame_timer = QTimer(self)
        self._frame_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._frame_timer.setInterval(_FRAME_INTERVAL_MS)
        self._frame_timer.timeout.connect(self._on_frame)
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(CROSSFADE_DURATION_MS)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._animation.valueChanged.connect(self._on_alpha_changed)
        self._animation.finished.connect(self._on_animation_finished)

    @property
    def blend_alpha(self) -> float:
        """Return current crossfade opacity factor in ``[0.0, 1.0]``."""
        return self._alpha

    @property
    def is_moving(self) -> bool:
        """Return ``True`` while the displayed picture moves slowly."""
        return self._frame_timer.isActive()

    @property
    def caption(self) -> str:
        """Return the visible date text, or an empty string."""
        shown = self._caption_visible and self._current is not None
        return self._current.caption if shown and self._current else ""

    def target_size(self, dpr: float) -> QSize:
        """Return the physical pixel size in which pictures should be decoded."""
        scale = max(1.0, dpr) * (MAX_ZOOM if self._dynamic else 1.0)
        margin = 0 if self._full_screen else 2 * _STAGE_PADDING
        return QSize(
            round(max(400, self.width() - margin) * scale),
            round(max(300, self.height() - margin) * scale),
        )

    def set_dynamic(self, enabled: bool) -> None:
        """Move newly displayed pictures slowly when ``enabled``."""
        self._dynamic = enabled

    def set_motion_duration(self, duration_ms: int) -> None:
        """Set how long one movement takes, including both crossfades."""
        self._motion_ms = max(1.0, float(duration_ms))

    def set_running(self, running: bool) -> None:
        """Continue or freeze the movement together with the playback."""
        if running and self._dynamic:
            if not self._frame_timer.isActive():
                self._last_frame = monotonic()
                self._frame_timer.start()
        else:
            self._frame_timer.stop()

    def set_caption_visible(self, visible: bool) -> None:
        """Show or hide the date in the bottom left corner."""
        self._caption_visible = visible
        self.update()

    def set_caption(self, text: str) -> None:
        """Replace the date text of the displayed picture."""
        if self._current is not None:
            self._current.caption = text
            self.update()

    def set_full_screen(self, enabled: bool) -> None:
        """Use the whole area without border and rounded corners."""
        self._full_screen = enabled
        # Without rounded corners, nothing behind the canvas has to be painted.
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, enabled)
        self._hint = ""
        self.update()

    def set_hint(self, text: str) -> None:
        """Show a short operating hint at the top, or hide it when empty."""
        if text != self._hint:
            self._hint = text
            self.update()

    def set_image(
        self, image: QImage, *, animate: bool = True, caption: str = ""
    ) -> None:
        """Crossfade smoothly from the active image to ``image``."""
        if image.isNull():
            return
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(max(1.0, self.devicePixelRatioF()))
        motion = create_pan_zoom(self._random) if self._dynamic else None
        slide = _Slide(pixmap, caption, motion)
        self._animation.stop()
        if animate and self._current is not None:
            self._previous, self._current = self._current, slide
            self._alpha = 0.0
            self._animation.start()
        else:
            self._previous, self._current = None, slide
            self._alpha = 1.0
        self.update()

    def set_empty_text(self, text: str) -> None:
        """Show centered placeholder message when no photo is displayed."""
        self._empty_text = text
        if self._current is None:
            self.update()

    def clear(self) -> None:
        """Reset both buffered frames and stop any running animation."""
        self._animation.stop()
        self._frame_timer.stop()
        self._previous = self._current = None
        self._alpha = 1.0
        self.update()

    def stop_animation(self) -> None:
        """Finish or halt the active crossfade and movement immediately."""
        self._frame_timer.stop()
        if self._animation.state() == QVariantAnimation.State.Running:
            self._animation.stop()
            self._on_animation_finished()

    def advance_motion(self, elapsed_ms: float) -> None:
        """Move the displayed pictures forward by ``elapsed_ms``."""
        for slide in (self._previous, self._current):
            if slide is not None:
                slide.elapsed_ms += elapsed_ms
        self.update()

    def _on_frame(self) -> None:
        now = monotonic()
        self.advance_motion((now - self._last_frame) * 1000)
        self._last_frame = now

    def _on_alpha_changed(self, value: object) -> None:
        if isinstance(value, (int, float)):
            self._alpha = max(0.0, min(1.0, float(value)))
            self.update()

    def _on_animation_finished(self) -> None:
        self._previous = None
        self._alpha = 1.0
        self.update()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        """Report the new size so that the picture can be decoded again."""
        super().resizeEvent(event)
        self.resized.emit()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        """Paint the stage, the blended photos, and the date on top."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        frame = self.rect()
        if self._full_screen:
            painter.fillRect(frame, QColor("#000000"))
        else:
            painter.setBrush(QColor("#111827"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(frame, 8, 8)
            pad = _STAGE_PADDING
            frame = frame.adjusted(pad, pad, -pad, -pad)

        layers = ((self._previous, 1.0 - self._alpha), (self._current, self._alpha))
        for slide, opacity in layers:
            if slide is not None and opacity > 0.0:
                painter.setOpacity(opacity)
                self._draw_slide(painter, slide, frame)
        for slide, opacity in layers:
            if slide is not None and slide.caption and self._caption_visible:
                painter.setOpacity(opacity)
                self._draw_label(painter, slide.caption, frame, at_bottom=True)
        painter.setOpacity(1.0)
        if self._hint:
            self._draw_label(painter, self._hint, frame, at_bottom=False)
        if self._current is None and self._empty_text:
            painter.setPen(QColor("#e5e7eb"))
            painter.drawText(
                frame,
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._empty_text,
            )

    def _draw_slide(self, painter: QPainter, slide: _Slide, frame: QRect) -> None:
        pixmap = slide.pixmap
        fitted = fit_rect(pixmap.size() / max(1.0, pixmap.devicePixelRatio()), frame)
        if slide.motion is None:
            painter.drawPixmap(fitted, pixmap)
            return
        target = slide.motion.rect_at(
            slide.elapsed_ms / self._motion_ms,
            (fitted.x(), fitted.y(), fitted.width(), fitted.height()),
        )
        painter.save()
        painter.setClipRect(frame)
        # The edges of a moving photo need no smoothing; this saves drawing time.
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.drawPixmap(QRectF(*target), pixmap, QRectF(pixmap.rect()))
        painter.restore()

    def _draw_label(
        self, painter: QPainter, text: str, frame: QRect, *, at_bottom: bool
    ) -> None:
        """Draw white text on a dark, slightly transparent background."""
        size = max(18, min(64, round(frame.height() * (0.04 if at_bottom else 0.028))))
        font = QFont(self.font())
        font.setPixelSize(size)
        font.setBold(at_bottom)
        metrics = QFontMetrics(font)
        box = QRect(
            0, 0, metrics.horizontalAdvance(text) + size, metrics.height() + size // 2
        )
        if at_bottom:
            box.moveBottomLeft(frame.bottomLeft())
            box.translate(size // 2, -(size // 2))
        else:
            box.moveCenter(frame.center())
            box.moveTop(frame.top() + size)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 165))
        painter.drawRoundedRect(box, size / 4, size / 4)
        painter.setPen(QColor("#ffffff"))
        painter.setFont(font)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
