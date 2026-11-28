"""Advanced & Power-User Options drawer content widget."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from yt_dlp_gui.core.models import BrowserCookieSource, SponsorBlockMode


class AdvancedOptionsPanel(QWidget):
    """Houses peripheral and power-user yt-dlp flags inside a collapsible drawer."""

    options_changed = Signal()
    social_mode_toggled = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # Row 1: One-click Social Media Mode Preset + Global Config Toggle
        preset_row = QHBoxLayout()
        preset_row.setSpacing(12)

        self.social_mode_btn = QPushButton("Social Media Mode Preset (IG / X / TikTok)")
        self.social_mode_btn.setObjectName("SocialPresetButton")
        self.social_mode_btn.setCheckable(True)
        self.social_mode_btn.setToolTip(
            "Clears strict height caps for vertical/non-standard social videos, "
            "sets Uploader - Title filename template, and enables browser cookies."
        )
        self.social_mode_btn.toggled.connect(self._on_social_toggled)
        preset_row.addWidget(self.social_mode_btn)

        self.use_system_config_cb = QCheckBox("Use System yt-dlp Config")
        self.use_system_config_cb.setToolTip(
            "Unchecked (default) passes --ignore-config so your global yt-dlp config "
            "(~/.config/yt-dlp/config on Linux or %APPDATA%\\yt-dlp\\config.txt on Windows) "
            "does not conflict with GUI presets."
        )
        self.use_system_config_cb.toggled.connect(self._emit_changed)
        preset_row.addWidget(self.use_system_config_cb)
        preset_row.addStretch(1)
        root.addLayout(preset_row)

        # Grid for dropdowns & timestamps
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        # Browser Cookies
        grid.addWidget(QLabel("Browser Cookies:"), 0, 0)
        self.cookies_combo = QComboBox()
        for src in BrowserCookieSource:
            self.cookies_combo.addItem(src.value, src.value)
        self.cookies_combo.setToolTip(
            "Pass --cookies-from-browser to bypass YouTube bot checks and IG/X login walls."
        )
        self.cookies_combo.currentIndexChanged.connect(self._emit_changed)
        grid.addWidget(self.cookies_combo, 0, 1)

        # SponsorBlock
        grid.addWidget(QLabel("SponsorBlock:"), 0, 2)
        self.sponsorblock_combo = QComboBox()
        for mode in SponsorBlockMode:
            self.sponsorblock_combo.addItem(mode.value, mode.value)
        self.sponsorblock_combo.currentIndexChanged.connect(self._emit_changed)
        grid.addWidget(self.sponsorblock_combo, 0, 3)

        # Clip / Timestamp Trimming
        grid.addWidget(QLabel("Clip Start (HH:MM:SS):"), 1, 0)
        self.clip_start_edit = QLineEdit()
        self.clip_start_edit.setPlaceholderText("e.g. 00:01:15")
        self.clip_start_edit.setToolTip("Optional start timestamp for --download-sections")
        self.clip_start_edit.textChanged.connect(self._emit_changed)
        grid.addWidget(self.clip_start_edit, 1, 1)

        grid.addWidget(QLabel("Clip End (HH:MM:SS):"), 1, 2)
        self.clip_end_edit = QLineEdit()
        self.clip_end_edit.setPlaceholderText("e.g. 00:03:45")
        self.clip_end_edit.setToolTip("Optional end timestamp for --download-sections")
        self.clip_end_edit.textChanged.connect(self._emit_changed)
        grid.addWidget(self.clip_end_edit, 1, 3)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        root.addLayout(grid)

        # Checkboxes section: Subtitles & Metadata
        checks_grid = QGridLayout()
        checks_grid.setHorizontalSpacing(18)
        checks_grid.setVerticalSpacing(8)

        self.embed_thumbnail_cb = QCheckBox("Embed Thumbnail (--embed-thumbnail)")
        self.embed_thumbnail_cb.setChecked(True)
        self.embed_thumbnail_cb.setToolTip(
            "Automatically omitted for WAV and WebM formats, which do not support embedded thumbnails in yt-dlp."
        )
        self.embed_thumbnail_cb.toggled.connect(self._emit_changed)
        checks_grid.addWidget(self.embed_thumbnail_cb, 0, 0)

        self.embed_metadata_cb = QCheckBox("Embed Metadata (--embed-metadata)")
        self.embed_metadata_cb.setChecked(True)
        self.embed_metadata_cb.toggled.connect(self._emit_changed)
        checks_grid.addWidget(self.embed_metadata_cb, 0, 1)

        self.embed_subs_cb = QCheckBox("Embed Subtitles (en.*, auto-subs)")
        self.embed_subs_cb.setToolTip(
            '--write-subs --write-auto-subs --sub-langs "en.*" --embed-subs'
        )
        self.embed_subs_cb.toggled.connect(self._emit_changed)
        checks_grid.addWidget(self.embed_subs_cb, 1, 0)

        self.save_srt_cb = QCheckBox("Save Separate .srt File (--convert-subs srt)")
        self.save_srt_cb.toggled.connect(self._emit_changed)
        checks_grid.addWidget(self.save_srt_cb, 1, 1)

        self.download_archive_cb = QCheckBox(
            "Use Download Archive (archive.txt in target folder)"
        )
        self.download_archive_cb.setToolTip(
            "Logs downloaded video IDs to archive.txt to prevent duplicate downloads."
        )
        self.download_archive_cb.toggled.connect(self._emit_changed)
        checks_grid.addWidget(self.download_archive_cb, 2, 0, 1, 2)

        root.addLayout(checks_grid)

        # Playlist controls row
        playlist_row = QHBoxLayout()
        playlist_row.setSpacing(12)

        self.allow_playlist_cb = QCheckBox(
            "Allow Full Playlist (unchecked = Single Video Only --no-playlist)"
        )
        self.allow_playlist_cb.toggled.connect(self._on_playlist_toggled)
        playlist_row.addWidget(self.allow_playlist_cb)

        playlist_row.addWidget(QLabel("Playlist Range:"))
        self.playlist_range_edit = QLineEdit()
        self.playlist_range_edit.setPlaceholderText("e.g. 1:5,8")
        self.playlist_range_edit.setFixedWidth(130)
        self.playlist_range_edit.setEnabled(False)
        self.playlist_range_edit.textChanged.connect(self._emit_changed)
        playlist_row.addWidget(self.playlist_range_edit)
        playlist_row.addStretch(1)
        root.addLayout(playlist_row)

        # Custom raw flags row
        raw_row = QHBoxLayout()
        raw_row.setSpacing(10)
        raw_row.addWidget(QLabel("Custom Raw Flags:"))
        self.custom_flags_edit = QLineEdit()
        self.custom_flags_edit.setPlaceholderText(
            "Optional extra yt-dlp flags, e.g. --limit-rate 5M --geo-bypass"
        )
        self.custom_flags_edit.textChanged.connect(self._emit_changed)
        raw_row.addWidget(self.custom_flags_edit, 1)
        root.addLayout(raw_row)

    def _emit_changed(self, *_args) -> None:
        self.options_changed.emit()

    def _on_playlist_toggled(self, checked: bool) -> None:
        self.playlist_range_edit.setEnabled(checked)
        self.options_changed.emit()

    def _on_social_toggled(self, checked: bool) -> None:
        self.social_mode_toggled.emit(checked)

    def current_cookie_source(self) -> BrowserCookieSource:
        val = self.cookies_combo.currentData()
        try:
            return BrowserCookieSource(val)
        except ValueError:
            return BrowserCookieSource.NONE

    def set_cookie_source(self, source: BrowserCookieSource) -> None:
        idx = self.cookies_combo.findData(source.value)
        if idx >= 0:
            self.cookies_combo.setCurrentIndex(idx)

    def current_sponsorblock(self) -> SponsorBlockMode:
        val = self.sponsorblock_combo.currentData()
        try:
            return SponsorBlockMode(val)
        except ValueError:
            return SponsorBlockMode.OFF

    def set_sponsorblock(self, mode: SponsorBlockMode) -> None:
        idx = self.sponsorblock_combo.findData(mode.value)
        if idx >= 0:
            self.sponsorblock_combo.setCurrentIndex(idx)
