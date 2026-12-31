"""Main desktop window coordinating Pictures tab, Settings tab, and Help."""

from __future__ import annotations

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QTabWidget,
)

from fotoalbum.application.config import build_config
from fotoalbum.domain.models import OrganizationSummary
from fotoalbum.domain.protocols import SettingsStore, ThumbnailProvider

from .controller import LibraryController
from .date_filter_bar import DateFilterBar
from .folder_bar import FolderSelectionPanel
from .help_dialog import show_help_dialog
from .i18n import Translator
from .main_window_layout import build_main_window_ui
from .preview_panel import PicturePreviewPanel
from .settings_tab import SettingsTab
from .styles import DEFAULT_FONT_POINT_SIZE, apply_readable_font, clamp_font_size
from .thumbnail_loader import AsyncThumbnailLoader
from .view_state import MainWindowState


class MainWindow(QMainWindow):
    """Display the Fotoalbum desktop interface with Pictures and Settings tabs."""

    def __init__(
        self,
        controller: LibraryController,
        translator: Translator,
        provider: ThumbnailProvider,
        loader: AsyncThumbnailLoader,
        *,
        settings_store: SettingsStore | None = None,
        initial_font_size: int = DEFAULT_FONT_POINT_SIZE,
    ) -> None:
        """Initialize widgets, persisted preferences, and signal bindings."""
        super().__init__()
        self.resize(1160, 780)
        self._controller = controller
        self._translator = translator
        self._loader = loader
        self._settings_store = settings_store
        self._font_point_size = clamp_font_size(initial_font_size)
        self._state = MainWindowState()

        container, widgets = build_main_window_ui(
            self,
            translator,
            provider,
            loader,
            initial_folders=controller.load_initial_folders(),
            initial_font_size=self._font_point_size,
        )
        self._container = container
        self.setCentralWidget(container)

        self.tabs: QTabWidget = widgets.tabs
        self.help_button: QPushButton = widgets.help_button
        self.quit_button: QPushButton = widgets.quit_button
        self.date_filter_bar: DateFilterBar = widgets.date_filter_bar
        self.preview_panel: PicturePreviewPanel = widgets.preview_panel
        self.settings_tab: SettingsTab = widgets.settings_tab
        self.folder_panel: FolderSelectionPanel = widgets.settings_tab.folder_panel
        self.language_selector = widgets.settings_tab.language_selector
        self.font_size_spinbox = widgets.settings_tab.font_size_spinbox
        self.status_label: QLabel = widgets.status_label
        self.progress_bar: QProgressBar = widgets.progress_bar

        self._connect_signals()
        self.retranslate_ui()

    def _connect_signals(self) -> None:
        self.help_button.clicked.connect(self.show_help)
        self.quit_button.clicked.connect(self.close)
        self.folder_panel.load_requested.connect(self._start_sync)
        self.date_filter_bar.filter_changed.connect(self._controller.apply_date_filter)
        self.settings_tab.language_changed.connect(self._on_language_changed)
        self.settings_tab.font_size_changed.connect(self.set_font_point_size)

        self._controller.busy_changed.connect(self._set_busy)
        self._controller.status_changed.connect(self._set_status)
        self._controller.progress_changed.connect(self._update_progress)
        self._controller.library_updated.connect(self._on_library_updated)
        self._controller.operation_failed.connect(self._show_error)

    def retranslate_ui(self) -> None:
        """Refresh every visible widget, tab title, and message."""
        t = self._translator.t
        self.setWindowTitle(t("window.title"))
        self.tabs.setTabText(0, t("tab.pictures"))
        self.tabs.setTabText(1, t("tab.settings"))
        self.help_button.setText(t("button.help"))
        self.quit_button.setText(t("button.quit"))
        self.date_filter_bar.retranslate_ui(self._translator)
        self.preview_panel.retranslate_ui(self._translator)
        self.settings_tab.retranslate_ui(self._translator)
        self.status_label.setText(self._state.render_status(self._translator))

    def set_font_point_size(self, point_size: int) -> None:
        """Apply and persist accessible UI font size (10–16 pt)."""
        clamped = clamp_font_size(point_size)
        self._font_point_size = clamped
        apply_readable_font(self._container, clamped)
        self.preview_panel.set_font_point_size(clamped)
        if self._settings_store is not None:
            self._settings_store.save_font_size(clamped)

    def show_help(self) -> None:
        """Open the localized plain-language help dialog."""
        show_help_dialog(self, self._translator)

    def _on_language_changed(self, code: str) -> None:
        self._translator.set_language(code)
        if self._settings_store is not None:
            self._settings_store.save_language(code)
        self.retranslate_ui()

    def _start_sync(self) -> None:
        config = build_config(
            self.folder_panel.selected_folders(),
            recursive=self.folder_panel.recursive_checkbox.isChecked(),
        )
        try:
            date_range = self.date_filter_bar.current_range()
        except Exception:
            self._show_error("error.invalid_date_range")
            return
        self._controller.start_sync(config, date_range=date_range)

    def _set_busy(self, busy: bool) -> None:
        self.folder_panel.set_busy(busy)
        self.progress_bar.setVisible(busy)
        if busy:
            self.progress_bar.setRange(0, 0)

    def _set_status(self, key: str, params: object) -> None:
        mapping = dict(params) if isinstance(params, dict) else None
        self._state.set_status(key, mapping)
        self.status_label.setText(self._state.render_status(self._translator))

    def _update_progress(self, completed: int, total: int) -> None:
        if total <= 0:
            self.progress_bar.setRange(0, 0)
            return
        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(completed)

    def _on_library_updated(self, result: object) -> None:
        if not isinstance(result, OrganizationSummary):
            return
        total = (
            result.total_catalog_count
            if result.total_catalog_count is not None
            else result.picture_count
        )
        self.date_filter_bar.set_date_bounds(result.earliest_date, result.latest_date)
        self.date_filter_bar.set_selection_counts(result.picture_count, total)
        self.preview_panel.set_pictures(result.pictures, has_loaded=True)

    def _show_error(self, error_key: str) -> None:
        self._state.set_error(error_key)
        self.status_label.setText(self._state.render_status(self._translator))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Block close during sync and shut down thumbnail workers cleanly."""
        if self._controller.is_busy:
            self._state.set_status("status.wait_before_close")
            self.status_label.setText(self._state.render_status(self._translator))
            event.ignore()
            return
        self._loader.shutdown()
        event.accept()
