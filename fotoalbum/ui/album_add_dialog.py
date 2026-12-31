"""Visual 4:3 picture picker dialog for adding/removing album references."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.models import PictureItem

from .gallery_delegate import DEFAULT_TILE_WIDTH, PictureTileDelegate
from .gallery_model import PictureGalleryModel
from .gallery_view_factory import create_gallery_list_view
from .i18n import Translator
from .styles import DEFAULT_FONT_POINT_SIZE, PRIMARY_BUTTON_STYLE, apply_readable_font
from .thumbnail_loader import AsyncThumbnailLoader


class AlbumAddPicturesDialog(QDialog):
    """Allow clicking indexed pictures to toggle their membership in an album."""

    def __init__(
        self,
        *,
        album_name: str,
        pictures: tuple[PictureItem, ...],
        member_ids: frozenset[int],
        loader: AsyncThumbnailLoader,
        translator: Translator,
        on_toggle: Callable[[PictureItem], frozenset[int]],
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the modal 4:3 picture picker dialog."""
        super().__init__(parent)
        self._album_name = album_name
        self._translator = translator
        self._on_toggle = on_toggle
        self._member_ids = member_ids
        self.resize(980, 680)
        self.setWindowTitle(translator.t("album.add_dialog_title", name=album_name))

        self.header_label = QLabel()
        self.header_label.setStyleSheet("font-weight: bold;")
        self.hint_label = QLabel(translator.t("album.add_dialog_hint"))
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #4a5568;")

        self._model = PictureGalleryModel(loader, language=translator.language)
        self._delegate = PictureTileDelegate(DEFAULT_TILE_WIDTH - 20, font_point_size)
        self.list_view = create_gallery_list_view(self._model, self._delegate)
        self._model.set_pictures(pictures)
        self._model.set_album_member_ids(member_ids)

        empty_label = QLabel(translator.t("album.add_dialog_no_pictures"))
        empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_label.setWordWrap(True)
        empty_label.setStyleSheet("color: #4a5568; padding: 24px;")

        stack = QStackedWidget()
        stack.addWidget(empty_label)
        stack.addWidget(self.list_view)
        stack.setCurrentIndex(1 if pictures else 0)

        self.done_button = QPushButton(translator.t("button.done"))
        self.done_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.done_button.clicked.connect(self.accept)

        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(self.done_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)
        root.addWidget(self.header_label)
        root.addWidget(self.hint_label)
        root.addWidget(stack, stretch=1)
        root.addLayout(button_row)

        self.list_view.clicked.connect(self._on_item_clicked)
        self._update_header()
        apply_readable_font(self, font_point_size)

    def _update_header(self) -> None:
        self.header_label.setText(
            self._translator.t(
                "album.header_count",
                name=self._album_name,
                count=len(self._member_ids),
            )
        )

    def _on_item_clicked(self, index: QModelIndex) -> None:
        picture = self._model.picture_at(index.row())
        if picture is None:
            return
        updated_ids = self._on_toggle(picture)
        self._member_ids = updated_ids
        self._model.set_album_member_ids(updated_ids)
        self._update_header()


def prompt_new_album_name(parent: QWidget, translator: Translator) -> str | None:
    """Prompt the user for a new album name, returning ``None`` if canceled."""
    name, ok = QInputDialog.getText(
        parent,
        translator.t("dialog.new_album_title"),
        translator.t("dialog.new_album_prompt"),
    )
    return name if ok else None


def prompt_rename_album(
    parent: QWidget,
    translator: Translator,
    current_name: str,
) -> str | None:
    """Prompt the user for a replacement album name."""
    name, ok = QInputDialog.getText(
        parent,
        translator.t("dialog.rename_album_title"),
        translator.t("dialog.rename_album_prompt"),
        text=current_name,
    )
    return name if ok else None


def confirm_delete_album(
    parent: QWidget,
    translator: Translator,
    album_name: str,
) -> bool:
    """Ask confirmation before deleting an album (reassuring originals are kept)."""
    reply = QMessageBox.question(
        parent,
        translator.t("dialog.delete_album_title"),
        translator.t("dialog.delete_album_body", name=album_name),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return reply == QMessageBox.StandardButton.Yes


def album_error_key(error: Exception) -> str:
    """Map expected album domain exceptions to localization dictionary keys."""
    from fotoalbum.domain.errors import (
        AlbumNotFoundError,
        DuplicateAlbumNameError,
        InvalidAlbumNameError,
    )

    if isinstance(error, InvalidAlbumNameError):
        return "error.album_empty_name"
    if isinstance(error, DuplicateAlbumNameError):
        return "error.album_duplicate_name"
    if isinstance(error, AlbumNotFoundError):
        return "error.album_not_found"
    return "error.unexpected"


def run_add_pictures_dialog(
    *,
    album_name: str,
    pictures: tuple[PictureItem, ...],
    member_ids: frozenset[int],
    loader: AsyncThumbnailLoader,
    translator: Translator,
    on_toggle: Callable[[PictureItem], frozenset[int]],
    font_point_size: int,
    parent: QWidget,
) -> None:
    """Open and run the modal 4:3 picture picker dialog for an album."""
    AlbumAddPicturesDialog(
        album_name=album_name,
        pictures=pictures,
        member_ids=member_ids,
        loader=loader,
        translator=translator,
        on_toggle=on_toggle,
        font_point_size=font_point_size,
        parent=parent,
    ).exec()
