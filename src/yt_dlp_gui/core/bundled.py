"""Frozen/bundled executable helpers for self-contained PyInstaller builds."""

from __future__ import annotations

import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

from yt_dlp_gui.core.config_store import get_app_config_dir


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller (or similar) frozen bundle."""
    return bool(getattr(sys, "frozen", False))


def get_bundled_bin_dirs() -> list[Path]:
    """Return candidate bundled `bin/` directories when running as a frozen executable.

    Checks PyInstaller's extraction directory (`sys._MEIPASS/bin`) first, followed by
    a portable `bin/` folder next to the executable (`<exe_dir>/bin`).
    """
    if not is_frozen():
        return []

    dirs: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "bin"
        if candidate.is_dir():
            dirs.append(candidate)

    exe_dir = Path(sys.executable).resolve().parent
    portable_bin = exe_dir / "bin"
    if portable_bin.is_dir() and portable_bin not in dirs:
        dirs.append(portable_bin)

    return dirs


def get_managed_bin_dir(platform_name: str | None = None) -> Path:
    """Return the persistent writable directory for self-updated binaries (e.g. `yt-dlp -U`)."""
    return get_app_config_dir(platform_name=platform_name) / "bin"


def binary_filename(binary_name: str, platform_name: str | None = None) -> str:
    """Return the OS-appropriate executable filename (`<name>.exe` on Windows)."""
    plat = platform_name or sys.platform
    if plat.startswith("win") and not binary_name.lower().endswith(".exe"):
        return f"{binary_name}.exe"
    return binary_name


def stage_writable_yt_dlp(
    source_path: str | Path,
    *,
    platform_name: str | None = None,
) -> Path:
    """Copy a bundled read-only/ephemeral `yt-dlp` binary into the writable managed bin dir.

    This allows `yt-dlp -U` self-updates to persist across restarts of a PyInstaller
    one-file executable whose `_MEIPASS` temp folder is deleted on exit.
    """
    src = Path(source_path)
    if not src.is_file():
        raise FileNotFoundError(f"Bundled yt-dlp binary not found: {src}")

    managed_dir = get_managed_bin_dir(platform_name=platform_name)
    managed_dir.mkdir(parents=True, exist_ok=True)
    dst = managed_dir / binary_filename("yt-dlp", platform_name=platform_name)

    fd, tmp_name = tempfile.mkstemp(
        prefix=".yt_dlp_stage_", suffix=".tmp", dir=str(managed_dir)
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        shutil.copy2(src, tmp_path)
        if not (platform_name or sys.platform).startswith("win"):
            tmp_path.chmod(tmp_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        os.replace(tmp_path, dst)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return dst
