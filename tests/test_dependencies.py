"""Unit tests for dependency discovery and version queries."""

from __future__ import annotations

import stat
import sys
from pathlib import Path

from yt_dlp_gui.core.dependencies import (
    discover_ffmpeg,
    discover_yt_dlp,
    find_executable,
    query_ffmpeg_version,
    validate_override_path,
)


def _make_fake_binary(tmp_path: Path, name: str, py_body: str) -> Path:
    """Create a cross-platform runnable test binary (shebang on POSIX, .cmd wrapper on Windows)."""
    if sys.platform.startswith("win"):
        py_file = tmp_path / f"{name}_impl.py"
        py_file.write_text(py_body, encoding="utf-8")
        cmd_file = tmp_path / f"{name}.cmd"
        cmd_file.write_text(
            f'@echo off\r\n"{sys.executable}" "{py_file}" %*\r\n',
            encoding="utf-8",
            newline="",
        )
        return cmd_file

    script = tmp_path / name
    script.write_text(f"#!{sys.executable}\n{py_body}", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def test_find_executable_uses_override(tmp_path: Path) -> None:
    fake_yt = _make_fake_binary(tmp_path, "yt-dlp", "print('2026.05.12')\n")
    path, is_override = find_executable("yt-dlp", override_path=str(fake_yt))
    assert path == str(fake_yt)
    assert is_override is True

    info = discover_yt_dlp(override_path=str(fake_yt))
    assert info.found is True
    assert info.version == "2026.05.12"
    assert info.is_override is True


def test_discover_ffmpeg_version_parsing_and_empty_stdout(tmp_path: Path) -> None:
    fake_ff = _make_fake_binary(
        tmp_path,
        "ffmpeg",
        "print('ffmpeg version 7.0.1-static Copyright (c) 2000-2024')\n",
    )
    info = discover_ffmpeg(override_path=str(fake_ff))
    assert info.found is True
    assert info.version == "7.0.1-static"
    assert info.is_override is True

    # Whitespace-only stdout must not raise IndexError (F-017)
    empty_ff = _make_fake_binary(tmp_path, "ffmpeg-empty", "print('   \\n')\n")
    assert query_ffmpeg_version(str(empty_ff)) is None


def test_posix_non_executable_override_rejected(tmp_path: Path) -> None:
    if sys.platform.startswith("win"):
        return
    non_exec = tmp_path / "not-executable"
    non_exec.write_text("hello", encoding="utf-8")
    non_exec.chmod(0o644)
    assert validate_override_path(str(non_exec)) is None


def test_fallback_discovery_marks_in_path_false(tmp_path: Path, monkeypatch) -> None:
    fake_ff = _make_fake_binary(tmp_path, "ffmpeg", "print('ffmpeg version 7.1')\n")
    monkeypatch.setattr("shutil.which", lambda _name: None)
    monkeypatch.setattr(
        "yt_dlp_gui.core.dependencies._candidate_search_paths",
        lambda _name, platform_name=None: iter([fake_ff]),
    )
    info = discover_ffmpeg()
    assert info.found is True
    assert info.path == str(fake_ff)
    assert info.is_override is False
    assert info.in_path is False


def test_find_executable_missing_returns_none(monkeypatch) -> None:
    monkeypatch.setattr("shutil.which", lambda _name: None)
    monkeypatch.setattr(
        "yt_dlp_gui.core.dependencies._candidate_search_paths",
        lambda _name, platform_name=None: iter([Path("/nonexistent/bin/yt-dlp")]),
    )
    path, is_override = find_executable("yt-dlp")
    assert path is None
    assert is_override is False
