#!/usr/bin/env python3
"""Fetch official standalone yt-dlp, ffmpeg, and ffprobe binaries for bundling.

Downloads zero-dependency binaries into `packaging/vendor/<platform>/bin/`:
  - Windows x64 (`win64`): official `yt-dlp.exe` + BtbN static `ffmpeg.exe` & `ffprobe.exe`
  - Linux x64 (`linux64`): official standalone `yt-dlp_linux` (no Python required!)
    + BtbN static `ffmpeg` & `ffprobe`
"""

from __future__ import annotations

import argparse
import hashlib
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
        "yt_dlp_sha256": "https://github.com/yt-dlp/yt-dlp/releases/latest/download/SHA2-256SUMS",
        "yt_dlp_asset": "yt-dlp.exe",
        "ffmpeg_archive": (
            "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
            "ffmpeg-master-latest-win64-gpl.zip"
        ),
        "ffmpeg_sha256": (
            "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/checksums.sha256"
        ),
        "ffmpeg_asset": "ffmpeg-master-latest-win64-gpl.zip",
    },
    "linux64": {
        "yt_dlp": "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux",
        "yt_dlp_sha256": "https://github.com/yt-dlp/yt-dlp/releases/latest/download/SHA2-256SUMS",
        "yt_dlp_asset": "yt-dlp_linux",
        "ffmpeg_archive": (
            "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"
            "ffmpeg-master-latest-linux64-gpl.tar.xz"
        ),
        "ffmpeg_sha256": (
            "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/checksums.sha256"
        ),
        "ffmpeg_asset": "ffmpeg-master-latest-linux64-gpl.tar.xz",
    },
}


def detect_target_platform() -> str:
    if sys.platform.startswith("win"):
        return "win64"
    if sys.platform.startswith("linux"):
        return "linux64"
    raise SystemExit(f"Unsupported host platform for bundled standalone builds: {sys.platform}")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest().lower()


def _parse_sha256_manifest(manifest_text: str, expected_asset_name: str) -> str:
    """Extract the SHA-256 hex digest for `expected_asset_name` from a standard sha256sum file."""
    target_lower = expected_asset_name.lower()
    for raw_line in manifest_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            continue
        checksum, raw_name = parts[0].lower(), parts[1].strip()
        if len(checksum) != 64 or any(c not in "0123456789abcdef" for c in checksum):
            continue
        # Strip optional leading '*' (binary mode indicator) or './'
        clean_name = raw_name.lstrip("*").strip()
        if Path(clean_name).name.lower() == target_lower:
            return checksum
    raise RuntimeError(f"Checksum entry for '{expected_asset_name}' not found in SHA-256 manifest.")


def _fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "yt-dlp-gui-standalone-builder/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _download_file(url: str, dest: Path, *, expected_sha256: str | None = None) -> str:
    print(f"Downloading {url} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "yt-dlp-gui-standalone-builder/1.0"})
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{dest.name}.", suffix=".part", dir=str(dest.parent)
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        digest = hashlib.sha256()
        bytes_written = 0
        with urllib.request.urlopen(req, timeout=180) as resp, tmp_path.open("wb") as out:
            content_length_raw = resp.headers.get("Content-Length")
            expected_len: int | None = None
            if content_length_raw and content_length_raw.strip().isdigit():
                expected_len = int(content_length_raw.strip())
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                digest.update(chunk)
                bytes_written += len(chunk)
        if expected_len is not None and bytes_written != expected_len:
            raise RuntimeError(
                f"Truncated download for {url}: got {bytes_written} bytes, expected {expected_len}."
            )
        actual_sha256 = digest.hexdigest().lower()
        if expected_sha256 is not None and actual_sha256 != expected_sha256.lower():
            raise RuntimeError(
                f"SHA-256 mismatch for {dest.name}: expected {expected_sha256.lower()}, "
                f"got {actual_sha256}."
            )
        os.replace(tmp_path, dest)
        return actual_sha256
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _make_executable(path: Path) -> None:
    if not sys.platform.startswith("win"):
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _atomic_write_stream(src_stream, target: Path, *, make_exec: bool = False) -> None:
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with tmp_path.open("wb") as dst:
            shutil.copyfileobj(src_stream, dst, length=1024 * 1024)
        if make_exec:
            _make_executable(tmp_path)
        os.replace(tmp_path, target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _extract_ffmpeg_from_zip(archive: Path, out_bin_dir: Path) -> list[Path]:
    extracted: list[Path] = []
    wanted = {"ffmpeg.exe", "ffprobe.exe"}
    with zipfile.ZipFile(archive, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member_lower = Path(info.filename).name.lower()
            if member_lower in wanted:
                target = out_bin_dir / member_lower
                with zf.open(info, "r") as src:
                    _atomic_write_stream(src, target, make_exec=False)
                extracted.append(target)
                wanted.discard(member_lower)
    if wanted:
        for partial in extracted:
            partial.unlink(missing_ok=True)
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
                with src:
                    _atomic_write_stream(src, target, make_exec=True)
                extracted.append(target)
                wanted.discard(member_name)
    if wanted:
        for partial in extracted:
            partial.unlink(missing_ok=True)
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
        yt_sums = _fetch_text(urls["yt_dlp_sha256"])
        expected_yt_sha = _parse_sha256_manifest(yt_sums, urls["yt_dlp_asset"])
        _download_file(urls["yt_dlp"], yt_dest, expected_sha256=expected_yt_sha)
        _make_executable(yt_dest)
        print(f"Verified SHA-256 for {yt_name}: {expected_yt_sha}")
    else:
        print(f"Using cached {yt_dest}")

    if force or not (ff_dest.is_file() and fp_dest.is_file()):
        ff_sums = _fetch_text(urls["ffmpeg_sha256"])
        expected_ff_sha = _parse_sha256_manifest(ff_sums, urls["ffmpeg_asset"])
        suffix = ".zip" if is_win else ".tar.xz"
        with tempfile.TemporaryDirectory(prefix="yt_dlp_gui_ffmpeg_") as tmp_dir:
            archive_path = Path(tmp_dir) / f"ffmpeg{suffix}"
            _download_file(urls["ffmpeg_archive"], archive_path, expected_sha256=expected_ff_sha)
            print(f"Verified SHA-256 for {urls['ffmpeg_asset']}: {expected_ff_sha}")
            if is_win:
                _extract_ffmpeg_from_zip(archive_path, out_bin_dir)
            else:
                _extract_ffmpeg_from_tar_xz(archive_path, out_bin_dir)
    else:
        print(f"Using cached {ff_dest} and {fp_dest}")

    # Verify binaries run on matching host OS and record SHA-256 digests
    manifest: dict = {
        "target": target,
        "fetched_at_utc": datetime.now(UTC).isoformat(),
        "sources": {
            "yt_dlp": urls["yt_dlp"],
            "ffmpeg_archive": urls["ffmpeg_archive"],
        },
        "binaries": {},
        "sha256": {
            yt_name: _sha256_file(yt_dest),
            ff_name: _sha256_file(ff_dest),
            fp_name: _sha256_file(fp_dest),
        },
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

    manifest_path = out_bin_dir / "BUNDLE_MANIFEST.json"
    fd, tmp_manifest = tempfile.mkstemp(
        prefix=".BUNDLE_MANIFEST.", suffix=".tmp", dir=str(out_bin_dir)
    )
    os.close(fd)
    tmp_manifest_path = Path(tmp_manifest)
    try:
        tmp_manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        os.replace(tmp_manifest_path, manifest_path)
    except Exception:
        tmp_manifest_path.unlink(missing_ok=True)
        raise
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
