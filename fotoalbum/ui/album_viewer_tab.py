"""Dedicated Albums tab for creating, renaming, and editing albums."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QListWidgetItem, QWidget

from fotoalbum.domain.models import Album, PictureItem

from .album_list_helpers import populate_album_list
from .album_viewer_layout import (
    apply_album_widgets_retranslate,
    build_album_viewer_ui,
    update_album_viewer_texts,
)
from .gallery_delegate import DEFAULT_TILE_WIDTH, PictureTileDelegate, compute_card_size
from .gallery_model import PictureGalleryModel
from .i18n import Translator
from .styles import ALBUM_TAB_STYLE, DEFAULT_FONT_POINT_SIZE, clamp_font_size
from .thumbnail_loader import AsyncThumbnailLoader


class AlbumViewerTab(QWidget):
    """Display albums on the left and editable picture references on the right."""

    album_selected = Signal(object)
    create_album_requested = Signal()
    generate_from_folders_requested = Signal()
    rename_album_requested = Signal(int)
    export_album_requested = Signal(int)
    delete_album_requested = Signal(int)
    add_pictures_requested = Signal(int)
    remove_pictures_requested = Signal(int, object)
    undo_remove_requested = Signal()

    def __init__(
        self,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        *,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the warm-amber album sidebar, header, grid, and viewer."""
        super().__init__(parent)
        self.setObjectName("albumTab")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(ALBUM_TAB_STYLE)
        self._translator = translator
        self._font_point_size = clamp_font_size(font_point_size)
        self._tile_width = DEFAULT_TILE_WIDTH
        self._albums: tuple[Album, ...] = ()
        self._current_album: Album | None = None
        self._pictures: tuple[PictureItem, ...] = ()
        self._marked_ids: set[int] = set()
        self._undo_available = False
        self._export_busy = self._subfolder_busy = self._updating_list = False

        self._model = PictureGalleryModel(loader, language=translator.language)
        self._delegate = PictureTileDelegate(
            DEFAULT_TILE_WIDTH, self._font_point_size, mark_mode="remove"
        )
        w = build_album_viewer_ui(self, translator, self._model, self._delegate)
        self._widgets = w
        self.albums_title_label, self.album_list = w.albums_title_label, w.album_list
        self.new_album_button = w.new_album_button
        self.generate_from_folders_button = w.generate_from_folders_button
        self.rename_button, self.delete_button = w.rename_button, w.delete_button
        self.export_button, self.album_header_label = (
            w.export_button,
            w.album_header_label,
        )
        self.selection_hint_label = w.selection_hint_label
        self.add_pictures_button = w.add_pictures_button
        self.remove_picture_button = w.remove_picture_button
        self.undo_remove_button = w.undo_remove_button
        self.toolbar, self.list_view = w.toolbar, w.list_view
        self.single_view, self.empty_label = w.single_view, w.empty_label
        self._stack = w.stack
        self._delete_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        self._delete_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)

        self._connect_signals()
        self._apply_card_geometry()
        self._sync_buttons()
        self.retranslate_ui(translator)

    def _connect_signals(self) -> None:
        self.album_list.currentItemChanged.connect(self._on_list_selection_changed)
        self.new_album_button.clicked.connect(self.create_album_requested.emit)
        self.generate_from_folders_button.clicked.connect(
            self.generate_from_folders_requested.emit
        )
        for btn, sig in (
            (self.rename_button, self.rename_album_requested.emit),
            (self.export_button, self.export_album_requested.emit),
            (self.delete_button, self.delete_album_requested.emit),
            (self.add_pictures_button, self.add_pictures_requested.emit),
        ):
            btn.clicked.connect(lambda _c=False, s=sig: self._emit_for_selected(s))
        self.remove_picture_button.clicked.connect(self._emit_remove_marked)
        self.undo_remove_button.clicked.connect(self.undo_remove_requested.emit)
        self._delete_shortcut.activated.connect(self._on_delete_shortcut)
        self.toolbar.tile_width_changed.connect(self.set_tile_width)
        self.toolbar.full_window_requested.connect(self._open_current_single)
        self.list_view.clicked.connect(self._on_item_clicked)
        self.list_view.doubleClicked.connect(self._on_double_clicked)
        self.single_view.back_requested.connect(self.show_overview)

    def selected_album_id(self) -> int | None:
        """Return the ID of the album currently selected in the sidebar list."""
        item: QListWidgetItem | None = self.album_list.currentItem()
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return data if isinstance(data, int) else None

    def marked_picture_ids(self) -> frozenset[int]:
        """Return picture IDs currently marked with a red cross for removal."""
        return frozenset(self._marked_ids)

    def set_undo_available(self, available: bool) -> None:
        """Enable or disable the single-step Undo removal button."""
        self._undo_available = available
        self.undo_remove_button.setEnabled(available)

    def set_export_busy(self, busy: bool) -> None:
        """Disable the Export button while an album export is running."""
        self._export_busy = busy
        self._sync_buttons()

    def set_subfolder_busy(self, busy: bool) -> None:
        """Disable album mutations while generating albums from subfolders."""
        self._subfolder_busy = busy
        self._sync_buttons()

    def set_albums(
        self,
        albums: tuple[Album, ...],
        selected_album_id: int | None,
    ) -> None:
        """Refresh the left sidebar album list and keep selection stable."""
        self._albums = albums
        self._updating_list = True
        try:
            populate_album_list(self.album_list, albums, selected_album_id)
        finally:
            self._updating_list = False
        self._sync_buttons()

    def select_album(self, album_id: int) -> None:
        """Highlight ``album_id`` in the sidebar list."""
        for row in range(self.album_list.count()):
            item = self.album_list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == album_id:
                self.album_list.setCurrentRow(row)
                return

    def set_album_pictures(
        self,
        album: Album | None,
        pictures: tuple[PictureItem, ...],
    ) -> None:
        """Display ``album`` picture references and clear red-cross marks."""
        self._current_album, self._pictures = album, pictures
        self._marked_ids.clear()
        self._model.set_pictures(pictures)
        self._model.set_album_member_ids(frozenset())
        self.toolbar.setVisible(True)
        self._stack.setCurrentIndex(1 if (album is not None and pictures) else 0)
        self._update_texts()
        self._sync_buttons()

    def show_overview(self) -> None:
        """Return from the single original viewer to the album grid."""
        self.toolbar.setVisible(True)
        has_content = self._current_album is not None and bool(self._pictures)
        self._stack.setCurrentIndex(1 if has_content else 0)

    def set_tile_width(self, width: int) -> None:
        """Update 4:3 thumbnail card width inside the album grid."""
        self._tile_width = width
        self._apply_card_geometry()

    def set_font_point_size(self, point_size: int) -> None:
        """Scale card caption height for the active font size."""
        self._font_point_size = clamp_font_size(point_size)
        self._delegate.set_font_point_size(self._font_point_size)
        self._apply_card_geometry()

    def _apply_card_geometry(self) -> None:
        self._delegate.set_tile_width(self._tile_width)
        self.list_view.setGridSize(
            compute_card_size(self._tile_width, self._font_point_size)
        )
        self.list_view.doItemsLayout()

    def _update_texts(self) -> None:
        update_album_viewer_texts(
            self._widgets, self._translator, self._current_album, len(self._pictures)
        )

    def _sync_buttons(self) -> None:
        album_id, marked = self.selected_album_id(), len(self._marked_ids)
        has_album, idle = album_id is not None, not self._subfolder_busy
        for button in self._widgets.idle_only_buttons():
            button.setEnabled(idle)
        self.rename_button.setEnabled(idle and has_album)
        self.export_button.setEnabled(
            idle and has_album and bool(self._pictures) and not self._export_busy
        )
        self.delete_button.setEnabled(idle and has_album)
        self.add_pictures_button.setEnabled(idle and has_album)
        self.remove_picture_button.setEnabled(idle and has_album and marked > 0)
        self.undo_remove_button.setEnabled(idle and self._undo_available)
        t = self._translator.t
        label = (
            t("button.remove_from_album_count", count=marked)
            if marked > 0
            else t("button.remove_from_album")
        )
        self.remove_picture_button.setText(label)
        self.remove_picture_button.updateGeometry()

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all sidebar, header, toolbar, and empty-state labels."""
        self._translator = translator
        apply_album_widgets_retranslate(self._widgets, translator)
        self._model.set_language(translator.language)
        self.set_albums(self._albums, self.selected_album_id())
        self._update_texts()

    def _on_item_clicked(self, index: QModelIndex) -> None:
        picture = self._model.picture_at(index.row())
        if picture is None or picture.picture_id is None:
            return
        if picture.picture_id in self._marked_ids:
            self._marked_ids.discard(picture.picture_id)
        else:
            self._marked_ids.add(picture.picture_id)
        self._model.set_album_member_ids(frozenset(self._marked_ids))
        self._sync_buttons()

    def _on_list_selection_changed(self) -> None:
        if self._updating_list:
            return
        self._sync_buttons()
        self.album_selected.emit(self.selected_album_id())

    def _emit_for_selected(self, emitter: object) -> None:
        if (album_id := self.selected_album_id()) is not None and callable(emitter):
            emitter(album_id)

    def _emit_remove_marked(self, *, allow_current_fallback: bool = False) -> None:
        album_id = self.selected_album_id()
        if album_id is None:
            return
        selected = tuple(
            pic for pic in self._pictures if pic.picture_id in self._marked_ids
        )
        if not selected and allow_current_fallback:
            current = self.list_view.currentIndex()
            if current.isValid():
                focused = self._model.picture_at(current.row())
                if focused is not None:
                    selected = (focused,)
        if selected:
            self.remove_pictures_requested.emit(album_id, selected)

    def _on_delete_shortcut(self) -> None:
        if self._stack.currentIndex() == 1:
            self._emit_remove_marked(allow_current_fallback=True)

    def _on_double_clicked(self, index: QModelIndex) -> None:
        self._open_single(index.row())

    def _open_current_single(self) -> None:
        if not self._pictures:
            return
        current = self.list_view.currentIndex()
        self._open_single(current.row() if current.isValid() else 0)

    def _open_single(self, row: int) -> None:
        if not (0 <= row < len(self._pictures)):
            return
        placeholder = self._model.cached_pixmap_for(self._pictures[row])
        self.toolbar.setVisible(False)
        self._stack.setCurrentIndex(2)
        self.single_view.show_picture(self._pictures, row, placeholder=placeholder)
        self.single_view.setFocus()

    def shutdown(self) -> None:
        """Wait for any running original-image decode tasks in the viewer."""
        self.single_view.shutdown()

    def clear_image_cache(self) -> None:
        """Clear in-memory thumbnail and full-resolution image caches."""
        self._model.clear_cache()
        self.single_view.clear_cache()
