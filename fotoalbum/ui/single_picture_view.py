"""Dedicated single-picture viewer displaying crisp original photos."""

from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QKeyEvent, QPixmap
from PySide6.QtWidgets import QWidget

from fotoalbum.domain.metadata_models import normalize_rotation_deg
from fotoalbum.domain.models import PictureItem

from .full_image_loader import AsyncOriginalLoader
from .i18n import Translator
from .picture_info_panel import bind_info_panel
from .single_picture_layout import (
    CANVAS_STYLE,
    MISSING_NOTICE_STYLE,
    build_single_viewer_ui,
    clean_rotations,
    format_single_viewer_caption,
    logical_canvas_size,
    original_cache_key,
    physical_canvas_size,
    rotate_pixmap,
    sync_favorite_button,
)

_MAX_ORIGINAL_CACHE = 5


class SinglePictureView(QWidget):
    """Display one full-resolution original photo with Back, Prev, and Next."""

    back_requested = Signal()
    index_changed = Signal(int)
    delete_requested = Signal(object)
    favorite_toggled = Signal(object)
    rotate_requested = Signal(object, int)
    info_requested = Signal(object)
    note_save_requested = Signal(object, str)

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
        self._index, self._active_request_id = -1, 0
        self._missing_error_key: str | None = None
        self._favorite_ids: frozenset[int] = frozenset()
        self._rotations: dict[int, int] = {}
        self._loader = AsyncOriginalLoader(self)
        self._loader.image_ready.connect(self._on_original_ready)
        self._loader.image_failed.connect(self._on_original_failed)
        self._cache: OrderedDict[str, QImage] = OrderedDict()

        w = build_single_viewer_ui(self, translator)
        self.back_button, self.rotate_button = w.back_button, w.rotate_button
        self.favorite_button, self.delete_button = w.favorite_button, w.delete_button
        self.prev_button, self.next_button = w.prev_button, w.next_button
        self.info_label, self.image_label = w.info_label, w.image_label
        self.info_button, self.info_panel = w.info_button, w.info_panel
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self.back_button.clicked.connect(self.back_requested.emit)
        self.rotate_button.clicked.connect(lambda: self._emit_rotate(90))
        self.favorite_button.clicked.connect(self._on_favorite_clicked)
        self.delete_button.clicked.connect(self._on_delete_clicked)
        self.prev_button.clicked.connect(lambda: self.step(-1))
        self.next_button.clicked.connect(lambda: self.step(1))
        bind_info_panel(self)
        self.retranslate_ui(translator)

    def set_delete_enabled(self, enabled: bool) -> None:
        """Show or hide the permanent Delete button in single-picture mode."""
        self.delete_button.setVisible(enabled)

    def set_favorite_ids(self, favorite_ids: frozenset[int]) -> None:
        """Update cached favorite picture IDs and refresh the heart button."""
        self._favorite_ids = favorite_ids
        sync_favorite_button(
            self.favorite_button, self.current_picture, favorite_ids, self._translator
        )

    def set_rotations(self, rotations: dict[int, int]) -> None:
        """Replace non-destructive display rotation angles and reload current."""
        self._rotations = clean_rotations(rotations)
        if self.isVisible() and self.current_picture is not None:
            self._load_current_and_prefetch()

    def set_picture_rotation(self, picture_id: int, rotation_deg: int) -> None:
        """Update display rotation for ``picture_id`` and refresh if active."""
        deg = normalize_rotation_deg(rotation_deg)
        if deg == 0:
            self._rotations.pop(picture_id, None)
        else:
            self._rotations[picture_id] = deg
        if (cur := self.current_picture) is not None and cur.picture_id == picture_id:
            self._load_current_and_prefetch()

    def _rotation_for(self, picture: PictureItem) -> int:
        return (
            0
            if picture.picture_id is None
            else self._rotations.get(picture.picture_id, 0)
        )

    def _emit_rotate(self, delta_deg: int) -> None:
        if (pic := self.current_picture) is not None and pic.picture_id is not None:
            self.rotate_requested.emit(pic, delta_deg)

    def _on_favorite_clicked(self) -> None:
        if self.current_picture is not None:
            self.favorite_toggled.emit(self.current_picture)

    def clear_cache(self) -> None:
        """Discard cached full-resolution images (e.g., after deletion)."""
        self._cache.clear()

    def _on_delete_clicked(self) -> None:
        if (picture := self.current_picture) is not None:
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
            rot = self._rotation_for(self._pictures[self._index])
            scaled = rotate_pixmap(placeholder, rot).scaled(
                logical_canvas_size(self.image_label),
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

    def _load_current_and_prefetch(self) -> None:
        if (picture := self.current_picture) is None:
            return
        target = physical_canvas_size(self.image_label, self.devicePixelRatioF())
        rot = self._rotation_for(picture)
        key = original_cache_key(picture, target, rot)
        if (cached := self._cache.get(key)) is not None:
            self._cache.move_to_end(key)
            self._display_qimage(cached)
        else:
            self._active_request_id = self._loader.request(
                picture.path, target, extra_rotation_deg=rot
            )
        for neighbor_idx in (self._index - 1, self._index + 1):
            if 0 <= neighbor_idx < len(self._pictures):
                n = self._pictures[neighbor_idx]
                nr = self._rotation_for(n)
                if original_cache_key(n, target, nr) not in self._cache:
                    self._loader.request(n.path, target, extra_rotation_deg=nr)

    def _on_original_ready(self, req_id: int, path_str: str, image: object) -> None:
        if not isinstance(image, QImage) or image.isNull():
            return
        target = physical_canvas_size(self.image_label, self.devicePixelRatioF())
        if (matched := self._picture_by_path.get(path_str)) is not None:
            key = original_cache_key(matched, target, self._rotation_for(matched))
            self._cache[key] = image
            self._cache.move_to_end(key)
            while len(self._cache) > _MAX_ORIGINAL_CACHE:
                self._cache.popitem(last=False)
        cur = self.current_picture
        if cur is not None and (
            req_id == self._active_request_id
            or (str(cur.path) == path_str and self._missing_error_key is not None)
        ):
            self._missing_error_key = None
            self._display_qimage(image)

    def _on_original_failed(self, _req_id: int, path_str: str, error_key: str) -> None:
        cur = self.current_picture
        if cur is not None and str(cur.path) == path_str:
            self._missing_error_key = error_key
            self._show_missing_notice(error_key, cur)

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
        pic = self.current_picture
        sync_favorite_button(
            self.favorite_button, pic, self._favorite_ids, self._translator
        )
        self.rotate_button.setEnabled(pic is not None and pic.picture_id is not None)
        self.delete_button.setEnabled(pic is not None)
        self.prev_button.setEnabled(self._index > 0)
        self.next_button.setEnabled(0 <= self._index < len(self._pictures) - 1)
        self.info_label.setText(
            ""
            if pic is None
            else format_single_viewer_caption(
                pic, self._index, len(self._pictures), self._translator
            )
        )

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh buttons and caption metadata in the active language."""
        self._translator = translator
        self.back_button.setText(translator.t("button.back_to_overview"))
        self.info_button.setText(translator.t("button.picture_info"))
        self.info_button.setToolTip(translator.t("tooltip.picture_info"))
        self.info_panel.retranslate_ui(translator)
        self.rotate_button.setText(translator.t("button.rotate_right"))
        self.rotate_button.setToolTip(translator.t("tooltip.rotate_right"))
        self.delete_button.setText(translator.t("button.delete_picture"))
        self.prev_button.setText(translator.t("button.prev_picture"))
        self.next_button.setText(translator.t("button.next_picture"))
        self._update_controls()
        if self._missing_error_key is not None and self.current_picture is not None:
            self._show_missing_notice(self._missing_error_key, self.current_picture)

    def reload_for_canvas_resize(self) -> None:
        """Reload the original photo sized to the new canvas."""
        if self.isVisible() and self.current_picture and not self._missing_error_key:
            self._load_current_and_prefetch()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        """Support Left/Right, Esc, F (favorite), R/Shift+R, I (info), Delete."""
        key, cur = event.key(), self.current_picture
        if key == Qt.Key.Key_Escape:
            self.back_requested.emit()
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.step(-1 if key == Qt.Key.Key_Left else 1)
        elif key == Qt.Key.Key_R:
            shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            self._emit_rotate(-90 if shift else 90)
        elif key == Qt.Key.Key_I:
            self.info_button.toggle()
        elif key == Qt.Key.Key_F and cur is not None and cur.picture_id is not None:
            self.favorite_toggled.emit(cur)
        elif key == Qt.Key.Key_Delete and self.delete_button.isVisible() and cur:
            self.delete_requested.emit(cur)
        else:
            super().keyPressEvent(event)

    def shutdown(self) -> None:
        """Wait for any running original-image decode tasks to finish."""
        self._loader.shutdown()
