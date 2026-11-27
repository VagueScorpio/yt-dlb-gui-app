#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

python3 -m pip install --upgrade pyinstaller
python3 -m PyInstaller --clean --noconfirm packaging/yt-dlp-gui.spec

echo "Build complete: dist/yt-dlp-gui"
