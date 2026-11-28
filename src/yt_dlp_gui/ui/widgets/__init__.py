"""Custom reusable PySide6 widgets."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtWidgets import QComboBox


def set_combo_by_data(combo: QComboBox, value: object) -> None:
    """Select the combo item whose userData matches `value`, if present."""
    idx = combo.findData(value)
    if idx >= 0:
        combo.setCurrentIndex(idx)
