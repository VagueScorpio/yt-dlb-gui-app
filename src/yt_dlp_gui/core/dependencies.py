"""Cross-platform discovery and health checks for yt-dlp and ffmpeg."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

from yt_dlp_gui.core.bundled import (
    binary_filename,
    get_bundled_bin_dirs,
    get_managed_bin_dir,
    is_frozen,
)
from yt_dlp_gui.core.models import DependencyInfo


def _subprocess_creationflags() -> int:
    if sys.platform.startswith("win"):
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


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
) -> tuple[str | None, bool, bool, bool, bool]:
    """Return (resolved_path_or_none, is_override, in_path, is_bundled, is_managed)."""
    if override_path and override_path.strip():
        resolved = validate_override_path(override_path, platform_name=platform_name)
        if resolved:
            return resolved, True, False, False, False

    exe_name = binary_filename(binary_name, platform_name=platform_name)

    # In frozen standalone builds, prefer a persistent self-updated binary over the bundled copy,
    # and prefer bundled tools over host PATH so the executable stays self-contained.
    if is_frozen():
        managed_candidate = get_managed_bin_dir(platform_name=platform_name) / exe_name
        if _is_executable_file(managed_candidate, platform_name=platform_name):
            return str(managed_candidate), False, False, False, True

        for bundled_dir in get_bundled_bin_dirs():
            bundled_candidate = bundled_dir / exe_name
            if _is_executable_file(bundled_candidate, platform_name=platform_name):
                return str(bundled_candidate), False, False, True, False

    in_path = shutil.which(binary_name)
    if in_path:
        return in_path, False, True, False, False

    for candidate in _candidate_search_paths(binary_name, platform_name=platform_name):
        if _is_executable_file(candidate, platform_name=platform_name):
            return str(candidate), False, False, False, False

    return None, False, False, False, False


def query_yt_dlp_version(executable: str, timeout: float = 8.0) -> str | None:
    """Run `yt-dlp --version` and return the version string."""
    try:
        proc = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=_subprocess_creationflags(),
        )
        if proc.returncode == 0 and proc.stdout:
            lines = proc.stdout.strip().splitlines()
            return lines[0] if lines else None
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def query_ffmpeg_version(executable: str, timeout: float = 8.0) -> str | None:
    """Run `ffmpeg -version` and extract the concise version token."""
    try:
        proc = subprocess.run(
            [executable, "-version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=_subprocess_creationflags(),
        )
        if proc.returncode == 0 and proc.stdout:
            lines = proc.stdout.strip().splitlines()
            if not lines:
                return None
            first_line = lines[0]
            match = re.search(r"ffmpeg version\s+([^\s]+)", first_line, re.IGNORECASE)
            if match:
                return match.group(1)
            return first_line[:40]
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def discover_yt_dlp(override_path: str | None = None) -> DependencyInfo:
    """Discover yt-dlp binary and its version."""
    path, is_override, in_path, is_bundled, is_managed = _find_executable_detailed(
        "yt-dlp", override_path=override_path
    )
    version = query_yt_dlp_version(path) if path else None
    return DependencyInfo(
        name="yt-dlp",
        path=path,
        version=version,
        is_override=is_override,
        in_path=in_path,
        is_bundled=is_bundled,
        is_managed=is_managed,
    )


def discover_ffmpeg(override_path: str | None = None) -> DependencyInfo:
    """Discover ffmpeg binary and its version."""
    path, is_override, in_path, is_bundled, is_managed = _find_executable_detailed(
        "ffmpeg", override_path=override_path
    )
    version = query_ffmpeg_version(path) if path else None
    return DependencyInfo(
        name="ffmpeg",
        path=path,
        version=version,
        is_override=is_override,
        in_path=in_path,
        is_bundled=is_bundled,
        is_managed=is_managed,
    )
