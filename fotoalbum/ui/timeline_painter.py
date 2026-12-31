"""Pure QPainter rendering helpers for the Year/Month timeline rail."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

from fotoalbum.domain.timeline import TimelineTick

from .i18n import Translator
from .styles import RED_MARKER_COLOR


def format_marker_date(value: date, language: str) -> str:
    """Format the date displayed on the red marker line."""
    return value.strftime("%d.%m.%Y") if language == "de" else value.isoformat()


def draw_timeline_ticks(
    painter: QPainter,
    *,
    ticks: tuple[TimelineTick, ...],
    track_x: int,
    top: float,
    bottom: float,
    pill_center: float,
    pill_h: int,
    font_point_size: int,
    translator: Translator,
    base_font: QFont,
) -> None:
    """Draw Year and Month tick marks while keeping clear of the red pill."""
    span = bottom - top
    year_font = QFont(base_font)
    year_font.setPointSize(max(9, font_point_size - 2))
    year_font.setBold(True)
    month_font = QFont(base_font)
    month_font.setPointSize(max(8, font_point_size - 3))
    clear_gap = pill_h / 2 + 10

    drawn_year_ys: list[float] = []
    last_year_y = -100.0
    for tick in ticks:
        if not tick.is_year_start:
            continue
        y = top + max(0.0, min(1.0, tick.fraction)) * span
        painter.setPen(QPen(QColor("#2b6cb0"), 2))
        painter.drawLine(QPointF(track_x - 12, y), QPointF(track_x + 4, y))
        if abs(y - pill_center) >= clear_gap and y - last_year_y >= 18:
            painter.setFont(year_font)
            painter.setPen(QColor("#1a365d"))
            rect = QRect(4, round(y) - 10, track_x - 18, 20)
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                str(tick.year),
            )
            drawn_year_ys.append(y)
            last_year_y = y

    last_month_y = -100.0
    for tick in ticks:
        if tick.is_year_start:
            continue
        y = top + max(0.0, min(1.0, tick.fraction)) * span
        painter.setPen(QPen(QColor("#94a3b8"), 1))
        painter.drawLine(QPointF(track_x - 7, y), QPointF(track_x + 2, y))
        clear = (
            abs(y - pill_center) >= clear_gap
            and all(abs(y - yy) >= 16 for yy in drawn_year_ys)
            and y - last_month_y >= 16
        )
        if clear:
            painter.setFont(month_font)
            painter.setPen(QColor("#475569"))
            rect = QRect(4, round(y) - 8, track_x - 18, 16)
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                translator.t(f"month.{tick.month}"),
            )
            last_month_y = y


def draw_red_marker(
    painter: QPainter,
    *,
    width: int,
    track_x: int,
    marker_y: float,
    pill_y: float,
    pill_h: int,
    current_date: date | None,
    font_point_size: int,
    language: str,
    base_font: QFont,
) -> None:
    """Draw the fat RED horizontal marker line and attached current-date pill."""
    red = QColor(RED_MARKER_COLOR)
    painter.setPen(QPen(red, 4))
    painter.drawLine(QPointF(4, marker_y), QPointF(width - 4, marker_y))
    if current_date is None:
        return
    pill_rect = QRect(4, round(pill_y), track_x - 10, pill_h)
    painter.setBrush(red)
    painter.setPen(QPen(QColor("#ffffff"), 1))
    painter.drawRoundedRect(pill_rect, 5, 5)
    date_font = QFont(base_font)
    date_font.setPointSize(max(9, font_point_size - 1))
    date_font.setBold(True)
    painter.setFont(date_font)
    painter.drawText(
        pill_rect,
        Qt.AlignmentFlag.AlignCenter,
        format_marker_date(current_date, language),
    )
