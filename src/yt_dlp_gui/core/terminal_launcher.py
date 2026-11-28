"""Cross-platform external terminal detection and auto-close command wrapping."""

from __future__ import annotations

import base64
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from yt_dlp_gui.core.bundled import clean_subprocess_env

LINUX_TERMINAL_ORDER = (
    "gnome-terminal",
    "xfce4-terminal",
    "mate-terminal",
    "konsole",
    "kitty",
    "alacritty",
    "x-terminal-emulator",
)

_CMD_META_CHARS = set(' \t"&|<>^()!;=,%')


class TerminalLaunchError(RuntimeError):
    """Raised when no supported external terminal emulator can be found or launched."""


@dataclass
class TerminalCommandSpec:
    """Prepared argv and optional temp script file to clean up after completion."""

    argv: list[str]
    terminal_name: str
    temp_script_path: Path | None = None


def _validate_cmd_args(cmd_args: list[str]) -> None:
    """Reject empty command lists or control characters unsafe for terminal wrappers."""
    if not cmd_args:
        raise TerminalLaunchError("Cannot launch an empty command in an external terminal.")
    for arg in cmd_args:
        if any(ch in arg for ch in ("\r", "\n", "\x00")):
            raise TerminalLaunchError(
                "Command argument contains unsafe control characters (CR/LF/NUL)."
            )


def build_linux_bash_wrapper(cmd_args: list[str]) -> str:
    """Build the auto-close bash wrapper script specified for Linux external terminals."""
    _validate_cmd_args(cmd_args)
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
    which_fn: Callable[[str], str | None] | None = None,
) -> tuple[str, str] | None:
    """Detect the first installed Linux terminal emulator from the supported list.

    Returns (terminal_name, resolved_binary_path) or None.
    """
    resolver = which_fn or shutil.which
    for name in LINUX_TERMINAL_ORDER:
        resolved = resolver(name)
        if resolved:
            return name, resolved
    return None


def build_linux_terminal_argv(
    terminal_name: str,
    cmd_args: list[str],
    terminal_path: str | None = None,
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
        return [exe, "--nofork", "-e", "bash", "-c", script]
    if terminal_name == "kitty":
        return [exe, "--", "bash", "-c", script]
    if terminal_name == "alacritty":
        return [exe, "-e", "bash", "-c", script]
    # Default / x-terminal-emulator
    return [exe, "-e", "bash", "-c", script]


def quote_windows_cmd_arg(arg: str) -> str:
    """Quote a single argument for safe placement in a Windows `.cmd` batch file.

    Quotes any argument containing spaces or cmd.exe metacharacters, doubles `%`
    to `%%`, and safely doubles backslashes before quotes or the end of the string.
    Rejects embedded double quotes that could break out of cmd.exe quoting.
    """
    if '"' in arg:
        raise TerminalLaunchError(
            "Embedded double quotes cannot be safely encoded in a .cmd wrapper."
        )
    escaped = arg.replace("%", "%%")
    needs_quotes = not arg or any(ch in _CMD_META_CHARS for ch in arg)
    if not needs_quotes:
        return escaped
    # Double trailing backslashes so Windows CommandLineToArgvW does not escape the closing quote.
    trailing_bs = len(escaped) - len(escaped.rstrip("\\"))
    if trailing_bs:
        escaped += "\\" * trailing_bs
    return f'"{escaped}"'


def build_windows_powershell_script(cmd_args: list[str]) -> str:
    """Build a Windows PowerShell wrapper passing argv via Base64 JSON + ProcessStartInfo.

    Invokes the target directly via .NET `ProcessStartInfo` (`UseShellExecute = $false`)
    with Windows CRT argument quoting so PowerShell 5.1 never mangles `--` or embedded
    double quotes and launch failures always return a non-zero exit code.
    """
    _validate_cmd_args(cmd_args)
    payload_b64 = base64.b64encode(json.dumps(cmd_args).encode("utf-8")).decode("ascii")
    return (
        "$ErrorActionPreference = 'Stop'\r\n"
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\r\n"
        f"$argvJson = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{payload_b64}'))\r\n"
        "$argv = @(ConvertFrom-Json -InputObject $argvJson)\r\n"
        "$exe = [string]$argv[0]\r\n"
        "$rest = if ($argv.Length -gt 1) { @($argv[1..($argv.Length - 1)]) } else { @() }\r\n"
        "function Quote-WinArg([string]$s) {\r\n"
        '    if ($s.Length -eq 0) { return \'""\' }\r\n'
        "    if ($s -notmatch '[\\s\"]') { return $s }\r\n"
        "    $sb = New-Object System.Text.StringBuilder\r\n"
        "    [void]$sb.Append('\"')\r\n"
        "    $bs = 0\r\n"
        "    for ($i = 0; $i -lt $s.Length; $i++) {\r\n"
        "        $ch = $s[$i]\r\n"
        "        if ($ch -eq '\\') {\r\n"
        "            $bs++\r\n"
        "        } elseif ($ch -eq '\"') {\r\n"
        "            [void]$sb.Append(('\\' * ($bs * 2 + 1)))\r\n"
        "            [void]$sb.Append('\"')\r\n"
        "            $bs = 0\r\n"
        "        } else {\r\n"
        "            if ($bs -gt 0) { [void]$sb.Append(('\\' * $bs)); $bs = 0 }\r\n"
        "            [void]$sb.Append($ch)\r\n"
        "        }\r\n"
        "    }\r\n"
        "    if ($bs -gt 0) { [void]$sb.Append(('\\' * ($bs * 2))) }\r\n"
        "    [void]$sb.Append('\"')\r\n"
        "    return $sb.ToString()\r\n"
        "}\r\n"
        "$exitCode = 1\r\n"
        "try {\r\n"
        "    $psi = New-Object System.Diagnostics.ProcessStartInfo\r\n"
        "    $psi.FileName = $exe\r\n"
        "    $psi.UseShellExecute = $false\r\n"
        "    if ($rest.Length -gt 0) {\r\n"
        "        $psi.Arguments = (@($rest | ForEach-Object { Quote-WinArg ([string]$_) })) -join ' '\r\n"
        "    }\r\n"
        "    $proc = [System.Diagnostics.Process]::Start($psi)\r\n"
        "    if ($null -eq $proc) { throw 'Process failed to start.' }\r\n"
        "    $proc.WaitForExit()\r\n"
        "    $exitCode = [int]$proc.ExitCode\r\n"
        "} catch {\r\n"
        '    Write-Host "Failed to launch \'$exe\': $($_.Exception.Message)"\r\n'
        "    $exitCode = 1\r\n"
        "}\r\n"
        "if ($exitCode -eq 0) {\r\n"
        '    Write-Host "Download complete. Closing window..."\r\n'
        "    Start-Sleep -Seconds 1\r\n"
        "    exit 0\r\n"
        "} else {\r\n"
        '    Write-Host "Download failed with exit code $exitCode."\r\n'
        '    Read-Host "Press Enter to close" | Out-Null\r\n'
        "    exit $exitCode\r\n"
        "}\r\n"
    )


def build_windows_batch_script(cmd_args: list[str]) -> str:
    """Build a Windows .cmd fallback wrapper with strict metacharacter quoting and auto-close."""
    _validate_cmd_args(cmd_args)
    cmdline = " ".join(quote_windows_cmd_arg(a) for a in cmd_args)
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


def _write_temp_script(content: str, suffix: str) -> Path:
    fd, temp_name = tempfile.mkstemp(prefix="yt_dlp_gui_", suffix=suffix)
    os.close(fd)
    temp_path = Path(temp_name)
    try:
        temp_path.write_text(content, encoding="utf-8", newline="")
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    return temp_path


def prepare_external_terminal_command(
    cmd_args: list[str],
    *,
    platform_name: str | None = None,
    which_fn: Callable[[str], str | None] | None = None,
) -> TerminalCommandSpec:
    """Prepare the OS-appropriate external terminal invocation for `cmd_args`.

    On Windows 11, prefers a waitable `powershell.exe` console (which Windows 11 hosts
    in Windows Terminal when configured as default while keeping `Popen.wait()` accurate
    and preventing `cmd.exe` shell metacharacter injection), falling back to `cmd.exe`.
    """
    _validate_cmd_args(cmd_args)
    plat = platform_name or sys.platform
    resolver = which_fn or shutil.which

    if plat.startswith("win"):
        ps_name = ""
        ps_path: str | None = None
        for candidate_name in ("pwsh.exe", "powershell.exe", "powershell"):
            resolved = resolver(candidate_name)
            if resolved:
                ps_name = candidate_name
                ps_path = resolved
                break
        if ps_path:
            script_content = build_windows_powershell_script(cmd_args)
            temp_path = _write_temp_script(script_content, ".ps1")
            return TerminalCommandSpec(
                argv=[
                    ps_path,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(temp_path),
                ],
                terminal_name=ps_name,
                temp_script_path=temp_path,
            )

        script_content = build_windows_batch_script(cmd_args)
        temp_path = _write_temp_script(script_content, ".cmd")
        cmd_exe = resolver("cmd.exe") or os.environ.get("COMSPEC", "cmd.exe")
        return TerminalCommandSpec(
            argv=[cmd_exe, "/c", str(temp_path)],
            terminal_name="cmd.exe",
            temp_script_path=temp_path,
        )

    detected = detect_linux_terminal(which_fn=resolver)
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
    cwd: str | None = None,
) -> tuple[subprocess.Popen, TerminalCommandSpec]:
    """Launch `cmd_args` in an external OS terminal window and return `(Popen, spec)`."""
    spec = prepare_external_terminal_command(cmd_args)
    popen_kwargs: dict = {}
    if cwd:
        popen_kwargs["cwd"] = cwd
    clean_env = clean_subprocess_env()
    if clean_env is not None:
        popen_kwargs["env"] = clean_env
    if sys.platform.startswith("win"):
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    else:
        popen_kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(spec.argv, **popen_kwargs)
    except Exception:
        cleanup_temp_script(spec)
        raise
    return proc, spec


def cleanup_temp_script(spec: TerminalCommandSpec | None) -> None:
    """Remove any temporary wrapper script created for external terminal execution."""
    if spec and spec.temp_script_path:
        try:
            spec.temp_script_path.unlink(missing_ok=True)
        except OSError:
            pass
