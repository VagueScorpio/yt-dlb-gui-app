"""Dialog for overriding yt-dlp and ffmpeg executable paths."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from yt_dlp_gui.core.dependencies import validate_override_path


class PathOverrideDialog(QDialog):
    """Allows the user to specify custom paths for yt-dlp and ffmpeg binaries."""

    def __init__(
        self,
        yt_dlp_override: str = "",
        ffmpeg_override: str = "",
        detected_yt_dlp: str | None = None,
        detected_ffmpeg: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._detected_yt_dlp = detected_yt_dlp
        self._detected_ffmpeg = detected_ffmpeg
        self.setWindowTitle("Dependency Path Overrides")
        self.setMinimumWidth(560)
        self._build_ui(yt_dlp_override, ffmpeg_override)

    def _build_ui(self, yt_dlp_override: str, ffmpeg_override: str) -> None:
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

        self.yt_dlp_edit = self._add_binary_row(
            grid, 0, "yt-dlp", yt_dlp_override, self._detected_yt_dlp
        )
        self.ffmpeg_edit = self._add_binary_row(
            grid, 1, "ffmpeg", ffmpeg_override, self._detected_ffmpeg
        )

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

    def _add_binary_row(
        self,
        grid: QGridLayout,
        row: int,
        tool: str,
        override: str,
        detected: str | None,
    ) -> QLineEdit:
        grid.addWidget(QLabel(f"{tool} Executable:"), row, 0)
        edit = QLineEdit(override)
        edit.setPlaceholderText(detected or f"Auto-detect {tool}")
        grid.addWidget(edit, row, 1)

        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(
            lambda: self._browse_binary(edit, f"Select {tool} Executable", detected)
        )
        grid.addWidget(browse_btn, row, 2)

        clear_btn = QPushButton("Auto")
        clear_btn.setToolTip("Clear override and use auto-detection")
        clear_btn.clicked.connect(edit.clear)
        grid.addWidget(clear_btn, row, 3)
        return edit

    def _resolve_start_dir(self, raw_text: str, detected_fallback: str | None) -> str:
        for candidate_str in (raw_text.strip(), (detected_fallback or "").strip()):
            if not candidate_str:
                continue
            expanded = Path(os.path.expandvars(candidate_str)).expanduser()
            parent = expanded if expanded.is_dir() else expanded.parent
            if parent.is_dir() and str(parent) != ".":
                return str(parent)
        return str(Path.home())

    def _browse_binary(
        self, target_edit: QLineEdit, title: str, detected_fallback: str | None
    ) -> None:
        filt = (
            "Executables (*.exe);;All Files (*)"
            if sys.platform.startswith("win")
            else "All Files (*)"
        )
        start_dir = self._resolve_start_dir(target_edit.text(), detected_fallback)
        file_path, _ = QFileDialog.getOpenFileName(self, title, start_dir, filt)
        if file_path:
            target_edit.setText(file_path)

    def accept(self) -> None:
        problems = [
            f"{tool} override is not a valid executable file:\n  {override}"
            for tool, override in (
                ("yt-dlp", self.yt_dlp_override),
                ("ffmpeg", self.ffmpeg_override),
            )
            if override and validate_override_path(override) is None
        ]
        if problems:
            QMessageBox.warning(
                self,
                "Invalid Executable Path",
                "\n\n".join(problems)
                + "\n\nPlease select an executable file or click 'Auto' to clear.",
            )
            return
        super().accept()

    @property
    def yt_dlp_override(self) -> str:
        return self.yt_dlp_edit.text().strip()

    @property
    def ffmpeg_override(self) -> str:
        return self.ffmpeg_edit.text().strip()
