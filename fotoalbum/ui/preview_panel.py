"""Preview panel uniting 4:3 overview grid, timeline rail, and original viewer."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QListView, QWidget

from fotoalbum.domain.models import PictureItem
from fotoalbum.domain.timeline import build_timeline_ticks

from .gallery_delegate import DEFAULT_TILE_WIDTH, PictureTileDelegate, compute_card_size
from .gallery_model import PictureGalleryModel
from .gallery_view_factory import (
    build_preview_stack,
    create_gallery_list_view,
    jump_view_to_fraction,
    prefetch_bounds,
    sync_timeline_rail,
    visible_anchor_row,
)
from .i18n import Translator
from .preview_toolbar import PreviewToolbar
from .single_picture_view import SinglePictureView
from .styles import DEFAULT_FONT_POINT_SIZE, clamp_font_size
from .thumbnail_loader import AsyncThumbnailLoader
from .timeline_scrollbar import TimelineRailWidget


class PicturePreviewPanel(QWidget):
    """Switch cleanly between the 4:3 overview grid and full original viewer."""

    picture_clicked = Signal(object)
    delete_pictures_requested = Signal(object)
    favorite_toggle_requested = Signal(object)
    rotate_requested = Signal(object, int)

    def __init__(
        self,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        *,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize toolbar, virtualized grid, timeline rail, and viewer."""
        super().__init__(parent)
        self._loader = loader
        self._translator = translator
        self._font_point_size = clamp_font_size(font_point_size)
        self._tile_width = DEFAULT_TILE_WIDTH
        self._has_loaded_once = False
        self._album_click_mode = False
        self._delete_click_mode = False
        self._marked_ids: frozenset[int] = frozenset()
        self._pictures: tuple[PictureItem, ...] = ()

        self._model = PictureGalleryModel(loader, language=translator.language)
        self._delegate = PictureTileDelegate(DEFAULT_TILE_WIDTH, self._font_point_size)
        self.toolbar = PreviewToolbar(translator)
        self.smaller_button = self.toolbar.smaller_button
        self.full_window_button = self.toolbar.full_window_button
        self.list_view = create_gallery_list_view(self._model, self._delegate)
        self.timeline_rail = TimelineRailWidget(translator)
        self.timeline_rail.set_font_point_size(self._font_point_size)
        self.single_view = SinglePictureView(translator)
        self._stack, self.empty_label = build_preview_stack(
            self, self.toolbar, self.list_view, self.timeline_rail, self.single_view
        )
        self._delete_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), self)
        self._delete_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._prefetch_timer = QTimer(self)
        self._prefetch_timer.setSingleShot(True)
        self._prefetch_timer.setInterval(60)
        self._connect()
        self._apply_card_geometry()
        self.retranslate_ui(translator)

    def _connect(self) -> None:
        self.toolbar.tile_width_changed.connect(self.set_tile_width)
        self.toolbar.full_window_requested.connect(self.open_current_in_single_view)
        self.list_view.clicked.connect(self._on_item_clicked)
        self.list_view.doubleClicked.connect(self._on_item_double_clicked)
        self.list_view.verticalScrollBar().valueChanged.connect(self._sync_rail)
        self.timeline_rail.fraction_selected.connect(self._jump_to_fraction)
        self.single_view.back_requested.connect(self.show_overview)
        self.single_view.delete_requested.connect(self._on_single_delete_requested)
        self.single_view.favorite_toggled.connect(self.favorite_toggle_requested.emit)
        self.single_view.rotate_requested.connect(self.rotate_requested.emit)
        self._delete_shortcut.activated.connect(self._on_delete_shortcut)
        self._prefetch_timer.timeout.connect(self._prefetch_around_viewport)

    @property
    def is_single_view(self) -> bool:
        """Return ``True`` when the full original picture viewer is open."""
        return self._stack.currentIndex() == 2

    def set_pictures(
        self,
        pictures: tuple[PictureItem, ...],
        *,
        has_loaded: bool = True,
    ) -> None:
        """Display ``pictures`` (newest first) and rebuild Year/Month ticks."""
        self._has_loaded_once = has_loaded
        self._pictures = pictures
        self._loader.clear_pending()
        self.single_view.clear_cache()
        self._model.set_pictures(pictures)
        dates = tuple(p.taken_at.date() for p in pictures)
        self.timeline_rail.set_timeline_data(build_timeline_ticks(pictures), dates)
        self.list_view.scrollToTop()
        self.toolbar.setVisible(True)
        self._stack.setCurrentIndex(1 if pictures else 0)
        self._update_empty_and_count()
        if pictures:
            self._prefetch_around_viewport()
            self._loader.start_background_prewarm(pictures)

    def open_single_view(self, row: int) -> None:
        """Open the crisp original photo viewer at ``row``."""
        if not (0 <= row < len(self._pictures)):
            return
        placeholder = self._model.cached_pixmap_for(self._pictures[row])
        self.toolbar.setVisible(False)
        self._stack.setCurrentIndex(2)
        self.single_view.show_picture(self._pictures, row, placeholder=placeholder)
        self.single_view.setFocus()

    def open_current_in_single_view(self) -> None:
        """Open the selected picture, or the first visible one, in full view."""
        if not self._pictures:
            return
        current = self.list_view.currentIndex()
        row = current.row() if current.isValid() else visible_anchor_row(self.list_view)
        self.open_single_view(row)

    def show_overview(self) -> None:
        """Switch back from the single original viewer to the 4:3 overview."""
        last_row = self.single_view.current_index
        self.toolbar.setVisible(True)
        self._stack.setCurrentIndex(1 if self._pictures else 0)
        if 0 <= last_row < len(self._pictures):
            idx = self._model.index(last_row, 0)
            self.list_view.setCurrentIndex(idx)
            self.list_view.scrollTo(idx, QListView.ScrollHint.PositionAtCenter)

    def set_album_selection_mode(
        self,
        active: bool,
        member_ids: frozenset[int] = frozenset(),
        saved_ids: frozenset[int] = frozenset(),
    ) -> None:
        """Enable/disable album picker mode, labeling already saved members."""
        self._album_click_mode = active
        self._delete_click_mode = False
        self._marked_ids = member_ids if active else frozenset()
        self._delegate.set_mark_mode("add")
        self._model.set_saved_member_ids(saved_ids if active else frozenset())
        self._model.set_album_member_ids(self._marked_ids)
        self.list_view.viewport().update()

    def set_delete_selection_mode(
        self,
        active: bool,
        marked_ids: frozenset[int] = frozenset(),
    ) -> None:
        """Enable/disable red-cross multi-select deletion mode in Viewer."""
        self._delete_click_mode = active
        self._album_click_mode = False
        self._marked_ids = marked_ids if active else frozenset()
        self._delegate.set_mark_mode("remove" if active else "add")
        self._model.set_album_member_ids(self._marked_ids)
        self.list_view.viewport().update()

    def set_single_delete_enabled(self, enabled: bool) -> None:
        """Show or hide the permanent Delete button in single-picture view."""
        self.single_view.set_delete_enabled(enabled)

    def set_favorite_ids(self, favorite_ids: frozenset[int]) -> None:
        """Synchronize favorite heart badges in the grid and single view."""
        self._model.set_favorite_ids(favorite_ids)
        self.single_view.set_favorite_ids(favorite_ids)

    def set_rotations(self, rotations: dict[int, int]) -> None:
        """Synchronize non-destructive display rotations in grid and viewer."""
        self._model.set_rotations(rotations)
        self.single_view.set_rotations(rotations)

    def set_picture_rotation(self, picture_id: int, rotation_deg: int) -> None:
        """Update display rotation for one picture in both grid and viewer."""
        self._model.set_picture_rotation(picture_id, rotation_deg)
        self.single_view.set_picture_rotation(picture_id, rotation_deg)

    def set_tile_width(self, width: int) -> None:
        """Set 4:3 thumbnail card width."""
        self._tile_width = width
        self._apply_card_geometry()

    def set_font_point_size(self, point_size: int) -> None:
        """Scale caption height and timeline rail typography."""
        self._font_point_size = clamp_font_size(point_size)
        self._delegate.set_font_point_size(self._font_point_size)
        self.timeline_rail.set_font_point_size(self._font_point_size)
        self._apply_card_geometry()

    def _apply_card_geometry(self) -> None:
        self._delegate.set_tile_width(self._tile_width)
        self.list_view.setGridSize(
            compute_card_size(self._tile_width, self._font_point_size)
        )
        self.list_view.doItemsLayout()

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh toolbar, dates, month ticks, viewer, and empty text."""
        self._translator = translator
        self.toolbar.retranslate_ui(translator)
        self.single_view.retranslate_ui(translator)
        self._model.set_language(translator.language)
        self._delegate.set_membership_labels(
            translator.t("album.mark_saved"), translator.t("album.mark_removed")
        )
        self.timeline_rail.set_translator(translator)
        self._update_empty_and_count()

    def _update_empty_and_count(self) -> None:
        self.toolbar.set_count_text(
            self._translator.t("preview.count", count=self._model.rowCount())
        )
        key = "preview.no_matches" if self._has_loaded_once else "preview.empty"
        self.empty_label.setText(self._translator.t(key))

    def _sync_rail(self, value: int) -> None:
        sync_timeline_rail(
            self.list_view, self._model, self._pictures, self.timeline_rail, value
        )
        self._prefetch_timer.start()

    def _jump_to_fraction(self, fraction: float) -> None:
        self._loader.clear_pending()
        jump_view_to_fraction(self.list_view, self._model, fraction)
        self._prefetch_timer.start()

    def _prefetch_around_viewport(self) -> None:
        if not self._pictures:
            return
        start, end = prefetch_bounds(
            visible_anchor_row(self.list_view), len(self._pictures)
        )
        self._loader.prefetch(self._pictures[start:end])

    def _on_item_clicked(self, index: QModelIndex) -> None:
        picture = self._model.picture_at(index.row())
        if picture is not None:
            self.picture_clicked.emit(picture)
            if not self._album_click_mode and not self._delete_click_mode:
                self.open_single_view(index.row())

    def _on_item_double_clicked(self, index: QModelIndex) -> None:
        if self._delete_click_mode:
            self.open_single_view(index.row())

    def _on_single_delete_requested(self, picture: object) -> None:
        if isinstance(picture, PictureItem):
            self.delete_pictures_requested.emit((picture,))

    def _on_delete_shortcut(self) -> None:
        if not self._delete_click_mode or self._stack.currentIndex() != 1:
            return
        selected = tuple(
            pic for pic in self._pictures if pic.picture_id in self._marked_ids
        )
        if selected:
            self.delete_pictures_requested.emit(selected)

    def shutdown(self) -> None:
        """Stop prefetch timer and wait for viewer worker threads."""
        self._prefetch_timer.stop()
        self.single_view.shutdown()

    def clear_image_cache(self) -> None:
        """Clear in-memory thumbnail and full-resolution image caches."""
        self._model.clear_cache()
        self.single_view.clear_cache()
