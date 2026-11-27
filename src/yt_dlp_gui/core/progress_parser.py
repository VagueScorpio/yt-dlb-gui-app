"""Real-time stdout parser for yt-dlp progress, phase, and title detection."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# Examples:
# [download]  42.3% of   15.20MiB at    2.45MiB/s ETA 00:03
# [download] 100% of   15.20MiB in 00:00:06 at 2.45MiB/s
# [download]  12.5% of ~  45.00MiB at  Unknown speed ETA Unknown
PROGRESS_RE = re.compile(
    r"\[download\]\s+(?P<percent>\d+(?:\.\d+)?)%\s+of\s+~?\s*(?P<size>\S+)"
    r"(?:.*?\bat\s+(?P<speed>\S+(?:\s+speed)?))?"
    r"(?:.*?\bETA\s+(?P<eta>\S+))?"
)

DESTINATION_RE = re.compile(r"^\[download\]\s+Destination:\s+(?P<path>.+)$")
ALREADY_DOWNLOADED_RE = re.compile(
    r"^\[download\]\s+(?P<path>.+?)\s+has already been downloaded"
)
MERGER_RE = re.compile(r'^\[Merger\]\s+Merging formats into\s+"(?P<path>.+)"')
EXTRACT_AUDIO_RE = re.compile(r"^\[ExtractAudio\]\s+Destination:\s+(?P<path>.+)$")
PLAYLIST_ITEM_RE = re.compile(
    r"^\[download\]\s+Downloading item\s+(?P<index>\d+)\s+of\s+(?P<total>\d+)"
)


@dataclass
class ProgressEvent:
    """Structured event parsed from a single yt-dlp output line."""

    percent: Optional[float] = None
    speed: Optional[str] = None
    eta: Optional[str] = None
    size: Optional[str] = None
    phase: Optional[str] = None
    detected_title: Optional[str] = None
    detail: Optional[str] = None


def _title_from_path(raw_path: str) -> str:
    """Derive a clean display title from an output file path."""
    name = Path(raw_path.strip().strip('"')).name
    # Strip trailing format suffix like .f137.mp4 or .mp4
    stem = re.sub(r"\.f\d+\.[^.]+$", "", name)
    if stem == name:
        stem = Path(name).stem
    return stem.strip() or name


def parse_yt_dlp_line(line: str) -> Optional[ProgressEvent]:
    """Parse a line of yt-dlp output into a ProgressEvent if it carries status info."""
    stripped = line.strip()
    if not stripped:
        return None

    m = PROGRESS_RE.search(stripped)
    if m:
        percent = min(100.0, max(0.0, float(m.group("percent"))))
        size = m.group("size")
        speed = m.group("speed")
        eta = m.group("eta")
        parts = [f"{percent:.1f}%"]
        if size:
            parts.append(f"of {size}")
        if speed:
            parts.append(f"at {speed}")
        if eta:
            parts.append(f"ETA {eta}")
        return ProgressEvent(
            percent=percent,
            size=size,
            speed=speed,
            eta=eta,
            phase="Downloading",
            detail=" ".join(parts),
        )

    m = DESTINATION_RE.match(stripped)
    if m:
        title = _title_from_path(m.group("path"))
        return ProgressEvent(
            phase="Downloading",
            detected_title=title,
            detail=f"Downloading: {title}",
        )

    m = ALREADY_DOWNLOADED_RE.match(stripped)
    if m:
        title = _title_from_path(m.group("path"))
        return ProgressEvent(
            percent=100.0,
            phase="Already downloaded",
            detected_title=title,
            detail="Already downloaded",
        )

    m = MERGER_RE.match(stripped)
    if m:
        title = _title_from_path(m.group("path"))
        return ProgressEvent(
            percent=99.0,
            phase="Merging",
            detected_title=title,
            detail="Merging audio & video...",
        )

    m = EXTRACT_AUDIO_RE.match(stripped)
    if m:
        title = _title_from_path(m.group("path"))
        return ProgressEvent(
            percent=99.0,
            phase="Extracting Audio",
            detected_title=title,
            detail="Extracting audio...",
        )

    m = PLAYLIST_ITEM_RE.match(stripped)
    if m:
        return ProgressEvent(
            phase="Playlist",
            detail=f"Playlist item {m.group('index')} of {m.group('total')}",
        )

    if stripped.startswith("[EmbedThumbnail]"):
        return ProgressEvent(phase="Post-processing", detail="Embedding thumbnail...")
    if stripped.startswith("[Metadata]"):
        return ProgressEvent(phase="Post-processing", detail="Embedding metadata...")
    if stripped.startswith("[SponsorBlock]"):
        return ProgressEvent(phase="Post-processing", detail="Applying SponsorBlock...")
    if stripped.startswith("[SubtitlesConvertor]") or stripped.startswith("[EmbedSubtitle]"):
        return ProgressEvent(phase="Post-processing", detail="Processing subtitles...")

    return None
