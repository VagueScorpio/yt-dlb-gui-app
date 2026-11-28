"""Pinned dependency status badges and binary override/update footer widget."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from yt_dlp_gui.core.models import DependencyInfo


class StatusFooterBar(QFrame):
    """Footer bar showing yt-dlp/ffmpeg health badges, Paths override, and Update action."""

    paths_clicked = Signal()
    update_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FooterBar")
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 7, 16, 7)
        layout.setSpacing(10)

        self.yt_dlp_badge = QLabel("yt-dlp: Checking...")
        self.yt_dlp_badge.setProperty("badge", "pending")
        layout.addWidget(self.yt_dlp_badge)

        self.ffmpeg_badge = QLabel("ffmpeg: Checking...")
        self.ffmpeg_badge.setProperty("badge", "pending")
        layout.addWidget(self.ffmpeg_badge)

        layout.addStretch(1)

        self.paths_btn = QPushButton("Paths...")
        self.paths_btn.setToolTip("Override yt-dlp or ffmpeg binary paths")
        self.paths_btn.clicked.connect(self.paths_clicked)
        layout.addWidget(self.paths_btn)

        self.update_yt_dlp_btn = QPushButton("Update yt-dlp (-U)")
        self.update_yt_dlp_btn.setToolTip("Run `yt-dlp -U` to update yt-dlp to the latest release")
        self.update_yt_dlp_btn.clicked.connect(self.update_clicked)
        layout.addWidget(self.update_yt_dlp_btn)

    @staticmethod
    def _set_badge(label: QLabel, text: str, state: str, tooltip: str = "") -> None:
        label.setText(text)
        label.setProperty("badge", state)
        label.setToolTip(tooltip)
        label.style().unpolish(label)
        label.style().polish(label)

    def set_checking(self) -> None:
        self._set_badge(self.yt_dlp_badge, "yt-dlp: Checking...", "pending", tooltip="")
        self._set_badge(self.ffmpeg_badge, "ffmpeg: Checking...", "pending", tooltip="")

    def update_dependencies(
        self,
        yt_info: DependencyInfo,
        ff_info: DependencyInfo,
        *,
        update_active: bool,
    ) -> None:
        if yt_info.found:
            if yt_info.version:
                self._set_badge(
                    self.yt_dlp_badge,
                    f"{yt_info.name}: v{yt_info.version}",
                    "ok",
                    tooltip=f"Path: {yt_info.path}",
                )
            else:
                self._set_badge(
                    self.yt_dlp_badge,
                    f"{yt_info.name}: Unverified",
                    "warn",
                    tooltip=(
                        f"Path: {yt_info.path}\n"
                        "Warning: `yt-dlp --version` failed or timed out."
                    ),
                )
            self.update_yt_dlp_btn.setEnabled(not update_active)
        else:
            self._set_badge(
                self.yt_dlp_badge,
                f"{yt_info.name}: Not Found",
                "err",
                tooltip=(
                    "yt-dlp was not found in PATH or common locations. "
                    "Click 'Paths...' to specify it."
                ),
            )
            self.update_yt_dlp_btn.setEnabled(False)

        if ff_info.found:
            if ff_info.version:
                tip = f"Path: {ff_info.path}\nVersion: {ff_info.version}"
                self._set_badge(self.ffmpeg_badge, f"{ff_info.name}: Ready", "ok", tooltip=tip)
            else:
                tip = (
                    f"Path: {ff_info.path}\n"
                    "Warning: `ffmpeg -version` failed or timed out."
                )
                self._set_badge(
                    self.ffmpeg_badge, f"{ff_info.name}: Unverified", "warn", tooltip=tip
                )
        else:
            self._set_badge(
                self.ffmpeg_badge,
                f"{ff_info.name}: Missing",
                "warn",
                tooltip=(
                    "ffmpeg is required for merging streams, audio extraction, and thumbnails. "
                    "Click 'Paths...' to specify it."
                ),
            )

    def set_updating(self, updating: bool, *, yt_dlp_found: bool) -> None:
        if updating:
            self.update_yt_dlp_btn.setEnabled(False)
            self.update_yt_dlp_btn.setText("Updating...")
        else:
            self.update_yt_dlp_btn.setEnabled(yt_dlp_found)
            self.update_yt_dlp_btn.setText("Update yt-dlp (-U)")

    def set_update_enabled(self, enabled: bool) -> None:
        self.update_yt_dlp_btn.setEnabled(enabled)
