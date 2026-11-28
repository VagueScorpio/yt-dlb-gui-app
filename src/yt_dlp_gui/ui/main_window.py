"""Main window for the cross-platform yt-dlp Desktop GUI."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from yt_dlp_gui import APP_NAME, __version__
from yt_dlp_gui.core.command_builder import CommandBuilder, CommandBuilderError
from yt_dlp_gui.core.config_store import (
    ConfigStore,
    ensure_directory,
    open_folder_in_file_manager,
)
from yt_dlp_gui.core.models import (
    AppSettings,
    AudioFormat,
    BrowserCookieSource,
    DependencyInfo,
    DownloadOptions,
    FilenameTemplatePreset,
    QualityPreset,
    QueueItem,
    SponsorBlockMode,
    VideoContainer,
)
from yt_dlp_gui.core.runner import (
    BatchDownloadManager,
    DependencyCheckWorker,
    DownloadTaskWorker,
    UpdateYtDlpWorker,
)
from yt_dlp_gui.ui.theme import get_stylesheet
from yt_dlp_gui.ui.widgets.about_dialog import AboutDialog
from yt_dlp_gui.ui.widgets.advanced_panel import AdvancedOptionsPanel
from yt_dlp_gui.ui.widgets.batch_panel import BatchQueuePanel
from yt_dlp_gui.ui.widgets.collapsible_box import CollapsibleBox
from yt_dlp_gui.ui.widgets.log_drawer import LogConsoleWidget
from yt_dlp_gui.ui.widgets.path_override_dialog import PathOverrideDialog

SocialSavedState = tuple[QualityPreset, FilenameTemplatePreset, BrowserCookieSource, bool]
_DEFAULT_PRE_SOCIAL_STATE: SocialSavedState = (
    QualityPreset.P720,
    FilenameTemplatePreset.CLEAN_TITLE,
    BrowserCookieSource.NONE,
    False,
)


class MainWindow(QMainWindow):
    """Primary desktop window assembling single/batch downloads, options, preview, and logs."""

    def __init__(
        self,
        config_store: ConfigStore | None = None,
        *,
        auto_check_deps: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config_store = config_store or ConfigStore()
        self.settings: AppSettings = self.config_store.load()

        self.yt_dlp_info = DependencyInfo(name="yt-dlp")
        self.ffmpeg_info = DependencyInfo(name="ffmpeg")

        self._dep_worker: DependencyCheckWorker | None = None
        self._dep_recheck_pending: bool = False
        self._update_worker: UpdateYtDlpWorker | None = None
        self._single_worker: DownloadTaskWorker | None = None
        self._single_active: bool = False
        self._single_stopping: bool = False
        self._update_active: bool = False
        self._finishing_threads: set[QThread] = set()
        self._batch_manager = BatchDownloadManager(parent=self)

        self._last_video_quality: QualityPreset = QualityPreset.P720
        self._selected_video_container: VideoContainer = VideoContainer.MP4
        self._selected_audio_format: AudioFormat = AudioFormat.MP3
        self._last_cookie_browser: BrowserCookieSource = BrowserCookieSource.FIREFOX
        self._social_saved_state: SocialSavedState | None = None
        self._sync_depth: int = 0

        self._copy_reset_timer = QTimer(self)
        self._copy_reset_timer.setSingleShot(True)
        self._copy_reset_timer.timeout.connect(self._reset_copy_button_label)

        self.setWindowTitle(f"{APP_NAME} v{__version__}")
        self.resize(self.settings.window_width, self.settings.window_height)
        self.setMinimumSize(780, 620)

        self._build_ui()
        self._connect_batch_signals()
        self._apply_settings(self.settings)
        self._apply_theme(self.settings.theme)
        self._sync_action_state()
        self._refresh_command_preview()

        if auto_check_deps:
            QTimer.singleShot(50, self.check_dependencies)

    @contextmanager
    def _sync_guard(self) -> Iterator[None]:
        """Reentrant guard suppressing slot side effects during multi-control updates."""
        self._sync_depth += 1
        try:
            yield
        finally:
            self._sync_depth -= 1

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Scrollable main body
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        body = QVBoxLayout(scroll_content)
        body.setContentsMargins(16, 14, 16, 12)
        body.setSpacing(12)

        body.addLayout(self._build_header())
        body.addWidget(self._build_input_tabs())
        body.addWidget(self._build_destination_card())
        body.addWidget(self._build_quality_card())
        body.addWidget(self._build_auth_card())

        # Collapsible Advanced Options Drawer
        self.advanced_panel = AdvancedOptionsPanel()
        self.advanced_panel.bind_auth_controls(
            social_mode_btn=self.social_mode_btn,
            get_cookie_source=self.current_cookie_source,
            set_cookie_source=self.set_cookie_source,
        )
        self.advanced_panel.options_changed.connect(self._refresh_command_preview)

        self.advanced_drawer = CollapsibleBox("Advanced Options", expanded=False)
        self.advanced_drawer.set_content_widget(self.advanced_panel)
        body.addWidget(self.advanced_drawer)

        # Collapsible Real-Time Log Drawer
        self.log_console = LogConsoleWidget()
        self.log_drawer = CollapsibleBox("Real-Time Log Console", expanded=False)
        self.log_drawer.set_content_widget(self.log_console)
        body.addWidget(self.log_drawer)

        body.addStretch(1)
        scroll.setWidget(scroll_content)
        outer.addWidget(scroll, 1)

        # Pinned Live Command Preview + Download Action Section
        outer.addWidget(self._build_action_section())

        # Pinned Footer Status Bar (Dependency badges + Path Override + Update)
        outer.addWidget(self._build_footer())

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        subtitle = QLabel("Cross-platform desktop interface for yt-dlp (Windows 11 & Linux)")
        subtitle.setObjectName("AppSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        row.addLayout(title_col)

        row.addStretch(1)

        self.about_btn = QPushButton("About / Licenses")
        self.about_btn.setToolTip(
            "View third-party notices, GPL-3.0 / LGPL-3.0 / MIT license texts, and bundle manifest"
        )
        self.about_btn.clicked.connect(self._open_about_dialog)
        row.addWidget(self.about_btn)

        self.theme_toggle_btn = QPushButton("Light Theme")
        self.theme_toggle_btn.setToolTip("Switch between Dark and Light appearance")
        self.theme_toggle_btn.clicked.connect(self._toggle_theme)
        row.addWidget(self.theme_toggle_btn)

        return row

    def _build_input_tabs(self) -> QTabWidget:
        self.mode_tabs = QTabWidget()

        # Tab 1: Single URL
        self._single_tab = QWidget()
        s_layout = QVBoxLayout(self._single_tab)
        s_layout.setContentsMargins(14, 12, 14, 12)
        s_layout.setSpacing(10)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(
            "Paste video or playlist URL (YouTube, Instagram, X, TikTok, etc.)..."
        )
        self.url_input.textChanged.connect(self._refresh_command_preview)
        self.url_input.returnPressed.connect(self.start_single_download)
        url_row.addWidget(self.url_input, 1)

        self.paste_btn = QPushButton("Paste")
        self.paste_btn.setToolTip("Paste URL from system clipboard")
        self.paste_btn.clicked.connect(self._paste_url)
        url_row.addWidget(self.paste_btn)

        self.clear_url_btn = QPushButton("Clear")
        self.clear_url_btn.clicked.connect(self.url_input.clear)
        url_row.addWidget(self.clear_url_btn)
        s_layout.addLayout(url_row)

        # Single download live progress indicator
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
        s_layout.addLayout(prog_row)

        self.mode_tabs.addTab(self._single_tab, "Single URL")

        # Tab 2: Batch Queue
        self.batch_panel = BatchQueuePanel()
        self.batch_panel.table.itemSelectionChanged.connect(self._refresh_command_preview)
        self.batch_panel.queue_changed.connect(self._refresh_command_preview)
        self.mode_tabs.addTab(self.batch_panel, "Batch Queue")

        self.mode_tabs.currentChanged.connect(self._on_mode_tab_changed)
        self._on_mode_tab_changed(0)

        return self.mode_tabs

    def _on_mode_tab_changed(self, index: int) -> None:
        for i in range(self.mode_tabs.count()):
            page = self.mode_tabs.widget(i)
            if page is None:
                continue
            if i == index:
                page.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            else:
                page.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            page.adjustSize()
        self.mode_tabs.adjustSize()
        self.mode_tabs.updateGeometry()
        if hasattr(self, "download_btn"):
            self._sync_action_state()
        if hasattr(self, "command_preview_edit"):
            self._refresh_command_preview()

    def _build_destination_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        sec = QLabel("DESTINATION & FILENAME")
        sec.setObjectName("SectionTitle")
        layout.addWidget(sec)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        # Download Folder Picker
        grid.addWidget(QLabel("Download Folder:"), 0, 0)
        self.folder_edit = QLineEdit()
        self.folder_edit.setPlaceholderText("~/Downloads/yt-dlp")
        self.folder_edit.textChanged.connect(self._refresh_command_preview)
        grid.addWidget(self.folder_edit, 0, 1)

        self.browse_folder_btn = QPushButton("Browse...")
        self.browse_folder_btn.clicked.connect(self._browse_folder)
        grid.addWidget(self.browse_folder_btn, 0, 2)

        self.open_folder_btn = QPushButton("Open Folder")
        self.open_folder_btn.setToolTip("Open download directory in system file manager")
        self.open_folder_btn.clicked.connect(self._open_folder)
        grid.addWidget(self.open_folder_btn, 0, 3)

        # Filename Template Selector
        grid.addWidget(QLabel("Filename Template:"), 1, 0)
        self.template_combo = QComboBox()
        for preset in FilenameTemplatePreset:
            label = (
                f"{preset.value}  ({preset.template})"
                if preset is not FilenameTemplatePreset.CUSTOM
                else preset.value
            )
            self.template_combo.addItem(label, preset.value)
        self.template_combo.currentIndexChanged.connect(self._on_template_preset_changed)
        grid.addWidget(self.template_combo, 1, 1, 1, 3)

        # Conditional Custom Template input
        self.custom_template_label = QLabel("Custom Template:")
        self.custom_template_edit = QLineEdit("%(title)s.%(ext)s")
        self.custom_template_edit.setPlaceholderText("e.g. %(uploader)s/%(title)s [%(id)s].%(ext)s")
        self.custom_template_edit.textChanged.connect(self._refresh_command_preview)
        grid.addWidget(self.custom_template_label, 2, 0)
        grid.addWidget(self.custom_template_edit, 2, 1, 1, 3)
        self.custom_template_label.setVisible(False)
        self.custom_template_edit.setVisible(False)

        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        return card

    def _build_quality_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        sec = QLabel("QUALITY, FORMAT & EXECUTION")
        sec.setObjectName("SectionTitle")
        layout.addWidget(sec)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        grid.addWidget(QLabel("Quality / Resolution:"), 0, 0)
        self.quality_combo = QComboBox()
        for q in QualityPreset:
            self.quality_combo.addItem(q.value, q.value)
        self.quality_combo.currentIndexChanged.connect(self._on_quality_changed)
        grid.addWidget(self.quality_combo, 0, 1)

        self.format_label = QLabel("Container / Extension:")
        grid.addWidget(self.format_label, 0, 2)
        self.format_combo = QComboBox()
        self._populate_format_combo(audio_mode=False)
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
        grid.addWidget(self.format_combo, 0, 3)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        layout.addLayout(grid)

        toggles_row = QHBoxLayout()
        toggles_row.setSpacing(20)

        self.audio_extract_cb = QCheckBox("Extract Audio Only")
        self.audio_extract_cb.setToolTip(
            "Switches output format selector to Audio Mode (MP3, M4A, FLAC, OPUS, WAV)."
        )
        self.audio_extract_cb.toggled.connect(self._on_audio_extract_toggled)
        toggles_row.addWidget(self.audio_extract_cb)

        self.external_terminal_cb = QCheckBox("Run in External Terminal (Auto-Close on Complete)")
        self.external_terminal_cb.setToolTip(
            "Launches yt-dlp in a native OS terminal window that automatically closes on success "
            "and pauses on error."
        )
        toggles_row.addWidget(self.external_terminal_cb)

        toggles_row.addStretch(1)
        layout.addLayout(toggles_row)

        return card

    def _build_auth_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setSpacing(10)
        sec = QLabel("SOCIAL MEDIA & ACCOUNT ACCESS (COOKIES)")
        sec.setObjectName("SectionTitle")
        header_row.addWidget(sec)
        header_row.addStretch(1)

        self.social_mode_btn = QPushButton("Social Media Mode Preset (IG / X / TikTok)")
        self.social_mode_btn.setObjectName("SocialPresetButton")
        self.social_mode_btn.setCheckable(True)
        self.social_mode_btn.setToolTip(
            "Clears strict height caps for vertical/non-standard social videos, "
            "sets Uploader - Title filename template, and enables Firefox browser cookies."
        )
        self.social_mode_btn.toggled.connect(self._on_social_mode_toggled)
        header_row.addWidget(self.social_mode_btn)
        layout.addLayout(header_row)

        # Row 1: Primary switches
        switch_row = QHBoxLayout()
        switch_row.setSpacing(18)

        self.cookies_enable_cb = QCheckBox("Pass Browser Cookies (--cookies-from-browser)")
        self.cookies_enable_cb.setToolTip(
            "Log into Instagram, X, TikTok, or YouTube in your desktop browser first, "
            "then enable this switch to pass your active login session for age-restricted "
            "or permission-gated posts."
        )
        self.cookies_enable_cb.toggled.connect(self._on_cookies_enable_toggled)
        switch_row.addWidget(self.cookies_enable_cb)

        self.cookies_file_cb = QCheckBox("Use cookies.txt File (--cookies)")
        self.cookies_file_cb.setToolTip(
            "Pass an exported Netscape-format cookies.txt file instead of reading a live "
            "browser database (avoids Windows Chromium cookie database locks)."
        )
        self.cookies_file_cb.toggled.connect(self._on_cookies_file_toggled)
        switch_row.addWidget(self.cookies_file_cb)

        switch_row.addStretch(1)
        layout.addLayout(switch_row)

        # Row 2: Browser & Profile selector
        browser_grid = QGridLayout()
        browser_grid.setHorizontalSpacing(10)
        browser_grid.setVerticalSpacing(8)

        self.cookies_browser_label = QLabel("Browser:")
        browser_grid.addWidget(self.cookies_browser_label, 0, 0)

        self.cookies_browser_combo = QComboBox()
        for src in BrowserCookieSource:
            if src is BrowserCookieSource.NONE:
                continue
            label = (
                f"{src.value} (Recommended on Windows)"
                if src is BrowserCookieSource.FIREFOX
                else src.value
            )
            self.cookies_browser_combo.addItem(label, src.value)
        self.cookies_browser_combo.setToolTip(
            "Select the desktop browser where you are logged into the platform. "
            "Firefox is recommended on Windows because Chromium browsers lock their cookie DB while open."
        )
        self.cookies_browser_combo.currentIndexChanged.connect(self._on_cookies_browser_changed)
        browser_grid.addWidget(self.cookies_browser_combo, 0, 1)

        self.cookies_profile_label = QLabel("Profile (optional):")
        browser_grid.addWidget(self.cookies_profile_label, 0, 2)

        self.cookies_profile_edit = QLineEdit()
        self.cookies_profile_edit.setPlaceholderText("Default (e.g. default-release, Profile 1)")
        self.cookies_profile_edit.setToolTip(
            "Optional browser profile name appended as --cookies-from-browser <browser>:<profile>"
        )
        self.cookies_profile_edit.textChanged.connect(self._refresh_command_preview)
        browser_grid.addWidget(self.cookies_profile_edit, 0, 3)

        # Row 3: Cookies file picker (shown when Use cookies.txt File is enabled)
        self.cookies_file_label = QLabel("Cookies File:")
        browser_grid.addWidget(self.cookies_file_label, 1, 0)

        file_row = QHBoxLayout()
        file_row.setSpacing(8)
        self.cookies_file_edit = QLineEdit()
        self.cookies_file_edit.setPlaceholderText("Select exported Netscape cookies.txt file...")
        self.cookies_file_edit.textChanged.connect(self._on_cookies_file_text_changed)
        file_row.addWidget(self.cookies_file_edit, 1)

        self.cookies_file_browse_btn = QPushButton("Browse...")
        self.cookies_file_browse_btn.clicked.connect(self._browse_cookies_file)
        file_row.addWidget(self.cookies_file_browse_btn)
        browser_grid.addLayout(file_row, 1, 1, 1, 3)

        browser_grid.setColumnStretch(1, 1)
        browser_grid.setColumnStretch(3, 1)
        layout.addLayout(browser_grid)

        # Row 4: Contextual login / Windows Chromium cookie-lock hint banner
        self.cookies_hint_label = QLabel()
        self.cookies_hint_label.setObjectName("CookieHint")
        self.cookies_hint_label.setWordWrap(True)
        layout.addWidget(self.cookies_hint_label)

        self._update_cookies_ui_state()
        return card

    def _build_action_section(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("FooterBar")
        layout = QVBoxLayout(bar)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(8)

        # Live Command Preview Bar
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
        self.copy_cmd_btn.clicked.connect(self._copy_command_preview)
        preview_row.addWidget(self.copy_cmd_btn)
        layout.addLayout(preview_row)

        # Primary Download / Stop Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.show_logs_btn = QPushButton("Toggle Log Drawer")
        self.show_logs_btn.clicked.connect(
            lambda: self.log_drawer.set_expanded(not self.log_drawer.is_expanded())
        )
        btn_row.addWidget(self.show_logs_btn)

        btn_row.addStretch(1)

        self.stop_single_btn = QPushButton("Stop")
        self.stop_single_btn.setObjectName("DangerButton")
        self.stop_single_btn.setEnabled(False)
        self.stop_single_btn.clicked.connect(self._on_pinned_stop_clicked)
        btn_row.addWidget(self.stop_single_btn)

        self.download_btn = QPushButton("Download")
        self.download_btn.setObjectName("PrimaryButton")
        self.download_btn.setMinimumWidth(160)
        self.download_btn.clicked.connect(self.start_single_download)
        btn_row.addWidget(self.download_btn)

        layout.addLayout(btn_row)
        return bar

    def _build_footer(self) -> QFrame:
        footer = QFrame()
        footer.setObjectName("FooterBar")
        layout = QHBoxLayout(footer)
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
        self.paths_btn.clicked.connect(self._open_path_overrides)
        layout.addWidget(self.paths_btn)

        self.update_yt_dlp_btn = QPushButton("Update yt-dlp (-U)")
        self.update_yt_dlp_btn.setToolTip("Run `yt-dlp -U` to update yt-dlp to the latest release")
        self.update_yt_dlp_btn.clicked.connect(self.run_yt_dlp_update)
        layout.addWidget(self.update_yt_dlp_btn)

        return footer

    # ------------------------------------------------------------------
    # State & Options Synchronization
    # ------------------------------------------------------------------
    def _sync_action_state(self) -> None:
        """Keep pinned Download/Stop buttons, Update button, and BatchQueuePanel mutually consistent."""
        single_running = self._single_active
        batch_running = self._batch_manager.is_running
        any_running = single_running or batch_running
        busy_for_download = any_running or self._update_active
        on_batch_tab = self.mode_tabs.currentWidget() is self.batch_panel

        self.download_btn.setEnabled(not busy_for_download)
        self.download_btn.setText("Start Queue" if on_batch_tab else "Download")

        if batch_running:
            self.stop_single_btn.setEnabled(self.batch_panel.stop_queue_btn.isEnabled())
            self.stop_single_btn.setText("Stop Queue")
        else:
            self.stop_single_btn.setEnabled(single_running and not self._single_stopping)
            self.stop_single_btn.setText("Stopping..." if self._single_stopping else "Stop")

        if hasattr(self, "update_yt_dlp_btn"):
            self.update_yt_dlp_btn.setEnabled(
                self.yt_dlp_info.found and not self._update_active and not any_running
            )

        self.batch_panel.set_external_busy(single_running or self._update_active)

    def current_quality(self) -> QualityPreset:
        try:
            return QualityPreset(self.quality_combo.currentData())
        except ValueError:
            return QualityPreset.P720

    def current_template_preset(self) -> FilenameTemplatePreset:
        try:
            return FilenameTemplatePreset(self.template_combo.currentData())
        except ValueError:
            return FilenameTemplatePreset.CLEAN_TITLE

    def current_format(self) -> VideoContainer | AudioFormat:
        val = self.format_combo.currentData()
        if self.audio_extract_cb.isChecked() or self.current_quality() is QualityPreset.AUDIO_ONLY:
            try:
                return AudioFormat(val)
            except ValueError:
                return self._selected_audio_format
        try:
            return VideoContainer(val)
        except ValueError:
            return self._selected_video_container

    def _populate_format_combo(self, *, audio_mode: bool) -> None:
        with self._sync_guard():
            self.format_combo.clear()
            if audio_mode:
                self.format_label.setText("Audio Format:")
                for fmt in AudioFormat:
                    self.format_combo.addItem(fmt.value, fmt.value)
                idx = self.format_combo.findData(self._selected_audio_format.value)
                self.format_combo.setCurrentIndex(max(0, idx))
            else:
                self.format_label.setText("Container / Extension:")
                for container in VideoContainer:
                    self.format_combo.addItem(container.value, container.value)
                idx = self.format_combo.findData(self._selected_video_container.value)
                self.format_combo.setCurrentIndex(max(0, idx))

    def _on_quality_changed(self) -> None:
        if self._sync_depth > 0:
            return
        quality = self.current_quality()
        with self._sync_guard():
            if quality is QualityPreset.AUDIO_ONLY:
                self.audio_extract_cb.setChecked(True)
                self._populate_format_combo(audio_mode=True)
            else:
                self._last_video_quality = quality
                if self.audio_extract_cb.isChecked():
                    # If user explicitly picked a video resolution, return to video mode
                    self.audio_extract_cb.setChecked(False)
                    self._populate_format_combo(audio_mode=False)
        self._refresh_command_preview()

    def _on_audio_extract_toggled(self, checked: bool) -> None:
        if self._sync_depth > 0:
            return
        with self._sync_guard():
            if checked:
                self._populate_format_combo(audio_mode=True)
            else:
                if self.current_quality() is QualityPreset.AUDIO_ONLY:
                    idx = self.quality_combo.findData(self._last_video_quality.value)
                    if idx >= 0:
                        self.quality_combo.setCurrentIndex(idx)
                self._populate_format_combo(audio_mode=False)
        self._refresh_command_preview()

    def _on_format_changed(self) -> None:
        if self._sync_depth > 0:
            return
        val = self.format_combo.currentData()
        if self.audio_extract_cb.isChecked() or self.current_quality() is QualityPreset.AUDIO_ONLY:
            try:
                self._selected_audio_format = AudioFormat(val)
            except ValueError:
                pass
        else:
            try:
                self._selected_video_container = VideoContainer(val)
            except ValueError:
                pass
        self._refresh_command_preview()

    def _on_template_preset_changed(self) -> None:
        preset = self.current_template_preset()
        is_custom = preset is FilenameTemplatePreset.CUSTOM
        self.custom_template_label.setVisible(is_custom)
        self.custom_template_edit.setVisible(is_custom)
        self._refresh_command_preview()

    def current_cookie_source(self) -> BrowserCookieSource:
        if not self.cookies_enable_cb.isChecked() or self.cookies_file_cb.isChecked():
            return BrowserCookieSource.NONE
        val = self.cookies_browser_combo.currentData()
        try:
            return BrowserCookieSource(val)
        except ValueError:
            return BrowserCookieSource.FIREFOX

    def set_cookie_source(self, source: BrowserCookieSource) -> None:
        with self._sync_guard():
            if source is BrowserCookieSource.NONE:
                self.cookies_enable_cb.setChecked(False)
            else:
                self._last_cookie_browser = source
                idx = self.cookies_browser_combo.findData(source.value)
                if idx >= 0:
                    self.cookies_browser_combo.setCurrentIndex(idx)
                self.cookies_file_cb.setChecked(False)
                self.cookies_enable_cb.setChecked(True)
            self._update_cookies_ui_state()
        self._refresh_command_preview()

    def _selected_browser_in_combo(self) -> BrowserCookieSource:
        val = self.cookies_browser_combo.currentData()
        try:
            src = BrowserCookieSource(val)
            return src if src is not BrowserCookieSource.NONE else BrowserCookieSource.FIREFOX
        except ValueError:
            return BrowserCookieSource.FIREFOX

    def _on_cookies_enable_toggled(self, checked: bool) -> None:
        if self._sync_depth > 0:
            return
        with self._sync_guard():
            if checked:
                self.cookies_file_cb.setChecked(False)
                idx = self.cookies_browser_combo.findData(self._last_cookie_browser.value)
                if idx >= 0:
                    self.cookies_browser_combo.setCurrentIndex(idx)
            self._update_cookies_ui_state()
        self._refresh_command_preview()

    def _on_cookies_file_toggled(self, checked: bool) -> None:
        if self._sync_depth > 0:
            return
        with self._sync_guard():
            if checked:
                self.cookies_enable_cb.setChecked(False)
            self._update_cookies_ui_state()
        self._refresh_command_preview()

    def _on_cookies_browser_changed(self) -> None:
        if self._sync_depth > 0:
            return
        self._last_cookie_browser = self._selected_browser_in_combo()
        self._update_cookies_ui_state()
        self._refresh_command_preview()

    def _on_cookies_file_text_changed(self) -> None:
        if self._sync_depth > 0:
            return
        self._update_cookies_ui_state()
        self._refresh_command_preview()

    def _browse_cookies_file(self) -> None:
        current = self.cookies_file_edit.text().strip()
        start_dir = str(Path(current).parent) if current else str(Path.home())
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Netscape cookies.txt File",
            start_dir,
            "Cookies Files (*.txt);;All Files (*)",
        )
        if file_path:
            with self._sync_guard():
                self.cookies_file_edit.setText(file_path)
                self.cookies_enable_cb.setChecked(False)
                self.cookies_file_cb.setChecked(True)
                self._update_cookies_ui_state()
            self._refresh_command_preview()

    def _set_cookie_hint(self, text: str, state: str) -> None:
        self.cookies_hint_label.setText(text)
        self.cookies_hint_label.setProperty("hintState", state)
        self.cookies_hint_label.style().unpolish(self.cookies_hint_label)
        self.cookies_hint_label.style().polish(self.cookies_hint_label)

    def _update_cookies_ui_state(self) -> None:
        browser_on = self.cookies_enable_cb.isChecked()
        file_on = self.cookies_file_cb.isChecked()

        self.cookies_browser_label.setEnabled(browser_on)
        self.cookies_browser_combo.setEnabled(browser_on)
        self.cookies_profile_label.setEnabled(browser_on)
        self.cookies_profile_edit.setEnabled(browser_on)

        self.cookies_file_label.setVisible(file_on)
        self.cookies_file_edit.setVisible(file_on)
        self.cookies_file_browse_btn.setVisible(file_on)

        if file_on:
            if self.cookies_file_edit.text().strip():
                self._set_cookie_hint(
                    "Cookies file mode (--cookies): Passes your exported Netscape cookies.txt "
                    "session without triggering Windows Chromium cookie database locks.",
                    "ok",
                )
            else:
                self._set_cookie_hint(
                    "Select an exported Netscape-format cookies.txt file above, or switch to "
                    "'Pass Browser Cookies' with Firefox.",
                    "warn",
                )
            return

        if not browser_on:
            self._set_cookie_hint(
                "Guest mode: Instagram, X, and age-restricted or sensitive posts may be blocked. "
                "Log in via your desktop browser first, verify you can view the post, then enable "
                "'Pass Browser Cookies'.",
                "muted",
            )
            return

        selected = self._selected_browser_in_combo()
        if selected.is_chromium_based:
            self._set_cookie_hint(
                f"Windows Note ({selected.value}): Chromium-based browsers (Chrome, Edge, Brave) "
                "lock their cookie databases while running, causing permission errors. Switch to "
                "Firefox, close the browser completely before downloading, or use a cookies.txt file.",
                "warn",
            )
        else:
            self._set_cookie_hint(
                "Firefox selected (Recommended): Log into Instagram / X / YouTube in Firefox and "
                "confirm you can view the post normally. Passes --cookies-from-browser firefox "
                "without Windows Chromium database lock errors.",
                "ok",
            )

    def _on_social_mode_toggled(self, enabled: bool) -> None:
        if self._sync_depth > 0:
            return
        if enabled:
            self._social_saved_state = (
                self.current_quality(),
                self.current_template_preset(),
                self.current_cookie_source(),
                self.audio_extract_cb.isChecked(),
            )
            with self._sync_guard():
                # Clear strict height cap & ensure video mode for vertical social clips
                self.audio_extract_cb.setChecked(False)
                self._populate_format_combo(audio_mode=False)
                best_idx = self.quality_combo.findData(QualityPreset.BEST.value)
                if best_idx >= 0:
                    self.quality_combo.setCurrentIndex(best_idx)

                tmpl_idx = self.template_combo.findData(FilenameTemplatePreset.UPLOADER_TITLE.value)
                if tmpl_idx >= 0:
                    self.template_combo.setCurrentIndex(tmpl_idx)
                self.custom_template_label.setVisible(False)
                self.custom_template_edit.setVisible(False)

                if (
                    not self.cookies_file_cb.isChecked()
                    and self.current_cookie_source() is BrowserCookieSource.NONE
                ):
                    self.set_cookie_source(BrowserCookieSource.FIREFOX)
        else:
            prev_q, prev_tmpl, prev_cookies, prev_audio = (
                self._social_saved_state
                if self._social_saved_state is not None
                else _DEFAULT_PRE_SOCIAL_STATE
            )
            self._social_saved_state = None
            with self._sync_guard():
                q_idx = self.quality_combo.findData(prev_q.value)
                if q_idx >= 0:
                    self.quality_combo.setCurrentIndex(q_idx)
                self.audio_extract_cb.setChecked(prev_audio)
                self._populate_format_combo(
                    audio_mode=prev_audio or prev_q is QualityPreset.AUDIO_ONLY
                )
                t_idx = self.template_combo.findData(prev_tmpl.value)
                if t_idx >= 0:
                    self.template_combo.setCurrentIndex(t_idx)
                is_custom = prev_tmpl is FilenameTemplatePreset.CUSTOM
                self.custom_template_label.setVisible(is_custom)
                self.custom_template_edit.setVisible(is_custom)
                if not self.cookies_file_cb.isChecked():
                    self.set_cookie_source(prev_cookies)

        self._refresh_command_preview()

    def build_options(self) -> DownloadOptions:
        """Collect all current UI control states into a DownloadOptions object."""
        quality = self.current_quality()
        template_preset = self.current_template_preset()
        use_file = self.cookies_file_cb.isChecked()
        return DownloadOptions(
            output_dir=self.folder_edit.text().strip(),
            filename_preset=template_preset,
            custom_filename_template=self.custom_template_edit.text().strip(),
            quality=quality,
            extract_audio=self.audio_extract_cb.isChecked(),
            video_container=self._selected_video_container,
            audio_format=self._selected_audio_format,
            run_in_external_terminal=self.external_terminal_cb.isChecked(),
            use_system_config=self.advanced_panel.use_system_config_cb.isChecked(),
            social_media_mode=self.social_mode_btn.isChecked(),
            cookies_browser=BrowserCookieSource.NONE if use_file else self.current_cookie_source(),
            cookies_browser_profile=(
                "" if use_file or not self.cookies_enable_cb.isChecked() else self.cookies_profile_edit.text().strip()
            ),
            cookies_file=self.cookies_file_edit.text().strip() if use_file else "",
            embed_subtitles=self.advanced_panel.embed_subs_cb.isChecked(),
            save_srt_subtitles=self.advanced_panel.save_srt_cb.isChecked(),
            embed_thumbnail=self.advanced_panel.embed_thumbnail_cb.isChecked(),
            embed_metadata=self.advanced_panel.embed_metadata_cb.isChecked(),
            sponsorblock=self.advanced_panel.current_sponsorblock(),
            clip_start=self.advanced_panel.clip_start_edit.text().strip(),
            clip_end=self.advanced_panel.clip_end_edit.text().strip(),
            allow_playlist=self.advanced_panel.allow_playlist_cb.isChecked(),
            playlist_range=self.advanced_panel.playlist_range_edit.text().strip(),
            use_download_archive=self.advanced_panel.download_archive_cb.isChecked(),
            custom_raw_flags=self.advanced_panel.custom_flags_edit.text().strip(),
        )

    def _effective_ffmpeg_arg(self, *, for_preview: bool = False) -> str | None:
        """Return explicit --ffmpeg-location path whenever overridden or found outside PATH."""
        if not self.ffmpeg_info.path:
            return None
        if for_preview and (self.ffmpeg_info.is_bundled or self.ffmpeg_info.is_managed):
            return None
        if self.ffmpeg_info.is_override or not self.ffmpeg_info.in_path:
            return self.ffmpeg_info.path
        return None

    def create_command_builder(self, *, for_preview: bool = False) -> CommandBuilder:
        ff_path = self._effective_ffmpeg_arg(for_preview=for_preview)
        if for_preview:
            yt_path = (
                self.yt_dlp_info.path
                if (
                    self.yt_dlp_info.path
                    and not self.yt_dlp_info.is_bundled
                    and not self.yt_dlp_info.is_managed
                    and (self.yt_dlp_info.is_override or not self.yt_dlp_info.in_path)
                )
                else "yt-dlp"
            )
            return CommandBuilder(yt_dlp_path=yt_path, ffmpeg_path=ff_path)
        return CommandBuilder(
            yt_dlp_path=self.yt_dlp_info.path or "yt-dlp",
            ffmpeg_path=ff_path,
        )

    def _refresh_command_preview(self) -> None:
        if self._sync_depth > 0:
            return
        options = self.build_options()
        builder = self.create_command_builder(for_preview=True)
        if self.mode_tabs.currentWidget() is self.batch_panel:
            preview_url = self.batch_panel.selected_or_first_url() or "<BATCH_URL>"
        else:
            preview_url = self.url_input.text()
        preview = builder.format_preview(options, preview_url)
        self.command_preview_edit.setText(preview)
        self.command_preview_edit.setCursorPosition(0)

    # ------------------------------------------------------------------
    # Settings Load / Save & Theme
    # ------------------------------------------------------------------
    def _apply_settings(self, s: AppSettings) -> None:
        with self._sync_guard():
            self.folder_edit.setText(s.output_dir)

            # Template
            try:
                t_preset = FilenameTemplatePreset(s.filename_preset)
            except ValueError:
                t_preset = FilenameTemplatePreset.CLEAN_TITLE
            idx = self.template_combo.findData(t_preset.value)
            if idx >= 0:
                self.template_combo.setCurrentIndex(idx)
            self.custom_template_edit.setText(s.custom_filename_template)
            is_custom = t_preset is FilenameTemplatePreset.CUSTOM
            self.custom_template_label.setVisible(is_custom)
            self.custom_template_edit.setVisible(is_custom)

            # Container & audio format
            try:
                self._selected_video_container = VideoContainer(s.video_container)
            except ValueError:
                self._selected_video_container = VideoContainer.MP4
            try:
                self._selected_audio_format = AudioFormat(s.audio_format)
            except ValueError:
                self._selected_audio_format = AudioFormat.MP3

            # Quality & audio toggle
            try:
                q_preset = QualityPreset(s.quality)
            except ValueError:
                q_preset = QualityPreset.P720
            q_idx = self.quality_combo.findData(q_preset.value)
            if q_idx >= 0:
                self.quality_combo.setCurrentIndex(q_idx)
            if q_preset is not QualityPreset.AUDIO_ONLY:
                self._last_video_quality = q_preset

            audio_mode = s.extract_audio or q_preset is QualityPreset.AUDIO_ONLY
            self.audio_extract_cb.setChecked(audio_mode)
            self._populate_format_combo(audio_mode=audio_mode)

            self.external_terminal_cb.setChecked(s.run_in_external_terminal)

            # Auth & Social Media card + Advanced panel
            self.advanced_panel.use_system_config_cb.setChecked(s.use_system_config)
            self.social_mode_btn.setChecked(s.social_media_mode)
            if s.social_media_mode and s.social_saved_quality:
                try:
                    self._social_saved_state = (
                        QualityPreset(s.social_saved_quality),
                        FilenameTemplatePreset(s.social_saved_filename_preset),
                        BrowserCookieSource(s.social_saved_cookies_browser),
                        bool(s.social_saved_extract_audio),
                    )
                except ValueError:
                    self._social_saved_state = None

            try:
                saved_last_browser = BrowserCookieSource(s.last_cookie_browser)
                if saved_last_browser is not BrowserCookieSource.NONE:
                    self._last_cookie_browser = saved_last_browser
            except ValueError:
                self._last_cookie_browser = BrowserCookieSource.FIREFOX

            self.cookies_profile_edit.setText(s.cookies_browser_profile)
            self.cookies_file_edit.setText(s.cookies_file)

            last_idx = self.cookies_browser_combo.findData(self._last_cookie_browser.value)
            if last_idx >= 0:
                self.cookies_browser_combo.setCurrentIndex(last_idx)

            if s.use_cookies_file:
                self.cookies_enable_cb.setChecked(False)
                self.cookies_file_cb.setChecked(True)
            else:
                self.cookies_file_cb.setChecked(False)
                try:
                    c_src = BrowserCookieSource(s.cookies_browser)
                except ValueError:
                    c_src = BrowserCookieSource.NONE
                if c_src is BrowserCookieSource.NONE:
                    self.cookies_enable_cb.setChecked(False)
                else:
                    self._last_cookie_browser = c_src
                    c_idx = self.cookies_browser_combo.findData(c_src.value)
                    if c_idx >= 0:
                        self.cookies_browser_combo.setCurrentIndex(c_idx)
                    self.cookies_enable_cb.setChecked(True)
            self._update_cookies_ui_state()

            self.advanced_panel.embed_subs_cb.setChecked(s.embed_subtitles)
            self.advanced_panel.save_srt_cb.setChecked(s.save_srt_subtitles)
            self.advanced_panel.embed_thumbnail_cb.setChecked(s.embed_thumbnail)
            self.advanced_panel.embed_metadata_cb.setChecked(s.embed_metadata)
            try:
                self.advanced_panel.set_sponsorblock(SponsorBlockMode(s.sponsorblock))
            except ValueError:
                self.advanced_panel.set_sponsorblock(SponsorBlockMode.OFF)
            self.advanced_panel.allow_playlist_cb.setChecked(s.allow_playlist)
            self.advanced_panel.playlist_range_edit.setEnabled(s.allow_playlist)
            self.advanced_panel.download_archive_cb.setChecked(s.use_download_archive)
            self.advanced_panel.custom_flags_edit.setText(s.custom_raw_flags)

            self.batch_panel.concurrency_spin.setValue(max(1, min(3, s.batch_concurrency)))

    def collect_settings(self) -> AppSettings:
        opts = self.build_options()
        saved_q = ""
        saved_tmpl = ""
        saved_cookies = ""
        saved_audio = False
        if self._social_saved_state is not None:
            pq, pt, pc, pa = self._social_saved_state
            saved_q = pq.value
            saved_tmpl = pt.value
            saved_cookies = pc.value
            saved_audio = pa
        return AppSettings(
            output_dir=opts.output_dir,
            filename_preset=opts.filename_preset.value,
            custom_filename_template=opts.custom_filename_template,
            quality=opts.quality.value,
            extract_audio=opts.extract_audio,
            video_container=opts.video_container.value,
            audio_format=opts.audio_format.value,
            run_in_external_terminal=opts.run_in_external_terminal,
            use_system_config=opts.use_system_config,
            social_media_mode=opts.social_media_mode,
            cookies_browser=opts.cookies_browser.value,
            cookies_browser_profile=self.cookies_profile_edit.text().strip(),
            cookies_file=self.cookies_file_edit.text().strip(),
            use_cookies_file=self.cookies_file_cb.isChecked(),
            last_cookie_browser=self._last_cookie_browser.value,
            embed_subtitles=opts.embed_subtitles,
            save_srt_subtitles=opts.save_srt_subtitles,
            embed_thumbnail=opts.embed_thumbnail,
            embed_metadata=opts.embed_metadata,
            sponsorblock=opts.sponsorblock.value,
            allow_playlist=opts.allow_playlist,
            use_download_archive=opts.use_download_archive,
            custom_raw_flags=opts.custom_raw_flags,
            batch_concurrency=self.batch_panel.concurrency_spin.value(),
            yt_dlp_path_override=self.settings.yt_dlp_path_override,
            ffmpeg_path_override=self.settings.ffmpeg_path_override,
            theme=self.settings.theme,
            window_width=self.width(),
            window_height=self.height(),
            social_saved_quality=saved_q,
            social_saved_filename_preset=saved_tmpl,
            social_saved_cookies_browser=saved_cookies,
            social_saved_extract_audio=saved_audio,
        )

    def _apply_theme(self, theme: str) -> None:
        normalized = "light" if theme == "light" else "dark"
        self.settings.theme = normalized
        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setStyleSheet(get_stylesheet(normalized))
        self.batch_panel.set_theme(normalized)
        self.theme_toggle_btn.setText("Light Theme" if normalized == "dark" else "Dark Theme")

    def _toggle_theme(self) -> None:
        next_theme = "light" if self.settings.theme == "dark" else "dark"
        self._apply_theme(next_theme)

    # ------------------------------------------------------------------
    # Quick Actions
    # ------------------------------------------------------------------
    def _paste_url(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            text = clipboard.text().strip()
            if text:
                self.url_input.setText(text)

    def _browse_folder(self) -> None:
        current = self.folder_edit.text().strip()
        selected = QFileDialog.getExistingDirectory(
            self,
            "Select Download Folder",
            current,
        )
        if selected:
            self.folder_edit.setText(selected)

    def _open_folder(self) -> None:
        folder = self.folder_edit.text().strip()
        if not folder:
            QMessageBox.warning(self, "No Folder Selected", "Please choose a download folder first.")
            return
        try:
            open_folder_in_file_manager(folder)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Cannot Open Folder", f"Failed to open folder:\n{exc}")

    def _copy_command_preview(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.command_preview_edit.text())
            self.copy_cmd_btn.setText("Copied!")
            self._copy_reset_timer.start(1400)

    def _reset_copy_button_label(self) -> None:
        self.copy_cmd_btn.setText("Copy")

    # ------------------------------------------------------------------
    # Worker Lifecycle Helpers
    # ------------------------------------------------------------------
    def _retire_thread(self, thread: QThread) -> None:
        """Schedule QThread deletion once finished and clear active references."""
        self._finishing_threads.discard(thread)
        was_dep_worker = self._dep_worker is thread
        if was_dep_worker:
            self._dep_worker = None
        if self._update_worker is thread:
            self._update_worker = None
        if self._single_worker is thread:
            self._single_worker = None
        thread.deleteLater()
        if was_dep_worker and self._dep_recheck_pending:
            self._dep_recheck_pending = False
            self.check_dependencies()

    # ------------------------------------------------------------------
    # Dependency Discovery & Updater
    # ------------------------------------------------------------------
    def check_dependencies(self) -> None:
        if self._dep_worker is not None and self._dep_worker.isRunning():
            self._dep_recheck_pending = True
            return
        self._dep_recheck_pending = False
        self._set_badge(self.yt_dlp_badge, "yt-dlp: Checking...", "pending", tooltip="")
        self._set_badge(self.ffmpeg_badge, "ffmpeg: Checking...", "pending", tooltip="")

        worker = DependencyCheckWorker(
            yt_dlp_override=self.settings.yt_dlp_path_override,
            ffmpeg_override=self.settings.ffmpeg_path_override,
            parent=self,
        )
        worker.check_complete.connect(self._on_dependencies_checked)
        worker.finished.connect(lambda w=worker: self._retire_thread(w))
        self._dep_worker = worker
        worker.start()

    def _on_dependencies_checked(
        self, yt_info: DependencyInfo, ff_info: DependencyInfo
    ) -> None:
        self.yt_dlp_info = yt_info
        self.ffmpeg_info = ff_info

        if yt_info.found:
            suffix = (
                " (Bundled)"
                if yt_info.is_bundled
                else (" (Updated)" if yt_info.is_managed else "")
            )
            if yt_info.version:
                self._set_badge(
                    self.yt_dlp_badge,
                    f"{yt_info.name}: v{yt_info.version}{suffix}",
                    "ok",
                    tooltip=f"Source: {yt_info.source_label}\nPath: {yt_info.path}",
                )
            else:
                self._set_badge(
                    self.yt_dlp_badge,
                    f"{yt_info.name}: Unverified{suffix}",
                    "warn",
                    tooltip=(
                        f"Source: {yt_info.source_label}\nPath: {yt_info.path}\n"
                        "Warning: `yt-dlp --version` failed or timed out."
                    ),
                )
        else:
            self._set_badge(
                self.yt_dlp_badge,
                f"{yt_info.name}: Not Found",
                "err",
                tooltip="yt-dlp was not found in PATH or common locations. Click 'Paths...' to specify it.",
            )

        if ff_info.found:
            suffix = " (Bundled)" if ff_info.is_bundled else ""
            if ff_info.version:
                tip = (
                    f"Source: {ff_info.source_label}\nPath: {ff_info.path}\n"
                    f"Version: {ff_info.version}"
                )
                self._set_badge(
                    self.ffmpeg_badge, f"{ff_info.name}: Ready{suffix}", "ok", tooltip=tip
                )
            else:
                tip = (
                    f"Source: {ff_info.source_label}\nPath: {ff_info.path}\n"
                    "Warning: `ffmpeg -version` failed or timed out."
                )
                self._set_badge(
                    self.ffmpeg_badge, f"{ff_info.name}: Unverified{suffix}", "warn", tooltip=tip
                )
        else:
            self._set_badge(
                self.ffmpeg_badge,
                f"{ff_info.name}: Missing",
                "warn",
                tooltip="ffmpeg is required for merging streams, audio extraction, and thumbnails. Click 'Paths...' to specify it.",
            )

        self._sync_action_state()
        self._refresh_command_preview()

    @staticmethod
    def _set_badge(label: QLabel, text: str, state: str, tooltip: str = "") -> None:
        label.setText(text)
        label.setProperty("badge", state)
        label.setToolTip(tooltip)
        label.style().unpolish(label)
        label.style().polish(label)

    def _open_path_overrides(self) -> None:
        dlg = PathOverrideDialog(
            yt_dlp_override=self.settings.yt_dlp_path_override,
            ffmpeg_override=self.settings.ffmpeg_path_override,
            detected_yt_dlp=self.yt_dlp_info.path,
            detected_ffmpeg=self.ffmpeg_info.path,
            parent=self,
        )
        if dlg.exec():
            self.settings.yt_dlp_path_override = dlg.yt_dlp_override
            self.settings.ffmpeg_path_override = dlg.ffmpeg_override
            try:
                self.config_store.save(self.collect_settings())
            except OSError as exc:
                QMessageBox.warning(
                    self,
                    "Settings Save Failed",
                    f"Overrides will be used for this session, but saving settings failed:\n{exc}",
                )
            self.check_dependencies()

    def _open_about_dialog(self) -> None:
        dlg = AboutDialog(parent=self)
        dlg.exec()

    def run_yt_dlp_update(self) -> None:
        if not self.yt_dlp_info.found or not self.yt_dlp_info.path:
            QMessageBox.warning(
                self, "yt-dlp Not Found", "Configure a valid yt-dlp path before updating."
            )
            return
        if self._single_active or self._batch_manager.is_running:
            QMessageBox.information(
                self,
                "Download In Progress",
                "Wait for active downloads to finish or stop them before updating yt-dlp.",
            )
            return
        if self._update_active:
            return
        if self._update_worker is not None and self._update_worker.isRunning():
            self._finishing_threads.add(self._update_worker)
        self.log_drawer.set_expanded(True)
        self._update_active = True
        self._sync_action_state()
        self.update_yt_dlp_btn.setText("Updating...")
        worker = UpdateYtDlpWorker(
            self.yt_dlp_info.path,
            is_bundled=self.yt_dlp_info.is_bundled,
            parent=self,
        )
        worker.log_line.connect(self.log_console.append_line)
        worker.update_complete.connect(self._on_update_complete)
        worker.finished.connect(lambda w=worker: self._retire_thread(w))
        self._update_worker = worker
        worker.start()

    def _on_update_complete(self, success: bool, message: str) -> None:
        self._update_active = False
        self.update_yt_dlp_btn.setText("Update yt-dlp (-U)")
        self._sync_action_state()
        self.log_console.append_line(f"[update] {'Success' if success else 'Notice'}: {message}")
        self.check_dependencies()

    # ------------------------------------------------------------------
    # Single Download Execution
    # ------------------------------------------------------------------
    def _ensure_yt_dlp_ready(self) -> bool:
        if not self.yt_dlp_info.found:
            QMessageBox.warning(
                self,
                "yt-dlp Not Found",
                "yt-dlp could not be detected on this system.\n\n"
                "Install yt-dlp or click 'Paths...' in the footer to point to the yt-dlp binary.",
            )
            return False
        return True

    def _ensure_output_dir_ready(self, options: DownloadOptions) -> bool:
        if not options.output_dir:
            QMessageBox.warning(
                self,
                "No Download Folder",
                "Please choose a download folder before starting a download.",
            )
            self.folder_edit.setFocus()
            return False
        try:
            ensure_directory(options.output_dir)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self, "Invalid Download Folder", f"Could not create folder:\n{exc}"
            )
            return False
        return True

    def _ensure_cookies_ready(self, options: DownloadOptions) -> bool:
        if not self.cookies_file_cb.isChecked():
            return True
        if not options.cookies_file:
            QMessageBox.warning(
                self,
                "No Cookies File Selected",
                "Please select a Netscape cookies.txt file or uncheck 'Use cookies.txt File'.",
            )
            self.cookies_file_edit.setFocus()
            return False
        cookie_path = Path(options.cookies_file).expanduser()
        if not cookie_path.is_file():
            QMessageBox.warning(
                self,
                "Cookies File Not Found",
                f"The selected cookies.txt file does not exist:\n{options.cookies_file}",
            )
            self.cookies_file_edit.setFocus()
            return False
        return True

    def _append_auth_error_hint(self, error_msg: str) -> None:
        lower = error_msg.lower()
        if any(
            tok in lower
            for tok in ("could not copy", "cookie database", "dpapi", "permission denied")
        ):
            self.log_console.append_line(
                "[hint] On Windows, Chromium browsers (Chrome/Edge/Brave) lock their cookie "
                "databases while running. Switch Browser Cookies to Firefox, close the browser "
                "completely, or use a cookies.txt file."
            )
        elif any(
            tok in lower
            for tok in (
                "login required",
                "logged in",
                "sign in",
                "age-restricted",
                "confirm your age",
                "confirm you're not a bot",
                "instagram",
                "rate-limit",
                "authentication",
                "inappropriate",
                "private",
            )
        ):
            self.log_console.append_line(
                "[hint] This post may require account permissions or age verification. Log into "
                "the site in Firefox (or Chrome/Edge), make sure you can view the post normally, "
                "and enable 'Pass Browser Cookies (--cookies-from-browser)' above."
            )

    def start_single_download(self) -> None:
        if self.mode_tabs.currentWidget() is self.batch_panel:
            # If user hits primary button while on Batch tab, start batch queue
            if not self._single_active and not self._batch_manager.is_running and not self._update_active:
                self.batch_panel._on_start_clicked()
            return

        if self._single_active or self._batch_manager.is_running or self._update_active:
            return

        url = self.url_input.text().strip()
        if not url:
            QMessageBox.information(self, "Enter URL", "Please paste a video or playlist URL first.")
            self.url_input.setFocus()
            return

        if not self._ensure_yt_dlp_ready():
            return

        options = self.build_options()
        if not self._ensure_output_dir_ready(options):
            return
        if not self._ensure_cookies_ready(options):
            return

        builder = self.create_command_builder(for_preview=False)
        try:
            cmd = builder.build(
                options,
                url,
                for_internal_runner=not options.run_in_external_terminal,
            )
        except CommandBuilderError as exc:
            QMessageBox.warning(self, "Invalid Options", str(exc))
            return

        if not options.run_in_external_terminal:
            self.log_drawer.set_expanded(True)

        self.log_console.append_line(f"--- Starting download: {url} ---")
        self.single_progress_bar.setValue(0)
        self.single_progress_bar.setFormat("Starting...")
        self.single_status_label.setText("Downloading...")
        self.single_status_label.setToolTip("")
        self._single_active = True
        self._single_stopping = False
        self._sync_action_state()

        if self._single_worker is not None and self._single_worker.isRunning():
            self._finishing_threads.add(self._single_worker)

        task_id = uuid.uuid4().hex[:8]
        worker = DownloadTaskWorker(
            task_id,
            cmd,
            external_terminal=options.run_in_external_terminal,
            output_dir=options.output_dir or None,
            parent=self,
        )
        worker.log_line.connect(lambda _tid, line: self.log_console.append_line(line))
        worker.progress_updated.connect(self._on_single_progress)
        worker.title_detected.connect(self._on_single_title)
        worker.task_finished.connect(self._on_single_finished)
        worker.finished.connect(lambda w=worker: self._retire_thread(w))
        self._single_worker = worker
        worker.start()

    def _on_pinned_stop_clicked(self) -> None:
        if self._batch_manager.is_running:
            self.batch_panel._on_stop_clicked()
            self._sync_action_state()
        else:
            self.stop_single_download()

    def stop_single_download(self) -> None:
        if self._single_worker is not None and self._single_worker.isRunning():
            self._single_stopping = True
            self.single_status_label.setText("Stopping...")
            self._sync_action_state()
            self._single_worker.cancel()

    def _on_single_progress(self, _task_id: str, percent: float, detail: str) -> None:
        if percent >= 0:
            self.single_progress_bar.setValue(round(percent))
            self.single_progress_bar.setFormat(f"{percent:.1f}%")
        if detail:
            self.single_status_label.setText(detail[:48])
            self.single_status_label.setToolTip(detail)

    def _on_single_title(self, _task_id: str, title: str) -> None:
        self.single_status_label.setText(title[:48])
        self.single_status_label.setToolTip(title)

    def _on_single_finished(
        self, _task_id: str, exit_code: int, cancelled: bool, error_msg: str
    ) -> None:
        self._single_active = False
        self._single_stopping = False
        if self._single_worker is not None and self._single_worker.isRunning():
            self._finishing_threads.add(self._single_worker)
        self._sync_action_state()
        if cancelled:
            self.single_progress_bar.setFormat("Stopped")
            self.single_status_label.setText("Stopped by user")
            self.single_status_label.setToolTip("Stopped by user")
            self.log_console.append_line("--- Download stopped by user ---")
        elif exit_code == 0:
            self.single_progress_bar.setValue(100)
            self.single_progress_bar.setFormat("100% - Complete")
            self.single_status_label.setText("Download complete")
            self.single_status_label.setToolTip("Download complete")
            self.log_console.append_line("--- Download completed successfully ---")
        else:
            full_err = error_msg or f"Error (code {exit_code})"
            self.single_progress_bar.setFormat("Failed")
            self.single_status_label.setText(full_err[:48])
            self.single_status_label.setToolTip(full_err)
            self.log_console.append_line(f"--- Download failed: {error_msg} ---")
            self._append_auth_error_hint(full_err)

    # ------------------------------------------------------------------
    # Batch Queue Execution
    # ------------------------------------------------------------------
    def _connect_batch_signals(self) -> None:
        self.batch_panel.start_queue_requested.connect(self._start_batch_queue)
        self.batch_panel.stop_queue_requested.connect(self._batch_manager.stop_all)

        self._batch_manager.item_status_changed.connect(self.batch_panel.update_item_status)
        self._batch_manager.item_progress_changed.connect(self.batch_panel.update_item_progress)
        self._batch_manager.item_title_changed.connect(self.batch_panel.update_item_title)
        self._batch_manager.log_line.connect(self.log_console.append_line)
        self._batch_manager.queue_started.connect(self._on_batch_started)
        self._batch_manager.queue_finished.connect(self._on_batch_finished)

    def _start_batch_queue(self, items: list[QueueItem], concurrency: int) -> None:
        if not items or self._single_active or self._batch_manager.is_running or self._update_active:
            return
        if not self._ensure_yt_dlp_ready():
            return
        options = self.build_options()
        if not self._ensure_output_dir_ready(options):
            return
        if not self._ensure_cookies_ready(options):
            return

        # Validate options once before mutating item statuses or starting batch
        builder = self.create_command_builder(for_preview=False)
        try:
            builder.build(options, items[0].url)
        except CommandBuilderError as exc:
            QMessageBox.warning(self, "Invalid Options", str(exc))
            return

        self.batch_panel.mark_items_queued(items)

        if not options.run_in_external_terminal:
            self.log_drawer.set_expanded(True)

        self._batch_manager.start(items, options, builder, max_concurrency=concurrency)

    def _on_batch_started(self) -> None:
        self.batch_panel.set_running(True)
        self._sync_action_state()
        self.log_console.append_line("=== Batch queue started ===")

    def _on_batch_finished(self, completed: int, failed: int, stopped: int) -> None:
        self.batch_panel.set_running(False)
        self._sync_action_state()
        self.log_console.append_line(
            f"=== Batch queue finished: {completed} completed, {failed} failed, {stopped} stopped ==="
        )

    # ------------------------------------------------------------------
    # Clean Shutdown
    # ------------------------------------------------------------------
    @staticmethod
    def _wait_or_detach_thread(thread: QThread | None, timeout_ms: int) -> None:
        if thread is not None and thread.isRunning() and not thread.wait(timeout_ms):
            thread.setParent(None)

    def closeEvent(self, event) -> None:
        self._dep_recheck_pending = False
        try:
            self.config_store.save(self.collect_settings())
        except OSError:
            pass

        self._copy_reset_timer.stop()

        if self._single_worker is not None and self._single_worker.isRunning():
            self._single_worker.cancel()
            self._wait_or_detach_thread(self._single_worker, 5000)

        if self._batch_manager.is_running:
            self._batch_manager.stop_all()
        self._batch_manager.wait_all(5000)

        if self._update_worker is not None and self._update_worker.isRunning():
            self._update_worker.cancel()
            self._wait_or_detach_thread(self._update_worker, 5000)

        if self._dep_worker is not None and self._dep_worker.isRunning():
            self._dep_worker.cancel()
            self._wait_or_detach_thread(self._dep_worker, 5000)

        for thread in list(self._finishing_threads):
            self._wait_or_detach_thread(thread, 3000)

        super().closeEvent(event)
