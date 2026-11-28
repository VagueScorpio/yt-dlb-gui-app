"""Dedicated CommandBuilder translating DownloadOptions into safe yt-dlp argv lists."""

from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path

from yt_dlp_gui.core.models import (
    AudioFormat,
    DownloadOptions,
    VideoContainer,
)

TIMESTAMP_RE = re.compile(r"^(?:(?P<h>\d{1,3}):)?(?P<m>\d{1,2}):(?P<s>\d{2})(?P<frac>\.\d+)?$")
_WIN_DISPLAY_META = set(' \t"&|<>^()%;!$')


class CommandBuilderError(ValueError):
    """Raised when user input cannot be safely converted into yt-dlp arguments."""


def tokenize_cli_flags(raw_flags: str, *, platform_name: str | None = None) -> list[str]:
    """Tokenize user-supplied CLI flags while preserving Windows backslash paths."""
    plat = platform_name or sys.platform
    is_win = plat.startswith("win")
    try:
        tokens = shlex.split(raw_flags, posix=not is_win)
    except ValueError as exc:
        raise CommandBuilderError(f"Invalid Custom Raw Flags syntax: {exc}") from exc

    if not is_win:
        return tokens

    # With posix=False, shlex keeps outer matching quotes on tokens; strip them cleanly.
    cleaned: list[str] = []
    for tok in tokens:
        if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ('"', "'"):
            cleaned.append(tok[1:-1])
        else:
            cleaned.append(tok)
    return cleaned


def _parse_timestamp_seconds(value: str, label: str) -> float:
    """Validate HH:MM:SS / MM:SS timestamp with real minute/second bounds and return seconds."""
    match = TIMESTAMP_RE.match(value)
    if not match:
        raise CommandBuilderError(
            f"Invalid {label} '{value}'. Expected format HH:MM:SS or MM:SS."
        )
    hours = int(match.group("h") or 0)
    minutes = int(match.group("m"))
    seconds = int(match.group("s"))
    frac = float(match.group("frac") or 0.0)
    if minutes >= 60 or seconds >= 60:
        raise CommandBuilderError(
            f"Invalid {label} '{value}'. Minutes and seconds must be below 60."
        )
    return hours * 3600 + minutes * 60 + seconds + frac


class CommandBuilder:
    """Constructs safe argument arrays (`list[str]`) for `yt-dlp`."""

    def __init__(
        self,
        yt_dlp_path: str | None = None,
        ffmpeg_path: str | None = None,
        platform_name: str | None = None,
    ) -> None:
        self.yt_dlp_path = yt_dlp_path
        self.ffmpeg_path = ffmpeg_path
        self.platform_name = platform_name

    def build(
        self,
        options: DownloadOptions,
        url: str,
        *,
        for_internal_runner: bool = False,
    ) -> list[str]:
        """Build a `list[str]` command array for executing `yt-dlp`.

        Args:
            options: Configured download options from the UI.
            url: Target video or playlist URL.
            for_internal_runner: When True, appends `--newline` so progress lines flush reliably.
        """
        binary = self.yt_dlp_path or "yt-dlp"
        cmd: list[str] = [binary]

        # 1. Global config handling (--ignore-config enabled by default unless user enables system config)
        if not options.use_system_config:
            cmd.append("--ignore-config")

        # 2. Explicit ffmpeg location if provided
        if self.ffmpeg_path:
            cmd.extend(["--ffmpeg-location", self.ffmpeg_path])

        # 3. Output directory & filename template
        output_dir = options.output_dir.strip()
        if output_dir:
            cmd.extend(["-P", output_dir])
        cmd.extend(["-o", options.effective_filename_template])

        # 4. Format & Quality mapping
        cmd.extend(self._build_format_args(options))

        # 5. Browser / File cookies (social media permissions & age-restriction bypass)
        cookies_file = options.cookies_file.strip()
        if cookies_file:
            cmd.extend(["--cookies", cookies_file])
        else:
            cookie_browser = options.cookies_browser.cli_value
            if cookie_browser:
                profile = options.cookies_browser_profile.strip()
                cookie_spec = f"{cookie_browser}:{profile}" if profile else cookie_browser
                cmd.extend(["--cookies-from-browser", cookie_spec])

        # 6. Subtitles
        if options.embed_subtitles or options.save_srt_subtitles:
            cmd.extend(["--write-subs", "--write-auto-subs", "--sub-langs", "en.*"])
            if options.embed_subtitles:
                cmd.append("--embed-subs")
            if options.save_srt_subtitles:
                cmd.extend(["--convert-subs", "srt"])

        # 7. Metadata & Artwork (skip --embed-thumbnail for WAV/WebM, which yt-dlp rejects)
        if options.embed_thumbnail and self._supports_thumbnail_embedding(options):
            cmd.append("--embed-thumbnail")
        if options.embed_metadata:
            cmd.append("--embed-metadata")

        # 8. SponsorBlock
        sb_value = options.sponsorblock.cli_value
        if sb_value:
            cmd.extend(["--sponsorblock-remove", sb_value])

        # 9. Clip / Timestamp trimming (--download-sections)
        section_spec = self._build_download_section(options.clip_start, options.clip_end)
        if section_spec:
            cmd.extend(["--download-sections", section_spec])

        # 10. Playlist controls
        if options.allow_playlist:
            cmd.append("--yes-playlist")
            playlist_range = options.playlist_range.strip()
            if playlist_range:
                cmd.extend(["-I", playlist_range])
        else:
            cmd.append("--no-playlist")

        # 11. Download archive
        if options.use_download_archive:
            archive_path = self._resolve_archive_path(output_dir)
            cmd.extend(["--download-archive", archive_path])

        # 12. Internal runner progress formatting
        if for_internal_runner:
            cmd.append("--newline")

        # 13. Custom raw flags (safely tokenized)
        raw_flags = options.custom_raw_flags.strip()
        extra: list[str] = []
        if raw_flags:
            extra = tokenize_cli_flags(raw_flags, platform_name=self.platform_name)
            cmd.extend(extra)

        # 14. Target URL (use `--` separator if URL starts with `-` unless custom flags already open/end with `--`)
        cleaned_url = url.strip()
        if cleaned_url:
            if cleaned_url.startswith("-") and not (
                extra and (extra[0] == "--" or extra[-1] == "--")
            ):
                cmd.append("--")
            cmd.append(cleaned_url)

        for arg in cmd:
            if any(ch in arg for ch in ("\x00", "\r", "\n")):
                raise CommandBuilderError(
                    "Command arguments cannot contain newline or NUL control characters."
                )

        return cmd

    def format_preview(self, options: DownloadOptions, url: str = "") -> str:
        """Render a human-readable, copyable shell command preview."""
        placeholder_url = url.strip() or "<URL>"
        try:
            args = self.build(options, placeholder_url, for_internal_runner=False)
        except CommandBuilderError as exc:
            return f"# {exc}"
        return format_command_for_display(args, platform_name=self.platform_name)

    @staticmethod
    def _supports_thumbnail_embedding(options: DownloadOptions) -> bool:
        if options.is_audio_mode:
            return options.audio_format is not AudioFormat.WAV
        return options.video_container is not VideoContainer.WEBM

    @staticmethod
    def _build_format_args(options: DownloadOptions) -> list[str]:
        if options.is_audio_mode:
            if options.audio_format is AudioFormat.MP3:
                return ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
            if options.audio_format is AudioFormat.M4A:
                return [
                    "-f",
                    "ba[ext=m4a]/ba/b",
                    "-x",
                    "--audio-format",
                    "m4a",
                    "--audio-quality",
                    "0",
                ]
            if options.audio_format is AudioFormat.FLAC:
                return ["-x", "--audio-format", "flac", "--audio-quality", "0"]
            if options.audio_format is AudioFormat.OPUS:
                return ["-x", "--audio-format", "opus", "--audio-quality", "0"]
            return ["-x", "--audio-format", "wav", "--audio-quality", "0"]

        # Video mode
        max_h = options.quality.max_height
        container = options.video_container

        if container is VideoContainer.MP4:
            if max_h is not None:
                fmt = (
                    f"bv*[height<={max_h}][ext=mp4]+ba[ext=m4a]/"
                    f"b[height<={max_h}][ext=mp4]/"
                    f"bv*[height<={max_h}]+ba/"
                    f"b[height<={max_h}]"
                )
            else:
                fmt = "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b"
            return ["-f", fmt, "--merge-output-format", "mp4"]

        if container is VideoContainer.NATIVE:
            if max_h is not None:
                fmt = f"bv*[height<={max_h}]+ba/b[height<={max_h}]"
            else:
                fmt = "bv*+ba/b"
            return ["-f", fmt]

        if container is VideoContainer.MKV:
            if max_h is not None:
                fmt = f"bv*[height<={max_h}]+ba/b[height<={max_h}]"
            else:
                fmt = "bv*+ba/b"
            return ["-f", fmt, "--merge-output-format", "mkv"]

        # VideoContainer.WEBM
        if max_h is not None:
            fmt = (
                f"bv*[height<={max_h}][ext=webm]+ba[ext=webm]/"
                f"b[height<={max_h}][ext=webm]/"
                f"bv*[height<={max_h}]+ba/"
                f"b[height<={max_h}]"
            )
        else:
            fmt = "bv*[ext=webm]+ba[ext=webm]/b[ext=webm]/bv*+ba/b"
        return ["-f", fmt, "--merge-output-format", "webm"]

    @staticmethod
    def _build_download_section(start: str, end: str) -> str | None:
        s = start.strip()
        e = end.strip()
        if not s and not e:
            return None
        start_sec = _parse_timestamp_seconds(s, "Start Time") if s else None
        end_sec = _parse_timestamp_seconds(e, "End Time") if e else None
        effective_start = start_sec if start_sec is not None else 0.0
        if end_sec is not None and effective_start >= end_sec:
            raise CommandBuilderError(
                f"Start Time ({s or '00:00:00'}) must be earlier than End Time ({e})."
            )
        start_val = s or "00:00:00"
        end_val = e or "inf"
        return f"*{start_val}-{end_val}"

    @staticmethod
    def _resolve_archive_path(output_dir: str) -> str:
        if output_dir:
            return str(Path(output_dir) / "archive.txt")
        return "archive.txt"


def _quote_windows_display_arg(arg: str) -> str:
    """Quote an argument for Windows CommandLineToArgvW / terminal display."""
    needs_quotes = not arg or any(ch in _WIN_DISPLAY_META for ch in arg)
    if not needs_quotes:
        return arg

    # Follow Windows CRT CommandLineToArgvW backslash-doubling rules before `"` and end quote
    out: list[str] = ['"']
    bs_count = 0
    for ch in arg:
        if ch == "\\":
            bs_count += 1
        elif ch == '"':
            out.append("\\" * (bs_count * 2 + 1))
            out.append('"')
            bs_count = 0
        else:
            if bs_count:
                out.append("\\" * bs_count)
                bs_count = 0
            out.append(ch)
    if bs_count:
        out.append("\\" * (bs_count * 2))
    out.append('"')
    return "".join(out)


def format_command_for_display(args: list[str], platform_name: str | None = None) -> str:
    """Format an argument array into a copyable shell command string."""
    plat = platform_name or sys.platform
    if plat.startswith("win"):
        return " ".join(_quote_windows_display_arg(arg) for arg in args)
    return shlex.join(args)
