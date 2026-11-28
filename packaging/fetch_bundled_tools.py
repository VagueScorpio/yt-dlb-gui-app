#!/usr/bin/env python3
"""Fetch official standalone yt-dlp, ffmpeg, and ffprobe binaries for bundling.

Downloads zero-dependency binaries into `packaging/vendor/<platform>/bin/`:
  - Windows x64 (`win64`): official `yt-dlp.exe` + BtbN static `ffmpeg.exe` & `ffprobe.exe`
  - Linux x64 (`linux64`): official standalone `yt-dlp_linux` (no Python required!)
    + BtbN static `ffmpeg` & `ffprobe`
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

TOOL_URLS: dict[str, dict[str, str]] = {
    "win64": {
        "yt_dlp": "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe",
        "ffmpeg_archive": (
            "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
            "ffmpeg-master-latest-win64-gpl.zip"
        ),
    },
    "linux64": {
        "yt_dlp": "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux",
        "ffmpeg_archive": (
            "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
            "ffmpeg-master-latest-linux64-gpl.tar.xz"
        ),
    },
}


def detect_target_platform() -> str:
    if sys.platform.startswith("win"):
        return "win64"
    if sys.platform.startswith("linux"):
        return "linux64"
    raise SystemExit(f"Unsupported host platform for bundled standalone builds: {sys.platform}")


def _download_file(url: str, dest: Path) -> None:
    print(f"Downloading {url} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "yt-dlp-gui-standalone-builder/1.0"})
    tmp_path = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(req, timeout=180) as resp, tmp_path.open("wb") as out:
            shutil.copyfileobj(resp, out, length=1024 * 1024)
        os.replace(tmp_path, dest)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _make_executable(path: Path) -> None:
    if not sys.platform.startswith("win"):
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _extract_ffmpeg_from_zip(archive: Path, out_bin_dir: Path) -> list[Path]:
    extracted: list[Path] = []
    wanted = {"ffmpeg.exe", "ffprobe.exe"}
    with zipfile.ZipFile(archive, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member_name = Path(info.filename).name
            if member_name.lower() in wanted:
                target = out_bin_dir / member_name
                with zf.open(info, "r") as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                extracted.append(target)
                wanted.discard(member_name.lower())
    if wanted:
        raise RuntimeError(f"Missing expected binaries in FFmpeg zip: {sorted(wanted)}")
    return extracted


def _extract_ffmpeg_from_tar_xz(archive: Path, out_bin_dir: Path) -> list[Path]:
    extracted: list[Path] = []
    wanted = {"ffmpeg", "ffprobe"}
    with tarfile.open(archive, "r:xz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            member_name = Path(member.name).name
            if member_name in wanted:
                src = tf.extractfile(member)
                if src is None:
                    continue
                target = out_bin_dir / member_name
                with src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                _make_executable(target)
                extracted.append(target)
                wanted.discard(member_name)
    if wanted:
        raise RuntimeError(f"Missing expected binaries in FFmpeg tar.xz: {sorted(wanted)}")
    return extracted


def _verify_binary(path: Path, flag: str) -> str:
    proc = subprocess.run(
        [str(path), flag],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(
            f"Verification failed for {path} ({flag}): exit={proc.returncode}, stderr={proc.stderr[:200]}"
        )
    return proc.stdout.strip().splitlines()[0]


def fetch_tools(target: str, *, force: bool = False) -> Path:
    if target not in TOOL_URLS:
        raise SystemExit(f"Unsupported target '{target}'. Expected one of: {sorted(TOOL_URLS)}")

    urls = TOOL_URLS[target]
    out_bin_dir = ROOT_DIR / "packaging" / "vendor" / target / "bin"
    out_bin_dir.mkdir(parents=True, exist_ok=True)

    is_win = target == "win64"
    yt_name = "yt-dlp.exe" if is_win else "yt-dlp"
    ff_name = "ffmpeg.exe" if is_win else "ffmpeg"
    fp_name = "ffprobe.exe" if is_win else "ffprobe"

    yt_dest = out_bin_dir / yt_name
    ff_dest = out_bin_dir / ff_name
    fp_dest = out_bin_dir / fp_name

    if force or not yt_dest.is_file():
        _download_file(urls["yt_dlp"], yt_dest)
        _make_executable(yt_dest)
    else:
        print(f"Using cached {yt_dest}")

    if force or not (ff_dest.is_file() and fp_dest.is_file()):
        suffix = ".zip" if is_win else ".tar.xz"
        with tempfile.TemporaryDirectory(prefix="yt_dlp_gui_ffmpeg_") as tmp_dir:
            archive_path = Path(tmp_dir) / f"ffmpeg{suffix}"
            _download_file(urls["ffmpeg_archive"], archive_path)
            if is_win:
                _extract_ffmpeg_from_zip(archive_path, out_bin_dir)
            else:
                _extract_ffmpeg_from_tar_xz(archive_path, out_bin_dir)
    else:
        print(f"Using cached {ff_dest} and {fp_dest}")

    # Verify binaries run on matching host OS
    manifest: dict = {
        "target": target,
        "fetched_at_utc": datetime.now(UTC).isoformat(),
        "sources": urls,
        "binaries": {},
    }
    host_matches = (is_win and sys.platform.startswith("win")) or (
        not is_win and sys.platform.startswith("linux")
    )
    if host_matches:
        yt_ver = _verify_binary(yt_dest, "--version")
        ff_ver = _verify_binary(ff_dest, "-version")
        fp_ver = _verify_binary(fp_dest, "-version")
        manifest["binaries"] = {
            yt_name: yt_ver,
            ff_name: ff_ver,
            fp_name: fp_ver,
        }
        print(f"Verified {yt_name}: {yt_ver}")
        print(f"Verified {ff_name}: {ff_ver}")
        print(f"Verified {fp_name}: {fp_ver}")

    (out_bin_dir / "BUNDLE_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return out_bin_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch bundled yt-dlp + ffmpeg binaries.")
    parser.add_argument(
        "--target",
        choices=sorted(TOOL_URLS.keys()),
        default=detect_target_platform(),
        help="Target platform directory (defaults to current host OS).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if cached vendor binaries already exist.",
    )
    args = parser.parse_args()
    out_dir = fetch_tools(args.target, force=args.force)
    print(f"Bundled vendor binaries ready in: {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
