"""Dedicated Albums tab for viewing, creating, renaming, and editing albums."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, Qt, Signal
from PySide6.QtWidgets import QListWidgetItem, QWidget

from fotoalbum.domain.models import Album, PictureItem

from .album_viewer_layout import build_album_viewer_ui
from .gallery_delegate import DEFAULT_TILE_WIDTH, PictureTileDelegate, compute_card_size
from .gallery_model import PictureGalleryModel
from .i18n import Translator
from .styles import DEFAULT_FONT_POINT_SIZE, clamp_font_size
from .thumbnail_loader import AsyncThumbnailLoader


class AlbumViewerTab(QWidget):
    """Display named albums on the left and their picture references on the right."""

    album_selected = Signal(object)
    create_album_requested = Signal()
    generate_from_folders_requested = Signal()
    rename_album_requested = Signal(int)
    delete_album_requested = Signal(int)
    set_default_requested = Signal(int)
    add_pictures_requested = Signal(int)
    remove_picture_requested = Signal(int, object)

    def __init__(
        self,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        *,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the album list sidebar, action header, grid, and viewer."""
        super().__init__(parent)
        self._translator = translator
        self._font_point_size = clamp_font_size(font_point_size)
        self._tile_width = DEFAULT_TILE_WIDTH
        self._albums: tuple[Album, ...] = ()
        self._active_album_id: int | None = None
        self._current_album: Album | None = None
        self._pictures: tuple[PictureItem, ...] = ()
        self._updating_list = False

        self._model = PictureGalleryModel(loader, language=translator.language)
        self._delegate = PictureTileDelegate(DEFAULT_TILE_WIDTH, self._font_point_size)
        widgets = build_album_viewer_ui(self, translator, self._model, self._delegate)
        self.albums_title_label = widgets.albums_title_label
        self.album_list = widgets.album_list
        self.new_album_button = widgets.new_album_button
        self.generate_from_folders_button = widgets.generate_from_folders_button
        self.set_default_button = widgets.set_default_button
        self.rename_button = widgets.rename_button
        self.delete_button = widgets.delete_button
        self.album_header_label = widgets.album_header_label
        self.add_pictures_button = widgets.add_pictures_button
        self.remove_picture_button = widgets.remove_picture_button
        self.toolbar = widgets.toolbar
        self.list_view = widgets.list_view
        self.single_view = widgets.single_view
        self.empty_label = widgets.empty_label
        self._stack = widgets.stack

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
        self.set_default_button.clicked.connect(self._emit_set_default)
        self.rename_button.clicked.connect(self._emit_rename)
        self.delete_button.clicked.connect(self._emit_delete)
        self.add_pictures_button.clicked.connect(self._emit_add_pictures)
        self.remove_picture_button.clicked.connect(self._emit_remove_picture)
        self.toolbar.tile_width_changed.connect(self.set_tile_width)
        self.toolbar.full_window_requested.connect(self._open_current_single)
        self.list_view.doubleClicked.connect(self._on_double_clicked)
        self.list_view.selectionModel().selectionChanged.connect(self._sync_buttons)
        self.single_view.back_requested.connect(self.show_overview)

    def selected_album_id(self) -> int | None:
        """Return the ID of the album currently selected in the sidebar list."""
        item: QListWidgetItem | None = self.album_list.currentItem()
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return data if isinstance(data, int) else None

    def set_albums(
        self,
        albums: tuple[Album, ...],
        active_album_id: int | None,
        selected_album_id: int | None,
    ) -> None:
        """Refresh the left sidebar album list and keep selection stable."""
        self._albums = albums
        self._active_album_id = active_album_id
        self._updating_list = True
        try:
            self.album_list.clear()
            selected_row = -1
            default_tag = self._translator.t("album.default_tag")
            for row, album in enumerate(albums):
                suffix = (
                    f" [{default_tag}]" if album.album_id == active_album_id else ""
                )
                text = f"{album.name} ({album.picture_count}){suffix}"
                item = QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, album.album_id)
                self.album_list.addItem(item)
                if album.album_id == selected_album_id:
                    selected_row = row
            if selected_row >= 0:
                self.album_list.setCurrentRow(selected_row)
            elif albums:
                self.album_list.setCurrentRow(0)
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
        """Display the picture references belonging to ``album``."""
        self._current_album = album
        self._pictures = pictures
        self._model.set_pictures(pictures)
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
        t = self._translator.t
        if self._current_album is None:
            self.album_header_label.setText(t("tab.albums"))
            self.empty_label.setText(t("album.empty_no_albums"))
        else:
            self.album_header_label.setText(
                t(
                    "album.header_count",
                    name=self._current_album.name,
                    count=len(self._pictures),
                )
            )
            self.empty_label.setText(t("album.empty_no_pictures"))
        self.toolbar.set_count_text(t("preview.count", count=len(self._pictures)))

    def _sync_buttons(self) -> None:
        album_id = self.selected_album_id()
        has_album = album_id is not None
        is_default = has_album and album_id == self._active_album_id
        has_pic = bool(self.list_view.selectionModel().selectedIndexes())
        self.set_default_button.setEnabled(has_album and not is_default)
        self.rename_button.setEnabled(has_album)
        self.delete_button.setEnabled(has_album)
        self.add_pictures_button.setEnabled(has_album)
        self.remove_picture_button.setEnabled(has_album and has_pic)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all sidebar, header, toolbar, and empty-state labels."""
        self._translator = translator
        t = translator.t
        self.albums_title_label.setText(t("label.my_albums"))
        self.new_album_button.setText(t("button.new_album"))
        self.generate_from_folders_button.setText(t("button.albums_from_subfolders"))
        self.set_default_button.setText(t("button.set_default_album"))
        self.rename_button.setText(t("button.rename_album"))
        self.delete_button.setText(t("button.delete_album"))
        self.add_pictures_button.setText(t("button.add_to_album"))
        self.remove_picture_button.setText(t("button.remove_from_album"))
        self.toolbar.retranslate_ui(translator)
        self.single_view.retranslate_ui(translator)
        self._model.set_language(translator.language)
        self.set_albums(self._albums, self._active_album_id, self.selected_album_id())
        self._update_texts()

    def _on_list_selection_changed(self) -> None:
        if self._updating_list:
            return
        self._sync_buttons()
        self.album_selected.emit(self.selected_album_id())

    def _emit_set_default(self) -> None:
        if (album_id := self.selected_album_id()) is not None:
            self.set_default_requested.emit(album_id)

    def _emit_rename(self) -> None:
        if (album_id := self.selected_album_id()) is not None:
            self.rename_album_requested.emit(album_id)

    def _emit_delete(self) -> None:
        if (album_id := self.selected_album_id()) is not None:
            self.delete_album_requested.emit(album_id)

    def _emit_add_pictures(self) -> None:
        if (album_id := self.selected_album_id()) is not None:
            self.add_pictures_requested.emit(album_id)

    def _emit_remove_picture(self) -> None:
        album_id = self.selected_album_id()
        current = self.list_view.currentIndex()
        if album_id is None or not current.isValid():
            return
        picture = self._model.picture_at(current.row())
        if picture is not None:
            self.remove_picture_requested.emit(album_id, picture)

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
