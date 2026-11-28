"""Real-time stdout parser for yt-dlp progress, phase, and title detection."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Examples:
# [download]  42.3% of   15.20MiB at    2.45MiB/s ETA 00:03
# [download] 100% of   15.20MiB in 00:00:06 at 2.45MiB/s
# [download]  12.5% of ~  45.00MiB at  Unknown speed ETA Unknown
# [download]  12.5% of ~  45.00MiB at  Unknown B/s ETA Unknown
PROGRESS_RE = re.compile(
    r"^\[download\]\s+(?P<percent>\d+(?:\.\d+)?)%\s+of\s+~?\s*(?P<size>\S+)"
    r"(?:.*?\bat\s+(?P<speed>\S+(?:\s+(?:speed|B/s))?))?"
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
_FORMAT_SUFFIX_RE = re.compile(r"\.f(?:hls-)?\d+(?:-[A-Za-z0-9_]+)?\.[^.]+$")


_PATH_EVENT_RULES: tuple[tuple[re.Pattern[str], float | None, str, str | None], ...] = (
    (DESTINATION_RE, None, "Downloading", None),
    (ALREADY_DOWNLOADED_RE, 100.0, "Already downloaded", "Already downloaded"),
    (MERGER_RE, 99.0, "Merging", "Merging audio & video..."),
    (EXTRACT_AUDIO_RE, 99.0, "Extracting Audio", "Extracting audio..."),
)

_POSTPROC_PREFIXES: tuple[tuple[str | tuple[str, ...], str], ...] = (
    ("[EmbedThumbnail]", "Embedding thumbnail..."),
    ("[Metadata]", "Embedding metadata..."),
    ("[SponsorBlock]", "Applying SponsorBlock..."),
    (("[SubtitlesConvertor]", "[EmbedSubtitle]"), "Processing subtitles..."),
)


@dataclass
class ProgressEvent:
    """Structured event parsed from a single yt-dlp output line."""

    percent: float | None = None
    speed: str | None = None
    eta: str | None = None
    size: str | None = None
    phase: str | None = None
    detected_title: str | None = None
    detail: str | None = None


def _title_from_path(raw_path: str) -> str:
    """Derive a clean display title from an output file path."""
    name = Path(raw_path.strip().strip('"')).name
    # Strip trailing format suffix like .f137.mp4, .f251-drc.webm, .fhls-1080.mp4, or .mp4
    stem = _FORMAT_SUFFIX_RE.sub("", name)
    if stem == name:
        stem = Path(name).stem
    return stem.strip() or name


def parse_yt_dlp_line(line: str) -> ProgressEvent | None:
    """Parse a line of yt-dlp output into a ProgressEvent if it carries status info."""
    stripped = line.strip()
    if not stripped:
        return None

    m = PROGRESS_RE.match(stripped)
    if m:
        percent = min(100.0, max(0.0, float(m.group("percent"))))
        size, speed, eta = m.group("size"), m.group("speed"), m.group("eta")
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

    for pattern, rule_percent, phase, detail in _PATH_EVENT_RULES:
        m = pattern.match(stripped)
        if m:
            title = _title_from_path(m.group("path"))
            return ProgressEvent(
                percent=rule_percent,
                phase=phase,
                detected_title=title,
                detail=detail if detail is not None else f"Downloading: {title}",
            )

    m = PLAYLIST_ITEM_RE.match(stripped)
    if m:
        return ProgressEvent(
            phase="Playlist",
            detail=f"Playlist item {m.group('index')} of {m.group('total')}",
        )

    for prefix, detail in _POSTPROC_PREFIXES:
        if stripped.startswith(prefix):
            return ProgressEvent(phase="Post-processing", detail=detail)

    return None
