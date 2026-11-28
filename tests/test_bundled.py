"""Tests for standalone frozen-executable bundled binary discovery, staging, and --self-test."""

from __future__ import annotations

import json
import stat
import subprocess
import sys
from pathlib import Path

from yt_dlp_gui.app import main as app_main
from yt_dlp_gui.core.bundled import (
    binary_filename,
    get_bundled_bin_dirs,
    is_frozen,
    stage_writable_yt_dlp,
)
from yt_dlp_gui.core.config_store import ConfigStore
from yt_dlp_gui.core.dependencies import (
    discover_ffmpeg,
    discover_ffprobe,
    discover_yt_dlp,
)
from yt_dlp_gui.core.runner import UpdateYtDlpWorker
from yt_dlp_gui.ui.main_window import MainWindow


def _set_user_config_env(tmp_path: Path, monkeypatch) -> Path:
    cfg_root = tmp_path / "cfg"
    if sys.platform.startswith("win"):
        monkeypatch.setenv("APPDATA", str(cfg_root))
    else:
        monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_root))
    return cfg_root


_FAKE_TOOL_MARKER = "# FAKE_BUNDLED_TOOL\n"
_FAKE_TOOL_MARKER_PREFIX = b"# FAKE_BUNDLED_TOOL"


def _make_fake_tool(directory: Path, name: str, py_body: str, monkeypatch) -> Path:
    """Create a cross-platform runnable fake bundled tool.

    On POSIX, writes an executable `#!` script. On Windows, writes a marked Python script
    into `<name>.exe` and transparently dispatches `subprocess.Popen` calls targeting marked
    fake `.exe` files to `[sys.executable, <runner>.py, ...]` without affecting real binaries.
    """
    directory.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        exe = directory / binary_filename(name)
        exe.write_text(f"{_FAKE_TOOL_MARKER}{py_body}", encoding="utf-8", newline="\n")

        if not getattr(subprocess.Popen, "_yt_dlp_gui_bundled_wrapped", False):
            real_popen = subprocess.Popen

            def _popen_dispatch(args, *pargs, **kwargs):
                if isinstance(args, list) and args:
                    exe_path = Path(str(args[0]))
                    if exe_path.suffix.lower() == ".exe" and exe_path.is_file():
                        try:
                            raw = exe_path.read_bytes()
                        except OSError:
                            raw = b""
                        if raw.startswith(_FAKE_TOOL_MARKER_PREFIX):
                            runner_py = Path(f"{exe_path}.runner.py")
                            runner_py.write_bytes(raw)
                            args = [sys.executable, str(runner_py), *args[1:]]
                return real_popen(args, *pargs, **kwargs)

            _popen_dispatch._yt_dlp_gui_bundled_wrapped = True  # type: ignore[attr-defined]
            monkeypatch.setattr(subprocess, "Popen", _popen_dispatch)
        return exe

    exe = directory / name
    exe.write_text(f"#!{sys.executable}\n{py_body}", encoding="utf-8")
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    return exe


def test_frozen_discovers_bundled_meipass_binaries_without_path(
    tmp_path: Path, monkeypatch
) -> None:
    meipass = tmp_path / "_MEI12345"
    bin_dir = meipass / "bin"
    _make_fake_tool(bin_dir, "yt-dlp", "print('2026.11.27')\n", monkeypatch)
    _make_fake_tool(bin_dir, "ffmpeg", "print('ffmpeg version 7.1-static')\n", monkeypatch)
    _make_fake_tool(bin_dir, "ffprobe", "print('ffprobe version 7.1-static')\n", monkeypatch)

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    _set_user_config_env(tmp_path, monkeypatch)
    monkeypatch.setattr("shutil.which", lambda _name: None)

    assert is_frozen() is True
    assert bin_dir.resolve() in get_bundled_bin_dirs()

    yt_info = discover_yt_dlp()
    ff_info = discover_ffmpeg()
    fp_info = discover_ffprobe()

    assert yt_info.found is True
    assert yt_info.is_bundled is True
    assert yt_info.is_managed is False
    assert yt_info.in_path is False
    assert yt_info.version == "2026.11.27"
    assert yt_info.source_label == "Bundled"

    assert ff_info.found is True
    assert ff_info.is_bundled is True
    assert ff_info.version == "7.1-static"

    assert fp_info.found is True
    assert fp_info.is_bundled is True
    assert fp_info.version == "7.1-static"


def test_managed_updated_binary_takes_priority_over_bundled(
    tmp_path: Path, monkeypatch
) -> None:
    meipass = tmp_path / "_MEI999"
    bundled_bin = meipass / "bin"
    bundled_yt = _make_fake_tool(bundled_bin, "yt-dlp", "print('2026.01.01')\n", monkeypatch)

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    _set_user_config_env(tmp_path, monkeypatch)
    monkeypatch.setattr("shutil.which", lambda _name: None)

    # Initially discovers bundled copy
    before = discover_yt_dlp()
    assert before.is_bundled is True
    assert before.version == "2026.01.01"

    # Stage writable copy and simulate an updated version
    staged = stage_writable_yt_dlp(bundled_yt)
    assert staged.is_file()
    if sys.platform.startswith("win"):
        staged.write_text(f"{_FAKE_TOOL_MARKER}print('2026.12.01')\n", encoding="utf-8")
    else:
        staged.write_text(f"#!{sys.executable}\nprint('2026.12.01')\n", encoding="utf-8")
        staged.chmod(staged.stat().st_mode | stat.S_IEXEC)

    after = discover_yt_dlp()
    assert after.is_managed is True
    assert after.is_bundled is False
    assert after.version == "2026.12.01"
    assert after.source_label == "Managed (Updated)"


def test_update_worker_stages_and_rolls_back_on_failure(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    cfg_root = _set_user_config_env(tmp_path, monkeypatch)

    # 1. Failing update from bundled copy must roll back the newly staged managed binary (F-005)
    meipass_fail = tmp_path / "_MEI_FAIL"
    failing_yt = _make_fake_tool(
        meipass_fail / "bin",
        "yt-dlp",
        "import sys; print('Network unreachable'); sys.exit(1)\n",
        monkeypatch,
    )
    fail_results: list[tuple[bool, str]] = []
    worker_fail = UpdateYtDlpWorker(str(failing_yt), is_bundled=True)
    worker_fail.update_complete.connect(lambda ok, msg: fail_results.append((ok, msg)))
    worker_fail.start()
    qtbot.waitUntil(lambda: len(fail_results) == 1, timeout=5000)
    worker_fail.wait(2000)

    managed_bin = cfg_root / "yt-dlp-gui" / "bin" / binary_filename("yt-dlp")
    assert fail_results[0][0] is False
    assert not managed_bin.exists()

    # 2. Successful update keeps the staged managed binary
    meipass_ok = tmp_path / "_MEI_UPD"
    ok_yt = _make_fake_tool(
        meipass_ok / "bin",
        "yt-dlp",
        "import sys; print('Updated OK from', sys.argv[0], sys.argv[1:])\n",
        monkeypatch,
    )
    logs: list[str] = []
    results: list[tuple[bool, str]] = []
    worker = UpdateYtDlpWorker(str(ok_yt), is_bundled=True)
    worker.log_line.connect(logs.append)
    worker.update_complete.connect(lambda ok, msg: results.append((ok, msg)))
    worker.start()

    qtbot.waitUntil(lambda: len(results) == 1, timeout=5000)
    worker.wait(2000)

    assert results[0][0] is True
    assert any("Staged persistent yt-dlp binary" in line for line in logs)
    assert managed_bin.is_file()


def test_bundled_command_preview_stays_clean_while_execution_uses_bundled_paths(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    meipass = tmp_path / "_MEI_GUI"
    _make_fake_tool(meipass / "bin", "yt-dlp", "print('2026.11.27')\n", monkeypatch)
    _make_fake_tool(meipass / "bin", "ffmpeg", "print('ffmpeg version 7.1')\n", monkeypatch)

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    _set_user_config_env(tmp_path, monkeypatch)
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
    assert Path(exec_cmd[0]).resolve() == (meipass / "bin" / binary_filename("yt-dlp")).resolve()
    assert "--ffmpeg-location" in exec_cmd
    assert (
        Path(exec_cmd[exec_cmd.index("--ffmpeg-location") + 1]).resolve()
        == (meipass / "bin" / binary_filename("ffmpeg")).resolve()
    )


def test_app_self_test_require_bundled_writes_json_report_without_touching_user_config(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    meipass = tmp_path / "_MEI_SELFTEST"
    _make_fake_tool(meipass / "bin", "yt-dlp", "print('2026.11.27')\n", monkeypatch)
    _make_fake_tool(meipass / "bin", "ffmpeg", "print('ffmpeg version 7.1')\n", monkeypatch)
    _make_fake_tool(meipass / "bin", "ffprobe", "print('ffprobe version 7.1')\n", monkeypatch)

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    cfg_root = _set_user_config_env(tmp_path, monkeypatch)
    monkeypatch.setattr("shutil.which", lambda _name: None)

    # Even if a managed yt-dlp already exists on the host, --require-bundled tests bundled copy (F-007)
    managed_dir = cfg_root / "yt-dlp-gui" / "bin"
    _make_fake_tool(managed_dir, "yt-dlp", "print('2026.12.99')\n", monkeypatch)

    report_path = tmp_path / "nested" / "self_test.json"
    code = app_main(
        ["yt-dlp-gui", "--self-test", "--require-bundled", "--self-test-out", str(report_path)]
    )
    assert code == 0
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["ok"] is True
    assert report["frozen"] is True
    assert report["yt_dlp"]["is_bundled"] is True
    assert report["ffmpeg"]["is_bundled"] is True
    assert report["ffprobe"]["is_bundled"] is True
    # Real user settings.json must not have been created by --self-test (F-007)
    assert not (cfg_root / "yt-dlp-gui" / "settings.json").exists()

    # Missing --self-test-out argument returns exit code 2 (F-023)
    assert app_main(["yt-dlp-gui", "--self-test", "--self-test-out"]) == 2


def test_about_dialog_displays_bundled_licenses_and_manifest(
    qtbot, tmp_path: Path, monkeypatch
) -> None:
    from yt_dlp_gui.ui.widgets.about_dialog import AboutDialog

    meipass = tmp_path / "_MEI_ABOUT"
    (meipass / "bin").mkdir(parents=True)
    (meipass / "licenses").mkdir(parents=True)
    (meipass / "THIRD_PARTY_NOTICES.txt").write_text("Bundled Notices Text", encoding="utf-8")
    (meipass / "LICENSE").write_text("MIT License Text", encoding="utf-8")
    (meipass / "licenses" / "GPL-3.0.txt").write_text("GNU GPL-3.0 Text", encoding="utf-8")
    (meipass / "licenses" / "LGPL-3.0.txt").write_text("GNU LGPL-3.0 Text", encoding="utf-8")
    (meipass / "bin" / "BUNDLE_MANIFEST.json").write_text(
        json.dumps({"target": "win64", "binaries": {"yt-dlp.exe": "2026.11.27"}}),
        encoding="utf-8",
    )

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)

    dlg = AboutDialog()
    qtbot.addWidget(dlg)
    tab_titles = [dlg.tabs.tabText(i) for i in range(dlg.tabs.count())]
    assert tab_titles == [
        "Third-Party Notices",
        "MIT License (App)",
        "GNU GPL-3.0 (FFmpeg)",
        "GNU LGPL-3.0 (PySide6)",
        "Bundle Manifest",
    ]


def test_app_cli_help_and_version_exit_cleanly(capsys) -> None:
    assert app_main(["yt-dlp-gui", "--help"]) == 0
    help_out = capsys.readouterr().out
    assert "--self-test" in help_out

    assert app_main(["yt-dlp-gui", "--version"]) == 0
    ver_out = capsys.readouterr().out
    assert "yt-dlp GUI" in ver_out
