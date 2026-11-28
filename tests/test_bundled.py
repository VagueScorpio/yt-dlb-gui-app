"""Tests for standalone frozen-executable bundled binary discovery, staging, and --self-test."""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path

from yt_dlp_gui.app import main as app_main
from yt_dlp_gui.core.bundled import (
    get_bundled_bin_dirs,
    is_frozen,
    stage_writable_yt_dlp,
)
from yt_dlp_gui.core.config_store import ConfigStore
from yt_dlp_gui.core.dependencies import discover_ffmpeg, discover_yt_dlp
from yt_dlp_gui.core.runner import UpdateYtDlpWorker
from yt_dlp_gui.ui.main_window import MainWindow


def _make_fake_tool(directory: Path, name: str, py_body: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        py_file = directory / f"{name}_impl.py"
        py_file.write_text(py_body, encoding="utf-8")
        cmd_file = directory / f"{name}.exe"
        cmd_file.write_text(py_body, encoding="utf-8")
        return cmd_file

    exe = directory / name
    exe.write_text(f"#!{sys.executable}\n{py_body}", encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    return exe


def test_frozen_discovers_bundled_meipass_binaries_without_path(
    tmp_path: Path, monkeypatch
) -> None:
    if sys.platform.startswith("win"):
        return

    meipass = tmp_path / "_MEI12345"
    bin_dir = meipass / "bin"
    _make_fake_tool(bin_dir, "yt-dlp", "print('2026.11.27')\n")
    _make_fake_tool(bin_dir, "ffmpeg", "print('ffmpeg version 7.1-static')\n")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setattr("shutil.which", lambda _name: None)

    assert is_frozen() is True
    assert bin_dir in get_bundled_bin_dirs()

    yt_info = discover_yt_dlp()
    ff_info = discover_ffmpeg()

    assert yt_info.found is True
    assert yt_info.is_bundled is True
    assert yt_info.is_managed is False
    assert yt_info.in_path is False
    assert yt_info.version == "2026.11.27"
    assert yt_info.source_label == "Bundled"

    assert ff_info.found is True
    assert ff_info.is_bundled is True
    assert ff_info.version == "7.1-static"


def test_managed_updated_binary_takes_priority_over_bundled(
    tmp_path: Path, monkeypatch
) -> None:
    if sys.platform.startswith("win"):
        return

    meipass = tmp_path / "_MEI999"
    bundled_bin = meipass / "bin"
    bundled_yt = _make_fake_tool(bundled_bin, "yt-dlp", "print('2026.01.01')\n")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setattr("shutil.which", lambda _name: None)

    # Initially discovers bundled copy
    before = discover_yt_dlp()
    assert before.is_bundled is True
    assert before.version == "2026.01.01"

    # Stage writable copy and simulate an updated version
    staged = stage_writable_yt_dlp(bundled_yt)
    assert staged.is_file()
    staged.write_text(f"#!{sys.executable}\nprint('2026.12.01')\n", encoding="utf-8")
    staged.chmod(staged.stat().st_mode | stat.S_IEXEC)

    after = discover_yt_dlp()
    assert after.is_managed is True
    assert after.is_bundled is False
    assert after.version == "2026.12.01"
    assert after.source_label == "Managed (Updated)"


def test_update_worker_stages_bundled_yt_dlp_before_running_u(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    if sys.platform.startswith("win"):
        return

    meipass = tmp_path / "_MEI_UPD"
    bundled_yt = _make_fake_tool(
        meipass / "bin",
        "yt-dlp",
        "import sys; print('Updated OK from', sys.argv[0], sys.argv[1:])\n",
    )

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))

    logs: list[str] = []
    results: list[tuple[bool, str]] = []
    worker = UpdateYtDlpWorker(str(bundled_yt), is_bundled=True)
    worker.log_line.connect(logs.append)
    worker.update_complete.connect(lambda ok, msg: results.append((ok, msg)))
    worker.start()

    qtbot.waitUntil(lambda: len(results) == 1, timeout=5000)
    worker.wait(2000)

    assert results[0][0] is True
    assert any("Staged persistent yt-dlp binary" in line for line in logs)
    assert (tmp_path / "cfg" / "yt-dlp-gui" / "bin" / "yt-dlp").is_file()


def test_bundled_command_preview_stays_clean_while_execution_uses_bundled_paths(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    if sys.platform.startswith("win"):
        return

    meipass = tmp_path / "_MEI_GUI"
    _make_fake_tool(meipass / "bin", "yt-dlp", "print('2026.11.27')\n")
    _make_fake_tool(meipass / "bin", "ffmpeg", "print('ffmpeg version 7.1')\n")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setattr("shutil.which", lambda _name: None)

    win = MainWindow(config_store=ConfigStore(tmp_path / "settings.json"), auto_check_deps=False)
    qtbot.addWidget(win)
    win._on_dependencies_checked(discover_yt_dlp(), discover_ffmpeg())

    # Footer badges show Bundled status
    assert "(Bundled)" in win.yt_dlp_badge.text()
    assert "(Bundled)" in win.ffmpeg_badge.text()

    # Live preview stays concise and copyable (no ugly _MEIPASS temp path)
    assert "_MEI_GUI" not in win.command_preview_edit.text()

    # Actual execution command uses exact bundled yt-dlp and --ffmpeg-location
    exec_cmd = win.create_command_builder(for_preview=False).build(
        win.build_options(), "https://example.com/v"
    )
    assert exec_cmd[0] == str(meipass / "bin" / "yt-dlp")
    assert "--ffmpeg-location" in exec_cmd
    assert exec_cmd[exec_cmd.index("--ffmpeg-location") + 1] == str(meipass / "bin" / "ffmpeg")


def test_app_self_test_require_bundled_writes_json_report(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    if sys.platform.startswith("win"):
        return

    meipass = tmp_path / "_MEI_SELFTEST"
    _make_fake_tool(meipass / "bin", "yt-dlp", "print('2026.11.27')\n")
    _make_fake_tool(meipass / "bin", "ffmpeg", "print('ffmpeg version 7.1')\n")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setattr("shutil.which", lambda _name: None)

    report_path = tmp_path / "self_test.json"
    code = app_main(
        ["yt-dlp-gui", "--self-test", "--require-bundled", "--self-test-out", str(report_path)]
    )
    assert code == 0
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["ok"] is True
    assert report["frozen"] is True
    assert report["yt_dlp"]["is_bundled"] is True
    assert report["ffmpeg"]["is_bundled"] is True
