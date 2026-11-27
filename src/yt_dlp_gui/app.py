"""Application entry point with cross-platform HiDPI and Fusion styling."""

from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from yt_dlp_gui import APP_NAME, __version__
from yt_dlp_gui.ui.main_window import MainWindow


def create_application(argv: Optional[list[str]] = None) -> QApplication:
    """Create and configure the Qt6 QApplication instance."""
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    return app


def main(argv: Optional[list[str]] = None) -> int:
    app = create_application(argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
