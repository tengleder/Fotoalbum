"""Factory configuring the virtualized :class:`QListView` for gallery mode."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListView, QStackedLayout, QWidget

from .gallery_delegate import PictureTileDelegate
from .gallery_model import PictureGalleryModel
from .timeline_scrollbar import TimelineRailWidget


def create_gallery_list_view(
    model: PictureGalleryModel,
    delegate: PictureTileDelegate,
) -> QListView:
    """Return a batched, uniform-size icon-mode list view for up to 45k items."""
    list_view = QListView()
    list_view.setModel(model)
    list_view.setItemDelegate(delegate)
    list_view.setViewMode(QListView.ViewMode.IconMode)
    list_view.setResizeMode(QListView.ResizeMode.Adjust)
    list_view.setMovement(QListView.Movement.Static)
    list_view.setUniformItemSizes(True)
    list_view.setLayoutMode(QListView.LayoutMode.Batched)
    list_view.setBatchSize(200)
    list_view.setSpacing(10)
    list_view.setMouseTracking(True)
    list_view.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
    return list_view


def build_preview_stack(
    list_view: QListView,
    timeline_rail: TimelineRailWidget,
) -> tuple[QStackedLayout, QLabel]:
    """Assemble the empty-state label and gallery+timeline stacked layout."""
    empty_label = QLabel()
    empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    empty_label.setWordWrap(True)

    gallery_row = QWidget()
    gallery_layout = QHBoxLayout(gallery_row)
    gallery_layout.setContentsMargins(0, 0, 0, 0)
    gallery_layout.setSpacing(0)
    gallery_layout.addWidget(list_view, stretch=1)
    gallery_layout.addWidget(timeline_rail)

    stack = QStackedLayout()
    stack.addWidget(empty_label)
    stack.addWidget(gallery_row)
    return stack, empty_label
