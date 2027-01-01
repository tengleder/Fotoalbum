"""Dedicated People (Personen) tab with live local face-detection sliders."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QWidget

from fotoalbum.domain.face_models import MAX_FACES_SLIDER_ANY, FaceFilterCriteria
from fotoalbum.domain.models import Album, PictureItem

from .i18n import Translator
from .people_tab_layout import build_people_tab_ui
from .styles import DEFAULT_FONT_POINT_SIZE, PEOPLE_TAB_STYLE
from .thumbnail_loader import AsyncThumbnailLoader


class PeopleTab(QWidget):
    """Display local face-detection sliders, live preview grid, and save button."""

    scan_requested = Signal()
    filters_changed = Signal()
    save_album_requested = Signal()

    def __init__(
        self,
        loader: AsyncThumbnailLoader,
        translator: Translator,
        *,
        font_point_size: int = DEFAULT_FONT_POINT_SIZE,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the calm-teal People tab widgets and signals."""
        super().__init__(parent)
        self.setObjectName("peopleTab")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(PEOPLE_TAB_STYLE)
        self._translator = translator
        self._scanned_count = 0
        self._total_count = 0
        self._matched_count = 0
        self._busy = False
        self._albums: tuple[Album, ...] = ()
        self._selected_album_id: int | None = None
        self._updating_albums = False

        w = build_people_tab_ui(
            self, loader, translator, font_point_size=font_point_size
        )
        self.badge_label = w.badge_label
        self.scan_button = w.scan_button
        self.save_album_button = w.save_album_button
        self.summary_label = w.summary_label
        self.album_filter_label = w.album_filter_label
        self.album_filter_combo = w.album_filter_combo
        self.show_all_albums_button = w.show_all_albums_button
        self.min_size_label = w.min_size_label
        self.min_size_slider = w.min_size_slider
        self.min_size_value_label = w.min_size_value_label
        self.max_faces_label = w.max_faces_label
        self.max_faces_slider = w.max_faces_slider
        self.max_faces_value_label = w.max_faces_value_label
        self.strictness_label = w.strictness_label
        self.strictness_combo = w.strictness_combo
        self.filter_hint_label = w.filter_hint_label
        self.preview_panel = w.preview_panel

        self.scan_button.clicked.connect(self.scan_requested.emit)
        self.save_album_button.clicked.connect(self.save_album_requested.emit)
        self.album_filter_combo.currentIndexChanged.connect(
            self._on_album_filter_changed
        )
        self.show_all_albums_button.clicked.connect(self._on_show_all_albums_clicked)
        self.min_size_slider.valueChanged.connect(self._on_filter_control_changed)
        self.max_faces_slider.valueChanged.connect(self._on_filter_control_changed)
        self.strictness_combo.currentIndexChanged.connect(
            self._on_filter_control_changed
        )
        self.set_albums(())
        self.retranslate_ui(translator)

    def selected_album_id(self) -> int | None:
        """Return the selected album ID filter, or ``None`` for All pictures."""
        data = self.album_filter_combo.currentData()
        return data if isinstance(data, int) else None

    def set_albums(self, albums: tuple[Album, ...]) -> None:
        """Refresh available albums without triggering redundant filter queries."""
        self._albums = albums
        target_id = self._selected_album_id
        self._updating_albums = True
        try:
            self.album_filter_combo.clear()
            self.album_filter_combo.addItem(
                self._translator.t("viewer.all_pictures"), None
            )
            selected_index = 0
            for idx, album in enumerate(albums, start=1):
                label = f"{album.name} ({album.picture_count})"
                self.album_filter_combo.addItem(label, album.album_id)
                if target_id is not None and album.album_id == target_id:
                    selected_index = idx
            self.album_filter_combo.setCurrentIndex(selected_index)
        finally:
            self._updating_albums = False
        self._selected_album_id = self.selected_album_id()
        self.show_all_albums_button.setEnabled(self._selected_album_id is not None)

    def current_criteria(self) -> FaceFilterCriteria:
        """Return the active slider/dropdown criteria as a validated value object."""
        raw_max = self.max_faces_slider.value()
        max_faces = 0 if raw_max >= MAX_FACES_SLIDER_ANY else raw_max
        strictness_data = self.strictness_combo.currentData()
        strictness = (
            strictness_data
            if isinstance(strictness_data, str)
            and strictness_data in {"loose", "normal", "strict"}
            else "normal"
        )
        return FaceFilterCriteria(
            min_face_width_pct=self.min_size_slider.value(),
            max_faces=max_faces,
            strictness=strictness,
            album_id=self.selected_album_id(),
        )

    def set_results(
        self,
        pictures: tuple[PictureItem, ...],
        *,
        scanned_count: int,
        total_count: int,
    ) -> None:
        """Display filtered face matches and update live counts/empty states."""
        self._scanned_count = scanned_count
        self._total_count = total_count
        self._matched_count = len(pictures)
        self.preview_panel.set_pictures(pictures, has_loaded=scanned_count > 0)
        self._update_empty_label()
        self._update_summary_label()
        self._sync_buttons()

    def set_busy(self, busy: bool) -> None:
        """Disable scan/save actions while a background face scan is active."""
        self._busy = busy
        self._sync_buttons()

    def set_font_point_size(self, point_size: int) -> None:
        """Propagate accessible font size to the embedded preview panel."""
        self.preview_panel.set_font_point_size(point_size)

    def clear_image_cache(self) -> None:
        """Clear in-memory preview and single-view caches."""
        self.preview_panel.clear_image_cache()

    def shutdown(self) -> None:
        """Wait for any running original-image decode tasks in the preview."""
        self.preview_panel.shutdown()

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh all labels, slider readouts, strictness options, and preview."""
        self._translator = translator
        t = translator.t
        self.badge_label.setText(t("people.badge"))
        self.scan_button.setText(t("button.scan_people"))
        self.save_album_button.setText(t("button.save_people_album"))
        self.album_filter_label.setText(t("label.people_album_filter"))
        self.show_all_albums_button.setText(t("button.show_all_pictures"))
        self.min_size_label.setText(t("label.people_min_size"))
        self.max_faces_label.setText(t("label.people_max_faces"))
        self.strictness_label.setText(t("label.people_strictness"))
        self.filter_hint_label.setText(t("people.filter_hint"))
        album_tip = t("people.tooltip_album_filter")
        min_tip = t("people.tooltip_min_size")
        max_tip = t("people.tooltip_max_faces")
        strict_tip = t("people.tooltip_strictness")
        self.album_filter_label.setToolTip(album_tip)
        self.album_filter_combo.setToolTip(album_tip)
        self.min_size_label.setToolTip(min_tip)
        self.min_size_slider.setToolTip(min_tip)
        self.max_faces_label.setToolTip(max_tip)
        self.max_faces_slider.setToolTip(max_tip)
        self.strictness_label.setToolTip(strict_tip)
        self.strictness_combo.setToolTip(strict_tip)
        self.set_albums(self._albums)

        current_strict = self.strictness_combo.currentData()
        self.strictness_combo.blockSignals(True)
        try:
            self.strictness_combo.setItemText(0, t("people.strictness_loose"))
            self.strictness_combo.setItemText(1, t("people.strictness_normal"))
            self.strictness_combo.setItemText(2, t("people.strictness_strict"))
            idx = self.strictness_combo.findData(current_strict)
            if idx >= 0:
                self.strictness_combo.setCurrentIndex(idx)
        finally:
            self.strictness_combo.blockSignals(False)

        self.preview_panel.retranslate_ui(translator)
        self._update_value_labels()
        self._update_empty_label()
        self._update_summary_label()

    def _on_album_filter_changed(self) -> None:
        if self._updating_albums:
            return
        self._selected_album_id = self.selected_album_id()
        self.show_all_albums_button.setEnabled(self._selected_album_id is not None)
        self.filters_changed.emit()

    def _on_show_all_albums_clicked(self) -> None:
        if self.album_filter_combo.currentIndex() != 0:
            self.album_filter_combo.setCurrentIndex(0)

    def _on_filter_control_changed(self) -> None:
        self._update_value_labels()
        self.filters_changed.emit()

    def _update_value_labels(self) -> None:
        t = self._translator.t
        self.min_size_value_label.setText(f"{self.min_size_slider.value()} %")
        raw_max = self.max_faces_slider.value()
        text = (
            t("people.max_faces_any")
            if raw_max >= MAX_FACES_SLIDER_ANY
            else t("people.max_faces_count", count=raw_max)
        )
        self.max_faces_value_label.setText(text)

    def _update_empty_label(self) -> None:
        key = (
            "people.empty_not_scanned"
            if self._scanned_count == 0
            else "people.empty_no_matches"
        )
        self.preview_panel.empty_label.setText(self._translator.t(key))

    def _update_summary_label(self) -> None:
        t = self._translator.t
        if self._scanned_count == 0:
            self.summary_label.setText(t("people.summary_not_scanned"))
            return
        self.summary_label.setText(
            t(
                "people.summary_counts",
                matched=self._matched_count,
                scanned=self._scanned_count,
                total=self._total_count,
            )
        )

    def _sync_buttons(self) -> None:
        self.scan_button.setEnabled(not self._busy)
        self.save_album_button.setEnabled(not self._busy and self._matched_count > 0)
