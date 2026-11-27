"""Unit tests for ConfigStore and yt-dlp config -P detection."""

from __future__ import annotations

from pathlib import Path

from yt_dlp_gui.core.config_store import (
    ConfigStore,
    detect_yt_dlp_config_download_dir,
    resolve_default_download_dir,
)
from yt_dlp_gui.core.models import AppSettings


def test_detect_paths_from_yt_dlp_config(tmp_path: Path) -> None:
    cfg = tmp_path / "config"
    cfg.write_text(
        "# Commented out\n"
        "-P temp:/tmp/yt-temp\n"
        "-P home:/media/videos\n",
        encoding="utf-8",
    )
    detected = detect_yt_dlp_config_download_dir(config_paths=[cfg])
    assert detected == Path("/media/videos")


def test_detect_plain_dash_p_config(tmp_path: Path) -> None:
    cfg = tmp_path / "config"
    cfg.write_text('--paths="/mnt/storage/YouTube"\n', encoding="utf-8")
    detected = detect_yt_dlp_config_download_dir(config_paths=[cfg])
    assert detected == Path("/mnt/storage/YouTube")


def test_resolve_default_download_dir_fallback(tmp_path: Path) -> None:
    resolved = resolve_default_download_dir(config_paths=[], home_dir=tmp_path)
    assert resolved == tmp_path / "Downloads" / "yt-dlp"


def test_config_store_roundtrip(tmp_path: Path) -> None:
    store = ConfigStore(config_file=tmp_path / "settings.json")
    s = AppSettings(
        output_dir=str(tmp_path / "dl"),
        quality="1080p (Full HD)",
        batch_concurrency=3,
        theme="light",
        yt_dlp_path_override="/custom/yt-dlp",
    )
    store.save(s)
    loaded = store.load()
    assert loaded.output_dir == str(tmp_path / "dl")
    assert loaded.quality == "1080p (Full HD)"
    assert loaded.batch_concurrency == 3
    assert loaded.theme == "light"
    assert loaded.yt_dlp_path_override == "/custom/yt-dlp"
