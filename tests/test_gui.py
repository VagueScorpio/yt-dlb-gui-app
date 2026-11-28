"""Headless PySide6 GUI integration tests."""

from __future__ import annotations

import stat
import sys
from pathlib import Path

from PySide6.QtWidgets import QMessageBox, QProgressBar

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
    monkeypatch,
    body: str | None = None,
    name: str = "mock-yt-dlp",
) -> Path:
    """Create a cross-platform runnable mock yt-dlp script.

    On POSIX, creates an executable `#!` script. On Windows, writes a `.py` script
    and transparently dispatches `[script.py, ...]` to `[sys.executable, script.py, ...]`
    so real `python.exe` subprocesses run without `cmd.exe` choking on `<` in `-f` flags.
    """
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

    if sys.platform.startswith("win"):
        import subprocess as _sp

        py_file = tmp_path / f"{name}.py"
        py_file.write_text(body, encoding="utf-8")

        if not getattr(_sp.Popen, "_yt_dlp_gui_test_wrapped", False):
            real_popen = _sp.Popen

            def _popen_dispatch(args, *pargs, **kwargs):
                if isinstance(args, list) and args and str(args[0]).endswith(".py"):
                    args = [sys.executable, *args]
                return real_popen(args, *pargs, **kwargs)

            _popen_dispatch._yt_dlp_gui_test_wrapped = True  # type: ignore[attr-defined]
            monkeypatch.setattr(_sp, "Popen", _popen_dispatch)
        return py_file

    script = tmp_path / name
    script.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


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


def test_single_download_end_to_end_and_cancellation(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    win = _make_window(qtbot, tmp_path)
    mock_bin = _make_mock_yt_dlp(tmp_path, monkeypatch)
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
        monkeypatch,
        name="slow-yt-dlp",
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


def test_batch_queue_concurrent_execution_clear_and_retry(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    win = _make_window(qtbot, tmp_path)
    flag_file = tmp_path / "allow_retry_success.flag"
    active_dir = tmp_path / "active"
    active_dir.mkdir()
    peak_dir = tmp_path / "peaks"
    peak_dir.mkdir()

    mock_bin = _make_mock_yt_dlp(
        tmp_path,
        monkeypatch,
        name="batch-yt-dlp",
        body=(
            "import os, sys, time\n"
            "from pathlib import Path\n"
            f"active_dir = Path({str(active_dir)!r})\n"
            f"peak_dir = Path({str(peak_dir)!r})\n"
            f"flag_file = Path({str(flag_file)!r})\n"
            "url = sys.argv[-1]\n"
            "tag = f'{os.getpid()}_{time.time_ns()}'\n"
            "marker = active_dir / tag\n"
            "marker.write_text('1', encoding='utf-8')\n"
            "try:\n"
            "    cur = len(list(active_dir.iterdir()))\n"
            "    print(f'[download] Destination: /tmp/Demo Video {url[-4:]}.f251-drc.webm', flush=True)\n"
            "    print('[download]  50.0% of   10.00MiB at    5.00MiB/s ETA 00:01', flush=True)\n"
            "    time.sleep(0.15)\n"
            "    cur = max(cur, len(list(active_dir.iterdir())))\n"
            "    (peak_dir / tag).write_text(str(cur), encoding='utf-8')\n"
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

    qtbot.waitUntil(lambda: not win._batch_manager.is_running, timeout=10000)

    observed_peaks = [int(p.read_text(encoding="utf-8")) for p in peak_dir.iterdir()]
    assert max(observed_peaks, default=0) >= 2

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
    qtbot.waitUntil(lambda: not win._batch_manager.is_running, timeout=10000)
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

    valid_bin = _make_mock_yt_dlp(tmp_path, monkeypatch, name="valid-yt")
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


def test_downloads_are_blocked_while_yt_dlp_update_is_running(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    win = _make_window(qtbot, tmp_path)
    slow_upd = _make_mock_yt_dlp(
        tmp_path,
        monkeypatch,
        name="slow-upd-yt-dlp",
        body="import time; print('Checking update...', flush=True); time.sleep(0.4)\n",
    )
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path=str(slow_upd), version="2026.11.23")
    win.url_input.setText("https://example.com/watch?v=9999")
    win.batch_panel.add_urls(["https://example.com/watch?v=8888"])

    win.run_yt_dlp_update()
    assert win._update_active is True
    assert win.download_btn.isEnabled() is False
    assert win.batch_panel.start_queue_btn.isEnabled() is False
    assert win.batch_panel.retry_failed_btn.isEnabled() is False

    # Programmatic calls during update must also be ignored
    win.start_single_download()
    assert win._single_active is False

    qtbot.waitUntil(lambda: not win._update_active, timeout=5000)
    assert win.download_btn.isEnabled() is True
    assert win.batch_panel.start_queue_btn.isEnabled() is True


def test_browser_cookies_switches_warnings_and_cookies_file_mode(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    store = ConfigStore(config_file=tmp_path / "settings.json")
    win = MainWindow(config_store=store, auto_check_deps=False)
    win.folder_edit.setText(str(tmp_path / "downloads"))
    qtbot.addWidget(win)

    # Default: guest mode (off)
    assert win.cookies_enable_cb.isChecked() is False
    assert win.cookies_file_cb.isChecked() is False
    assert win.cookies_browser_combo.isEnabled() is False
    assert win.cookies_hint_label.property("hintState") == "muted"
    assert "--cookies-from-browser" not in win.command_preview_edit.text()

    # Turn ON Browser Cookies switch -> defaults to Firefox (recommended, no lock warning)
    win.cookies_enable_cb.setChecked(True)
    assert win.cookies_browser_combo.isEnabled() is True
    assert win.current_cookie_source() is BrowserCookieSource.FIREFOX
    assert win.cookies_hint_label.property("hintState") == "ok"
    assert "--cookies-from-browser firefox" in win.command_preview_edit.text()

    # Optional profile appends :profile
    win.cookies_profile_edit.setText("default-release")
    assert "--cookies-from-browser firefox:default-release" in win.command_preview_edit.text()

    # Switch to Chrome -> triggers Windows Chromium cookie-database lock warning
    chrome_idx = win.cookies_browser_combo.findData(BrowserCookieSource.CHROME.value)
    win.cookies_browser_combo.setCurrentIndex(chrome_idx)
    assert win.current_cookie_source() is BrowserCookieSource.CHROME
    assert win.cookies_hint_label.property("hintState") == "warn"
    assert "lock their cookie databases" in win.cookies_hint_label.text()
    assert "--cookies-from-browser chrome:default-release" in win.command_preview_edit.text()

    # Switch to Edge -> also warns
    edge_idx = win.cookies_browser_combo.findData(BrowserCookieSource.EDGE.value)
    win.cookies_browser_combo.setCurrentIndex(edge_idx)
    assert win.cookies_hint_label.property("hintState") == "warn"

    # Toggle switch OFF and back ON -> remembers Edge
    win.cookies_enable_cb.setChecked(False)
    assert "--cookies-from-browser" not in win.command_preview_edit.text()
    win.cookies_enable_cb.setChecked(True)
    assert win.current_cookie_source() is BrowserCookieSource.EDGE

    # Switch to cookies.txt file mode -> mutually exclusive with browser switch
    win.cookies_file_cb.setChecked(True)
    assert win.cookies_enable_cb.isChecked() is False
    assert win.cookies_file_edit.isVisibleTo(win) is True
    assert win.cookies_hint_label.property("hintState") == "warn"

    # Missing cookies.txt file is caught before starting download
    warnings: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda _p, _t, msg: warnings.append(msg))
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path="/usr/bin/yt-dlp", version="2026.11.23")
    win.url_input.setText("https://www.instagram.com/p/DgIfmPYRSYo/")
    win.cookies_file_edit.setText(str(tmp_path / "missing_cookies.txt"))
    win.start_single_download()
    assert len(warnings) == 1
    assert "does not exist" in warnings[0]

    # Existing cookies.txt file passes validation and emits --cookies
    cookies_txt = tmp_path / "ig_cookies.txt"
    cookies_txt.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    win.cookies_file_edit.setText(str(cookies_txt))
    assert win.cookies_hint_label.property("hintState") == "ok"
    assert "--cookies" in win.command_preview_edit.text()
    assert "--cookies-from-browser" not in win.command_preview_edit.text()

    # Persist & reload into fresh window
    store.save(win.collect_settings())
    win2 = MainWindow(config_store=store, auto_check_deps=False)
    qtbot.addWidget(win2)
    assert win2.cookies_file_cb.isChecked() is True
    assert win2.cookies_file_edit.text() == str(cookies_txt)
    assert win2.cookies_profile_edit.text() == "default-release"

    # Auth/cookie-lock failure hints append actionable tips to log console
    win2._append_auth_error_hint("ERROR: Could not copy Chrome cookie database")
    assert "lock their cookie databases" in win2.log_console.console.toPlainText()
    win2._append_auth_error_hint("ERROR: [Instagram] login required to view this age-restricted post")
    assert "Pass Browser Cookies" in win2.log_console.console.toPlainText()
