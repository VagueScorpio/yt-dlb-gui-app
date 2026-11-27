"""Cross-platform discovery and health checks for yt-dlp and ffmpeg."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

from yt_dlp_gui.core.models import DependencyInfo


def _subprocess_creationflags() -> int:
    if sys.platform.startswith("win"):
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def _candidate_search_paths(binary_name: str, platform_name: Optional[str] = None) -> list[Path]:
    """Return common installation paths beyond system PATH for yt-dlp / ffmpeg."""
    plat = platform_name or sys.platform
    home = Path.home()

    if plat.startswith("win"):
        exe = f"{binary_name}.exe"
        local_appdata = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        program_data = Path(os.environ.get("ProgramData", r"C:\ProgramData"))
        userprofile = Path(os.environ.get("USERPROFILE", str(home)))

        paths = [
            local_appdata / "Microsoft" / "WinGet" / "Links" / exe,
            userprofile / "scoop" / "shims" / exe,
            program_data / "chocolatey" / "bin" / exe,
            local_appdata / "Programs" / binary_name / exe,
            program_files / binary_name / exe,
            program_files / binary_name / "bin" / exe,
            Path(r"C:\ffmpeg\bin") / exe,
        ]
        # Also look inside WinGet Packages directory if present
        winget_pkgs = local_appdata / "Microsoft" / "WinGet" / "Packages"
        if winget_pkgs.is_dir():
            try:
                for match in winget_pkgs.glob(f"**/{exe}"):
                    paths.append(match)
                    break
            except OSError:
                pass
        return paths

    # Linux / macOS
    return [
        Path("/usr/local/bin") / binary_name,
        home / ".local" / "bin" / binary_name,
        Path("/usr/bin") / binary_name,
        Path("/snap/bin") / binary_name,
        Path("/opt/homebrew/bin") / binary_name,
        home / "bin" / binary_name,
    ]


def find_executable(
    binary_name: str,
    override_path: Optional[str] = None,
    platform_name: Optional[str] = None,
) -> tuple[Optional[str], bool]:
    """Locate a binary using explicit override, PATH, and common fallback locations.

    Returns (resolved_path_or_none, is_override).
    """
    if override_path:
        cleaned = override_path.strip()
        if cleaned:
            candidate = Path(os.path.expandvars(cleaned)).expanduser()
            if candidate.is_file():
                return str(candidate), True
            which_override = shutil.which(cleaned)
            if which_override:
                return which_override, True

    in_path = shutil.which(binary_name)
    if in_path:
        return in_path, False

    for candidate in _candidate_search_paths(binary_name, platform_name=platform_name):
        if candidate.is_file() and (os.access(candidate, os.X_OK) or (platform_name or sys.platform).startswith("win")):
            return str(candidate), False

    return None, False


def query_yt_dlp_version(executable: str, timeout: float = 8.0) -> Optional[str]:
    """Run `yt-dlp --version` and return the version string."""
    try:
        proc = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=_subprocess_creationflags(),
        )
        if proc.returncode == 0:
            line = proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else ""
            return line or None
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def query_ffmpeg_version(executable: str, timeout: float = 8.0) -> Optional[str]:
    """Run `ffmpeg -version` and extract the concise version token."""
    try:
        proc = subprocess.run(
            [executable, "-version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=_subprocess_creationflags(),
        )
        if proc.returncode == 0 and proc.stdout:
            first_line = proc.stdout.strip().splitlines()[0]
            match = re.search(r"ffmpeg version\s+([^\s]+)", first_line, re.IGNORECASE)
            if match:
                return match.group(1)
            return first_line[:40]
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def discover_yt_dlp(override_path: Optional[str] = None) -> DependencyInfo:
    """Discover yt-dlp binary and its version."""
    path, is_override = find_executable("yt-dlp", override_path=override_path)
    version = query_yt_dlp_version(path) if path else None
    return DependencyInfo(name="yt-dlp", path=path, version=version, is_override=is_override)


def discover_ffmpeg(override_path: Optional[str] = None) -> DependencyInfo:
    """Discover ffmpeg binary and its version."""
    path, is_override = find_executable("ffmpeg", override_path=override_path)
    version = query_ffmpeg_version(path) if path else None
    return DependencyInfo(name="ffmpeg", path=path, version=version, is_override=is_override)
