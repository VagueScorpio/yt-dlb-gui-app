"""Cross-platform external terminal detection and auto-close command wrapping."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

LINUX_TERMINAL_ORDER = (
    "gnome-terminal",
    "xfce4-terminal",
    "mate-terminal",
    "konsole",
    "kitty",
    "alacritty",
    "x-terminal-emulator",
)


class TerminalLaunchError(RuntimeError):
    """Raised when no supported external terminal emulator can be found or launched."""


@dataclass
class TerminalCommandSpec:
    """Prepared argv and optional temp script file to clean up after completion."""

    argv: list[str]
    terminal_name: str
    temp_script_path: Optional[Path] = None


def build_linux_bash_wrapper(cmd_args: list[str]) -> str:
    """Build the auto-close bash wrapper script specified for Linux external terminals."""
    joined_cmd = shlex.join(cmd_args)
    return (
        f"{joined_cmd}\n"
        "EXIT_CODE=$?\n"
        "if [ $EXIT_CODE -eq 0 ]; then\n"
        '    echo "Download complete. Closing window..."\n'
        "    sleep 1\n"
        "    exit 0\n"
        "else\n"
        '    echo "Download failed with exit code $EXIT_CODE."\n'
        '    read -rp "Press Enter to close..."\n'
        "    exit $EXIT_CODE\n"
        "fi"
    )


def detect_linux_terminal(
    which_fn: Callable[[str], Optional[str]] = shutil.which,
) -> Optional[tuple[str, str]]:
    """Detect the first installed Linux terminal emulator from the supported list.

    Returns (terminal_name, resolved_binary_path) or None.
    """
    for name in LINUX_TERMINAL_ORDER:
        resolved = which_fn(name)
        if resolved:
            return name, resolved
    return None


def build_linux_terminal_argv(
    terminal_name: str,
    cmd_args: list[str],
    terminal_path: Optional[str] = None,
) -> list[str]:
    """Construct the exact invocation argv for a given Linux terminal emulator."""
    exe = terminal_path or terminal_name
    script = build_linux_bash_wrapper(cmd_args)

    if terminal_name == "gnome-terminal":
        return [exe, "--wait", "--", "bash", "-c", script]
    if terminal_name == "xfce4-terminal":
        return [exe, "--disable-server", "-e", f"bash -c {shlex.quote(script)}"]
    if terminal_name == "mate-terminal":
        return [exe, "--disable-factory", "-e", f"bash -c {shlex.quote(script)}"]
    if terminal_name == "konsole":
        return [exe, "-e", "bash", "-c", script]
    if terminal_name == "kitty":
        return [exe, "--", "bash", "-c", script]
    if terminal_name == "alacritty":
        return [exe, "-e", "bash", "-c", script]
    # Default / x-terminal-emulator
    return [exe, "-e", "bash", "-c", script]


def build_windows_batch_script(cmd_args: list[str]) -> str:
    """Build a Windows .cmd wrapper that preserves `%` templates and auto-closes on exit 0."""
    # In .cmd batch files, literal `%` (such as %(title)s.%(ext)s) must be doubled to `%%`.
    cmdline = subprocess.list2cmdline(cmd_args).replace("%", "%%")
    return (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        f"{cmdline}\r\n"
        "set EXIT_CODE=%ERRORLEVEL%\r\n"
        "if %EXIT_CODE% EQU 0 (\r\n"
        "    echo Download complete. Closing window...\r\n"
        "    timeout /t 1 /nobreak >nul\r\n"
        "    exit /b 0\r\n"
        ") else (\r\n"
        "    echo Download failed with exit code %EXIT_CODE%.\r\n"
        "    pause\r\n"
        "    exit /b %EXIT_CODE%\r\n"
        ")\r\n"
    )


def prepare_external_terminal_command(
    cmd_args: list[str],
    *,
    platform_name: Optional[str] = None,
    which_fn: Callable[[str], Optional[str]] = shutil.which,
) -> TerminalCommandSpec:
    """Prepare the OS-appropriate external terminal invocation for `cmd_args`."""
    plat = platform_name or sys.platform

    if plat.startswith("win"):
        script_content = build_windows_batch_script(cmd_args)
        fd, temp_name = tempfile.mkstemp(prefix="yt_dlp_gui_", suffix=".cmd")
        os.close(fd)
        temp_path = Path(temp_name)
        temp_path.write_text(script_content, encoding="utf-8")

        wt_path = which_fn("wt.exe") or which_fn("wt")
        if wt_path:
            return TerminalCommandSpec(
                argv=[wt_path, "--", "cmd.exe", "/c", str(temp_path)],
                terminal_name="wt.exe",
                temp_script_path=temp_path,
            )
        cmd_exe = which_fn("cmd.exe") or os.environ.get("COMSPEC", "cmd.exe")
        return TerminalCommandSpec(
            argv=[cmd_exe, "/c", str(temp_path)],
            terminal_name="cmd.exe",
            temp_script_path=temp_path,
        )

    detected = detect_linux_terminal(which_fn=which_fn)
    if detected is None:
        supported = ", ".join(LINUX_TERMINAL_ORDER)
        raise TerminalLaunchError(
            f"No supported Linux terminal emulator found. Checked: {supported}"
        )
    term_name, term_path = detected
    argv = build_linux_terminal_argv(term_name, cmd_args, terminal_path=term_path)
    return TerminalCommandSpec(argv=argv, terminal_name=term_name)


def launch_in_external_terminal(
    cmd_args: list[str],
    *,
    cwd: Optional[str] = None,
) -> tuple[subprocess.Popen, TerminalCommandSpec]:
    """Launch `cmd_args` in an external OS terminal window and return `(Popen, spec)`."""
    spec = prepare_external_terminal_command(cmd_args)
    popen_kwargs: dict = {}
    if cwd:
        popen_kwargs["cwd"] = cwd
    if sys.platform.startswith("win") and spec.terminal_name == "cmd.exe":
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    proc = subprocess.Popen(spec.argv, **popen_kwargs)
    return proc, spec


def cleanup_temp_script(spec: Optional[TerminalCommandSpec]) -> None:
    """Remove any temporary wrapper script created for external terminal execution."""
    if spec and spec.temp_script_path:
        try:
            spec.temp_script_path.unlink(missing_ok=True)
        except OSError:
            pass
