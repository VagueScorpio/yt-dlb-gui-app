"""Headless PySide6 GUI integration tests."""

from __future__ import annotations

import stat
import sys
from pathlib import Path

from yt_dlp_gui.core.config_store import ConfigStore
from yt_dlp_gui.core.models import (
    AudioFormat,
    BrowserCookieSource,
    DependencyInfo,
    FilenameTemplatePreset,
    QualityPreset,
    QueueItemStatus,
)
from yt_dlp_gui.ui.main_window import MainWindow


def _make_window(qtbot, tmp_path: Path) -> MainWindow:
    store = ConfigStore(config_file=tmp_path / "settings.json")
    win = MainWindow(config_store=store, auto_check_deps=False)
    win.folder_edit.setText(str(tmp_path / "downloads"))
    qtbot.addWidget(win)
    return win


def _make_mock_yt_dlp(tmp_path: Path) -> Path:
    script = tmp_path / "mock-yt-dlp"
    script.write_text(
        f"#!{sys.executable}\n"
        "import sys, time\n"
        "url = sys.argv[-1]\n"
        "print(f'[download] Destination: /tmp/Demo Video {url[-4:]}.f137.mp4', flush=True)\n"
        "print('[download]  50.0% of   10.00MiB at    5.00MiB/s ETA 00:01', flush=True)\n"
        "time.sleep(0.05)\n"
        "print('[download] 100.0% of   10.00MiB at    5.00MiB/s ETA 00:00', flush=True)\n"
        "if 'FAIL' in url:\n"
        "    print('ERROR: simulated download failure', flush=True)\n"
        "    sys.exit(1)\n",
        encoding="utf-8",
    )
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


def test_social_media_mode_preset_and_restore(qtbot, tmp_path: Path) -> None:
    win = _make_window(qtbot, tmp_path)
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

    # Toggle OFF -> restores previous settings
    win.advanced_panel.social_mode_btn.setChecked(False)
    assert win.current_quality() is QualityPreset.P720
    assert win.current_template_preset() is FilenameTemplatePreset.CLEAN_TITLE
    assert win.advanced_panel.current_cookie_source() is BrowserCookieSource.NONE


def test_single_download_end_to_end(qtbot, tmp_path: Path) -> None:
    win = _make_window(qtbot, tmp_path)
    mock_bin = _make_mock_yt_dlp(tmp_path)
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path=str(mock_bin), version="2026.05.12")
    win.url_input.setText("https://example.com/watch?v=1234")

    win.start_single_download()
    qtbot.waitUntil(lambda: win.download_btn.isEnabled(), timeout=5000)

    assert win.single_progress_bar.value() == 100
    assert "Download complete" in win.single_status_label.text()
    assert "100.0%" in win.log_console.console.toPlainText()


def test_batch_queue_concurrent_execution_and_retry(qtbot, tmp_path: Path) -> None:
    win = _make_window(qtbot, tmp_path)
    mock_bin = _make_mock_yt_dlp(tmp_path)
    win.yt_dlp_info = DependencyInfo(name="yt-dlp", path=str(mock_bin), version="2026.05.12")

    win.batch_panel.urls_input.setPlainText(
        "# comment line\n"
        "https://example.com/ok_0001\n"
        "\n"
        "https://example.com/FAIL_02\n"
        "https://example.com/ok_0003\n"
    )
    added = win.batch_panel.add_urls_from_input()
    assert added == 3
    assert win.batch_panel.total_items() == 3

    win.batch_panel.concurrency_spin.setValue(2)
    win.batch_panel._on_start_clicked()
    qtbot.waitUntil(lambda: not win._batch_manager.is_running, timeout=8000)

    statuses = [item.status for item in win.batch_panel._items.values()]
    assert statuses.count(QueueItemStatus.COMPLETED) == 2
    assert statuses.count(QueueItemStatus.FAILED) == 1

    # Titles were detected from mock yt-dlp output
    titles = [item.title for item in win.batch_panel._items.values()]
    assert any("Demo Video" in t for t in titles)

    # Clear completed leaves only the failed item
    win.batch_panel.clear_completed()
    assert win.batch_panel.total_items() == 1
