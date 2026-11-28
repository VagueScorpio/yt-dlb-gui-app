"""Headless PySide6 GUI integration tests."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QMessageBox, QProgressBar

from tests import make_fake_binary
from yt_dlp_gui.core.config_store import ConfigStore
from yt_dlp_gui.core.models import (
    AppSettings,
    AudioFormat,
    BrowserCookieSource,
    DependencyInfo,
    FilenameTemplatePreset,
    QualityPreset,
    QueueItemStatus,
)
from yt_dlp_gui.ui.main_window import MainWindow
from yt_dlp_gui.ui.widgets.path_override_dialog import PathOverrideDialog


def _make_window(qtbot, tmp_path: Path) -> MainWindow:
    store = ConfigStore(config_file=tmp_path / "settings.json")
    win = MainWindow(config_store=store, auto_check_deps=False)
    win.folder_edit.setText(str(tmp_path / "downloads"))
    qtbot.addWidget(win)
    return win


def _make_mock_yt_dlp(
    tmp_path: Path,
    body: str | None = None,
    name: str = "mock-yt-dlp",
    *,
    monkeypatch=None,
) -> Path:
    """Create a cross-platform runnable mock yt-dlp script."""
    if body is None:
        body = (
            "import sys, time\n"
            "url = sys.argv[-1]\n"
            "print(f'[download] Destination: /tmp/Demo Video {url[-4:]}.f137.mp4', flush=True)\n"
            "print('[download]  50.0% of   10.00MiB at    5.00MiB/s ETA 00:01', flush=True)\n"
            "time.sleep(0.05)\n"
            "print('[download] 100.0% of   10.00MiB at    5.00MiB/s ETA 00:00', flush=True)\n"
            "if 'FAIL' in url:\n"
            "    print('ERROR: simulated download failure', flush=True)\n"
            "    sys.exit(1)\n"
        )
    return make_fake_binary(tmp_path, name, body, monkeypatch=monkeypatch)


def test_defaults_and_live_command_preview(qtbot, tmp_path: Path) -> None:
    win = _make_window(qtbot, tmp_path)

    assert win.current_quality() is QualityPreset.P720
    assert "--ignore-config" in win.command_preview_edit.text()
    assert "height<=720" in win.command_preview_edit.text()
    assert "--merge-output-format mp4" in win.command_preview_edit.text()

    win.url_input.setText("https://youtu.be/test123")
    assert "https://youtu.be/test123" in win.command_preview_edit.text()

    # Custom filename template visibility & preview
    custom_idx = win.template_combo.findData(FilenameTemplatePreset.CUSTOM.value)
    win.template_combo.setCurrentIndex(custom_idx)
    assert win.custom_template_edit.isVisibleTo(win) is True
    win.custom_template_edit.setText("%(id)s.%(ext)s")
    assert "%(id)s.%(ext)s" in win.command_preview_edit.text()


def test_audio_mode_switching(qtbot, tmp_path: Path) -> None:
    win = _make_window(qtbot, tmp_path)

    audio_idx = win.quality_combo.findData(QualityPreset.AUDIO_ONLY.value)
    win.quality_combo.setCurrentIndex(audio_idx)
    assert win.audio_extract_cb.isChecked() is True
    assert win.current_format() is AudioFormat.MP3
    assert "-x --audio-format mp3 --audio-quality 0" in win.command_preview_edit.text()

    # Uncheck Extract Audio Only -> reverts cleanly to 720p video mode
    win.audio_extract_cb.setChecked(False)
    assert win.current_quality() is QualityPreset.P720
    assert "--merge-output-format mp4" in win.command_preview_edit.text()


def test_social_media_mode_preset_restore_and_persistence(qtbot, tmp_path: Path) -> None:
    store = ConfigStore(config_file=tmp_path / "settings.json")
    win = MainWindow(config_store=store, auto_check_deps=False)
    qtbot.addWidget(win)

    assert win.current_quality() is QualityPreset.P720
    assert win.current_template_preset() is FilenameTemplatePreset.CLEAN_TITLE
    assert win.advanced_panel.current_cookie_source() is BrowserCookieSource.NONE

    # Toggle ON
    win.advanced_panel.social_mode_btn.setChecked(True)
    assert win.current_quality() is QualityPreset.BEST
    assert win.current_template_preset() is FilenameTemplatePreset.UPLOADER_TITLE
    assert win.advanced_panel.current_cookie_source() is BrowserCookieSource.FIREFOX
    assert "--cookies-from-browser firefox" in win.command_preview_edit.text()
    assert "height<=" not in win.command_preview_edit.text()

    # Persist while social mode is ON, reload into a fresh window, and verify restore works (F-004)
    store.save(win.collect_settings())
    win2 = MainWindow(config_store=store, auto_check_deps=False)
    qtbot.addWidget(win2)
    assert win2.advanced_panel.social_mode_btn.isChecked() is True
    assert win2.current_quality() is QualityPreset.BEST

    win2.advanced_panel.social_mode_btn.setChecked(False)
    assert win2.current_quality() is QualityPreset.P720
    assert win2.current_template_preset() is FilenameTemplatePreset.CLEAN_TITLE
    assert win2.advanced_panel.current_cookie_source() is BrowserCookieSource.NONE

    # Saved custom settings with social_media_mode=True must NOT be overwritten on startup (F-004)
    store.save(
        AppSettings(
            output_dir=str(tmp_path / "dl"),
            social_media_mode=True,
            quality=QualityPreset.P1080.value,
            filename_preset=FilenameTemplatePreset.TITLE_VIDEO_ID.value,
            extract_audio=True,
            cookies_browser=BrowserCookieSource.CHROME.value,
        )
    )
    win3 = MainWindow(config_store=store, auto_check_deps=False)
    qtbot.addWidget(win3)
    assert win3.current_quality() is QualityPreset.P1080
    assert win3.current_template_preset() is FilenameTemplatePreset.TITLE_VIDEO_ID
    assert win3.audio_extract_cb.isChecked() is True
    assert win3.advanced_panel.current_cookie_source() is BrowserCookieSource.CHROME


def test_fallback_ffmpeg_passes_ffmpeg_location(qtbot, tmp_path: Path) -> None:
    win = _make_window(qtbot, tmp_path)
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path="/usr/bin/yt-dlp", in_path=True)
    win.ffmpeg_info = DependencyInfo(
        name="ffmpeg", path="/opt/custom/ffmpeg", is_override=False, in_path=False
    )
    builder = win.create_command_builder(for_preview=False)
    cmd = builder.build(win.build_options(), "https://example.com/v")
    assert "--ffmpeg-location" in cmd
    assert cmd[cmd.index("--ffmpeg-location") + 1] == "/opt/custom/ffmpeg"


def test_single_download_end_to_end_and_cancellation(qtbot, tmp_path: Path, monkeypatch) -> None:
    win = _make_window(qtbot, tmp_path)
    mock_bin = _make_mock_yt_dlp(tmp_path, monkeypatch=monkeypatch)
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path=str(mock_bin), version="2026.05.12")
    win.url_input.setText("https://example.com/watch?v=1234")

    win.start_single_download()
    # Mutual exclusion: batch start is disabled while single download runs (F-013)
    assert win.batch_panel.start_queue_btn.isEnabled() is False
    qtbot.waitUntil(lambda: win.download_btn.isEnabled(), timeout=5000)

    assert win.single_progress_bar.value() == 100
    assert "Download complete" in win.single_status_label.text()
    assert "100.0%" in win.log_console.console.toPlainText()
    assert win.batch_panel.start_queue_btn.isEnabled() is True

    # Test cancellation on a slow mock script (F-007)
    slow_bin = _make_mock_yt_dlp(
        tmp_path,
        name="slow-yt-dlp",
        monkeypatch=monkeypatch,
        body=(
            "import time\n"
            "print('[download]  10.0% of   10.00MiB at    1.00MiB/s ETA 00:09', flush=True)\n"
            "time.sleep(10)\n"
        ),
    )
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path=str(slow_bin), version="2026.05.12")
    win.start_single_download()
    qtbot.waitUntil(lambda: "10.0%" in win.log_console.console.toPlainText(), timeout=3000)
    win.stop_single_download()
    qtbot.waitUntil(lambda: win.download_btn.isEnabled(), timeout=5000)
    assert win.single_progress_bar.format() == "Stopped"


def test_batch_queue_concurrent_execution_clear_and_retry(qtbot, tmp_path: Path, monkeypatch) -> None:
    win = _make_window(qtbot, tmp_path)
    flag_file = tmp_path / "allow_retry_success.flag"
    active_dir = tmp_path / "active"
    active_dir.mkdir()
    peak_file = tmp_path / "peak_concurrency.txt"

    mock_bin = _make_mock_yt_dlp(
        tmp_path,
        name="batch-yt-dlp",
        monkeypatch=monkeypatch,
        body=(
            "import os, sys, time\n"
            "from pathlib import Path\n"
            f"active_dir = Path({str(active_dir)!r})\n"
            f"peak_file = Path({str(peak_file)!r})\n"
            f"flag_file = Path({str(flag_file)!r})\n"
            "url = sys.argv[-1]\n"
            "marker = active_dir / f'{os.getpid()}_{time.time_ns()}'\n"
            "marker.write_text('1', encoding='utf-8')\n"
            "try:\n"
            "    cur = len(list(active_dir.iterdir()))\n"
            "    prev = int(peak_file.read_text(encoding='utf-8')) if peak_file.exists() else 0\n"
            "    if cur > prev:\n"
            "        peak_file.write_text(str(cur), encoding='utf-8')\n"
            "    print(f'[download] Destination: /tmp/Demo Video {url[-4:]}.f251-drc.webm', flush=True)\n"
            "    print('[download]  50.0% of   10.00MiB at    5.00MiB/s ETA 00:01', flush=True)\n"
            "    time.sleep(0.2)\n"
            "    if 'FAIL' in url and not flag_file.exists():\n"
            "        print('ERROR: simulated download failure', flush=True)\n"
            "        sys.exit(1)\n"
            "    print('[download] 100.0% of   10.00MiB at    5.00MiB/s ETA 00:00', flush=True)\n"
            "finally:\n"
            "    marker.unlink(missing_ok=True)\n"
        ),
    )
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path=str(mock_bin), version="2026.05.12")

    # Include UTF-8 BOM on line 1 (F-024)
    win.batch_panel.urls_input.setPlainText(
        "\ufeff# comment line\n"
        "\ufeffhttps://example.com/ok_0001\n"
        "\n"
        "https://example.com/FAIL_02\n"
        "https://example.com/ok_0003\n"
    )
    added = win.batch_panel.add_urls_from_input()
    assert added == 3
    assert win.batch_panel.total_items() == 3

    win.batch_panel.concurrency_spin.setValue(2)
    win.batch_panel._on_start_clicked()
    assert win.download_btn.isEnabled() is False
    assert win.batch_panel.clear_completed_btn.isEnabled() is False

    qtbot.waitUntil(lambda: not win._batch_manager.is_running, timeout=8000)

    assert int(peak_file.read_text(encoding="utf-8")) >= 2

    statuses = [item.status for item in win.batch_panel._items.values()]
    assert statuses.count(QueueItemStatus.COMPLETED) == 2
    assert statuses.count(QueueItemStatus.FAILED) == 1

    # Titles stripped `.f251-drc.webm` cleanly
    titles = [item.title for item in win.batch_panel._items.values()]
    assert all("Demo Video" in t and ".f251-drc" not in t for t in titles)

    # Clear completed leaves only the failed item AND preserves its "Failed" progress label (F-022)
    win.batch_panel.clear_completed()
    assert win.batch_panel.total_items() == 1
    pbar = win.batch_panel.table.cellWidget(0, win.batch_panel.COL_PROGRESS)
    assert isinstance(pbar, QProgressBar)
    assert pbar.format() == "Failed"

    # Now allow retry to succeed and exercise retry_failed() end-to-end (F-031)
    flag_file.write_text("ok", encoding="utf-8")
    win.batch_panel.retry_failed()
    qtbot.waitUntil(lambda: not win._batch_manager.is_running, timeout=8000)
    remaining = list(win.batch_panel._items.values())
    assert len(remaining) == 1
    assert remaining[0].status is QueueItemStatus.COMPLETED


def test_path_override_dialog_validation(qtbot, tmp_path: Path, monkeypatch) -> None:
    warnings: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, _t, msg: warnings.append(msg))

    dlg = PathOverrideDialog(yt_dlp_override="/nonexistent/does-not-exist")
    qtbot.addWidget(dlg)
    dlg.accept()
    assert len(warnings) == 1
    assert dlg.result() == 0  # Rejected

    valid_bin = _make_mock_yt_dlp(tmp_path, name="valid-yt")
    dlg.yt_dlp_edit.setText(str(valid_bin))
    dlg.accept()
    assert dlg.result() == 1  # Accepted


def test_close_event_survives_unwritable_config(qtbot, tmp_path: Path, monkeypatch) -> None:
    win = _make_window(qtbot, tmp_path)

    def broken_save(_settings):
        raise OSError("Read-only filesystem")

    monkeypatch.setattr(win.config_store, "save", broken_save)
    # Must not raise unhandled OSError (F-006)
    win.close()


def test_update_and_download_mutual_exclusion(qtbot, tmp_path: Path, monkeypatch) -> None:
    win = _make_window(qtbot, tmp_path)
    slow_upd = _make_mock_yt_dlp(
        tmp_path,
        name="slow-update-yt-dlp",
        monkeypatch=monkeypatch,
        body="import time\nprint('Updating yt-dlp...', flush=True)\ntime.sleep(0.25)\nprint('yt-dlp is up to date', flush=True)\n",
    )
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path=str(slow_upd), version="2026.05.12")
    win._sync_action_state()

    # Prevent post-update recheck from touching system PATH binaries
    monkeypatch.setattr(win, "check_dependencies", lambda: None)

    win.run_yt_dlp_update()
    assert win._update_active is True
    assert win.download_btn.isEnabled() is False
    assert win.batch_panel.start_queue_btn.isEnabled() is False
    assert win.update_yt_dlp_btn.isEnabled() is False

    # Starting a single download while update is running must be ignored
    win.url_input.setText("https://example.com/watch?v=blocked")
    win.start_single_download()
    assert win._single_active is False

    qtbot.waitUntil(lambda: not win._update_active, timeout=5000)
    assert win.download_btn.isEnabled() is True
    assert win.batch_panel.start_queue_btn.isEnabled() is True
    assert win.update_yt_dlp_btn.isEnabled() is True


def test_prepare_download_shows_checking_message_during_startup_probe(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    win = _make_window(qtbot, tmp_path)
    infos: list[tuple[str, str]] = []
    warnings: list[tuple[str, str]] = []
    monkeypatch.setattr(QMessageBox, "information", lambda _p, title, msg: infos.append((title, msg)))
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, title, msg: warnings.append((title, msg)))

    class _RunningDepWorker:
        def isRunning(self) -> bool:
            return True

    win._dep_worker = _RunningDepWorker()  # type: ignore[assignment]
    result = win._prepare_download("https://example.com/v")
    assert result is None
    assert len(infos) == 1 and infos[0][0] == "Checking Dependencies"
    assert warnings == []
    win._dep_worker = None


def test_unverified_dependency_badges_and_cleared_tooltips(qtbot, tmp_path: Path) -> None:
    win = _make_window(qtbot, tmp_path)
    win._on_dependencies_checked(
        DependencyInfo(name="yt-dlp", path="/fake/yt-dlp", version=None),
        DependencyInfo(name="ffmpeg", path="/fake/ffmpeg", version=None),
    )
    assert "Unverified" in win.yt_dlp_badge.text()
    assert win.yt_dlp_badge.property("badge") == "warn"
    assert "Unverified" in win.ffmpeg_badge.text()
    assert win.ffmpeg_badge.property("badge") == "warn"

    win.status_footer.set_checking()
    assert win.yt_dlp_badge.toolTip() == ""
    assert win.ffmpeg_badge.toolTip() == ""


def test_batch_preview_refreshes_on_queue_change_and_blank_folder_rejected(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    win = _make_window(qtbot, tmp_path)
    win.mode_tabs.setCurrentWidget(win.batch_panel)
    assert "<BATCH_URL>" in win.command_preview_edit.text()

    win.batch_panel.add_urls(["https://example.com/batch_item_1"])
    assert "https://example.com/batch_item_1" in win.command_preview_edit.text()

    win.batch_panel.clear_all()
    assert "<BATCH_URL>" in win.command_preview_edit.text()

    # Blank output folder is rejected in _prepare_download
    warnings: list[tuple[str, str]] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, title, msg: warnings.append((title, msg)))
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path="/usr/bin/yt-dlp", version="2026.05.12")
    win.folder_edit.setText("   ")
    assert win._prepare_download("https://example.com/v") is None
    assert len(warnings) == 1 and warnings[0][0] == "No Download Folder"


def test_single_stopping_persists_across_tab_switch_and_error_tooltip(qtbot, tmp_path: Path) -> None:
    win = _make_window(qtbot, tmp_path)
    win._single_active = True
    win._single_stopping = True
    win._sync_action_state()
    assert win.stop_single_btn.isEnabled() is False
    assert win.stop_single_btn.text() == "Stopping..."

    # Switching tabs and back must not re-enable Stop while still stopping
    win.mode_tabs.setCurrentWidget(win.batch_panel)
    win.mode_tabs.setCurrentWidget(win.single_panel)
    assert win.stop_single_btn.isEnabled() is False
    assert win.stop_single_btn.text() == "Stopping..."

    long_error = "ERROR: " + "x" * 80
    win.single_panel.set_finished(1, False, long_error)
    assert win.single_status_label.toolTip() == long_error
    win.single_panel.set_starting()
    assert win.single_status_label.toolTip() == ""


def test_cookie_auth_card_switches_warnings_and_persistence(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    from yt_dlp_gui.core.models import CookieAuthMode

    store = ConfigStore(config_file=tmp_path / "settings.json")
    win = MainWindow(config_store=store, auto_check_deps=False)
    win.folder_edit.setText(str(tmp_path / "downloads"))
    qtbot.addWidget(win)

    # Pasting an Instagram URL while cookies are off shows the quick-enable tip
    assert win.auth_panel.enable_cookies_cb.isChecked() is False
    win.url_input.setText("https://www.instagram.com/p/DgIfmPYRSYo/")
    assert win.auth_panel.social_tip_row.isVisibleTo(win) is True

    # Clicking quick-enable enables Firefox cookies and updates command preview
    win.auth_panel.quick_enable_firefox_btn.click()
    assert win.auth_panel.enable_cookies_cb.isChecked() is True
    assert win.auth_panel.current_auth_mode() is CookieAuthMode.BROWSER
    assert win.auth_panel.current_cookie_source() is BrowserCookieSource.FIREFOX
    assert win.auth_panel.chromium_warn_label.isVisibleTo(win) is False
    assert win.auth_panel.social_tip_row.isVisibleTo(win) is False
    assert "--cookies-from-browser firefox" in win.command_preview_edit.text()

    # Selecting Chrome shows the Windows Chromium DB lock warning and supports profile syntax
    chrome_idx = win.auth_panel.browser_combo.findData(BrowserCookieSource.CHROME.value)
    win.auth_panel.browser_combo.setCurrentIndex(chrome_idx)
    assert win.auth_panel.chromium_warn_label.isVisibleTo(win) is True
    win.auth_panel.profile_edit.setText("Profile 1")
    assert "--cookies-from-browser" in win.command_preview_edit.text()
    assert "chrome:Profile 1" in win.command_preview_edit.text()

    # Toggling switch OFF hides cookies from preview while preserving Chrome + Profile 1
    win.auth_panel.enable_cookies_cb.setChecked(False)
    assert "--cookies-from-browser" not in win.command_preview_edit.text()
    win.auth_panel.enable_cookies_cb.setChecked(True)
    assert "chrome:Profile 1" in win.command_preview_edit.text()

    # Switching to Cookies File mode validates missing file and accepts valid file
    file_mode_idx = win.auth_panel.auth_mode_combo.findData(CookieAuthMode.FILE.value)
    win.auth_panel.auth_mode_combo.setCurrentIndex(file_mode_idx)
    win.auth_panel.cookies_file_edit.setText(str(tmp_path / "missing_cookies.txt"))
    warnings: list[tuple[str, str]] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, title, msg: warnings.append((title, msg)))
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path="/usr/bin/yt-dlp", version="2026.05.12")
    assert win._prepare_download("https://www.instagram.com/p/DgIfmPYRSYo/") is None
    assert len(warnings) == 1 and warnings[0][0] == "Cookies File Not Found"

    real_cookies = tmp_path / "cookies.txt"
    real_cookies.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    win.auth_panel.cookies_file_edit.setText(str(real_cookies))
    assert "--cookies " in win.command_preview_edit.text()
    prepared = win._prepare_download("https://www.instagram.com/p/DgIfmPYRSYo/")
    assert prepared is not None
    _opts, _builder, cmd = prepared
    assert cmd[cmd.index("--cookies") + 1] == str(real_cookies)

    # Persist and reload into a fresh window
    store.save(win.collect_settings())
    win2 = MainWindow(config_store=store, auto_check_deps=False)
    qtbot.addWidget(win2)
    assert win2.auth_panel.current_auth_mode() is CookieAuthMode.FILE
    assert win2.auth_panel.current_cookies_file() == str(real_cookies)
    assert win2.auth_panel.selected_browser_source() is BrowserCookieSource.CHROME
    assert win2.auth_panel.current_profile() == "Profile 1"


