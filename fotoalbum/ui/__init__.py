"""PySide6 desktop presentation layer for Fotoalbum."""

from __future__ import annotations

from .controller import LibraryController
from .date_filter_bar import DateFilterBar
from .folder_bar import FolderSelectionPanel
from .full_image_loader import (
    AsyncOriginalLoader,
    load_fitted_pixmap,
    load_original_qimage,
)
from .gallery_delegate import PictureTileDelegate
from .gallery_model import PictureGalleryModel
from .help_dialog import show_help_dialog
from .i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, Translator
from .main_window import MainWindow
from .main_window_layout import MainWindowWidgets
from .preview_panel import PicturePreviewPanel
from .preview_toolbar import PreviewToolbar
from .settings_tab import SettingsTab
from .single_picture_view import SinglePictureView
from .thumbnail_loader import AsyncThumbnailLoader
from .timeline_scrollbar import TimelineRailWidget
from .view_state import MainWindowState
from .worker import TaskWorker

__all__ = [
    "DEFAULT_LANGUAGE",
    "SUPPORTED_LANGUAGES",
    "AsyncOriginalLoader",
    "AsyncThumbnailLoader",
    "DateFilterBar",
    "FolderSelectionPanel",
    "LibraryController",
    "MainWindow",
    "MainWindowState",
    "MainWindowWidgets",
    "PictureGalleryModel",
    "PicturePreviewPanel",
    "PictureTileDelegate",
    "PreviewToolbar",
    "SettingsTab",
    "SinglePictureView",
    "TaskWorker",
    "TimelineRailWidget",
    "Translator",
    "load_fitted_pixmap",
    "load_original_qimage",
    "show_help_dialog",
]
