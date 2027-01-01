"""Main window layout builder with Viewer, Albums, People, and Settings tabs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.application.config import DEFAULT_DATA_DIR

from .album_viewer_tab import AlbumViewerTab
from .date_filter_bar import DateFilterBar
from .i18n import Translator
from .people_tab import PeopleTab
from .preview_panel import PicturePreviewPanel
from .reference_check_dialog import ReferenceWarningBanner
from .settings_tab import SettingsTab
from .slideshow_tab import SlideshowTab
from .styles import (
    DEFAULT_FONT_POINT_SIZE,
    PROGRESS_BAR_STYLE,
    QUIT_BUTTON_STYLE,
    SECONDARY_BUTTON_STYLE,
    VIEWER_PANEL_STYLE,
    VIEWER_TAB_STYLE,
    apply_readable_font,
    progress_bar_min_width,
    tab_widget_stylesheet,
)
from .thumbnail_loader import AsyncThumbnailLoader
from .viewer_bar import ViewerSourceBar


@dataclass(frozen=True, slots=True)
class MainWindowWidgets:
    """Typed references to top-level widgets owned by :class:`MainWindow`."""

    tabs: QTabWidget
    about_button: QPushButton
    help_button: QPushButton
    quit_button: QPushButton
    warning_banner: ReferenceWarningBanner
    date_filter_bar: DateFilterBar
    viewer_bar: ViewerSourceBar
    preview_panel: PicturePreviewPanel
    album_tab: AlbumViewerTab
    people_tab: PeopleTab
    slideshow_tab: SlideshowTab
    settings_tab: SettingsTab
    status_label: QLabel
    progress_bar: QProgressBar
    cancel_sync_button: QPushButton


def build_main_window_ui(
    parent: QWidget,
    translator: Translator,
    loader: AsyncThumbnailLoader,
    *,
    initial_folders: tuple[Path, ...] = (),
    initial_font_size: int = DEFAULT_FONT_POINT_SIZE,
    initial_data_dir: Path = DEFAULT_DATA_DIR,
    default_data_dir: Path = DEFAULT_DATA_DIR,
    initial_allow_deletion: bool = False,
    dialog_pause_callback: Callable[[bool], None] | None = None,
) -> tuple[QWidget, MainWindowWidgets]:
    """Assemble the tabbed desktop window (Viewer, Albums, People, Settings)."""
    about_button = QPushButton()
    about_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    help_button = QPushButton()
    help_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    quit_button = QPushButton()
    quit_button.setStyleSheet(QUIT_BUTTON_STYLE)
    warning_banner = ReferenceWarningBanner(translator)

    status_label = QLabel()
    status_label.setWordWrap(True)
    progress_bar = QProgressBar()
    progress_bar.setStyleSheet(PROGRESS_BAR_STYLE)
    progress_bar.setMinimumWidth(progress_bar_min_width(initial_font_size))
    progress_bar.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Fixed,
    )
    progress_bar.setTextVisible(True)
    progress_bar.setRange(0, 0)
    progress_bar.setVisible(False)
    cancel_sync_button = QPushButton()
    cancel_sync_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
    cancel_sync_button.setVisible(False)

    viewer_bar = ViewerSourceBar(translator)
    viewer_bar.set_delete_allowed(initial_allow_deletion)
    date_filter_bar = DateFilterBar(translator)
    date_filter_bar.setStyleSheet(VIEWER_PANEL_STYLE)
    preview_panel = PicturePreviewPanel(
        loader, translator, font_point_size=initial_font_size
    )
    preview_panel.set_single_delete_enabled(initial_allow_deletion)

    viewer_tab = QWidget()
    viewer_tab.setObjectName("viewerTab")
    viewer_tab.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    viewer_tab.setStyleSheet(VIEWER_TAB_STYLE)
    viewer_layout = QVBoxLayout(viewer_tab)
    viewer_layout.setContentsMargins(6, 8, 6, 6)
    viewer_layout.setSpacing(8)
    viewer_layout.addWidget(viewer_bar)
    viewer_layout.addWidget(date_filter_bar)
    viewer_layout.addWidget(preview_panel, stretch=1)

    album_tab = AlbumViewerTab(loader, translator, font_point_size=initial_font_size)
    people_tab = PeopleTab(loader, translator, font_point_size=initial_font_size)
    slideshow_tab = SlideshowTab(translator, font_point_size=initial_font_size)

    settings_tab = SettingsTab(
        translator,
        initial_folders=initial_folders,
        initial_font_size=initial_font_size,
        initial_data_dir=initial_data_dir,
        default_data_dir=default_data_dir,
        initial_allow_deletion=initial_allow_deletion,
        dialog_pause_callback=dialog_pause_callback,
    )

    tabs = QTabWidget()
    tabs.addTab(viewer_tab, "")
    tabs.addTab(album_tab, "")
    tabs.addTab(people_tab, "")
    tabs.addTab(slideshow_tab, "")
    tabs.addTab(settings_tab, "")
    tabs.setStyleSheet(tab_widget_stylesheet(0))

    container = QWidget(parent)
    top_bar = QHBoxLayout()
    top_bar.setSpacing(10)
    top_bar.addStretch()
    top_bar.addWidget(about_button)
    top_bar.addWidget(help_button)
    top_bar.addWidget(quit_button)

    bottom_bar = QHBoxLayout()
    bottom_bar.setContentsMargins(2, 6, 2, 4)
    bottom_bar.setSpacing(10)
    bottom_bar.addWidget(status_label, stretch=1)
    bottom_bar.addWidget(progress_bar, stretch=1)
    bottom_bar.addWidget(cancel_sync_button)

    root = QVBoxLayout(container)
    root.setContentsMargins(12, 10, 12, 10)
    root.setSpacing(8)
    root.addLayout(top_bar)
    root.addWidget(warning_banner)
    root.addWidget(tabs, stretch=1)
    root.addLayout(bottom_bar)
    apply_readable_font(container, initial_font_size)

    widgets = MainWindowWidgets(
        tabs=tabs,
        about_button=about_button,
        help_button=help_button,
        quit_button=quit_button,
        warning_banner=warning_banner,
        date_filter_bar=date_filter_bar,
        viewer_bar=viewer_bar,
        preview_panel=preview_panel,
        album_tab=album_tab,
        people_tab=people_tab,
        slideshow_tab=slideshow_tab,
        settings_tab=settings_tab,
        status_label=status_label,
        progress_bar=progress_bar,
        cancel_sync_button=cancel_sync_button,
    )
    return container, widgets


def connect_main_window_signals(
    window: object,
    widgets: MainWindowWidgets,
    deletion: object,
    controller: object,
    ref_checker: object,
) -> None:
    """Wire top-level MainWindow, bar, tab, Settings, and controller signals."""
    from typing import Any

    win: Any = window
    d: Any = deletion
    c: Any = controller
    r: Any = ref_checker
    s = widgets.settings_tab
    win.about_button.clicked.connect(win.show_about)
    win.help_button.clicked.connect(win.show_help)
    win.quit_button.clicked.connect(win.close)
    s.folder_panel.load_requested.connect(win._start_sync)
    s.folder_panel.cancel_requested.connect(c.cancel_sync)
    widgets.cancel_sync_button.clicked.connect(
        lambda: (
            c.cancel_sync()
            if c.is_busy
            else (
                win.people_controller.cancel()
                if win.people_controller.is_busy
                else (
                    win.backup_controller.cancel()
                    if win.backup_controller.is_busy
                    else (
                        win.album_coordinator.cancel_active_operation()
                        if win.album_coordinator is not None
                        else False
                    )
                )
            )
        )
    )
    widgets.warning_banner.update_requested.connect(win._start_sync)
    widgets.tabs.currentChanged.connect(win._on_tab_changed)
    widgets.date_filter_bar.filter_changed.connect(win._on_date_filter_changed)
    widgets.viewer_bar.delete_mode_toggled.connect(d.set_mode)
    widgets.viewer_bar.delete_selected_requested.connect(d.delete_marked)
    widgets.viewer_bar.delete_cancelled.connect(lambda: d.set_mode(False))
    widgets.viewer_bar.source_changed.connect(lambda _id: d.set_mode(False))
    widgets.preview_panel.picture_clicked.connect(d.handle_picture_click)
    widgets.preview_panel.delete_pictures_requested.connect(d.confirm_and_delete)
    s.language_changed.connect(win._on_language_changed)
    s.font_size_changed.connect(win.set_font_point_size)
    s.data_dir_changed.connect(win._on_data_dir_changed)
    s.allow_deletion_changed.connect(d.set_allowed)
    s.backup_requested.connect(win.backup_controller.start_backup)
    s.restore_requested.connect(win.backup_controller.start_restore)
    s.reset_databases_requested.connect(win._on_reset_databases)
    c.busy_changed.connect(win._set_busy)
    c.status_changed.connect(win._set_status)
    c.progress_changed.connect(win._update_progress)
    c.library_updated.connect(win._on_library_updated)
    c.sync_succeeded.connect(win._on_sync_succeeded)
    c.operation_failed.connect(win._show_error)
    r.changes_detected.connect(win._on_references_changed)


def shutdown_main_window(window: object, event: object) -> None:
    """Cancel running workers and close ``window`` immediately without blocking."""
    from typing import Any

    w: Any = window
    ev: Any = event
    w.hide()
    if w._controller.is_busy:
        w._controller.cancel_sync()
        w._controller.wait_for_idle(2000)
    if w.album_coordinator is not None:
        w.album_coordinator.shutdown(2000)
    w.backup_controller.shutdown(2000)
    w.people_controller.shutdown(2000)
    w._ref_checker.cancel_pending()
    w._ref_checker.wait_for_idle(1000)
    w.album_tab.shutdown()
    w.people_tab.shutdown()
    w.slideshow_tab.shutdown()
    w.preview_panel.shutdown()
    w._loader.shutdown(2000)
    ev.accept()
