"""Dedicated single-picture viewer displaying crisp original photos."""

from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QImage, QKeyEvent, QPixmap, QResizeEvent
from PySide6.QtWidgets import QWidget

from fotoalbum.domain.models import PictureItem

from .full_image_loader import AsyncOriginalLoader
from .gallery_model import format_picture_date
from .i18n import Translator
from .single_picture_layout import (
    CANVAS_STYLE,
    MISSING_NOTICE_STYLE,
    build_single_viewer_ui,
)

_MAX_ORIGINAL_CACHE = 5


class SinglePictureView(QWidget):
    """Display one full-resolution original photo with Back, Prev, and Next."""

    back_requested = Signal()
    index_changed = Signal(int)
    delete_requested = Signal(object)
    favorite_toggled = Signal(object)

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize navigation bar, image canvas, and async loader."""
        super().__init__(parent)
        self._translator = translator
        self._pictures: tuple[PictureItem, ...] = ()
        self._picture_by_path: dict[str, PictureItem] = {}
        self._index: int = -1
        self._active_request_id: int = 0
        self._missing_error_key: str | None = None
        self._favorite_ids: frozenset[int] = frozenset()
        self._loader = AsyncOriginalLoader(self)
        self._loader.image_ready.connect(self._on_original_ready)
        self._loader.image_failed.connect(self._on_original_failed)
        self._cache: OrderedDict[str, QImage] = OrderedDict()

        widgets = build_single_viewer_ui(self)
        self.back_button = widgets.back_button
        self.favorite_button = widgets.favorite_button
        self.delete_button = widgets.delete_button
        self.prev_button = widgets.prev_button
        self.next_button = widgets.next_button
        self.info_label = widgets.info_label
        self.image_label = widgets.image_label
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.back_button.clicked.connect(self.back_requested.emit)
        self.favorite_button.clicked.connect(self._on_favorite_clicked)
        self.delete_button.clicked.connect(self._on_delete_clicked)
        self.prev_button.clicked.connect(lambda: self.step(-1))
        self.next_button.clicked.connect(lambda: self.step(1))
        self.retranslate_ui(translator)

    def set_delete_enabled(self, enabled: bool) -> None:
        """Show or hide the permanent Delete button in single-picture mode."""
        self.delete_button.setVisible(enabled)

    def set_favorite_ids(self, favorite_ids: frozenset[int]) -> None:
        """Update cached favorite picture IDs and refresh the heart button."""
        self._favorite_ids = favorite_ids
        self._update_favorite_button()

    def _on_favorite_clicked(self) -> None:
        if self.current_picture is not None:
            self.favorite_toggled.emit(self.current_picture)

    def _update_favorite_button(self) -> None:
        pic = self.current_picture
        enabled = pic is not None and pic.picture_id is not None
        is_fav = enabled and pic is not None and pic.picture_id in self._favorite_ids
        self.favorite_button.blockSignals(True)
        self.favorite_button.setEnabled(enabled)
        self.favorite_button.setChecked(is_fav)
        key = "button.favorite_remove" if is_fav else "button.favorite_add"
        self.favorite_button.setText(self._translator.t(key))
        self.favorite_button.blockSignals(False)

    def clear_cache(self) -> None:
        """Discard cached full-resolution images (e.g., after deletion)."""
        self._cache.clear()

    def _on_delete_clicked(self) -> None:
        picture = self.current_picture
        if picture is not None:
            self.delete_requested.emit(picture)

    @property
    def current_index(self) -> int:
        """Return the zero-based index of the currently shown picture."""
        return self._index

    @property
    def current_picture(self) -> PictureItem | None:
        """Return the currently displayed :class:`PictureItem`."""
        if 0 <= self._index < len(self._pictures):
            return self._pictures[self._index]
        return None

    def show_picture(
        self,
        pictures: tuple[PictureItem, ...],
        index: int,
        *,
        placeholder: QPixmap | None = None,
    ) -> None:
        """Display ``pictures[index]`` at full viewport resolution."""
        if pictures is not self._pictures:
            self._pictures = pictures
            self._picture_by_path = {str(pic.path): pic for pic in pictures}
        self._missing_error_key = None
        self.image_label.clear()
        self.image_label.setStyleSheet(CANVAS_STYLE)
        if not pictures:
            self._index = -1
            self._update_controls()
            return
        self._index = max(0, min(len(pictures) - 1, index))
        self._update_controls()
        if placeholder is not None and not placeholder.isNull():
            scaled = placeholder.scaled(
                self._logical_canvas_size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.image_label.setPixmap(scaled)
        else:
            self.image_label.setText(self._translator.t("viewer.loading"))
        self._load_current_and_prefetch()
        self.index_changed.emit(self._index)

    def step(self, delta: int) -> None:
        """Move to the previous (``-1``) or next (``+1``) picture."""
        target = self._index + delta
        if 0 <= target < len(self._pictures):
            self.show_picture(self._pictures, target)

    def _logical_canvas_size(self) -> QSize:
        size = self.image_label.size()
        return QSize(max(400, size.width() - 8), max(300, size.height() - 8))

    def _physical_target_size(self) -> QSize:
        dpr = max(1.0, self.devicePixelRatioF())
        logical = self._logical_canvas_size()
        return QSize(round(logical.width() * dpr), round(logical.height() * dpr))

    def _cache_key(self, picture: PictureItem, target: QSize) -> str:
        return f"{picture.path}|{picture.mtime_ns}|{target.width()}x{target.height()}"

    def _load_current_and_prefetch(self) -> None:
        picture = self.current_picture
        if picture is None:
            return
        target = self._physical_target_size()
        key = self._cache_key(picture, target)
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
            self._display_qimage(cached)
        else:
            self._active_request_id = self._loader.request(picture.path, target)

        for neighbor_idx in (self._index - 1, self._index + 1):
            if 0 <= neighbor_idx < len(self._pictures):
                neighbor = self._pictures[neighbor_idx]
                if self._cache_key(neighbor, target) not in self._cache:
                    self._loader.request(neighbor.path, target)

    def _on_original_ready(self, req_id: int, path_str: str, image: object) -> None:
        if not isinstance(image, QImage) or image.isNull():
            return
        target = self._physical_target_size()
        matched = self._picture_by_path.get(path_str)
        if matched is not None:
            key = self._cache_key(matched, target)
            self._cache[key] = image
            self._cache.move_to_end(key)
            while len(self._cache) > _MAX_ORIGINAL_CACHE:
                self._cache.popitem(last=False)
        current = self.current_picture
        if current is not None and (
            req_id == self._active_request_id or str(current.path) == path_str
        ):
            self._missing_error_key = None
            self._display_qimage(image)

    def _on_original_failed(
        self,
        _req_id: int,
        path_str: str,
        error_key: str,
    ) -> None:
        current = self.current_picture
        if current is None or str(current.path) != path_str:
            return
        self._missing_error_key = error_key
        self._show_missing_notice(error_key, current)

    def _show_missing_notice(self, error_key: str, picture: PictureItem) -> None:
        self.image_label.clear()
        self.image_label.setStyleSheet(MISSING_NOTICE_STYLE)
        self.image_label.setText(self._translator.t(error_key, path=str(picture.path)))

    def _display_qimage(self, image: QImage) -> None:
        self.image_label.setStyleSheet(CANVAS_STYLE)
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(max(1.0, self.devicePixelRatioF()))
        self.image_label.setPixmap(pixmap)

    def _update_controls(self) -> None:
        picture = self.current_picture
        self._update_favorite_button()
        self.delete_button.setEnabled(picture is not None)
        self.prev_button.setEnabled(self._index > 0)
        self.next_button.setEnabled(0 <= self._index < len(self._pictures) - 1)
        if picture is None:
            self.info_label.setText("")
            return
        date_str = format_picture_date(picture, self._translator.language)
        pos_str = self._translator.t(
            "viewer.position", current=self._index + 1, total=len(self._pictures)
        )
        self.info_label.setText(f"{picture.file_name}  —  {date_str}  ({pos_str})")

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh buttons and caption metadata in the active language."""
        self._translator = translator
        self.back_button.setText(translator.t("button.back_to_overview"))
        self.delete_button.setText(translator.t("button.delete_picture"))
        self.prev_button.setText(translator.t("button.prev_picture"))
        self.next_button.setText(translator.t("button.next_picture"))
        self._update_controls()
        if self._missing_error_key is not None and self.current_picture is not None:
            self._show_missing_notice(self._missing_error_key, self.current_picture)

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        """Reload the original photo sized to the new viewport."""
        super().resizeEvent(event)
        if (
            self.isVisible()
            and self.current_picture is not None
            and self._missing_error_key is None
        ):
            self._load_current_and_prefetch()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        """Support Left/Right navigation, Escape back, and opt-in Delete."""
        if event.key() == Qt.Key.Key_Escape:
            self.back_requested.emit()
        elif event.key() == Qt.Key.Key_Left:
            self.step(-1)
        elif event.key() == Qt.Key.Key_Right:
            self.step(1)
        elif (
            event.key() == Qt.Key.Key_F
            and self.current_picture is not None
            and self.current_picture.picture_id is not None
        ):
            self.favorite_toggled.emit(self.current_picture)
        elif (
            event.key() == Qt.Key.Key_Delete
            and self.delete_button.isVisible()
            and self.current_picture is not None
        ):
            self.delete_requested.emit(self.current_picture)
        else:
            super().keyPressEvent(event)

    def shutdown(self) -> None:
        """Wait for any running original-image decode tasks to finish."""
        self._loader.shutdown()
