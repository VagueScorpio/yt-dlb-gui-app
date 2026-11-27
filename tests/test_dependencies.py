"""Unit tests for dependency discovery and version queries."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

from yt_dlp_gui.core.dependencies import (
    discover_ffmpeg,
    discover_yt_dlp,
    find_executable,
)


def _make_fake_binary(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def test_find_executable_uses_override(tmp_path: Path) -> None:
    fake_yt = _make_fake_binary(
        tmp_path / "yt-dlp",
        f"#!{sys.executable}\nprint('2026.05.12')\n",
    )
    path, is_override = find_executable("yt-dlp", override_path=str(fake_yt))
    assert path == str(fake_yt)
    assert is_override is True

    info = discover_yt_dlp(override_path=str(fake_yt))
    assert info.found is True
    assert info.version == "2026.05.12"
    assert info.is_override is True


def test_discover_ffmpeg_version_parsing(tmp_path: Path) -> None:
    fake_ff = _make_fake_binary(
        tmp_path / "ffmpeg",
        f"#!{sys.executable}\nprint('ffmpeg version 7.0.1-static Copyright (c) 2000-2024')\n",
    )
    info = discover_ffmpeg(override_path=str(fake_ff))
    assert info.found is True
    assert info.version == "7.0.1-static"
    assert info.is_override is True


def test_find_executable_missing_returns_none(monkeypatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _name: None)
    monkeypatch.setattr(
        "yt_dlp_gui.core.dependencies._candidate_search_paths",
        lambda _name, platform_name=None: [Path("/nonexistent/bin/yt-dlp")],
    )
    path, is_override = find_executable("yt-dlp")
    assert path is None
    assert is_override is False
