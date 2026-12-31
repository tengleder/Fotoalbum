"""Inclusive start/end date filter bar displaying the selected picture count."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from fotoalbum.domain.models import DateRange

from .i18n import Translator
from .styles import PANEL_STYLE, SECONDARY_BUTTON_STYLE


def _to_qdate(value: date) -> QDate:
    return QDate(value.year, value.month, value.day)


def _to_date(value: QDate) -> date:
    return date(value.year(), value.month(), value.day())


class DateFilterBar(QFrame):
    """Restrict displayed pictures by start/end date and show selected count."""

    filter_changed = Signal(object)

    def __init__(
        self,
        translator: Translator,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the date range toggle, pickers, reset, and count label."""
        super().__init__(parent)
        self.setObjectName("panel")
        self.setStyleSheet(PANEL_STYLE)
        self._translator = translator
        self._updating = False
        self._selected_count = 0
        self._total_count = 0

        self.enable_checkbox: QCheckBox = QCheckBox()
        self.from_label: QLabel = QLabel()
        self.from_edit: QDateEdit = QDateEdit()
        self.from_edit.setCalendarPopup(True)
        self.from_edit.setDate(QDate(2000, 1, 1))
        self.to_label: QLabel = QLabel()
        self.to_edit: QDateEdit = QDateEdit()
        self.to_edit.setCalendarPopup(True)
        self.to_edit.setDate(QDate.currentDate())
        self.reset_button: QPushButton = QPushButton()
        self.reset_button.setStyleSheet(SECONDARY_BUTTON_STYLE)
        self.selection_count_label: QLabel = QLabel()
        self.selection_count_label.setStyleSheet("color: #1a365d; font-weight: bold;")

        self._build_layout()
        self._connect_signals()
        self._update_enabled_state()
        self.retranslate_ui(translator)

    def _build_layout(self) -> None:
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(10)
        row.addWidget(self.enable_checkbox)
        row.addWidget(self.from_label)
        row.addWidget(self.from_edit)
        row.addWidget(self.to_label)
        row.addWidget(self.to_edit)
        row.addWidget(self.reset_button)
        row.addStretch()
        row.addWidget(self.selection_count_label)

    def _connect_signals(self) -> None:
        self.enable_checkbox.toggled.connect(self._on_toggle)
        self.from_edit.dateChanged.connect(self._emit_if_active)
        self.to_edit.dateChanged.connect(self._emit_if_active)
        self.reset_button.clicked.connect(self.reset_filter)

    def current_range(self) -> DateRange | None:
        """Return the active :class:`DateRange`, or ``None`` when disabled."""
        if not self.enable_checkbox.isChecked():
            return None
        return DateRange(
            start=_to_date(self.from_edit.date()),
            end=_to_date(self.to_edit.date()),
        )

    def set_date_bounds(
        self,
        earliest: date | None,
        latest: date | None,
    ) -> None:
        """Update default picker values from catalog date bounds when inactive."""
        if earliest is None or latest is None or self.enable_checkbox.isChecked():
            return
        self._updating = True
        try:
            self.from_edit.setDate(_to_qdate(earliest))
            self.to_edit.setDate(_to_qdate(latest))
        finally:
            self._updating = False

    def set_selection_counts(self, selected: int, total: int) -> None:
        """Display how many images match the active date range."""
        self._selected_count = selected
        self._total_count = total
        self._refresh_count_label()

    def reset_filter(self) -> None:
        """Disable date filtering and emit ``None`` to show all pictures."""
        self.enable_checkbox.setChecked(False)

    def retranslate_ui(self, translator: Translator) -> None:
        """Refresh labels, date format, and localized count text."""
        self._translator = translator
        self.enable_checkbox.setText(translator.t("checkbox.filter_dates"))
        self.from_label.setText(translator.t("label.date_from"))
        self.to_label.setText(translator.t("label.date_to"))
        self.reset_button.setText(translator.t("button.reset_dates"))
        date_format = "dd.MM.yyyy" if translator.language == "de" else "yyyy-MM-dd"
        self.from_edit.setDisplayFormat(date_format)
        self.to_edit.setDisplayFormat(date_format)
        self._refresh_count_label()

    def _refresh_count_label(self) -> None:
        if self.enable_checkbox.isChecked():
            text = self._translator.t(
                "filter.selected_count",
                selected=self._selected_count,
                total=self._total_count,
            )
        else:
            text = self._translator.t("filter.all_count", total=self._total_count)
        self.selection_count_label.setText(text)

    def _update_enabled_state(self) -> None:
        enabled = self.enable_checkbox.isChecked()
        self.from_edit.setEnabled(enabled)
        self.to_edit.setEnabled(enabled)
        self.reset_button.setEnabled(enabled)

    def _on_toggle(self) -> None:
        self._update_enabled_state()
        self._refresh_count_label()
        self._emit_filter()

    def _emit_if_active(self) -> None:
        if self.enable_checkbox.isChecked() and not self._updating:
            self._emit_filter()

    def _emit_filter(self) -> None:
        if self._updating:
            return
        self.filter_changed.emit(
            (
                _to_date(self.from_edit.date()),
                _to_date(self.to_edit.date()),
            )
            if self.enable_checkbox.isChecked()
            else None
        )
