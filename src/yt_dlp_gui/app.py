"""Application entry point with cross-platform HiDPI, Fusion styling, and --self-test."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from yt_dlp_gui import APP_NAME, __version__
from yt_dlp_gui.core.bundled import is_frozen
from yt_dlp_gui.core.dependencies import discover_ffmpeg, discover_yt_dlp
from yt_dlp_gui.ui.main_window import MainWindow


def create_application(argv: list[str] | None = None) -> QApplication:
    """Create and configure the Qt6 QApplication instance."""
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    return app


def run_self_test(
    *,
    require_bundled: bool = False,
    output_file: str | None = None,
    argv: list[str] | None = None,
) -> int:
    """Verify Qt initialization, dependency discovery, and command construction without GUI loop."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        create_application(argv or [APP_NAME])

    yt_info = discover_yt_dlp()
    ff_info = discover_ffmpeg()

    win = MainWindow(auto_check_deps=False)
    win._on_dependencies_checked(yt_info, ff_info)
    builder = win.create_command_builder(for_preview=False)
    sample_cmd = builder.build(win.build_options(), "https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    win.close()
    win.deleteLater()
    QApplication.processEvents()

    ok = yt_info.found and ff_info.found and bool(yt_info.version) and bool(ff_info.version)
    if require_bundled:
        ok = ok and yt_info.is_bundled and ff_info.is_bundled

    report = {
        "app": APP_NAME,
        "version": __version__,
        "frozen": is_frozen(),
        "ok": ok,
        "yt_dlp": {
            "found": yt_info.found,
            "version": yt_info.version,
            "source": yt_info.source_label,
            "is_bundled": yt_info.is_bundled,
            "path": yt_info.path,
        },
        "ffmpeg": {
            "found": ff_info.found,
            "version": ff_info.version,
            "source": ff_info.source_label,
            "is_bundled": ff_info.is_bundled,
            "path": ff_info.path,
        },
        "sample_cmd_len": len(sample_cmd),
    }
    payload = json.dumps(report, indent=2)
    if output_file:
        Path(output_file).write_text(payload, encoding="utf-8")
    if sys.stdout is not None:
        print(payload)
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(argv) if argv is not None else list(sys.argv)
    if "--self-test" in raw_argv:
        require_bundled = "--require-bundled" in raw_argv
        output_file: str | None = None
        qt_argv: list[str] = []
        idx = 0
        while idx < len(raw_argv):
            tok = raw_argv[idx]
            if tok in ("--self-test", "--require-bundled"):
                idx += 1
            elif tok == "--self-test-out" and idx + 1 < len(raw_argv):
                output_file = raw_argv[idx + 1]
                idx += 2
            else:
                qt_argv.append(tok)
                idx += 1
        return run_self_test(
            require_bundled=require_bundled,
            output_file=output_file,
            argv=qt_argv,
        )

    app = create_application(raw_argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
