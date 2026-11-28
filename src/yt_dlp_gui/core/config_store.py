"""Persistent settings storage and system yt-dlp config discovery."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import tempfile
from dataclasses import asdict, fields
from pathlib import Path

from yt_dlp_gui.core.models import AppSettings


def get_app_config_dir(platform_name: str | None = None) -> Path:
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
    home_dir: Path | None = None,
    platform_name: str | None = None,
) -> list[Path]:
    """Return standard locations where yt-dlp looks for a global user config."""
    home = home_dir or Path.home()
    plat = platform_name or sys.platform
    candidates: list[Path] = []
    if plat.startswith("win"):
        appdata = os.environ.get("APPDATA") if home_dir is None else None
        roaming = Path(appdata) if appdata else (home / "AppData" / "Roaming")
        candidates.extend(
            [
                roaming / "yt-dlp" / "config.txt",
                roaming / "yt-dlp" / "config",
                roaming / "yt-dlp.conf",
                roaming / "yt-dlp.conf.txt",
                home / "yt-dlp.conf",
                home / "yt-dlp.conf.txt",
            ]
        )
    else:
        if home_dir is None:
            xdg = os.environ.get("XDG_CONFIG_HOME")
            if xdg:
                candidates.append(Path(xdg) / "yt-dlp" / "config")
                candidates.append(Path(xdg) / "yt-dlp.conf")
        candidates.extend(
            [
                home / ".config" / "yt-dlp" / "config",
                home / ".config" / "yt-dlp.conf",
                home / "yt-dlp.conf",
            ]
        )
    return candidates


def detect_yt_dlp_config_download_dir(
    config_paths: list[Path] | None = None,
    *,
    platform_name: str | None = None,
) -> Path | None:
    """Parse `-P` / `--paths` from an existing yt-dlp config file if present.

    Handles both plain paths (`-P ~/Videos`) and prefixed home paths
    (`-P home:~/Videos`). Ignores temp/subtitle-only prefixes like `temp:/tmp`.
    """
    paths_to_check = (
        config_paths
        if config_paths is not None
        else get_system_yt_dlp_config_candidates(platform_name=platform_name)
    )
    for cfg in paths_to_check:
        if not cfg.is_file():
            continue
        try:
            text = cfg.read_text(encoding="utf-8-sig", errors="ignore")
        except OSError:
            continue

        detected = _extract_path_from_config_text(text, platform_name=platform_name)
        if detected is not None:
            return detected
    return None


def _strip_inline_comment(line: str) -> str:
    """Strip `#` comments only at start-of-line or after whitespace outside quotes."""
    in_quote: str | None = None
    for idx, ch in enumerate(line):
        if ch in ('"', "'"):
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
        elif ch == "#" and in_quote is None and (idx == 0 or line[idx - 1].isspace()):
            return line[:idx].rstrip()
    return line


def _tokenize_config_line(line: str, *, platform_name: str | None = None) -> list[str]:
    cleaned = _strip_inline_comment(line).strip()
    if not cleaned:
        return []
    plat = platform_name or sys.platform
    is_win = plat.startswith("win")
    try:
        tokens = shlex.split(cleaned, comments=False, posix=not is_win)
    except ValueError:
        tokens = cleaned.split()
    if is_win:
        return [
            tok[1:-1] if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ('"', "'") else tok
            for tok in tokens
        ]
    return tokens


def _extract_path_from_config_text(
    text: str, *, platform_name: str | None = None
) -> Path | None:
    last_detected: Path | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        tokens = _tokenize_config_line(line, platform_name=platform_name)
        idx = 0
        while idx < len(tokens):
            tok = tokens[idx]
            value: str | None = None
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
                last_detected = parsed
    return last_detected


def _parse_yt_dlp_paths_value(value: str | None) -> Path | None:
    if not value:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    # Distinguish yt-dlp type prefixes (home:/path, temp:/path) from Windows drive letters
    # (C:\path) and POSIX paths containing literal colons (/mnt/media/2026:clips).
    if ":" in cleaned and not (len(cleaned) >= 2 and cleaned[1] == ":" and cleaned[0].isalpha()):
        prefix, rest = cleaned.split(":", 1)
        if "/" not in prefix and "\\" not in prefix and prefix.replace("_", "").isalnum():
            if prefix.lower() != "home":
                return None
            cleaned = rest.strip()
    if not cleaned:
        return None
    return Path(os.path.expandvars(cleaned)).expanduser()


def resolve_default_download_dir(
    config_paths: list[Path] | None = None,
    home_dir: Path | None = None,
    *,
    platform_name: str | None = None,
) -> Path:
    """Resolve the default download directory: yt-dlp config `-P` if found, else `~/Downloads/yt-dlp`."""
    from_cfg = detect_yt_dlp_config_download_dir(
        config_paths=config_paths, platform_name=platform_name
    )
    if from_cfg is not None:
        return from_cfg
    home = home_dir or Path.home()
    return home / "Downloads" / "yt-dlp"


def ensure_directory(path: str | Path) -> Path:
    """Create the target directory if missing and return its resolved Path."""
    raw = str(path).strip()
    if not raw:
        raise ValueError("Download directory path cannot be empty.")
    target = Path(os.path.expandvars(raw)).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    return target.resolve()


def open_folder_in_file_manager(path: str | Path) -> None:
    """Open the given folder in Windows Explorer, Linux file manager (xdg-open), or Finder."""
    from yt_dlp_gui.core.bundled import clean_subprocess_env

    target = ensure_directory(path)
    if sys.platform.startswith("win"):
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(
            ["open", str(target)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=clean_subprocess_env(),
        )
    else:
        subprocess.Popen(
            ["xdg-open", str(target)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=clean_subprocess_env(),
        )


def _is_compatible_type(value: object, default_value: object) -> bool:
    if isinstance(default_value, bool):
        return isinstance(value, bool)
    if isinstance(default_value, int):
        return isinstance(value, int) and not isinstance(value, bool)
    if isinstance(default_value, str):
        return isinstance(value, str)
    return isinstance(value, type(default_value))


class ConfigStore:
    """JSON-backed persistence for AppSettings with atomic writes and type validation."""

    def __init__(self, config_file: Path | None = None) -> None:
        if config_file is None:
            config_file = get_app_config_dir() / "settings.json"
        self.config_file = config_file

    def load(self) -> AppSettings:
        settings = AppSettings()
        if self.config_file.is_file():
            try:
                raw = json.loads(self.config_file.read_text(encoding="utf-8-sig"))
                if isinstance(raw, dict):
                    valid_fields = {f.name for f in fields(AppSettings)}
                    for key, value in raw.items():
                        if key not in valid_fields:
                            continue
                        default_val = getattr(settings, key)
                        if _is_compatible_type(value, default_val):
                            setattr(settings, key, value)
            except (OSError, ValueError, TypeError):
                pass

        # Clamp numeric fields to safe bounds
        settings.batch_concurrency = max(1, min(3, settings.batch_concurrency))
        settings.window_width = max(780, min(7680, settings.window_width))
        settings.window_height = max(620, min(4320, settings.window_height))
        settings.theme = "light" if settings.theme == "light" else "dark"

        if not settings.output_dir.strip():
            settings.output_dir = str(resolve_default_download_dir())

        return settings

    def save(self, settings: AppSettings) -> None:
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(asdict(settings), indent=2, sort_keys=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix=".settings_", suffix=".tmp", dir=str(self.config_file.parent)
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, self.config_file)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
