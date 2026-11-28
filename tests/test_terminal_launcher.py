"""Unit tests for cross-platform external terminal detection and wrapping."""

from __future__ import annotations

import base64
import json
import re
import sys

import pytest

from yt_dlp_gui.core.terminal_launcher import (
    TerminalLaunchError,
    build_linux_bash_wrapper,
    build_linux_terminal_argv,
    build_windows_batch_script,
    build_windows_powershell_script,
    cleanup_temp_script,
    detect_linux_terminal,
    launch_in_external_terminal,
    prepare_external_terminal_command,
    quote_windows_cmd_arg,
)


def test_linux_bash_wrapper_contains_auto_close_logic() -> None:
    script = build_linux_bash_wrapper(["yt-dlp", "-o", "%(title)s.%(ext)s", "https://example.com"])
    assert "yt-dlp -o '%(title)s.%(ext)s' https://example.com" in script
    assert "EXIT_CODE=$?" in script
    assert "if [ $EXIT_CODE -eq 0 ]; then" in script
    assert "sleep 1" in script
    assert "exit 0" in script
    assert 'read -rp "Press Enter to close..."' in script
    assert "exit $EXIT_CODE" in script


def test_detect_linux_terminal_priority() -> None:
    def fake_which(name: str):
        return f"/usr/bin/{name}" if name in ("konsole", "x-terminal-emulator") else None

    detected = detect_linux_terminal(which_fn=fake_which)
    assert detected == ("konsole", "/usr/bin/konsole")


@pytest.mark.parametrize(
    ("terminal", "expected_prefix", "expected_len"),
    [
        ("gnome-terminal", ["gnome-terminal", "--wait", "--", "bash", "-c"], 6),
        ("xfce4-terminal", ["xfce4-terminal", "--disable-server", "-e"], 4),
        ("mate-terminal", ["mate-terminal", "--disable-factory", "-e"], 4),
        ("konsole", ["konsole", "--nofork", "-e", "bash", "-c"], 6),
        ("kitty", ["kitty", "--", "bash", "-c"], 5),
        ("alacritty", ["alacritty", "-e", "bash", "-c"], 5),
        ("x-terminal-emulator", ["x-terminal-emulator", "-e", "bash", "-c"], 5),
    ],
)
def test_linux_terminal_argv_formats(
    terminal: str, expected_prefix: list[str], expected_len: int
) -> None:
    argv = build_linux_terminal_argv(terminal, ["yt-dlp", "https://example.com"])
    assert len(argv) == expected_len
    assert argv[: len(expected_prefix)] == expected_prefix
    assert "yt-dlp https://example.com" in argv[-1]
    assert "EXIT_CODE=$?" in argv[-1]


def test_linux_no_terminal_raises() -> None:
    with pytest.raises(TerminalLaunchError):
        prepare_external_terminal_command(
            ["yt-dlp", "https://example.com"],
            platform_name="linux",
            which_fn=lambda _name: None,
        )


def test_windows_batch_script_quotes_metacharacters_and_percent_templates() -> None:
    args = [
        "yt-dlp.exe",
        "-f",
        "bv*[height<=720][ext=mp4]+ba[ext=m4a]",
        "-o",
        "%(uploader)s - %(title).80s.%(ext)s",
        "-P",
        r"C:\Downloads\\",
        "https://www.youtube.com/watch?v=abc&list=PL123&t=10",
    ]
    script = build_windows_batch_script(args)
    assert '"bv*[height<=720][ext=mp4]+ba[ext=m4a]"' in script
    assert '"%%(uploader)s - %%(title).80s.%%(ext)s"' in script
    assert '"https://www.youtube.com/watch?v=abc&list=PL123&t=10"' in script
    assert "if %EXIT_CODE% EQU 0" in script
    assert "pause" in script

    with pytest.raises(TerminalLaunchError):
        quote_windows_cmd_arg('foo"&calc.exe')


def test_windows_powershell_script_roundtrips_hostile_args_via_base64_json() -> None:
    hostile_args = [
        "yt-dlp.exe",
        "-f",
        "bv*[height<=720]+ba",
        "--user-agent",
        'Weird "Quoted" & | < > $env:PATH %TEMP%',
        "https://www.youtube.com/watch?v=abc&list=PL123&calc.exe",
    ]
    script = build_windows_powershell_script(hostile_args)
    match = re.search(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)", script)
    assert match is not None
    decoded = json.loads(base64.b64decode(match.group(1)).decode("utf-8"))
    assert decoded == hostile_args
    assert "ProcessStartInfo" in script
    assert "$psi.UseShellExecute = $false" in script
    assert "catch {" in script
    assert "$exitCode = 1" in script


def test_rejects_control_characters_in_cmd_args() -> None:
    with pytest.raises(TerminalLaunchError):
        build_windows_powershell_script(["yt-dlp", "https://example.com\r\ncalc.exe"])
    with pytest.raises(TerminalLaunchError):
        build_linux_bash_wrapper(["yt-dlp", "https://example.com\nrm -rf /"])


def test_windows_prepare_prefers_powershell_uses_clean_crlf_and_cleans_up() -> None:
    def fake_which(name: str):
        if name == "powershell.exe":
            return r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
        return None

    spec = prepare_external_terminal_command(
        ["yt-dlp", "-f", "bv*[height<=720]+ba", "https://example.com?a=1&b=2"],
        platform_name="win32",
        which_fn=fake_which,
    )
    try:
        assert spec.terminal_name == "powershell.exe"
        assert spec.argv[:5] == [
            r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
        ]
        assert spec.temp_script_path is not None
        assert spec.temp_script_path.is_file()
        raw_bytes = spec.temp_script_path.read_bytes()
        assert b"\r\r\n" not in raw_bytes
        assert b"\r\n" in raw_bytes
    finally:
        cleanup_temp_script(spec)
    assert spec.temp_script_path is not None and not spec.temp_script_path.exists()


def test_windows_prepare_cmd_fallback_and_cleanup() -> None:
    spec = prepare_external_terminal_command(
        ["yt-dlp", "https://example.com?a=1&b=2"],
        platform_name="win32",
        which_fn=lambda _name: None,
    )
    try:
        assert spec.terminal_name == "cmd.exe"
        assert spec.argv[1] == "/c"
        assert spec.temp_script_path is not None and spec.temp_script_path.suffix == ".cmd"
        raw_bytes = spec.temp_script_path.read_bytes()
        assert b"\r\r\n" not in raw_bytes
    finally:
        cleanup_temp_script(spec)
    assert spec.temp_script_path is not None and not spec.temp_script_path.exists()


def test_launch_in_external_terminal_uses_start_new_session_on_posix(monkeypatch) -> None:
    if sys.platform.startswith("win"):
        pytest.skip("POSIX-only start_new_session check")

    captured: dict = {}

    class DummyProc:
        pass

    def fake_popen(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        return DummyProc()

    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/konsole" if name == "konsole" else None)
    monkeypatch.setattr("subprocess.Popen", fake_popen)

    _proc, spec = launch_in_external_terminal(["yt-dlp", "https://example.com"], cwd="/tmp")
    assert spec.terminal_name == "konsole"
    assert captured["kwargs"].get("start_new_session") is True
    assert captured["kwargs"].get("cwd") == "/tmp"
