"""Unit tests for dependency discovery and version queries."""

from __future__ import annotations

import stat
import sys
from pathlib import Path

import pytest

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
        pytest.skip("POSIX-only executable permission bit check")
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


def test_clean_subprocess_env_restores_ld_library_path_and_strips_meipass_qt_vars(
    tmp_path: Path, monkeypatch
) -> None:
    import os

    from yt_dlp_gui.core.bundled import clean_subprocess_env, is_inside_meipass

    meipass = tmp_path / "_MEI_TEST"
    meipass.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)

    assert is_inside_meipass(meipass / "bin" / "yt-dlp") is True
    assert is_inside_meipass(tmp_path / "other" / "yt-dlp") is False

    base = {
        "PATH": "/usr/bin",
        "LD_LIBRARY_PATH": f"{meipass}{os.pathsep}/usr/lib",
        "LD_LIBRARY_PATH_ORIG": "/custom/orig/lib",
        "QT_PLUGIN_PATH": f"{meipass}/PySide6/Qt/plugins{os.pathsep}/usr/lib/qt6/plugins",
        "QML2_IMPORT_PATH": f"{meipass}/PySide6/Qt/qml",
        "_MEIPASS2": str(meipass),
    }
    cleaned = clean_subprocess_env(base_env=base)
    assert cleaned is not None
    assert "_MEIPASS2" not in cleaned
    assert "QML2_IMPORT_PATH" not in cleaned
    assert cleaned["QT_PLUGIN_PATH"] == "/usr/lib/qt6/plugins"
    if not sys.platform.startswith("win"):
        assert cleaned["LD_LIBRARY_PATH"] == "/custom/orig/lib"

    # Without LD_LIBRARY_PATH_ORIG, LD_LIBRARY_PATH must be removed on POSIX
    cleaned2 = clean_subprocess_env(base_env={"LD_LIBRARY_PATH": str(meipass)})
    assert cleaned2 is not None
    if not sys.platform.startswith("win"):
        assert "LD_LIBRARY_PATH" not in cleaned2


def test_broken_or_older_managed_yt_dlp_falls_back_to_bundled(
    tmp_path: Path, monkeypatch
) -> None:
    if sys.platform.startswith("win"):
        pytest.skip("POSIX shebang fake binary test; Windows covered in test_bundled.py")

    from yt_dlp_gui.core.dependencies import discover_ffprobe

    meipass = tmp_path / "_MEI_FALLBACK"
    bundled_bin = meipass / "bin"
    bundled_bin.mkdir(parents=True)
    _make_fake_binary(bundled_bin, "yt-dlp", "print('2026.11.27')\n")
    _make_fake_binary(bundled_bin, "ffprobe", "print('ffprobe version 7.1-static')\n")

    cfg_dir = tmp_path / "cfg"
    managed_bin = cfg_dir / "yt-dlp-gui" / "bin"
    managed_bin.mkdir(parents=True)
    # 1. Corrupt managed binary (exits non-zero) -> must fall back to healthy bundled binary
    _make_fake_binary(managed_bin, "yt-dlp", "import sys; sys.exit(1)\n")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(cfg_dir))
    monkeypatch.setattr("shutil.which", lambda _name: None)

    info = discover_yt_dlp()
    assert info.is_bundled is True
    assert info.is_managed is False
    assert info.version == "2026.11.27"

    # 2. Older managed binary -> newer bundled release must win (F-005)
    _make_fake_binary(managed_bin, "yt-dlp", "print('2025.01.01')\n")
    info_newer_bundle = discover_yt_dlp()
    assert info_newer_bundle.is_bundled is True
    assert info_newer_bundle.version == "2026.11.27"

    # 3. Newer managed binary -> managed wins, except when prefer_bundled_only=True (F-007)
    _make_fake_binary(managed_bin, "yt-dlp", "print('2027.02.01')\n")
    info_managed = discover_yt_dlp()
    assert info_managed.is_managed is True
    assert info_managed.version == "2027.02.01"

    info_forced_bundled = discover_yt_dlp(prefer_bundled_only=True)
    assert info_forced_bundled.is_bundled is True
    assert info_forced_bundled.version == "2026.11.27"

    # 4. ffprobe discovery
    fp_info = discover_ffprobe(prefer_bundled_only=True)
    assert fp_info.found is True
    assert fp_info.is_bundled is True
    assert fp_info.version == "7.1-static"


def test_load_license_documents_and_bundle_manifest(tmp_path: Path, monkeypatch) -> None:
    import json

    from yt_dlp_gui.core.bundled import load_bundle_manifest, load_license_documents

    # Source checkout finds all 4 real license/notice documents (F-010)
    source_docs = dict(load_license_documents())
    assert "GNU GENERAL PUBLIC LICENSE" in source_docs["GNU GPL-3.0 (FFmpeg)"]
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in source_docs["GNU LGPL-3.0 (PySide6)"]
    assert "MIT License" in source_docs["MIT License (App)"]
    assert "FFmpeg & ffprobe" in source_docs["Third-Party Notices"]

    # Frozen bundle loads notices, GPL/LGPL texts, and BUNDLE_MANIFEST.json from _MEIPASS
    meipass = tmp_path / "_MEI_LIC"
    (meipass / "bin").mkdir(parents=True)
    (meipass / "licenses").mkdir(parents=True)
    (meipass / "THIRD_PARTY_NOTICES.txt").write_text("Frozen Notices", encoding="utf-8")
    (meipass / "LICENSE").write_text("Frozen MIT", encoding="utf-8")
    (meipass / "licenses" / "GPL-3.0.txt").write_text("Frozen GPL-3.0", encoding="utf-8")
    (meipass / "licenses" / "LGPL-3.0.txt").write_text("Frozen LGPL-3.0", encoding="utf-8")
    (meipass / "bin" / "BUNDLE_MANIFEST.json").write_text(
        json.dumps({"target": "linux64", "binaries": {"yt-dlp": "2026.11.27"}}),
        encoding="utf-8",
    )

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass), raising=False)

    frozen_docs = dict(load_license_documents())
    assert frozen_docs["Third-Party Notices"] == "Frozen Notices"
    assert frozen_docs["MIT License (App)"] == "Frozen MIT"
    assert frozen_docs["GNU GPL-3.0 (FFmpeg)"] == "Frozen GPL-3.0"
    assert frozen_docs["GNU LGPL-3.0 (PySide6)"] == "Frozen LGPL-3.0"

    manifest = load_bundle_manifest()
    assert manifest is not None
    assert manifest["binaries"]["yt-dlp"] == "2026.11.27"
