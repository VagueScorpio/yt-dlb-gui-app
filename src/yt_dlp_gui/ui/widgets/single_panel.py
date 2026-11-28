"""Single URL download tab widget."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class SingleDownloadPanel(QWidget):
    """Single URL input bar, Paste/Clear controls, and live progress indicator."""

    url_changed = Signal()
    download_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(
            "Paste video or playlist URL (YouTube, Instagram, X, TikTok, etc.)..."
        )
        self.url_input.textChanged.connect(self._emit_url_changed)
        self.url_input.returnPressed.connect(self.download_requested)
        url_row.addWidget(self.url_input, 1)

        self.paste_btn = QPushButton("Paste")
        self.paste_btn.setToolTip("Paste URL from system clipboard")
        self.paste_btn.clicked.connect(self.paste_url)
        url_row.addWidget(self.paste_btn)

        self.clear_url_btn = QPushButton("Clear")
        self.clear_url_btn.clicked.connect(self.url_input.clear)
        url_row.addWidget(self.clear_url_btn)
        layout.addLayout(url_row)

        prog_row = QHBoxLayout()
        prog_row.setSpacing(10)
        self.single_progress_bar = QProgressBar()
        self.single_progress_bar.setRange(0, 100)
        self.single_progress_bar.setValue(0)
        self.single_progress_bar.setFormat("Idle")
        prog_row.addWidget(self.single_progress_bar, 1)

        self.single_status_label = QLabel("Ready")
        self.single_status_label.setObjectName("MutedLabel")
        self.single_status_label.setMinimumWidth(160)
        self.single_status_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        prog_row.addWidget(self.single_status_label)
        layout.addLayout(prog_row)

    def _emit_url_changed(self, *_args) -> None:
        self.url_changed.emit()

    def paste_url(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            text = clipboard.text().strip()
            if text:
                self.url_input.setText(text)

    def set_starting(self) -> None:
        self.single_progress_bar.setValue(0)
        self.single_progress_bar.setFormat("Starting...")
        self.single_status_label.setText("Downloading...")
        self.single_status_label.setToolTip("")

    def set_stopping(self) -> None:
        self.single_status_label.setText("Stopping...")

    def set_progress(self, percent: float, detail: str) -> None:
        if percent >= 0:
            self.single_progress_bar.setValue(round(percent))
            self.single_progress_bar.setFormat(f"{percent:.1f}%")
        if detail:
            self.single_status_label.setText(detail[:48])
            self.single_status_label.setToolTip(detail)

    def set_title(self, title: str) -> None:
        self.single_status_label.setText(title[:48])
        self.single_status_label.setToolTip(title)

    def set_finished(self, exit_code: int, cancelled: bool, error_msg: str) -> str:
        """Update progress/status widgets on completion and return a log summary line."""
        if cancelled:
            self.single_progress_bar.setFormat("Stopped")
            self.single_status_label.setText("Stopped by user")
            self.single_status_label.setToolTip("Stopped by user")
            return "--- Download stopped by user ---"
        if exit_code == 0:
            self.single_progress_bar.setValue(100)
            self.single_progress_bar.setFormat("100% - Complete")
            self.single_status_label.setText("Download complete")
            self.single_status_label.setToolTip("Download complete")
            return "--- Download completed successfully ---"
        full_err = error_msg or f"Error (code {exit_code})"
        self.single_progress_bar.setFormat("Failed")
        self.single_status_label.setText(full_err[:48])
        self.single_status_label.setToolTip(full_err)
        return f"--- Download failed: {error_msg} ---"
