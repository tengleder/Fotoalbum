"""Accessible styling constants and font helpers for elderly-friendly UI."""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QWidget

MIN_FONT_POINT_SIZE: int = 10
DEFAULT_FONT_POINT_SIZE: int = 11
MAX_FONT_POINT_SIZE: int = 16
RED_MARKER_COLOR: str = "#dc2626"

PRIMARY_BUTTON_STYLE: str = (
    "QPushButton { background-color: #2b6cb0; color: white; "
    "border: 1px solid #2c5282; border-radius: 4px; padding: 8px 24px; "
    "min-width: 136px; font-weight: bold; }"
    "QPushButton:hover { background-color: #3182ce; }"
    "QPushButton:pressed { background-color: #2c5282; }"
    "QPushButton:disabled { background-color: #a0aec0; border-color: #a0aec0; }"
)

SECONDARY_BUTTON_STYLE: str = (
    "QPushButton { padding: 7px 20px; min-width: 112px; "
    "border: 1px solid #cbd5e0; border-radius: 4px; background-color: #ffffff; }"
    "QPushButton:hover { background-color: #edf2f7; }"
    "QPushButton:checked { background-color: #2b6cb0; color: white; "
    "border-color: #2c5282; font-weight: bold; }"
    "QPushButton:disabled { color: #a0aec0; background-color: #f7fafc; }"
)

BACK_BUTTON_STYLE: str = (
    "QPushButton { background-color: #2b6cb0; color: white; "
    "border: 1px solid #2c5282; border-radius: 4px; padding: 8px 24px; "
    "min-width: 210px; font-weight: bold; }"
    "QPushButton:hover { background-color: #3182ce; }"
    "QPushButton:pressed { background-color: #2c5282; }"
)

QUIT_BUTTON_STYLE: str = (
    "QPushButton { background-color: #4a5568; color: white; "
    "border: 1px solid #718096; border-radius: 4px; padding: 8px 24px; "
    "min-width: 116px; }"
    "QPushButton:hover { background-color: #5a667a; }"
    "QPushButton:pressed { background-color: #3c4658; }"
)

PANEL_STYLE: str = (
    "QFrame#panel { background-color: #f8fafc; border: 1px solid #e2e8f0; "
    "border-radius: 6px; }"
)

PROGRESS_BAR_STYLE: str = (
    "QProgressBar { border: 1px solid #cbd5e0; border-radius: 4px; "
    "background-color: #edf2f7; color: #1a202c; font-weight: bold; "
    "text-align: center; min-height: 24px; }"
    "QProgressBar::chunk { background-color: #63b3ed; border-radius: 3px; }"
)


def clamp_font_size(point_size: int) -> int:
    """Clamp ``point_size`` into ``[MIN_FONT_POINT_SIZE, MAX_FONT_POINT_SIZE]``."""
    return max(MIN_FONT_POINT_SIZE, min(MAX_FONT_POINT_SIZE, point_size))


def apply_readable_font(
    widget: QWidget,
    point_size: int = DEFAULT_FONT_POINT_SIZE,
) -> None:
    """Apply an easy-to-read font size to ``widget`` and its child controls."""
    clamped = clamp_font_size(point_size)
    readable_font = QFont(widget.font())
    readable_font.setPointSize(clamped)
    widget.setFont(readable_font)
    for child in widget.findChildren(QWidget):
        child_font = QFont(child.font())
        child_font.setPointSize(clamped)
        child.setFont(child_font)
