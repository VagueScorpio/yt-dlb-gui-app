"""Main window for the cross-platform yt-dlp Desktop GUI."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QThread, QTimer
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
    CookieAuthMode,
    DependencyInfo,
    DownloadOptions,
    FilenameTemplatePreset,
    QualityPreset,
    QueueItem,
    SponsorBlockMode,
    VideoContainer,
    parse_enum,
)
from yt_dlp_gui.core.runner import (
    BatchDownloadManager,
    DependencyCheckWorker,
    DownloadTaskWorker,
    UpdateYtDlpWorker,
)
from yt_dlp_gui.ui.theme import get_stylesheet
from yt_dlp_gui.ui.widgets import set_combo_by_data
from yt_dlp_gui.ui.widgets.action_bar import ActionFooterBar
from yt_dlp_gui.ui.widgets.advanced_panel import AdvancedOptionsPanel
from yt_dlp_gui.ui.widgets.auth_panel import CookieAuthCard
from yt_dlp_gui.ui.widgets.batch_panel import BatchQueuePanel
from yt_dlp_gui.ui.widgets.collapsible_box import CollapsibleBox
from yt_dlp_gui.ui.widgets.log_drawer import LogConsoleWidget
from yt_dlp_gui.ui.widgets.path_override_dialog import PathOverrideDialog
from yt_dlp_gui.ui.widgets.single_panel import SingleDownloadPanel
from yt_dlp_gui.ui.widgets.status_footer import StatusFooterBar

SocialSavedState = tuple[
    QualityPreset, FilenameTemplatePreset, CookieAuthMode, BrowserCookieSource, bool
]
_DEFAULT_PRE_SOCIAL_STATE: SocialSavedState = (
    QualityPreset.P720,
    FilenameTemplatePreset.CLEAN_TITLE,
    CookieAuthMode.OFF,
    BrowserCookieSource.FIREFOX,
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
        self._social_saved_state: SocialSavedState | None = None
        self._sync_depth: int = 0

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

        # Always-visible Account & Cookies Card (Social Media / Age-Restricted)
        self.auth_panel = CookieAuthCard()
        self.auth_panel.auth_changed.connect(self._refresh_command_preview)
        body.addWidget(self.auth_panel)

        # Collapsible Advanced Options Drawer
        self.advanced_panel = AdvancedOptionsPanel(auth_panel=self.auth_panel)
        self.advanced_panel.options_changed.connect(self._refresh_command_preview)
        self.advanced_panel.social_mode_toggled.connect(self._on_social_mode_toggled)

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

        self.theme_toggle_btn = QPushButton("Light Theme")
        self.theme_toggle_btn.setToolTip("Switch between Dark and Light appearance")
        self.theme_toggle_btn.clicked.connect(self._toggle_theme)
        row.addWidget(self.theme_toggle_btn)

        return row

    def _build_input_tabs(self) -> QTabWidget:
        self.mode_tabs = QTabWidget()

        # Tab 1: Single URL
        self.single_panel = SingleDownloadPanel()
        self.single_panel.url_changed.connect(self._refresh_command_preview)
        self.single_panel.download_requested.connect(self.start_single_download)
        self.url_input = self.single_panel.url_input
        self.paste_btn = self.single_panel.paste_btn
        self.clear_url_btn = self.single_panel.clear_url_btn
        self.single_progress_bar = self.single_panel.single_progress_bar
        self.single_status_label = self.single_panel.single_status_label
        self.mode_tabs.addTab(self.single_panel, "Single URL")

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

    @staticmethod
    def _make_card(title: str) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)
        sec = QLabel(title)
        sec.setObjectName("SectionTitle")
        layout.addWidget(sec)
        return card, layout

    def _build_destination_card(self) -> QFrame:
        card, layout = self._make_card("DESTINATION & FILENAME")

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
        card, layout = self._make_card("QUALITY, FORMAT & EXECUTION")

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

    def _build_action_section(self) -> ActionFooterBar:
        self.action_bar = ActionFooterBar()
        self.action_bar.toggle_logs_clicked.connect(
            lambda: self.log_drawer.set_expanded(not self.log_drawer.is_expanded())
        )
        self.action_bar.stop_clicked.connect(self._on_pinned_stop_clicked)
        self.action_bar.download_clicked.connect(self.start_single_download)
        self.command_preview_edit = self.action_bar.command_preview_edit
        self.copy_cmd_btn = self.action_bar.copy_cmd_btn
        self.show_logs_btn = self.action_bar.show_logs_btn
        self.stop_single_btn = self.action_bar.stop_single_btn
        self.download_btn = self.action_bar.download_btn
        return self.action_bar

    def _build_footer(self) -> StatusFooterBar:
        self.status_footer = StatusFooterBar()
        self.status_footer.paths_clicked.connect(self._open_path_overrides)
        self.status_footer.update_clicked.connect(self.run_yt_dlp_update)
        self.yt_dlp_badge = self.status_footer.yt_dlp_badge
        self.ffmpeg_badge = self.status_footer.ffmpeg_badge
        self.paths_btn = self.status_footer.paths_btn
        self.update_yt_dlp_btn = self.status_footer.update_yt_dlp_btn
        return self.status_footer

    # ------------------------------------------------------------------
    # State & Options Synchronization
    # ------------------------------------------------------------------
    def _sync_action_state(self) -> None:
        """Keep pinned Download/Stop buttons, Update button, and BatchQueuePanel mutually consistent."""
        single_running = self._single_active
        batch_running = self._batch_manager.is_running
        self.action_bar.sync_state(
            single_running=single_running,
            batch_running=batch_running,
            on_batch_tab=self.mode_tabs.currentWidget() is self.batch_panel,
            batch_stop_enabled=self.batch_panel.stop_queue_btn.isEnabled(),
            update_active=self._update_active,
            single_stopping=self._single_stopping,
        )
        self.status_footer.set_update_enabled(
            self.yt_dlp_info.found
            and not self._update_active
            and not (single_running or batch_running)
        )
        self.batch_panel.set_external_busy(single_running or self._update_active)

    def _is_audio_mode(self) -> bool:
        return self.audio_extract_cb.isChecked() or self.current_quality() is QualityPreset.AUDIO_ONLY

    def _set_custom_template_visible(self, visible: bool) -> None:
        self.custom_template_label.setVisible(visible)
        self.custom_template_edit.setVisible(visible)

    def current_quality(self) -> QualityPreset:
        return parse_enum(QualityPreset, self.quality_combo.currentData(), QualityPreset.P720)

    def current_template_preset(self) -> FilenameTemplatePreset:
        return parse_enum(
            FilenameTemplatePreset,
            self.template_combo.currentData(),
            FilenameTemplatePreset.CLEAN_TITLE,
        )

    def current_format(self) -> VideoContainer | AudioFormat:
        val = self.format_combo.currentData()
        if self._is_audio_mode():
            return parse_enum(AudioFormat, val, self._selected_audio_format)
        return parse_enum(VideoContainer, val, self._selected_video_container)

    def _populate_format_combo(self, *, audio_mode: bool) -> None:
        with self._sync_guard():
            self.format_combo.clear()
            if audio_mode:
                self.format_label.setText("Audio Format:")
                values = [fmt.value for fmt in AudioFormat]
                selected_value = self._selected_audio_format.value
            else:
                self.format_label.setText("Container / Extension:")
                values = [container.value for container in VideoContainer]
                selected_value = self._selected_video_container.value
            for value in values:
                self.format_combo.addItem(value, value)
            self.format_combo.setCurrentIndex(max(0, self.format_combo.findData(selected_value)))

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
            if not checked and self.current_quality() is QualityPreset.AUDIO_ONLY:
                set_combo_by_data(self.quality_combo, self._last_video_quality.value)
            self._populate_format_combo(audio_mode=checked)
        self._refresh_command_preview()

    def _on_format_changed(self) -> None:
        if self._sync_depth > 0:
            return
        val = self.format_combo.currentData()
        if self._is_audio_mode():
            self._selected_audio_format = parse_enum(AudioFormat, val, self._selected_audio_format)
        else:
            self._selected_video_container = parse_enum(
                VideoContainer, val, self._selected_video_container
            )
        self._refresh_command_preview()

    def _on_template_preset_changed(self) -> None:
        self._set_custom_template_visible(
            self.current_template_preset() is FilenameTemplatePreset.CUSTOM
        )
        self._refresh_command_preview()

    def _on_social_mode_toggled(self, enabled: bool) -> None:
        if self._sync_depth > 0:
            return
        if enabled:
            self._social_saved_state = (
                self.current_quality(),
                self.current_template_preset(),
                self.auth_panel.current_auth_mode(),
                self.auth_panel.selected_browser_source(),
                self.audio_extract_cb.isChecked(),
            )
            with self._sync_guard():
                # Clear strict height cap & ensure video mode for vertical social clips
                self.audio_extract_cb.setChecked(False)
                self._populate_format_combo(audio_mode=False)
                set_combo_by_data(self.quality_combo, QualityPreset.BEST.value)
                set_combo_by_data(self.template_combo, FilenameTemplatePreset.UPLOADER_TITLE.value)
                self._set_custom_template_visible(False)
                if self.auth_panel.current_auth_mode() is CookieAuthMode.OFF:
                    self.auth_panel.set_auth_state(
                        CookieAuthMode.BROWSER, BrowserCookieSource.FIREFOX
                    )
        else:
            prev_q, prev_tmpl, prev_auth_mode, prev_cookies, prev_audio = (
                self._social_saved_state
                if self._social_saved_state is not None
                else _DEFAULT_PRE_SOCIAL_STATE
            )
            self._social_saved_state = None
            with self._sync_guard():
                set_combo_by_data(self.quality_combo, prev_q.value)
                self.audio_extract_cb.setChecked(prev_audio)
                self._populate_format_combo(
                    audio_mode=prev_audio or prev_q is QualityPreset.AUDIO_ONLY
                )
                set_combo_by_data(self.template_combo, prev_tmpl.value)
                self._set_custom_template_visible(prev_tmpl is FilenameTemplatePreset.CUSTOM)
                self.auth_panel.set_auth_state(prev_auth_mode, prev_cookies)

        self._refresh_command_preview()

    def build_options(self) -> DownloadOptions:
        """Collect all current UI control states into a DownloadOptions object."""
        quality = self.current_quality()
        template_preset = self.current_template_preset()
        auth_mode = self.auth_panel.current_auth_mode()
        return DownloadOptions(
            output_dir=self.folder_edit.text().strip(),
            filename_preset=template_preset,
            custom_filename_template=self.custom_template_edit.text().strip(),
            quality=quality,
            extract_audio=self.audio_extract_cb.isChecked(),
            video_container=self._selected_video_container,
            audio_format=self._selected_audio_format,
            run_in_external_terminal=self.external_terminal_cb.isChecked(),
            cookie_auth_mode=auth_mode,
            cookies_browser=(
                self.auth_panel.selected_browser_source()
                if auth_mode is CookieAuthMode.BROWSER
                else BrowserCookieSource.NONE
            ),
            cookies_browser_profile=self.auth_panel.current_profile(),
            cookies_file=self.auth_panel.current_cookies_file(),
            use_system_config=self.advanced_panel.use_system_config_cb.isChecked(),
            social_media_mode=self.advanced_panel.social_mode_btn.isChecked(),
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

    def create_command_builder(self, *, for_preview: bool = False) -> CommandBuilder:
        yt_path = (
            self.yt_dlp_info.explicit_path if for_preview else self.yt_dlp_info.path
        ) or "yt-dlp"
        return CommandBuilder(yt_dlp_path=yt_path, ffmpeg_path=self.ffmpeg_info.explicit_path)

    def _refresh_command_preview(self) -> None:
        if self._sync_depth > 0:
            return
        options = self.build_options()
        builder = self.create_command_builder(for_preview=True)
        if self.mode_tabs.currentWidget() is self.batch_panel:
            preview_url = self.batch_panel.selected_or_first_url() or "<BATCH_URL>"
        else:
            preview_url = self.url_input.text()
        self.auth_panel.set_social_url_hint(preview_url)
        preview = builder.format_preview(options, preview_url)
        self.action_bar.set_preview(preview)

    # ------------------------------------------------------------------
    # Settings Load / Save & Theme
    # ------------------------------------------------------------------
    def _apply_settings(self, s: AppSettings) -> None:
        with self._sync_guard():
            self.folder_edit.setText(s.output_dir)

            t_preset = parse_enum(
                FilenameTemplatePreset, s.filename_preset, FilenameTemplatePreset.CLEAN_TITLE
            )
            set_combo_by_data(self.template_combo, t_preset.value)
            self.custom_template_edit.setText(s.custom_filename_template)
            self._set_custom_template_visible(t_preset is FilenameTemplatePreset.CUSTOM)

            self._selected_video_container = parse_enum(
                VideoContainer, s.video_container, VideoContainer.MP4
            )
            self._selected_audio_format = parse_enum(
                AudioFormat, s.audio_format, AudioFormat.MP3
            )

            q_preset = parse_enum(QualityPreset, s.quality, QualityPreset.P720)
            set_combo_by_data(self.quality_combo, q_preset.value)
            if q_preset is not QualityPreset.AUDIO_ONLY:
                self._last_video_quality = q_preset

            audio_mode = s.extract_audio or q_preset is QualityPreset.AUDIO_ONLY
            self.audio_extract_cb.setChecked(audio_mode)
            self._populate_format_combo(audio_mode=audio_mode)
            self.external_terminal_cb.setChecked(s.run_in_external_terminal)

            # Authentication / Cookies (with smooth migration from legacy cookies_browser-only settings)
            saved_browser = parse_enum(
                BrowserCookieSource, s.cookies_browser, BrowserCookieSource.NONE
            )
            if s.cookie_auth_mode:
                auth_mode = parse_enum(CookieAuthMode, s.cookie_auth_mode, CookieAuthMode.OFF)
            elif saved_browser is not BrowserCookieSource.NONE:
                auth_mode = CookieAuthMode.BROWSER
            elif s.cookies_file.strip():
                auth_mode = CookieAuthMode.FILE
            else:
                auth_mode = CookieAuthMode.OFF
            self.auth_panel.set_auth_state(
                auth_mode,
                saved_browser if saved_browser is not BrowserCookieSource.NONE else None,
                profile=s.cookies_browser_profile,
                cookies_file=s.cookies_file,
            )

            # Advanced panel
            adv = self.advanced_panel
            adv.use_system_config_cb.setChecked(s.use_system_config)
            adv.social_mode_btn.setChecked(s.social_media_mode)
            if s.social_media_mode and s.social_saved_quality:
                try:
                    saved_social_browser = BrowserCookieSource(s.social_saved_cookies_browser)
                    if s.social_saved_cookie_auth_mode:
                        saved_social_mode = CookieAuthMode(s.social_saved_cookie_auth_mode)
                    else:
                        saved_social_mode = (
                            CookieAuthMode.OFF
                            if saved_social_browser is BrowserCookieSource.NONE
                            else CookieAuthMode.BROWSER
                        )
                    self._social_saved_state = (
                        QualityPreset(s.social_saved_quality),
                        FilenameTemplatePreset(s.social_saved_filename_preset),
                        saved_social_mode,
                        saved_social_browser,
                        bool(s.social_saved_extract_audio),
                    )
                except ValueError:
                    self._social_saved_state = None
            adv.embed_subs_cb.setChecked(s.embed_subtitles)
            adv.save_srt_cb.setChecked(s.save_srt_subtitles)
            adv.embed_thumbnail_cb.setChecked(s.embed_thumbnail)
            adv.embed_metadata_cb.setChecked(s.embed_metadata)
            adv.set_sponsorblock(
                parse_enum(SponsorBlockMode, s.sponsorblock, SponsorBlockMode.OFF)
            )
            adv.allow_playlist_cb.setChecked(s.allow_playlist)
            adv.playlist_range_edit.setEnabled(s.allow_playlist)
            adv.download_archive_cb.setChecked(s.use_download_archive)
            adv.custom_flags_edit.setText(s.custom_raw_flags)

            self.batch_panel.concurrency_spin.setValue(max(1, min(3, s.batch_concurrency)))

    def collect_settings(self) -> AppSettings:
        opts = self.build_options()
        saved = self._social_saved_state
        auth_mode = self.auth_panel.current_auth_mode()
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
            cookie_auth_mode=auth_mode.value,
            cookies_browser=self.auth_panel.selected_browser_source().value,
            cookies_browser_profile=opts.cookies_browser_profile,
            cookies_file=opts.cookies_file,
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
            social_saved_quality=saved[0].value if saved else "",
            social_saved_filename_preset=saved[1].value if saved else "",
            social_saved_cookie_auth_mode=saved[2].value if saved else "",
            social_saved_cookies_browser=saved[3].value if saved else "",
            social_saved_extract_audio=saved[4] if saved else False,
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
        self.status_footer.set_checking()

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
        self.status_footer.update_dependencies(
            yt_info, ff_info, update_active=self._update_active
        )
        self._sync_action_state()
        self._refresh_command_preview()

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
        self.log_drawer.set_expanded(True)
        self._update_active = True
        self.status_footer.set_updating(True, yt_dlp_found=True)
        self._sync_action_state()
        worker = UpdateYtDlpWorker(self.yt_dlp_info.path, parent=self)
        worker.log_line.connect(self.log_console.append_line)
        worker.update_complete.connect(self._on_update_complete)
        worker.finished.connect(lambda w=worker: self._retire_thread(w))
        self._update_worker = worker
        worker.start()

    def _on_update_complete(self, success: bool, message: str) -> None:
        self._update_active = False
        self.status_footer.set_updating(False, yt_dlp_found=self.yt_dlp_info.found)
        self._sync_action_state()
        self.log_console.append_line(f"[update] {'Success' if success else 'Notice'}: {message}")
        self.check_dependencies()

    # ------------------------------------------------------------------
    # Single Download Execution
    # ------------------------------------------------------------------
    def _prepare_download(
        self, sample_url: str
    ) -> tuple[DownloadOptions, CommandBuilder, list[str]] | None:
        """Validate yt-dlp availability, output folder, and options before starting."""
        if not self.yt_dlp_info.found:
            if self._dep_worker is not None and self._dep_worker.isRunning():
                QMessageBox.information(
                    self,
                    "Checking Dependencies",
                    "Still checking for yt-dlp and ffmpeg. Please try again in a moment.",
                )
                return None
            QMessageBox.warning(
                self,
                "yt-dlp Not Found",
                "yt-dlp could not be detected on this system.\n\n"
                "Install yt-dlp or click 'Paths...' in the footer to point to the yt-dlp binary.",
            )
            return None

        options = self.build_options()
        if not options.output_dir:
            QMessageBox.warning(
                self,
                "No Download Folder",
                "Please choose a download folder before starting a download.",
            )
            self.folder_edit.setFocus()
            return None
        try:
            ensure_directory(options.output_dir)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self, "Invalid Download Folder", f"Could not create folder:\n{exc}"
            )
            return None

        if options.effective_cookie_auth_mode is CookieAuthMode.FILE:
            raw_cookie_file = options.cookies_file.strip()
            if not raw_cookie_file:
                QMessageBox.warning(
                    self,
                    "No Cookies File Selected",
                    "Please select a cookies.txt file or turn off cookie authentication.",
                )
                self.auth_panel.cookies_file_edit.setFocus()
                return None
            resolved_cookie = Path(os.path.expandvars(raw_cookie_file)).expanduser()
            if not resolved_cookie.is_file():
                QMessageBox.warning(
                    self,
                    "Cookies File Not Found",
                    f"The selected cookies file does not exist:\n{raw_cookie_file}",
                )
                self.auth_panel.cookies_file_edit.setFocus()
                return None
            options.cookies_file = str(resolved_cookie)

        builder = self.create_command_builder(for_preview=False)
        try:
            cmd = builder.build(
                options,
                sample_url,
                for_internal_runner=not options.run_in_external_terminal,
            )
        except CommandBuilderError as exc:
            QMessageBox.warning(self, "Invalid Options", str(exc))
            return None

        return options, builder, cmd

    def start_single_download(self) -> None:
        if self.mode_tabs.currentWidget() is self.batch_panel:
            # If user hits primary button while on Batch tab, start batch queue
            if (
                not self._single_active
                and not self._batch_manager.is_running
                and not self._update_active
            ):
                self.batch_panel._on_start_clicked()
            return

        if self._single_active or self._batch_manager.is_running or self._update_active:
            return

        url = self.url_input.text().strip()
        if not url:
            QMessageBox.information(self, "Enter URL", "Please paste a video or playlist URL first.")
            self.url_input.setFocus()
            return

        prepared = self._prepare_download(url)
        if prepared is None:
            return
        options, _builder, cmd = prepared

        if not options.run_in_external_terminal:
            self.log_drawer.set_expanded(True)

        self.log_console.append_line(f"--- Starting download: {url} ---")
        self.single_panel.set_starting()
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
            self.single_panel.set_stopping()
            self._sync_action_state()
            self._single_worker.cancel()

    def _on_single_progress(self, _task_id: str, percent: float, detail: str) -> None:
        self.single_panel.set_progress(percent, detail)

    def _on_single_title(self, _task_id: str, title: str) -> None:
        self.single_panel.set_title(title)

    def _on_single_finished(
        self, _task_id: str, exit_code: int, cancelled: bool, error_msg: str
    ) -> None:
        self._single_active = False
        self._single_stopping = False
        if self._single_worker is not None and self._single_worker.isRunning():
            self._finishing_threads.add(self._single_worker)
        self._sync_action_state()
        summary = self.single_panel.set_finished(exit_code, cancelled, error_msg)
        self.log_console.append_line(summary)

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
        if (
            not items
            or self._single_active
            or self._batch_manager.is_running
            or self._update_active
        ):
            return
        # Validate options once before mutating item statuses or starting batch
        prepared = self._prepare_download(items[0].url)
        if prepared is None:
            return
        options, builder, _cmd = prepared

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

        self.action_bar.stop_timers()

        if self._batch_manager.is_running:
            self._batch_manager.stop_all()

        for worker in (self._single_worker, self._update_worker, self._dep_worker):
            if worker is not None and worker.isRunning():
                worker.cancel()
                self._wait_or_detach_thread(worker, 5000)

        self._batch_manager.wait_all(5000)

        for thread in list(self._finishing_threads):
            self._wait_or_detach_thread(thread, 3000)

        super().closeEvent(event)
