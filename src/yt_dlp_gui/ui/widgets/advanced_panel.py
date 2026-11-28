"""Advanced & Power-User Options drawer content widget."""

from __future__ import annotations

from collections.abc import Callable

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
        self._cookie_source_getter: Callable[[], BrowserCookieSource] | None = None
        self._cookie_source_setter: Callable[[BrowserCookieSource], None] | None = None
        self._fallback_cookie_source: BrowserCookieSource = BrowserCookieSource.NONE
        self.social_mode_btn: QPushButton = QPushButton("Social Media Mode Preset (IG / X / TikTok)")
        self.social_mode_btn.setCheckable(True)
        self._build_ui()

    def bind_auth_controls(
        self,
        *,
        social_mode_btn: QPushButton,
        get_cookie_source: Callable[[], BrowserCookieSource],
        set_cookie_source: Callable[[BrowserCookieSource], None],
    ) -> None:
        """Bind backwards-compatible accessors to MainWindow's always-visible Auth card."""
        self.social_mode_btn = social_mode_btn
        self._cookie_source_getter = get_cookie_source
        self._cookie_source_setter = set_cookie_source

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # Row 1: Global Config Toggle + SponsorBlock
        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        self.use_system_config_cb = QCheckBox("Use System yt-dlp Config")
        self.use_system_config_cb.setToolTip(
            "Unchecked (default) passes --ignore-config so your global yt-dlp config "
            "(~/.config/yt-dlp/config on Linux or %APPDATA%\\yt-dlp\\config.txt on Windows) "
            "does not conflict with GUI presets."
        )
        self.use_system_config_cb.toggled.connect(self._emit_changed)
        top_row.addWidget(self.use_system_config_cb)

        top_row.addStretch(1)

        top_row.addWidget(QLabel("SponsorBlock:"))
        self.sponsorblock_combo = QComboBox()
        for mode in SponsorBlockMode:
            self.sponsorblock_combo.addItem(mode.value, mode.value)
        self.sponsorblock_combo.currentIndexChanged.connect(self._emit_changed)
        top_row.addWidget(self.sponsorblock_combo)
        root.addLayout(top_row)

        # Grid for timestamps
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        # Clip / Timestamp Trimming
        grid.addWidget(QLabel("Clip Start (HH:MM:SS):"), 0, 0)
        self.clip_start_edit = QLineEdit()
        self.clip_start_edit.setPlaceholderText("e.g. 00:01:15")
        self.clip_start_edit.setToolTip("Optional start timestamp for --download-sections")
        self.clip_start_edit.textChanged.connect(self._emit_changed)
        grid.addWidget(self.clip_start_edit, 0, 1)

        grid.addWidget(QLabel("Clip End (HH:MM:SS):"), 0, 2)
        self.clip_end_edit = QLineEdit()
        self.clip_end_edit.setPlaceholderText("e.g. 00:03:45")
        self.clip_end_edit.setToolTip("Optional end timestamp for --download-sections")
        self.clip_end_edit.textChanged.connect(self._emit_changed)
        grid.addWidget(self.clip_end_edit, 0, 3)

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

    def current_cookie_source(self) -> BrowserCookieSource:
        if self._cookie_source_getter is not None:
            return self._cookie_source_getter()
        return self._fallback_cookie_source

    def set_cookie_source(self, source: BrowserCookieSource) -> None:
        if self._cookie_source_setter is not None:
            self._cookie_source_setter(source)
            return
        self._fallback_cookie_source = source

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
