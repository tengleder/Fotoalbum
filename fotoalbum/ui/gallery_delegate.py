"""Custom delegate painting sizable 4:3 or full-window picture cards."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

from .gallery_model import CAPTION_DATE_ROLE, CAPTION_NAME_ROLE, PIXMAP_ROLE
from .styles import DEFAULT_FONT_POINT_SIZE, clamp_font_size

DEFAULT_TILE_WIDTH: int = 220
MIN_TILE_WIDTH: int = 160
MAX_TILE_WIDTH: int = 360
_PADDING = 8
_IMAGE_GAP = 6


def compute_image_height(tile_width: int) -> int:
    """Return the exact 4:3 image frame height for ``tile_width``."""
    return round(tile_width * 3 / 4)


def compute_caption_height(font_point_size: int = DEFAULT_FONT_POINT_SIZE) -> int:
    """Return vertical space needed for two caption lines at ``font_point_size``."""
    pt = clamp_font_size(font_point_size)
    return max(44, round(pt * 4.2))


def compute_card_size(
    tile_width: int,
    font_point_size: int = DEFAULT_FONT_POINT_SIZE,
) -> QSize:
    """Return full 4:3 card dimensions including padding and caption area."""
    image_height = compute_image_height(tile_width)
    caption_h = compute_caption_height(font_point_size)
    return QSize(
        tile_width + _PADDING * 2,
        image_height + caption_h + _PADDING * 2 + _IMAGE_GAP,
    )


class PictureTileDelegate(QStyledItemDelegate):
    """Render each picture inside a 4:3 or full-window frame with zero cropping."""

    def __init__(
        self,
        tile_width: int = DEFAULT_TILE_WIDTH,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
    ) -> None:
        """Initialize delegate dimensions and font size."""
        super().__init__()
        self._tile_width = max(MIN_TILE_WIDTH, min(MAX_TILE_WIDTH, tile_width))
        self._font_point_size = clamp_font_size(font_point_size)
        self._full_viewport_size: QSize | None = None

    def set_tile_width(self, width: int) -> None:
        """Update the 4:3 image frame width."""
        self._tile_width = max(MIN_TILE_WIDTH, min(MAX_TILE_WIDTH, width))

    def set_font_point_size(self, point_size: int) -> None:
        """Update caption font size (clamped to 10–16 pt)."""
        self._font_point_size = clamp_font_size(point_size)

    def set_full_viewport_size(self, viewport_size: QSize | None) -> None:
        """Switch between 4:3 grid cards and full-preview-window cards."""
        self._full_viewport_size = viewport_size

    def image_frame_size(self) -> QSize:
        """Return the inner image drawing box size for the active mode."""
        if self._full_viewport_size is not None:
            caption_h = compute_caption_height(self._font_point_size)
            width = max(120, self._full_viewport_size.width() - _PADDING * 2 - 12)
            height = max(
                90,
                self._full_viewport_size.height()
                - caption_h
                - _PADDING * 2
                - _IMAGE_GAP
                - 12,
            )
            return QSize(width, height)
        return QSize(self._tile_width, compute_image_height(self._tile_width))

    def sizeHint(
        self,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QSize:
        """Return uniform card dimensions for fast batched layout."""
        if self._full_viewport_size is not None:
            width = max(140, self._full_viewport_size.width() - 8)
            height = max(140, self._full_viewport_size.height() - 8)
            return QSize(width, height)
        return compute_card_size(self._tile_width, self._font_point_size)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        """Paint the bordered card, fitted picture, filename, and date."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        card_rect = option.rect.adjusted(2, 2, -2, -2)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)

        painter.setBrush(QColor("#ebf8ff" if selected else "#ffffff"))
        border = "#2b6cb0" if selected else "#90cdf4" if hovered else "#e2e8f0"
        painter.setPen(QPen(QColor(border), 2 if selected else 1))
        painter.drawRoundedRect(card_rect, 6, 6)

        frame_size = self.image_frame_size()
        frame_rect = QRect(
            option.rect.left() + (option.rect.width() - frame_size.width()) // 2,
            option.rect.top() + _PADDING,
            frame_size.width(),
            frame_size.height(),
        )
        painter.fillRect(frame_rect, QColor("#eef2f7"))

        pixmap = index.data(PIXMAP_ROLE)
        if isinstance(pixmap, QPixmap) and not pixmap.isNull():
            scaled = pixmap.scaled(
                frame_rect.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            dx = frame_rect.left() + (frame_rect.width() - scaled.width()) // 2
            dy = frame_rect.top() + (frame_rect.height() - scaled.height()) // 2
            painter.drawPixmap(dx, dy, scaled)
        else:
            painter.setPen(QColor("#cbd5e0"))
            painter.drawRect(frame_rect.adjusted(0, 0, -1, -1))

        caption_top = frame_rect.bottom() + _IMAGE_GAP + 1
        caption_h = compute_caption_height(self._font_point_size)
        name_h = caption_h // 2 + 2
        date_h = caption_h - name_h
        name_rect = QRect(frame_rect.left(), caption_top, frame_rect.width(), name_h)
        date_rect = QRect(
            frame_rect.left(), caption_top + name_h, frame_rect.width(), date_h
        )

        name_font = QFont(option.font)
        name_font.setPointSize(self._font_point_size)
        painter.setFont(name_font)
        painter.setPen(QColor("#1a202c"))
        elided = painter.fontMetrics().elidedText(
            str(index.data(CAPTION_NAME_ROLE) or ""),
            Qt.TextElideMode.ElideMiddle,
            name_rect.width(),
        )
        painter.drawText(name_rect, Qt.AlignmentFlag.AlignCenter, elided)

        date_font = QFont(option.font)
        date_font.setPointSize(max(9, self._font_point_size - 1))
        painter.setFont(date_font)
        painter.setPen(QColor("#4a5568"))
        date_text = str(index.data(CAPTION_DATE_ROLE) or "")
        painter.drawText(date_rect, Qt.AlignmentFlag.AlignCenter, date_text)

        painter.restore()
