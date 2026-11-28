"""Unit tests for ConfigStore and yt-dlp config -P detection."""

from __future__ import annotations

from pathlib import Path

import pytest

from yt_dlp_gui.core.config_store import (
    ConfigStore,
    detect_yt_dlp_config_download_dir,
    ensure_directory,
    get_system_yt_dlp_config_candidates,
    resolve_default_download_dir,
)
from yt_dlp_gui.core.models import AppSettings


def test_detect_paths_from_yt_dlp_config(tmp_path: Path) -> None:
    cfg = tmp_path / "config"
    cfg.write_text(
        "# Commented out\n"
        "-P temp:/tmp/yt-temp\n"
        "-P home:/media/first\n"
        "-P home:/media/videos # inline comment\n",
        encoding="utf-8",
    )
    detected = detect_yt_dlp_config_download_dir(config_paths=[cfg], platform_name="linux")
    # Last -P directive wins, matching yt-dlp
    assert detected == Path("/media/videos")


def test_detect_plain_dash_p_config_and_hash_in_path(tmp_path: Path) -> None:
    cfg = tmp_path / "config"
    cfg.write_text('--paths="/mnt/storage/C#/YouTube"\n', encoding="utf-8")
    detected = detect_yt_dlp_config_download_dir(config_paths=[cfg], platform_name="linux")
    assert detected == Path("/mnt/storage/C#/YouTube")

    # POSIX path containing a literal colon must not be discarded as an unknown yt-dlp prefix (F-022)
    cfg_colon = tmp_path / "config_colon"
    cfg_colon.write_text("-P /mnt/media/2026:clips\n", encoding="utf-8")
    detected_colon = detect_yt_dlp_config_download_dir(
        config_paths=[cfg_colon], platform_name="linux"
    )
    assert detected_colon == Path("/mnt/media/2026:clips")


def test_detect_windows_backslash_paths_in_config(tmp_path: Path) -> None:
    cfg = tmp_path / "config.txt"
    cfg.write_text(r"-P C:\Users\Alice\Videos" + "\n", encoding="utf-8")
    detected = detect_yt_dlp_config_download_dir(config_paths=[cfg], platform_name="win32")
    assert detected == Path(r"C:\Users\Alice\Videos")


def test_system_config_candidates_respect_home_dir_and_windows_paths(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", "/should/not/leak")
    monkeypatch.setenv("APPDATA", r"C:\ShouldNotLeak")

    win_candidates = get_system_yt_dlp_config_candidates(home_dir=tmp_path, platform_name="win32")
    assert tmp_path / "AppData" / "Roaming" / "yt-dlp" / "config.txt" in win_candidates
    assert tmp_path / "AppData" / "Roaming" / "yt-dlp.conf" in win_candidates
    assert not any("ShouldNotLeak" in str(p) for p in win_candidates)

    lin_candidates = get_system_yt_dlp_config_candidates(home_dir=tmp_path, platform_name="linux")
    assert tmp_path / ".config" / "yt-dlp" / "config" in lin_candidates
    assert not any("should/not/leak" in str(p) for p in lin_candidates)


def test_resolve_default_download_dir_fallback(tmp_path: Path) -> None:
    resolved = resolve_default_download_dir(config_paths=[], home_dir=tmp_path)
    assert resolved == tmp_path / "Downloads" / "yt-dlp"


def test_ensure_directory_rejects_blank() -> None:
    with pytest.raises(ValueError):
        ensure_directory("   ")


def test_config_store_roundtrip_and_atomic_save(tmp_path: Path) -> None:
    store = ConfigStore(config_file=tmp_path / "settings.json")
    s = AppSettings(
        output_dir=str(tmp_path / "dl"),
        quality="1080p (Full HD)",
        batch_concurrency=3,
        theme="light",
        yt_dlp_path_override="/custom/yt-dlp",
    )
    store.save(s)
    # Atomic save leaves no temporary files behind
    assert list(tmp_path.glob("*.tmp")) == []

    loaded = store.load()
    assert loaded.output_dir == str(tmp_path / "dl")
    assert loaded.quality == "1080p (Full HD)"
    assert loaded.batch_concurrency == 3
    assert loaded.theme == "light"
    assert loaded.yt_dlp_path_override == "/custom/yt-dlp"


def test_config_store_load_handles_corrupted_utf8_and_wrong_types(tmp_path: Path) -> None:
    cfg = tmp_path / "settings.json"
    store = ConfigStore(config_file=cfg)

    # Invalid UTF-8 bytes must not crash startup (F-011)
    cfg.write_bytes(b"\xff\xfe\x00\x00invalid")
    loaded = store.load()
    assert loaded.window_width == 980
    assert loaded.theme == "dark"

    # Wrong JSON field types must fall back safely to defaults (F-011)
    cfg.write_text(
        '{"window_width": "980", "batch_concurrency": true, "output_dir": 123, "theme": "DARK"}',
        encoding="utf-8",
    )
    loaded2 = store.load()
    assert loaded2.window_width == 980
    assert loaded2.batch_concurrency == 2
    assert isinstance(loaded2.output_dir, str) and len(loaded2.output_dir) > 0
    assert loaded2.theme == "dark"


def test_config_store_load_handles_utf8_bom(tmp_path: Path) -> None:
    cfg = tmp_path / "settings.json"
    cfg.write_bytes(b'\xef\xbb\xbf{"theme": "light", "batch_concurrency": 3}')
    loaded = ConfigStore(config_file=cfg).load()
    assert loaded.theme == "light"
    assert loaded.batch_concurrency == 3


def test_config_store_roundtrip_cookie_auth_fields(tmp_path: Path) -> None:
    store = ConfigStore(config_file=tmp_path / "settings.json")
    store.save(
        AppSettings(
            output_dir=str(tmp_path / "dl"),
            cookies_browser="Edge",
            cookies_browser_profile="Profile 1",
            cookies_file="/tmp/cookies.txt",
            use_cookies_file=True,
            last_cookie_browser="Edge",
        )
    )
    loaded = store.load()
    assert loaded.cookies_browser == "Edge"
    assert loaded.cookies_browser_profile == "Profile 1"
    assert loaded.cookies_file == "/tmp/cookies.txt"
    assert loaded.use_cookies_file is True
    assert loaded.last_cookie_browser == "Edge"
