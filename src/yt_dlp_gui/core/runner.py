"""Background Qt workers for dependency discovery, yt-dlp updates, and downloads."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
from collections import deque
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, QThread, Signal

from yt_dlp_gui.core.command_builder import CommandBuilder, CommandBuilderError
from yt_dlp_gui.core.config_store import ensure_directory
from yt_dlp_gui.core.dependencies import discover_ffmpeg, discover_yt_dlp
from yt_dlp_gui.core.models import (
    DependencyInfo,
    DownloadOptions,
    QueueItem,
    QueueItemStatus,
)
from yt_dlp_gui.core.progress_parser import parse_yt_dlp_line
from yt_dlp_gui.core.terminal_launcher import (
    TerminalLaunchError,
    cleanup_temp_script,
    launch_in_external_terminal,
)


def _signal_posix(proc: subprocess.Popen, sig: int, fallback: Callable[[], None]) -> None:
    """Send `sig` to `proc`'s process group only when isolated from our own group."""
    own_pgid = os.getpgid(0)
    try:
        target_pgid = os.getpgid(proc.pid)
        if target_pgid != own_pgid:
            os.killpg(target_pgid, sig)
        else:
            fallback()
    except (OSError, ProcessLookupError):
        fallback()


def _terminate_process_tree(proc: subprocess.Popen) -> None:
    """Gracefully terminate a subprocess and its children, with force-kill fallback."""
    if proc.poll() is not None:
        return
    is_win = sys.platform.startswith("win")
    try:
        if is_win:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    capture_output=True,
                    timeout=5.0,
                    check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except (OSError, subprocess.SubprocessError):
                proc.terminate()
        else:
            _signal_posix(proc, signal.SIGTERM, proc.terminate)
        try:
            proc.wait(timeout=3.0)
        except subprocess.TimeoutExpired:
            if is_win:
                proc.kill()
            else:
                _signal_posix(proc, signal.SIGKILL, proc.kill)
    except OSError:
        pass


def _terminate_process_tree_async(proc: subprocess.Popen) -> None:
    """Dispatch process-tree termination on a daemon thread so the Qt UI thread never blocks."""
    threading.Thread(
        target=_terminate_process_tree,
        args=(proc,),
        daemon=True,
    ).start()


def _piped_popen_kwargs() -> dict:
    """Return cross-platform Popen kwargs for line-buffered UTF-8 piped subprocesses."""
    kwargs: dict = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "bufsize": 1,
    }
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:
        kwargs["start_new_session"] = True
    return kwargs


class _CancellableProcessWorker(QThread):
    """Base QThread for workers that manage a cancellable child subprocess."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._cancel_event = threading.Event()
        self._proc_lock = threading.Lock()
        self._proc: subprocess.Popen | None = None

    def cancel(self) -> None:
        """Request cancellation and terminate the running subprocess without blocking UI."""
        self._cancel_event.set()
        with self._proc_lock:
            proc = self._proc
        if proc is not None:
            _terminate_process_tree_async(proc)

    def _register_process(self, proc: subprocess.Popen) -> None:
        with self._proc_lock:
            self._proc = proc
            should_cancel = self._cancel_event.is_set()
        if should_cancel:
            _terminate_process_tree(proc)

    def _clear_process(self, proc: subprocess.Popen | None = None) -> None:
        if proc is not None and proc.stdout is not None:
            try:
                proc.stdout.close()
            except OSError:
                pass
        with self._proc_lock:
            self._proc = None


class DependencyCheckWorker(QThread):
    """Background worker that detects yt-dlp and ffmpeg concurrently without blocking UI startup."""

    check_complete = Signal(object, object)  # (DependencyInfo, DependencyInfo)

    def __init__(
        self,
        yt_dlp_override: str = "",
        ffmpeg_override: str = "",
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._yt_dlp_override = yt_dlp_override
        self._ffmpeg_override = ffmpeg_override
        self._cancel_event = threading.Event()

    def cancel(self) -> None:
        """Cooperatively cancel in-flight dependency probes so shutdown completes quickly."""
        self._cancel_event.set()

    def _probe_yt_dlp(self) -> DependencyInfo:
        try:
            return discover_yt_dlp(
                override_path=self._yt_dlp_override or None,
                cancel_event=self._cancel_event,
            )
        except Exception:  # noqa: BLE001 - QThread boundary must always return DependencyInfo
            return DependencyInfo(name="yt-dlp")

    def _probe_ffmpeg(self) -> DependencyInfo:
        try:
            return discover_ffmpeg(
                override_path=self._ffmpeg_override or None,
                cancel_event=self._cancel_event,
            )
        except Exception:  # noqa: BLE001 - QThread boundary must always return DependencyInfo
            return DependencyInfo(name="ffmpeg")

    def run(self) -> None:
        if self._cancel_event.is_set():
            return
        with ThreadPoolExecutor(max_workers=2) as pool:
            yt_future = pool.submit(self._probe_yt_dlp)
            ff_future = pool.submit(self._probe_ffmpeg)
            yt_info = yt_future.result()
            ff_info = ff_future.result()
        if not self._cancel_event.is_set():
            self.check_complete.emit(yt_info, ff_info)


class UpdateYtDlpWorker(_CancellableProcessWorker):
    """Runs `yt-dlp -U` in the background and streams output to the log drawer."""

    log_line = Signal(str)
    update_complete = Signal(bool, str)

    def __init__(self, yt_dlp_path: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._yt_dlp_path = yt_dlp_path

    def run(self) -> None:
        if self._cancel_event.is_set():
            self.update_complete.emit(False, "Update cancelled.")
            return

        cmd = [self._yt_dlp_path, "-U"]
        self.log_line.emit(f"$ {self._yt_dlp_path} -U")

        proc: subprocess.Popen | None = None
        try:
            proc = subprocess.Popen(cmd, **_piped_popen_kwargs())
            self._register_process(proc)

            last_line = ""
            if proc.stdout is not None:
                for raw in proc.stdout:
                    line = raw.rstrip("\r\n")
                    if line:
                        last_line = line
                        self.log_line.emit(line)
                    if self._cancel_event.is_set():
                        _terminate_process_tree(proc)
                        break
            code = proc.wait()
            if self._cancel_event.is_set():
                self.update_complete.emit(False, "Update cancelled.")
            elif code == 0:
                self.update_complete.emit(True, last_line or "yt-dlp is up to date.")
            else:
                self.update_complete.emit(
                    False, last_line or f"yt-dlp -U exited with code {code}."
                )
        except Exception as exc:  # noqa: BLE001 - QThread boundary must always emit update_complete
            msg = f"Failed to run yt-dlp update: {exc}"
            self.log_line.emit(msg)
            self.update_complete.emit(False, msg)
        finally:
            self._clear_process(proc)


class DownloadTaskWorker(_CancellableProcessWorker):
    """Executes a single yt-dlp command either internally or in an external terminal."""

    log_line = Signal(str, str)  # task_id, text
    progress_updated = Signal(str, float, str)  # task_id, percent, detail
    title_detected = Signal(str, str)  # task_id, title
    task_finished = Signal(str, int, bool, str)  # task_id, exit_code, cancelled, error_msg

    def __init__(
        self,
        task_id: str,
        cmd_args: list[str],
        *,
        external_terminal: bool = False,
        output_dir: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.task_id = task_id
        self.cmd_args = cmd_args
        self.external_terminal = external_terminal
        self.output_dir = output_dir

    def run(self) -> None:
        try:
            if self._cancel_event.is_set():
                self.task_finished.emit(self.task_id, -1, True, "Cancelled before start.")
                return

            resolved_cwd: str | None = None
            if self.output_dir:
                try:
                    resolved_cwd = str(ensure_directory(self.output_dir))
                except OSError as exc:
                    msg = f"Cannot create output directory '{self.output_dir}': {exc}"
                    self.log_line.emit(self.task_id, msg)
                    self.task_finished.emit(self.task_id, 1, False, msg)
                    return

            if self.external_terminal:
                self._run_external(resolved_cwd)
            else:
                self._run_internal(resolved_cwd)
        except Exception as exc:  # noqa: BLE001 - QThread boundary must always emit task_finished
            self._fail(f"Unexpected download worker error: {exc}")

    def _fail(self, msg: str) -> None:
        self.log_line.emit(self.task_id, f"[error] {msg}")
        self.task_finished.emit(self.task_id, 1, False, msg)

    def _finish_process(self, exit_code: int, error_msg: str) -> None:
        if self._cancel_event.is_set():
            self.task_finished.emit(self.task_id, exit_code, True, "Stopped by user.")
        elif exit_code == 0:
            self.progress_updated.emit(self.task_id, 100.0, "Completed")
            self.task_finished.emit(self.task_id, 0, False, "")
        else:
            self.task_finished.emit(self.task_id, exit_code, False, error_msg)

    def _run_external(self, cwd: str | None) -> None:
        spec = None
        try:
            proc, spec = launch_in_external_terminal(self.cmd_args, cwd=cwd)
            self._register_process(proc)

            self.log_line.emit(
                self.task_id,
                f"[external-terminal] Launched via {spec.terminal_name}",
            )
            self.progress_updated.emit(
                self.task_id, 0.0, f"Running in {spec.terminal_name}..."
            )
            exit_code = proc.wait()
            self._finish_process(exit_code, f"External terminal exited with code {exit_code}.")
        except (TerminalLaunchError, OSError) as exc:
            self._fail(str(exc))
        finally:
            self._clear_process()
            cleanup_temp_script(spec)

    def _run_internal(self, cwd: str | None = None) -> None:
        popen_kwargs = _piped_popen_kwargs()
        if cwd:
            popen_kwargs["cwd"] = cwd
        last_error_line = ""
        proc: subprocess.Popen | None = None
        try:
            proc = subprocess.Popen(self.cmd_args, **popen_kwargs)
            self._register_process(proc)

            if proc.stdout is not None:
                for raw in proc.stdout:
                    line = raw.rstrip("\r\n")
                    if not line:
                        continue
                    self.log_line.emit(self.task_id, line)
                    if line.startswith("ERROR:"):
                        last_error_line = line
                    event = parse_yt_dlp_line(line)
                    if event is not None:
                        if event.detected_title:
                            self.title_detected.emit(self.task_id, event.detected_title)
                        if event.percent is not None or event.detail:
                            self.progress_updated.emit(
                                self.task_id,
                                event.percent if event.percent is not None else -1.0,
                                event.detail or "",
                            )
                    if self._cancel_event.is_set():
                        _terminate_process_tree(proc)
                        break

            exit_code = proc.wait()
            self._finish_process(
                exit_code, last_error_line or f"yt-dlp exited with code {exit_code}."
            )
        except OSError as exc:
            self._fail(f"Failed to start yt-dlp: {exc}")
        finally:
            self._clear_process(proc)


class BatchDownloadManager(QObject):
    """Coordinates a batch queue of URLs with configurable concurrency (1 to 3)."""

    item_status_changed = Signal(str, object, str)  # item_id, QueueItemStatus, detail
    item_progress_changed = Signal(str, float, str)  # item_id, percent, detail
    item_title_changed = Signal(str, str)  # item_id, title
    log_line = Signal(str)
    queue_started = Signal()
    queue_finished = Signal(int, int, int)  # completed, failed, stopped

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pending: deque[QueueItem] = deque()
        self._active_workers: dict[str, DownloadTaskWorker] = {}
        self._finishing_workers: set[DownloadTaskWorker] = set()
        self._options: DownloadOptions | None = None
        self._builder: CommandBuilder | None = None
        self._max_concurrency: int = 1
        self._stopping: bool = False
        self._completed_count: int = 0
        self._failed_count: int = 0
        self._stopped_count: int = 0

    @property
    def is_running(self) -> bool:
        return bool(self._active_workers or self._pending)

    def _emit_finished(self) -> None:
        self.queue_finished.emit(
            self._completed_count, self._failed_count, self._stopped_count
        )

    def wait_all(self, timeout_ms: int = 3000) -> None:
        """Wait for all active and finishing QThread workers to exit cleanly."""
        for worker in list(self._active_workers.values()) + list(self._finishing_workers):
            if worker.isRunning() and not worker.wait(timeout_ms):
                worker.setParent(None)

    def start(
        self,
        items: list[QueueItem],
        options: DownloadOptions,
        builder: CommandBuilder,
        max_concurrency: int = 1,
    ) -> None:
        if self.is_running:
            return
        self._pending = deque(items)
        self._options = options
        self._builder = builder
        self._max_concurrency = max(1, min(3, max_concurrency))
        self._stopping = False
        self._completed_count = 0
        self._failed_count = 0
        self._stopped_count = 0

        if not self._pending:
            return

        self.queue_started.emit()
        self._pump_queue()

    def stop_all(self) -> None:
        if not self.is_running or self._stopping:
            return
        self._stopping = True
        # Mark remaining pending items as stopped
        while self._pending:
            item = self._pending.popleft()
            self._stopped_count += 1
            self.item_status_changed.emit(item.id, QueueItemStatus.STOPPED, "Stopped")
        if not self._active_workers:
            self._emit_finished()
            return
        for worker in list(self._active_workers.values()):
            worker.cancel()

    def _pump_queue(self) -> None:
        if self._stopping:
            if not self._active_workers:
                self._emit_finished()
            return

        if self._options is None or self._builder is None:
            return

        while (
            len(self._active_workers) < self._max_concurrency
            and self._pending
            and not self._stopping
        ):
            item = self._pending.popleft()
            try:
                cmd = self._builder.build(
                    self._options,
                    item.url,
                    for_internal_runner=not self._options.run_in_external_terminal,
                )
            except CommandBuilderError as exc:
                self._failed_count += 1
                self.item_status_changed.emit(item.id, QueueItemStatus.FAILED, str(exc))
                self.log_line.emit(f"[queue] Error for {item.url}: {exc}")
                continue

            self.item_status_changed.emit(item.id, QueueItemStatus.DOWNLOADING, "Starting...")
            self.log_line.emit(f"[queue] Starting: {item.url}")
            worker = DownloadTaskWorker(
                item.id,
                cmd,
                external_terminal=self._options.run_in_external_terminal,
                output_dir=self._options.output_dir or None,
                parent=self,
            )
            worker.log_line.connect(self._on_worker_log)
            worker.progress_updated.connect(self.item_progress_changed)
            worker.title_detected.connect(self.item_title_changed)
            worker.task_finished.connect(self._on_worker_finished)
            worker.finished.connect(lambda w=worker: self._cleanup_worker(w))
            self._active_workers[item.id] = worker
            worker.start()

        if not self._active_workers and not self._pending:
            self._emit_finished()

    def _cleanup_worker(self, worker: DownloadTaskWorker) -> None:
        # Remove from _active_workers if a thread somehow exited without task_finished
        for tid, active in list(self._active_workers.items()):
            if active is worker:
                self._active_workers.pop(tid, None)
        self._finishing_workers.discard(worker)
        worker.deleteLater()

    def _on_worker_log(self, task_id: str, line: str) -> None:
        self.log_line.emit(f"[{task_id[:6]}] {line}")

    def _on_worker_finished(
        self, task_id: str, exit_code: int, cancelled: bool, error_msg: str
    ) -> None:
        worker = self._active_workers.pop(task_id, None)
        if worker is not None:
            self._finishing_workers.add(worker)

        if cancelled:
            self._stopped_count += 1
            self.item_status_changed.emit(task_id, QueueItemStatus.STOPPED, "Stopped")
        elif exit_code == 0:
            self._completed_count += 1
            self.item_progress_changed.emit(task_id, 100.0, "Completed")
            self.item_status_changed.emit(task_id, QueueItemStatus.COMPLETED, "Completed")
        else:
            self._failed_count += 1
            self.item_status_changed.emit(task_id, QueueItemStatus.FAILED, error_msg)

        self._pump_queue()
