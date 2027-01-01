"""Cinema canvas painting smooth crossfade transitions between two photos."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from .gallery_delegate import fit_rect

_CROSSFADE_DURATION_MS: int = 650


class CrossfadeCanvas(QWidget):
    """Display one picture centered on a dark stage with smooth crossfading."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize empty dark canvas and crossfade opacity animation."""
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(320, 220)
        self._previous_pixmap: QPixmap | None = None
        self._current_pixmap: QPixmap | None = None
        self._empty_text: str = ""
        self._alpha: float = 1.0
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(_CROSSFADE_DURATION_MS)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._animation.valueChanged.connect(self._on_alpha_changed)
        self._animation.finished.connect(self._on_animation_finished)

    @property
    def blend_alpha(self) -> float:
        """Return current crossfade opacity factor in ``[0.0, 1.0]``."""
        return self._alpha

    def set_image(self, image: QImage, *, animate: bool = True) -> None:
        """Crossfade smoothly from the active image to ``image``."""
        if image.isNull():
            return
        next_pixmap = QPixmap.fromImage(image)
        next_pixmap.setDevicePixelRatio(max(1.0, self.devicePixelRatioF()))
        self._animation.stop()
        if animate and self._current_pixmap is not None:
            self._previous_pixmap = self._current_pixmap
            self._current_pixmap = next_pixmap
            self._alpha = 0.0
            self._animation.start()
        else:
            self._previous_pixmap = None
            self._current_pixmap = next_pixmap
            self._alpha = 1.0
        self.update()

    def set_empty_text(self, text: str) -> None:
        """Show centered placeholder message when no photo is displayed."""
        self._empty_text = text
        if self._current_pixmap is None:
            self.update()

    def clear(self) -> None:
        """Reset both buffered frames and stop any running animation."""
        self._animation.stop()
        self._previous_pixmap = None
        self._current_pixmap = None
        self._alpha = 1.0
        self.update()

    def stop_animation(self) -> None:
        """Finish or halt the active crossfade immediately."""
        if self._animation.state() == QVariantAnimation.State.Running:
            self._animation.stop()
            self._previous_pixmap = None
            self._alpha = 1.0
            self.update()

    def _on_alpha_changed(self, value: object) -> None:
        if isinstance(value, (int, float)):
            self._alpha = max(0.0, min(1.0, float(value)))
            self.update()

    def _on_animation_finished(self) -> None:
        self._previous_pixmap = None
        self._alpha = 1.0
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        """Paint rounded cinema stage and blended previous/current photos."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        painter.setBrush(QColor("#111827"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 8, 8)

        frame = self.rect().adjusted(10, 10, -10, -10)
        if self._previous_pixmap is not None and self._alpha < 1.0:
            painter.setOpacity(1.0 - self._alpha)
            self._draw_fitted(painter, self._previous_pixmap, frame)

        if self._current_pixmap is not None:
            painter.setOpacity(self._alpha)
            self._draw_fitted(painter, self._current_pixmap, frame)
            painter.setOpacity(1.0)
            return

        if self._empty_text:
            painter.setOpacity(1.0)
            painter.setPen(QColor("#e5e7eb"))
            painter.drawText(
                frame,
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._empty_text,
            )

    @staticmethod
    def _draw_fitted(
        painter: QPainter,
        pixmap: QPixmap,
        frame: object,
    ) -> None:
        from PySide6.QtCore import QRect

        if not isinstance(frame, QRect):
            return
        dpr = max(1.0, pixmap.devicePixelRatio())
        logical = pixmap.size() / dpr
        painter.drawPixmap(fit_rect(logical, frame), pixmap)
