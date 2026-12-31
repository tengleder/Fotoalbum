"""Sizable 4:3 and full-window preview grid paired with Year/Month timeline."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QPoint, QSize, Signal
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QListView, QVBoxLayout, QWidget

from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.protocols import ThumbnailProvider
from fotoalbum.domain.timeline import (
    build_timeline_ticks,
    date_at_fraction,
    index_for_fraction,
)

from .gallery_delegate import (
    DEFAULT_TILE_WIDTH,
    PictureTileDelegate,
    compute_card_size,
)
from .gallery_model import PictureGalleryModel
from .gallery_view_factory import build_preview_stack, create_gallery_list_view
from .i18n import Translator
from .preview_toolbar import PreviewToolbar
from .styles import DEFAULT_FONT_POINT_SIZE, clamp_font_size
from .thumbnail_loader import AsyncThumbnailLoader
from .timeline_scrollbar import TimelineRailWidget


class PicturePreviewPanel(QWidget):
    """Display latest-first 4:3 thumbnails or full-window images with timeline."""

    picture_clicked = Signal(object)

    def __init__(
        self,
        provider: ThumbnailProvider,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        *,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the preview toolbar, virtualized grid, and timeline rail."""
        super().__init__(parent)
        self._translator = translator
        self._font_point_size = clamp_font_size(font_point_size)
        self._tile_width = DEFAULT_TILE_WIDTH
        self._full_window_mode = False
        self._has_loaded_once = False
        self._pictures: tuple[PictureItem, ...] = ()
        self._model = PictureGalleryModel(
            provider, loader, language=translator.language
        )
        self._delegate = PictureTileDelegate(DEFAULT_TILE_WIDTH, self._font_point_size)
        self.toolbar: PreviewToolbar = PreviewToolbar(translator)
        self.smaller_button = self.toolbar.smaller_button
        self.full_window_button = self.toolbar.full_window_button

        self.list_view: QListView = create_gallery_list_view(
            self._model, self._delegate
        )

        self.timeline_rail: TimelineRailWidget = TimelineRailWidget(translator)
        self.timeline_rail.set_font_point_size(self._font_point_size)
        self._stack, self.empty_label = build_preview_stack(
            self.list_view, self.timeline_rail
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)
        root.addWidget(self.toolbar)
        root.addLayout(self._stack, stretch=1)

        self._connect_signals()
        self._apply_card_geometry()
        self.retranslate_ui(translator)

    def _connect_signals(self) -> None:
        self.toolbar.tile_width_changed.connect(self.set_tile_width)
        self.toolbar.full_window_toggled.connect(self.set_full_window)
        self.list_view.clicked.connect(self._on_item_clicked)
        self.list_view.verticalScrollBar().valueChanged.connect(
            self._sync_rail_from_scrollbar
        )
        self.timeline_rail.fraction_selected.connect(self._jump_to_fraction)

    @property
    def is_full_window(self) -> bool:
        """Return ``True`` when full-preview-window sizing mode is active."""
        return self._full_window_mode

    def set_pictures(
        self,
        pictures: tuple[PictureItem, ...],
        *,
        has_loaded: bool = True,
    ) -> None:
        """Display ``pictures`` (newest first) and rebuild Year/Month ticks."""
        self._has_loaded_once = has_loaded
        self._pictures = pictures
        self._model.set_pictures(pictures)
        dates = tuple(p.taken_at.date() for p in pictures)
        self.timeline_rail.set_timeline_data(build_timeline_ticks(pictures), dates)
        self.list_view.scrollToTop()
        self._stack.setCurrentIndex(1 if pictures else 0)
        self._update_empty_and_count()

    def set_tile_width(self, width: int) -> None:
        """Set 4:3 thumbnail card width and exit full-window mode."""
        self._tile_width = width
        self._full_window_mode = False
        self._apply_card_geometry()

    def set_full_window(self, enabled: bool) -> None:
        """Toggle fitting one sharp picture across the entire preview window."""
        self._full_window_mode = enabled
        self._apply_card_geometry()

    def set_font_point_size(self, point_size: int) -> None:
        """Scale caption height and timeline rail typography."""
        self._font_point_size = clamp_font_size(point_size)
        self._delegate.set_font_point_size(self._font_point_size)
        self.timeline_rail.set_font_point_size(self._font_point_size)
        self._apply_card_geometry()

    def _apply_card_geometry(self) -> None:
        if self._full_window_mode:
            vp = self.list_view.viewport().size()
            vp_size = QSize(max(320, vp.width()), max(260, vp.height()))
            self._delegate.set_full_viewport_size(vp_size)
            self._model.set_full_target_size(self._delegate.image_frame_size())
            self.list_view.setSpacing(4)
            self.list_view.setGridSize(vp_size)
        else:
            self._delegate.set_full_viewport_size(None)
            self._model.set_full_target_size(None)
            self._delegate.set_tile_width(self._tile_width)
            self.list_view.setSpacing(10)
            self.list_view.setGridSize(
                compute_card_size(self._tile_width, self._font_point_size)
            )
        self.list_view.doItemsLayout()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        """Refit full-window card size when the user resizes the window."""
        super().resizeEvent(event)
        if self._full_window_mode:
            self._apply_card_geometry()

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh toolbar, localized dates, month ticks, and empty text."""
        self._translator = translator
        self.toolbar.retranslate_ui(translator)
        self._model.set_language(translator.language)
        self.timeline_rail.set_translator(translator)
        self._update_empty_and_count()

    def _update_empty_and_count(self) -> None:
        count = self._model.rowCount()
        self.toolbar.set_count_text(self._translator.t("preview.count", count=count))
        key = "preview.no_matches" if self._has_loaded_once else "preview.empty"
        self.empty_label.setText(self._translator.t(key))

    def _sync_rail_from_scrollbar(self, value: int) -> None:
        bar = self.list_view.verticalScrollBar()
        span = bar.maximum() - bar.minimum()
        fraction = 0.0 if span <= 0 else (value - bar.minimum()) / span
        idx = self.list_view.indexAt(QPoint(16, 16))
        pic = self._model.picture_at(idx.row()) if idx.isValid() else None
        current_date = (
            pic.taken_at.date()
            if pic is not None
            else date_at_fraction(self._pictures, fraction)
        )
        self.timeline_rail.set_current_position(fraction, current_date)

    def _jump_to_fraction(self, fraction: float) -> None:
        row = index_for_fraction(self._model.rowCount(), fraction)
        self.list_view.scrollTo(
            self._model.index(row, 0), QListView.ScrollHint.PositionAtTop
        )

    def _on_item_clicked(self, index: QModelIndex) -> None:
        picture = self._model.picture_at(index.row())
        if picture is not None:
            self.picture_clicked.emit(picture)
