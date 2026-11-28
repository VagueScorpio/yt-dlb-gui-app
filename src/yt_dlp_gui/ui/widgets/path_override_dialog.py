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

from yt_dlp_gui.core.bundled import is_inside_meipass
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
        self._build_ui(yt_dlp_override, ffmpeg_override, detected_yt_dlp, detected_ffmpeg)

    def _build_ui(
        self,
        yt_dlp_override: str,
        ffmpeg_override: str,
        detected_yt_dlp: str | None,
        detected_ffmpeg: str | None,
    ) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)

        desc = QLabel(
            "Leave a field blank to auto-detect from bundled standalone tools, "
            "system PATH, and standard install folders."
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
        yt_browse.clicked.connect(
            lambda: self._browse_binary(
                self.yt_dlp_edit, "Select yt-dlp Executable", self._detected_yt_dlp
            )
        )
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
        ff_browse.clicked.connect(
            lambda: self._browse_binary(
                self.ffmpeg_edit, "Select ffmpeg Executable", self._detected_ffmpeg
            )
        )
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

    def _resolve_start_dir(self, raw_text: str, detected_fallback: str | None) -> str:
        for candidate_str in (raw_text.strip(), (detected_fallback or "").strip()):
            if not candidate_str:
                continue
            expanded = Path(os.path.expandvars(candidate_str)).expanduser()
            if is_inside_meipass(expanded):
                continue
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
        problems: list[str] = []
        if self.yt_dlp_override:
            resolved_yt = validate_override_path(self.yt_dlp_override)
            if resolved_yt is None:
                problems.append(
                    f"yt-dlp override is not a valid executable file:\n  {self.yt_dlp_override}"
                )
            elif is_inside_meipass(resolved_yt):
                problems.append(
                    "yt-dlp override points inside a temporary bundled folder that will be "
                    "deleted on exit. Click 'Auto' to use the bundled binary automatically."
                )
        if self.ffmpeg_override:
            resolved_ff = validate_override_path(self.ffmpeg_override)
            if resolved_ff is None:
                problems.append(
                    f"ffmpeg override is not a valid executable file:\n  {self.ffmpeg_override}"
                )
            elif is_inside_meipass(resolved_ff):
                problems.append(
                    "ffmpeg override points inside a temporary bundled folder that will be "
                    "deleted on exit. Click 'Auto' to use the bundled binary automatically."
                )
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
