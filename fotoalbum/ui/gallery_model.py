"""Virtualized Qt list model for large date-sorted picture collections."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

from PySide6.QtCore import QAbstractListModel, QModelIndex, QPersistentModelIndex, Qt
from PySide6.QtGui import QImage, QPixmap

from fotoalbum.domain.metadata_models import normalize_rotation_deg
from fotoalbum.domain.models import PictureItem

from .thumbnail_loader import AsyncThumbnailLoader, make_thumbnail_key

PICTURE_ROLE = int(Qt.ItemDataRole.UserRole) + 1
PIXMAP_ROLE = int(Qt.ItemDataRole.UserRole) + 2
CAPTION_NAME_ROLE = int(Qt.ItemDataRole.UserRole) + 3
CAPTION_DATE_ROLE = int(Qt.ItemDataRole.UserRole) + 4
IN_ALBUM_ROLE = int(Qt.ItemDataRole.UserRole) + 5
FAVORITE_ROLE = int(Qt.ItemDataRole.UserRole) + 6
ROTATION_ROLE = int(Qt.ItemDataRole.UserRole) + 7
SAVED_MEMBER_ROLE = int(Qt.ItemDataRole.UserRole) + 8

_MAX_MEMORY_PIXMAPS = 1000


def format_picture_date(picture: PictureItem, language: str) -> str:
    """Format a picture's capture date according to the active UI language."""
    if language == "de":
        return picture.taken_at.strftime("%d.%m.%Y")
    return picture.taken_at.strftime("%Y-%m-%d")


class PictureGalleryModel(QAbstractListModel):
    """Expose up to 45,000+ pictures with zero UI-thread disk I/O."""

    def __init__(
        self,
        loader: AsyncThumbnailLoader,
        *,
        language: str = "de",
        max_cache_items: int = _MAX_MEMORY_PIXMAPS,
    ) -> None:
        """Initialize the model with an asynchronous multi-core loader."""
        super().__init__()
        self._loader = loader
        self._language = language
        self._max_cache_items = max(1, max_cache_items)
        self._pictures: tuple[PictureItem, ...] = ()
        self._album_member_ids: frozenset[int] = frozenset()
        self._saved_member_ids: frozenset[int] = frozenset()
        self._favorite_ids: frozenset[int] = frozenset()
        self._rotations: dict[int, int] = {}
        self._rows_by_key: dict[str, list[int]] = {}
        self._large_index: tuple[tuple[PictureItem, ...], dict[str, list[int]]] = (
            (),
            {},
        )
        self._pixmaps: OrderedDict[str, QPixmap] = OrderedDict()
        self._loader.thumbnail_ready.connect(self._on_thumbnail_ready)

    def rowCount(
        self,
        parent: QModelIndex | QPersistentModelIndex = QModelIndex(),  # noqa: B008
    ) -> int:
        """Return the number of pictures in the active view."""
        return 0 if parent.isValid() else len(self._pictures)

    def set_pictures(self, pictures: tuple[PictureItem, ...]) -> None:
        """Replace displayed pictures and rebuild reverse lookup keys."""
        self.beginResetModel()
        self._pictures = pictures
        self._rows_by_key = self._index_rows(pictures)
        self.endResetModel()

    def _index_rows(self, pictures: tuple[PictureItem, ...]) -> dict[str, list[int]]:
        """Return rows by thumbnail key; the index of the whole library is kept."""
        known, rows_by_key = self._large_index
        if pictures is known:
            return rows_by_key
        rows_by_key = {}
        for row, picture in enumerate(pictures):
            rows_by_key.setdefault(make_thumbnail_key(picture), []).append(row)
        if len(pictures) >= len(known) // 2:
            self._large_index = (pictures, rows_by_key)
        return rows_by_key

    def set_language(self, language: str) -> None:
        """Switch date formatting language and refresh visible captions."""
        if self._language == language:
            return
        self._language = language
        if self._pictures:
            top = self.index(0, 0)
            bottom = self.index(len(self._pictures) - 1, 0)
            self.dataChanged.emit(top, bottom, [CAPTION_DATE_ROLE])

    def set_album_member_ids(self, member_ids: frozenset[int]) -> None:
        """Update highlighted album membership IDs and refresh tile badges."""
        if self._album_member_ids == member_ids:
            return
        self._album_member_ids = member_ids
        if self._pictures:
            top = self.index(0, 0)
            bottom = self.index(len(self._pictures) - 1, 0)
            self.dataChanged.emit(top, bottom, [IN_ALBUM_ROLE])

    def set_saved_member_ids(self, member_ids: frozenset[int]) -> None:
        """Update IDs already stored in the album being edited and repaint."""
        if self._saved_member_ids == member_ids:
            return
        self._saved_member_ids = member_ids
        if self._pictures:
            top = self.index(0, 0)
            bottom = self.index(len(self._pictures) - 1, 0)
            self.dataChanged.emit(top, bottom, [SAVED_MEMBER_ROLE])

    def set_favorite_ids(self, favorite_ids: frozenset[int]) -> None:
        """Update favorite picture IDs and refresh heart badges in the grid."""
        if self._favorite_ids == favorite_ids:
            return
        self._favorite_ids = favorite_ids
        if self._pictures:
            top = self.index(0, 0)
            bottom = self.index(len(self._pictures) - 1, 0)
            self.dataChanged.emit(top, bottom, [FAVORITE_ROLE])

    def set_rotations(self, rotations: dict[int, int]) -> None:
        """Replace non-destructive display rotation angles and repaint tiles."""
        cleaned = {
            pic_id: normalize_rotation_deg(deg)
            for pic_id, deg in rotations.items()
            if normalize_rotation_deg(deg) != 0
        }
        if self._rotations == cleaned:
            return
        self._rotations = cleaned
        if self._pictures:
            top = self.index(0, 0)
            bottom = self.index(len(self._pictures) - 1, 0)
            self.dataChanged.emit(top, bottom, [ROTATION_ROLE])

    def set_picture_rotation(self, picture_id: int, rotation_deg: int) -> None:
        """Update display rotation for a single ``picture_id`` and repaint it."""
        deg = normalize_rotation_deg(rotation_deg)
        if deg == 0:
            self._rotations.pop(picture_id, None)
        else:
            self._rotations[picture_id] = deg
        for row, picture in enumerate(self._pictures):
            if picture.picture_id == picture_id:
                idx = self.index(row, 0)
                self.dataChanged.emit(idx, idx, [ROTATION_ROLE])

    def picture_at(self, row: int) -> PictureItem | None:
        """Return the :class:`PictureItem` at ``row``, or ``None`` if invalid."""
        return self._pictures[row] if 0 <= row < len(self._pictures) else None

    def cached_pixmap_for(self, picture: PictureItem) -> QPixmap | None:
        """Return an already-cached thumbnail pixmap for instant placeholder display."""
        return self._pixmaps.get(make_thumbnail_key(picture))

    def clear_cache(self) -> None:
        """Discard all cached in-memory thumbnail pixmaps."""
        self._pixmaps.clear()

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = int(Qt.ItemDataRole.DisplayRole),
    ) -> Any:
        """Return picture metadata, localized captions, or cached pixmap."""
        if not index.isValid():
            return None
        picture = self.picture_at(index.row())
        if picture is None:
            return None
        if role == PICTURE_ROLE:
            return picture
        if role in (int(Qt.ItemDataRole.DisplayRole), CAPTION_NAME_ROLE):
            return picture.file_name
        if role == CAPTION_DATE_ROLE:
            return format_picture_date(picture, self._language)
        if role == PIXMAP_ROLE:
            return self._get_or_request_pixmap(picture)
        if role == IN_ALBUM_ROLE:
            return (
                picture.picture_id is not None
                and picture.picture_id in self._album_member_ids
            )
        if role == SAVED_MEMBER_ROLE:
            return (
                picture.picture_id is not None
                and picture.picture_id in self._saved_member_ids
            )
        if role == FAVORITE_ROLE:
            return (
                picture.picture_id is not None
                and picture.picture_id in self._favorite_ids
            )
        if role == ROTATION_ROLE:
            if picture.picture_id is None:
                return 0
            return self._rotations.get(picture.picture_id, 0)
        return None

    def _get_or_request_pixmap(self, picture: PictureItem) -> QPixmap | None:
        key = make_thumbnail_key(picture)
        cached = self._pixmaps.get(key)
        if cached is not None:
            self._pixmaps.move_to_end(key)
            return cached
        self._loader.request(picture)
        return None

    def _store_pixmap(self, key: str, pixmap: QPixmap) -> None:
        self._pixmaps[key] = pixmap
        self._pixmaps.move_to_end(key)
        while len(self._pixmaps) > self._max_cache_items:
            self._pixmaps.popitem(last=False)

    def _on_thumbnail_ready(self, key: str, image: object) -> None:
        if not isinstance(image, QImage) or image.isNull():
            return
        rows = self._rows_by_key.get(key)
        if not rows:
            return
        pixmap = QPixmap.fromImage(image)
        if pixmap.isNull():
            return
        self._store_pixmap(key, pixmap)
        for row in rows:
            idx = self.index(row, 0)
            self.dataChanged.emit(idx, idx, [PIXMAP_ROLE])
