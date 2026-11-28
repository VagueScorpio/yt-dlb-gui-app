# yt-dlp Desktop GUI — Standalone Executable Branch (`standalone-exe`)

> **Branch note:** This `standalone-exe` branch builds **100% self-contained standalone executables** for **Windows 11 (`.exe`)** and **Linux** that require **no Python, no `yt-dlp`, and no `ffmpeg` installed on the machine**.
> For the lightweight run-from-source / script version, see the [`main`](https://github.com/VagueScorpio/yt-dlb-gui-app/tree/main) branch.

## What's Bundled Inside the Executable

Every standalone executable packages:
- **Python 3.12 runtime** + **PySide6 (Qt6)** GUI
- **`yt-dlp`** (official Windows `yt-dlp.exe` / official Linux standalone `yt-dlp_linux`)
- **`ffmpeg`** & **`ffprobe`** (official static BtbN GPL builds)
- **Third-party notices & full license texts** ([`packaging/THIRD_PARTY_NOTICES.txt`](packaging/THIRD_PARTY_NOTICES.txt), [`GPL-3.0.txt`](packaging/licenses/GPL-3.0.txt), [`LGPL-3.0.txt`](packaging/licenses/LGPL-3.0.txt), and [`LICENSE`](LICENSE)) — shipped alongside GitHub Release assets and viewable inside the app via **About / Licenses**

### Persistent `yt-dlp -U` Self-Updates
Because one-file executables extract bundled binaries into a temporary folder on launch, clicking **Update `yt-dlp` (`-U`)** inside the standalone app automatically copies `yt-dlp` into your persistent user app data directory:
- **Windows 11:** `%APPDATA%\yt-dlp-gui\bin\yt-dlp.exe`
- **Linux:** `${XDG_CONFIG_HOME:-~/.config}/yt-dlp-gui/bin/yt-dlp`

All subsequent launches automatically prefer the updated binary (while automatically falling back to the bundled binary if a newer standalone release ships a newer `yt-dlp`, and still letting you override paths via **Paths...** in the footer).

## Download Prebuilt Executables (No Python Needed)

GitHub Actions automatically builds and smoke-tests both standalone binaries on every push to `standalone-exe` and publishes release assets on `v*-standalone` tags:

1. Open the repository's **Actions** tab → **Build & Test Standalone Executables (standalone-exe)** workflow (or **Releases** for tagged standalone releases).
2. Download:
   - **Windows 11:** `yt-dlp-gui-windows-x64.exe` (double-click to run — zero setup!)
   - **Linux (x86_64, glibc 2.35+ / Ubuntu 22.04+ / Linux Mint 21+ / Debian 12+):** `yt-dlp-gui-linux-x64` (`chmod +x yt-dlp-gui-linux-x64 && ./yt-dlp-gui-linux-x64`)

## Building Locally

If you want to compile the self-contained executable yourself:

- **Windows 11 (PowerShell):**
  ```powershell
  .\packaging\build_windows.ps1
  # Output: dist\yt-dlp-gui.exe
  ```
- **Linux (Ubuntu / Linux Mint):**
  ```bash
  ./packaging/build_linux.sh
  # Output: dist/yt-dlp-gui
  ```

Both scripts automatically:
1. Fetch the latest official standalone `yt-dlp`, `ffmpeg`, and `ffprobe` binaries via `packaging/fetch_bundled_tools.py` (pass `--skip-fetch` / `-SkipFetch` to reuse cached binaries in `packaging/vendor/`).
2. Compile the self-contained one-file binary using `packaging/yt-dlp-gui.spec` (`REQUIRE_BUNDLED_TOOLS=1`).
3. Run an isolated `--self-test --require-bundled` smoke test with Python/tools stripped from `PATH` to verify the executable is genuinely self-contained.

## Running Tests

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen pytest -v
```
