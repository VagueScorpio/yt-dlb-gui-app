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


def _path_is_within(candidate: str, root_paths: tuple[str, ...]) -> bool:
    """Return True if candidate equals or is nested inside any path in root_paths."""
    if not candidate:
        return False
    norm_cand = os.path.normcase(os.path.normpath(candidate))
    for root in root_paths:
        norm_root = os.path.normcase(os.path.normpath(root))
        if norm_cand == norm_root or norm_cand.startswith(norm_root + os.sep):
            return True
    return False


def clean_subprocess_env(base_env: dict[str, str] | None = None) -> dict[str, str] | None:
    """Return a sanitized environment for child processes when running frozen under PyInstaller.

    Restores `LD_LIBRARY_PATH` from `LD_LIBRARY_PATH_ORIG` (or removes it) on POSIX and strips
    `_MEIPASS`-rooted Qt/Python paths so external tools (`xdg-open`, terminals, `yt-dlp`, `ffmpeg`)
    do not crash against `yt-dlp-gui`'s private bundled libraries. Returns `None` when not frozen
    (unless `base_env` is explicitly supplied).
    """
    if base_env is None and not is_frozen():
        return None

    env = dict(os.environ if base_env is None else base_env)

    if not sys.platform.startswith("win"):
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        else:
            env.pop("LD_LIBRARY_PATH", None)

        if "DYLD_LIBRARY_PATH_ORIG" in env:
            env["DYLD_LIBRARY_PATH"] = env["DYLD_LIBRARY_PATH_ORIG"]
        elif sys.platform == "darwin":
            env.pop("DYLD_LIBRARY_PATH", None)

    env.pop("_MEIPASS2", None)

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots = [str(meipass)]
        try:
            resolved = str(Path(meipass).resolve())
            if resolved not in roots:
                roots.append(resolved)
        except OSError:
            pass
        root_tuple = tuple(roots)

        for var in (
            "QT_PLUGIN_PATH",
            "QT_QPA_PLATFORM_PLUGIN_PATH",
            "QML2_IMPORT_PATH",
            "QML_IMPORT_PATH",
            "PYTHONHOME",
            "PYTHONPATH",
        ):
            raw_val = env.get(var)
            if not raw_val:
                continue
            kept = [
                entry
                for entry in raw_val.split(os.pathsep)
                if entry and not _path_is_within(entry, root_tuple)
            ]
            if kept:
                env[var] = os.pathsep.join(kept)
            else:
                env.pop(var, None)

    return env


def is_inside_meipass(path: str | Path) -> bool:
    """Return True if `path` resides inside PyInstaller's ephemeral `sys._MEIPASS` temp directory."""
    meipass = getattr(sys, "_MEIPASS", None)
    if not meipass:
        return False
    roots = [str(meipass)]
    try:
        resolved_root = str(Path(meipass).resolve())
        if resolved_root not in roots:
            roots.append(resolved_root)
    except OSError:
        pass
    raw_str = str(path)
    if _path_is_within(raw_str, tuple(roots)):
        return True
    try:
        return _path_is_within(str(Path(path).resolve()), tuple(roots))
    except OSError:
        return False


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
        candidate = (Path(meipass) / "bin").resolve()
        if candidate.is_dir():
            dirs.append(candidate)

    exe_dir = Path(sys.executable).resolve().parent
    portable_bin = (exe_dir / "bin").resolve()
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


def get_bundle_resource_path(*relative_candidates: str) -> Path | None:
    """Locate a bundled data file (e.g. license/notice/manifest) in frozen or source runs."""
    search_roots: list[Path] = []
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            search_roots.append(Path(meipass))
        search_roots.append(Path(sys.executable).resolve().parent)
    # Source checkout root: <repo>/src/yt_dlp_gui/core/bundled.py -> <repo>
    parents = Path(__file__).resolve().parents
    if len(parents) > 3:
        source_root = parents[3]
        if source_root not in search_roots:
            search_roots.append(source_root)

    for root in search_roots:
        for rel in relative_candidates:
            candidate = root / rel
            if candidate.is_file():
                return candidate
    return None


def load_bundle_manifest() -> dict | None:
    """Load `bin/BUNDLE_MANIFEST.json` from the frozen bundle if present."""
    import json

    manifest_path = get_bundle_resource_path("bin/BUNDLE_MANIFEST.json")
    if manifest_path is None:
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def load_license_documents() -> list[tuple[str, str]]:
    """Return `(tab_title, text)` pairs for bundled notices and full license texts."""
    specs = [
        (
            "Third-Party Notices",
            ("THIRD_PARTY_NOTICES.txt", "packaging/THIRD_PARTY_NOTICES.txt"),
        ),
        (
            "MIT License (App)",
            ("LICENSE",),
        ),
        (
            "GNU GPL-3.0 (FFmpeg)",
            ("licenses/GPL-3.0.txt", "packaging/licenses/GPL-3.0.txt"),
        ),
        (
            "GNU LGPL-3.0 (PySide6)",
            ("licenses/LGPL-3.0.txt", "packaging/licenses/LGPL-3.0.txt"),
        ),
    ]
    docs: list[tuple[str, str]] = []
    for title, candidates in specs:
        path = get_bundle_resource_path(*candidates)
        if path is None:
            docs.append((title, f"{title} file was not found in this installation."))
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            content = f"Could not read {path.name}: {exc}"
        docs.append((title, content))
    return docs
