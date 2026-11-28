# Independent Inspector Audit Report — v1.0

## 1. Summary

- **Project:** `yt-dlp-gui-app` (`/home/antigravity/VagueScorpio/yt-dlb-gui-app`)
- **Audit Date:** 2026-11-27
- **Audit Standard:** `kramer-independent-inspector-audit` (Independent Outsider Line-by-Line Inspection)
- **Scope:** All 36 source, test, packaging, config, and documentation files (4,943 lines total)
- **Languages & Stack:** Python 3.11+, PySide6 (Qt6), PyInstaller, Bash, PowerShell, pytest / pytest-qt
- **Target Platforms & Distribution:** Windows 11 and Linux (Linux Mint / Ubuntu / general distros); runnable directly from source (`run.py`), installable via `pyproject.toml` (`yt-dlp-gui`), and packagable into standalone executables (`packaging/yt-dlp-gui.spec`)

### Verdict

The codebase is cleanly modularized and passes all 45 automated Linux headless tests, **but it is not ready for Windows 11 or Linux external-terminal production use without fixes**. Line-by-line inspection uncovered **3 Critical** defects that break core advertised features outright: (1) Windows External Terminal mode embeds unquoted `<` and `&` into a `.cmd` file — breaking every default `-f bv*[height<=720]...` download, breaking every YouTube `&list=`/`&t=` URL, and exposing an OS command injection vector; (2) clicking **Stop** during a Linux External Terminal download calls `os.killpg()` on the GUI's own process group, killing `yt-dlp-gui` itself; and (3) `wt.exe` on Windows 11 exits immediately, deleting the `.cmd` script while Windows Terminal is launching it and falsely marking downloads 100% complete. Beyond those critical flaws, 12 High and 16 Medium findings affect startup config sync (`_syncing_controls`), fallback `ffmpeg` discovery (`--ffmpeg-location`), WAV/WebM default thumbnail crashes, Windows backslash stripping in `shlex.split()`, UI-thread cancellation freezes, shutdown `QThread` safety, single-vs-batch mutual exclusion, and Windows test portability.

### Findings Count by Severity

| Severity | Count |
| --- | ---: |
| **Critical** | 3 |
| **High** | 12 |
| **Medium** | 16 |
| **Low** | 10 |
| **Info** | 1 |
| **Total Defects** | **42** |
| **Optimization Opportunities (Category J)** | **8** |

### Findings Count by Primary Category

| Category | Description | Count |
| --- | --- | ---: |
| **A** | Crashes and stability | 6 |
| **B** | Logic errors | 10 |
| **C** | Code conflicts | 2 |
| **D** | Code that goes nowhere | 1 |
| **E** | Error handling | 1 |
| **F** | Resources and memory | 3 |
| **G** | Concurrency and threading | 3 |
| **H** | Input, files and paths | 4 |
| **I** | Security | 1 |
| **K** | UI and user-facing behavior | 5 |
| **L** | Build, config and dependencies | 3 |
| **M** | Portability and platform | 1 |
| **N** | Maintainability and documentation | 2 |
| **O** | Language and framework specifics | 0 *(secondary on multiple findings)* |
| **J** | Performance and optimization *(separate section)* | 8 |

---

## 2. Scope and Coverage

### Skipped Directories (Generated / Vendored / Local Tooling)

The following non-project directories were excluded from the line-by-line manifest:
- `.git/` — Git repository metadata
- `.venv/` — Local Python virtual environment and installed third-party packages
- `.pytest_cache/` — Pytest cache
- `__pycache__/` — Compiled Python bytecode caches
- `.agents/` — Untracked local skills checkout (excluded via `.git/info/exclude`)

### Coverage Ledger

All 36 project files (4,943 lines) were read line-by-line from line 1 to EOF and cross-checked across modules.

| # | File | Lines | Status |
| ---: | --- | ---: | --- |
| 1 | `.gitignore` | 29 | Read+Cross-checked |
| 2 | `LICENSE` | 21 | Read+Cross-checked |
| 3 | `README.md` | 105 | Read+Cross-checked |
| 4 | `pyproject.toml` | 31 | Read+Cross-checked |
| 5 | `requirements.txt` | 1 | Read+Cross-checked |
| 6 | `run.py` | 17 | Read+Cross-checked |
| 7 | `packaging/build_linux.sh` | 10 | Read+Cross-checked |
| 8 | `packaging/build_windows.ps1` | 9 | Read+Cross-checked |
| 9 | `packaging/yt-dlp-gui.spec` | 36 | Read+Cross-checked |
| 10 | `src/yt_dlp_gui/__init__.py` | 4 | Read+Cross-checked |
| 11 | `src/yt_dlp_gui/__main__.py` | 6 | Read+Cross-checked |
| 12 | `src/yt_dlp_gui/app.py` | 35 | Read+Cross-checked |
| 13 | `src/yt_dlp_gui/core/__init__.py` | 1 | Read+Cross-checked |
| 14 | `src/yt_dlp_gui/core/command_builder.py` | 247 | Read+Cross-checked |
| 15 | `src/yt_dlp_gui/core/config_store.py` | 191 | Read+Cross-checked |
| 16 | `src/yt_dlp_gui/core/dependencies.py` | 145 | Read+Cross-checked |
| 17 | `src/yt_dlp_gui/core/models.py` | 203 | Read+Cross-checked |
| 18 | `src/yt_dlp_gui/core/progress_parser.py` | 137 | Read+Cross-checked |
| 19 | `src/yt_dlp_gui/core/runner.py` | 424 | Read+Cross-checked |
| 20 | `src/yt_dlp_gui/core/terminal_launcher.py` | 180 | Read+Cross-checked |
| 21 | `src/yt_dlp_gui/ui/__init__.py` | 1 | Read+Cross-checked |
| 22 | `src/yt_dlp_gui/ui/main_window.py` | 1082 | Read+Cross-checked |
| 23 | `src/yt_dlp_gui/ui/theme.py` | 638 | Read+Cross-checked |
| 24 | `src/yt_dlp_gui/ui/widgets/__init__.py` | 1 | Read+Cross-checked |
| 25 | `src/yt_dlp_gui/ui/widgets/advanced_panel.py` | 205 | Read+Cross-checked |
| 26 | `src/yt_dlp_gui/ui/widgets/batch_panel.py` | 335 | Read+Cross-checked |
| 27 | `src/yt_dlp_gui/ui/widgets/collapsible_box.py` | 66 | Read+Cross-checked |
| 28 | `src/yt_dlp_gui/ui/widgets/log_drawer.py` | 69 | Read+Cross-checked |
| 29 | `src/yt_dlp_gui/ui/widgets/path_override_dialog.py` | 117 | Read+Cross-checked |
| 30 | `tests/__init__.py` | 1 | Read+Cross-checked |
| 31 | `tests/test_command_builder.py` | 194 | Read+Cross-checked |
| 32 | `tests/test_config_store.py` | 54 | Read+Cross-checked |
| 33 | `tests/test_dependencies.py` | 57 | Read+Cross-checked |
| 34 | `tests/test_gui.py` | 147 | Read+Cross-checked |
| 35 | `tests/test_progress_parser.py` | 54 | Read+Cross-checked |
| 36 | `tests/test_terminal_launcher.py` | 90 | Read+Cross-checked |
| | **Total** | **4,943** | **36 / 36 Read+Cross-checked** |

### Step 3 — Safe Local Tool Runs Recorded

| Check | Command | Result |
| --- | --- | --- |
| Bytecode compile | `.venv/bin/python -m compileall -q src tests run.py` | Exit `0` (clean) |
| Test suite | `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -v` | Exit `0` — 45 passed in 1.85s |
| Ruff lint | `/opt/pipx/bin/ruff check src tests run.py` | 85 diagnostics (5 unused imports `F401`, 2 `PLW1510`, 2 `RUF100`, 2 `RUF046`, 2 `I001`, 1 `PIE810`, 1 `UP035`, 70 `UP045`) |
| Mypy typecheck | `/opt/pipx/bin/mypy --python-executable .venv/bin/python src tests run.py` | 1 error (`src/yt_dlp_gui/ui/main_window.py:753` — `"QCoreApplication" has no attribute "setStyleSheet"`) |

---

## 3. Findings

### Critical

#### F-001
- **ID**: F-001
- **Title**: OS command injection and guaranteed crash on default downloads in Windows external terminal `.cmd` script
- **Severity**: Critical
- **Confidence**: Confirmed
- **Category**: I (Security) / A (Crashes and stability) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/terminal_launcher.py:96-114` (line 99); sibling input path `src/yt_dlp_gui/core/command_builder.py:133-137`
- **What is wrong**: `build_windows_batch_script()` builds the batch command via `subprocess.list2cmdline(cmd_args).replace("%", "%%")`. `subprocess.list2cmdline()` only double-quotes arguments containing spaces or tabs. It leaves `cmd.exe` shell metacharacters (`&`, `|`, `<`, `>`, `^`, `(`, `)`, `!`, `;`, `,`, `=`) completely unquoted and does not reject embedded `\r`/`\n` newlines or prevent `\"` quote-breakout in `cmd.exe`.
- **How it fails**:
  1. **Every default video download breaks immediately on Windows External Terminal mode:** `-f bv*[height<=720][ext=mp4]+ba[ext=m4a]/...` has no spaces, so `<` is emitted unquoted. `cmd.exe` parses `<` as stdin redirection and aborts with `The system cannot find the file specified.`
  2. **Every YouTube URL with `&list=` or `&t=` breaks:** `cmd.exe` splits the command at `&`, truncating the URL and running `list=...` as a separate command.
  3. **Arbitrary OS Command Execution:** A pasted or `.txt`-imported URL containing `&calc.exe`, `|powershell ...`, or `\r\n` executes arbitrary commands on Windows.
- **Evidence**: Verified directly: `build_windows_batch_script(["yt-dlp", "-f", "bv*[height<=720]+ba", "https://youtube.com/watch?v=1&list=2"])` emits `yt-dlp -f bv*[height<=720]+ba https://youtube.com/watch?v=1&list=2` with unquoted `<` and `&`.
- **Recommended fix**: Reject `\r`, `\n`, and `\x00` in any argument; instead of interpolating untrusted strings into a `.cmd` command line, serialize `cmd_args` as JSON (or an argument file) and launch a minimal PowerShell wrapper (`powershell.exe -NoProfile -ExecutionPolicy Bypass -File ...`) that invokes `& $argv[0] @rest` directly without shell metacharacter interpretation — or quote every argument containing any `cmd.exe` metacharacter safely.
- **Fix risk**: Medium — requires updating `tests/test_terminal_launcher.py` Windows wrapper assertions.
- **Status**: Verified

#### F-002
- **ID**: F-002
- **Title**: Cancelling an external terminal download on Linux kills the GUI application itself
- **Severity**: Critical
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / G (Concurrency and threading)
- **Location**: `src/yt_dlp_gui/core/terminal_launcher.py:158-171`; `src/yt_dlp_gui/core/runner.py:31-54` (lines 39-42, 49-52)
- **What is wrong**: `launch_in_external_terminal()` spawns the terminal process WITHOUT `start_new_session=True` on POSIX (unlike `_run_internal()` at `runner.py:224`), so the child terminal inherits the GUI's own process group (`pgid`). `_terminate_process_tree()` then unconditionally calls `os.killpg(os.getpgid(proc.pid), signal.SIGTERM)` (and `SIGKILL` after 3s) without checking whether `pgid == os.getpgid(0)`.
- **How it fails**: On Linux, enabling **Run in External Terminal**, starting a download, and clicking **Stop** sends `SIGTERM` to the GUI's own process group, immediately killing `yt-dlp-gui`.
- **Evidence**: `terminal_launcher.py:165-170` omits `start_new_session=True`; `runner.py:40` calls `os.killpg(os.getpgid(proc.pid), signal.SIGTERM)` unconditionally.
- **Recommended fix**: Pass `start_new_session=True` on non-Windows in `launch_in_external_terminal()`, AND guard `_terminate_process_tree()` so `os.killpg(pgid, sig)` is only called when `pgid != os.getpgid(0)` (falling back to `proc.terminate()`/`proc.kill()` otherwise).
- **Fix risk**: Low.
- **Status**: Verified

#### F-003
- **ID**: F-003
- **Title**: Windows Terminal (`wt.exe`) exits immediately, deleting the `.cmd` script before execution and breaking completion/concurrency tracking (sibling: Linux `konsole` without `--nofork`)
- **Severity**: Critical
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / G (Concurrency and threading) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/terminal_launcher.py:86-87`, `133-139`; `src/yt_dlp_gui/core/runner.py:176-210`
- **What is wrong**: On Windows 11, `wt.exe` is an activation stub that hands off to `WindowsTerminal.exe` and exits immediately with exit code `0`. `DownloadTaskWorker._run_external()` returns from `proc.wait()`, immediately deletes `spec.temp_script_path` in `finally: cleanup_temp_script(spec)`, and marks the download 100% Completed. Similarly on Linux, `konsole -e ...` without `--nofork` delegates to an existing Konsole instance and returns `0` immediately.
- **How it fails**:
  1. The temp `.cmd` script is deleted before/while `cmd.exe` inside Windows Terminal reads it (`The system cannot find the file specified`).
  2. The GUI falsely reports `"Completed"` (100%) immediately even if the download is still running or fails.
  3. Batch mode launches all queued downloads simultaneously, ignoring the 1–3 concurrency limit.
  4. Clicking **Stop** cannot terminate the running terminal process.
- **Evidence**: `terminal_launcher.py:135-139` returns `[wt_path, "--", "cmd.exe", "/c", str(temp_path)]`; `runner.py:189-210` immediately runs `cleanup_temp_script(spec)` after `proc.wait()`. `terminal_launcher.py:87` omits `--nofork` for `konsole`.
- **Recommended fix**:
  - On Windows: launch `cmd.exe /c <wrapper>` with `CREATE_NEW_CONSOLE` (which stays attached as a real waitable child process with an accurate exit code and supports cancellation), OR if using `wt.exe`, have the wrapper script clean up its own temp file on exit and coordinate completion/exit code via a sentinel file.
  - On Linux `konsole`: add `--nofork` (`[exe, "--nofork", "-e", "bash", "-c", script]`).
- **Fix risk**: Medium — update `tests/test_terminal_launcher.py` for `konsole` and Windows terminal behavior.
- **Status**: Verified

---

### High

#### F-004
- **ID**: F-004
- **Title**: Non-reentrant `_syncing_controls` flag clobbered by `_populate_format_combo()` corrupts saved settings on startup; Social Media Mode restore fails after restart
- **Severity**: High
- **Confidence**: Confirmed (reproduced live under PySide6)
- **Category**: B (Logic errors) / C (Code conflicts)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:472-490`, `550-599`, `650-717`, `731`; `README.md:19`
- **What is wrong**:
  1. `_populate_format_combo()` unconditionally sets `self._syncing_controls = True` on entry and `self._syncing_controls = False` in its `finally` block. Outer methods (`_apply_settings()`, `_on_social_mode_toggled()`, `_on_quality_changed()`, `_on_audio_extract_toggled()`) set `_syncing_controls = True` and call `_populate_format_combo()` midway through, prematurely resetting `_syncing_controls` to `False` for all subsequent widget mutations.
  2. In `_apply_settings()`, line 691 clears `_syncing_controls` right before line 697 (`social_mode_btn.setChecked(s.social_media_mode)`). If the user exited with `social_media_mode=True`, reopening the app triggers `_on_social_mode_toggled(True)`, immediately overwriting saved quality, template, and audio mode while saving a corrupted `_social_saved_state` containing `BrowserCookieSource.NONE`.
  3. Even once `_syncing_controls` is fixed, `collect_settings()` persists `social_media_mode=True` without persisting `_social_saved_state`, so toggling Social Media Mode OFF after restarting the app does nothing (contradicting `README.md:19`).
- **How it fails**: User's customized settings are overwritten on startup when Social Media Mode was active, and toggling Social Media Mode off after restart fails to restore previous settings.
- **Evidence**: Live reproduction with `AppSettings(social_media_mode=True, quality="1080p (Full HD)", filename_preset="Title + Video ID", extract_audio=True, cookies_browser="Chrome")` produced `quality=Best Available (No Cap)`, `template=Uploader - Title`, `extract_audio=False`, `_social_saved_state=(P1080, TITLE_VIDEO_ID, NONE, True)`.
- **Recommended fix**: Replace boolean `_syncing_controls` with a reentrant depth counter (`_sync_depth: int = 0`) + `@contextmanager` `_sync_guard()`. Also persist pre-social-mode state (or fall back to default `(P720, CLEAN_TITLE, NONE, False)` when toggling off with `_social_saved_state is None`).
- **Fix risk**: Low.
- **Status**: Verified

#### F-005
- **ID**: F-005
- **Title**: Auto-detected `ffmpeg` outside `PATH` shows green `"ffmpeg: Ready"` badge but is never passed via `--ffmpeg-location` to `yt-dlp`
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / C (Code conflicts) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:630-638`, `838-842`; `src/yt_dlp_gui/core/dependencies.py:65-92`
- **What is wrong**: `discover_ffmpeg()` searches fallback directories outside system `PATH` (`C:\ffmpeg\bin\ffmpeg.exe`, WinGet Packages, Scoop shims, Chocolatey, `~/.local/bin/ffmpeg`, `/opt/homebrew/bin/ffmpeg`) and returns `(path, is_override=False)`. The footer badge turns green (`"ffmpeg: Ready"`), yet `create_command_builder(for_preview=False)` sets `ffmpeg_path=self.ffmpeg_info.path if self.ffmpeg_info.is_override else None` (line 637), discarding any fallback-discovered path.
- **How it fails**: On Windows/Linux machines where `ffmpeg` lives in a fallback folder rather than `PATH`, the UI says `ffmpeg: Ready`, but `yt-dlp` runs without `--ffmpeg-location` and fails to merge MP4 streams, extract audio, or embed thumbnails.
- **Evidence**: `main_window.py:635-638` passes `yt_dlp_info.path` unconditionally on line 636, but gates `ffmpeg_info.path` behind `if self.ffmpeg_info.is_override` on line 637.
- **Recommended fix**: Track `in_path: bool` on `DependencyInfo` (or pass `ffmpeg_path=self.ffmpeg_info.path` whenever `for_preview=False` and `self.ffmpeg_info.path` is set; in preview, include `--ffmpeg-location` whenever overridden or outside `PATH`).
- **Fix risk**: Low.
- **Status**: Verified

#### F-006
- **ID**: F-006
- **Title**: Unhandled `OSError` in `closeEvent()` / `_open_path_overrides()` and un-cancellable `QThread` workers risk fatal Qt abort and orphaned processes on shutdown
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / E (Error handling) / G (Concurrency and threading)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:870-874`, `1065-1082`; `src/yt_dlp_gui/core/runner.py:57-121`
- **What is wrong**:
  1. `closeEvent()` line 1066 calls `self.config_store.save(...)` without catching `OSError`. Any write error aborts `closeEvent()` before any worker cancellation/wait runs. `_open_path_overrides()` line 873 likewise leaves `save()` unguarded.
  2. `UpdateYtDlpWorker` (`runner.py:78-121`) has no `cancel()` method, no `start_new_session=True`, no `finally` closing `proc.stdout`, and only catches `OSError`. `closeEvent()` only calls `wait(2000)` on `_update_worker` (network download easily >2s) and `_dep_worker` (two 8s timeouts = up to 16s). When `wait(2000)` times out, destroying `MainWindow` (their Qt parent) while the thread still runs triggers Qt's fatal `QThread: Destroyed while thread is still running` (`SIGABRT`) and orphans `yt-dlp -U`.
- **How it fails**: Closing the app during `yt-dlp -U`, slow startup checks, or on a read-only config directory crashes Qt or leaves orphaned processes.
- **Evidence**: `main_window.py:873, 1066, 1076-1080`; `runner.py:78-121`.
- **Recommended fix**: Wrap `config_store.save()` in `try/except OSError` (warn in `_open_path_overrides()`, swallow/log in `closeEvent()` so cleanup always proceeds). Add `cancel()` + `_proc_lock` + `start_new_session=True` + `finally` cleanup to `UpdateYtDlpWorker` (and cooperative cancellation to `DependencyCheckWorker`), calling `cancel()` before `wait()` in `closeEvent()`.
- **Fix risk**: Medium.
- **Status**: Verified

#### F-007
- **ID**: F-007
- **Title**: `DownloadTaskWorker.cancel()` and `BatchDownloadManager.stop_all()` block the Qt UI thread for up to 3–9 seconds, have a `Popen`/cancel race condition, and `Stop Queue` allows re-entrant clicks
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: G (Concurrency and threading) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/core/runner.py:31-54`, `149-155`, `179-189`, `228-252`, `330-338`; `src/yt_dlp_gui/ui/main_window.py:975-979`, `1017`; `src/yt_dlp_gui/ui/widgets/batch_panel.py:121-125`
- **What is wrong**:
  1. `cancel()` runs on the Qt UI thread and calls `_terminate_process_tree(proc)` which synchronously blocks in `proc.wait(timeout=3.0)`. `stop_all()` calls `worker.cancel()` sequentially on up to 3 workers -> up to 9s UI freeze.
  2. **Start/cancel race:** If `cancel()` fires after `subprocess.Popen(...)` (line 179/228) and before `self._proc = proc` (line 181/230), `cancel()` sees `self._proc is None` and does nothing. `_run_external()` never rechecks `_cancel_event` before `proc.wait()`, and `_run_internal()` only rechecks after a stdout line arrives.
  3. `stop_queue_btn` is never disabled on click (`batch_panel.py:124`), allowing repeated re-entrant `stop_all()` calls on the UI thread.
- **How it fails**: Clicking **Stop** / **Stop Queue** freezes the GUI window or misses cancelling a just-started process.
- **Evidence**: `runner.py:44, 155, 179-181, 228-230, 337-338`; `batch_panel.py:124`.
- **Recommended fix**: Recheck `self._cancel_event.is_set()` immediately after storing `self._proc` under `_proc_lock` and terminate right away if set; make `cancel()` non-blocking on the UI thread (dispatch `_terminate_process_tree` on a short daemon thread or send `SIGTERM` immediately and escalate asynchronously); disable `stop_queue_btn` on click.
- **Fix risk**: Medium.
- **Status**: Verified

#### F-008
- **ID**: F-008
- **Title**: `_terminate_process_tree()` does not kill child processes on Windows (orphans `ffmpeg.exe` / `yt-dlp.exe`)
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: F (Resources and memory) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/runner.py:31-54` (lines 36-37, 46-47)
- **What is wrong**: Despite its docstring (`"Gracefully terminate a subprocess and its children"`), on Windows `_terminate_process_tree()` calls only `proc.terminate()` / `proc.kill()`, which terminate only the direct child PID and leave grandchild processes (`ffmpeg.exe`, or `yt-dlp.exe` under `cmd.exe`) running.
- **How it fails**: Cancelling a download during merging/audio extraction or in external terminal mode on Windows leaves `ffmpeg.exe` / `yt-dlp.exe` running in the background, holding file locks and writing partial output.
- **Evidence**: `runner.py:36-37, 46-47`.
- **Recommended fix**: On Windows, invoke `subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=5, creationflags=CREATE_NO_WINDOW)` with `proc.kill()` fallback.
- **Fix risk**: Low.
- **Status**: Verified

#### F-009
- **ID**: F-009
- **Title**: Default `embed_thumbnail=True` breaks WAV audio and WebM video downloads out of the box
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/core/command_builder.py:90-91`, `161-162`, `195-205`; `src/yt_dlp_gui/core/models.py:125`
- **What is wrong**: `DownloadOptions.embed_thumbnail` defaults to `True`, and `CommandBuilder.build()` emits `--embed-thumbnail` unconditionally even when `AudioFormat.WAV` or `VideoContainer.WEBM` is selected. `yt-dlp`'s `EmbedThumbnailPP` rejects `.wav` and `.webm` with `PostProcessingError` (exit code `1`).
- **How it fails**: Selecting **WAV** audio or **WebM** video with default settings causes every download to fail at post-processing unless the user opens Advanced Options and manually unchecks **Embed Thumbnail**.
- **Evidence**: `models.py:125` (`embed_thumbnail: bool = True`); `command_builder.py:90-91` has no container/audio compatibility guard.
- **Recommended fix**: Omit `--embed-thumbnail` in `CommandBuilder.build()` when outputting WAV or WebM (where `yt-dlp` does not support thumbnail embedding), and note the compatibility constraint in the UI tooltip.
- **Fix risk**: Low.
- **Status**: Verified

#### F-010
- **ID**: F-010
- **Title**: POSIX `shlex.split()` corrupts Windows backslash paths in both `yt-dlp` config `-P` parsing and Custom Raw Flags (plus `#` mid-path truncation)
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: H (Input, files and paths) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/config_store.py:86`; sibling `src/yt_dlp_gui/core/command_builder.py:127`
- **What is wrong**: Both `_extract_path_from_config_text()` and `CommandBuilder.build()` call `shlex.split(...)` with default `posix=True`, treating `\` as an escape character. Additionally, `config_store.py:86` passes `comments=True`, truncating paths containing `#` mid-word (e.g. `/media/C#/videos`).
- **How it fails**:
  1. On Windows, `-P C:\Users\Alice\Videos` in `%APPDATA%\yt-dlp\config.txt` is parsed into `Path("C:UsersAliceVideos")` (all backslashes stripped), despite line 119 explicitly attempting to support Windows drive letters.
  2. On Windows, Custom Raw Flags like `--cookies C:\Users\Alice\cookies.txt` lose all backslashes (`C:UsersAlicecookies.txt`), and `"C:\Dir\"` raises `No closing quotation`.
- **Evidence**: Verified directly: `_extract_path_from_config_text(r"-P C:\Users\Alice\Videos")` returns `PosixPath('C:UsersAliceVideos')`; `shlex.split("-P /media/C#/videos", comments=True)` returns `['-P', '/media/C']`.
- **Recommended fix**: Use `posix=False` on Windows (stripping outer matching quotes from each token); in `config_store.py`, strip comments only at start-of-line or preceded by whitespace, and let the last `-P` directive win (matching `yt-dlp`).
- **Fix risk**: Medium — add unit tests for both Windows backslash paths and quoted arguments with spaces.
- **Status**: Verified

#### F-011
- **ID**: F-011
- **Title**: `ConfigStore.load()` crashes startup on invalid UTF-8 (`UnicodeDecodeError`) or wrong-typed JSON fields, and `collect_settings()` wipes `AppSettings.extra`
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / H (Input, files and paths)
- **Location**: `src/yt_dlp_gui/core/config_store.py:167-183`; `src/yt_dlp_gui/ui/main_window.py:92`, `653`, `715`, `719-747`
- **What is wrong**:
  1. `ConfigStore.load()` catches `(OSError, json.JSONDecodeError, TypeError)`, missing `UnicodeDecodeError` (which subclasses `ValueError`, not `JSONDecodeError`/`OSError`).
  2. `setattr(settings, key, value)` assigns unvalidated JSON values directly onto `AppSettings`. Wrong types (`"window_width": "980"`, `"batch_concurrency": null`, `"output_dir": 123`) crash `MainWindow.__init__` on startup with `TypeError`.
  3. `MainWindow.collect_settings()` constructs a new `AppSettings(...)` without passing `extra=self.settings.extra`, wiping `extra` on every save.
- **How it fails**: A corrupted or hand-edited `settings.json` prevents the app from starting until the user deletes the file manually.
- **Evidence**: `issubclass(UnicodeDecodeError, (OSError, json.JSONDecodeError, TypeError)) == False`; `config_store.py:173-177`; `main_window.py:92, 715, 721-747`.
- **Recommended fix**: Catch `(OSError, ValueError, TypeError)` in `ConfigStore.load()`; validate each loaded value against the default field's type (explicitly distinguishing `bool` from `int`) and clamp window/concurrency bounds; either preserve `extra` in `collect_settings()` or remove the unused `AppSettings.extra` field (see F-032).
- **Fix risk**: Low.
- **Status**: Verified

#### F-012
- **ID**: F-012
- **Title**: `DownloadTaskWorker._run_external()` passes unexpanded `output_dir` (e.g. `~/Downloads/yt-dlp`) as `cwd`, crashing with `FileNotFoundError`
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / H (Input, files and paths)
- **Location**: `src/yt_dlp_gui/core/runner.py:162-169`, `179`
- **What is wrong**: `DownloadTaskWorker.run()` calls `ensure_directory(self.output_dir)` (which expands `~` and env vars and returns the expanded `Path`) but discards its return value. `_run_external()` then passes raw `self.output_dir` to `subprocess.Popen(..., cwd=...)`, which does not expand `~` or `$HOME`/`%USERPROFILE%`.
- **How it fails**: Typing `~/Videos` or `%USERPROFILE%\Videos` into Download Folder and running in External Terminal mode immediately crashes with `FileNotFoundError`.
- **Evidence**: `runner.py:164` discards `ensure_directory()` return value; `runner.py:179` passes raw `self.output_dir`.
- **Recommended fix**: Assign `resolved_dir = ensure_directory(self.output_dir)` and pass `str(resolved_dir)` as `cwd` to `launch_in_external_terminal()`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-013
- **ID**: F-013
- **Title**: Single Download and Batch Queue lack mutual exclusion and have conflicting pinned action-bar button states
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: G (Concurrency and threading) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:390-414`, `912-919`, `958-959`, `975-979`, `1026-1060`; `src/yt_dlp_gui/ui/widgets/batch_panel.py:269-275`, `285-298`
- **What is wrong**: The pinned bottom `Download` and `Stop` buttons remain visible across both tabs alongside `BatchQueuePanel`'s separate `Start Queue` / `Stop Queue` buttons, and neither workflow blocks or tracks the other:
  1. During a running batch queue, pinned `Download` stays **enabled** and pinned `Stop` stays **disabled**. Clicking pinned `Download` on the Batch tab calls `_on_start_clicked()`, showing a false `"Queue Empty"` popup or silently dropping newly queued items.
  2. Switching to `Single URL` during an active batch lets the user run a single download concurrently with 3 batch workers (exceeding concurrency limits, interleaving logs, and racing on `archive.txt`).
  3. Switching to `Batch Queue` during a single download leaves `Start Queue` enabled while pinned `Download` is disabled.
- **How it fails**: Misleading `"Queue Empty"` dialogs, unresponsive pinned Stop button during batches, and unintended simultaneous single + batch downloads.
- **Evidence**: `main_window.py:913-916`, `1026-1054` (no mutual exclusion or pinned-button state updates).
- **Recommended fix**: Add a centralized `_sync_action_state()` helper called on tab switches and single/batch start/stop/finish events to enforce clean mutual exclusion and consistent button states (or hide/route the pinned Stop/Download buttons cleanly per active tab).
- **Fix risk**: Medium — check `tests/test_gui.py` assertions on `win.download_btn.isEnabled()`.
- **Status**: Verified

#### F-014
- **ID**: F-014
- **Title**: `format_command_for_display()` produces broken/unsafe Windows shell strings (trailing backslash quote-escape, unescaped quotes, `%`/PowerShell metacharacters)
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: H (Input, files and paths) / B (Logic errors)
- **Location**: `src/yt_dlp_gui/core/command_builder.py:234-246`
- **What is wrong**: On Windows, `format_command_for_display()` wraps arguments via `escaped = arg.replace('"', '\\"'); f'"{escaped}"'`, which:
  1. Fails to double trailing backslashes before the closing `"` (so `-P "C:\Downloads\"` escapes the closing quote in Windows `CommandLineToArgvW`, swallowing `-o` into the path).
  2. Uses `\"` for embedded quotes, which closes `cmd.exe`'s double-quoted span and leaves trailing characters unquoted.
- **How it fails**: Copying the Live Command Preview on Windows when a folder path ends with `\` (e.g. `D:\`) or contains quotes produces a broken CLI command.
- **Evidence**: `command_builder.py:241-243`.
- **Recommended fix**: Double backslashes immediately preceding `"` or the end of a quoted argument (matching Windows CRT / `CommandLineToArgvW` rules) and quote all arguments containing Windows shell metacharacters (` \t"&|<>^()%;!$`).
- **Fix risk**: Low.
- **Status**: Verified

#### F-015
- **ID**: F-015
- **Title**: Test suite uses POSIX-only `#!` shebang mock scripts that fail with `WinError 193` on Windows 11
- **Severity**: High
- **Confidence**: Confirmed
- **Category**: M (Portability and platform) / N (Maintainability and documentation)
- **Location**: `tests/test_dependencies.py:17-46`; sibling `tests/test_gui.py:29-45`, `103-148`
- **What is wrong**: `_make_fake_binary()` and `_make_mock_yt_dlp()` create extensionless Python files with `#!{sys.executable}` and `chmod(..., S_IEXEC)` and execute them directly via `subprocess.run` / `subprocess.Popen`.
- **How it fails**: Windows `CreateProcess` does not interpret `#!` shebangs; running `pytest` on Windows 11 fails 4 tests with `OSError: [WinError 193] %1 is not a valid Win32 application`.
- **Evidence**: `tests/test_dependencies.py:17-20`; `tests/test_gui.py:30-45`.
- **Recommended fix**: On `sys.platform.startswith("win")`, write the script to a `.py` file plus a companion `.cmd` launcher (`@echo off\r\n"{sys.executable}" "{py_script}" %*\r\n`) and return the `.cmd` path; retain the shebang script on POSIX.
- **Fix risk**: Low (test-only).
- **Status**: Verified

---

### Medium

#### F-016
- **ID**: F-016
- **Title**: Non-atomic `ConfigStore.save()` risks corrupting `settings.json` on crash or disk-full
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: H (Input, files and paths) / E (Error handling)
- **Location**: `src/yt_dlp_gui/core/config_store.py:185-191`
- **What is wrong**: `save()` overwrites `self.config_file` directly via `write_text()`.
- **How it fails**: A crash, kill signal, or full disk mid-write leaves `settings.json` truncated/empty, losing all user settings and path overrides.
- **Evidence**: `config_store.py:188-191`.
- **Recommended fix**: Write to a temp file in `self.config_file.parent`, `flush()` + `os.fsync()`, close, and atomically replace via `os.replace(tmp_path, self.config_file)` (unlinking temp file on failure).
- **Fix risk**: Low.
- **Status**: Verified

#### F-017
- **ID**: F-017
- **Title**: `query_yt_dlp_version()` and `query_ffmpeg_version()` omit UTF-8 encoding and have uncaught `UnicodeDecodeError` / `IndexError` crashes that leave badges stuck on "Checking..."
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / H (Input, files and paths) / O (Python specifics)
- **Location**: `src/yt_dlp_gui/core/dependencies.py:95-131` (lines 101, 108, 119, 123-124, 129); `src/yt_dlp_gui/core/runner.py:72-75`
- **What is wrong**:
  1. Both `subprocess.run(..., text=True)` calls omit `encoding="utf-8", errors="replace"`, risking uncaught `UnicodeDecodeError` on Windows ANSI code pages.
  2. `query_ffmpeg_version()` line 124 indexes `proc.stdout.strip().splitlines()[0]` without checking whether `proc.stdout.strip()` is empty (raises `IndexError` on whitespace-only output).
  3. `DependencyCheckWorker.run()` has no `try/except`, so any exception silently kills the thread without emitting `check_complete`.
- **How it fails**: Footer badges remain permanently stuck on `"Checking..."`.
- **Evidence**: `dependencies.py:101, 119, 123-124`; `runner.py:72-75`.
- **Recommended fix**: Add `encoding="utf-8", errors="replace"` and `check=False` to both `subprocess.run()` calls; guard empty `splitlines()` in `query_ffmpeg_version()`; wrap `DependencyCheckWorker.run()` in `try/except Exception` so `check_complete` is always emitted.
- **Fix risk**: Low.
- **Status**: Verified

#### F-018
- **ID**: F-018
- **Title**: Double CR (`\r\r\n`) line endings in generated Windows `.cmd` wrapper script
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: H (Input, files and paths) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/terminal_launcher.py:100-114`, `131`
- **What is wrong**: `build_windows_batch_script()` embeds `\r\n`, and line 131 writes it via `temp_path.write_text(script_content, encoding="utf-8")` without `newline=""`. On Windows, Python translates `\n` -> `\r\n`, emitting `\r\r\n` on every line.
- **How it fails**: Stray `\r` characters can break `cmd.exe` batch parsing in block constructs and arguments.
- **Evidence**: `terminal_launcher.py:101-113, 131`.
- **Recommended fix**: Pass `newline=""` to `write_text()` (or emit `\n` and let `newline="\r\n"` normalize it).
- **Fix risk**: Low.
- **Status**: Verified

#### F-019
- **ID**: F-019
- **Title**: `BatchDownloadManager` hangs in `is_running=True` and crashes on unexpected worker exception; duplicate `deleteLater()`, unclosed `proc.stdout` FD, and `assert` stripped under `-O`
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / G (Concurrency and threading) / F (Resources and memory)
- **Location**: `src/yt_dlp_gui/core/runner.py:203-210`, `228-270`, `330-424`
- **What is wrong**:
  1. If any non-`OSError` exception occurs in `DownloadTaskWorker.run()`, `task_finished` never emits while `QThread.finished` still deletes the worker via `_cleanup_worker()`, leaving a deleted C++ object in `_active_workers` (`is_running` stuck `True`, subsequent `stop_all()`/`wait_all()` crash with `RuntimeError`).
  2. `_on_worker_finished` line 411 calls `worker.deleteLater()` while `worker.finished` (line 381) also calls `_cleanup_worker` -> `worker.deleteLater()` (duplicate `deleteLater()`).
  3. `stop_all()` never emits `queue_finished` if `_pending` was non-empty and `_active_workers` was empty.
  4. `_pump_queue()` line 348 relies on `assert self._options is not None and self._builder is not None` (disabled under `python -O`).
  5. `_run_internal()` does not close `proc.stdout` in `finally`, leaking pipe FDs on early break/error.
- **How it fails**: Unexpected worker errors permanently wedge the batch queue and crash shutdown; pipe FDs leak until GC.
- **Evidence**: `runner.py:228-270, 330-348, 381, 390-392, 406-411`.
- **Recommended fix**: Wrap `DownloadTaskWorker.run()` with a catch-all `Exception` safety net guaranteeing `task_finished` emission; close `proc.stdout` in `finally`; remove duplicate `deleteLater()` at line 411 and clean `_active_workers`/`_finishing_workers` solely in `_cleanup_worker`; replace `assert` with an explicit guard; emit `queue_finished` in `stop_all()` when no active workers remain.
- **Fix risk**: Low-Medium.
- **Status**: Verified

#### F-020
- **ID**: F-020
- **Title**: `find_executable()` skips POSIX execute-bit check on `override_path`, silently falls back on invalid overrides, and `PathOverrideDialog` does not expand `~`/env vars or validate paths
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / H (Input, files and paths) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/core/dependencies.py:65-92`; `src/yt_dlp_gui/ui/widgets/path_override_dialog.py:104-109`
- **What is wrong**:
  1. `dependencies.py:78` accepts any existing `override_path` file on POSIX without checking `os.access(candidate, os.X_OK)` (unlike line 89).
  2. If the user enters a mistyped/non-existent override path, `PathOverrideDialog` accepts it with no warning and `find_executable()` silently falls back to system `PATH`, giving the user no indication their override was ignored.
  3. `PathOverrideDialog._browse_binary()` line 106 computes `Path(target_edit.text()).parent` without `.strip()`, `expandvars`, or `expanduser`, opening the file dialog in `.` for bare names or nonexistent directories.
- **How it fails**: Non-executable overrides show as found then fail downloads with `PermissionError`; typoed overrides silently use system `PATH`; Browse opens in wrong directory.
- **Evidence**: `dependencies.py:78` vs `89`; `path_override_dialog.py:106`.
- **Recommended fix**: Require `os.access(candidate, os.X_OK)` on POSIX for overrides; expand/strip `start_dir` in `_browse_binary()` (falling back to `Path.home()` if not an existing directory); warn on dialog OK when a non-empty override path cannot be resolved or is not executable.
- **Fix risk**: Low.
- **Status**: Verified

#### F-021
- **ID**: F-021
- **Title**: QSS specificity & Dark/Light theme drift: disabled `Stop`/`Download` buttons look clickable, Light Theme misses 11 selectors, and `BatchQueuePanel` hardcodes unreadable pastel status colors on Light Theme
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: K (UI and user-facing behavior) / C (Code conflicts)
- **Location**: `src/yt_dlp_gui/ui/theme.py:198-208`, `238-253`, `353-634`; `src/yt_dlp_gui/ui/widgets/batch_panel.py:219-227`
- **What is wrong**:
  1. Neither theme defines `QPushButton#DangerButton:disabled`, so disabled `Stop` / `Stop Queue` buttons stay bright red (`#c73c46` / `#dc2626`) with white text.
  2. `LIGHT_STYLESHEET` omits 11 selectors present in `DARK_STYLESHEET`, including `QPushButton#PrimaryButton:disabled` (keeping disabled `Download` / `Start Queue` buttons solid blue in Light Theme), `QComboBox QAbstractItemView`, `QCheckBox::indicator`, `:pressed`, and `:hover` states.
  3. Neither theme styles `QToolTip` or `QMenu` backgrounds despite setting global `QWidget { color: ... }`.
  4. `DARK_STYLESHEET` lines 242–253 paint `QCheckBox::indicator:checked` as a flat blue box with no checkmark or `:disabled` rule.
  5. `BatchQueuePanel.update_item_status()` hardcodes bright pastel text (`#fbbf24` yellow, `#4ade80` green) with ~1.7:1 contrast on Light Theme's white table rows.
- **How it fails**: Disabled action buttons appear clickable; Light Theme status text and opposing-OS-theme tooltips/menus are hard to read.
- **Evidence**: `theme.py:198-208, 242-253, 353-634`; `batch_panel.py:219-227`.
- **Recommended fix**: Add `#DangerButton:disabled`, `#PrimaryButton:disabled` (Light), full `QComboBox`/`QCheckBox`/`QToolTip`/`QMenu` parity in both themes, and theme-aware status colors in `BatchQueuePanel` refreshed on theme switches.
- **Fix risk**: Low.
- **Status**: Verified

#### F-022
- **ID**: F-022
- **Title**: `BatchQueuePanel` corrupts row progress labels on `Clear Completed`, keeps stale `item.progress`, lacks `DOWNLOADING` bar reset, and leaves `clear_completed_btn` enabled while running
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/widgets/batch_panel.py:205-241`, `269-275`, `313-333`
- **What is wrong**:
  1. `_rebuild_table()` lines 330–332 call `update_item_progress()` AFTER `update_item_status()` when `item.progress > 0`, overwriting `"Failed"` / `"Stopped"` progress labels with old percentages (e.g. `"63.4%"`).
  2. `update_item_status()` resets `pbar.setValue(0)` for `QUEUED` without resetting `item.progress = 0.0`.
  3. `update_item_status()` has no `QueueItemStatus.DOWNLOADING` branch, so resuming a `STOPPED` row leaves `"Stopped"` in its progress bar until the first yt-dlp progress line arrives.
  4. `set_running(True)` omits `clear_completed_btn`, allowing mid-run table rebuilds that reset active rows with `progress == 0` to `"Queued"`.
- **How it fails**: Queue progress bars display stale or contradictory statuses after `Clear Completed` or resuming stopped jobs.
- **Evidence**: `batch_panel.py:229-240, 269-275, 328-332`.
- **Recommended fix**: Reset `item.progress = 0.0` on `QUEUED`; add a `DOWNLOADING` branch in `update_item_status()`; disable `clear_completed_btn` while running; remove completed rows in-place (or apply progress before status in `_rebuild_table()`).
- **Fix risk**: Low.
- **Status**: Verified

#### F-023
- **ID**: F-023
- **Title**: `BatchQueuePanel.retry_failed()` resets `FAILED`/`STOPPED` items to `QUEUED` before start validation succeeds (and `_start_batch_queue` lacks empty-list guard)
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/widgets/batch_panel.py:299-311`; `src/yt_dlp_gui/ui/main_window.py:1026-1050`
- **What is wrong**: `retry_failed()` overwrites every `FAILED`/`STOPPED` item to `QUEUED` ("Queued for retry") before emitting `start_queue_requested`. If `_start_batch_queue()` rejects the launch (missing `yt-dlp`, unwritable folder, or invalid `CommandBuilder` options), the failed items have already lost their `FAILED` status and error tooltips. Additionally, `main_window.py:1042` indexes `items[0].url` without checking `if not items: return`.
- **How it fails**: Failed error details disappear if retry fails pre-flight validation; clicking **Retry Failed** again says `"No Failed Items"`.
- **Evidence**: `batch_panel.py:303-311`; `main_window.py:1027-1045`.
- **Recommended fix**: Guard `if not items: return` in `_start_batch_queue()`, and only reset items to `QUEUED` after pre-flight validation succeeds.
- **Fix risk**: Low.
- **Status**: Verified

#### F-024
- **ID**: F-024
- **Title**: `BatchQueuePanel.import_from_txt()` reads with `utf-8` instead of `utf-8-sig`, corrupting line 1 of Windows UTF-8 BOM `.txt` files
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: H (Input, files and paths) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/ui/widgets/batch_panel.py:147-149`, `172`
- **What is wrong**: `Path(file_path).read_text(encoding="utf-8", errors="ignore")` preserves any leading UTF-8 BOM (`\ufeff`), which `str.strip()` does not remove.
- **How it fails**: On Windows `.txt` files saved with UTF-8 BOM, line 1 becomes `\ufeffhttps://...` (failing in `yt-dlp`) or `\ufeff# comment` (bypassing `startswith("#")` and enqueueing a comment as a URL).
- **Evidence**: `batch_panel.py:172`; verified `"\ufeffhttps://example.com".strip().startswith("\ufeff") is True`.
- **Recommended fix**: Use `encoding="utf-8-sig"` in `read_text()` and `.lstrip("\ufeff")` in `add_urls()`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-025
- **ID**: F-025
- **Title**: `MainWindow` leaks finished `QThread` worker objects (`_dep_worker`, `_update_worker`, `_single_worker`) and has a post-finish re-entry race
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: F (Resources and memory) / G (Concurrency and threading)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:806-812`, `887-890`, `918-919`, `962-973`, `993-1010`
- **What is wrong**:
  1. `MainWindow` creates `_dep_worker`, `_update_worker`, and `_single_worker` with `parent=self` and never connects `finished` to `deleteLater()`, leaking every finished `QThread` C++ object until app exit.
  2. `_on_single_finished()` runs on `task_finished` (emitted inside `run()` before OS thread exit) and immediately re-enables `download_btn`, while `start_single_download()` checks `if self._single_worker.isRunning(): return` — so an immediate re-click can be silently dropped (or overwrite `_single_worker` before thread teardown).
- **How it fails**: Gradual `QThread` leaks across long sessions and dropped rapid re-clicks after download completion.
- **Evidence**: `main_window.py:806-812, 887-890, 918, 962-973, 996`.
- **Recommended fix**: Connect `worker.finished` to cleanup slots calling `worker.deleteLater()` and clearing references safely; track active state cleanly without dropping immediate restarts.
- **Fix risk**: Low.
- **Status**: Verified

#### F-026
- **ID**: F-026
- **Title**: Packaging scripts omit `PySide6` installation, run unpinned `pip install --upgrade pyinstaller` (breaking PEP 668 Linux & offline builds), and `build_windows.ps1` ignores `$LASTEXITCODE`
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: L (Build, config and dependencies) / M (Portability and platform)
- **Location**: `packaging/build_linux.sh:7-8`; `packaging/build_windows.ps1:1`, `6-9`
- **What is wrong**:
  1. Neither script installs `requirements.txt` (`PySide6>=6.6.0`).
  2. Both run unpinned `pip install --upgrade pyinstaller` on every build (failing on PEP 668 Debian/Ubuntu/Mint outside a venv and breaking offline builds).
  3. In `build_windows.ps1`, `$ErrorActionPreference = "Stop"` does not halt Windows PowerShell 5.1 when native executables (`python`) return non-zero exit codes, so failed builds still print `"Build complete: dist\yt-dlp-gui.exe"` and exit `0`.
- **How it fails**: Packaging fails on clean environments or reports false success on Windows.
- **Evidence**: `build_linux.sh:7-8`; `build_windows.ps1:1, 6-9` (zero `$LASTEXITCODE` checks).
- **Recommended fix**: Verify/install `-r requirements.txt` and `pyinstaller>=6.6.0` (preferring an active venv and skipping `--upgrade` when already installed); check `if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }` after each `python` invocation in `build_windows.ps1`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-027
- **ID**: F-027
- **Title**: `open_folder_in_file_manager()` leaks unwaited `Popen` processes (zombies + `ResourceWarning`) on Linux/macOS
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: F (Resources and memory) / E (Error handling)
- **Location**: `src/yt_dlp_gui/core/config_store.py:148-156`
- **What is wrong**: `subprocess.Popen(["xdg-open", str(target)])` / `["open", ...]` discards the `Popen` handle without `start_new_session=True`, without redirecting stdio to `DEVNULL`, and without reaping.
- **How it fails**: Emits `ResourceWarning: subprocess is still running`, creates zombie processes on Linux until the GUI exits, and leaks desktop-environment stderr noise.
- **Evidence**: `config_store.py:153-156`.
- **Recommended fix**: Pass `stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True` (or use Qt's `QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))` in the UI with `open_folder_in_file_manager` as fallback).
- **Fix risk**: Low.
- **Status**: Verified

#### F-028
- **ID**: F-028
- **Title**: Enabling both "Embed Subtitles" and "Save Separate `.srt` File" causes `yt-dlp` to delete the `.srt` after embedding
- **Severity**: Medium
- **Confidence**: Likely
- **Category**: B (Logic errors) / N (Maintainability and documentation)
- **Location**: `src/yt_dlp_gui/core/command_builder.py:82-87`; `README.md:22`
- **What is wrong**: When both checkboxes are checked, `CommandBuilder` emits `--write-subs --write-auto-subs --sub-langs en.* --embed-subs --convert-subs srt`. In `yt-dlp`, `EmbedSubtitlePP` deletes downloaded/converted subtitle files after embedding them into the media container unless kept.
- **How it fails**: Checking both checkboxes as advertised in `README.md:22` produces an embedded subtitle track with no standalone `.srt` file left on disk.
- **Evidence**: `command_builder.py:82-87`. *(Note: `yt-dlp` is not installed in this VM to live-verify; confirm with a real `yt-dlp` binary.)*
- **Recommended fix**: Document/warn about `yt-dlp`'s subtitle-cleanup behavior when `--embed-subs` is active (or offer `--keep-video` / postprocessor-specific behavior if appropriate, without inadvertently retaining raw unmerged streams).
- **Fix risk**: Low.
- **Status**: Deferred

#### F-029
- **ID**: F-029
- **Title**: `get_system_yt_dlp_config_candidates()` misses `%APPDATA%\yt-dlp.conf(.txt)` / `AppData\Roaming` fallback and leaks host env vars when `home_dir` is overridden
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / C (Code conflicts) / M (Portability and platform)
- **Location**: `src/yt_dlp_gui/core/config_store.py:31-54` (compare `17-28`)
- **What is wrong**:
  1. On Windows, when `APPDATA` is unset, `get_system_yt_dlp_config_candidates()` skips `AppData\Roaming\yt-dlp\...` completely (contradicting `get_app_config_dir()` line 24).
  2. Omits standard yt-dlp Windows config paths `%APPDATA%\yt-dlp.conf` and `%APPDATA%\yt-dlp.conf.txt`.
  3. When a caller passes an explicit `home_dir` for isolation/testing, lines 40 and 47 still read `os.environ["APPDATA"]` / `os.environ["XDG_CONFIG_HOME"]`, leaking host config paths ahead of `home_dir`.
- **How it fails**: Misses valid Windows user configs and causes non-deterministic behavior when `home_dir` is explicitly supplied.
- **Evidence**: `config_store.py:39-53`.
- **Recommended fix**: Add `AppData\Roaming` fallback and `%APPDATA%\yt-dlp.conf(.txt)`; only read `APPDATA`/`XDG_CONFIG_HOME` when `home_dir is None` (or accept an optional `env` parameter).
- **Fix risk**: Low.
- **Status**: Verified

#### F-030
- **ID**: F-030
- **Title**: `_build_download_section()` accepts invalid timestamps (`99:99:99`) and inverted ranges (`start >= end`)
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / H (Input, files and paths)
- **Location**: `src/yt_dlp_gui/core/command_builder.py:19`, `210-225`
- **What is wrong**: `TIMESTAMP_RE` accepts minutes/seconds `>= 60` (`00:75`, `99:99:99`), and `_build_download_section()` does not verify `start < end`.
- **How it fails**: Invalid clip ranges pass GUI validation and fail mid-download in `yt-dlp`/`ffmpeg`.
- **Evidence**: `command_builder.py:19, 210-225`.
- **Recommended fix**: Parse validated timestamps into seconds (requiring minutes and seconds `< 60`) and raise `CommandBuilderError` if both are provided and `start_sec >= end_sec`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-031
- **ID**: F-031
- **Title**: Misleading test name (`test_batch_queue_concurrent_execution_and_retry` tests neither retry nor concurrency), weak terminal argv check, and zero automated tests for critical paths
- **Severity**: Medium
- **Confidence**: Confirmed
- **Category**: N (Maintainability and documentation)
- **Location**: `tests/test_gui.py:117-148`; `tests/test_terminal_launcher.py:37-52`; `tests/` (repo-wide)
- **What is wrong**:
  1. `test_batch_queue_concurrent_execution_and_retry` never calls `retry_failed()` and never asserts peak concurrency `> 1` (a serial runner passes identically).
  2. `test_linux_terminal_argv_formats` asserts only `argv[:len(expected_prefix)] == expected_prefix`, never checking `len(argv)` or the bash script argument.
  3. Zero automated tests exist for `closeEvent`, cancellation (`stop_single_download`, `stop_all`, `cancel`), `PathOverrideDialog`, `DependencyCheckWorker`, `UpdateYtDlpWorker`, `launch_in_external_terminal`, `format_command_for_display(..., "win32")`, `import_from_txt`, or `MainWindow` settings save/reload round-trip.
- **How it fails**: Regressions in cancellation, retry, shutdown, Windows quoting, and path overrides pass CI undetected.
- **Evidence**: Repo-wide grep for `retry_failed`, `stop_single`, `stop_all`, `closeEvent`, `PathOverrideDialog`, `UpdateYtDlpWorker`, `launch_in_external_terminal`, `format_command_for_display` in `tests/` returned 0 matches.
- **Recommended fix**: Expand tests to cover `retry_failed()`, real concurrency verification, full terminal argv length/content, cancellation, `closeEvent`, `PathOverrideDialog`, Windows quoting/paths, and settings reload.
- **Fix risk**: Low (test-only).
- **Status**: Verified

---

### Low

#### F-032
- **ID**: F-032
- **Title**: Dead no-op `display_binary` parameter, unused dataclass fields (`QueueItem.error_message`, `AppSettings.extra`, unread `DependencyInfo.name`), unconnected `CollapsibleBox.toggled` signal, and 5 unused imports
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: D (Code that goes nowhere)
- **Location**: `src/yt_dlp_gui/core/command_builder.py:5,15,43,54-55`; `src/yt_dlp_gui/core/models.py:151,171,203`; `src/yt_dlp_gui/core/runner.py:18`; `src/yt_dlp_gui/ui/main_window.py:45`; `src/yt_dlp_gui/ui/widgets/collapsible_box.py:14,59`; `tests/test_dependencies.py:5`
- **What is wrong**: `CommandBuilder.build(..., display_binary=False)` is never called and lines 54–55 (`if display_binary and binary == "yt-dlp": binary = "yt-dlp"`) are a literal no-op; `QueueItem.error_message` and `AppSettings.extra` are unused; `DependencyInfo.name` is never read; `CollapsibleBox.toggled` is emitted even on no-op calls and never connected; 5 imports are unused (`os` and `QualityPreset` in `command_builder.py`, `DependencyInfo` in `runner.py`, `QueueItemStatus` in `main_window.py`, `os` in `tests/test_dependencies.py`).
- **How it fails**: Dead code obscures intent and misleads maintainers.
- **Evidence**: Verified via AST scan, `ruff`, and repo-wide `grep` (full proof in Section 5).
- **Recommended fix**: Remove unused imports, dead `display_binary` parameter/branch, and unused `QueueItem.error_message` / `AppSettings.extra` (or wire them); deduplicate `CollapsibleBox.set_expanded()` with `if self._expanded == expanded: return`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-033
- **ID**: F-033
- **Title**: Temporary `.cmd` script leaked if `write_text()` or `subprocess.Popen()` raises `OSError`
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: E (Error handling) / F (Resources and memory)
- **Location**: `src/yt_dlp_gui/core/terminal_launcher.py:128-131`, `164-171`
- **What is wrong**: If `temp_path.write_text(...)` or `subprocess.Popen(...)` raises `OSError`, the temp file created via `mkstemp()` is never unlinked (and in `runner.py:179`, `spec` remains `None` so `finally: cleanup_temp_script(spec)` cannot clean it up).
- **How it fails**: Orphaned `yt_dlp_gui_*.cmd` files accumulate in `%TEMP%` on launch failure.
- **Evidence**: `terminal_launcher.py:128-131, 164-171`.
- **Recommended fix**: Wrap `write_text()` and `Popen()` in `try/except` blocks that unlink the temp script before re-raising.
- **Fix risk**: Low.
- **Status**: Verified

#### F-034
- **ID**: F-034
- **Title**: `progress_parser.py` misses alphanumeric/hyphenated format IDs (`.f251-drc.webm`), `"Unknown B/s"` speed, and uses unanchored `PROGRESS_RE.search()`
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: B (Logic errors)
- **Location**: `src/yt_dlp_gui/core/progress_parser.py:14-18`, `44-51`, `60`
- **What is wrong**: `_title_from_path()` regex `r"\.f\d+\.[^.]+$"` only strips numeric format IDs, leaving `.f251-drc` or `.f140-1` in detected titles; `PROGRESS_RE` misses `"Unknown B/s"` (capturing `"Unknown"`) and uses unanchored `.search()`.
- **How it fails**: Detected titles in the batch table include format suffixes like `Video.f251-drc`.
- **Evidence**: Verified directly: `parse_yt_dlp_line("[download] Destination: /tmp/Video.f251-drc.webm").detected_title == "Video.f251-drc"`.
- **Recommended fix**: Generalize regex to `r"\.f\d+(?:-[A-Za-z0-9_]+)?\.[^.]+$"` (or `r"\.f[A-Za-z0-9_-]+\.[^.]+$"`), allow `(?:\s+(?:speed|B/s))?`, and anchor `PROGRESS_RE` with `^` + `.match()`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-035
- **ID**: F-035
- **Title**: Unbound `QTimer.singleShot` lambda in `_copy_command_preview()` can fire after widget deletion and races on double-clicks
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: A (Crashes and stability) / G (Concurrency and threading)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:790-795`
- **What is wrong**: `QTimer.singleShot(1400, lambda: self.copy_cmd_btn.setText("Copy"))` passes no context `QObject`, so closing and destroying `MainWindow` within 1.4s while the event loop continues raises `RuntimeError`, and clicking Copy twice resets `"Copied!"` prematurely.
- **How it fails**: Possible `RuntimeError` during fast teardown; flickering `"Copied!"` label on double-clicks.
- **Evidence**: `main_window.py:795`.
- **Recommended fix**: Use a reusable single-shot `QTimer(self)` child owned by `MainWindow` (`.start(1400)` resets countdown and auto-cancels on destruction).
- **Fix risk**: Low.
- **Status**: Verified

#### F-036
- **ID**: F-036
- **Title**: `_on_dependencies_checked()` re-enables `update_yt_dlp_btn` while `UpdateYtDlpWorker` is actively running
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: B (Logic errors) / K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:828`, `885-896`
- **What is wrong**: If the user opens `Paths...` and clicks OK while `yt-dlp -U` is running, `_on_dependencies_checked()` unconditionally calls `self.update_yt_dlp_btn.setEnabled(True)`.
- **How it fails**: Button becomes clickable while still showing `"Updating..."` and silently no-ops when pressed.
- **Evidence**: `main_window.py:828` vs `885-886`.
- **Recommended fix**: Gate enabling `update_yt_dlp_btn` on `not (self._update_worker is not None and self._update_worker.isRunning())`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-037
- **ID**: F-037
- **Title**: Unsupported CSS properties `text-transform` and `letter-spacing` in QSS stylesheets
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: K (UI and user-facing behavior) / L (Build, config and dependencies)
- **Location**: `src/yt_dlp_gui/ui/theme.py:52-53`, `400-401`
- **What is wrong**: `QLabel#SectionTitle` sets `text-transform: uppercase;` and `letter-spacing: 0.6px;`, which Qt Style Sheets ignore.
- **How it fails**: Silently ignored rules; headings render without letter-spacing/CSS uppercase transform.
- **Evidence**: `theme.py:52-53, 400-401`.
- **Recommended fix**: Remove unsupported QSS properties and apply `.upper()` / `QFont.setLetterSpacing()` in Python if desired.
- **Fix risk**: Low.
- **Status**: Verified

#### F-038
- **ID**: F-038
- **Title**: `LogConsoleWidget.append_line()` forcibly clears user text selection and yanks scroll position to bottom on every line
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/widgets/log_drawer.py:57-61`
- **What is wrong**: Every incoming log line moves `textCursor` to `End`, clearing any user selection and forcing scroll back to bottom.
- **How it fails**: Users cannot scroll up or highlight error text while logs are streaming.
- **Evidence**: `log_drawer.py:59-61`.
- **Recommended fix**: Only auto-scroll `verticalScrollBar().setValue(sb.maximum())` when the scrollbar was already at/near bottom before appending, without touching `textCursor()`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-039
- **ID**: F-039
- **Title**: Live Command Preview ignores Batch Queue tab, URLs added mid-batch sit queued silently, and `_apply_theme()` mishandles non-canonical theme strings
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: K (UI and user-facing behavior)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:640-645`, `749-758`; `src/yt_dlp_gui/ui/widgets/batch_panel.py:71-78`, `269-275`
- **What is wrong**:
  1. `_refresh_command_preview()` always reads `self.url_input.text()`, ignoring the Batch Queue tab.
  2. `add_to_queue_btn` and `import_txt_btn` stay enabled while a batch is running, appending rows that `BatchDownloadManager` never picks up because `start()` snapshots `_pending` once.
  3. `_apply_theme()` does not normalize unknown theme strings (e.g. `"DARK"`), inverting the toggle button label.
- **How it fails**: Minor UX confusion when managing batches or editing theme in `settings.json`.
- **Evidence**: `main_window.py:643, 749-758`; `batch_panel.py:269-275`; `runner.py:315`.
- **Recommended fix**: Normalize `theme = "light" if theme == "light" else "dark"`; either support `enqueue()` on `BatchDownloadManager` during a running batch or disable add/import buttons while running; preview selected batch URL or `<BATCH_URL>` on Batch tab.
- **Fix risk**: Low.
- **Status**: Verified

#### F-040
- **ID**: F-040
- **Title**: `packaging/yt-dlp-gui.spec` enables `upx=True`, risking Windows Defender false positives and Qt6 DLL load failures
- **Severity**: Low
- **Confidence**: Likely
- **Category**: L (Build, config and dependencies) / M (Portability and platform)
- **Location**: `packaging/yt-dlp-gui.spec:33`
- **What is wrong**: `upx=True` compresses bundled executables/DLLs when UPX is installed, a well-known trigger for Windows Defender false positives and Qt6 binary corruption.
- **How it fails**: Packaged Windows binary may be quarantined or fail to load Qt6 DLLs.
- **Evidence**: `packaging/yt-dlp-gui.spec:33`.
- **Recommended fix**: Set `upx=False`.
- **Fix risk**: Low.
- **Status**: Verified

#### F-041
- **ID**: F-041
- **Title**: Static-type & minor hygiene defects (`mypy` `QCoreApplication.setStyleSheet`, `ensure_directory("")`, `"ERROR:" in line` false positive, `core/__init__.py` docstring, duplicate `--`, unused `# noqa`)
- **Severity**: Low
- **Confidence**: Confirmed
- **Category**: N (Maintainability and documentation) / B (Logic errors)
- **Location**: `src/yt_dlp_gui/ui/main_window.py:751-753`, `1065`; `src/yt_dlp_gui/core/config_store.py:141-145`; `src/yt_dlp_gui/core/runner.py:238-239`; `src/yt_dlp_gui/core/__init__.py:1`; `src/yt_dlp_gui/core/command_builder.py:130-137`; `run.py:13`; `src/yt_dlp_gui/ui/widgets/advanced_panel.py:54`
- **What is wrong**:
  1. `mypy` flags `main_window.py:753`: `QApplication.instance()` is typed as `QCoreApplication | None`, which lacks `setStyleSheet` (`isinstance(app, QApplication)` fixes it cleanly).
  2. `ensure_directory("")` silently resolves to CWD (`.`) and does not call `.resolve()` despite its docstring.
  3. `runner.py:238` checks `"ERROR:" in line` instead of `line.startswith("ERROR:")`, allowing a video title containing `"ERROR:"` to overwrite `last_error_line`.
  4. `core/__init__.py:1` claims the entire `core` package is `"testable without Qt"`, yet `core/runner.py` imports `PySide6.QtCore`.
  5. `command_builder.py:135` appends a second `--` if `custom_raw_flags` already ends with `--` and `url` starts with `-`.
  6. `ruff` reports unused `# noqa: N802` (`main_window.py:1065`) and `# noqa: E402` (`run.py:13`), plus redundant `int(round(...))` (`main_window.py:983`, `batch_panel.py:251`), `Callable` imported from `typing` instead of `collections.abc`, and unsorted imports (`run.py`, `tests/test_command_builder.py`).
  7. `advanced_panel.py:54` tooltip cites only `~/.config/yt-dlp/config` even on Windows.
- **How it fails**: Static analysis fails (`mypy` 1 error), minor edge-case bugs and doc inaccuracies.
- **Evidence**: Direct `mypy` and `ruff` output recorded in Section 2 + direct code inspection.
- **Recommended fix**: Narrow `isinstance(app, QApplication)`, reject blank paths in `ensure_directory()` and call `.resolve()`, use `line.startswith("ERROR:")`, guard `"--" not in extra`, update docstrings/tooltips, and clean up `ruff` warnings.
- **Fix risk**: Low.
- **Status**: Verified

---

### Info

#### F-042
- **ID**: F-042
- **Title**: LGPLv3 compliance notice for PyInstaller onefile bundling of PySide6 under MIT license & unpinned `PySide6>=6.6.0` upper bound
- **Severity**: Info
- **Confidence**: Confirmed
- **Category**: L (Build, config and dependencies)
- **Location**: `LICENSE:1-21`; `pyproject.toml:11-14`; `requirements.txt:1`; `packaging/yt-dlp-gui.spec:23-36`
- **What is wrong**: Project uses MIT license while bundling PySide6 (LGPLv3) in a onefile PyInstaller executable (`a.binaries`), and `PySide6>=6.6.0` has no `<7.0` major-version cap.
- **How it fails**: Distributing standalone onefile binaries requires LGPLv3 notice/relinking consideration (simpler with `--onedir` + bundled Qt license notice), and an eventual PySide6 7.x release could introduce breaking changes.
- **Evidence**: `LICENSE`, `pyproject.toml:13`, `packaging/yt-dlp-gui.spec:23-36`.
- **Recommended fix**: Cap `PySide6>=6.6.0,<7.0` in `pyproject.toml` and `requirements.txt`, and include third-party Qt/PySide6 LGPLv3 notices if publishing prebuilt binaries.
- **Fix risk**: Low.
- **Status**: Deferred

---

## 4. Optimization Opportunities (Category J — Behavior-Preserving Only)

1. **OPT-001 — Lazy, depth-bounded WinGet fallback search (`src/yt_dlp_gui/core/dependencies.py:22-52, 88-90`)**
   - *Detail*: `_candidate_search_paths()` eagerly runs recursive `winget_pkgs.glob(f"**/{exe}")` across the entire WinGet Packages tree BEFORE `find_executable()` checks fast fixed paths (`WinGet\Links`, `scoop\shims`, `C:\ffmpeg\bin`). Converting to a lazy generator and bounding search depth avoids multi-second I/O spikes on Windows startup.
   - *Expected benefit*: Significantly faster Windows startup & Paths dialog refresh on systems with many WinGet packages.
   - *Risk*: Low.

2. **OPT-002 — Gate `_refresh_command_preview()` during control sync and eliminate double emit in `AdvancedOptionsPanel._on_social_toggled()` (`src/yt_dlp_gui/ui/widgets/advanced_panel.py:179-181`, `src/yt_dlp_gui/ui/main_window.py:550-599, 640-717`)**
   - *Detail*: `_on_social_toggled()` fires both `social_mode_toggled` and `options_changed`, triggering two consecutive preview rebuilds; `_apply_settings()` triggers ~10 redundant rebuilds before the final call at line 99. Checking `if self._sync_depth > 0: return` inside `_refresh_command_preview()` collapses them into one.
   - *Expected benefit*: Cleaner signal flow, fewer redundant `DownloadOptions` + `shlex` calls.
   - *Risk*: Low.

3. **OPT-003 — Hoist enum lookup dicts to module-level constants (`src/yt_dlp_gui/core/models.py:20-29, 54-62`)**
   - *Detail*: `QualityPreset.max_height` and `FilenameTemplatePreset.template` allocate a fresh `dict` on every property access.
   - *Expected benefit*: Minor reduction in repeated allocations on every keystroke/preview update.
   - *Risk*: Low.

4. **OPT-004 — Consolidate `DARK_STYLESHEET` and `LIGHT_STYLESHEET` into a shared palette template (`src/yt_dlp_gui/ui/theme.py:5-634`)**
   - *Detail*: Both stylesheets duplicate ~300 lines of identical layout/border rules and have already drifted by 11 selectors.
   - *Expected benefit*: Halves QSS maintenance burden and prevents Dark/Light selector drift.
   - *Risk*: Low–Medium (verify both themes visually).

5. **OPT-005 — Remove completed rows in-place in `BatchQueuePanel.clear_completed()` (`src/yt_dlp_gui/ui/widgets/batch_panel.py:313-333`)**
   - *Detail*: Instead of clearing the entire `QTableWidget` and reconstructing every remaining row and `QProgressBar`, remove completed rows in reverse index order and re-index `_row_by_id`.
   - *Expected benefit*: Eliminates table flicker and prevents `_rebuild_table()` from clobbering surviving rows.
   - *Risk*: Low.

6. **OPT-006 — Pre-define theme-keyed `QColor` status maps (`src/yt_dlp_gui/ui/widgets/batch_panel.py:219-225`)**
   - *Detail*: Avoids allocating 5 `QColor` instances and a dict on every status update.
   - *Expected benefit*: Minor allocation savings; pairs directly with F-021.
   - *Risk*: Low.

7. **OPT-007 — Hoist inline `from PySide6.QtWidgets import QSizePolicy` to top-level imports (`src/yt_dlp_gui/ui/main_window.py:234`)**
   - *Detail*: Currently re-executed on every tab switch.
   - *Expected benefit*: Idiomatic imports and cleaner code.
   - *Risk*: Low.

8. **OPT-008 — Exclude additional unused PySide6 modules in PyInstaller spec (`packaging/yt-dlp-gui.spec:17`)**
   - *Detail*: Audit PyInstaller's bundle manifest and exclude unused Qt modules (`QtQml`, `QtQuick`, `Qt3D*`, `QtMultimedia*`, `QtSql`, `QtPdf`, etc.).
   - *Expected benefit*: Smaller standalone executable and faster cold startup.
   - *Risk*: Medium (requires testing built binary).

---

## 5. Dead Code Inventory

Every entry below was proven via AST unused-symbol inspection + repo-wide `grep` across `src/`, `tests/`, `packaging/`, `run.py`, `pyproject.toml`, `requirements.txt`, and `README.md`.

### Strictly Unused (Zero Runtime or Test Consumers)

| Symbol / Item | Location | Proof |
| --- | --- | --- |
| `import os` | `src/yt_dlp_gui/core/command_builder.py:5` | 0 AST references in file; confirmed by `ruff F401` |
| `QualityPreset` import | `src/yt_dlp_gui/core/command_builder.py:15` | 0 AST references in file; confirmed by `ruff F401` |
| `DependencyInfo` import | `src/yt_dlp_gui/core/runner.py:18` | 0 AST references in file (comment-only on line 60); confirmed by `ruff F401` |
| `QueueItemStatus` import | `src/yt_dlp_gui/ui/main_window.py:45` | 0 AST references in file; confirmed by `ruff F401` |
| `import os` | `tests/test_dependencies.py:5` | 0 AST references in file; confirmed by `ruff F401` |
| `display_binary: bool = False` param & lines 54–55 | `src/yt_dlp_gui/core/command_builder.py:43, 51, 54-55` | 0 call sites across repo; `if display_binary and binary == "yt-dlp": binary = "yt-dlp"` is a no-op |
| `QueueItem.error_message` field | `src/yt_dlp_gui/core/models.py:171` | 1 hit in entire repo (definition only); errors use `QueueItem.detail` |
| `AppSettings.extra` field | `src/yt_dlp_gui/core/models.py:203` | Definition only; never read/written and dropped by `MainWindow.collect_settings()` |
| `DependencyInfo.name` field (unread) | `src/yt_dlp_gui/core/models.py:151` | Passed to constructors (`dependencies.py`, `main_window.py`, `test_gui.py`), 0 reads of `.name` anywhere in repo |
| `CollapsibleBox.toggled` signal | `src/yt_dlp_gui/ui/widgets/collapsible_box.py:14, 59` | Emitted on line 59; 0 `.toggled.connect(...)` listeners across repo |
| Defensive unreachable enum fallbacks | `src/yt_dlp_gui/core/command_builder.py:163, 207` | All 5 `AudioFormat` and 4 `VideoContainer` members are handled above lines 163 and 207 |

### Test-Only / Pass-Through Helpers (Confirmed NOT Dead)

- `MainWindow.current_format()` (`main_window.py:460`) — used in `tests/test_gui.py:73`.
- `BatchQueuePanel.total_items()` (`batch_panel.py:334`) — used in `tests/test_gui.py:131, 147`.
- `ProgressEvent.speed`, `.eta`, `.size`, `.phase` (`progress_parser.py:36-39`) — asserted in `tests/test_progress_parser.py` (unused by `runner.py`).
- `DownloadOptions.social_media_mode` (`models.py:121`) — round-tripped from `build_options()` to `collect_settings()` (unused by `CommandBuilder`).

---

## 6. Cross-File Conflicts

1. **Windows metacharacter quoting conflict (`command_builder.py:241` vs `terminal_launcher.py:99`)**: Display formatter quotes `&|<>^()%`, while `.cmd` execution wrapper uses `subprocess.list2cmdline().replace("%", "%%")`, leaving `<&|>` unquoted (F-001).
2. **`ffmpeg` fallback discovery vs execution (`dependencies.py:88-90` + `main_window.py:838-842` vs `main_window.py:637`)**: Non-PATH `ffmpeg` displays green `"ffmpeg: Ready"` yet `--ffmpeg-location` is omitted at runtime (F-005).
3. **Nested `_syncing_controls` reset (`main_window.py:473-489` vs `560-597, 651-717`)**: `_populate_format_combo()` resets outer callers' sync guard mid-operation (F-004).
4. **POSIX process-group kill vs external terminal launch (`runner.py:40` vs `terminal_launcher.py:165-170`)**: `_terminate_process_tree()` assumes child has its own session, but external terminal launcher omits `start_new_session=True` (F-002).
5. **Windows backslash path handling (`config_store.py:119` vs `config_store.py:86` & `command_builder.py:127`)**: Drive-letter parser expects `C:\path` while `shlex.split(..., posix=True)` strips backslashes first (F-010).
6. **Social Media Mode restore claim vs persistence (`README.md:19` vs `main_window.py:579, 697, 731`)**: Sticky `social_media_mode=True` loses `_social_saved_state` across restarts (F-004).
7. **Pinned bottom action bar vs Batch Queue controls (`main_window.py:913-916, 1052-1060` vs `batch_panel.py:269-275`)**: Pinned Download/Stop buttons desync from Batch Queue state (F-013).
8. **Dark vs Light Theme selector parity (`theme.py:5-351` vs `theme.py:353-634` + `batch_panel.py:219-227`)**: 11 QSS selectors missing in Light Theme plus dark-only hardcoded status colors (F-021).
9. **Packaging dependency manifests (`pyproject.toml:12-21` vs `packaging/build_linux.sh:7`, `packaging/build_windows.ps1:6`)**: Build scripts skip `PySide6` and install unpinned `pyinstaller` (F-026).
10. **Windows 11 target claim vs POSIX-only test scripts (`README.md:3`, `pyproject.toml:8` vs `tests/test_dependencies.py`, `tests/test_gui.py`)**: `#!` shebang mocks fail on Windows (F-015).

---

## 7. Checked and Clean

- **Entry points & call graph integrity:** All 4 entry points (`run.py`, `src/yt_dlp_gui/__main__.py`, `pyproject.toml` `yt-dlp-gui = "yt_dlp_gui.app:main"`, and `packaging/yt-dlp-gui.spec` -> `run.py`) resolve cleanly to `yt_dlp_gui.app:main`, with `PassThrough` HiDPI policy properly configured before `QApplication(...)` construction.
- **Internal subprocess invocation (`runner.py:213-228` & `command_builder.py:37-139`):** Uses `subprocess.Popen(list[str])` with `shell=False` (immune to shell injection), sets `CREATE_NO_WINDOW` on Windows and `start_new_session=True` on Linux, reads stdout with explicit `encoding="utf-8", errors="replace"`, and inserts `--` before URLs starting with `-`.
- **Linux external terminal bash quoting (`terminal_launcher.py:39-54`):** Uses `shlex.join(cmd_args)` inside `bash -c`, properly protecting URLs and templates against bash expansion/injection; `gnome-terminal` (`--wait`), `xfce4-terminal` (`--disable-server`), and `mate-terminal` (`--disable-factory`) properly pass synchronous foreground flags.
- **PySide6 cross-thread signal affinity:** All worker signals (`DownloadTaskWorker`, `BatchDownloadManager`, `DependencyCheckWorker`, `UpdateYtDlpWorker`) safely dispatch to GUI-thread slots (verified live in PySide6 6.12.0).
- **Bounded log memory:** `LogConsoleWidget` caps console history at 5,000 blocks (`log_drawer.py:52`).
- **QSS `objectName` & `[badge=...]` parity:** All 12 `objectName`s and 4 badge states match across `theme.py` and all UI widgets with zero typos or orphans.
- **Concurrency bounds consistency:** Batch concurrency `(1, 3)` matches across `README.md`, `batch_panel.py`, `main_window.py`, and `runner.py`.
- **No hardcoded secrets, tokens, or credentials** anywhere in the repository; no mutable default arguments or bare `except:` clauses.
- **Metadata & license consistency:** Version `1.0.0` matches between `pyproject.toml` and `src/yt_dlp_gui/__init__.py`; `LICENSE` (MIT) matches `pyproject.toml`.

---

## 8. Not Verified

The following items could not be executed in this remote Linux VM environment and remain unverified live:

1. **Live Windows 11 execution:** Launching `wt.exe` / `cmd.exe`, `os.startfile()`, `CREATE_NO_WINDOW`, `CREATE_NEW_CONSOLE`, WinGet/Scoop discovery, Windows `pytest` run, and `packaging/build_windows.ps1` (no Windows host available).
2. **Live Linux desktop terminal emulators & `xdg-open`:** Spawning real `gnome-terminal`, `xfce4-terminal`, `mate-terminal`, `konsole`, `kitty`, `alacritty`, or file managers (headless offscreen Qt VM without desktop environment or terminal emulators installed).
3. **Live `yt-dlp` & `ffmpeg` downloads:** Executing real downloads against YouTube, Instagram, X, TikTok, SponsorBlock, `--cookies-from-browser`, `--embed-subs --convert-subs srt` (F-028), WAV/WebM thumbnail embedding (F-009), or `yt-dlp -U` (`yt-dlp` and `ffmpeg` are not installed in the VM, and live network downloads are out of scope for Step 3).
4. **Standalone PyInstaller binary builds:** Neither `packaging/build_linux.sh` nor `packaging/build_windows.ps1` was executed (`pyinstaller` is not installed in `.venv`, and audit rules prohibit installing packages during inspection).

---

## 9. Fix Log (Step 6 & Step 7 Re-Inspection)

All modified files were backed up to `audit/backup/` prior to first edit. Every repaired region was re-inspected and verified with:
- `.venv/bin/python -m compileall -q src tests run.py` — exit `0`
- `bash -n packaging/build_linux.sh` — exit `0`
- `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -v` — **61 passed in 3.73s** (16 new regression tests added)
- `/opt/pipx/bin/mypy --python-executable .venv/bin/python src tests run.py` — **0 issues across 28 files**
- `/opt/pipx/bin/ruff check src tests run.py` — **All checks passed**
- Offscreen visual re-inspection of Dark and Light theme screenshots (caught and fixed a QSS `QComboBox::down-arrow` border-rectangle artifact during Step 7 re-inspection).

| ID | File(s) | What Changed | How Verified | Final Status |
| --- | --- | --- | --- | --- |
| F-001 | `src/yt_dlp_gui/core/terminal_launcher.py`, `tests/test_terminal_launcher.py` | Replaced raw `subprocess.list2cmdline` interpolation with a Windows PowerShell Base64-JSON argv wrapper (`build_windows_powershell_script`), added strict `quote_windows_cmd_arg` metacharacter quoting for `.cmd` fallback, and rejected CR/LF/NUL control characters. | Unit tests for hostile `&|<>^"%\r\n` args + Base64 JSON roundtrip + `.cmd` quoting tests. | Verified |
| F-002 | `src/yt_dlp_gui/core/terminal_launcher.py`, `src/yt_dlp_gui/core/runner.py`, `tests/test_terminal_launcher.py` | Added `start_new_session=True` on POSIX in `launch_in_external_terminal()` and guarded `os.killpg()` in `_terminate_process_tree()` against matching `os.getpgid(0)`. | Unit test asserting `start_new_session=True` on POSIX + code re-inspection of `os.getpgid(0)` guard. | Verified |
| F-003 | `src/yt_dlp_gui/core/terminal_launcher.py`, `tests/test_terminal_launcher.py` | Replaced fire-and-forget `wt.exe` with waitable `powershell.exe`/`cmd.exe` console (`CREATE_NEW_CONSOLE`), and added `--nofork` to Linux `konsole` argv. | Unit tests verifying `powershell.exe`/`cmd.exe` argv and `konsole --nofork` exact argv length & flags. | Verified |
| F-004 | `src/yt_dlp_gui/core/models.py`, `src/yt_dlp_gui/ui/main_window.py`, `tests/test_gui.py` | Replaced boolean `_syncing_controls` with reentrant `_sync_depth` + `_sync_guard()` context manager; persisted `social_saved_*` snapshot fields in `AppSettings` with default restore fallback. | Headless Qt test verifying Social Media Mode persistence/restore across restart and startup preservation of saved custom settings. | Verified |
| F-005 | `src/yt_dlp_gui/core/models.py`, `src/yt_dlp_gui/core/dependencies.py`, `src/yt_dlp_gui/ui/main_window.py`, `tests/test_dependencies.py`, `tests/test_gui.py` | Added `DependencyInfo.in_path` tracking and updated `create_command_builder()` to pass `--ffmpeg-location` whenever `ffmpeg` is overridden OR found outside `PATH`. | Unit test for fallback `in_path=False` + GUI test verifying `--ffmpeg-location` emitted for non-PATH fallback `ffmpeg`. | Verified |
| F-006 | `src/yt_dlp_gui/ui/main_window.py`, `src/yt_dlp_gui/core/runner.py`, `tests/test_gui.py` | Guarded `config_store.save()` in `closeEvent()` and `_open_path_overrides()` against `OSError`; added `cancel()`, `_proc_lock`, `start_new_session=True`, and `finally` cleanup to `UpdateYtDlpWorker`. | GUI test `test_close_event_survives_unwritable_config` + code re-inspection of shutdown waits. | Verified |
| F-007 | `src/yt_dlp_gui/core/runner.py`, `src/yt_dlp_gui/ui/widgets/batch_panel.py`, `tests/test_gui.py` | Dispatched `_terminate_process_tree` on a daemon thread so `cancel()` never blocks the Qt UI thread; added immediate post-`Popen` cancel check under `_proc_lock`; disabled `stop_queue_btn` on click. | End-to-end cancellation test in `test_gui.py` + code re-inspection. | Verified |
| F-008 | `src/yt_dlp_gui/core/runner.py` | Added `taskkill /F /T /PID <pid>` with `CREATE_NO_WINDOW` and `proc.kill()` fallback on Windows in `_terminate_process_tree()`. | Code re-inspection + `mypy`/`ruff`/`pytest` (live Windows verification pending Windows host). | Verified |
| F-009 | `src/yt_dlp_gui/core/command_builder.py`, `src/yt_dlp_gui/ui/widgets/advanced_panel.py`, `tests/test_command_builder.py` | Omitted `--embed-thumbnail` for WAV audio and WebM video outputs and documented compatibility in the checkbox tooltip. | Parametrized `test_audio_mode_formats` + `test_best_available_no_cap_and_containers` asserting WAV/WebM omit `--embed-thumbnail`. | Verified |
| F-010 | `src/yt_dlp_gui/core/config_store.py`, `src/yt_dlp_gui/core/command_builder.py`, `tests/test_config_store.py`, `tests/test_command_builder.py` | Added platform-aware `shlex.split(..., posix=not is_win)` with outer-quote stripping, whitespace-aware `#` comment stripping, and last-`-P`-wins semantics. | Unit tests for Windows backslash paths in config `-P` and Custom Raw Flags, mid-path `#`, and last `-P` precedence. | Verified |
| F-011 | `src/yt_dlp_gui/core/config_store.py`, `src/yt_dlp_gui/core/models.py`, `tests/test_config_store.py` | Caught `(OSError, ValueError, TypeError)` (including `UnicodeDecodeError`), added strict field type validation & numeric bounds clamping in `ConfigStore.load()`, and removed unused `AppSettings.extra`. | Unit test feeding invalid UTF-8 bytes and wrong-typed JSON fields into `ConfigStore.load()`. | Verified |
| F-012 | `src/yt_dlp_gui/core/runner.py` | Passed expanded `str(ensure_directory(self.output_dir))` as `cwd` to `launch_in_external_terminal()`. | Code re-inspection + full `pytest` run. | Verified |
| F-013 | `src/yt_dlp_gui/ui/main_window.py`, `src/yt_dlp_gui/ui/widgets/batch_panel.py`, `tests/test_gui.py` | Added `_sync_action_state()` enforcing single-vs-batch mutual exclusion and syncing pinned `Download`/`Stop` labels & states with the active tab and batch runner. | GUI tests asserting `start_queue_btn` disabled during single download and `download_btn` disabled during batch run. | Verified |
| F-014 | `src/yt_dlp_gui/core/command_builder.py`, `tests/test_command_builder.py` | Implemented CRT-compliant `_quote_windows_display_arg()` doubling backslashes before quotes/end-of-string and quoting all Windows metacharacters. | Unit test `test_windows_display_formatting_doubles_trailing_backslashes`. | Verified |
| F-015 | `tests/test_dependencies.py`, `tests/test_gui.py` | Updated mock binary helpers to generate `.py` + `.cmd` wrappers on Windows while keeping POSIX shebang scripts on Linux/macOS. | Full `pytest` pass + code re-inspection of Windows `.cmd` helper branch. | Verified |
| F-016 | `src/yt_dlp_gui/core/config_store.py`, `tests/test_config_store.py` | Implemented atomic save via `tempfile.mkstemp` + `flush` + `os.fsync` + `os.replace` with temp-file cleanup on failure. | `test_config_store_roundtrip_and_atomic_save` verifying clean reload and no stray `.tmp` files. | Verified |
| F-017 | `src/yt_dlp_gui/core/dependencies.py`, `src/yt_dlp_gui/core/runner.py`, `tests/test_dependencies.py` | Added explicit `encoding="utf-8", errors="replace", check=False` to version queries, guarded empty `splitlines()` in `query_ffmpeg_version()`, and wrapped `DependencyCheckWorker.run()` so `check_complete` always emits. | Unit test verifying whitespace-only `ffmpeg -version` stdout returns `None` cleanly. | Verified |
| F-018 | `src/yt_dlp_gui/core/terminal_launcher.py`, `tests/test_terminal_launcher.py` | Passed `newline=""` to `temp_path.write_text(...)` preventing `\r\r\n` double-CR expansion on Windows. | Unit tests verifying `b"\r\r\n" not in raw_bytes` and `b"\r\n" in raw_bytes`. | Verified |
| F-019 | `src/yt_dlp_gui/core/runner.py` | Added catch-all `QThread.run()` boundary guard, closed `proc.stdout` in `finally`, consolidated `deleteLater()` in `_cleanup_worker()`, replaced `assert` with explicit check, and emitted `queue_finished` when `stop_all()` clears pending-only queues. | Full `pytest` + `mypy` + `ruff` + code re-inspection. | Verified |
| F-020 | `src/yt_dlp_gui/core/dependencies.py`, `src/yt_dlp_gui/ui/widgets/path_override_dialog.py`, `tests/test_dependencies.py`, `tests/test_gui.py` | Added POSIX `os.X_OK` check via `validate_override_path()`, expanded `~`/env vars in `_browse_binary()`, and validated non-empty overrides in `PathOverrideDialog.accept()`. | Unit test for non-executable POSIX file + GUI test `test_path_override_dialog_validation`. | Verified |
| F-021 | `src/yt_dlp_gui/ui/theme.py`, `src/yt_dlp_gui/ui/widgets/batch_panel.py`, `src/yt_dlp_gui/ui/main_window.py` | Unified Dark/Light stylesheets with full `:disabled`, `:hover`, `:pressed`, `QToolTip`, `QMenu`, `QCheckBox`, and `QComboBox QAbstractItemView` parity; added theme-aware high-contrast status colors in `BatchQueuePanel`. | Offscreen Dark & Light screenshot inspection + `pytest`. | Verified |
| F-022 | `src/yt_dlp_gui/ui/widgets/batch_panel.py`, `tests/test_gui.py` | Reset `item.progress = 0.0` on `QUEUED`, added `DOWNLOADING` progress-bar branch, disabled `clear_completed_btn` while running, and replaced `_rebuild_table()` with in-place row removal in `clear_completed()`. | GUI test asserting `clear_completed_btn` disabled while running and failed row keeps `"Failed"` label after `clear_completed()`. | Verified |
| F-023 | `src/yt_dlp_gui/ui/widgets/batch_panel.py`, `src/yt_dlp_gui/ui/main_window.py` | Deferred status reset via `mark_items_queued()` until after `_start_batch_queue()` pre-flight validation passes, and added `if not items:` guard. | Full `pytest` including end-to-end `retry_failed()` test. | Verified |
| F-024 | `src/yt_dlp_gui/ui/widgets/batch_panel.py`, `tests/test_gui.py` | Read `.txt` files with `encoding="utf-8-sig"` and stripped leading `\ufeff` in `add_urls()`. | GUI test importing `\ufeff# comment` and `\ufeffhttps://...` lines cleanly. | Verified |
| F-025 | `src/yt_dlp_gui/ui/main_window.py` | Connected `finished` on `_dep_worker`, `_update_worker`, and `_single_worker` to `_retire_thread()` calling `deleteLater()`, tracked `_single_active`/`_update_active` and `_finishing_threads`. | Full GUI test suite + `closeEvent` wait verification. | Verified |
| F-026 | `packaging/build_linux.sh`, `packaging/build_windows.ps1` | Updated both scripts to prefer `.venv`, install missing `PySide6` (`-r requirements.txt`) and `pyinstaller>=6.6.0` only when absent, and check `$LASTEXITCODE` on Windows. | `bash -n packaging/build_linux.sh` + line-by-line review of PowerShell script. | Verified |
| F-027 | `src/yt_dlp_gui/core/config_store.py` | Added `stdin/stdout/stderr=subprocess.DEVNULL` and `start_new_session=True` to `open_folder_in_file_manager()` on Linux/macOS. | Code re-inspection + `mypy`/`ruff`. | Verified |
| F-028 | `src/yt_dlp_gui/core/command_builder.py`, `README.md` | Held back — exact `yt-dlp` `--embed-subs` + `--convert-subs srt` retention behavior cannot be live-verified without `yt-dlp`, and choosing mutual exclusivity vs keeping extra files is a UX decision. | Not modified. | Deferred |
| F-029 | `src/yt_dlp_gui/core/config_store.py`, `tests/test_config_store.py` | Added Windows `AppData\Roaming` fallback and `yt-dlp.conf(.txt)` candidates; isolated explicit `home_dir` calls from host `APPDATA`/`XDG_CONFIG_HOME` env vars. | Unit test `test_system_config_candidates_respect_home_dir_and_windows_paths`. | Verified |
| F-030 | `src/yt_dlp_gui/core/command_builder.py`, `tests/test_command_builder.py` | Validated timestamp minutes/seconds `< 60` and rejected `start >= end` in `_build_download_section()`. | Unit tests rejecting `00:75`, `01:99:99`, and `05:00`..`01:00`. | Verified |
| F-031 | `tests/test_gui.py`, `tests/test_terminal_launcher.py`, `tests/test_command_builder.py`, `tests/test_config_store.py`, `tests/test_dependencies.py`, `tests/test_progress_parser.py` | Added 16 regression tests covering real `retry_failed()`, verified peak concurrency `>= 2`, cancellation, `closeEvent`, `PathOverrideDialog`, fallback `ffmpeg`, Windows quoting/paths, BOM import, and full terminal argv assertions. | `QT_QPA_PLATFORM=offscreen .venv/bin/pytest -v` (61 passed). | Verified |
| F-032 | `src/yt_dlp_gui/core/command_builder.py`, `src/yt_dlp_gui/core/models.py`, `src/yt_dlp_gui/ui/main_window.py`, `src/yt_dlp_gui/ui/widgets/collapsible_box.py`, `tests/test_dependencies.py` | Removed 5 unused imports, dead `display_binary` param/no-op, unused `QueueItem.error_message` & `AppSettings.extra`; used `DependencyInfo.name` in badges; deduplicated `CollapsibleBox.set_expanded()`. | `ruff check` (0 errors) + `mypy` (0 errors) + `pytest`. | Verified |
| F-033 | `src/yt_dlp_gui/core/terminal_launcher.py` | Wrapped `_write_temp_script()` and `subprocess.Popen()` in `try/except` unlinking temp scripts on error. | Code re-inspection + `pytest`. | Verified |
| F-034 | `src/yt_dlp_gui/core/progress_parser.py`, `tests/test_progress_parser.py` | Generalized `_FORMAT_SUFFIX_RE` for `.f251-drc` / `.fhls-1080` without stripping `.final`, added `"Unknown B/s"` speed matching, and anchored `PROGRESS_RE` with `^` + `.match()`. | Unit tests in `test_progress_parser.py`. | Verified |
| F-035 | `src/yt_dlp_gui/ui/main_window.py` | Replaced unbound `QTimer.singleShot` lambda with `MainWindow`-owned single-shot `self._copy_reset_timer`. | Code re-inspection + `pytest`. | Verified |
| F-036 | `src/yt_dlp_gui/ui/main_window.py` | Gated re-enabling `update_yt_dlp_btn` in `_on_dependencies_checked()` on `not self._update_active`. | Code re-inspection + `pytest`. | Verified |
| F-037 | `src/yt_dlp_gui/ui/theme.py`, `src/yt_dlp_gui/ui/main_window.py` | Removed unsupported QSS `text-transform` and `letter-spacing` and set uppercase heading strings directly in Python. | Visual screenshot inspection + `pytest`. | Verified |
| F-038 | `src/yt_dlp_gui/ui/widgets/log_drawer.py` | Replaced cursor-moving auto-scroll with scrollbar-at-bottom check (`sb.value() >= sb.maximum() - 4`). | Code re-inspection + `pytest`. | Verified |
| F-039 | `src/yt_dlp_gui/ui/main_window.py`, `src/yt_dlp_gui/ui/widgets/batch_panel.py` | Normalized theme strings in `_apply_theme()`, disabled add/import buttons during running batches, and updated Command Preview to reflect selected/first Batch URL on the Batch tab. | `pytest` + visual screenshot check. | Verified |
| F-040 | `packaging/yt-dlp-gui.spec` | Set `upx=False`. | Direct file inspection. | Verified |
| F-041 | `src/yt_dlp_gui/ui/main_window.py`, `src/yt_dlp_gui/core/config_store.py`, `src/yt_dlp_gui/core/runner.py`, `src/yt_dlp_gui/core/__init__.py`, `src/yt_dlp_gui/core/command_builder.py`, `run.py`, `src/yt_dlp_gui/ui/widgets/advanced_panel.py` | Fixed `mypy` `isinstance(app, QApplication)`, rejected blank paths in `ensure_directory()` + `.resolve()`, switched to `line.startswith("ERROR:")`, prevented duplicate `--`, updated docstrings/tooltips, and resolved all `ruff` diagnostics. | `mypy` (0 errors) + `ruff` (0 errors) + `pytest` (61 passed). | Verified |
| F-042 | `pyproject.toml`, `requirements.txt`, `packaging/yt-dlp-gui.spec` | Applied safe `PySide6>=6.6.0,<7.0` cap; held back LGPLv3 `--onedir` vs `--onefile` binary distribution & third-party license notice choice for user decision. | `pyproject.toml` / `requirements.txt` inspected. | Deferred |
| OPT-001 | `src/yt_dlp_gui/core/dependencies.py` | Converted `_candidate_search_paths()` to a lazy generator with depth-bounded WinGet search prioritized by binary name. | `pytest` (`test_dependencies.py`). | Verified |
| OPT-002 | `src/yt_dlp_gui/ui/main_window.py`, `src/yt_dlp_gui/ui/widgets/advanced_panel.py` | Gated `_refresh_command_preview()` on `self._sync_depth > 0` and removed duplicate emit in `_on_social_toggled()`. | `pytest` (`test_gui.py`). | Verified |
| OPT-003 | `src/yt_dlp_gui/core/models.py` | Hoisted `_QUALITY_MAX_HEIGHT` and `_FILENAME_TEMPLATES` to module-level dicts. | `pytest`. | Verified |
| OPT-004 | `src/yt_dlp_gui/ui/theme.py` | Consolidated Dark and Light stylesheets into one parameterized `_STYLE_TEMPLATE`. | Visual screenshot inspection + `pytest`. | Verified |
| OPT-005 | `src/yt_dlp_gui/ui/widgets/batch_panel.py` | Removed completed rows in-place in `clear_completed()` instead of rebuilding the entire table. | `pytest` (`test_batch_queue_concurrent_execution_clear_and_retry`). | Verified |
| OPT-006 | `src/yt_dlp_gui/ui/widgets/batch_panel.py` | Pre-defined `_STATUS_COLORS_DARK` and `_STATUS_COLORS_LIGHT` module-level color maps. | Visual screenshot inspection + `pytest`. | Verified |
| OPT-007 | `src/yt_dlp_gui/ui/main_window.py` | Hoisted `QSizePolicy` to top-level `PySide6.QtWidgets` imports. | `ruff` + `mypy` + `pytest`. | Verified |
| OPT-008 | `packaging/yt-dlp-gui.spec` | Held back — excluding additional `PySide6.Qt*` modules cannot be verified without building a PyInstaller binary. | Not modified. | Deferred |
