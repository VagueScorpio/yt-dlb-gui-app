"""Cross-platform discovery and health checks for yt-dlp and ffmpeg."""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

from yt_dlp_gui.core.models import DependencyInfo

_FFMPEG_VERSION_RE = re.compile(r"ffmpeg version\s+([^\s]+)", re.IGNORECASE)


def _subprocess_creationflags() -> int:
    if sys.platform.startswith("win"):
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def _is_executable_file(path: Path, platform_name: str | None = None) -> bool:
    if not path.is_file():
        return False
    return (platform_name or sys.platform).startswith("win") or os.access(path, os.X_OK)


def _iter_winget_matches(winget_pkgs: Path, exe: str, max_depth: int = 4) -> Iterator[Path]:
    """Depth-bounded search inside WinGet Packages to avoid scanning deep unrelated trees."""
    if not winget_pkgs.is_dir():
        return
    try:
        entries = list(winget_pkgs.iterdir())
    except OSError:
        return

    stem = Path(exe).stem.lower()
    # Prioritize folders whose name references the binary (e.g. Gyan.FFmpeg, yt-dlp.yt-dlp)
    entries.sort(key=lambda p: (stem not in p.name.lower(), p.name.lower()))

    for pkg_dir in entries:
        if not pkg_dir.is_dir():
            continue
        stack: list[tuple[Path, int]] = [(pkg_dir, 1)]
        while stack:
            current, depth = stack.pop()
            try:
                children = list(current.iterdir())
            except OSError:
                continue
            for child in children:
                if child.is_file() and child.name.lower() == exe.lower():
                    yield child
                    return
                if child.is_dir() and depth < max_depth:
                    stack.append((child, depth + 1))


def _candidate_search_paths(
    binary_name: str, platform_name: str | None = None
) -> Iterator[Path]:
    """Lazily yield common installation paths beyond system PATH for yt-dlp / ffmpeg."""
    plat = platform_name or sys.platform
    home = Path.home()

    if plat.startswith("win"):
        exe = f"{binary_name}.exe"
        local_appdata = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        program_data = Path(os.environ.get("ProgramData", r"C:\ProgramData"))
        userprofile = Path(os.environ.get("USERPROFILE", str(home)))

        yield from (
            local_appdata / "Microsoft" / "WinGet" / "Links" / exe,
            userprofile / "scoop" / "shims" / exe,
            program_data / "chocolatey" / "bin" / exe,
            local_appdata / "Programs" / binary_name / exe,
            program_files / binary_name / exe,
            program_files / binary_name / "bin" / exe,
            Path(r"C:\ffmpeg\bin") / exe,
        )

        # Only scan WinGet Packages if all fixed paths missed
        yield from _iter_winget_matches(
            local_appdata / "Microsoft" / "WinGet" / "Packages", exe
        )
        return

    # Linux / macOS
    yield from (
        Path("/usr/local/bin") / binary_name,
        home / ".local" / "bin" / binary_name,
        Path("/usr/bin") / binary_name,
        Path("/snap/bin") / binary_name,
        Path("/opt/homebrew/bin") / binary_name,
        home / "bin" / binary_name,
    )


def validate_override_path(
    override_path: str, platform_name: str | None = None
) -> str | None:
    """Resolve an explicit binary override path, returning the resolved path or None if invalid."""
    cleaned = override_path.strip()
    if not cleaned:
        return None
    candidate = Path(os.path.expandvars(cleaned)).expanduser()
    if _is_executable_file(candidate, platform_name=platform_name):
        return str(candidate)
    which_override = shutil.which(cleaned)
    if which_override and _is_executable_file(Path(which_override), platform_name=platform_name):
        return which_override
    return None


def find_executable(
    binary_name: str,
    override_path: str | None = None,
    platform_name: str | None = None,
) -> tuple[str | None, bool]:
    """Locate a binary using explicit override, PATH, and common fallback locations.

    Returns (resolved_path_or_none, is_override).
    """
    path, is_override, _in_path = _find_executable_detailed(
        binary_name, override_path=override_path, platform_name=platform_name
    )
    return path, is_override


def _find_executable_detailed(
    binary_name: str,
    override_path: str | None = None,
    platform_name: str | None = None,
) -> tuple[str | None, bool, bool]:
    """Return (resolved_path_or_none, is_override, in_path)."""
    if override_path and override_path.strip():
        resolved = validate_override_path(override_path, platform_name=platform_name)
        if resolved:
            return resolved, True, False

    in_path = shutil.which(binary_name)
    if in_path:
        return in_path, False, True

    for candidate in _candidate_search_paths(binary_name, platform_name=platform_name):
        if _is_executable_file(candidate, platform_name=platform_name):
            return str(candidate), False, False

    return None, False, False


def _kill_probe_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if sys.platform.startswith("win"):
            proc.kill()
        else:
            own_pgid = os.getpgid(0)
            try:
                pgid = os.getpgid(proc.pid)
                if pgid != own_pgid:
                    os.killpg(pgid, signal.SIGKILL)
                else:
                    proc.kill()
            except (OSError, ProcessLookupError):
                proc.kill()
    except OSError:
        pass


def _query_first_output_line(
    executable: str,
    flag: str,
    timeout: float,
    *,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Run `[executable, flag]` with cooperative cancellation and return the first stdout line."""
    if cancel_event is not None and cancel_event.is_set():
        return None

    popen_kwargs: dict = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if sys.platform.startswith("win"):
        popen_kwargs["creationflags"] = _subprocess_creationflags()
    else:
        popen_kwargs["start_new_session"] = True

    proc: subprocess.Popen | None = None
    try:
        proc = subprocess.Popen([executable, flag], **popen_kwargs)
        if cancel_event is None:
            stdout, _stderr = proc.communicate(timeout=timeout)
        else:
            deadline = time.monotonic() + timeout
            stdout = ""
            while True:
                if cancel_event.is_set() or (remaining := deadline - time.monotonic()) <= 0:
                    _kill_probe_process(proc)
                    try:
                        proc.communicate(timeout=1.0)
                    except (OSError, subprocess.SubprocessError):
                        pass
                    return None
                try:
                    stdout, _stderr = proc.communicate(timeout=min(0.15, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue

        if proc.returncode == 0 and stdout:
            lines = stdout.strip().splitlines()
            return lines[0] if lines else None
    except (OSError, subprocess.SubprocessError):
        if proc is not None:
            _kill_probe_process(proc)
            try:
                proc.communicate(timeout=1.0)
            except (OSError, subprocess.SubprocessError):
                pass
    return None


def query_yt_dlp_version(
    executable: str,
    timeout: float = 8.0,
    *,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Run `yt-dlp --version` and return the version string."""
    return _query_first_output_line(executable, "--version", timeout, cancel_event=cancel_event)


def query_ffmpeg_version(
    executable: str,
    timeout: float = 8.0,
    *,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Run `ffmpeg -version` and extract the concise version token."""
    first_line = _query_first_output_line(
        executable, "-version", timeout, cancel_event=cancel_event
    )
    if not first_line:
        return None
    match = _FFMPEG_VERSION_RE.search(first_line)
    return match.group(1) if match else first_line[:40]


def _discover_dependency(
    name: str,
    version_fn: Callable[..., str | None],
    override_path: str | None = None,
    *,
    cancel_event: threading.Event | None = None,
) -> DependencyInfo:
    path, is_override, in_path = _find_executable_detailed(name, override_path=override_path)
    version = (
        version_fn(path, cancel_event=cancel_event)
        if path and not (cancel_event is not None and cancel_event.is_set())
        else None
    )
    return DependencyInfo(
        name=name,
        path=path,
        version=version,
        is_override=is_override,
        in_path=in_path,
    )


def discover_yt_dlp(
    override_path: str | None = None,
    *,
    cancel_event: threading.Event | None = None,
) -> DependencyInfo:
    """Discover yt-dlp binary and its version."""
    return _discover_dependency(
        "yt-dlp", query_yt_dlp_version, override_path, cancel_event=cancel_event
    )


def discover_ffmpeg(
    override_path: str | None = None,
    *,
    cancel_event: threading.Event | None = None,
) -> DependencyInfo:
    """Discover ffmpeg binary and its version."""
    return _discover_dependency(
        "ffmpeg", query_ffmpeg_version, override_path, cancel_event=cancel_event
    )
