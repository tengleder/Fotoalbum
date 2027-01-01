"""Modal 4:3 picture picker dialog with staged Cancel / Apply selection."""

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
from .styles import (
    ALBUM_PANEL_STYLE,
    ALBUM_PRIMARY_BUTTON_STYLE,
    ALBUM_TAB_STYLE,
    DEFAULT_FONT_POINT_SIZE,
    SECONDARY_BUTTON_STYLE,
    apply_readable_font,
)
from .thumbnail_loader import AsyncThumbnailLoader


class AlbumAddPicturesDialog(QDialog):
    """Reuse DateFilterBar and PicturePreviewPanel with Cancel/Apply staging."""

    def __init__(
        self,
        *,
        album_name: str,
        query_pictures: Callable[[DateRange | None], OrganizationSummary],
        member_ids: frozenset[int],
        loader: AsyncThumbnailLoader,
        translator: Translator,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the warm-amber modal picker sized to ~80% of ``parent``."""
        super().__init__(parent)
        self.setObjectName("albumDialog")
        self.setStyleSheet(ALBUM_TAB_STYLE)
        self._album_name = album_name
        self._query_pictures = query_pictures
        self._translator = translator
        self._saved_member_ids = member_ids
        self._pending_member_ids: set[int] = set(member_ids)
        if parent is not None and parent.width() > 0 and parent.height() > 0:
            self.resize(
                max(860, round(parent.width() * 0.80)),
                max(600, round(parent.height() * 0.80)),
            )
        else:
            self.resize(980, 680)
        self.setWindowTitle(translator.t("album.add_dialog_title", name=album_name))

        self.header_label = QLabel()
        self.header_label.setStyleSheet("color: #78350f; font-weight: bold;")
        self.summary_label = QLabel()
        self.summary_label.setStyleSheet("color: #78350f;")
        self.hint_label = QLabel(translator.t("album.add_dialog_hint"))
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #92400e; font-weight: bold;")

        self.date_filter_bar = DateFilterBar(translator)
        self.date_filter_bar.setStyleSheet(ALBUM_PANEL_STYLE)
        self.preview_panel = PicturePreviewPanel(
            loader, translator, font_point_size=font_point_size
        )

        self.cancel_button = QPushButton(translator.t("button.cancel"))
        self.cancel_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.cancel_button.clicked.connect(self.reject)

        self.apply_button = QPushButton(translator.t("button.apply"))
        self.apply_button.setStyleSheet(ALBUM_PRIMARY_BUTTON_STYLE)
        self.apply_button.clicked.connect(self.accept)

        button_row = QHBoxLayout()
        button_row.addWidget(self.cancel_button)
        button_row.addStretch()
        button_row.addWidget(self.apply_button)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)
        header_row = QHBoxLayout()
        header_row.addWidget(self.header_label, stretch=1)
        header_row.addWidget(self.summary_label)
        root.addLayout(header_row)
        root.addWidget(self.hint_label)
        root.addWidget(self.date_filter_bar)
        root.addWidget(self.preview_panel, stretch=1)
        root.addLayout(button_row)

        self.date_filter_bar.filter_changed.connect(self._on_filter_changed)
        self.preview_panel.picture_clicked.connect(self._on_picture_clicked)

        self._load_range(None)
        self._update_header()
        apply_readable_font(self, font_point_size)

    def selected_member_ids(self) -> frozenset[int]:
        """Return the staged picture ID set without modifying the database."""
        return frozenset(self._pending_member_ids)

    def _load_range(self, date_range: DateRange | None) -> None:
        summary = self._query_pictures(date_range)
        total = summary.total_catalog_count
        count = total if total is not None else summary.picture_count
        self.date_filter_bar.set_date_bounds(summary.earliest_date, summary.latest_date)
        self.date_filter_bar.set_selection_counts(summary.picture_count, count)
        self.preview_panel.set_pictures(summary.pictures, has_loaded=count > 0)
        self._sync_marks()

    def _sync_marks(self) -> None:
        self.preview_panel.set_album_selection_mode(
            True, frozenset(self._pending_member_ids), self._saved_member_ids
        )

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
                count=len(self._pending_member_ids),
            )
        )
        saved, pending = self._saved_member_ids, self._pending_member_ids
        self.summary_label.setText(
            self._translator.t(
                "album.add_dialog_summary",
                saved=len(saved & pending),
                added=len(pending - saved),
                removed=len(saved - pending),
            )
        )

    def _on_picture_clicked(self, picture: object) -> None:
        if not isinstance(picture, PictureItem) or picture.picture_id is None:
            return
        if picture.picture_id in self._pending_member_ids:
            self._pending_member_ids.discard(picture.picture_id)
        else:
            self._pending_member_ids.add(picture.picture_id)
        self._sync_marks()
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
    if result.cancelled:
        return (
            "status.albums_from_subfolders_cancelled",
            {"created": result.albums_created, "linked": result.pictures_linked},
        )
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
    font_point_size: int,
    parent: QWidget,
) -> frozenset[int] | None:
    """Run the picker and return staged IDs on Apply, or ``None`` on Cancel."""
    dialog = AlbumAddPicturesDialog(
        album_name=album_name,
        query_pictures=query_pictures,
        member_ids=member_ids,
        loader=loader,
        translator=translator,
        font_point_size=font_point_size,
        parent=parent,
    )
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return dialog.selected_member_ids()
    return None
