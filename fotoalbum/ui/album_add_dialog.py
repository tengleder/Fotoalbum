"""Full-featured 4:3 picture picker dialog reusing Bilder tab navigation."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from fotoalbum.domain.models import (
    DateRange,
    OrganizationSummary,
    PictureItem,
    SubfolderAlbumResult,
)

from .date_filter_bar import DateFilterBar
from .i18n import Translator
from .preview_panel import PicturePreviewPanel
from .styles import DEFAULT_FONT_POINT_SIZE, PRIMARY_BUTTON_STYLE, apply_readable_font
from .thumbnail_loader import AsyncThumbnailLoader


class AlbumAddPicturesDialog(QDialog):
    """Reuse DateFilterBar and PicturePreviewPanel for consistent album picking."""

    def __init__(
        self,
        *,
        album_name: str,
        query_pictures: Callable[[DateRange | None], OrganizationSummary],
        member_ids: frozenset[int],
        loader: AsyncThumbnailLoader,
        translator: Translator,
        on_toggle: Callable[[PictureItem], frozenset[int]],
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the modal picker sized to ~80% of ``parent``."""
        super().__init__(parent)
        self._album_name = album_name
        self._query_pictures = query_pictures
        self._translator = translator
        self._on_toggle = on_toggle
        self._member_ids = member_ids
        if parent is not None and parent.width() > 0 and parent.height() > 0:
            self.resize(
                max(860, round(parent.width() * 0.80)),
                max(600, round(parent.height() * 0.80)),
            )
        else:
            self.resize(980, 680)
        self.setWindowTitle(translator.t("album.add_dialog_title", name=album_name))

        self.header_label = QLabel()
        self.header_label.setStyleSheet("font-weight: bold;")
        self.hint_label = QLabel(translator.t("album.add_dialog_hint"))
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #14532d; font-weight: bold;")

        self.date_filter_bar = DateFilterBar(translator)
        self.preview_panel = PicturePreviewPanel(
            loader, translator, font_point_size=font_point_size
        )
        self.preview_panel.set_album_selection_mode(True, member_ids)

        self.done_button = QPushButton(translator.t("button.done"))
        self.done_button.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.done_button.clicked.connect(self.accept)

        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(self.done_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)
        root.addWidget(self.header_label)
        root.addWidget(self.hint_label)
        root.addWidget(self.date_filter_bar)
        root.addWidget(self.preview_panel, stretch=1)
        root.addLayout(button_row)

        self.date_filter_bar.filter_changed.connect(self._on_filter_changed)
        self.preview_panel.picture_clicked.connect(self._on_picture_clicked)

        self._load_range(None)
        self._update_header()
        apply_readable_font(self, font_point_size)

    def _load_range(self, date_range: DateRange | None) -> None:
        summary = self._query_pictures(date_range)
        total = summary.total_catalog_count
        count = total if total is not None else summary.picture_count
        self.date_filter_bar.set_date_bounds(summary.earliest_date, summary.latest_date)
        self.date_filter_bar.set_selection_counts(summary.picture_count, count)
        self.preview_panel.set_pictures(summary.pictures, has_loaded=count > 0)
        self.preview_panel.set_album_selection_mode(True, self._member_ids)

    def _on_filter_changed(self, bounds: object) -> None:
        if isinstance(bounds, tuple) and len(bounds) == 2:
            start, end = bounds
            if isinstance(start, date) and isinstance(end, date):
                if start <= end:
                    self._load_range(DateRange(start=start, end=end))
                return
        self._load_range(None)

    def _update_header(self) -> None:
        self.header_label.setText(
            self._translator.t(
                "album.header_count",
                name=self._album_name,
                count=len(self._member_ids),
            )
        )

    def _on_picture_clicked(self, picture: object) -> None:
        if not isinstance(picture, PictureItem):
            return
        updated_ids = self._on_toggle(picture)
        self._member_ids = updated_ids
        self.preview_panel.set_album_selection_mode(True, updated_ids)
        self._update_header()

    def done(self, result: int) -> None:
        """Stop preview prefetch timers and viewer workers before closing."""
        self.preview_panel.shutdown()
        super().done(result)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        """Shut down embedded preview panel cleanly when closed."""
        self.preview_panel.shutdown()
        super().closeEvent(event)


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


def subfolder_result_status(
    result: SubfolderAlbumResult,
) -> tuple[str, dict[str, object]]:
    """Return localization key and params summarizing subfolder album creation."""
    if result.subfolder_count == 0:
        return ("status.albums_from_subfolders_none", {})
    if result.albums_created == 0 and result.pictures_linked == 0:
        return ("status.albums_from_subfolders_unchanged", {})
    return (
        "status.albums_from_subfolders_done",
        {"created": result.albums_created, "linked": result.pictures_linked},
    )


def run_add_pictures_dialog(
    *,
    album_name: str,
    query_pictures: Callable[[DateRange | None], OrganizationSummary],
    member_ids: frozenset[int],
    loader: AsyncThumbnailLoader,
    translator: Translator,
    on_toggle: Callable[[PictureItem], frozenset[int]],
    font_point_size: int,
    parent: QWidget,
) -> None:
    """Open and run the 80%-size picture picker reusing Bilder tab widgets."""
    AlbumAddPicturesDialog(
        album_name=album_name,
        query_pictures=query_pictures,
        member_ids=member_ids,
        loader=loader,
        translator=translator,
        on_toggle=on_toggle,
        font_point_size=font_point_size,
        parent=parent,
    ).exec()
