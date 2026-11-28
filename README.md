# yt-dlp Desktop GUI

A clean, responsive, cross-platform desktop GUI for [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) built with **Python 3.11+** and **PySide6 (Qt6)**, targeting **Windows 11** and **Linux** (Linux Mint, Ubuntu, and general distros).

## Features

- **Single URL & Batch Queue Modes**
  - Single URL input bar with **Paste**, **Clear**, and real-time progress bar / speed / ETA indicator.
  - Batch Queue tab with multi-line URL input, **Import from `.txt` File**, status table (`Queued`, `Downloading`, `Completed`, `Failed`, `Stopped`), detected title, individual progress bars, configurable concurrency (`1`–`3` simultaneous downloads), **Stop Queue**, and **Retry Failed**.
- **Destination & Filename Templates**
  - Auto-detects existing `-P` / `--paths` from `~/.config/yt-dlp/config` (or Windows `%APPDATA%\yt-dlp\config.txt`), falling back to `~/Downloads/yt-dlp` (created automatically).
  - Native OS folder picker (**Browse...**) and **Open Folder** (Explorer / Nemo / Nautilus / Finder).
  - Filename template presets (`Clean Title`, `Uploader - Title`, `Playlist Numbered`, `Title + Video ID`, and editable `Custom Template`).
- **Quality & Format Controls**
  - Resolutions: `Best Available (No Cap)`, `2160p (4K)`, `1440p (2K)`, `1080p (Full HD)`, `720p (HD - Default)`, `480p (SD)`, `360p (Data Saver)`, and `Audio Only`.
  - Video containers: `MP4 (Best Compatibility)`, `Original / Native Container`, `MKV`, `WebM`.
  - Audio extraction formats: `MP3 (320k / VBR Best)`, `M4A (Native AAC)`, `FLAC`, `OPUS`, `WAV`.
- **Account & Cookies Authentication (Social Media / Age-Restricted)**
  - Dedicated always-visible **Pass Login Cookies** switch supporting both **Browser Session (`--cookies-from-browser`)** (`Firefox` recommended, `Chrome`, `Edge`, `Brave`, `Chromium`, `Opera`, `Vivaldi`, plus optional browser profile `browser:profile`) and **Cookies File (`--cookies cookies.txt`)** mode.
  - Contextual **Windows Permission Note** when Chromium-based browsers are selected (reminding users about Windows cookie DB locking and offering Firefox or `cookies.txt` alternatives) and a one-click **Use Firefox Cookies** prompt when Instagram / X / TikTok URLs are detected.
- **Collapsible Advanced Options**
  - One-click **Social Media Mode Preset (IG / X / TikTok)** (clears strict height caps, sets `Uploader - Title` naming, enables Firefox login cookies, and restores previous settings when toggled off).
  - `--ignore-config` enabled by default with a **Use System yt-dlp Config** toggle.
  - Subtitles (`Embed Subtitles` and/or `Save Separate .srt File`), Thumbnail & Metadata embedding (default ON).
  - SponsorBlock (`Off`, `Skip Sponsors Only`, `Remove All Segments`).
  - Clip / Timestamp Trimming (`--download-sections`), Playlist toggle + Range (`-I`), Download Archive (`archive.txt`), and Custom Raw Flags.
- **Execution & Live Visibility**
  - **Live Command Preview** bar with one-click **Copy** directly above the **Download** button.
  - Collapsible **Real-Time Log Console** drawer streaming `yt-dlp` stdout/stderr.
  - Optional **Run in External Terminal (Auto-Close on Complete)** mode supporting Linux terminal emulators (`gnome-terminal`, `xfce4-terminal`, `mate-terminal`, `konsole`, `kitty`, `alacritty`, `x-terminal-emulator`) and Windows (`pwsh.exe` / `powershell.exe`, with `cmd.exe` fallback) with auto-close on exit `0` and pause on error.
- **Dependency Discovery & Health Check**
  - Automatically discovers `yt-dlp` and `ffmpeg` in `PATH` and common Linux/Windows install directories.
  - Footer status badges with one-click **Paths...** override dialog and **Update `yt-dlp` (`-U`)** button.
  - Dark & Light theme switcher with persistent settings.

## Prerequisites

- **Python 3.11+**
- **`yt-dlp`** and **`ffmpeg`** installed and available in `PATH` (or configured via the footer **Paths...** button):
  - **Linux (Mint / Ubuntu):**
    ```bash
    sudo apt install ffmpeg
    # Recommended latest yt-dlp binary:
    sudo curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp
    sudo chmod a+rx /usr/local/bin/yt-dlp
    ```
  - **Windows 11:**
    ```powershell
    winget install yt-dlp.yt-dlp Gyan.FFmpeg
    ```

## Quick Start (Run from Source)

```bash
python3 -m venv .venv
# Linux:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
python run.py
```

Or install as a package and launch via the `yt-dlp-gui` command:

```bash
pip install -e .
yt-dlp-gui
```

## Running Tests

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen pytest -v
```

## Project Structure

```text
src/yt_dlp_gui/
├── app.py                     # QApplication bootstrap & HiDPI setup
├── core/
│   ├── command_builder.py     # Safe yt-dlp argv construction & preview formatting
│   ├── config_store.py        # Settings persistence & ~/.config/yt-dlp/config -P parser
│   ├── dependencies.py        # Cross-platform yt-dlp / ffmpeg discovery & version checks
│   ├── models.py              # Dataclasses & enums for options, queue items, settings
│   ├── progress_parser.py     # Real-time yt-dlp stdout progress & title parser
│   ├── runner.py              # Qt background workers & concurrent batch queue manager
│   └── terminal_launcher.py   # Linux & Windows auto-close external terminal wrapper
└── ui/
    ├── main_window.py         # Main desktop window
    ├── theme.py               # Modern Dark & Light Qt stylesheets
    └── widgets/               # Action bar, Single/Batch/Advanced panels, Status footer, Log console, Path dialog
```
