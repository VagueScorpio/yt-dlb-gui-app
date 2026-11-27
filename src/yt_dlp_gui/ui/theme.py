"""Modern Dark and Light QSS stylesheets for PySide6."""

from __future__ import annotations

DARK_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #14161b;
    color: #e6e9ef;
    font-family: "Segoe UI", "Inter", "Ubuntu", "Cantarell", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #e6e9ef;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollArea > QWidget > QWidget {
    background-color: transparent;
}

QFrame#Card {
    background-color: #1c1f26;
    border: 1px solid #2b303b;
    border-radius: 10px;
}

QFrame#FooterBar {
    background-color: #181b22;
    border-top: 1px solid #2b303b;
}

QLabel#AppTitle {
    font-size: 17px;
    font-weight: 700;
    color: #f4f6fa;
}

QLabel#AppSubtitle {
    font-size: 12px;
    color: #939bb0;
}

QLabel#SectionTitle {
    font-size: 12px;
    font-weight: 700;
    color: #9aa5be;
    text-transform: uppercase;
    letter-spacing: 0.6px;
}

QLabel#MutedLabel {
    color: #939bb0;
    font-size: 12px;
}

QTabWidget::pane {
    border: 1px solid #2b303b;
    border-radius: 10px;
    background-color: #1c1f26;
    top: -1px;
}

QTabBar::tab {
    background-color: #181b22;
    color: #939bb0;
    border: 1px solid #2b303b;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 7px 16px;
    margin-right: 4px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #1c1f26;
    color: #f4f6fa;
    border-bottom: 2px solid #4f8cff;
}

QTabBar::tab:hover:!selected {
    color: #d6dce8;
    background-color: #212530;
}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {
    background-color: #13161c;
    color: #e6e9ef;
    border: 1px solid #303645;
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: #3a6df0;
}

QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #4f8cff;
}

QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {
    background-color: #181b22;
    color: #6c7486;
    border-color: #262a35;
}

QLineEdit#CommandPreview {
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    background-color: #0f1117;
    color: #a8d1ff;
    border: 1px solid #2b3344;
    padding: 7px 10px;
}

QPlainTextEdit#LogConsole {
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    background-color: #0e1015;
    color: #cfd6e4;
    border: 1px solid #292e3a;
    border-radius: 8px;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
}

QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 5px solid #9aa5be;
}

QComboBox QAbstractItemView {
    background-color: #1c1f26;
    color: #e6e9ef;
    border: 1px solid #3a4152;
    selection-background-color: #3558b5;
    outline: 0;
}

QPushButton {
    background-color: #262b36;
    color: #e6e9ef;
    border: 1px solid #363d4d;
    border-radius: 7px;
    padding: 6px 13px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #2f3543;
    border-color: #464f64;
}

QPushButton:pressed {
    background-color: #20242e;
}

QPushButton:disabled {
    background-color: #1b1e26;
    color: #646c7d;
    border-color: #262a35;
}

QPushButton#PrimaryButton {
    background-color: #3b76f6;
    color: #ffffff;
    border: 1px solid #4e84fa;
    padding: 9px 22px;
    font-size: 14px;
    font-weight: 700;
}

QPushButton#PrimaryButton:hover {
    background-color: #4c83fa;
}

QPushButton#PrimaryButton:pressed {
    background-color: #2d66e3;
}

QPushButton#PrimaryButton:disabled {
    background-color: #273859;
    color: #8899bb;
    border-color: #2d4066;
}

QPushButton#DangerButton {
    background-color: #c73c46;
    color: #ffffff;
    border: 1px solid #d94b55;
    padding: 9px 18px;
    font-weight: 700;
}

QPushButton#DangerButton:hover {
    background-color: #d64650;
}

QPushButton#CollapsibleHeader {
    background-color: #1c1f26;
    color: #d7deec;
    border: 1px solid #2b303b;
    border-radius: 8px;
    padding: 8px 12px;
    text-align: left;
    font-weight: 700;
}

QPushButton#CollapsibleHeader:hover {
    background-color: #222630;
    border-color: #3a4254;
}

QPushButton#SocialPresetButton {
    background-color: #27223a;
    color: #d8c8ff;
    border: 1px solid #52418a;
    padding: 7px 14px;
}

QPushButton#SocialPresetButton:checked {
    background-color: #6b4ce6;
    color: #ffffff;
    border-color: #8669f5;
}

QCheckBox {
    spacing: 7px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #475066;
    background-color: #13161c;
}

QCheckBox::indicator:checked {
    background-color: #3b76f6;
    border-color: #4e84fa;
}

QProgressBar {
    background-color: #13161c;
    border: 1px solid #2e3442;
    border-radius: 6px;
    text-align: center;
    color: #eef2fa;
    font-size: 11px;
    font-weight: 600;
    min-height: 18px;
}

QProgressBar::chunk {
    background-color: #3b76f6;
    border-radius: 5px;
}

QTableWidget {
    background-color: #13161c;
    alternate-background-color: #171a22;
    gridline-color: #262b36;
    border: 1px solid #2b303b;
    border-radius: 8px;
    selection-background-color: #273c66;
}

QHeaderView::section {
    background-color: #1c1f26;
    color: #9aa5be;
    border: none;
    border-bottom: 1px solid #2b303b;
    padding: 6px 8px;
    font-weight: 700;
    font-size: 12px;
}

QLabel[badge="ok"] {
    background-color: #153324;
    color: #6be09b;
    border: 1px solid #21573b;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel[badge="warn"] {
    background-color: #382a14;
    color: #f6c453;
    border: 1px solid #63481b;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel[badge="err"] {
    background-color: #3b191d;
    color: #ff8089;
    border: 1px solid #6b252d;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel[badge="pending"] {
    background-color: #232833;
    color: #9ca5b8;
    border: 1px solid #353c4c;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #353c4d;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #485168;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}
"""

LIGHT_STYLESHEET = """
QMainWindow, QDialog {
    background-color: #f3f5f9;
    color: #1b2230;
    font-family: "Segoe UI", "Inter", "Ubuntu", "Cantarell", sans-serif;
    font-size: 13px;
}

QWidget {
    color: #1b2230;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollArea > QWidget > QWidget {
    background-color: transparent;
}

QFrame#Card {
    background-color: #ffffff;
    border: 1px solid #d9dfe9;
    border-radius: 10px;
}

QFrame#FooterBar {
    background-color: #eaedf3;
    border-top: 1px solid #d4dae6;
}

QLabel#AppTitle {
    font-size: 17px;
    font-weight: 700;
    color: #111827;
}

QLabel#AppSubtitle {
    font-size: 12px;
    color: #5b6578;
}

QLabel#SectionTitle {
    font-size: 12px;
    font-weight: 700;
    color: #556075;
    text-transform: uppercase;
    letter-spacing: 0.6px;
}

QLabel#MutedLabel {
    color: #5b6578;
    font-size: 12px;
}

QTabWidget::pane {
    border: 1px solid #d9dfe9;
    border-radius: 10px;
    background-color: #ffffff;
    top: -1px;
}

QTabBar::tab {
    background-color: #e7ebf2;
    color: #556075;
    border: 1px solid #d9dfe9;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 7px 16px;
    margin-right: 4px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #111827;
    border-bottom: 2px solid #2563eb;
}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {
    background-color: #ffffff;
    color: #1b2230;
    border: 1px solid #c9d2e0;
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
}

QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #2563eb;
}

QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {
    background-color: #f1f4f8;
    color: #8a94a6;
}

QLineEdit#CommandPreview {
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    background-color: #f6f8fc;
    color: #1d4ed8;
    border: 1px solid #cfd8ea;
    padding: 7px 10px;
}

QPlainTextEdit#LogConsole {
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    background-color: #f8fafc;
    color: #1e293b;
    border: 1px solid #d2dae6;
    border-radius: 8px;
}

QPushButton {
    background-color: #eef1f6;
    color: #1b2230;
    border: 1px solid #cbd3e1;
    border-radius: 7px;
    padding: 6px 13px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #e2e7f0;
}

QPushButton:disabled {
    background-color: #f1f3f7;
    color: #9ba4b5;
}

QPushButton#PrimaryButton {
    background-color: #2563eb;
    color: #ffffff;
    border: 1px solid #1d4ed8;
    padding: 9px 22px;
    font-size: 14px;
    font-weight: 700;
}

QPushButton#PrimaryButton:hover {
    background-color: #1d4ed8;
}

QPushButton#DangerButton {
    background-color: #dc2626;
    color: #ffffff;
    border: 1px solid #b91c1c;
    padding: 9px 18px;
    font-weight: 700;
}

QPushButton#CollapsibleHeader {
    background-color: #ffffff;
    color: #1b2230;
    border: 1px solid #d9dfe9;
    border-radius: 8px;
    padding: 8px 12px;
    text-align: left;
    font-weight: 700;
}

QPushButton#CollapsibleHeader:hover {
    background-color: #f5f7fb;
}

QPushButton#SocialPresetButton {
    background-color: #f3efff;
    color: #5b21b6;
    border: 1px solid #c4b5fd;
    padding: 7px 14px;
}

QPushButton#SocialPresetButton:checked {
    background-color: #6d28d9;
    color: #ffffff;
    border-color: #5b21b6;
}

QProgressBar {
    background-color: #e9edf5;
    border: 1px solid #cfd7e5;
    border-radius: 6px;
    text-align: center;
    color: #111827;
    font-size: 11px;
    font-weight: 600;
    min-height: 18px;
}

QProgressBar::chunk {
    background-color: #2563eb;
    border-radius: 5px;
}

QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafd;
    gridline-color: #e3e8f0;
    border: 1px solid #d9dfe9;
    border-radius: 8px;
    selection-background-color: #dbeafe;
    selection-color: #111827;
}

QHeaderView::section {
    background-color: #f1f4f9;
    color: #475569;
    border: none;
    border-bottom: 1px solid #d9dfe9;
    padding: 6px 8px;
    font-weight: 700;
    font-size: 12px;
}

QLabel[badge="ok"] {
    background-color: #dcfce7;
    color: #166534;
    border: 1px solid #86efac;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel[badge="warn"] {
    background-color: #fef3c7;
    color: #92400e;
    border: 1px solid #fcd34d;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel[badge="err"] {
    background-color: #fee2e2;
    color: #991b1b;
    border: 1px solid #fca5a5;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel[badge="pending"] {
    background-color: #e5e7eb;
    color: #4b5563;
    border: 1px solid #d1d5db;
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #c5cedd;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #a5b2c7;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
    height: 0px;
}
"""


def get_stylesheet(theme: str = "dark") -> str:
    return LIGHT_STYLESHEET if theme == "light" else DARK_STYLESHEET
