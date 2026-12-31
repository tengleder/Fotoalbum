"""Interactive timeline rail with Year/Month ticks and a fat RED date marker."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget

from fotoalbum.domain.timeline import TimelineTick, index_for_fraction

from .i18n import Translator
from .styles import DEFAULT_FONT_POINT_SIZE, clamp_font_size
from .timeline_painter import draw_red_marker, draw_timeline_ticks

_TOP_MARGIN = 18
_BOTTOM_MARGIN = 18
_TRACK_RIGHT_MARGIN = 14


class TimelineRailWidget(QWidget):
    """Display Year/Month ticks and a fat RED current-date marker line."""

    fraction_selected = Signal(float)

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the timeline rail."""
        super().__init__(parent)
        self._translator = translator
        self._ticks: tuple[TimelineTick, ...] = ()
        self._dates: tuple[date, ...] = ()
        self._current_fraction: float = 0.0
        self._current_date: date | None = None
        self._font_point_size: int = DEFAULT_FONT_POINT_SIZE
        self._dragging = False
        self._update_width()
        self.setMinimumHeight(180)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    @property
    def current_date(self) -> date | None:
        """Return the date displayed on the red marker line."""
        return self._current_date

    def _update_width(self) -> None:
        self.setFixedWidth(134 + max(0, self._font_point_size - 10) * 6)

    def set_font_point_size(self, point_size: int) -> None:
        """Scale rail width and marker typography for ``point_size`` (10–16 pt)."""
        self._font_point_size = clamp_font_size(point_size)
        self._update_width()
        self.update()

    def set_timeline_data(
        self,
        ticks: tuple[TimelineTick, ...],
        dates: tuple[date, ...],
    ) -> None:
        """Update Year/Month ticks and backing dates for live drag readout."""
        self._ticks = ticks
        self._dates = dates
        self._current_fraction = 0.0
        self._current_date = dates[0] if dates else None
        self.update()

    def set_current_position(
        self,
        fraction: float,
        current_date: date | None = None,
    ) -> None:
        """Move the fat red marker line and update its displayed date."""
        clamped = max(0.0, min(1.0, fraction))
        resolved_date = (
            current_date
            if current_date is not None
            else (
                self._dates[index_for_fraction(len(self._dates), clamped)]
                if self._dates
                else None
            )
        )
        if (
            abs(clamped - self._current_fraction) < 0.0005
            and resolved_date == self._current_date
        ):
            return
        self._current_fraction = clamped
        self._current_date = resolved_date
        self.update()

    def set_translator(self, translator: Translator) -> None:
        """Refresh localized month labels and date formatting."""
        self._translator = translator
        self.update()

    def _track_bounds(self) -> tuple[float, float]:
        return float(_TOP_MARGIN), float(
            max(_TOP_MARGIN + 1, self.height() - _BOTTOM_MARGIN)
        )

    def _y_to_fraction(self, y_pos: float) -> float:
        top, bottom = self._track_bounds()
        return max(0.0, min(1.0, (y_pos - top) / max(1.0, bottom - top)))

    def paintEvent(self, event: object) -> None:  # noqa: N802
        """Draw the track, Year/Month ticks, and fat RED current-date marker."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#f8fafc"))
        painter.setPen(QPen(QColor("#e2e8f0"), 1))
        painter.drawLine(0, 0, 0, self.height())

        track_x = self.width() - _TRACK_RIGHT_MARGIN
        top, bottom = self._track_bounds()
        painter.setPen(QPen(QColor("#cbd5e0"), 2))
        painter.drawLine(QPointF(track_x, top), QPointF(track_x, bottom))
        if not self._ticks:
            return

        marker_y = top + self._current_fraction * (bottom - top)
        pill_h = max(22, round(self._font_point_size * 2.0))
        pill_y = max(2.0, min(self.height() - pill_h - 2.0, marker_y - pill_h / 2))
        draw_timeline_ticks(
            painter,
            ticks=self._ticks,
            track_x=track_x,
            top=top,
            bottom=bottom,
            pill_center=pill_y + pill_h / 2,
            pill_h=pill_h,
            font_point_size=self._font_point_size,
            translator=self._translator,
            base_font=self.font(),
        )
        draw_red_marker(
            painter,
            width=self.width(),
            track_x=track_x,
            marker_y=marker_y,
            pill_y=pill_y,
            pill_h=pill_h,
            current_date=self._current_date,
            font_point_size=self._font_point_size,
            language=self._translator.language,
            base_font=self.font(),
        )

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        """Jump directly to the clicked Year/Month position."""
        if event.button() == Qt.MouseButton.LeftButton and self._ticks:
            self._dragging = True
            self._emit_position(event.position().y())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        """Continuously scroll while dragging along the timeline rail."""
        if self._dragging and self._ticks:
            self._emit_position(event.position().y())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        """Stop drag navigation when the left mouse button is released."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False

    def _emit_position(self, y_pos: float) -> None:
        fraction = self._y_to_fraction(y_pos)
        self.set_current_position(fraction)
        self.fraction_selected.emit(fraction)
