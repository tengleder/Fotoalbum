"""Main desktop window coordinating Pictures tab, Settings tab, and Help."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow

from fotoalbum import __version__
from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.config import DEFAULT_DATA_DIR, build_config
from fotoalbum.domain.models import OrganizationSummary
from fotoalbum.domain.protocols import SettingsStore, StorageBackendFactory

from .album_coordinator import AlbumCoordinator
from .controller import LibraryController
from .help_dialog import show_about_dialog, show_help_dialog
from .i18n import Translator
from .main_window_layout import build_main_window_ui
from .reference_checker import ReferenceCheckCoordinator, folders_differ_from_saved
from .storage_switch import switch_storage_folder
from .styles import DEFAULT_FONT_POINT_SIZE, apply_readable_font, clamp_font_size
from .thumbnail_loader import AsyncThumbnailLoader
from .view_state import MainWindowState


class MainWindow(QMainWindow):
    """Display the Fotoalbum desktop interface with Pictures and Settings tabs."""

    def __init__(
        self,
        controller: LibraryController,
        translator: Translator,
        loader: AsyncThumbnailLoader,
        *,
        settings_store: SettingsStore | None = None,
        initial_font_size: int = DEFAULT_FONT_POINT_SIZE,
        initial_data_dir: Path = DEFAULT_DATA_DIR,
        default_data_dir: Path = DEFAULT_DATA_DIR,
        storage_switcher: StorageBackendFactory | None = None,
        album_service: AlbumService | None = None,
    ) -> None:
        """Initialize widgets, persisted preferences, and signal bindings."""
        super().__init__()
        self.resize(1160, 780)
        self._controller, self._translator = controller, translator
        self._loader, self._settings_store = loader, settings_store
        self._font_point_size = clamp_font_size(initial_font_size)
        self._data_dir, self._storage_switcher = initial_data_dir, storage_switcher
        self._state = MainWindowState()
        self._ref_checker = ReferenceCheckCoordinator(controller, self)
        self._has_catalog_pictures = False

        container, w = build_main_window_ui(
            self,
            translator,
            loader,
            initial_folders=controller.load_initial_folders(),
            initial_font_size=self._font_point_size,
            initial_data_dir=initial_data_dir,
            default_data_dir=default_data_dir,
            dialog_pause_callback=self._loader.set_background_paused,
        )
        self._container = container
        self.setCentralWidget(container)
        self.tabs, self.about_button, self.help_button = (
            w.tabs, w.about_button, w.help_button,
        )  # fmt: skip
        self.date_filter_bar, self.preview_panel = w.date_filter_bar, w.preview_panel
        self.quit_button, self.warning_banner = w.quit_button, w.warning_banner
        self.album_bar, self.album_tab, self.settings_tab = (
            w.album_bar, w.album_tab, w.settings_tab,
        )  # fmt: skip
        s = w.settings_tab
        self.folder_panel, self.database_panel = s.folder_panel, s.database_panel
        self.language_selector, self.font_size_spinbox = (
            s.language_selector, s.font_size_spinbox,
        )  # fmt: skip
        self.status_label, self.progress_bar = w.status_label, w.progress_bar
        self.album_coordinator: AlbumCoordinator | None = None
        if album_service is not None:
            self.album_coordinator = AlbumCoordinator(
                parent_widget=self, album_service=album_service,
                controller=controller, loader=loader, translator=translator,
                album_bar=self.album_bar, album_tab=self.album_tab,
                preview_panel=self.preview_panel, settings_store=settings_store,
                get_font_size=lambda: self._font_point_size,
                on_status=self._set_status, on_error=self._show_error,
                on_open_album_tab=lambda: self.tabs.setCurrentIndex(1),
            )  # fmt: skip
        self._connect_signals()
        self.retranslate_ui()

    def _connect_signals(self) -> None:
        self.about_button.clicked.connect(self.show_about)
        self.help_button.clicked.connect(self.show_help)
        self.quit_button.clicked.connect(self.close)
        self.folder_panel.load_requested.connect(self._start_sync)
        self.warning_banner.update_requested.connect(self._start_sync)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.date_filter_bar.filter_changed.connect(self._controller.apply_date_filter)
        self.settings_tab.language_changed.connect(self._on_language_changed)
        self.settings_tab.font_size_changed.connect(self.set_font_point_size)
        self.settings_tab.data_dir_changed.connect(self._on_data_dir_changed)
        self._controller.busy_changed.connect(self._set_busy)
        self._controller.status_changed.connect(self._set_status)
        self._controller.progress_changed.connect(self._update_progress)
        self._controller.library_updated.connect(self._on_library_updated)
        self._controller.sync_succeeded.connect(self._on_sync_succeeded)
        self._controller.operation_failed.connect(self._show_error)
        self._ref_checker.changes_detected.connect(self._on_references_changed)

    def retranslate_ui(self) -> None:
        """Refresh every visible widget, tab title, banner, and message."""
        t, tr = self._translator.t, self._translator
        self.setWindowTitle(f"{t('window.title')} {__version__}")
        for idx, k in enumerate(("tab.pictures", "tab.albums", "tab.settings")):
            self.tabs.setTabText(idx, t(k))
        self.about_button.setText(t("button.about"))
        self.help_button.setText(t("button.help"))
        self.quit_button.setText(t("button.quit"))
        for w in (
            self.warning_banner, self.date_filter_bar, self.album_bar,
            self.preview_panel, self.album_tab, self.settings_tab,
        ):  # fmt: skip
            w.retranslate_ui(tr)
        self.status_label.setText(self._state.render_status(tr))

    def set_font_point_size(self, point_size: int) -> None:
        """Apply and persist accessible UI font size (10–16 pt)."""
        self._font_point_size = clamp_font_size(point_size)
        apply_readable_font(self._container, self._font_point_size)
        self.preview_panel.set_font_point_size(self._font_point_size)
        self.album_tab.set_font_point_size(self._font_point_size)
        if self._settings_store is not None:
            self._settings_store.save_font_size(self._font_point_size)

    def show_about(self) -> None:
        """Open the localized About dialog with license and author details."""
        show_about_dialog(self, self._translator)

    def show_help(self) -> None:
        """Open the localized plain-language help dialog."""
        show_help_dialog(self, self._translator)

    def check_references_async(self, *, use_ui_folders: bool = False) -> bool:
        """Start a background comparison between disk references and catalog."""
        recursive = self.folder_panel.recursive_checkbox.isChecked()
        expected = (
            build_config(
                self.folder_panel.selected_folders(), recursive=recursive
            ).source_dirs
            if use_ui_folders
            else None
        )
        return self._ref_checker.start_check(
            expected_folders=expected, recursive=recursive
        )

    def _on_language_changed(self, code: str) -> None:
        self._translator.set_language(code)
        if self._settings_store is not None:
            self._settings_store.save_language(code)
        self.retranslate_ui()

    def _on_tab_changed(self, index: int) -> None:
        if index == 1 and self.album_coordinator is not None:
            self.album_coordinator.refresh()
            return
        if index != 0 or self._controller.is_busy or not self._has_catalog_pictures:
            return
        if folders_differ_from_saved(
            self.folder_panel.selected_folders(), self._controller.saved_folders()
        ):
            self.check_references_async(use_ui_folders=True)

    def _on_references_changed(self, result: object) -> None:
        self._ref_checker.present_changes(
            self, result, self._translator, self.warning_banner,
            on_accept=self._start_sync,
            on_warning_status=lambda: self._set_status("status.originals_warning", {}),
        )  # fmt: skip

    def _on_sync_succeeded(self) -> None:
        self._ref_checker.reset_dismissed()
        self.warning_banner.setVisible(False)
        if self.album_coordinator is not None:
            self.album_coordinator.refresh()

    def _on_data_dir_changed(self, target_dir: object) -> None:
        outcome = switch_storage_folder(
            target_dir,
            current_dir=self._data_dir,
            storage_switcher=self._storage_switcher,
            font_point_size=self._font_point_size,
            language=self._translator.language,
            date_filter_bar=self.date_filter_bar,
            loader=self._loader,
            controller=self._controller,
            folder_panel=self.folder_panel,
            database_panel=self.database_panel,
            album_coordinator=self.album_coordinator,
        )
        if outcome is None:
            return
        if outcome.error_key is not None:
            self._show_error(outcome.error_key)
            return
        self._data_dir = outcome.new_dir or self._data_dir
        if outcome.backend is None:
            return
        self._ref_checker.cancel_pending()
        self._ref_checker.reset_dismissed()
        self.warning_banner.setVisible(False)
        self._settings_store = outcome.backend.settings_store
        if outcome.status_key is not None:
            self._set_status(outcome.status_key, outcome.status_params)
        if outcome.summary is not None and outcome.summary.picture_count > 0:
            self.check_references_async()

    def _start_sync(self) -> None:
        cfg = build_config(
            self.folder_panel.selected_folders(),
            recursive=self.folder_panel.recursive_checkbox.isChecked(),
        )
        try:
            date_range = self.date_filter_bar.current_range()
        except Exception:
            self._show_error("error.invalid_date_range")
            return
        self._ref_checker.cancel_pending()
        self._controller.start_sync(cfg, date_range=date_range)

    def _set_busy(self, busy: bool) -> None:
        self._loader.set_background_paused(busy)
        self.settings_tab.set_busy(busy)
        self.progress_bar.setVisible(busy)
        if busy:
            fmt = self._translator.t("progress.scanning")
            status = self._state.render_status(self._translator)
            self.progress_bar.setRange(0, 0)
            self.progress_bar.setFormat(fmt)
            self.folder_panel.set_progress(0, 0, status, fmt)

    def _set_status(self, key: str, params: object) -> None:
        mapping = dict(params) if isinstance(params, dict) else None
        self._state.set_status(key, mapping)
        text = self._state.render_status(self._translator)
        self.status_label.setText(text)
        if self._controller.is_busy:
            self.folder_panel.progress_label.setText(text)

    def _update_progress(self, completed: int, total: int) -> None:
        status, t = self._state.render_status(self._translator), self._translator.t
        if total <= 0:
            fmt = (
                t("progress.scanning_count", count=completed)
                if completed > 0
                else t("progress.scanning")
            )
            self.progress_bar.setRange(0, 0)
            self.progress_bar.setFormat(fmt)
            self.folder_panel.set_progress(0, 0, status, fmt)
            return
        pct = int((completed * 100) / total)
        fmt = t("progress.indexing", completed=completed, total=total, percent=pct)
        self.progress_bar.setRange(0, total)
        self.progress_bar.setValue(completed)
        self.progress_bar.setFormat(fmt)
        self.folder_panel.set_progress(completed, total, status, fmt)

    def _on_library_updated(self, result: object) -> None:
        if not isinstance(result, OrganizationSummary):
            return
        total, pic_n = result.total_catalog_count, result.picture_count
        count = total if total is not None else pic_n
        self._has_catalog_pictures = count > 0
        self.date_filter_bar.set_date_bounds(result.earliest_date, result.latest_date)
        self.date_filter_bar.set_selection_counts(pic_n, count)
        self.preview_panel.set_pictures(result.pictures, has_loaded=count > 0)

    def _show_error(self, error_key: str) -> None:
        self._state.set_error(error_key)
        self.status_label.setText(self._state.render_status(self._translator))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Block close during sync and shut down background workers cleanly."""
        if self._controller.is_busy:
            self._state.set_status("status.wait_before_close")
            self.status_label.setText(self._state.render_status(self._translator))
            event.ignore()
            return
        self.hide()
        self._ref_checker.cancel_pending()
        self._ref_checker.wait_for_idle(1000)
        self.album_tab.shutdown()
        self.preview_panel.shutdown()
        self._loader.shutdown(2000)
        event.accept()
