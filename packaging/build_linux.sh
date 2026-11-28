#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

SKIP_FETCH=0
for arg in "$@"; do
    case "$arg" in
        --skip-fetch)
            SKIP_FETCH=1
            ;;
        -h|--help)
            echo "Usage: $0 [--skip-fetch]"
            exit 0
            ;;
        *)
            echo "Unknown option: $arg" >&2
            echo "Usage: $0 [--skip-fetch]" >&2
            exit 2
            ;;
    esac
done

PYTHON_BIN="${PYTHON_BIN:-}"
if [ -z "$PYTHON_BIN" ]; then
    if [ ! -x "$ROOT_DIR/.venv/bin/python" ]; then
        echo "Creating local virtual environment at $ROOT_DIR/.venv ..."
        python3 -m venv "$ROOT_DIR/.venv"
    fi
    PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
fi

# Verify dependencies are available (install into active/local venv if missing)
if ! "$PYTHON_BIN" -c "import PySide6" >/dev/null 2>&1; then
    "$PYTHON_BIN" -m pip install -r requirements.txt
fi
if ! "$PYTHON_BIN" -c "import PyInstaller" >/dev/null 2>&1; then
    "$PYTHON_BIN" -m pip install "pyinstaller>=6.6.0"
fi

if [ "$SKIP_FETCH" -eq 0 ]; then
    "$PYTHON_BIN" packaging/fetch_bundled_tools.py --target linux64
fi

REQUIRE_BUNDLED_TOOLS=1 "$PYTHON_BIN" -m PyInstaller --clean --noconfirm packaging/yt-dlp-gui.spec

echo "Running isolated self-test against dist/yt-dlp-gui ..."
PATH="" QT_QPA_PLATFORM=offscreen "$ROOT_DIR/dist/yt-dlp-gui" --self-test --require-bundled

echo "Self-contained Linux build complete: dist/yt-dlp-gui"
