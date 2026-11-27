"""Persistent settings storage and system yt-dlp config discovery."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from dataclasses import asdict, fields
from pathlib import Path
from typing import Optional

from yt_dlp_gui.core.models import AppSettings


def get_app_config_dir(platform_name: Optional[str] = None) -> Path:
    """Return the platform-appropriate configuration directory for this app."""
    plat = platform_name or sys.platform
    if plat.startswith("win"):
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "yt-dlp-gui"
        return Path.home() / "AppData" / "Roaming" / "yt-dlp-gui"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "yt-dlp-gui"
    return Path.home() / ".config" / "yt-dlp-gui"


def get_system_yt_dlp_config_candidates(
    home_dir: Optional[Path] = None,
    platform_name: Optional[str] = None,
) -> list[Path]:
    """Return standard locations where yt-dlp looks for a global user config."""
    home = home_dir or Path.home()
    plat = platform_name or sys.platform
    candidates: list[Path] = []
    if plat.startswith("win"):
        appdata = os.environ.get("APPDATA")
        if appdata:
            candidates.append(Path(appdata) / "yt-dlp" / "config.txt")
            candidates.append(Path(appdata) / "yt-dlp" / "config")
        candidates.append(home / "yt-dlp.conf")
        candidates.append(home / "yt-dlp.conf.txt")
    else:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        if xdg:
            candidates.append(Path(xdg) / "yt-dlp" / "config")
            candidates.append(Path(xdg) / "yt-dlp.conf")
        candidates.append(home / ".config" / "yt-dlp" / "config")
        candidates.append(home / ".config" / "yt-dlp.conf")
        candidates.append(home / "yt-dlp.conf")
    return candidates


def detect_yt_dlp_config_download_dir(
    config_paths: Optional[list[Path]] = None,
) -> Optional[Path]:
    """Parse `-P` / `--paths` from an existing yt-dlp config file if present.

    Handles both plain paths (`-P ~/Videos`) and prefixed home paths
    (`-P home:~/Videos`). Ignores temp/subtitle-only prefixes like `temp:/tmp`.
    """
    paths_to_check = config_paths if config_paths is not None else get_system_yt_dlp_config_candidates()
    for cfg in paths_to_check:
        if not cfg.is_file():
            continue
        try:
            text = cfg.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        detected = _extract_path_from_config_text(text)
        if detected is not None:
            return detected
    return None


def _extract_path_from_config_text(text: str) -> Optional[Path]:
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            tokens = shlex.split(line, comments=True)
        except ValueError:
            tokens = line.split()
        idx = 0
        while idx < len(tokens):
            tok = tokens[idx]
            value: Optional[str] = None
            if tok in ("-P", "--paths") and idx + 1 < len(tokens):
                value = tokens[idx + 1]
                idx += 2
            elif tok.startswith("--paths="):
                value = tok.split("=", 1)[1]
                idx += 1
            elif tok.startswith("-P") and len(tok) > 2:
                value = tok[2:]
                idx += 1
            else:
                idx += 1
                continue

            parsed = _parse_yt_dlp_paths_value(value)
            if parsed is not None:
                return parsed
    return None


def _parse_yt_dlp_paths_value(value: Optional[str]) -> Optional[Path]:
    if not value:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    # Distinguish yt-dlp type prefixes (home:/path, temp:/path) from Windows drive letters (C:\path)
    if ":" in cleaned and not (len(cleaned) >= 2 and cleaned[1] == ":" and cleaned[0].isalpha()):
        prefix, rest = cleaned.split(":", 1)
        if prefix.lower() != "home":
            return None
        cleaned = rest.strip()
    if not cleaned:
        return None
    return Path(os.path.expandvars(cleaned)).expanduser()


def resolve_default_download_dir(
    config_paths: Optional[list[Path]] = None,
    home_dir: Optional[Path] = None,
) -> Path:
    """Resolve the default download directory: yt-dlp config `-P` if found, else `~/Downloads/yt-dlp`."""
    from_cfg = detect_yt_dlp_config_download_dir(config_paths=config_paths)
    if from_cfg is not None:
        return from_cfg
    home = home_dir or Path.home()
    return home / "Downloads" / "yt-dlp"


def ensure_directory(path: str | Path) -> Path:
    """Create the target directory if missing and return its resolved Path."""
    target = Path(os.path.expandvars(str(path))).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    return target


def open_folder_in_file_manager(path: str | Path) -> None:
    """Open the given folder in Windows Explorer, Linux file manager (xdg-open), or Finder."""
    target = ensure_directory(path)
    if sys.platform.startswith("win"):
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])


class ConfigStore:
    """JSON-backed persistence for AppSettings."""

    def __init__(self, config_file: Optional[Path] = None) -> None:
        if config_file is None:
            config_file = get_app_config_dir() / "settings.json"
        self.config_file = config_file

    def load(self) -> AppSettings:
        settings = AppSettings()
        if self.config_file.is_file():
            try:
                raw = json.loads(self.config_file.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    valid_fields = {f.name for f in fields(AppSettings)}
                    for key, value in raw.items():
                        if key in valid_fields:
                            setattr(settings, key, value)
            except (OSError, json.JSONDecodeError, TypeError):
                pass

        if not settings.output_dir:
            settings.output_dir = str(resolve_default_download_dir())

        return settings

    def save(self, settings: AppSettings) -> None:
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(settings)
        self.config_file.write_text(
            json.dumps(payload, indent=2, sort_keys=True),
            encoding="utf-8",
        )
