"""Dedicated CommandBuilder translating DownloadOptions into safe yt-dlp argv lists."""

from __future__ import annotations

import os
import re
import shlex
import sys
from pathlib import Path
from typing import Optional

from yt_dlp_gui.core.models import (
    AudioFormat,
    DownloadOptions,
    QualityPreset,
    VideoContainer,
)

TIMESTAMP_RE = re.compile(r"^\d{1,2}:\d{2}(:\d{2})?(\.\d+)?$")


class CommandBuilderError(ValueError):
    """Raised when user input cannot be safely converted into yt-dlp arguments."""


class CommandBuilder:
    """Constructs safe argument arrays (`list[str]`) for `yt-dlp`."""

    def __init__(
        self,
        yt_dlp_path: Optional[str] = None,
        ffmpeg_path: Optional[str] = None,
    ) -> None:
        self.yt_dlp_path = yt_dlp_path
        self.ffmpeg_path = ffmpeg_path

    def build(
        self,
        options: DownloadOptions,
        url: str,
        *,
        for_internal_runner: bool = False,
        display_binary: bool = False,
    ) -> list[str]:
        """Build a `list[str]` command array for executing `yt-dlp`.

        Args:
            options: Configured download options from the UI.
            url: Target video or playlist URL.
            for_internal_runner: When True, appends `--newline` so progress lines flush reliably.
            display_binary: When True, uses short `"yt-dlp"` if executable wasn't explicitly overridden.
        """
        binary = self.yt_dlp_path or "yt-dlp"
        if display_binary and binary == "yt-dlp":
            binary = "yt-dlp"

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

        # 5. Browser cookies
        cookie_browser = options.cookies_browser.cli_value
        if cookie_browser:
            cmd.extend(["--cookies-from-browser", cookie_browser])

        # 6. Subtitles
        if options.embed_subtitles or options.save_srt_subtitles:
            cmd.extend(["--write-subs", "--write-auto-subs", "--sub-langs", "en.*"])
            if options.embed_subtitles:
                cmd.append("--embed-subs")
            if options.save_srt_subtitles:
                cmd.extend(["--convert-subs", "srt"])

        # 7. Metadata & Artwork
        if options.embed_thumbnail:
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
        if raw_flags:
            try:
                extra = shlex.split(raw_flags)
            except ValueError as exc:
                raise CommandBuilderError(f"Invalid Custom Raw Flags syntax: {exc}") from exc
            cmd.extend(extra)

        # 14. Target URL (use `--` separator if URL could look like a flag, otherwise append cleanly)
        cleaned_url = url.strip()
        if cleaned_url:
            if cleaned_url.startswith("-"):
                cmd.append("--")
            cmd.append(cleaned_url)

        return cmd

    def format_preview(self, options: DownloadOptions, url: str = "") -> str:
        """Render a human-readable, copyable shell command preview."""
        placeholder_url = url.strip() or "<URL>"
        try:
            args = self.build(options, placeholder_url, for_internal_runner=False)
        except CommandBuilderError as exc:
            return f"# {exc}"
        return format_command_for_display(args)

    @staticmethod
    def _build_format_args(options: DownloadOptions) -> list[str]:
        if options.is_audio_mode:
            if options.audio_format is AudioFormat.MP3:
                return ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
            if options.audio_format is AudioFormat.M4A:
                return ["-f", "ba[ext=m4a]/ba/b", "-x", "--audio-format", "m4a", "--audio-quality", "0"]
            if options.audio_format is AudioFormat.FLAC:
                return ["-x", "--audio-format", "flac", "--audio-quality", "0"]
            if options.audio_format is AudioFormat.OPUS:
                return ["-x", "--audio-format", "opus", "--audio-quality", "0"]
            if options.audio_format is AudioFormat.WAV:
                return ["-x", "--audio-format", "wav", "--audio-quality", "0"]
            return ["-x", "--audio-format", "mp3", "--audio-quality", "0"]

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

        if container is VideoContainer.WEBM:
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

        return ["-f", "bv*+ba/b"]

    @staticmethod
    def _build_download_section(start: str, end: str) -> Optional[str]:
        s = start.strip()
        e = end.strip()
        if not s and not e:
            return None
        if s and not TIMESTAMP_RE.match(s):
            raise CommandBuilderError(
                f"Invalid Start Time '{s}'. Expected format HH:MM:SS or MM:SS."
            )
        if e and not TIMESTAMP_RE.match(e):
            raise CommandBuilderError(
                f"Invalid End Time '{e}'. Expected format HH:MM:SS or MM:SS."
            )
        start_val = s or "00:00:00"
        end_val = e or "inf"
        return f"*{start_val}-{end_val}"

    @staticmethod
    def _resolve_archive_path(output_dir: str) -> str:
        if output_dir:
            return str(Path(output_dir) / "archive.txt")
        return "archive.txt"


def format_command_for_display(args: list[str], platform_name: Optional[str] = None) -> str:
    """Format an argument array into a copyable shell command string."""
    plat = platform_name or sys.platform
    if plat.startswith("win"):
        # Double-quote args containing spaces or shell metacharacters for Windows readability
        parts: list[str] = []
        for arg in args:
            if not arg or any(ch in arg for ch in ' \t"&|<>^()%'):
                escaped = arg.replace('"', '\\"')
                parts.append(f'"{escaped}"')
            else:
                parts.append(arg)
        return " ".join(parts)
    return shlex.join(args)
