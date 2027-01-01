"""Accessible styling constants, tab themes, and font helpers."""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QWidget

MIN_FONT_POINT_SIZE: int = 10
DEFAULT_FONT_POINT_SIZE: int = 11
MAX_FONT_POINT_SIZE: int = 16
RED_MARKER_COLOR: str = "#dc2626"

PRIMARY_BUTTON_STYLE: str = (
    "QPushButton { background-color: #1d5fa7; color: white; "
    "border: 1px solid #1e40af; border-radius: 4px; padding: 8px 24px; "
    "min-width: 136px; font-weight: bold; }"
    "QPushButton:hover { background-color: #2563eb; }"
    "QPushButton:pressed { background-color: #1e40af; }"
    "QPushButton:disabled { background-color: #a0aec0; border-color: #a0aec0; }"
)

ALBUM_PRIMARY_BUTTON_STYLE: str = (
    "QPushButton { background-color: #b45309; color: white; "
    "border: 1px solid #92400e; border-radius: 4px; padding: 8px 24px; "
    "min-width: 136px; font-weight: bold; }"
    "QPushButton:hover { background-color: #d97706; }"
    "QPushButton:pressed { background-color: #92400e; }"
    "QPushButton:disabled { background-color: #cbd5e1; border-color: #cbd5e1; }"
)

DANGER_BUTTON_STYLE: str = (
    "QPushButton { background-color: #dc2626; color: white; "
    "border: 1px solid #991b1b; border-radius: 4px; padding: 8px 20px; "
    "min-width: 136px; font-weight: bold; }"
    "QPushButton:hover { background-color: #b91c1c; }"
    "QPushButton:pressed { background-color: #991b1b; }"
    "QPushButton:disabled { background-color: #e2e8f0; color: #94a3b8; "
    "border-color: #cbd5e1; }"
)

SECONDARY_BUTTON_STYLE: str = (
    "QPushButton { padding: 7px 20px; min-width: 112px; "
    "border: 1px solid #cbd5e0; border-radius: 4px; background-color: #ffffff; }"
    "QPushButton:hover { background-color: #edf2f7; }"
    "QPushButton:checked { background-color: #dc2626; color: white; "
    "border-color: #991b1b; }"
    "QPushButton:disabled { color: #a0aec0; background-color: #f7fafc; }"
)

FAVORITE_BUTTON_STYLE: str = (
    "QPushButton { background-color: #ffffff; color: #be123c; "
    "border: 2px solid #e11d48; border-radius: 4px; padding: 7px 16px; "
    "min-width: 120px; font-weight: bold; }"
    "QPushButton:hover { background-color: #fff1f2; }"
    "QPushButton:checked { background-color: #e11d48; color: #ffffff; "
    "border-color: #be123c; }"
    "QPushButton:disabled { color: #94a3b8; background-color: #f1f5f9; "
    "border-color: #cbd5e1; }"
)

TOGGLE_DELETE_BUTTON_STYLE: str = (
    "QPushButton { background-color: #ffffff; color: #991b1b; "
    "border: 2px solid #dc2626; border-radius: 4px; padding: 8px 22px; "
    "min-width: 240px; font-weight: bold; }"
    "QPushButton:hover { background-color: #fef2f2; }"
    "QPushButton:checked { background-color: #dc2626; color: #ffffff; "
    "border-color: #991b1b; }"
    "QPushButton:disabled { color: #94a3b8; background-color: #f1f5f9; "
    "border-color: #cbd5e1; }"
)

BACK_BUTTON_STYLE: str = (
    "QPushButton { background-color: #1d5fa7; color: white; "
    "border: 1px solid #1e40af; border-radius: 4px; padding: 8px 24px; "
    "min-width: 210px; font-weight: bold; }"
    "QPushButton:hover { background-color: #2563eb; }"
    "QPushButton:pressed { background-color: #1e40af; }"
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

DANGER_PANEL_STYLE: str = (
    "QFrame#dangerPanel { background-color: #fef2f2; border: 2px solid #dc2626; "
    "border-radius: 6px; }"
)

VIEWER_TAB_STYLE: str = "QWidget#viewerTab { background-color: #eef5fc; }"
VIEWER_PANEL_STYLE: str = (
    "QFrame#panel { background-color: #f7fbff; border: 1px solid #bfdbfe; "
    "border-radius: 6px; }"
)

ALBUM_TAB_STYLE: str = (
    "QWidget#albumTab { background-color: #fdf6eb; }"
    "QDialog#albumDialog { background-color: #fdf6eb; }"
)
ALBUM_PANEL_STYLE: str = (
    "QFrame#panel { background-color: #fffaf0; border: 1px solid #f3d9b1; "
    "border-radius: 6px; }"
)

PEOPLE_PRIMARY_BUTTON_STYLE: str = (
    "QPushButton { background-color: #0f766e; color: white; "
    "border: 1px solid #115e59; border-radius: 4px; padding: 8px 24px; "
    "min-width: 150px; font-weight: bold; }"
    "QPushButton:hover { background-color: #0d9488; }"
    "QPushButton:pressed { background-color: #115e59; }"
    "QPushButton:disabled { background-color: #cbd5e1; border-color: #cbd5e1; }"
)

PEOPLE_TAB_STYLE: str = "QWidget#peopleTab { background-color: #eefcf9; }"
PEOPLE_PANEL_STYLE: str = (
    "QFrame#panel { background-color: #f4fdfb; border: 1px solid #99f6e4; "
    "border-radius: 6px; }"
)

SETTINGS_TAB_STYLE: str = "QWidget#settingsTab { background-color: #f4f6f9; }"

SLIDESHOW_PRIMARY_BUTTON_STYLE: str = (
    "QPushButton { background-color: #6d28d9; color: white; "
    "border: 1px solid #5b21b6; border-radius: 4px; padding: 8px 22px; "
    "min-width: 142px; font-weight: bold; }"
    "QPushButton:hover { background-color: #7c3aed; }"
    "QPushButton:pressed { background-color: #5b21b6; }"
    "QPushButton:disabled { background-color: #cbd5e1; border-color: #cbd5e1; }"
)

SLIDESHOW_TAB_STYLE: str = "QWidget#slideshowTab { background-color: #f5f3ff; }"
SLIDESHOW_PANEL_STYLE: str = (
    "QFrame#panel { background-color: #faf8ff; border: 1px solid #ddd6fe; "
    "border-radius: 6px; }"
)

_TAB_THEMES: dict[int, tuple[str, str]] = {
    0: ("#1d5fa7", "#eef5fc"),  # Viewer (Bildbetrachter): cool ocean blue
    1: ("#b45309", "#fdf6eb"),  # Albums (Alben): warm amber / sand
    2: ("#0f766e", "#eefcf9"),  # People (Personen): calm teal
    3: ("#6d28d9", "#f5f3ff"),  # Slideshow (Diashow): royal purple
    4: ("#475569", "#f4f6f9"),  # Settings (Einstellungen): clean neutral slate
}


def tab_widget_stylesheet(active_index: int) -> str:
    """Return a high-contrast QTabWidget stylesheet colored by active tab."""
    accent, surface = _TAB_THEMES.get(active_index, _TAB_THEMES[0])
    return (
        f"QTabWidget::pane {{ border: 1px solid #cbd5e1; "
        f"border-top: 3px solid {accent}; background-color: {surface}; "
        "border-radius: 0px 6px 6px 6px; }"
        "QTabBar::tab { background-color: #e2e8f0; color: #1e293b; "
        "padding: 9px 22px; margin-right: 4px; border: 1px solid #cbd5e1; "
        "border-bottom: none; border-top-left-radius: 6px; "
        "border-top-right-radius: 6px; }"
        "QTabBar::tab:hover { background-color: #f1f5f9; }"
        f"QTabBar::tab:selected {{ background-color: {accent}; color: #ffffff; "
        f"font-weight: bold; border-color: {accent}; }}"
    )


PROGRESS_BAR_STYLE: str = (
    "QProgressBar { border: 1px solid #cbd5e0; border-radius: 4px; "
    "background-color: #edf2f7; color: #1a202c; font-weight: bold; "
    "text-align: center; min-height: 28px; padding: 0px 8px; }"
    "QProgressBar::chunk { background-color: #63b3ed; border-radius: 3px; }"
)


def progress_bar_min_width(point_size: int) -> int:
    """Return minimum progress bar width scaled to keep 5-digit counts readable."""
    return max(380, clamp_font_size(point_size) * 34)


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
