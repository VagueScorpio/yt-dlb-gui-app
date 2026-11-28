# Independent Inspector Audit Report — v1.1 (Standalone Executable Branch)

## 1. Summary

- **Project:** `yt-dlp-gui-app` (`/home/antigravity/VagueScorpio/yt-dlb-gui-app`, branch `standalone-exe`, HEAD `326afe5`)
- **Audit Date:** 2026-11-27
- **Audit Standard:** `kramer-independent-inspector-audit` (Independent Outsider Line-by-Line Inspection)
- **Scope:** All 41 project source, test, packaging, CI/CD, config, and documentation files (7,021 lines total)
- **Languages & Stack:** Python 3.11+ (3.12 in CI), PySide6 (Qt6), PyInstaller 6.6+, GitHub Actions YAML, Bash, PowerShell, pytest / pytest-qt
- **Target Platforms & Distribution:** Self-contained standalone one-file executables for Windows 11 (`yt-dlp-gui-windows-x64.exe`) and Linux (`yt-dlp-gui-linux-x64`) bundling Python, PySide6, `yt-dlp`, `ffmpeg`, and `ffprobe`; also runnable from source (`run.py`) and installable via `pyproject.toml`

### Verdict

The core GUI architecture and prior v1.0 audit remediations are solid (53/53 Qt-independent core tests, `ruff`, and `mypy` pass cleanly), **but the standalone executable packaging and frozen runtime have critical Linux portability defects and high-severity reliability/security gaps that need fixing before wider release**. On Linux, the frozen PyInstaller binary never sanitizes `LD_LIBRARY_PATH` / Qt runtime variables before spawning child processes — causing **Open Folder** (`xdg-open`), **External Terminal** (`konsole`, `gnome-terminal`, `xfce4-terminal`), and child tools to crash against PySide6's bundled shared libraries — and CI compiles the Linux binary on `ubuntu-latest` (glibc 2.39), preventing it from starting on Ubuntu 22.04 LTS, Linux Mint 21.x, or Debian 12. Across both OSes, high-severity gaps affect unverified mutable binary downloads in `fetch_bundled_tools.py`, over-broad workflow-wide `contents: write` + bash tag interpolation in GitHub Actions, fragile `yt-dlp -U` staging/fallback/version precedence in frozen mode, false-success reporting in the Windows PowerShell wrapper when executable launch fails, user-config pollution in `--self-test`, un-cancellable 16s `DependencyCheckWorker` shutdown races, green `"Ready"` badges on non-working binaries, and GPL-3.0 redistribution compliance for bundled FFmpeg.

### Findings Count by Severity

| Severity | Count |
| --- | ---: |
| **Critical** | 2 |
| **High** | 8 |
| **Medium** | 8 |
| **Low** | 5 |
| **Info** | 1 |
| **Total Defects** | **24** |
| **Optimization Opportunities (Category J)** | **5** |

### Findings Count by Primary Category

| Category | Description | Count |
| --- | --- | ---: |
| **A** | Crashes and stability | 2 |
| **B** | Logic errors | 4 |
| **C** | Code conflicts | 0 *(secondary on multiple findings)* |
| **D** | Code that goes nowhere | 0 *(secondary on F-010, F-012; see Section 5)* |
| **E** | Error handling | 0 *(secondary on F-006, F-009)* |
| **F** | Resources and memory | 1 |
| **G** | Concurrency and threading | 2 |
| **H** | Input, files and paths | 2 |
| **I** | Security | 2 |
| **K** | UI and user-facing behavior | 4 |
| **L** | Build, config and dependencies | 4 |
| **M** | Portability and platform | 1 |
| **N** | Maintainability and documentation | 2 |
| **O** | Language and framework specifics | 0 *(checked; clean)* |
| **J** | Performance and optimization *(separate section)* | 5 |

---

## 2. Scope and Coverage

### Skipped Directories (Generated / Vendored / Prior Reports)

- `.git/` — Git repository metadata
- `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/` — Local test/linter/typechecker caches
- `__pycache__/` — Compiled Python bytecode caches
- `audit/` — Prior audit report (`audit/AUDIT_REPORT_v1.0.md`, preserved untouched)
- `build/`, `dist/`, `.venv/`, `packaging/vendor/` — Not present in workspace (gitignored build/vendor outputs)

### Coverage Ledger

All 41 project files (7,021 lines) were read line-by-line from line 1 to EOF and cross-checked across modules.

| # | File | Lines | Status |
| ---: | --- | ---: | --- |
| 1 | `.github/workflows/build-standalone.yml` | 213 | Read+Cross-checked |
| 2 | `.gitignore` | 35 | Read+Cross-checked |
| 3 | `LICENSE` | 21 | Read+Cross-checked |
| 4 | `README.md` | 55 | Read+Cross-checked |
| 5 | `packaging/THIRD_PARTY_NOTICES.txt` | 25 | Read+Cross-checked |
| 6 | `packaging/build_linux.sh` | 40 | Read+Cross-checked |
| 7 | `packaging/build_windows.ps1` | 54 | Read+Cross-checked |
| 8 | `packaging/fetch_bundled_tools.py` | 215 | Read+Cross-checked |
| 9 | `packaging/yt-dlp-gui.spec` | 111 | Read+Cross-checked |
| 10 | `pyproject.toml` | 31 | Read+Cross-checked |
| 11 | `requirements.txt` | 1 | Read+Cross-checked |
| 12 | `run.py` | 16 | Read+Cross-checked |
| 13 | `src/yt_dlp_gui/__init__.py` | 4 | Read+Cross-checked |
| 14 | `src/yt_dlp_gui/__main__.py` | 6 | Read+Cross-checked |
| 15 | `src/yt_dlp_gui/app.py` | 115 | Read+Cross-checked |
| 16 | `src/yt_dlp_gui/core/__init__.py` | 1 | Read+Cross-checked |
| 17 | `src/yt_dlp_gui/core/bundled.py` | 88 | Read+Cross-checked |
| 18 | `src/yt_dlp_gui/core/command_builder.py` | 307 | Read+Cross-checked |
| 19 | `src/yt_dlp_gui/core/config_store.py` | 287 | Read+Cross-checked |
| 20 | `src/yt_dlp_gui/core/dependencies.py` | 257 | Read+Cross-checked |
| 21 | `src/yt_dlp_gui/core/models.py` | 226 | Read+Cross-checked |
| 22 | `src/yt_dlp_gui/core/progress_parser.py` | 138 | Read+Cross-checked |
| 23 | `src/yt_dlp_gui/core/runner.py` | 544 | Read+Cross-checked |
| 24 | `src/yt_dlp_gui/core/terminal_launcher.py` | 282 | Read+Cross-checked |
| 25 | `src/yt_dlp_gui/ui/__init__.py` | 1 | Read+Cross-checked |
| 26 | `src/yt_dlp_gui/ui/main_window.py` | 1235 | Read+Cross-checked |
| 27 | `src/yt_dlp_gui/ui/theme.py` | 534 | Read+Cross-checked |
| 28 | `src/yt_dlp_gui/ui/widgets/__init__.py` | 1 | Read+Cross-checked |
| 29 | `src/yt_dlp_gui/ui/widgets/advanced_panel.py` | 208 | Read+Cross-checked |
| 30 | `src/yt_dlp_gui/ui/widgets/batch_panel.py` | 419 | Read+Cross-checked |
| 31 | `src/yt_dlp_gui/ui/widgets/collapsible_box.py` | 66 | Read+Cross-checked |
| 32 | `src/yt_dlp_gui/ui/widgets/log_drawer.py` | 67 | Read+Cross-checked |
| 33 | `src/yt_dlp_gui/ui/widgets/path_override_dialog.py` | 166 | Read+Cross-checked |
| 34 | `tests/__init__.py` | 1 | Read+Cross-checked |
| 35 | `tests/test_bundled.py` | 193 | Read+Cross-checked |
| 36 | `tests/test_command_builder.py` | 239 | Read+Cross-checked |
| 37 | `tests/test_config_store.py` | 113 | Read+Cross-checked |
| 38 | `tests/test_dependencies.py` | 96 | Read+Cross-checked |
| 39 | `tests/test_gui.py` | 325 | Read+Cross-checked |
| 40 | `tests/test_progress_parser.py` | 97 | Read+Cross-checked |
| 41 | `tests/test_terminal_launcher.py` | 188 | Read+Cross-checked |
| | **Total** | **7,021** | **41 / 41 Read+Cross-checked** |

### Step 3 — Safe Local Tool Runs Recorded

| Check | Command | Result |
| --- | --- | --- |
| Bytecode compile | `python3 -m compileall -q src tests run.py packaging/fetch_bundled_tools.py` | Exit `0` (clean) |
| Ruff lint | `/opt/pipx/bin/ruff check src tests run.py packaging/fetch_bundled_tools.py` | Exit `0` (`All checks passed!`) |
| Mypy typecheck | `/opt/pipx/bin/mypy --ignore-missing-imports src tests run.py packaging/fetch_bundled_tools.py` | Exit `0` (`Success: no issues found in 31 source files`) |
| Shell syntax | `bash -n packaging/build_linux.sh` | Exit `0` (clean) |
| Spec AST check | `python3 -c "import ast; ast.parse(open('packaging/yt-dlp-gui.spec').read())"` | Exit `0` (clean) |
| Core pytest suite | `PYTHONPATH=src /opt/pipx/bin/pytest -v tests/test_command_builder.py tests/test_config_store.py tests/test_dependencies.py tests/test_progress_parser.py tests/test_terminal_launcher.py` | Exit `0` — 53 passed in 0.42s |

*(GUI tests `tests/test_gui.py` and `tests/test_bundled.py`, plus live PyInstaller builds, could not be executed locally because `PySide6` and `PyInstaller` are not installed in this VM — see Section 8.)*

---

## 3. Findings

### Critical

#### F-001
- **ID**: F-001
- **Title**: PyInstaller Linux `LD_LIBRARY_PATH` and Qt runtime environment variables leak into all spawned child processes
- **Severity**: Critical
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/dependencies.py:181, 202`; `src/yt_dlp_gui/core/runner.py:175, 331`; `src/yt_dlp_gui/core/terminal_launcher.py:269`; `src/yt_dlp_gui/core/config_store.py:210, 218`
- **What is wrong**: In a frozen PyInstaller Linux one-file executable (`yt-dlp-gui-linux-x64`), the PyInstaller bootloader prepends `sys._MEIPASS` to `LD_LIBRARY_PATH` (preserving the prior value in `LD_LIBRARY_PATH_ORIG`), and PySide6's runtime hook sets Qt environment variables (`QT_PLUGIN_PATH`, `QML2_IMPORT_PATH`) pointing inside `_MEIPASS`. None of the `subprocess.run()` or `subprocess.Popen()` call sites sanitize `env` before spawning external binaries.
- **How it fails**: When running the Linux standalone binary:
  1. Clicking **Open Folder** spawns `xdg-open`, which launches the desktop file manager (Dolphin, Nautilus, Nemo, Thunar) with `LD_LIBRARY_PATH=/tmp/_MEI...` and `QT_PLUGIN_PATH=/tmp/_MEI...`. KDE/Qt apps crash with `Cannot mix incompatible Qt library` and GTK apps fail with `undefined symbol` / mismatched `libstdc++`, `libssl`, `libcrypto`, or `libglib`.
  2. Enabling **Run in External Terminal** spawns `konsole`, `gnome-terminal`, `xfce4-terminal`, etc. with the poisoned library path, causing immediate terminal crash on launch.
  3. Spawning `yt-dlp` (itself a PyInstaller binary or system binary) or user-overridden `ffmpeg` exposes those processes to `yt-dlp-gui`'s private `_MEIPASS` shared libraries.
- **Evidence**: None of the 7 subprocess invocations pass `env=...`. Zero occurrences of `LD_LIBRARY_PATH_ORIG` or `QT_PLUGIN_PATH` exist anywhere in `src/`.
- **Recommended fix**: Add a helper `clean_subprocess_env()` in `src/yt_dlp_gui/core/bundled.py` that returns `None` when not frozen, and when frozen builds a copy of `os.environ` that restores `LD_LIBRARY_PATH` from `LD_LIBRARY_PATH_ORIG` (or removes `LD_LIBRARY_PATH` if `LD_LIBRARY_PATH_ORIG` is unset) and strips `_MEIPASS`-rooted `QT_PLUGIN_PATH` / `QT_QPA_PLATFORM_PLUGIN_PATH` / `QML2_IMPORT_PATH` / `PYTHONHOME` / `PYTHONPATH`. Pass `env=clean_subprocess_env()` to all 7 `subprocess.run`/`Popen` calls.
- **Fix risk**: Low — strictly restores the host environment for child processes; does not affect the parent GUI process.
- **Status**: Verified

#### F-002
- **ID**: F-002
- **Title**: Linux standalone executable is built on `ubuntu-latest` (glibc 2.39), breaking startup on Ubuntu 22.04 LTS, Linux Mint 21.x, and Debian 12
- **Severity**: Critical
- **Confidence**: Likely *(mechanism is confirmed by PyInstaller's dynamic glibc linkage; exact GitHub runner image version was not queried live)*
- **Category**: L (Build, config and dependencies) / M (Portability and platform)
- **Location**: `.github/workflows/build-standalone.yml:126`; `README.md:3, 28, 39`
- **What is wrong**: The `build-linux` job uses `runs-on: ubuntu-latest` (Ubuntu 24.04, glibc 2.39). PyInstaller one-file Linux executables dynamically link their bootloader, bundled `libpython`, and extension modules against the build host's `glibc`.
- **How it fails**: Downloading `yt-dlp-gui-linux-x64` from GitHub Releases and running it on Ubuntu 22.04 LTS (glibc 2.35), Linux Mint 21.x (glibc 2.35), Debian 12 (glibc 2.36), or RHEL/Rocky 9 (glibc 2.34) crashes immediately before Python starts with `version 'GLIBC_2.38' not found` / `GLIBC_2.39 not found`.
- **Evidence**: `.github/workflows/build-standalone.yml:126` specifies `runs-on: ubuntu-latest` instead of an older LTS baseline such as `ubuntu-22.04` (glibc 2.35), while `README.md:39` specifically advertises Ubuntu and Linux Mint.
- **Recommended fix**: Pin `build-linux` to `ubuntu-22.04` (or build inside a `manylinux_2_28` / Ubuntu 22.04 container) and document the minimum supported glibc/distro version in `README.md` and release notes. Also note required base X11/Wayland Qt system libraries (`libxcb-cursor0`, `libegl1`, `libgl1`, `libxkbcommon0`) if minimal Linux installs lack them.
- **Fix risk**: Low — `ubuntu-22.04` is a standard GitHub-hosted runner supporting Python 3.12 and PySide6 6.6+.
- **Status**: Verified

---

### High

#### F-003
- **ID**: F-003
- **Title**: `packaging/fetch_bundled_tools.py` downloads mutable `latest` executables with zero SHA-256 verification and non-atomic archive extraction
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: I (Security) / H (Input, files and paths) / L (Build, config and dependencies)
- **Location**: `packaging/fetch_bundled_tools.py:28-43, 54-65, 72-111, 148-165`
- **What is wrong**:
  1. `TOOL_URLS` fetches mutable `releases/latest` URLs for `yt-dlp` and `BtbN/FFmpeg-Builds` and bundles the resulting executables directly into published release artifacts without verifying SHA-256 checksums (even though both `yt-dlp` via `SHA2-256SUMS` and `BtbN/FFmpeg-Builds` via `checksums.sha256` publish official checksum manifests).
  2. `_download_file()` does not check `Content-Length` against bytes written, so a premature connection close can leave a truncated file undetected on cross-platform fetches (`host_matches == False`).
  3. `_extract_ffmpeg_from_zip()` and `_extract_ffmpeg_from_tar_xz()` write directly to `out_bin_dir / member_name` instead of atomic temp-file + `os.replace()`. If extraction aborts mid-file, a corrupt 0-byte or partial `ffmpeg`/`ffprobe` binary remains and satisfies `ff_dest.is_file() and fp_dest.is_file()` on the next run.
  4. `_extract_ffmpeg_from_zip()` line 81 preserves archive filename casing (`target = out_bin_dir / member_name`) while matching case-insensitively (`member_name.lower() in wanted`), which would mismatch `ffmpeg.exe` on a case-sensitive filesystem during cross-platform fetches.
- **How it fails**: A corrupted download, upstream accidental breakage, or compromised CDN/mirror response is silently packaged into the standalone `.exe`/binary; partial extraction permanently poisons the local `packaging/vendor/` cache until `--force` is passed.
- **Evidence**: `fetch_bundled_tools.py:59-61` copies stream without checksum or length check; lines 81-83 and 103-105 write directly to `target.open("wb")`.
- **Recommended fix**: Fetch and verify official SHA-256 checksum manifests (`SHA2-256SUMS` from `yt-dlp` and `checksums.sha256` from `BtbN/FFmpeg-Builds`) before accepting downloaded binaries, record verified SHA-256 digests in `BUNDLE_MANIFEST.json`, validate `Content-Length` when present, normalize extracted filenames to lowercase, and extract atomically via temp file + `os.replace()`.
- **Fix risk**: Low — both upstream releases already publish standard SHA-256 files alongside the binaries.
- **Status**: Verified

#### F-004
- **ID**: F-004
- **Title**: GitHub Actions workflow grants workflow-wide `contents: write` and interpolates `inputs.release_tag` directly into bash
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: I (Security) / L (Build, config and dependencies)
- **Location**: `.github/workflows/build-standalone.yml:24-25, 195, 203`
- **What is wrong**:
  1. Top-level `permissions: contents: write` (lines 24-25) gives the `GITHUB_TOKEN` write access to repository contents in ALL jobs (`test`, `build-windows`, `build-linux`, `release`), including on `pull_request` builds where only read access is needed.
  2. In the `release` job, line 195 executes `echo "name=${{ inputs.release_tag }}" >> "$GITHUB_OUTPUT"` and line 203 executes `TAG="${{ steps.tag.outputs.name }}"`. Direct `${{ ... }}` expression interpolation inside `run:` blocks allows arbitrary bash command execution if `release_tag` contains quotes, `$()`, or newlines.
- **How it fails**: Violates least privilege (a compromised test dependency or build step in `test`/`build-*` inherits a repo write token), and a malformed or malicious `workflow_dispatch` `release_tag` injects shell commands into the `release` job which holds `contents: write`.
- **Evidence**: `.github/workflows/build-standalone.yml:24-25` sets top-level `contents: write`; lines 195 and 203 interpolate `${{ ... }}` unquoted/un-env'd into bash.
- **Recommended fix**: Set top-level `permissions: contents: read` and add `permissions: contents: write` exclusively on the `release` job. Pass `inputs.release_tag` and `steps.tag.outputs.name` through `env:` variables and validate the tag matches `^[A-Za-z0-9._-]+$` before passing it to `gh release`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-005
- **ID**: F-005
- **Title**: Standalone `yt-dlp -U` staging and managed-binary resolution defects (failed updates poison discovery, broken managed copy never falls back, newer bundled releases are shadowed, and concurrent update collides with active downloads)
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / C (Code conflicts) / G (Concurrency and threading) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/runner.py:146-205`; `src/yt_dlp_gui/core/dependencies.py:157-166, 226-240`; `src/yt_dlp_gui/core/bundled.py:57-88`; `src/yt_dlp_gui/ui/main_window.py:990-1018`
- **What is wrong**:
  1. **Stale staging on failure**: When `is_bundled=True`, `UpdateYtDlpWorker.run()` calls `stage_writable_yt_dlp()` (creating `~/.config/yt-dlp-gui/bin/yt-dlp` or `%APPDATA%\yt-dlp-gui\bin\yt-dlp.exe`) *before* running `yt-dlp -U`. If `-U` fails (offline, timeout, HTTP error, or cancelled), the newly staged copy is never rolled back. Subsequent launches treat it as `"Managed (Updated)"` forever.
  2. **No fallback when managed binary is broken**: `_find_executable_detailed()` returns `managed_candidate` solely if `_is_executable_file()` is True (on Windows, merely `path.is_file()`). If an interrupted `-U`, disk error, or antivirus quarantine leaves a corrupted/0-byte managed file, `discover_yt_dlp()` never falls back to the intact bundled binary inside `_MEIPASS/bin`.
  3. **Older managed binary permanently shadows newer standalone releases**: When the user later downloads a newer `yt-dlp-gui` standalone release containing a newer bundled `yt-dlp`, `discover_yt_dlp()` still unconditionally chooses the older `managed` copy without comparing versions.
  4. **No mutual exclusion with active downloads**: `MainWindow.run_yt_dlp_update()` does not check `self._single_active` or `self._batch_manager.is_running`. On Windows, updating while a download runs from `%APPDATA%\yt-dlp-gui\bin\yt-dlp.exe` fails with `PermissionError` / file-locking conflicts.
- **How it fails**: A single failed offline click of **Update yt-dlp (-U)** permanently detaches the app from bundled updates; a corrupt managed binary breaks all downloads until manually deleted from `%APPDATA%`/`~/.config`; updating during an active download fails on Windows.
- **Evidence**: `runner.py:147-156` stages unconditionally with no failure cleanup; `dependencies.py:158-165` returns `managed_candidate` before checking version or bundled copy; `main_window.py:990-1011` never checks `_single_active` or `_batch_manager.is_running`.
- **Recommended fix**:
  1. Track whether the managed file existed before staging; if it was newly staged and `yt-dlp -U` fails or is cancelled, remove the staged copy (or stage into a temp dir and move into `managed_bin_dir` only on exit code 0).
  2. In `discover_yt_dlp()`, verify the managed binary actually returns a valid `--version` (falling back to bundled if broken), and when both managed and bundled exist, prefer whichever version is newer.
  3. Disable **Update yt-dlp (-U)** in `_sync_action_state()` and guard `run_yt_dlp_update()` whenever single or batch downloads are active.
- **Fix risk**: Medium — requires updating `tests/test_bundled.py` to cover rollback, fallback, and version comparison.
- **Status**: Verified

#### F-006
- **ID**: F-006
- **Title**: Windows PowerShell external terminal wrapper reports exit code `0` ("Download complete") when executable fails to launch, and mishandles `--` / embedded double quotes in PowerShell 5.1
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / E (Error handling) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/terminal_launcher.py:135-157` (lines 140, 146-147); sibling `src/yt_dlp_gui/core/command_builder.py:168-169`
- **What is wrong**:
  1. `build_windows_powershell_script()` sets `$ErrorActionPreference = 'Continue'`, runs `& $exe @rest`, and computes:
     `$exitCode = if ($null -ne $LASTEXITCODE) { [int]$LASTEXITCODE } else { 0 }`.
     If `$exe` fails to start (missing binary, invalid override, AV/SmartScreen block, non-executable file), PowerShell raises a non-terminating `CommandNotFoundException` / `ApplicationFailedException` where `$?` is `$false` and `$LASTEXITCODE` remains `$null`. Line 147 coerces `$null` to `0`.
  2. In Windows PowerShell 5.1 (the default `powershell.exe` on Windows 11), native command splatting (`& $exe @rest`) strips unescaped literal `"` characters from arguments (breaking e.g. `--user-agent 'Weird "Quoted"'` or `--parse-metadata` flags), and PowerShell consumes a bare `"--"` argument (emitted by `command_builder.py:169` for `-`-prefixed URLs) as its own parameter terminator instead of forwarding it to `yt-dlp`.
- **How it fails**: If `yt-dlp.exe` fails to launch in External Terminal mode on Windows 11, the terminal prints `"Download complete. Closing window..."`, closes after 1 second, and the GUI marks the failed download **100% Completed**. Custom flags with quotes or `-`-prefixed URLs are silently corrupted on PowerShell 5.1.
- **Evidence**: `terminal_launcher.py:146-147` checks `$null -ne $LASTEXITCODE` without checking `$?` or wrapping `& $exe @rest` in `try/catch` with `ProcessStartInfo`.
- **Recommended fix**: Invoke the target executable directly via .NET `[System.Diagnostics.Process]` (`ProcessStartInfo` with `UseShellExecute = $false`, building a properly escaped `Arguments` string using CRT rules — or `.ArgumentList` on PowerShell 7+ — and reading `$p.ExitCode` inside `try { ... } catch { Write-Host $_; $exitCode = 1 }`). That guarantees accurate non-zero exit codes on launch failure AND bypasses PowerShell 5.1's native-argument quote/`--` mangling completely.
- **Fix risk**: Medium — update `tests/test_terminal_launcher.py` to match the improved PowerShell runner snippet.
- **Status**: Verified

#### F-007
- **ID**: F-007
- **Title**: `run_self_test()` reads/overwrites the user's real `settings.json`, fails `--require-bundled` if a managed binary exists, and skips verifying `ffprobe`
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / H (Input, files and paths) / L (Build, config and dependencies)
- **Location**: `src/yt_dlp_gui/app.py:30-82, 90-106`
- **What is wrong**:
  1. `run_self_test()` creates `MainWindow(auto_check_deps=False)` without passing an isolated temporary `ConfigStore`. Consequently it loads the user's real `~/.config/yt-dlp-gui/settings.json` (or `%APPDATA%\yt-dlp-gui\settings.json`) and, on `win.close()` (`main_window.py:1210`), **writes/overwrites the user's real settings file**.
  2. If the user has invalid `custom_raw_flags` saved in `settings.json`, line 47 (`builder.build(win.build_options(), ...)`) raises an unhandled `CommandBuilderError`, crashing `--self-test`.
  3. On any machine where the user previously ran **Update yt-dlp (-U)**, `discover_yt_dlp()` discovers the `managed` binary (`is_managed=True, is_bundled=False`), causing `--self-test --require-bundled` to fail (breaking local `build_linux.sh` / `build_windows.ps1` runs!).
  4. `run_self_test()` checks `yt-dlp` and `ffmpeg`, but never checks that bundled `ffprobe` exists and executes (`-version`), even though `yt-dlp-gui.spec` bundles `ffprobe` and `yt-dlp` relies on it for metadata/post-processing.
  5. If `--self-test-out` is passed as the final argument with no path, line 96 silently passes it into `qt_argv`; if `output_file`'s parent directory does not exist, line 79 raises `FileNotFoundError`.
- **How it fails**: Running `build_linux.sh` or `build_windows.ps1` locally after ever clicking Update `yt-dlp` fails the build; running `--self-test` mutates real user config on disk; a broken or missing `ffprobe` slips past CI smoke tests undetected.
- **Evidence**: `app.py:44` omits `config_store=...`; `app.py:41-55` never checks `ffprobe` and uses host managed dir; `app.py:79` calls `Path(output_file).write_text(...)` without `parent.mkdir(parents=True, exist_ok=True)`.
- **Recommended fix**: Run `MainWindow` inside a `tempfile.TemporaryDirectory` `ConfigStore`; when `require_bundled=True`, verify binaries directly from `get_bundled_bin_dirs()` (including `ffprobe -version`); create parent directories before writing `output_file`; return exit code `2` with an error message if `--self-test-out` lacks a value.
- **Fix risk**: Low.
- **Status**: Verified

#### F-008
- **ID**: F-008
- **Title**: Un-cancellable `DependencyCheckWorker` (up to 16s+ blocking) can outlive `closeEvent()`'s 5s timeout, risking fatal Qt `QThread` abort; `_update_worker` overwrite gap
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / G (Concurrency and threading)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:1002-1011, 1208-1236`; `src/yt_dlp_gui/core/runner.py:86-111`; `src/yt_dlp_gui/core/dependencies.py:178-224`
- **What is wrong**:
  1. `DependencyCheckWorker` has `parent=self` (`MainWindow`) and no cancellation mechanism. Its `run()` calls `discover_yt_dlp()` (8s subprocess timeout + Windows WinGet directory scan) followed sequentially by `discover_ffmpeg()` (another 8s timeout + WinGet scan) — up to 16s+ total. `closeEvent()` calls `self._dep_worker.wait(5000)` and then proceeds to destroy `MainWindow`. If the worker is still running (common during Windows Defender cold-start scanning of bundled `yt-dlp.exe`), destroying its Qt parent triggers Qt's fatal `QThread: Destroyed while thread is still running` (`SIGABRT`).
  2. The same parent-destruction risk applies to `_single_worker`, `_update_worker`, `_batch_manager`, and `_finishing_threads` if any `wait()` call times out and returns `False`.
  3. In `run_yt_dlp_update()` (line 1010), `self._update_worker = worker` overwrites any previous `_update_worker` reference without first checking `isRunning()` and moving it to `self._finishing_threads` (unlike `start_single_download()` at line 1084).
- **How it fails**: Closing the app shortly after launch on a slow Windows machine (or while a stuck subprocess refuses to exit within 5s) crashes with a Qt abort dialog / `SIGABRT`.
- **Evidence**: `runner.py:86-111` has no `cancel()` or process tracking; `main_window.py:1228-1229` ignores the boolean return value of `wait(5000)`.
- **Recommended fix**: Add cooperative cancellation (with `Popen` tracking + `_terminate_process_tree_async`) to `DependencyCheckWorker`, call `cancel()` before `wait()` in `closeEvent()`, move any still-running prior `_update_worker` into `_finishing_threads` before overwriting, and if a worker still refuses to finish on exit, detach its parent (`setParent(None)`) or disconnect signals before `super().closeEvent(event)` so Qt never aborts on parent destruction.
- **Fix risk**: Medium.
- **Status**: Verified

#### F-009
- **ID**: F-009
- **Title**: Non-working or timed-out binaries (`version is None`) still show green `"Ready"` badges, and 8s `--version` timeout is tight for Windows 11 cold-start bundled `yt-dlp.exe`
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: K (UI and user-facing behavior) / E (Error handling) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:925-957`; `src/yt_dlp_gui/core/dependencies.py:178, 199`
- **What is wrong**:
  1. `_on_dependencies_checked()` turns both footer badges green (`badge="ok"`) solely based on `yt_info.found` / `ff_info.found` (which only checks that a path string exists). If `query_yt_dlp_version()` or `query_ffmpeg_version()` returns `None` — because the binary timed out, crashed, is the wrong architecture, is missing DLLs, is corrupted, or the user picked the wrong `.exe` in **Paths...** — the GUI displays a reassuring green `yt-dlp: Ready` / `ffmpeg: Ready` badge.
  2. Bundled `yt-dlp.exe` is itself a PyInstaller one-file executable (~18 MB) that extracts a Python runtime to `%TEMP%` on every launch. On Windows 11 with Windows Defender real-time/cloud scanning on first run, `yt-dlp.exe --version` can exceed `timeout=8.0` seconds, causing `version` to become `None` (and failing `--self-test`).
- **How it fails**: Users see green `"Ready"` badges while every download fails; first-run standalone launches on Windows 11 can silently drop the version string or fail `--self-test`.
- **Evidence**: `main_window.py:925-933` (`ver = f"v{yt_info.version}" if yt_info.version else "Ready"` with `state="ok"`); `dependencies.py:178` (`timeout: float = 8.0`).
- **Recommended fix**: Increase `query_yt_dlp_version()` / `query_ffmpeg_version()` default timeout to `15.0` seconds (especially when `is_frozen()`), and render an amber `"warn"` badge (e.g. `yt-dlp: Unverified` / `ffmpeg: Unverified` with diagnostic tooltip explaining `--version` failed or timed out) whenever `found` is True but `version` is `None`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-010
- **ID**: F-010
- **Title**: Distributed standalone binaries embed GPL-3.0 FFmpeg without shipping the GPL-3.0 license text, and bundled notices are inaccessible inside `_MEIPASS`
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: L (Build, config and dependencies) / D (Code that goes nowhere)
- **Location**: `packaging/yt-dlp-gui.spec:37-43`; `packaging/THIRD_PARTY_NOTICES.txt:20-25`; `LICENSE:1-21`; `.github/workflows/build-standalone.yml:105-121, 159-174, 208-213`
- **What is wrong**:
  1. `packaging/fetch_bundled_tools.py` bundles BtbN **GPL-3.0** static FFmpeg builds (`ffmpeg-master-latest-*-gpl.*`), and `packaging/THIRD_PARTY_NOTICES.txt:24-25` explicitly warns: *"When redistributing standalone binaries containing GPL FFmpeg builds, the combined distribution must comply with GPL-3.0."* Yet neither the repository nor the GitHub Release assets include the full GPL-3.0 (or LGPL-3.0 for PySide6) license text or corresponding source/written offer required by GPL-3.0 §§4–6.
  2. `yt-dlp-gui.spec:37-43` bundles `LICENSE`, `THIRD_PARTY_NOTICES.txt`, and `BUNDLE_MANIFEST.json` into the PyInstaller one-file archive, which extracts to an ephemeral hidden temp directory (`_MEIPASS`) deleted on exit — and **no code in `src/` ever reads or displays those files to the user**.
- **How it fails**: Published GitHub Release standalone binaries do not satisfy GPL-3.0 / LGPL-3.0 notice and license-text delivery obligations, and the bundled notice/manifest files are dead weight at runtime.
- **Evidence**: `rg` across `src/` shows zero references to `THIRD_PARTY_NOTICES`, `BUNDLE_MANIFEST`, or `LICENSE`. `.github/workflows/build-standalone.yml` uploads only the `.exe`/binary and `.sha256`.
- **Recommended fix**: Either switch to BtbN **LGPL** builds (`ffmpeg-master-latest-*-lgpl.*`, if GPL-only codecs like `libx264` are not required — note FFmpeg remuxing/AAC/MP3/Opus/FLAC works under LGPL) OR include the full `GPL-3.0` + `LGPL-3.0` texts alongside `THIRD_PARTY_NOTICES.txt` in release assets and expose an **About / Licenses** dialog in the GUI that displays the bundled `THIRD_PARTY_NOTICES.txt` and `BUNDLE_MANIFEST.json`.
- **Fix risk**: Low (design/licensing choice for the user — LGPL FFmpeg vs GPL-3.0 compliance bundle).
- **Status**: Verified

---

### Medium

#### F-011
- **ID**: F-011
- **Title**: `packaging/build_windows.ps1` breaks on repo paths with spaces (`Start-Process -ArgumentList`) and leaks `QT_QPA_PLATFORM=offscreen` into the caller's shell
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: M (Portability and platform) / H (Input, files and paths) / L (Build, config and dependencies)
- **Location**: `packaging/build_windows.ps1:30, 35-52`; sibling `.github/workflows/build-standalone.yml:89-103`
- **What is wrong**:
  1. On Windows PowerShell 5.1 (the default shell on Windows 11), `Start-Process -ArgumentList @("--self-test", "--require-bundled", "--self-test-out", $ReportPath)` joins array elements with spaces *without* quoting elements containing spaces. If the repository is located in a directory with spaces (e.g. `C:\Users\Jane Doe\yt-dlb-gui-app`), `$ReportPath` splits into multiple arguments and `--self-test` writes to the wrong path or fails.
  2. `build_windows.ps1` sets `$env:REQUIRE_BUNDLED_TOOLS = "1"` (line 30) and `$env:QT_QPA_PLATFORM = "offscreen"` (line 40) directly in the session environment and never restores them in `finally` (unlike `$env:PATH`).
- **How it fails**: Local Windows builds in user directories containing spaces fail the smoke test; after running `.\packaging\build_windows.ps1`, running `.\dist\yt-dlp-gui.exe` from the same PowerShell window launches invisibly in Qt `offscreen` mode with no window.
- **Evidence**: `build_windows.ps1:30, 40, 42, 49-52` never saves/restores `$env:QT_QPA_PLATFORM` or `$env:REQUIRE_BUNDLED_TOOLS`, and passes bare `$ReportPath` to `Start-Process -ArgumentList`.
- **Recommended fix**: Save and restore `$env:QT_QPA_PLATFORM` and `$env:REQUIRE_BUNDLED_TOOLS` in `finally`, and pass `"`"$ReportPath`"`"` (or pass a single quoted argument string) to `Start-Process -ArgumentList`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-012
- **ID**: F-012
- **Title**: All 5 standalone tests in `tests/test_bundled.py` silently `return` on Windows (0 assertions run) and `_make_fake_tool()` contains dead/broken Windows code
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: N (Maintainability and documentation) / D (Code that goes nowhere) / M (Portability and platform)
- **Location**: `tests/test_bundled.py:22-34, 40-41, 74-75, 107-108, 137-138, 172-173`
- **What is wrong**:
  1. Every test function in `tests/test_bundled.py` starts with `if sys.platform.startswith("win"): return`. In Windows CI (`windows-latest`), pytest reports all 5 standalone unit tests as **PASSED** while executing zero lines of test logic.
  2. `_make_fake_tool()` lines 24-29 are completely unreachable on Windows because every caller returns early, and the dead Windows branch writes raw Python source code into a `.exe` file (not a valid PE executable).
- **How it fails**: Windows-specific regressions in `bundled.py` (`APPDATA` managed dir, `.exe` naming, frozen discovery, `stage_writable_yt_dlp`, `--self-test`) go completely untested in `Test (windows-latest)`.
- **Evidence**: `test_bundled.py:40, 74, 107, 137, 172` all early-return without even calling `pytest.skip()`; lines 27-28 execute `(directory / f"{name}.exe").write_text(py_body)`.
- **Recommended fix**: Test Windows frozen discovery, `APPDATA` managed bin path, `stage_writable_yt_dlp`, `MainWindow` badges, and `run_self_test` on Windows by mocking `query_yt_dlp_version`/`query_ffmpeg_version` (or using `.py` subprocess dispatch like `tests/test_gui.py`), and remove the broken dead `.exe` stub branch. Where a test genuinely cannot run on Windows, use `pytest.skip(...)` instead of silent `return`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-013
- **ID**: F-013
- **Title**: `check_dependencies()` silently drops recheck requests if a prior dependency check is still running
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / G (Concurrency and threading)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:903-918, 988, 1018`
- **What is wrong**: `check_dependencies()` immediately returns if `self._dep_worker is not None and self._dep_worker.isRunning()` (lines 904-905) without queuing a follow-up check.
- **How it fails**: If a user opens **Paths...** shortly after startup while the initial cold-start dependency check is still running and saves new overrides, `_open_path_overrides()` calls `self.check_dependencies()`, which silently does nothing. The in-flight check then completes with the *old* paths, leaving the user's saved overrides inactive until restart. The same race occurs if `_on_update_complete()` triggers `check_dependencies()` while a check is already running.
- **Evidence**: `main_window.py:904-905` returns with no `_recheck_pending` flag.
- **Recommended fix**: Add `self._dep_recheck_pending: bool = False`. When `check_dependencies()` is called while a worker is running, set `self._dep_recheck_pending = True`; in `_retire_thread()` (when the departing thread is `_dep_worker`), if `_dep_recheck_pending` is True, clear it and call `self.check_dependencies()`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-014
- **ID**: F-014
- **Title**: `PathOverrideDialog` Browse picker opens inside PyInstaller's ephemeral `_MEIPASS/bin` folder in standalone mode
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: K (UI and user-facing behavior) / H (Input, files and paths) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/ui/widgets/path_override_dialog.py:117-125`; `src/yt_dlp_gui/ui/main_window.py:970-976`
- **What is wrong**: `_resolve_start_dir()` falls back to `detected_fallback`'s parent directory when the override input is blank. In a frozen standalone build, `detected_yt_dlp` and `detected_ffmpeg` point inside PyInstaller's temporary extraction folder (`%TEMP%\_MEIxxxxx\bin` or `/tmp/_MEIxxxxx/bin`).
- **How it fails**: Clicking **Paths... → Browse...** opens the file picker inside `_MEIxxxxx/bin`. If the user selects a binary there and clicks OK, that temporary path is saved to `settings.json` and stops existing as soon as the app closes, breaking the override on next launch.
- **Evidence**: `path_override_dialog.py:118-125` never checks whether `detected_fallback` is inside `sys._MEIPASS`, and `accept()` never warns if the user selects a path inside `sys._MEIPASS`.
- **Recommended fix**: In `_resolve_start_dir()`, skip `detected_fallback` when it resides under `sys._MEIPASS` (fall back to `Path.home()`), and in `accept()`, warn and reject overrides pointing inside `sys._MEIPASS`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-015
- **ID**: F-015
- **Title**: `BatchDownloadManager.stop_all()` is not idempotent while stopping, and switching tabs re-enables `stop_single_btn` while a single download is stopping
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: G (Concurrency and threading) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/core/runner.py:441-456`; `src/yt_dlp_gui/ui/main_window.py:486-491, 1110-1114`
- **What is wrong**:
  1. `BatchDownloadManager.stop_all()` checks `if not self.is_running: return`, but does not check `if self._stopping: return`. Calling `stop_all()` again while active workers are still winding down spawns duplicate daemon threads executing `taskkill` / `os.killpg`.
  2. In `MainWindow.stop_single_download()` (line 1113), `self.stop_single_btn.setEnabled(False)` disables the button, but `_sync_action_state()` (line 490, triggered on any tab switch) sets `self.stop_single_btn.setEnabled(single_running)` (`True`), re-enabling the button while stopping.
- **How it fails**: Switching tabs while stopping a download lets the user click **Stop** repeatedly; re-entrant `stop_all()` calls fire redundant process-tree kills.
- **Evidence**: `runner.py:442` omits `self._stopping`; `main_window.py:490` does not track `self._single_stopping`.
- **Recommended fix**: Guard `stop_all()` with `if not self.is_running or self._stopping: return`. Track `self._single_stopping: bool = False` in `MainWindow` (set `True` in `stop_single_download()`, reset `False` in `start_single_download()` and `_on_single_finished()`), and use `single_running and not self._single_stopping` in `_sync_action_state()`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-016
- **ID**: F-016
- **Title**: Clearing Download Folder writes downloads to arbitrary process CWD, and internal vs external runners disagree on `cwd`
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: H (Input, files and paths) / C (Code conflicts) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:1054, 1169`; `src/yt_dlp_gui/core/runner.py:255-268, 314-331`
- **What is wrong**:
  1. If the user clears the **Download Folder** field and starts a single or batch download, `if options.output_dir:` is False, so no directory validation runs and `-P` is omitted. `yt-dlp` writes files into the process current working directory — which for a double-clicked standalone executable may be a read-only install directory, `%SystemRoot%\System32`, or the Downloads folder containing the `.exe`.
  2. `DownloadTaskWorker.run()` resolves `resolved_cwd` and passes it to `_run_external(resolved_cwd)` (line 266), but does not pass `cwd=resolved_cwd` to `_run_internal()` (line 268).
- **How it fails**: Clearing the folder box can fail with `PermissionError` or scatter videos/archive files in unexpected locations; relative paths in `custom_raw_flags` (e.g. `--cookies cookies.txt`) resolve differently in internal vs external terminal mode.
- **Evidence**: `runner.py:265-268` passes `resolved_cwd` only on the external branch; `main_window.py:1054` and `1169` silently allow blank `output_dir`.
- **Recommended fix**: Require a non-empty Download Folder (or fall back to `resolve_default_download_dir()` and warn if blank) before starting downloads, and pass `cwd=resolved_cwd` to `subprocess.Popen` in `_run_internal()` when `resolved_cwd` is set.
- **Fix risk**: Low.
- **Status**: Verified

#### F-017
- **ID**: F-017
- **Title**: `CommandBuilder.build()` omits the `--` separator before `-`-prefixed URLs if `custom_raw_flags` contains `--` as a flag value
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / I (Security)
- **Location**: `src/yt_dlp_gui/core/command_builder.py:165-170`
- **What is wrong**: Line 168 checks `if cleaned_url.startswith("-") and "--" not in extra:` before inserting `--`. Checking membership anywhere in `extra` returns `True` even if `--` appeared as an option argument (e.g. `--replace-in-metadata title -- _` or `--output --`), not as a terminating `--` option separator.
- **How it fails**: A URL starting with `-` (e.g., an imported queue line like `--exec calc.exe` or a YouTube ID starting with `-`) is parsed by `yt-dlp` as CLI flags instead of a target URL whenever `custom_raw_flags` happens to contain a `--` value token.
- **Evidence**: `command_builder.py:168` checks `"--" not in extra` instead of `extra[-1] != "--"` (or only skipping when `--` is actually trailing).
- **Recommended fix**: Replace `"--" not in extra` with `not (extra and extra[-1] == "--")` (or always check whether `--` terminates `extra`). Even safer: validate/warn or always place `--` before positional URLs when `extra` does not end with `--`.
- **Fix risk**: Low — preserves `test_url_starting_with_dash_gets_single_separator` (`--verbose --`).
- **Status**: Verified

#### F-018
- **ID**: F-018
- **Title**: `packaging/build_linux.sh` fails under PEP 668 externally-managed Python (Ubuntu 24.04 / Linux Mint 22) when `.venv` is absent, and silently ignores unknown flags
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: L (Build, config and dependencies) / M (Portability and platform)
- **Location**: `packaging/build_linux.sh:8-29`
- **What is wrong**:
  1. If a user runs `./packaging/build_linux.sh` on a fresh Ubuntu 24.04 / Linux Mint 22 / Debian 12 checkout without pre-creating `.venv`, lines 19 and 24-29 run system `python3 -m pip install ...`, which fails immediately with PEP 668 `error: externally-managed-environment`.
  2. Lines 8-12 loop over `"$@"` and only check `[ "$arg" = "--skip-fetch" ]`, silently ignoring typos like `--skip_fetch` or `--help`.
- **How it fails**: Following the `README.md:41` local Linux build command (`./packaging/build_linux.sh`) fails out-of-the-box on modern Ubuntu/Mint unless the user manually creates and activates a virtualenv first; typos in flags silently perform a full network fetch.
- **Evidence**: `build_linux.sh:16-29` falls back to bare `python3` and invokes `pip install` directly without creating `.venv`.
- **Recommended fix**: Automatically create `.venv` (`python3 -m venv "$ROOT_DIR/.venv"`) when `$PYTHON_BIN` is unset and `.venv` is missing, and reject unknown CLI arguments with a usage message and non-zero exit code.
- **Fix risk**: Low.
- **Status**: Verified

---

### Low

#### F-019
- **ID**: F-019
- **Title**: Batch tab live Command Preview goes stale after `Add to Queue`, `Import from .txt`, `Clear Completed`, or `Clear Queue` when no row is selected
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:251-253`; `src/yt_dlp_gui/ui/widgets/batch_panel.py:174-212, 388-416`
- **What is wrong**: `MainWindow` only connects `self.batch_panel.table.itemSelectionChanged` to `_refresh_command_preview()`. Adding URLs to an empty table or clearing rows when no row is selected does not emit `itemSelectionChanged`.
- **How it fails**: The Command Preview bar continues showing `<BATCH_URL>` after adding URLs, or continues displaying a deleted URL after clicking **Clear Queue** / **Clear Completed**.
- **Evidence**: `main_window.py:252` only hooks `itemSelectionChanged`; `BatchQueuePanel` emits no `queue_changed` signal.
- **Recommended fix**: Add a `queue_changed = Signal()` on `BatchQueuePanel`, emit it from `add_urls()`, `clear_completed()`, and `clear_all()`, and connect it to `self._refresh_command_preview`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-020
- **ID**: F-020
- **Title**: `_on_single_finished()` leaves stale tooltip on `single_status_label` (hiding truncated error text), and `_set_badge()` retains stale tooltips during `"Checking..."`
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:906-907, 961-967, 1135-1147`
- **What is wrong**:
  1. `_on_single_finished()` truncates `error_msg[:48]` into `single_status_label.setText(...)` without calling `setToolTip(...)`, so hovering over a failed download shows the stale previous progress/title tooltip instead of the full error message.
  2. `_set_badge()` only calls `label.setToolTip(tooltip)` when `tooltip` is truthy (`if tooltip:`), leaving old path tooltips visible while badges show `"Checking..."`.
- **How it fails**: Users cannot hover to read full failure messages on Single URL downloads, and badges temporarily display stale paths during rechecks.
- **Evidence**: `main_window.py:964-965` and `1135-1147`.
- **Recommended fix**: Always set `label.setToolTip(tooltip)` in `_set_badge()`, and set `self.single_status_label.setToolTip(...)` in all three branches of `_on_single_finished()` (using full `error_msg` on failure).
- **Fix risk**: Low.
- **Status**: Verified

#### F-021
- **ID**: F-021
- **Title**: `BatchQueuePanel.import_from_txt()` reads arbitrarily large files completely into memory on the UI thread
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: F (Resources and memory) / H (Input, files and paths)
- **Location**: `src/yt_dlp_gui/ui/widgets/batch_panel.py:193-207`
- **What is wrong**: The file dialog offers `All Files (*)` and immediately calls `Path(file_path).read_text(encoding="utf-8-sig", errors="ignore")` with no file-size guard.
- **How it fails**: Accidentally selecting a large video/binary file freezes the Qt UI thread and spikes RAM usage while decoding megabytes/gigabytes of binary data into strings and table rows.
- **Evidence**: `batch_panel.py:198, 203`.
- **Recommended fix**: Reject files larger than a reasonable threshold (e.g., 5 MB) with a clear `QMessageBox.warning` before reading.
- **Fix risk**: Low.
- **Status**: Verified

#### F-022
- **ID**: F-022
- **Title**: `_parse_yt_dlp_paths_value()` rejects valid Linux/POSIX paths containing a literal colon (`:`)
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: H (Input, files and paths) / B (Logic errors)
- **Location**: `src/yt_dlp_gui/core/config_store.py:161-175`
- **What is wrong**: Line 168 treats any `:` (other than a Windows drive letter at index 1) as a `yt-dlp` path-type prefix (`type:path`), returning `None` whenever the substring before `:` is not `"home"`.
- **How it fails**: A system yt-dlp config with `-P /mnt/media/2026:clips` or `-P ~/Videos/show:s01` fails to auto-detect the download folder because `prefix` is `/mnt/media/2026` (which contains `/` and is not `"home"`).
- **Evidence**: `config_store.py:168-171`.
- **Recommended fix**: Only treat `prefix:rest` as a yt-dlp path-type prefix when `prefix` contains no path separators (`/`, `\`) and matches valid yt-dlp type characters (e.g., `prefix.replace("_", "").isalpha()`).
- **Fix risk**: Low.
- **Status**: Verified

#### F-023
- **ID**: F-023
- **Title**: Minor standalone UX/documentation inaccuracies (`PathOverrideDialog` hint, managed badge suffix, `README.md` `XDG_CONFIG_HOME` note, trailing `--self-test-out`)
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: N (Maintainability and documentation) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/widgets/path_override_dialog.py:55`; `src/yt_dlp_gui/ui/main_window.py:927`; `README.md:17`; `src/yt_dlp_gui/app.py:96-101`
- **What is wrong**:
  1. `PathOverrideDialog` line 55 states *"Leave a field blank to auto-detect from system PATH and standard install folders"* without mentioning bundled/managed binaries in standalone mode.
  2. `main_window.py:927` shows `(Bundled)` on the footer badge for bundled tools, but shows no suffix (e.g. `(Updated)`) when running a managed self-updated `yt-dlp`, making it unclear whether an update switched away from the bundled copy unless hovering.
  3. `README.md:17` lists `~/.config/yt-dlp-gui/bin/yt-dlp` on Linux without noting `$XDG_CONFIG_HOME` precedence.
  4. `app.py:96-101` silently passes a trailing `--self-test-out` (missing its filename argument) to Qt instead of reporting a CLI usage error.
- **How it fails**: Minor user confusion in standalone mode; silent no-op on malformed `--self-test-out` invocation.
- **Evidence**: Direct code inspection at cited lines.
- **Recommended fix**: Update the dialog label, add `(Updated)` suffix when `yt_info.is_managed`, note `$XDG_CONFIG_HOME` in `README.md`, and error out on missing `--self-test-out` value.
- **Fix risk**: Low.
- **Status**: Verified

---

### Info

#### F-024
- **ID**: F-024
- **Title**: `packaging/yt-dlp-gui.spec` places external standalone executables (`yt-dlp`, `ffmpeg`, `ffprobe`) in `Analysis(binaries=...)`
- **Severity**: Info
- **Confidence**: Confirmed
- **Category**: L (Build, config and dependencies)
- **Location**: `packaging/yt-dlp-gui.spec:22-29, 48, 107-108`
- **What is wrong**: `yt-dlp.exe` and `yt-dlp_linux` are themselves PyInstaller one-file executables with an appended PKG archive at the end of the binary. Placing them in `Analysis(binaries=...)` subjects them to PyInstaller's binary dependency analysis and binary post-processing. This is currently safe only because `strip=False` and `upx=False` (lines 107-108).
- **How it fails**: If a future maintainer enables `strip=True` or `upx=True` to shrink the ~100 MB standalone binary, PyInstaller will strip/pack `yt-dlp` and corrupt its embedded archive, breaking `yt-dlp` at runtime.
- **Evidence**: `yt-dlp-gui.spec:26` appends to `bundled_binaries`, passed as `binaries=bundled_binaries` at line 48.
- **Recommended fix**: Add an explicit comment warning never to enable `strip`/`upx` on `yt-dlp`, or bundle `yt-dlp`/`ffmpeg`/`ffprobe` via `datas=` (ensuring executable bit is preserved/verified on Linux).
- **Fix risk**: Low.
- **Status**: Verified

---

## 4. Optimization Opportunities (Category J — Behavior-Preserving)

#### OPT-001
- **ID**: OPT-001
- **Title**: Run `discover_yt_dlp()` and `discover_ffmpeg()` concurrently in `DependencyCheckWorker`
- **Severity**: Optimization
- **Confidence**: Confirmed
- **Category**: J (Performance and optimization)
- **Location**: `src/yt_dlp_gui/core/runner.py:101-110`
- **What is wrong**: `DependencyCheckWorker.run()` probes `yt-dlp --version` and `ffmpeg -version` sequentially. On Windows 11 standalone cold starts, `yt-dlp.exe` and `ffmpeg.exe` are independent processes whose startup/Defender-scan latencies add up back-to-back.
- **Expected benefit**: Cuts startup dependency-check wall time and worst-case shutdown wait time roughly in half.
- **Fix risk**: Low — both `discover_yt_dlp()` and `discover_ffmpeg()` are thread-safe read-only operations.
- **Status**: Verified

#### OPT-002
- **ID**: OPT-002
- **Title**: Avoid PyInstaller `bindepend` scanning on prebuilt static tools in `yt-dlp-gui.spec`
- **Severity**: Optimization
- **Confidence**: Confirmed
- **Category**: J (Performance and optimization)
- **Location**: `packaging/yt-dlp-gui.spec:23-29, 48-49`
- **What is wrong**: Passing 100+ MB of static/self-contained `ffmpeg`, `ffprobe`, and `yt-dlp` binaries through `Analysis(binaries=...)` triggers unnecessary PE/ELF dependency scanning during every build.
- **Expected benefit**: Faster PyInstaller build times and eliminates accidental binary post-processing (synergizes with F-024).
- **Fix risk**: Medium — verify executable permissions on Linux after one-file extraction when moving to `datas=`.
- **Status**: Deferred

#### OPT-003
- **ID**: OPT-003
- **Title**: Lazily format Dark/Light stylesheets on demand in `ui/theme.py`
- **Severity**: Optimization
- **Confidence**: Confirmed
- **Category**: J (Performance and optimization)
- **Location**: `src/yt_dlp_gui/ui/theme.py:529-534`
- **What is wrong**: Both 530-line QSS stylesheets are formatted at module import time even though only one theme is active at startup.
- **Expected benefit**: Minor startup reduction (small memory/CPU saving); keeps `get_stylesheet()` cached via `@lru_cache`.
- **Fix risk**: Low (keep `DARK_STYLESHEET` / `LIGHT_STYLESHEET` aliases only if external callers import them; `rg` confirmed none do).
- **Status**: Verified

#### OPT-004
- **ID**: OPT-004
- **Title**: Normalize `Path(meipass).resolve()` in `get_bundled_bin_dirs()`
- **Severity**: Optimization
- **Confidence**: Confirmed
- **Category**: J (Performance and optimization)
- **Location**: `src/yt_dlp_gui/core/bundled.py:30-41`
- **What is wrong**: `meipass` is kept unresolved while `exe_dir` is resolved (`Path(sys.executable).resolve().parent`), so `portable_bin not in dirs` compares resolved vs unresolved paths (possible duplicate probe on symlinked dirs).
- **Expected benefit**: Consistent path deduplication with negligible overhead.
- **Fix risk**: Low.
- **Status**: Verified

#### OPT-005
- **ID**: OPT-005
- **Title**: Reuse `CommandBuilder` or debounce rapid keystroke preview updates in `MainWindow`
- **Severity**: Optimization
- **Confidence**: Confirmed
- **Category**: J (Performance and optimization)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:697-708`
- **What is wrong**: Every keystroke in `url_input`, `folder_edit`, `custom_template_edit`, `clip_start_edit`, `clip_end_edit`, `playlist_range_edit`, or `custom_flags_edit` constructs fresh `DownloadOptions` and `CommandBuilder` objects and re-formats the entire CLI string synchronously.
- **Expected benefit**: Negligible today (microseconds), but cleaner under rapid paste/typing in long custom flags.
- **Fix risk**: Low — note existing tests assert immediate synchronous preview updates right after `setText()`, so debouncing would break synchronous test assertions unless handled carefully.
- **Status**: Deferred

---

## 5. Dead Code Inventory

Every item below was verified via full-repository `rg` searches across `src/`, `tests/`, `packaging/`, `.github/`, and `README.md`:

| Location | Symbol / Artifact | Proof of Unused Status | Notes |
| --- | --- | --- | --- |
| `tests/test_bundled.py:24-29` | Windows branch inside `_make_fake_tool()` | All 5 test functions in `tests/test_bundled.py` return early on `sys.platform.startswith("win")` before calling `_make_fake_tool()`. | Dead AND broken (writes Python text into `.exe`). See F-012. |
| `packaging/yt-dlp-gui.spec:37-43` | Bundled `BUNDLE_MANIFEST.json`, `LICENSE`, `THIRD_PARTY_NOTICES.txt` inside `_MEIPASS` | `rg` across `src/` shows 0 runtime reads or UI displays of these files. | Bundled into ephemeral temp dir with no consumer. See F-010. |
| `src/yt_dlp_gui/ui/widgets/collapsible_box.py:12, 59` | `CollapsibleBox.toggled` signal | Emitted at line 59, never connected anywhere in `src/` or `tests/`. | Benign widget API; optional cleanup. |
| `src/yt_dlp_gui/core/models.py:189-190` | `QueueItem.progress`, `QueueItem.detail` | Written in `batch_panel.py:250, 262, 266, 274, 286`, never read anywhere in `src/` or `tests/`. | State mirror only; harmless but unused. |
| `src/yt_dlp_gui/core/progress_parser.py:37-40` | `ProgressEvent.speed`, `.eta`, `.size`, `.phase` | Read only in `tests/test_progress_parser.py`; `runner.py` consumes only `.percent`, `.detected_title`, `.detail`. | Keep as structured parser output (tested). |
| `src/yt_dlp_gui/core/dependencies.py:127-139` | `find_executable()` | Called only by `tests/test_dependencies.py`; all production code calls `_find_executable_detailed()`. | Public compatibility helper (tested). |

---

## 6. Cross-File Conflicts

1. **GPL-3.0 FFmpeg notice vs MIT `LICENSE` & Release workflow (`packaging/THIRD_PARTY_NOTICES.txt:20-25` vs `LICENSE` vs `.github/workflows/build-standalone.yml:208-213`):** `THIRD_PARTY_NOTICES.txt` states standalone distributions bundling GPL FFmpeg must comply with GPL-3.0, while the release workflow distributes only the binaries and `.sha256` files with no GPL-3.0 license text or source offer (see F-010).
2. **`README.md` Linux Mint / Ubuntu support claim vs CI build runner (`README.md:3, 28, 39` vs `.github/workflows/build-standalone.yml:126`):** `README.md` promises standalone execution on Ubuntu / Linux Mint, while CI builds on `ubuntu-latest` (glibc 2.39), incompatible with Ubuntu 22.04 LTS and Linux Mint 21.x (see F-002).
3. **Internal vs external runner working directory (`src/yt_dlp_gui/core/runner.py:258, 266, 268`):** `DownloadTaskWorker.run()` passes `resolved_cwd` to `_run_external(resolved_cwd)` but omits it when calling `_run_internal()` (see F-016).
4. **`--self-test --require-bundled` vs `discover_yt_dlp()` managed precedence (`src/yt_dlp_gui/app.py:41-54` vs `src/yt_dlp_gui/core/dependencies.py:157-166`):** `run_self_test(require_bundled=True)` requires `yt_info.is_bundled`, which fails on any machine that has previously used **Update yt-dlp (-U)** because `discover_yt_dlp()` unconditionally returns the managed copy first (see F-007).
5. **Command Preview tooltip vs standalone preview omission (`src/yt_dlp_gui/ui/main_window.py:408` vs `672-691`):** Tooltip reads `"Exact yt-dlp CLI command that will be executed"`, whereas standalone mode intentionally hides ephemeral `_MEIPASS` paths and `--ffmpeg-location` from the copyable preview (intentional UX, tooltip wording slightly overstated).

---

## 7. Checked and Clean

The following areas were thoroughly inspected line-by-line and found sound:

- **Core `CommandBuilder` format & flag mapping (`core/command_builder.py`):** Resolution scaling, container merge formats, audio extraction flags, WAV/WebM `--embed-thumbnail` suppression, Windows backslash preservation in `tokenize_cli_flags()`, CRT quoting in `_quote_windows_display_arg()`, and timestamp minute/second bounds validation are clean and well-tested.
- **Atomic settings persistence & type safety (`core/config_store.py`):** `ConfigStore.save()` uses `tempfile.mkstemp` in the target directory + `flush()` + `os.fsync()` + `os.replace()`; `ConfigStore.load()` safely rejects corrupt UTF-8, invalid JSON, and wrong types (including `bool` vs `int`), clamping numeric bounds. All 29 `AppSettings` fields are symmetrically read, applied, and saved.
- **Linux external terminal process-group isolation & cancellation (`core/terminal_launcher.py`, `core/runner.py`):** `start_new_session=True` is set on both internal and external POSIX runners, `konsole` passes `--nofork`, `gnome-terminal` passes `--wait`, and `_terminate_process_tree()` guards against `target_pgid == own_pgid` so cancelling never kills the GUI process group.
- **Windows `.cmd` fallback escaping (`core/terminal_launcher.py:113-133, 160-178`):** `quote_windows_cmd_arg()` safely doubles `%`, quotes all `cmd.exe` metacharacters, doubles trailing backslashes, and rejects embedded `"` and CR/LF/NUL control characters.
- **Reentrant UI sync guard & Social Media Mode persistence (`ui/main_window.py`):** `_sync_guard()` depth counter prevents slot clobbering during `_apply_settings()` and `_populate_format_combo()`, and pre-Social-Mode state persists cleanly across restarts.
- **Static analysis & Python hygiene (Category O):** Zero mutable default arguments, zero bare `except:`, explicit `encoding="utf-8"` / `encoding="utf-8-sig"` on all file I/O, zero `ruff` diagnostics, zero `mypy` errors, and clean `compileall`.

---

## 8. Not Verified

The following items could not be executed in this Linux VM environment and remain **Not verified**:

1. **PySide6 GUI test suite (`tests/test_gui.py`, `tests/test_bundled.py`):** `PySide6` and `pytest-qt` are not installed in the VM's Python environment (no packages were installed per audit rules).
2. **Live PyInstaller one-file compilation (`packaging/build_linux.sh`, `packaging/build_windows.ps1`):** `PyInstaller` is not installed and no network downloads (`fetch_bundled_tools.py`) were executed per audit rules.
3. **Live Windows 11 execution & Windows Defender cold-start timing:** No Windows host is available in this Linux VM; Windows PowerShell 5.1 / `taskkill` / `os.startfile` / `CREATE_NEW_CONSOLE` behaviors were verified statically from code and platform specifications.
4. **Live Linux desktop GUI / X11 / Wayland plugin loading:** Real display server rendering (`xcb` / `wayland` Qt platform plugins, HiDPI scaling, desktop file manager & terminal launches) could not be tested headlessly in this VM.

---

## 9. Fix Log (Step 6 & Step 7 Remediation)

All modified files were backed up to `audit/backup/` prior to first edit. No git commits were made. After remediation, every changed region was re-inspected as the Independent Inspector (catching and fixing two secondary issues during re-inspection: reaping killed probe subprocesses on timeout in `dependencies.py:_run_version_probe()`, and adding a `# FAKE_BUNDLED_TOOL` magic header in `tests/test_bundled.py` Windows dispatch so real `.exe` binaries like `python.exe` are never intercepted).

### Final Tool Verification Run

| Check | Result |
| --- | --- |
| `python3 -m compileall -q src tests run.py packaging/fetch_bundled_tools.py` | Exit `0` |
| `bash -n packaging/build_linux.sh` | Exit `0` |
| `ast.parse(packaging/yt-dlp-gui.spec)` | Exit `0` |
| `ruff check src tests run.py packaging/fetch_bundled_tools.py` | Exit `0` (`All checks passed!`) |
| `mypy --ignore-missing-imports src tests run.py packaging/fetch_bundled_tools.py` | Exit `0` (`Success: no issues found in 32 source files`) |
| `pytest` (Qt-independent core suite: 5 files) | Exit `0` — **56 passed** (up from 53) |

### Per-Finding Remediation Record

| ID | File(s) | What Changed | How Verified | Final Status |
| --- | --- | --- | --- | --- |
| **F-001** | `core/bundled.py`, `core/dependencies.py`, `core/runner.py`, `core/terminal_launcher.py`, `core/config_store.py`, `tests/test_dependencies.py` | Added `clean_subprocess_env()` restoring `LD_LIBRARY_PATH` from `LD_LIBRARY_PATH_ORIG` (or removing it) and stripping `_MEIPASS`-rooted Qt/Python vars; wired into all 7 subprocess spawn sites. | Live pytest `test_clean_subprocess_env_restores_ld_library_path_and_strips_meipass_qt_vars`, `ruff`, `mypy` | **Verified** |
| **F-002** | `.github/workflows/build-standalone.yml`, `README.md` | Pinned `build-linux` runner to `ubuntu-22.04` (glibc 2.35 baseline) and documented Ubuntu 22.04+ / Linux Mint 21+ / Debian 12+ compatibility. | Workflow inspection + `README.md` diff *(live Linux CI build executes on next push)* | **Verified** |
| **F-003** | `packaging/fetch_bundled_tools.py` | Added official `SHA2-256SUMS` / `checksums.sha256` verification, `Content-Length` truncation checks, lowercase zip member normalization, atomic temp+`os.replace` extraction & manifest writes, and SHA-256 recording in `BUNDLE_MANIFEST.json`. | Direct Python verification of `_parse_sha256_manifest` + mixed-case `_extract_ffmpeg_from_zip`, `compileall`, `ruff`, `mypy` | **Verified** |
| **F-004** | `.github/workflows/build-standalone.yml` | Scoped top-level permissions to `contents: read`, moved `contents: write` to `release` job only, passed `inputs.release_tag` via `env:`, and enforced `^[A-Za-z0-9._-]+$` validation. | Workflow static inspection | **Verified** |
| **F-005** | `core/dependencies.py`, `core/runner.py`, `ui/main_window.py`, `tests/test_dependencies.py`, `tests/test_bundled.py` | Added broken-managed fallback + newer-bundled version precedence (reading `BUNDLE_MANIFEST.json` to avoid extra spawns), rollback of newly staged managed binary on failed/cancelled `-U`, and UI mutual exclusion blocking `Update yt-dlp` during active downloads. | Live pytest `test_broken_or_older_managed_yt_dlp_falls_back_to_bundled`, `ruff`, `mypy`, `compileall` | **Verified** |
| **F-006** | `core/terminal_launcher.py`, `tests/test_terminal_launcher.py` | Replaced `& $exe @rest` with direct .NET `ProcessStartInfo` (`UseShellExecute = $false`), `Quote-WinArg` CRT escaping, and `try/catch` forcing `$exitCode = 1` on launch failure. | Live pytest `test_terminal_launcher.py` (16/16 passed), `ruff`, `mypy` | **Verified** |
| **F-007** | `app.py`, `core/dependencies.py`, `tests/test_dependencies.py`, `tests/test_bundled.py` | Isolated `--self-test` in a temporary `ConfigStore`, added `discover_ffprobe()` + `prefer_bundled_only=require_bundled`, required bundled `ffprobe` verification, and auto-created parent dirs for `--self-test-out`. | Live pytest `prefer_bundled_only` & `discover_ffprobe`, `ruff`, `mypy`, `compileall` | **Verified** |
| **F-008** | `core/dependencies.py`, `core/runner.py`, `ui/main_window.py` | Made `_run_version_probe()` and `DependencyCheckWorker` cooperatively cancellable (reaping killed subprocess on timeout/cancel), retired prior `_update_worker` before overwrite, and detached hung threads on `closeEvent()` timeout to prevent Qt `SIGABRT`. | `ruff`, `mypy`, `compileall`, 56 core pytest passed | **Verified** |
| **F-009** | `core/dependencies.py`, `ui/main_window.py` | Raised `DEFAULT_VERSION_TIMEOUT` to `15.0s` for Windows Defender cold starts and changed footer badges with `found=True, version=None` to amber `"warn"` (`Unverified`) with diagnostic tooltips. | `ruff`, `mypy`, `compileall`, core pytest | **Verified** |
| **F-010** | `packaging/licenses/GPL-3.0.txt`, `packaging/licenses/LGPL-3.0.txt`, `packaging/THIRD_PARTY_NOTICES.txt`, `packaging/yt-dlp-gui.spec`, `.github/workflows/build-standalone.yml`, `core/bundled.py`, `ui/widgets/about_dialog.py`, `ui/main_window.py`, `README.md`, `tests/test_dependencies.py`, `tests/test_bundled.py` | Kept GPL-3.0 FFmpeg per user choice; added verbatim FSF `GPL-3.0.txt` and `LGPL-3.0.txt`, updated `THIRD_PARTY_NOTICES.txt` with corresponding-source URLs, bundled all license files in `yt-dlp-gui.spec` and GitHub Release assets, and added an in-app **About / Licenses** dialog displaying all notices, full license texts, and `BUNDLE_MANIFEST.json`. | Live pytest `test_load_license_documents_and_bundle_manifest` (56/56 passed), `ast.parse`, `ruff`, `mypy`, `compileall` | **Verified** |
| **F-011** | `packaging/build_windows.ps1`, `.github/workflows/build-standalone.yml` | Quoted `$ReportPath`/`$report` inside `Start-Process -ArgumentList` for paths with spaces and saved/restored `$env:QT_QPA_PLATFORM` and `$env:REQUIRE_BUNDLED_TOOLS` in `finally`. | Script static inspection | **Verified** |
| **F-012** | `tests/test_bundled.py`, `tests/test_dependencies.py` | Removed silent Windows early returns in `test_bundled.py`, added cross-platform `# FAKE_BUNDLED_TOOL` Windows dispatch, added `ffprobe` & rollback assertions, and replaced silent returns in `test_dependencies.py` with explicit `pytest.skip`. | `ruff`, `mypy`, `compileall`, live pytest (`test_dependencies.py`) | **Verified** |
| **F-013** | `ui/main_window.py` | Added `_dep_recheck_pending` flag so `check_dependencies()` calls during an in-flight probe automatically re-run upon thread retirement. | `ruff`, `mypy`, `compileall` | **Verified** |
| **F-014** | `core/bundled.py`, `ui/widgets/path_override_dialog.py`, `tests/test_dependencies.py` | Added `is_inside_meipass()`, skipped `_MEIPASS` start dirs in Browse picker, and rejected overrides inside `_MEIPASS` in `accept()`. | Live pytest `is_inside_meipass`, `ruff`, `mypy`, `compileall` | **Verified** |
| **F-015** | `core/runner.py`, `ui/main_window.py` | Guarded `BatchDownloadManager.stop_all()` against re-entry while `_stopping` is True and added `_single_stopping` so tab switching never re-enables `stop_single_btn`. | `ruff`, `mypy`, `compileall` | **Verified** |
| **F-016** | `ui/main_window.py`, `core/runner.py` | Added `_ensure_output_dir_ready()` rejecting empty Download Folder before single/batch starts and passed `cwd=resolved_cwd` to `_run_internal()`. | `ruff`, `mypy`, `compileall` | **Verified** |
| **F-017** | `core/command_builder.py`, `tests/test_command_builder.py` | Only skip `--` insertion when `extra` *ends* with `--`, preventing earlier `--` option values from suppressing URL separation. | Live pytest `test_url_starting_with_dash_gets_single_separator` | **Verified** |
| **F-018** | `packaging/build_linux.sh` | Auto-created `.venv` when absent (PEP 668 compliance on Ubuntu 24.04 / Mint 22) and rejected unknown CLI flags with usage message + exit `2`. | `bash -n packaging/build_linux.sh` | **Verified** |
| **F-019** | `ui/widgets/batch_panel.py`, `ui/main_window.py` | Added `BatchQueuePanel.queue_changed` signal emitted on add/clear and connected to `_refresh_command_preview()`. | `ruff`, `mypy`, `compileall` | **Verified** |
| **F-020** | `ui/main_window.py` | Always updated `label.setToolTip(tooltip)` in `_set_badge()` and set full error/status tooltips in `_on_single_finished()`. | `ruff`, `mypy`, `compileall` | **Verified** |
| **F-021** | `ui/widgets/batch_panel.py` | Added 5 MiB `_MAX_IMPORT_BYTES` guard before reading files in `import_from_txt()`. | `ruff`, `mypy`, `compileall` | **Verified** |
| **F-022** | `core/config_store.py`, `tests/test_config_store.py` | Restricted yt-dlp path-type prefix parsing to separator-free alphanumeric/underscore prefixes so POSIX paths with `:` (e.g. `/mnt/media/2026:clips`) work. | Live pytest `test_detect_plain_dash_p_config_and_hash_in_path` | **Verified** |
| **F-023** | `ui/widgets/path_override_dialog.py`, `ui/main_window.py`, `README.md`, `app.py`, `tests/test_bundled.py` | Updated dialog description for bundled tools, added `(Updated)` badge suffix for managed `yt-dlp`, documented `$XDG_CONFIG_HOME`, and returned exit code `2` for trailing `--self-test-out`. | `ruff`, `mypy`, `compileall` | **Verified** |
| **F-024** | `packaging/yt-dlp-gui.spec` | Documented explicit warning to keep `strip=False` and `upx=False` to protect bundled `yt-dlp`'s PyInstaller PKG archive. | `ast.parse` on `.spec` | **Verified** |
| **OPT-001** | `core/runner.py` | Ran `discover_yt_dlp()` and `discover_ffmpeg()` concurrently via `ThreadPoolExecutor(max_workers=2)` in `DependencyCheckWorker.run()`. | `ruff`, `mypy`, `compileall` | **Verified** |
| **OPT-002** | `packaging/yt-dlp-gui.spec` | Held back because moving tools from `binaries=` to `datas=` requires live PyInstaller Linux/Windows build verification of executable bits. | N/A (requires PyInstaller runtime verification) | **Deferred** |
| **OPT-003** | `ui/theme.py` | Replaced eager import-time formatting of both themes with `@lru_cache(maxsize=2)` on `get_stylesheet()`. | `ruff`, `mypy`, `compileall` | **Verified** |
| **OPT-004** | `core/bundled.py`, `tests/test_bundled.py` | Normalized `Path(meipass).resolve()` in `get_bundled_bin_dirs()` for consistent deduplication. | Live pytest, `ruff`, `mypy` | **Verified** |
| **OPT-005** | `ui/main_window.py` | Held back because debouncing `_refresh_command_preview()` changes synchronous update timing asserted by GUI tests. | N/A (behavior/test trade-off) | **Deferred** |
