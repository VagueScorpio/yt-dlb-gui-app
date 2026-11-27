"""Embedded real-time log console widget."""

from __future__ import annotations

from typing import Optional

from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LogConsoleWidget(QWidget):
    """Read-only monospace log viewer with auto-scroll, copy, and clear actions."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)

        info = QLabel("Live yt-dlp stdout / stderr stream")
        info.setObjectName("MutedLabel")
        header.addWidget(info)
        header.addStretch(1)

        self.copy_btn = QPushButton("Copy Logs")
        self.copy_btn.clicked.connect(self.copy_logs)
        header.addWidget(self.copy_btn)

        self.clear_btn = QPushButton("Clear")
        self.clear_btn.clicked.connect(self.clear)
        header.addWidget(self.clear_btn)

        layout.addLayout(header)

        self.console = QPlainTextEdit()
        self.console.setObjectName("LogConsole")
        self.console.setReadOnly(True)
        self.console.setMaximumBlockCount(5000)
        self.console.setMinimumHeight(150)
        self.console.setMaximumHeight(240)
        layout.addWidget(self.console)

    def append_line(self, text: str) -> None:
        self.console.appendPlainText(text)
        cursor = self.console.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.console.setTextCursor(cursor)

    def clear(self) -> None:
        self.console.clear()

    def copy_logs(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.console.toPlainText())
