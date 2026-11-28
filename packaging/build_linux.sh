#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-}"
if [ -z "$PYTHON_BIN" ]; then
    if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
        PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
    else
        PYTHON_BIN="python3"
    fi
fi

# Verify dependencies are available (install into active/local venv if missing)
if ! "$PYTHON_BIN" -c "import PySide6" >/dev/null 2>&1; then
    "$PYTHON_BIN" -m pip install -r requirements.txt
fi
if ! "$PYTHON_BIN" -c "import PyInstaller" >/dev/null 2>&1; then
    "$PYTHON_BIN" -m pip install "pyinstaller>=6.6.0"
fi

"$PYTHON_BIN" -m PyInstaller --clean --noconfirm packaging/yt-dlp-gui.spec

echo "Build complete: dist/yt-dlp-gui"
