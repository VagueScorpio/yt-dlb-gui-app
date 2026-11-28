"""Test suite for yt-dlp GUI."""

from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path


def make_fake_binary(
    tmp_path: Path, name: str, py_body: str, *, monkeypatch=None
) -> Path:
    """Create a cross-platform runnable test binary.

    On POSIX, creates an executable `#!` script. On Windows, when `monkeypatch` is
    provided, writes a `.py` script and transparently dispatches `[script.py, ...]`
    to `[sys.executable, script.py, ...]` so real `python.exe` subprocesses run
    without `cmd.exe` interpreting `<` in `-f` format strings as redirection.
    """
    if sys.platform.startswith("win"):
        if monkeypatch is not None:
            py_file = tmp_path / f"{name}.py"
            py_file.write_text(py_body, encoding="utf-8")
            if not getattr(subprocess.Popen, "_yt_dlp_gui_test_wrapped", False):
                real_popen = subprocess.Popen

                def _popen_dispatch(args, *pargs, **kwargs):
                    if isinstance(args, list) and args and str(args[0]).endswith(".py"):
                        args = [sys.executable, *args]
                    return real_popen(args, *pargs, **kwargs)

                _popen_dispatch._yt_dlp_gui_test_wrapped = True  # type: ignore[attr-defined]
                monkeypatch.setattr(subprocess, "Popen", _popen_dispatch)
            return py_file

        py_file = tmp_path / f"{name}_impl.py"
        py_file.write_text(py_body, encoding="utf-8")
        cmd_file = tmp_path / f"{name}.cmd"
        cmd_file.write_text(
            f'@echo off\r\n"{sys.executable}" "{py_file}" %*\r\n',
            encoding="utf-8",
            newline="",
        )
        return cmd_file

    script = tmp_path / name
    script.write_text(f"#!{sys.executable}\n{py_body}", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script
