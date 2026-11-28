"""Cross-platform discovery and health checks for yt-dlp and ffmpeg."""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

from yt_dlp_gui.core.bundled import (
    binary_filename,
    clean_subprocess_env,
    get_bundled_bin_dirs,
    get_managed_bin_dir,
    is_frozen,
)
from yt_dlp_gui.core.models import DependencyInfo

DEFAULT_VERSION_TIMEOUT = 15.0


def _subprocess_creationflags() -> int:
    if sys.platform.startswith("win"):
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def _parse_version_tuple(version: str | None) -> tuple[int, ...]:
    """Parse dot-separated numeric version components (e.g. '2026.11.27' -> (2026, 11, 27))."""
    if not version:
        return ()
    parts: list[int] = []
    for token in re.split(r"[.\-_+]", version.strip()):
        match = re.match(r"^(\d+)", token)
        if not match:
            break
        parts.append(int(match.group(1)))
    return tuple(parts)


def _read_bundled_manifest_version(bundled_bin_dir: Path, exe_name: str) -> str | None:
    """Read cached tool version from BUNDLE_MANIFEST.json if present next to bundled tools."""
    manifest_path = bundled_bin_dir / "BUNDLE_MANIFEST.json"
    if not manifest_path.is_file():
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            binaries = data.get("binaries")
            if isinstance(binaries, dict):
                val = binaries.get(exe_name)
                if isinstance(val, str) and val.strip():
                    return val.strip()
    except (OSError, ValueError, TypeError):
        pass
    return None


def _is_executable_file(path: Path, platform_name: str | None = None) -> bool:
    plat = platform_name or sys.platform
    if not path.is_file():
        return False
    if plat.startswith("win"):
        return True
    return os.access(path, os.X_OK)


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

        for fixed in (
            local_appdata / "Microsoft" / "WinGet" / "Links" / exe,
            userprofile / "scoop" / "shims" / exe,
            program_data / "chocolatey" / "bin" / exe,
            local_appdata / "Programs" / binary_name / exe,
            program_files / binary_name / exe,
            program_files / binary_name / "bin" / exe,
            Path(r"C:\ffmpeg\bin") / exe,
        ):
            yield fixed

        # Only scan WinGet Packages if all fixed paths missed
        yield from _iter_winget_matches(
            local_appdata / "Microsoft" / "WinGet" / "Packages", exe
        )
        return

    # Linux / macOS
    for fixed in (
        Path("/usr/local/bin") / binary_name,
        home / ".local" / "bin" / binary_name,
        Path("/usr/bin") / binary_name,
        Path("/snap/bin") / binary_name,
        Path("/opt/homebrew/bin") / binary_name,
        home / "bin" / binary_name,
    ):
        yield fixed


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


def _find_bundled_candidate(
    binary_name: str, platform_name: str | None = None
) -> Path | None:
    exe_name = binary_filename(binary_name, platform_name=platform_name)
    for bundled_dir in get_bundled_bin_dirs():
        bundled_candidate = bundled_dir / exe_name
        if _is_executable_file(bundled_candidate, platform_name=platform_name):
            return bundled_candidate
    return None


def find_executable(
    binary_name: str,
    override_path: str | None = None,
    platform_name: str | None = None,
) -> tuple[str | None, bool]:
    """Locate a binary using explicit override, bundled/managed dirs, PATH, and fallbacks.

    Returns (resolved_path_or_none, is_override).
    """
    path, is_override, _in_path, _is_bundled, _is_managed = _find_executable_detailed(
        binary_name, override_path=override_path, platform_name=platform_name
    )
    return path, is_override


def _find_executable_detailed(
    binary_name: str,
    override_path: str | None = None,
    platform_name: str | None = None,
    *,
    prefer_bundled_only: bool = False,
) -> tuple[str | None, bool, bool, bool, bool]:
    """Return (resolved_path_or_none, is_override, in_path, is_bundled, is_managed)."""
    if override_path and override_path.strip():
        resolved = validate_override_path(override_path, platform_name=platform_name)
        if resolved:
            return resolved, True, False, False, False

    exe_name = binary_filename(binary_name, platform_name=platform_name)

    if prefer_bundled_only:
        bundled = _find_bundled_candidate(binary_name, platform_name=platform_name)
        if bundled is not None:
            return str(bundled), False, False, True, False
        return None, False, False, False, False

    # In frozen standalone builds, prefer a persistent self-updated binary over the bundled copy,
    # and prefer bundled tools over host PATH so the executable stays self-contained.
    if is_frozen():
        managed_candidate = get_managed_bin_dir(platform_name=platform_name) / exe_name
        if _is_executable_file(managed_candidate, platform_name=platform_name):
            return str(managed_candidate), False, False, False, True

        bundled = _find_bundled_candidate(binary_name, platform_name=platform_name)
        if bundled is not None:
            return str(bundled), False, False, True, False

    in_path = shutil.which(binary_name)
    if in_path:
        return in_path, False, True, False, False

    for candidate in _candidate_search_paths(binary_name, platform_name=platform_name):
        if _is_executable_file(candidate, platform_name=platform_name):
            return str(candidate), False, False, False, False

    return None, False, False, False, False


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


def _run_version_probe(
    argv: list[str],
    timeout: float = DEFAULT_VERSION_TIMEOUT,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Run a version command with cooperative cancellation and sanitized frozen env."""
    if cancel_event is not None and cancel_event.is_set():
        return None

    popen_kwargs: dict = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    clean_env = clean_subprocess_env()
    if clean_env is not None:
        popen_kwargs["env"] = clean_env
    if sys.platform.startswith("win"):
        popen_kwargs["creationflags"] = _subprocess_creationflags()
    else:
        popen_kwargs["start_new_session"] = True

    proc: subprocess.Popen | None = None
    try:
        proc = subprocess.Popen(argv, **popen_kwargs)
        if cancel_event is None:
            stdout, _stderr = proc.communicate(timeout=timeout)
            return stdout if proc.returncode == 0 and stdout else None

        deadline = time.monotonic() + timeout
        while True:
            if cancel_event.is_set():
                _kill_probe_process(proc)
                try:
                    proc.communicate(timeout=1.0)
                except (OSError, subprocess.SubprocessError):
                    pass
                return None
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                _kill_probe_process(proc)
                try:
                    proc.communicate(timeout=1.0)
                except (OSError, subprocess.SubprocessError):
                    pass
                return None
            try:
                stdout, _stderr = proc.communicate(timeout=min(0.15, remaining))
                return stdout if proc.returncode == 0 and stdout else None
            except subprocess.TimeoutExpired:
                continue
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
    timeout: float = DEFAULT_VERSION_TIMEOUT,
    *,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Run `yt-dlp --version` and return the version string."""
    stdout = _run_version_probe(
        [executable, "--version"], timeout=timeout, cancel_event=cancel_event
    )
    if stdout:
        lines = stdout.strip().splitlines()
        return lines[0] if lines else None
    return None


def query_ffmpeg_version(
    executable: str,
    timeout: float = DEFAULT_VERSION_TIMEOUT,
    *,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Run `ffmpeg -version` and extract the concise version token."""
    stdout = _run_version_probe(
        [executable, "-version"], timeout=timeout, cancel_event=cancel_event
    )
    if stdout:
        lines = stdout.strip().splitlines()
        if not lines:
            return None
        first_line = lines[0]
        match = re.search(r"ffmpeg version\s+([^\s]+)", first_line, re.IGNORECASE)
        if match:
            return match.group(1)
        return first_line[:40]
    return None


def query_ffprobe_version(
    executable: str,
    timeout: float = DEFAULT_VERSION_TIMEOUT,
    *,
    cancel_event: threading.Event | None = None,
) -> str | None:
    """Run `ffprobe -version` and extract the concise version token."""
    stdout = _run_version_probe(
        [executable, "-version"], timeout=timeout, cancel_event=cancel_event
    )
    if stdout:
        lines = stdout.strip().splitlines()
        if not lines:
            return None
        first_line = lines[0]
        match = re.search(r"ffprobe version\s+([^\s]+)", first_line, re.IGNORECASE)
        if match:
            return match.group(1)
        return first_line[:40]
    return None


def discover_yt_dlp(
    override_path: str | None = None,
    *,
    prefer_bundled_only: bool = False,
    cancel_event: threading.Event | None = None,
) -> DependencyInfo:
    """Discover yt-dlp binary and its version.

    In frozen builds, validates any managed self-updated binary and automatically falls back
    to the bundled binary if the managed binary fails `--version` or is older than a freshly
    upgraded standalone bundle.
    """
    path, is_override, in_path, is_bundled, is_managed = _find_executable_detailed(
        "yt-dlp",
        override_path=override_path,
        prefer_bundled_only=prefer_bundled_only,
    )
    version = (
        query_yt_dlp_version(path, cancel_event=cancel_event)
        if path and not (cancel_event is not None and cancel_event.is_set())
        else None
    )

    if is_managed and not prefer_bundled_only and not (
        cancel_event is not None and cancel_event.is_set()
    ):
        bundled_candidate = _find_bundled_candidate("yt-dlp")
        if bundled_candidate is not None:
            if version is None:
                # Managed copy is broken/corrupt; fall back to intact bundled binary
                bundled_ver = query_yt_dlp_version(
                    str(bundled_candidate), cancel_event=cancel_event
                )
                if bundled_ver is not None:
                    return DependencyInfo(
                        name="yt-dlp",
                        path=str(bundled_candidate),
                        version=bundled_ver,
                        is_override=False,
                        in_path=False,
                        is_bundled=True,
                        is_managed=False,
                    )
            else:
                exe_name = binary_filename("yt-dlp")
                manifest_ver = _read_bundled_manifest_version(bundled_candidate.parent, exe_name)
                if manifest_ver is not None:
                    bundled_tuple = _parse_version_tuple(manifest_ver)
                    managed_tuple = _parse_version_tuple(version)
                    if bundled_tuple and managed_tuple and bundled_tuple > managed_tuple:
                        bundled_ver = query_yt_dlp_version(
                            str(bundled_candidate), cancel_event=cancel_event
                        )
                        if bundled_ver is not None:
                            return DependencyInfo(
                                name="yt-dlp",
                                path=str(bundled_candidate),
                                version=bundled_ver,
                                is_override=False,
                                in_path=False,
                                is_bundled=True,
                                is_managed=False,
                            )
                else:
                    # No manifest present (e.g. local/test bundle); compare live versions
                    bundled_ver = query_yt_dlp_version(
                        str(bundled_candidate), cancel_event=cancel_event
                    )
                    bundled_tuple = _parse_version_tuple(bundled_ver)
                    managed_tuple = _parse_version_tuple(version)
                    if (
                        bundled_ver is not None
                        and bundled_tuple
                        and managed_tuple
                        and bundled_tuple > managed_tuple
                    ):
                        return DependencyInfo(
                            name="yt-dlp",
                            path=str(bundled_candidate),
                            version=bundled_ver,
                            is_override=False,
                            in_path=False,
                            is_bundled=True,
                            is_managed=False,
                        )

    return DependencyInfo(
        name="yt-dlp",
        path=path,
        version=version,
        is_override=is_override,
        in_path=in_path,
        is_bundled=is_bundled,
        is_managed=is_managed,
    )


def discover_ffmpeg(
    override_path: str | None = None,
    *,
    prefer_bundled_only: bool = False,
    cancel_event: threading.Event | None = None,
) -> DependencyInfo:
    """Discover ffmpeg binary and its version."""
    path, is_override, in_path, is_bundled, is_managed = _find_executable_detailed(
        "ffmpeg",
        override_path=override_path,
        prefer_bundled_only=prefer_bundled_only,
    )
    version = (
        query_ffmpeg_version(path, cancel_event=cancel_event)
        if path and not (cancel_event is not None and cancel_event.is_set())
        else None
    )
    return DependencyInfo(
        name="ffmpeg",
        path=path,
        version=version,
        is_override=is_override,
        in_path=in_path,
        is_bundled=is_bundled,
        is_managed=is_managed,
    )


def discover_ffprobe(
    override_path: str | None = None,
    *,
    prefer_bundled_only: bool = False,
    cancel_event: threading.Event | None = None,
) -> DependencyInfo:
    """Discover ffprobe binary and its version."""
    path, is_override, in_path, is_bundled, is_managed = _find_executable_detailed(
        "ffprobe",
        override_path=override_path,
        prefer_bundled_only=prefer_bundled_only,
    )
    version = (
        query_ffprobe_version(path, cancel_event=cancel_event)
        if path and not (cancel_event is not None and cancel_event.is_set())
        else None
    )
    return DependencyInfo(
        name="ffprobe",
        path=path,
        version=version,
        is_override=is_override,
        in_path=in_path,
        is_bundled=is_bundled,
        is_managed=is_managed,
    )
