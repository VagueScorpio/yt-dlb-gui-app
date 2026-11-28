# -*- mode: python ; coding: utf-8 -*-
"""Self-contained PyInstaller spec for yt-dlp GUI (Windows 11 .exe & Linux binary).

Bundles Python, PySide6 (Qt6), yt-dlp, ffmpeg, ffprobe, and license notices into a
single self-contained executable that runs with zero external installs.
"""

import os
from pathlib import Path
import sys

ROOT = Path(SPECPATH).resolve().parent
TARGET_KEY = "win64" if sys.platform.startswith("win") else "linux64"
VENDOR_BIN_DIR = ROOT / "packaging" / "vendor" / TARGET_KEY / "bin"

exe_suffix = ".exe" if sys.platform.startswith("win") else ""
expected_bins = [f"yt-dlp{exe_suffix}", f"ffmpeg{exe_suffix}", f"ffprobe{exe_suffix}"]

bundled_binaries: list[tuple[str, str]] = []
bundled_datas: list[tuple[str, str]] = []

missing: list[str] = []
for bin_name in expected_bins:
    candidate = VENDOR_BIN_DIR / bin_name
    if candidate.is_file():
        bundled_binaries.append((str(candidate), "bin"))
    else:
        missing.append(str(candidate))

if missing and os.environ.get("REQUIRE_BUNDLED_TOOLS", "1") == "1":
    raise SystemExit(
        "ERROR: Missing required bundled binaries for self-contained build:\n  - "
        + "\n  - ".join(missing)
        + "\nRun `python packaging/fetch_bundled_tools.py` first (or set REQUIRE_BUNDLED_TOOLS=0)."
    )

manifest = VENDOR_BIN_DIR / "BUNDLE_MANIFEST.json"
if manifest.is_file():
    bundled_datas.append((str(manifest), "bin"))

required_notices = [
    (ROOT / "LICENSE", "."),
    (ROOT / "packaging" / "THIRD_PARTY_NOTICES.txt", "."),
    (ROOT / "packaging" / "licenses" / "GPL-3.0.txt", "licenses"),
    (ROOT / "packaging" / "licenses" / "LGPL-3.0.txt", "licenses"),
]
for notice_file, dest_dir in required_notices:
    if not notice_file.is_file():
        raise SystemExit(f"ERROR: Missing required license/notice file: {notice_file}")
    bundled_datas.append((str(notice_file), dest_dir))

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT / "src")],
    binaries=bundled_binaries,
    datas=bundled_datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "unittest",
        "PySide6.Qt3DAnimation",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DExtras",
        "PySide6.Qt3DInput",
        "PySide6.Qt3DLogic",
        "PySide6.Qt3DRender",
        "PySide6.QtBluetooth",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtDesigner",
        "PySide6.QtHelp",
        "PySide6.QtLocation",
        "PySide6.QtMultimedia",
        "PySide6.QtMultimediaWidgets",
        "PySide6.QtNfc",
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
        "PySide6.QtPositioning",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtQuick3D",
        "PySide6.QtQuickControls2",
        "PySide6.QtQuickWidgets",
        "PySide6.QtRemoteObjects",
        "PySide6.QtScxml",
        "PySide6.QtSensors",
        "PySide6.QtSerialPort",
        "PySide6.QtSql",
        "PySide6.QtStateMachine",
        "PySide6.QtTest",
        "PySide6.QtWebChannel",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebSockets",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="yt-dlp-gui",
    debug=False,
    bootloader_ignore_signals=False,
    # IMPORTANT: Keep strip=False and upx=False! Official yt-dlp binaries are themselves
    # PyInstaller one-file executables with an appended PKG archive that strip/UPX corrupts.
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
