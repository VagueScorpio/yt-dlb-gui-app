"""Dialog for overriding yt-dlp and ffmpeg executable paths."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class PathOverrideDialog(QDialog):
    """Allows the user to specify custom paths for yt-dlp and ffmpeg binaries."""

    def __init__(
        self,
        yt_dlp_override: str = "",
        ffmpeg_override: str = "",
        detected_yt_dlp: Optional[str] = None,
        detected_ffmpeg: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Dependency Path Overrides")
        self.setMinimumWidth(560)
        self._build_ui(yt_dlp_override, ffmpeg_override, detected_yt_dlp, detected_ffmpeg)

    def _build_ui(
        self,
        yt_dlp_override: str,
        ffmpeg_override: str,
        detected_yt_dlp: Optional[str],
        detected_ffmpeg: Optional[str],
    ) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)

        desc = QLabel(
            "Leave a field blank to auto-detect from system PATH and standard install folders."
        )
        desc.setWordWrap(True)
        desc.setObjectName("MutedLabel")
        root.addWidget(desc)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        # yt-dlp
        grid.addWidget(QLabel("yt-dlp Executable:"), 0, 0)
        self.yt_dlp_edit = QLineEdit(yt_dlp_override)
        self.yt_dlp_edit.setPlaceholderText(detected_yt_dlp or "Auto-detect yt-dlp")
        grid.addWidget(self.yt_dlp_edit, 0, 1)

        yt_browse = QPushButton("Browse...")
        yt_browse.clicked.connect(lambda: self._browse_binary(self.yt_dlp_edit, "Select yt-dlp Executable"))
        grid.addWidget(yt_browse, 0, 2)

        yt_clear = QPushButton("Auto")
        yt_clear.setToolTip("Clear override and use auto-detection")
        yt_clear.clicked.connect(self.yt_dlp_edit.clear)
        grid.addWidget(yt_clear, 0, 3)

        # ffmpeg
        grid.addWidget(QLabel("ffmpeg Executable:"), 1, 0)
        self.ffmpeg_edit = QLineEdit(ffmpeg_override)
        self.ffmpeg_edit.setPlaceholderText(detected_ffmpeg or "Auto-detect ffmpeg")
        grid.addWidget(self.ffmpeg_edit, 1, 1)

        ff_browse = QPushButton("Browse...")
        ff_browse.clicked.connect(lambda: self._browse_binary(self.ffmpeg_edit, "Select ffmpeg Executable"))
        grid.addWidget(ff_browse, 1, 2)

        ff_clear = QPushButton("Auto")
        ff_clear.setToolTip("Clear override and use auto-detection")
        ff_clear.clicked.connect(self.ffmpeg_edit.clear)
        grid.addWidget(ff_clear, 1, 3)

        grid.setColumnStretch(1, 1)
        root.addLayout(grid)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_row.addWidget(buttons)
        root.addLayout(btn_row)

    def _browse_binary(self, target_edit: QLineEdit, title: str) -> None:
        filt = "Executables (*.exe);;All Files (*)" if sys.platform.startswith("win") else "All Files (*)"
        start_dir = str(Path(target_edit.text()).parent) if target_edit.text().strip() else str(Path.home())
        file_path, _ = QFileDialog.getOpenFileName(self, title, start_dir, filt)
        if file_path:
            target_edit.setText(file_path)

    @property
    def yt_dlp_override(self) -> str:
        return self.yt_dlp_edit.text().strip()

    @property
    def ffmpeg_override(self) -> str:
        return self.ffmpeg_edit.text().strip()
