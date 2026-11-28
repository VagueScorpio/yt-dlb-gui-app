"""Domain models, enums, and presets for yt-dlp GUI."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class QualityPreset(str, Enum):
    BEST = "Best Available (No Cap)"
    P2160 = "2160p (4K)"
    P1440 = "1440p (2K)"
    P1080 = "1080p (Full HD)"
    P720 = "720p (HD - Default)"
    P480 = "480p (SD)"
    P360 = "360p (Data Saver)"
    AUDIO_ONLY = "Audio Only"

    @property
    def max_height(self) -> int | None:
        return _QUALITY_MAX_HEIGHT.get(self)


_QUALITY_MAX_HEIGHT: dict[QualityPreset, int] = {
    QualityPreset.P2160: 2160,
    QualityPreset.P1440: 1440,
    QualityPreset.P1080: 1080,
    QualityPreset.P720: 720,
    QualityPreset.P480: 480,
    QualityPreset.P360: 360,
}


class VideoContainer(str, Enum):
    MP4 = "MP4 (Best Compatibility)"
    NATIVE = "Original / Native Container (MKV / WebM / MP4)"
    MKV = "MKV"
    WEBM = "WebM"


class AudioFormat(str, Enum):
    MP3 = "MP3 (320k / VBR Best)"
    M4A = "M4A (Native AAC - no re-encode)"
    FLAC = "FLAC"
    OPUS = "OPUS"
    WAV = "WAV"


class FilenameTemplatePreset(str, Enum):
    CLEAN_TITLE = "Clean Title"
    UPLOADER_TITLE = "Uploader - Title (Recommended for Social Media)"
    PLAYLIST_NUMBERED = "Playlist Numbered"
    TITLE_VIDEO_ID = "Title + Video ID"
    CUSTOM = "Custom Template"

    @property
    def template(self) -> str:
        return _FILENAME_TEMPLATES[self]


_FILENAME_TEMPLATES: dict[FilenameTemplatePreset, str] = {
    FilenameTemplatePreset.CLEAN_TITLE: "%(title)s.%(ext)s",
    FilenameTemplatePreset.UPLOADER_TITLE: "%(uploader)s - %(title).80s.%(ext)s",
    FilenameTemplatePreset.PLAYLIST_NUMBERED: "%(playlist_title)s/%(playlist_index)s - %(title)s.%(ext)s",
    FilenameTemplatePreset.TITLE_VIDEO_ID: "%(title)s [%(id)s].%(ext)s",
    FilenameTemplatePreset.CUSTOM: "%(title)s.%(ext)s",
}


class BrowserCookieSource(str, Enum):
    NONE = "None"
    FIREFOX = "Firefox"
    CHROME = "Chrome"
    EDGE = "Edge"
    BRAVE = "Brave"
    OPERA = "Opera"
    VIVALDI = "Vivaldi"
    CHROMIUM = "Chromium"

    @property
    def cli_value(self) -> str | None:
        if self is BrowserCookieSource.NONE:
            return None
        return self.value.lower()

    @property
    def is_chromium_based(self) -> bool:
        return self in (
            BrowserCookieSource.CHROME,
            BrowserCookieSource.EDGE,
            BrowserCookieSource.BRAVE,
            BrowserCookieSource.OPERA,
            BrowserCookieSource.VIVALDI,
            BrowserCookieSource.CHROMIUM,
        )


class CookieAuthMode(str, Enum):
    OFF = "Off (Guest)"
    BROWSER = "Browser Cookies"
    COOKIES_FILE = "Cookies File"


class SponsorBlockMode(str, Enum):
    OFF = "Off"
    SPONSORS_ONLY = "Skip Sponsors Only"
    REMOVE_ALL = "Remove All Segments (Sponsors, Intros, Outros, Self-Promo)"

    @property
    def cli_value(self) -> str | None:
        if self is SponsorBlockMode.SPONSORS_ONLY:
            return "sponsor"
        if self is SponsorBlockMode.REMOVE_ALL:
            return "all"
        return None


class QueueItemStatus(str, Enum):
    QUEUED = "Queued"
    DOWNLOADING = "Downloading"
    COMPLETED = "Completed"
    FAILED = "Failed"
    STOPPED = "Stopped"


@dataclass
class DownloadOptions:
    """Complete set of user-configured options used to build a yt-dlp command."""

    # Destination & naming
    output_dir: str = ""
    filename_preset: FilenameTemplatePreset = FilenameTemplatePreset.CLEAN_TITLE
    custom_filename_template: str = "%(title)s.%(ext)s"

    # Quality & format
    quality: QualityPreset = QualityPreset.P720
    extract_audio: bool = False
    video_container: VideoContainer = VideoContainer.MP4
    audio_format: AudioFormat = AudioFormat.MP3

    # Execution mode
    run_in_external_terminal: bool = False

    # Authentication & social access
    cookies_browser: BrowserCookieSource = BrowserCookieSource.NONE
    cookies_browser_profile: str = ""
    cookies_file: str = ""

    # Advanced / power-user options
    use_system_config: bool = False  # False => pass --ignore-config
    social_media_mode: bool = False
    embed_subtitles: bool = False
    save_srt_subtitles: bool = False
    embed_thumbnail: bool = True
    embed_metadata: bool = True
    sponsorblock: SponsorBlockMode = SponsorBlockMode.OFF
    clip_start: str = ""
    clip_end: str = ""
    allow_playlist: bool = False  # False => pass --no-playlist
    playlist_range: str = ""
    use_download_archive: bool = False
    custom_raw_flags: str = ""

    @property
    def is_audio_mode(self) -> bool:
        return self.extract_audio or self.quality is QualityPreset.AUDIO_ONLY

    @property
    def effective_filename_template(self) -> str:
        if self.filename_preset is FilenameTemplatePreset.CUSTOM:
            cleaned = self.custom_filename_template.strip()
            return cleaned or "%(title)s.%(ext)s"
        return self.filename_preset.template


@dataclass
class DependencyInfo:
    """Discovery status for an external CLI tool (yt-dlp or ffmpeg)."""

    name: str
    path: str | None = None
    version: str | None = None
    is_override: bool = False
    in_path: bool = True
    is_bundled: bool = False
    is_managed: bool = False

    @property
    def found(self) -> bool:
        return bool(self.path)

    @property
    def source_label(self) -> str:
        if self.is_override:
            return "Override"
        if self.is_managed:
            return "Managed (Updated)"
        if self.is_bundled:
            return "Bundled"
        if self.in_path:
            return "System PATH"
        return "System Fallback"


@dataclass
class QueueItem:
    """A single entry in the batch download queue."""

    id: str
    url: str
    title: str = ""
    status: QueueItemStatus = QueueItemStatus.QUEUED
    progress: float = 0.0
    detail: str = ""


@dataclass
class AppSettings:
    """Persisted application preferences."""

    output_dir: str = ""
    filename_preset: str = FilenameTemplatePreset.CLEAN_TITLE.value
    custom_filename_template: str = "%(title)s.%(ext)s"
    quality: str = QualityPreset.P720.value
    extract_audio: bool = False
    video_container: str = VideoContainer.MP4.value
    audio_format: str = AudioFormat.MP3.value
    run_in_external_terminal: bool = False
    use_system_config: bool = False
    social_media_mode: bool = False
    cookies_browser: str = BrowserCookieSource.NONE.value
    cookies_browser_profile: str = ""
    cookies_file: str = ""
    use_cookies_file: bool = False
    last_cookie_browser: str = BrowserCookieSource.FIREFOX.value
    embed_subtitles: bool = False
    save_srt_subtitles: bool = False
    embed_thumbnail: bool = True
    embed_metadata: bool = True
    sponsorblock: str = SponsorBlockMode.OFF.value
    allow_playlist: bool = False
    use_download_archive: bool = False
    custom_raw_flags: str = ""
    batch_concurrency: int = 2
    yt_dlp_path_override: str = ""
    ffmpeg_path_override: str = ""
    theme: str = "dark"
    window_width: int = 980
    window_height: int = 780
    # Saved pre-Social-Media-Mode snapshot so toggling off works across restarts
    social_saved_quality: str = ""
    social_saved_filename_preset: str = ""
    social_saved_cookies_browser: str = ""
    social_saved_extract_audio: bool = False
