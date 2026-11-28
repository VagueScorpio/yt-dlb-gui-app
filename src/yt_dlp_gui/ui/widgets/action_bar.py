"""Pinned Live Command Preview and primary Download/Stop action bar widget."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class ActionFooterBar(QFrame):
    """Displays live command preview, Copy button, log toggle, Stop, and Download buttons."""

    toggle_logs_clicked = Signal()
    stop_clicked = Signal()
    download_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FooterBar")

        self._copy_reset_timer = QTimer(self)
        self._copy_reset_timer.setSingleShot(True)
        self._copy_reset_timer.timeout.connect(self._reset_copy_button_label)

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(8)

        preview_row = QHBoxLayout()
        preview_row.setSpacing(8)

        preview_lbl = QLabel("Command Preview:")
        preview_lbl.setObjectName("MutedLabel")
        preview_row.addWidget(preview_lbl)

        self.command_preview_edit = QLineEdit()
        self.command_preview_edit.setObjectName("CommandPreview")
        self.command_preview_edit.setReadOnly(True)
        self.command_preview_edit.setToolTip("Exact yt-dlp CLI command that will be executed")
        preview_row.addWidget(self.command_preview_edit, 1)

        self.copy_cmd_btn = QPushButton("Copy")
        self.copy_cmd_btn.setFixedWidth(78)
        self.copy_cmd_btn.clicked.connect(self.copy_preview)
        preview_row.addWidget(self.copy_cmd_btn)
        layout.addLayout(preview_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.show_logs_btn = QPushButton("Toggle Log Drawer")
        self.show_logs_btn.clicked.connect(self.toggle_logs_clicked)
        btn_row.addWidget(self.show_logs_btn)

        btn_row.addStretch(1)

        self.stop_single_btn = QPushButton("Stop")
        self.stop_single_btn.setObjectName("DangerButton")
        self.stop_single_btn.setEnabled(False)
        self.stop_single_btn.clicked.connect(self.stop_clicked)
        btn_row.addWidget(self.stop_single_btn)

        self.download_btn = QPushButton("Download")
        self.download_btn.setObjectName("PrimaryButton")
        self.download_btn.setMinimumWidth(160)
        self.download_btn.clicked.connect(self.download_clicked)
        btn_row.addWidget(self.download_btn)

        layout.addLayout(btn_row)

    def set_preview(self, preview: str) -> None:
        self.command_preview_edit.setText(preview)
        self.command_preview_edit.setCursorPosition(0)

    def copy_preview(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.command_preview_edit.text())
            self.copy_cmd_btn.setText("Copied!")
            self._copy_reset_timer.start(1400)

    def _reset_copy_button_label(self) -> None:
        self.copy_cmd_btn.setText("Copy")

    def sync_state(
        self,
        *,
        single_running: bool,
        batch_running: bool,
        on_batch_tab: bool,
        batch_stop_enabled: bool,
        update_active: bool = False,
        single_stopping: bool = False,
    ) -> None:
        self.download_btn.setEnabled(not (single_running or batch_running or update_active))
        self.download_btn.setText("Start Queue" if on_batch_tab else "Download")
        if batch_running:
            self.stop_single_btn.setEnabled(batch_stop_enabled)
            self.stop_single_btn.setText("Stop Queue")
        else:
            self.stop_single_btn.setEnabled(single_running and not single_stopping)
            self.stop_single_btn.setText("Stopping..." if single_stopping else "Stop")

    def stop_timers(self) -> None:
        self._copy_reset_timer.stop()
