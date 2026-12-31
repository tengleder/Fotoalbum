"""Factory configuring the virtualized :class:`QListView` and preview stack."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListView,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.timeline import date_at_fraction, index_for_fraction

from .gallery_delegate import PictureTileDelegate
from .gallery_model import PictureGalleryModel
from .single_picture_view import SinglePictureView
from .timeline_scrollbar import TimelineRailWidget


def sync_timeline_rail(
    list_view: QListView,
    model: PictureGalleryModel,
    pictures: tuple[PictureItem, ...],
    rail: TimelineRailWidget,
    scroll_value: int,
) -> None:
    """Sync the timeline rail position and red date marker with scrolling."""
    fraction = scroll_fraction(list_view, scroll_value)
    pic = model.picture_at(visible_anchor_row(list_view, -1))
    current_date = (
        pic.taken_at.date() if pic is not None else date_at_fraction(pictures, fraction)
    )
    rail.set_current_position(fraction, current_date)


def jump_view_to_fraction(
    list_view: QListView,
    model: PictureGalleryModel,
    fraction: float,
) -> None:
    """Scroll ``list_view`` to the item corresponding to ``fraction``."""
    row = index_for_fraction(model.rowCount(), fraction)
    list_view.scrollTo(model.index(row, 0), QListView.ScrollHint.PositionAtTop)


def visible_anchor_row(list_view: QListView, fallback: int = 0) -> int:
    """Return the top-left visible item row in ``list_view``, or ``fallback``."""
    index = list_view.indexAt(QPoint(16, 16))
    return index.row() if index.isValid() else fallback


def prefetch_bounds(center_row: int, total: int, radius: int = 24) -> tuple[int, int]:
    """Return ``(start, end)`` slice bounds centered around ``center_row``."""
    return max(0, center_row - radius), min(total, center_row + radius * 2)


def scroll_fraction(list_view: QListView, value: int) -> float:
    """Normalize a scrollbar ``value`` into ``[0.0, 1.0]``."""
    bar = list_view.verticalScrollBar()
    span = bar.maximum() - bar.minimum()
    return 0.0 if span <= 0 else (value - bar.minimum()) / span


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
    parent: QWidget,
    toolbar: QWidget,
    list_view: QListView,
    timeline_rail: TimelineRailWidget,
    single_view: SinglePictureView,
) -> tuple[QStackedLayout, QLabel]:
    """Assemble empty state (0), 4:3 overview+timeline (1), and viewer (2)."""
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
    stack.addWidget(single_view)

    root = QVBoxLayout(parent)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(6)
    root.addWidget(toolbar)
    root.addLayout(stack, stretch=1)
    return stack, empty_label
