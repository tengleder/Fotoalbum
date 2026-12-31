"""Main window layout builder organizing Pictures and Settings tabs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.protocols import ThumbnailProvider

from .date_filter_bar import DateFilterBar
from .i18n import Translator
from .preview_panel import PicturePreviewPanel
from .settings_tab import SettingsTab
from .styles import (
    DEFAULT_FONT_POINT_SIZE,
    QUIT_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
    apply_readable_font,
)
from .thumbnail_loader import AsyncThumbnailLoader


@dataclass(frozen=True, slots=True)
class MainWindowWidgets:
    """Typed references to top-level widgets owned by :class:`MainWindow`."""

    tabs: QTabWidget
    help_button: QPushButton
    quit_button: QPushButton
    date_filter_bar: DateFilterBar
    preview_panel: PicturePreviewPanel
    settings_tab: SettingsTab
    status_label: QLabel
    progress_bar: QProgressBar


def build_main_window_ui(
    parent: QWidget,
    translator: Translator,
    provider: ThumbnailProvider,
    loader: AsyncThumbnailLoader,
    *,
    initial_folders: tuple[Path, ...] = (),
    initial_font_size: int = DEFAULT_FONT_POINT_SIZE,
) -> tuple[QWidget, MainWindowWidgets]:
    """Assemble the tabbed desktop window (Pictures + Settings)."""
    help_button = QPushButton()
    help_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    quit_button = QPushButton()
    quit_button.setStyleSheet(QUIT_BUTTON_STYLE)

    status_label = QLabel()
    status_label.setWordWrap(True)
    progress_bar = QProgressBar()
    progress_bar.setRange(0, 0)
    progress_bar.setVisible(False)

    date_filter_bar = DateFilterBar(translator)
    preview_panel = PicturePreviewPanel(
        provider, loader, translator, font_point_size=initial_font_size
    )
    pictures_tab = QWidget()
    pictures_layout = QVBoxLayout(pictures_tab)
    pictures_layout.setContentsMargins(6, 8, 6, 6)
    pictures_layout.setSpacing(8)
    pictures_layout.addWidget(date_filter_bar)
    pictures_layout.addWidget(preview_panel, stretch=1)

    settings_tab = SettingsTab(
        translator,
        initial_folders=initial_folders,
        initial_font_size=initial_font_size,
    )

    tabs = QTabWidget()
    tabs.addTab(pictures_tab, "")
    tabs.addTab(settings_tab, "")

    container = QWidget(parent)
    top_bar = QHBoxLayout()
    top_bar.setSpacing(10)
    top_bar.addWidget(status_label, stretch=1)
    top_bar.addWidget(progress_bar)
    top_bar.addWidget(help_button)
    top_bar.addWidget(quit_button)

    root = QVBoxLayout(container)
    root.setContentsMargins(12, 10, 12, 10)
    root.setSpacing(8)
    root.addLayout(top_bar)
    root.addWidget(tabs, stretch=1)
    apply_readable_font(container, initial_font_size)

    widgets = MainWindowWidgets(
        tabs=tabs,
        help_button=help_button,
        quit_button=quit_button,
        date_filter_bar=date_filter_bar,
        preview_panel=preview_panel,
        settings_tab=settings_tab,
        status_label=status_label,
        progress_bar=progress_bar,
    )
    return container, widgets
