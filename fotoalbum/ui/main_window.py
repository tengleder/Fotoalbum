"""Main desktop window coordinating Viewer, Albums, People, and Settings tabs."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow

from fotoalbum import __version__
from fotoalbum.application.album_service import AlbumService
from fotoalbum.application.config import DEFAULT_DATA_DIR, build_config
from fotoalbum.application.face_service import FaceLibraryService
from fotoalbum.application.metadata_service import PictureMetadataService
from fotoalbum.domain import protocols as proto
from fotoalbum.domain.models import DateRange, OrganizationSummary

from . import styles, viewer_deletion
from .album_coordinator import AlbumCoordinator
from .controller import LibraryController
from .help_dialog import show_about_dialog, show_help_dialog
from .i18n import Translator
from .main_window_layout import build_main_window_ui, connect_main_window_signals
from .reference_checker import ReferenceCheckCoordinator, folders_differ_from_saved
from .storage_switch import reset_window_databases, switch_window_storage
from .thumbnail_loader import AsyncThumbnailLoader
from .view_state import MainWindowState
from .window_lifecycle import attach_feature_controllers, shutdown_main_window


class MainWindow(QMainWindow):
    """Display the Fotoalbum desktop interface with color-coded tabs."""

    def __init__(
        self,
        controller: LibraryController,
        translator: Translator,
        loader: AsyncThumbnailLoader,
        *,
        settings_store: proto.SettingsStore | None = None,
        initial_font_size: int = styles.DEFAULT_FONT_POINT_SIZE,
        initial_data_dir: Path = DEFAULT_DATA_DIR,
        default_data_dir: Path = DEFAULT_DATA_DIR,
        initial_allow_deletion: bool = False,
        storage_switcher: proto.StorageBackendFactory | None = None,
        storage_resetter: proto.StorageBackendFactory | None = None,
        backup_service: proto.BackupService | None = None,
        catalog_installer: proto.CatalogInstaller | None = None,
        album_service: AlbumService | None = None,
        face_service: FaceLibraryService | None = None,
        metadata_service: PictureMetadataService | None = None,
    ) -> None:
        """Initialize widgets, persisted preferences, and signal bindings."""
        super().__init__()
        self.resize(1160, 780)
        self._controller, self._translator = controller, translator
        self._loader, self._settings_store = loader, settings_store
        self._font_point_size = styles.clamp_font_size(initial_font_size)
        self._data_dir, self._storage_switcher = initial_data_dir, storage_switcher
        self._storage_resetter = storage_resetter
        self._state, self._has_catalog_pictures = MainWindowState(), False
        self._ref_checker = ReferenceCheckCoordinator(controller, self)

        container, w = build_main_window_ui(
            self, translator, loader,
            initial_folders=controller.load_initial_folders(),
            initial_font_size=self._font_point_size,
            initial_data_dir=initial_data_dir, default_data_dir=default_data_dir,
            initial_allow_deletion=initial_allow_deletion,
            dialog_pause_callback=self._loader.set_background_paused,
        )  # fmt: skip
        self._container = container
        self.setCentralWidget(container)
        self.tabs, self.about_button = w.tabs, w.about_button
        self.help_button, self.quit_button = w.help_button, w.quit_button
        self.warning_banner, self.date_filter_bar = w.warning_banner, w.date_filter_bar
        self.viewer_bar, self.preview_panel = w.viewer_bar, w.preview_panel
        self.album_tab, self.people_tab, self.slideshow_tab, self.settings_tab = (
            w.album_tab, w.people_tab, w.slideshow_tab, w.settings_tab
        )  # fmt: skip
        s = w.settings_tab
        self.folder_panel, self.database_panel = s.folder_panel, s.database_panel
        self.folder_panel.recursive_checkbox.setChecked(controller.load_recursive())
        self.language_selector = s.language_selector
        self.font_size_spinbox = s.font_size_spinbox
        self.status_label, self.progress_bar = w.status_label, w.progress_bar
        self.cancel_sync_button = w.cancel_sync_button
        self._deletion = viewer_deletion.ViewerDeletionController(
            parent=self, controller=controller, loader=loader, translator=translator,
            viewer_bar=self.viewer_bar, preview_panel=self.preview_panel,
            settings_store=settings_store, initial_allowed=initial_allow_deletion,
            get_current_summary=self._current_viewer_summary,
            on_after_delete=self._after_pictures_deleted, on_status=self._set_status,
        )  # fmt: skip
        self.album_coordinator: AlbumCoordinator | None = None
        if album_service is not None:
            self.album_coordinator = AlbumCoordinator(
                parent_widget=self, album_service=album_service,
                controller=controller, loader=loader, translator=translator,
                viewer_bar=self.viewer_bar, album_tab=self.album_tab,
                get_font_size=lambda: self._font_point_size,
                on_status=self._set_status, on_error=self._show_error,
                on_viewer_source_changed=self._reload_viewer,
                progress_bar=self.progress_bar, cancel_button=self.cancel_sync_button,
            )  # fmt: skip
        (
            self.backup_controller, self.people_controller,
            self.slideshow_controller, self.favorites_controller,
            self.metadata_controller,
        ) = attach_feature_controllers(
            self, backup_service=backup_service, catalog_installer=catalog_installer,
            album_service=album_service, face_service=face_service,
            metadata_service=metadata_service,
        )  # fmt: skip
        connect_main_window_signals(
            self, w, self._deletion, controller, self._ref_checker
        )
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        """Refresh every visible widget, tab title, banner, and message."""
        t, tr = self._translator.t, self._translator
        keys = (
            "tab.pictures", "tab.albums", "tab.people", "tab.slideshow", "tab.settings"
        )  # fmt: skip
        self.setWindowTitle(f"{t('window.title')} {__version__}")
        for idx, k in enumerate(keys):
            self.tabs.setTabText(idx, t(k))
        self.about_button.setText(t("button.about"))
        self.help_button.setText(t("button.help"))
        self.quit_button.setText(t("button.quit"))
        self.cancel_sync_button.setText(t("button.cancel"))
        for w in (
            self.warning_banner, self.date_filter_bar, self.viewer_bar,
            self.preview_panel, self.album_tab, self.people_tab,
            self.slideshow_tab, self.settings_tab,
        ):  # fmt: skip
            w.retranslate_ui(tr)
        self.status_label.setText(self._state.render_status(tr))

    def set_font_point_size(self, point_size: int) -> None:
        """Apply and persist accessible UI font size (10–16 pt)."""
        self._font_point_size = styles.clamp_font_size(point_size)
        styles.apply_readable_font(self._container, self._font_point_size)
        self.preview_panel.set_font_point_size(self._font_point_size)
        self.album_tab.set_font_point_size(self._font_point_size)
        self.people_tab.set_font_point_size(self._font_point_size)
        self.slideshow_tab.set_font_point_size(self._font_point_size)
        self.progress_bar.setMinimumWidth(
            styles.progress_bar_min_width(self._font_point_size)
        )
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
        rec = self.folder_panel.recursive_checkbox.isChecked()
        selected = self.folder_panel.selected_folders()
        expected = (
            build_config(selected, recursive=rec).source_dirs
            if use_ui_folders
            else None
        )
        return self._ref_checker.start_check(expected_folders=expected, recursive=rec)

    def _on_language_changed(self, code: str) -> None:
        self._translator.set_language(code)
        if self._settings_store is not None:
            self._settings_store.save_language(code)
        self.retranslate_ui()

    def _after_pictures_deleted(self) -> None:
        self.slideshow_controller.refresh_all_dependent_tabs()
        self._reload_viewer()

    def _current_viewer_summary(self) -> OrganizationSummary:
        try:
            date_range: DateRange | None = self.date_filter_bar.current_range()
        except Exception:
            date_range = None
        if self.album_coordinator is not None:
            return self.album_coordinator.query_viewer_summary(date_range)
        return self._controller.service.query_library(date_range=date_range)

    def _reload_viewer(self) -> None:
        self._apply_summary(self._current_viewer_summary())

    def _on_date_filter_changed(self, bounds: object) -> None:
        viewer_deletion.apply_viewer_date_filter(
            bounds,
            album_coordinator=self.album_coordinator,
            controller=self._controller,
            on_apply=self._apply_summary,
            on_status=self._set_status,
            on_error=self._show_error,
        )

    def _on_tab_changed(self, index: int) -> None:
        self.tabs.setStyleSheet(styles.tab_widget_stylesheet(index))
        self.slideshow_controller.handle_tab_changed(index)
        if index == 1 and self.album_coordinator is not None:
            if not self.album_coordinator.is_subfolder_busy:
                self.album_coordinator.refresh()
            return
        if index == 2:
            if not self.people_controller.is_busy:
                self.people_controller.refresh()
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
        self.slideshow_controller.refresh_all_dependent_tabs()

    def _on_data_dir_changed(self, target_dir: object) -> None:
        switch_window_storage(self, target_dir)

    def _on_reset_databases(self) -> None:
        reset_window_databases(self)

    def _start_sync(self) -> None:
        viewer_deletion.start_window_sync(
            parent=self, translator=self._translator, folder_panel=self.folder_panel,
            date_filter_bar=self.date_filter_bar, controller=self._controller,
            ref_checker=self._ref_checker, album_coordinator=self.album_coordinator,
            on_status=self._set_status, on_error=self._show_error,
            is_backup_busy=self.backup_controller.is_busy,
            is_people_busy=self.people_controller.is_busy,
        )  # fmt: skip

    def _set_busy(self, busy: bool) -> None:
        self._loader.set_background_paused(busy)
        self.settings_tab.set_busy(busy)
        self.progress_bar.setVisible(busy)
        self.cancel_sync_button.setVisible(busy)
        if busy:
            viewer_deletion.apply_busy_state(
                self.progress_bar, self.folder_panel, self._translator,
                self._state.render_status(self._translator),
            )  # fmt: skip

    def _set_status(self, key: str, params: object) -> None:
        mapping = dict(params) if isinstance(params, dict) else None
        self._state.set_status(key, mapping)
        text = self._state.render_status(self._translator)
        self.status_label.setText(text)
        if self._controller.is_busy:
            self.folder_panel.progress_label.setText(text)

    def _update_progress(self, completed: int, total: int) -> None:
        viewer_deletion.apply_progress_update(
            self.progress_bar, self.folder_panel, self._translator,
            self._state.render_status(self._translator), completed, total,
        )  # fmt: skip

    def _apply_summary(self, result: OrganizationSummary) -> None:
        total, pic_n = result.total_catalog_count, result.picture_count
        count = total if total is not None else pic_n
        self._has_catalog_pictures = count > 0
        self.date_filter_bar.set_date_bounds(result.earliest_date, result.latest_date)
        self.date_filter_bar.set_selection_counts(pic_n, count)
        self.preview_panel.set_pictures(result.pictures, has_loaded=count > 0)

    def _on_library_updated(self, result: object) -> None:
        if isinstance(result, OrganizationSummary):
            ac = self.album_coordinator
            if ac is not None and ac.viewer_album_id is not None:
                self._reload_viewer()
                return
            self._apply_summary(result)

    def _show_error(self, error_key: str) -> None:
        self._state.set_error(error_key)
        self.status_label.setText(self._state.render_status(self._translator))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Cancel running workers and close immediately without blocking."""
        shutdown_main_window(self, event)
