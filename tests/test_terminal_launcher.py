"""Unit tests for cross-platform external terminal detection and wrapping."""

from __future__ import annotations

import pytest

from yt_dlp_gui.core.terminal_launcher import (
    TerminalLaunchError,
    build_linux_bash_wrapper,
    build_linux_terminal_argv,
    build_windows_batch_script,
    cleanup_temp_script,
    detect_linux_terminal,
    prepare_external_terminal_command,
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
    ("terminal", "expected_prefix"),
    [
        ("gnome-terminal", ["gnome-terminal", "--wait", "--", "bash", "-c"]),
        ("xfce4-terminal", ["xfce4-terminal", "--disable-server", "-e"]),
        ("mate-terminal", ["mate-terminal", "--disable-factory", "-e"]),
        ("konsole", ["konsole", "-e", "bash", "-c"]),
        ("kitty", ["kitty", "--", "bash", "-c"]),
        ("alacritty", ["alacritty", "-e", "bash", "-c"]),
        ("x-terminal-emulator", ["x-terminal-emulator", "-e", "bash", "-c"]),
    ],
)
def test_linux_terminal_argv_formats(terminal: str, expected_prefix: list[str]) -> None:
    argv = build_linux_terminal_argv(terminal, ["yt-dlp", "https://example.com"])
    assert argv[: len(expected_prefix)] == expected_prefix


def test_linux_no_terminal_raises() -> None:
    with pytest.raises(TerminalLaunchError):
        prepare_external_terminal_command(
            ["yt-dlp", "https://example.com"],
            platform_name="linux",
            which_fn=lambda _name: None,
        )


def test_windows_batch_script_escapes_percent_templates() -> None:
    script = build_windows_batch_script(
        ["yt-dlp.exe", "-o", "%(uploader)s - %(title).80s.%(ext)s", "https://example.com"]
    )
    assert "%%(uploader)s - %%(title).80s.%%(ext)s" in script
    assert "if %EXIT_CODE% EQU 0" in script
    assert "pause" in script


def test_windows_prepare_prefers_wt_and_cleans_up_temp_script() -> None:
    def fake_which(name: str):
        if name == "wt.exe":
            return r"C:\Windows\wt.exe"
        return None

    spec = prepare_external_terminal_command(
        ["yt-dlp", "https://example.com"],
        platform_name="win32",
        which_fn=fake_which,
    )
    try:
        assert spec.terminal_name == "wt.exe"
        assert spec.argv[:4] == [r"C:\Windows\wt.exe", "--", "cmd.exe", "/c"]
        assert spec.temp_script_path is not None
        assert spec.temp_script_path.is_file()
    finally:
        cleanup_temp_script(spec)
    assert spec.temp_script_path is not None and not spec.temp_script_path.exists()
