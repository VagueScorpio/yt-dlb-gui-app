"""Test suite for yt-dlp GUI."""

from __future__ import annotations

import stat
import sys
from pathlib import Path


def make_fake_binary(tmp_path: Path, name: str, py_body: str) -> Path:
    """Create a cross-platform runnable test binary (shebang on POSIX, .cmd wrapper on Windows)."""
    if sys.platform.startswith("win"):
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
