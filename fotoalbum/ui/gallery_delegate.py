"""Custom delegate painting sizable 4:3 picture cards without reallocations."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QTransform
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

from .gallery_model import (
    CAPTION_DATE_ROLE,
    CAPTION_NAME_ROLE,
    FAVORITE_ROLE,
    IN_ALBUM_ROLE,
    PIXMAP_ROLE,
    ROTATION_ROLE,
    SAVED_MEMBER_ROLE,
)
from .styles import DEFAULT_FONT_POINT_SIZE, clamp_font_size

DEFAULT_TILE_WIDTH: int = 220
MIN_TILE_WIDTH: int = 160
MAX_TILE_WIDTH: int = 640
_PADDING = 8
_IMAGE_GAP = 6

_TileColors = tuple[str, str, int]
# Keys: mark style and whether the tile is also the current (selected) one.
_MARK_COLORS: dict[tuple[str, bool], _TileColors] = {
    ("add", False): ("#dcfce7", "#16a34a", 5),
    ("add", True): ("#bbf7d0", "#15803d", 5),
    ("remove", False): ("#fee2e2", "#dc2626", 5),
    ("remove", True): ("#fecaca", "#b91c1c", 5),
    ("saved", False): ("#fef3c7", "#b45309", 5),
    ("saved", True): ("#fde68a", "#92400e", 5),
}
_LABEL_COLORS: dict[str, str] = {"saved": "#92400e", "remove": "#b91c1c"}


def resolve_tile_mark(mark_mode: str, *, marked: bool, saved: bool) -> str | None:
    """Return the mark style of a tile, or ``None`` when it is unmarked.

    Args:
        mark_mode: ``"add"`` for picking and ``"remove"`` for deleting pictures.
        marked: Whether the picture is part of the current selection.
        saved: Whether the picture is already stored in the edited album.
    """
    if not saved:
        return mark_mode if marked else None
    return "saved" if marked else "remove"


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


def fit_rect(source: QSize, frame: QRect) -> QRect:
    """Return a centered rectangle fitting ``source`` strictly inside ``frame``."""
    if source.width() <= 0 or source.height() <= 0:
        return frame
    scaled = source.scaled(frame.size(), Qt.AspectRatioMode.KeepAspectRatio)
    dx = frame.left() + (frame.width() - scaled.width()) // 2
    dy = frame.top() + (frame.height() - scaled.height()) // 2
    return QRect(dx, dy, scaled.width(), scaled.height())


class PictureTileDelegate(QStyledItemDelegate):
    """Render each picture inside an exact 4:3 rectangle with zero cropping."""

    def __init__(
        self,
        tile_width: int = DEFAULT_TILE_WIDTH,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        *,
        mark_mode: str = "add",
    ) -> None:
        """Initialize delegate dimensions, font size, and mark style."""
        super().__init__()
        self._tile_width = max(MIN_TILE_WIDTH, min(MAX_TILE_WIDTH, tile_width))
        self._font_point_size = clamp_font_size(font_point_size)
        self._mark_mode = mark_mode
        self._saved_label, self._removed_label = "", ""

    def set_membership_labels(self, saved: str, removed: str) -> None:
        """Set localized texts for album pictures that are kept or removed."""
        self._saved_label, self._removed_label = saved, removed

    def set_tile_width(self, width: int) -> None:
        """Update the 4:3 image frame width."""
        self._tile_width = max(MIN_TILE_WIDTH, min(MAX_TILE_WIDTH, width))

    def set_font_point_size(self, point_size: int) -> None:
        """Update caption font size (clamped to 10–16 pt)."""
        self._font_point_size = clamp_font_size(point_size)

    def set_mark_mode(self, mark_mode: str) -> None:
        """Switch badge style between ``"add"`` (green ✓) and ``"remove"`` (red ✕)."""
        self._mark_mode = mark_mode

    def sizeHint(
        self,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QSize:
        """Return uniform 4:3 card dimensions for fast batched layout."""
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

        card_rect = option.rect.adjusted(3, 3, -3, -3)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        saved = bool(index.data(SAVED_MEMBER_ROLE))
        mark = resolve_tile_mark(
            self._mark_mode, marked=bool(index.data(IN_ALBUM_ROLE)), saved=saved
        )

        if mark is not None:
            bg, border, pen_width = _MARK_COLORS[mark, selected]
        elif selected:
            bg, border, pen_width = "#dbeafe", "#1d4ed8", 5
        elif hovered:
            bg, border, pen_width = "#f0f9ff", "#60a5fa", 2
        else:
            bg, border, pen_width = "#ffffff", "#e2e8f0", 1
        painter.setBrush(QColor(bg))
        painter.setPen(QPen(QColor(border), pen_width))
        painter.drawRoundedRect(card_rect, 7, 7)

        image_h = compute_image_height(self._tile_width)
        frame_rect = QRect(
            option.rect.left() + _PADDING,
            option.rect.top() + _PADDING,
            self._tile_width,
            image_h,
        )
        painter.fillRect(frame_rect, QColor("#eef2f7"))

        pixmap = index.data(PIXMAP_ROLE)
        if isinstance(pixmap, QPixmap) and not pixmap.isNull():
            rot = int(index.data(ROTATION_ROLE) or 0) % 360
            if rot != 0:
                pixmap = pixmap.transformed(
                    QTransform().rotate(rot),
                    Qt.TransformationMode.SmoothTransformation,
                )
            # Draw directly into the fitted rect without allocating scaled copies.
            painter.drawPixmap(fit_rect(pixmap.size(), frame_rect), pixmap)
        else:
            painter.setPen(QColor("#cbd5e0"))
            painter.drawRect(frame_rect.adjusted(0, 0, -1, -1))

        if saved and mark is not None:
            self._paint_membership_label(painter, option, frame_rect, mark)
        elif mark is not None:
            is_remove = mark == "remove"
            badge_size = 34
            badge_rect = QRect(
                frame_rect.right() - badge_size - 5,
                frame_rect.top() + 5,
                badge_size,
                badge_size,
            )
            painter.setBrush(QColor("#dc2626" if is_remove else "#15803d"))
            painter.setPen(QPen(QColor("#ffffff"), 2.5))
            painter.drawRoundedRect(badge_rect, 17, 17)
            badge_font = QFont(option.font)
            badge_font.setPointSize(16)
            badge_font.setBold(True)
            painter.setFont(badge_font)
            painter.drawText(
                badge_rect,
                Qt.AlignmentFlag.AlignCenter,
                "✕" if is_remove else "✓",
            )

        if bool(index.data(FAVORITE_ROLE)):
            fav_rect = QRect(frame_rect.left() + 5, frame_rect.top() + 5, 28, 28)
            painter.setBrush(QColor("#e11d48"))
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawRoundedRect(fav_rect, 14, 14)
            fav_font = QFont(option.font)
            fav_font.setPointSize(14)
            fav_font.setBold(True)
            painter.setFont(fav_font)
            painter.drawText(fav_rect, Qt.AlignmentFlag.AlignCenter, "♥")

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
        name_font.setBold(mark is not None or selected)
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

    def _paint_membership_label(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        frame_rect: QRect,
        mark: str,
    ) -> None:
        """Draw a text band, so the state is not conveyed by color alone."""
        text = f"✓ {self._saved_label}" if mark == "saved" else self._removed_label
        if mark == "remove":
            text = f"✕ {text}"
        font = QFont(option.font)
        font.setPointSize(min(self._font_point_size, 13))
        font.setBold(True)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        height = metrics.height() + 8
        band = QRect(
            frame_rect.left(),
            frame_rect.bottom() - height + 1,
            frame_rect.width(),
            height,
        )
        painter.fillRect(band, QColor(_LABEL_COLORS[mark]))
        painter.setPen(QColor("#ffffff"))
        painter.drawText(
            band,
            Qt.AlignmentFlag.AlignCenter,
            metrics.elidedText(text, Qt.TextElideMode.ElideRight, band.width() - 8),
        )
