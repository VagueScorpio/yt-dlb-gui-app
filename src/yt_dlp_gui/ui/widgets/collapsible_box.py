"""Reusable collapsible drawer widget."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QPushButton, QVBoxLayout, QWidget


class CollapsibleBox(QWidget):
    """A clean collapsible container with a clickable header bar."""

    toggled = Signal(bool)

    def __init__(
        self,
        title: str,
        *,
        expanded: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._title = title
        self._expanded = expanded

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self.toggle_button = QPushButton()
        self.toggle_button.setObjectName("CollapsibleHeader")
        self.toggle_button.setCheckable(True)
        self.toggle_button.setChecked(expanded)
        self.toggle_button.clicked.connect(self._on_clicked)
        root.addWidget(self.toggle_button)

        self.content_frame = QFrame()
        self.content_frame.setObjectName("Card")
        self.content_layout = QVBoxLayout(self.content_frame)
        self.content_layout.setContentsMargins(14, 12, 14, 12)
        self.content_layout.setSpacing(10)
        self.content_frame.setVisible(expanded)
        root.addWidget(self.content_frame)

        self._update_header_text()

    def set_content_widget(self, widget: QWidget) -> None:
        self.content_layout.addWidget(widget)

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool) -> None:
        if self._expanded == expanded:
            return
        self._expanded = expanded
        self.toggle_button.setChecked(expanded)
        self.content_frame.setVisible(expanded)
        self._update_header_text()
        self.toggled.emit(expanded)

    def _on_clicked(self, checked: bool) -> None:
        self.set_expanded(checked)

    def _update_header_text(self) -> None:
        arrow = "▾" if self._expanded else "▸"
        self.toggle_button.setText(f"{arrow}  {self._title}")
