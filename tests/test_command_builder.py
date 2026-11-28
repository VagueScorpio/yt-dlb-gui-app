"""Unit tests for CommandBuilder exact flag mapping."""

from __future__ import annotations

from pathlib import Path

import pytest

from yt_dlp_gui.core.command_builder import (
    CommandBuilder,
    CommandBuilderError,
    format_command_for_display,
)
from yt_dlp_gui.core.models import (
    AudioFormat,
    BrowserCookieSource,
    DownloadOptions,
    FilenameTemplatePreset,
    QualityPreset,
    SponsorBlockMode,
    VideoContainer,
)

SAMPLE_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def test_default_720p_mp4_exact_mapping() -> None:
    builder = CommandBuilder()
    opts = DownloadOptions(output_dir="/tmp/videos")
    cmd = builder.build(opts, SAMPLE_URL)

    assert cmd[0] == "yt-dlp"
    assert "--ignore-config" in cmd
    assert ["-P", "/tmp/videos"] == cmd[cmd.index("-P") : cmd.index("-P") + 2]
    assert ["-o", "%(title)s.%(ext)s"] == cmd[cmd.index("-o") : cmd.index("-o") + 2]

    f_idx = cmd.index("-f")
    assert cmd[f_idx + 1] == (
        "bv*[height<=720][ext=mp4]+ba[ext=m4a]/"
        "b[height<=720][ext=mp4]/"
        "bv*[height<=720]+ba/"
        "b[height<=720]"
    )
    m_idx = cmd.index("--merge-output-format")
    assert cmd[m_idx + 1] == "mp4"
    assert "--embed-thumbnail" in cmd
    assert "--embed-metadata" in cmd
    assert "--no-playlist" in cmd
    assert cmd[-1] == SAMPLE_URL


@pytest.mark.parametrize(
    ("preset", "expected_height"),
    [
        (QualityPreset.P2160, 2160),
        (QualityPreset.P1440, 1440),
        (QualityPreset.P1080, 1080),
        (QualityPreset.P720, 720),
        (QualityPreset.P480, 480),
        (QualityPreset.P360, 360),
    ],
)
def test_resolution_scaling_mp4_and_native(preset: QualityPreset, expected_height: int) -> None:
    builder = CommandBuilder()

    mp4_cmd = builder.build(
        DownloadOptions(quality=preset, video_container=VideoContainer.MP4),
        SAMPLE_URL,
    )
    assert f"height<={expected_height}" in mp4_cmd[mp4_cmd.index("-f") + 1]
    assert "--merge-output-format" in mp4_cmd

    native_cmd = builder.build(
        DownloadOptions(quality=preset, video_container=VideoContainer.NATIVE),
        SAMPLE_URL,
    )
    assert native_cmd[native_cmd.index("-f") + 1] == (
        f"bv*[height<={expected_height}]+ba/b[height<={expected_height}]"
    )
    assert "--merge-output-format" not in native_cmd


def test_best_available_no_cap_and_containers() -> None:
    builder = CommandBuilder()

    best_mp4 = builder.build(
        DownloadOptions(quality=QualityPreset.BEST, video_container=VideoContainer.MP4),
        SAMPLE_URL,
    )
    assert "height<=" not in best_mp4[best_mp4.index("-f") + 1]
    assert best_mp4[best_mp4.index("--merge-output-format") + 1] == "mp4"

    mkv_cmd = builder.build(
        DownloadOptions(quality=QualityPreset.P1080, video_container=VideoContainer.MKV),
        SAMPLE_URL,
    )
    assert mkv_cmd[mkv_cmd.index("--merge-output-format") + 1] == "mkv"
    assert "--embed-thumbnail" in mkv_cmd

    webm_cmd = builder.build(
        DownloadOptions(quality=QualityPreset.P1080, video_container=VideoContainer.WEBM),
        SAMPLE_URL,
    )
    assert webm_cmd[webm_cmd.index("--merge-output-format") + 1] == "webm"
    assert "[ext=webm]" in webm_cmd[webm_cmd.index("-f") + 1]
    # WebM does not support embedded thumbnails in yt-dlp (F-009)
    assert "--embed-thumbnail" not in webm_cmd


@pytest.mark.parametrize(
    ("audio_fmt", "expected_cli", "supports_thumb"),
    [
        (AudioFormat.MP3, "mp3", True),
        (AudioFormat.M4A, "m4a", True),
        (AudioFormat.FLAC, "flac", True),
        (AudioFormat.OPUS, "opus", True),
        (AudioFormat.WAV, "wav", False),
    ],
)
def test_audio_mode_formats(
    audio_fmt: AudioFormat, expected_cli: str, supports_thumb: bool
) -> None:
    builder = CommandBuilder()
    cmd = builder.build(
        DownloadOptions(quality=QualityPreset.AUDIO_ONLY, audio_format=audio_fmt),
        SAMPLE_URL,
    )
    assert "-x" in cmd
    assert cmd[cmd.index("--audio-format") + 1] == expected_cli
    assert cmd[cmd.index("--audio-quality") + 1] == "0"
    assert "--merge-output-format" not in cmd
    assert ("--embed-thumbnail" in cmd) is supports_thumb


def test_advanced_flags_mapping() -> None:
    builder = CommandBuilder(yt_dlp_path="/usr/local/bin/yt-dlp", ffmpeg_path="/usr/bin/ffmpeg")
    opts = DownloadOptions(
        output_dir="/downloads",
        filename_preset=FilenameTemplatePreset.UPLOADER_TITLE,
        use_system_config=True,
        cookies_browser=BrowserCookieSource.FIREFOX,
        embed_subtitles=True,
        save_srt_subtitles=True,
        embed_thumbnail=False,
        embed_metadata=True,
        sponsorblock=SponsorBlockMode.REMOVE_ALL,
        clip_start="00:01:15",
        clip_end="00:03:45",
        allow_playlist=True,
        playlist_range="1:5,8",
        use_download_archive=True,
        custom_raw_flags='--limit-rate 4M --user-agent "Custom Agent"',
    )
    cmd = builder.build(opts, SAMPLE_URL, for_internal_runner=True)

    assert cmd[0] == "/usr/local/bin/yt-dlp"
    assert "--ignore-config" not in cmd
    assert cmd[cmd.index("--ffmpeg-location") + 1] == "/usr/bin/ffmpeg"
    assert cmd[cmd.index("-o") + 1] == "%(uploader)s - %(title).80s.%(ext)s"
    assert cmd[cmd.index("--cookies-from-browser") + 1] == "firefox"
    assert cmd.count("--write-subs") == 1
    assert "--write-auto-subs" in cmd
    assert cmd[cmd.index("--sub-langs") + 1] == "en.*"
    assert "--embed-subs" in cmd
    assert cmd[cmd.index("--convert-subs") + 1] == "srt"
    assert "--embed-thumbnail" not in cmd
    assert "--embed-metadata" in cmd
    assert cmd[cmd.index("--sponsorblock-remove") + 1] == "all"
    assert cmd[cmd.index("--download-sections") + 1] == "*00:01:15-00:03:45"
    assert "--yes-playlist" in cmd
    assert "--no-playlist" not in cmd
    assert cmd[cmd.index("-I") + 1] == "1:5,8"
    assert cmd[cmd.index("--download-archive") + 1] == str(Path("/downloads") / "archive.txt")
    assert "--newline" in cmd
    assert "--limit-rate" in cmd
    assert "Custom Agent" in cmd


def test_custom_filename_template_and_invalid_inputs() -> None:
    builder = CommandBuilder()
    opts = DownloadOptions(
        filename_preset=FilenameTemplatePreset.CUSTOM,
        custom_filename_template="%(channel)s/%(title)s.%(ext)s",
    )
    cmd = builder.build(opts, SAMPLE_URL)
    assert cmd[cmd.index("-o") + 1] == "%(channel)s/%(title)s.%(ext)s"

    with pytest.raises(CommandBuilderError, match="Invalid Start Time"):
        builder.build(DownloadOptions(clip_start="not-a-time"), SAMPLE_URL)

    with pytest.raises(CommandBuilderError, match="below 60"):
        builder.build(DownloadOptions(clip_start="00:75"), SAMPLE_URL)

    with pytest.raises(CommandBuilderError, match="below 60"):
        builder.build(DownloadOptions(clip_end="01:99:99"), SAMPLE_URL)

    with pytest.raises(CommandBuilderError, match="earlier than End Time"):
        builder.build(DownloadOptions(clip_start="05:00", clip_end="01:00"), SAMPLE_URL)

    with pytest.raises(CommandBuilderError, match="Invalid Custom Raw Flags"):
        builder.build(DownloadOptions(custom_raw_flags='--bad "unclosed'), SAMPLE_URL)


def test_windows_custom_raw_flags_preserve_backslashes() -> None:
    builder = CommandBuilder(platform_name="win32")
    opts = DownloadOptions(
        custom_raw_flags=r'--cookies C:\Users\Alice\cookies.txt --user-agent "My Agent"'
    )
    cmd = builder.build(opts, SAMPLE_URL)
    assert cmd[cmd.index("--cookies") + 1] == r"C:\Users\Alice\cookies.txt"
    assert cmd[cmd.index("--user-agent") + 1] == "My Agent"


def test_windows_display_formatting_doubles_trailing_backslashes() -> None:
    formatted = format_command_for_display(
        ["yt-dlp", "-P", "D:\\My Videos\\", "-f", "bv*[height<=720]+ba", "https://youtu.be/x?a=1&b=2"],
        platform_name="win32",
    )
    assert '"D:\\My Videos\\\\"' in formatted
    assert '"bv*[height<=720]+ba"' in formatted
    assert '"https://youtu.be/x?a=1&b=2"' in formatted


def test_url_starting_with_dash_gets_single_separator() -> None:
    builder = CommandBuilder()
    cmd = builder.build(DownloadOptions(), "-weird-id")
    assert cmd[-2:] == ["--", "-weird-id"]

    # Does not emit duplicate `--` if user already passed trailing `--` in custom_raw_flags
    cmd_dup = builder.build(DownloadOptions(custom_raw_flags="--verbose --"), "-weird-id")
    assert cmd_dup.count("--") == 1
    assert cmd_dup[-2:] == ["--", "-weird-id"]

    # Still emits `--` when `--` appeared earlier as an option value (M-004a)
    cmd_mid = builder.build(
        DownloadOptions(custom_raw_flags="--replace-in-metadata title -- _"),
        "-weird-id",
    )
    assert cmd_mid[-2:] == ["--", "-weird-id"]


def test_preview_renders_placeholder_when_url_blank() -> None:
    builder = CommandBuilder()
    preview = builder.format_preview(DownloadOptions(), "")
    assert "yt-dlp" in preview
    assert "<URL>" in preview


def test_cookie_auth_modes_browser_profile_and_cookies_file() -> None:
    from yt_dlp_gui.core.models import CookieAuthMode

    builder = CommandBuilder()

    # OFF mode suppresses cookies even if a browser/file is remembered in options
    cmd_off = builder.build(
        DownloadOptions(
            cookie_auth_mode=CookieAuthMode.OFF,
            cookies_browser=BrowserCookieSource.FIREFOX,
            cookies_file="/tmp/cookies.txt",
        ),
        SAMPLE_URL,
    )
    assert "--cookies-from-browser" not in cmd_off
    assert "--cookies" not in cmd_off

    # Browser mode with optional profile emits browser:profile
    cmd_prof = builder.build(
        DownloadOptions(
            cookie_auth_mode=CookieAuthMode.BROWSER,
            cookies_browser=BrowserCookieSource.FIREFOX,
            cookies_browser_profile="default-release",
        ),
        SAMPLE_URL,
    )
    assert cmd_prof[cmd_prof.index("--cookies-from-browser") + 1] == "firefox:default-release"
    assert "--cookies" not in cmd_prof

    # Chromium-based browser flag mapping
    cmd_edge = builder.build(
        DownloadOptions(
            cookie_auth_mode=CookieAuthMode.BROWSER,
            cookies_browser=BrowserCookieSource.EDGE,
            cookies_browser_profile="Profile 1",
        ),
        SAMPLE_URL,
    )
    assert cmd_edge[cmd_edge.index("--cookies-from-browser") + 1] == "edge:Profile 1"
    assert BrowserCookieSource.EDGE.is_chromium_based is True
    assert BrowserCookieSource.FIREFOX.is_chromium_based is False

    # Cookies file mode emits --cookies <path>
    cmd_file = builder.build(
        DownloadOptions(
            cookie_auth_mode=CookieAuthMode.FILE,
            cookies_browser=BrowserCookieSource.FIREFOX,
            cookies_file="/home/user/cookies.txt",
        ),
        SAMPLE_URL,
    )
    assert cmd_file[cmd_file.index("--cookies") + 1] == "/home/user/cookies.txt"
    assert "--cookies-from-browser" not in cmd_file

    # Missing file in FILE mode or NONE browser in BROWSER mode raises CommandBuilderError
    with pytest.raises(CommandBuilderError, match="cookies.txt"):
        builder.build(DownloadOptions(cookie_auth_mode=CookieAuthMode.FILE, cookies_file="  "), SAMPLE_URL)
    with pytest.raises(CommandBuilderError, match="Select a browser"):
        builder.build(
            DownloadOptions(
                cookie_auth_mode=CookieAuthMode.BROWSER,
                cookies_browser=BrowserCookieSource.NONE,
            ),
            SAMPLE_URL,
        )
