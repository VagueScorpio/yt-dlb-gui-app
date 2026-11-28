"""About & Third-Party Licenses dialog displaying bundled notices, GPL/LGPL texts, and manifest."""

from __future__ import annotations

import json

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from yt_dlp_gui import APP_NAME, __version__
from yt_dlp_gui.core.bundled import (
    is_frozen,
    load_bundle_manifest,
    load_license_documents,
)


class AboutDialog(QDialog):
    """Displays application version, bundled component metadata, and full license texts."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"About {APP_NAME} — Licenses & Notices")
        self.resize(700, 520)
        self.setMinimumSize(540, 380)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(10)

        mode = "Standalone Frozen Executable" if is_frozen() else "Source / Python Installation"
        header = QLabel(f"{APP_NAME} v{__version__}")
        header.setObjectName("AppTitle")
        root.addWidget(header)

        subtitle = QLabel(
            f"Runtime mode: {mode}  •  Bundled standalone builds include GPL-3.0 FFmpeg "
            "and LGPL-3.0 PySide6 (Qt6)."
        )
        subtitle.setObjectName("MutedLabel")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        self.tabs = QTabWidget()
        for tab_title, content in load_license_documents():
            viewer = QPlainTextEdit()
            viewer.setObjectName("LogConsole")
            viewer.setReadOnly(True)
            viewer.setPlainText(content)
            self.tabs.addTab(viewer, tab_title)

        manifest = load_bundle_manifest()
        if manifest is not None:
            manifest_viewer = QPlainTextEdit()
            manifest_viewer.setObjectName("LogConsole")
            manifest_viewer.setReadOnly(True)
            manifest_viewer.setPlainText(json.dumps(manifest, indent=2))
            self.tabs.addTab(manifest_viewer, "Bundle Manifest")

        root.addWidget(self.tabs, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_row.addWidget(buttons)
        root.addLayout(btn_row)
