"""Dedicated Account & Browser Cookies card for social media and age-restricted downloads."""

from __future__ import annotations

import os
import re
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from yt_dlp_gui.core.models import BrowserCookieSource, CookieAuthMode, parse_enum
from yt_dlp_gui.ui.widgets import set_combo_by_data

_SOCIAL_HOST_RE = re.compile(
    r"https?://(?:[\w-]+\.)?(?:instagram\.com|instagr\.am|threads\.net|x\.com|twitter\.com|"
    r"tiktok\.com|facebook\.com|fb\.watch|reddit\.com)/",
    re.IGNORECASE,
)

_BROWSER_ITEMS: tuple[tuple[str, BrowserCookieSource], ...] = (
    ("Firefox (Recommended)", BrowserCookieSource.FIREFOX),
    ("Chrome", BrowserCookieSource.CHROME),
    ("Edge", BrowserCookieSource.EDGE),
    ("Brave", BrowserCookieSource.BRAVE),
    ("Chromium", BrowserCookieSource.CHROMIUM),
    ("Opera", BrowserCookieSource.OPERA),
    ("Vivaldi", BrowserCookieSource.VIVALDI),
)


def is_social_media_url(url: str) -> bool:
    """Return True if `url` targets a social media platform that frequently gates guest access."""
    return bool(_SOCIAL_HOST_RE.search(url.strip()))


class CookieAuthCard(QFrame):
    """Switchable cookie authentication card supporting browser sessions and cookies.txt files."""

    auth_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._syncing = False
        self._social_url_detected = False
        self._build_ui()
        self._update_visibility()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        sec = QLabel("ACCOUNT & COOKIES (SOCIAL MEDIA / AGE-RESTRICTED)")
        sec.setObjectName("SectionTitle")
        root.addWidget(sec)

        # Primary switch row
        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        self.enable_cookies_cb = QCheckBox("Pass Login Cookies (Bypass Age / Permission Walls)")
        self.enable_cookies_cb.setToolTip(
            "Passes your active browser session (--cookies-from-browser) or a cookies.txt file "
            "(--cookies) so yt-dlp can access age-restricted or login-gated social media posts."
        )
        self.enable_cookies_cb.toggled.connect(self._on_controls_changed)
        top_row.addWidget(self.enable_cookies_cb)

        top_row.addStretch(1)

        self.auth_mode_combo = QComboBox()
        self.auth_mode_combo.addItem(
            CookieAuthMode.BROWSER.value, CookieAuthMode.BROWSER.value
        )
        self.auth_mode_combo.addItem(
            CookieAuthMode.FILE.value, CookieAuthMode.FILE.value
        )
        self.auth_mode_combo.setToolTip(
            "Switch between reading cookies directly from a desktop browser or using an exported cookies.txt file."
        )
        self.auth_mode_combo.currentIndexChanged.connect(self._on_controls_changed)
        top_row.addWidget(self.auth_mode_combo)
        root.addLayout(top_row)

        # Contextual prompt shown when a social media URL is entered while cookies are off
        self.social_tip_row = QWidget()
        tip_layout = QHBoxLayout(self.social_tip_row)
        tip_layout.setContentsMargins(0, 0, 0, 0)
        tip_layout.setSpacing(10)

        self.social_tip_label = QLabel(
            "Social media URL detected: Instagram, X, and TikTok often block guest downloads "
            "for age-restricted or permission-gated posts. Log in via your browser first, then enable cookies."
        )
        self.social_tip_label.setObjectName("InfoHint")
        self.social_tip_label.setWordWrap(True)
        tip_layout.addWidget(self.social_tip_label, 1)

        self.quick_enable_firefox_btn = QPushButton("Use Firefox Cookies")
        self.quick_enable_firefox_btn.setToolTip(
            "Enable --cookies-from-browser firefox (recommended on Windows & Linux)"
        )
        self.quick_enable_firefox_btn.clicked.connect(self.enable_firefox_cookies)
        tip_layout.addWidget(self.quick_enable_firefox_btn)
        root.addWidget(self.social_tip_row)

        # Browser session controls (--cookies-from-browser)
        self.browser_section = QWidget()
        b_layout = QVBoxLayout(self.browser_section)
        b_layout.setContentsMargins(0, 0, 0, 0)
        b_layout.setSpacing(8)

        b_grid = QGridLayout()
        b_grid.setContentsMargins(0, 0, 0, 0)
        b_grid.setHorizontalSpacing(12)
        b_grid.setVerticalSpacing(8)

        b_grid.addWidget(QLabel("Browser:"), 0, 0)
        self.browser_combo = QComboBox()
        for label, src in _BROWSER_ITEMS:
            self.browser_combo.addItem(label, src.value)
        self.browser_combo.setToolTip(
            "Select the desktop browser where you are logged into Instagram, YouTube, X, etc."
        )
        self.browser_combo.currentIndexChanged.connect(self._on_controls_changed)
        b_grid.addWidget(self.browser_combo, 0, 1)

        b_grid.addWidget(QLabel("Profile (Optional):"), 0, 2)
        self.profile_edit = QLineEdit()
        self.profile_edit.setPlaceholderText("e.g. default-release or Profile 1")
        self.profile_edit.setToolTip(
            "Optional browser profile name appended as browser:profile "
            "(leave blank to use the browser's default profile)."
        )
        self.profile_edit.textChanged.connect(self._on_controls_changed)
        b_grid.addWidget(self.profile_edit, 0, 3)

        b_grid.setColumnStretch(1, 1)
        b_grid.setColumnStretch(3, 1)
        b_layout.addLayout(b_grid)

        self.browser_info_label = QLabel(
            "Log in to Instagram or the target platform in Firefox first and confirm you can view "
            "the post normally before starting the download."
        )
        self.browser_info_label.setObjectName("MutedLabel")
        self.browser_info_label.setWordWrap(True)
        b_layout.addWidget(self.browser_info_label)

        self.chromium_warn_label = QLabel(
            "Windows Permission Note: Chromium-based browsers (Chrome, Edge, Brave, Opera, Vivaldi) "
            "lock their cookie databases while running, causing permission errors. "
            "Use Firefox, close the browser completely before downloading, or switch to a cookies.txt file."
        )
        self.chromium_warn_label.setObjectName("WarnHint")
        self.chromium_warn_label.setWordWrap(True)
        b_layout.addWidget(self.chromium_warn_label)
        root.addWidget(self.browser_section)

        # Cookies file controls (--cookies)
        self.file_section = QWidget()
        f_layout = QVBoxLayout(self.file_section)
        f_layout.setContentsMargins(0, 0, 0, 0)
        f_layout.setSpacing(8)

        f_row = QHBoxLayout()
        f_row.setSpacing(8)
        f_row.addWidget(QLabel("Cookies File:"))

        self.cookies_file_edit = QLineEdit()
        self.cookies_file_edit.setPlaceholderText("Path to exported Netscape cookies.txt file...")
        self.cookies_file_edit.textChanged.connect(self._on_controls_changed)
        f_row.addWidget(self.cookies_file_edit, 1)

        self.browse_cookies_btn = QPushButton("Browse...")
        self.browse_cookies_btn.clicked.connect(self._browse_cookies_file)
        f_row.addWidget(self.browse_cookies_btn)

        self.clear_cookies_btn = QPushButton("Clear")
        self.clear_cookies_btn.clicked.connect(self.cookies_file_edit.clear)
        f_row.addWidget(self.clear_cookies_btn)
        f_layout.addLayout(f_row)

        file_hint = QLabel(
            "Export a Netscape-format cookies.txt from your logged-in browser session. "
            "Recommended on Windows if Chrome or Edge cookie database locking prevents direct access."
        )
        file_hint.setObjectName("MutedLabel")
        file_hint.setWordWrap(True)
        f_layout.addWidget(file_hint)
        root.addWidget(self.file_section)

    def _browse_cookies_file(self) -> None:
        current = self.cookies_file_edit.text().strip()
        start_dir = str(Path.home())
        if current:
            expanded = Path(os.path.expandvars(current)).expanduser()
            parent = expanded if expanded.is_dir() else expanded.parent
            if parent.is_dir() and str(parent) != ".":
                start_dir = str(parent)
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select cookies.txt File",
            start_dir,
            "Cookie Files (*.txt);;All Files (*)",
        )
        if file_path:
            self.cookies_file_edit.setText(file_path)

    def enable_firefox_cookies(self) -> None:
        """One-click switch to recommended Firefox browser cookie authentication."""
        self.set_auth_state(CookieAuthMode.BROWSER, BrowserCookieSource.FIREFOX)
        self.auth_changed.emit()

    def set_social_url_hint(self, url: str) -> None:
        """Show contextual tip when a social media URL is entered while cookies are disabled."""
        detected = is_social_media_url(url)
        if detected != self._social_url_detected:
            self._social_url_detected = detected
            self._update_visibility()

    def _on_controls_changed(self, *_args) -> None:
        if self._syncing:
            return
        self._update_visibility()
        self.auth_changed.emit()

    def _selected_active_mode(self) -> CookieAuthMode:
        return parse_enum(
            CookieAuthMode, self.auth_mode_combo.currentData(), CookieAuthMode.BROWSER
        )

    def _selected_browser(self) -> BrowserCookieSource:
        return parse_enum(
            BrowserCookieSource, self.browser_combo.currentData(), BrowserCookieSource.FIREFOX
        )

    def _update_visibility(self) -> None:
        enabled = self.enable_cookies_cb.isChecked()
        active_mode = self._selected_active_mode()
        self.auth_mode_combo.setVisible(enabled)
        self.browser_section.setVisible(enabled and active_mode is CookieAuthMode.BROWSER)
        self.file_section.setVisible(enabled and active_mode is CookieAuthMode.FILE)
        self.social_tip_row.setVisible(not enabled and self._social_url_detected)

        if enabled and active_mode is CookieAuthMode.BROWSER:
            is_chromium = self._selected_browser().is_chromium_based
            self.chromium_warn_label.setVisible(is_chromium)
            self.browser_info_label.setVisible(not is_chromium)

    # ------------------------------------------------------------------
    # Public State Accessors
    # ------------------------------------------------------------------
    def current_auth_mode(self) -> CookieAuthMode:
        if not self.enable_cookies_cb.isChecked():
            return CookieAuthMode.OFF
        return self._selected_active_mode()

    def current_cookie_source(self) -> BrowserCookieSource:
        """Return active BrowserCookieSource, or NONE when cookies are off or in file mode."""
        if self.current_auth_mode() is not CookieAuthMode.BROWSER:
            return BrowserCookieSource.NONE
        return self._selected_browser()

    def selected_browser_source(self) -> BrowserCookieSource:
        """Return the currently chosen browser in the dropdown regardless of switch state."""
        return self._selected_browser()

    def current_profile(self) -> str:
        return self.profile_edit.text().strip()

    def current_cookies_file(self) -> str:
        return self.cookies_file_edit.text().strip()

    def set_cookie_source(self, source: BrowserCookieSource) -> None:
        """Legacy helper: NONE disables cookies, any browser enables Browser Session mode."""
        if source is BrowserCookieSource.NONE:
            self.set_auth_state(CookieAuthMode.OFF)
        else:
            self.set_auth_state(CookieAuthMode.BROWSER, source)

    def set_auth_state(
        self,
        mode: CookieAuthMode,
        browser: BrowserCookieSource | None = None,
        *,
        profile: str | None = None,
        cookies_file: str | None = None,
    ) -> None:
        self._syncing = True
        try:
            if browser is not None and browser is not BrowserCookieSource.NONE:
                set_combo_by_data(self.browser_combo, browser.value)
            if profile is not None:
                self.profile_edit.setText(profile)
            if cookies_file is not None:
                self.cookies_file_edit.setText(cookies_file)

            if mode is CookieAuthMode.OFF:
                self.enable_cookies_cb.setChecked(False)
            else:
                self.enable_cookies_cb.setChecked(True)
                set_combo_by_data(self.auth_mode_combo, mode.value)
            self._update_visibility()
        finally:
            self._syncing = False
