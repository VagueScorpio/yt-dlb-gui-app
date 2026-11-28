"""Modern Dark and Light QSS stylesheets for PySide6 generated from a shared template."""

from __future__ import annotations

from functools import lru_cache

_STYLE_TEMPLATE = """
QMainWindow, QDialog {{
    background-color: {bg};
    color: {fg};
    font-family: "Segoe UI", "Inter", "Ubuntu", "Cantarell", sans-serif;
    font-size: 13px;
}}

QWidget {{
    color: {fg};
}}

QToolTip {{
    background-color: {tooltip_bg};
    color: {tooltip_fg};
    border: 1px solid {border_strong};
    border-radius: 5px;
    padding: 4px 8px;
}}

QMenu {{
    background-color: {card_bg};
    color: {fg};
    border: 1px solid {border_strong};
    padding: 4px;
}}

QMenu::item:selected {{
    background-color: {selection_bg};
    color: {selection_fg};
    border-radius: 4px;
}}

QScrollArea {{
    border: none;
    background-color: transparent;
}}

QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

QFrame#Card {{
    background-color: {card_bg};
    border: 1px solid {border};
    border-radius: 10px;
}}

QFrame#FooterBar {{
    background-color: {footer_bg};
    border-top: 1px solid {border};
}}

QLabel#AppTitle {{
    font-size: 17px;
    font-weight: 700;
    color: {title_fg};
}}

QLabel#AppSubtitle {{
    font-size: 12px;
    color: {muted_fg};
}}

QLabel#SectionTitle {{
    font-size: 11px;
    font-weight: 700;
    color: {section_fg};
}}

QLabel#MutedLabel {{
    color: {muted_fg};
    font-size: 12px;
}}

QTabWidget::pane {{
    border: 1px solid {border};
    border-radius: 10px;
    background-color: {card_bg};
    top: -1px;
}}

QTabBar::tab {{
    background-color: {tab_bg};
    color: {muted_fg};
    border: 1px solid {border};
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 7px 16px;
    margin-right: 4px;
    font-weight: 600;
}}

QTabBar::tab:selected {{
    background-color: {card_bg};
    color: {title_fg};
    border-bottom: 2px solid {accent};
}}

QTabBar::tab:hover:!selected {{
    color: {fg};
    background-color: {tab_hover_bg};
}}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background-color: {input_bg};
    color: {fg};
    border: 1px solid {input_border};
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: {selection_bg};
    selection-color: {selection_fg};
}}

QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {{
    border: 1px solid {accent};
}}

QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    background-color: {disabled_bg};
    color: {disabled_fg};
    border-color: {disabled_border};
}}

QLineEdit#CommandPreview {{
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    background-color: {preview_bg};
    color: {preview_fg};
    border: 1px solid {preview_border};
    padding: 7px 10px;
}}

QPlainTextEdit#LogConsole {{
    font-family: "JetBrains Mono", "Cascadia Code", "Consolas", "DejaVu Sans Mono", monospace;
    font-size: 12px;
    background-color: {console_bg};
    color: {console_fg};
    border: 1px solid {border};
    border-radius: 8px;
}}

QComboBox QAbstractItemView {{
    background-color: {card_bg};
    color: {fg};
    border: 1px solid {border_strong};
    selection-background-color: {selection_bg};
    selection-color: {selection_fg};
    outline: 0;
}}

QPushButton {{
    background-color: {btn_bg};
    color: {fg};
    border: 1px solid {btn_border};
    border-radius: 7px;
    padding: 6px 13px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {btn_hover_bg};
    border-color: {btn_hover_border};
}}

QPushButton:pressed {{
    background-color: {btn_pressed_bg};
}}

QPushButton:disabled {{
    background-color: {disabled_bg};
    color: {disabled_fg};
    border-color: {disabled_border};
}}

QPushButton#PrimaryButton {{
    background-color: {primary_bg};
    color: #ffffff;
    border: 1px solid {primary_border};
    padding: 9px 22px;
    font-size: 14px;
    font-weight: 700;
}}

QPushButton#PrimaryButton:hover {{
    background-color: {primary_hover};
}}

QPushButton#PrimaryButton:pressed {{
    background-color: {primary_pressed};
}}

QPushButton#PrimaryButton:disabled {{
    background-color: {primary_disabled_bg};
    color: {primary_disabled_fg};
    border-color: {primary_disabled_border};
}}

QPushButton#DangerButton {{
    background-color: {danger_bg};
    color: #ffffff;
    border: 1px solid {danger_border};
    padding: 9px 18px;
    font-weight: 700;
}}

QPushButton#DangerButton:hover {{
    background-color: {danger_hover};
}}

QPushButton#DangerButton:pressed {{
    background-color: {danger_pressed};
}}

QPushButton#DangerButton:disabled {{
    background-color: {danger_disabled_bg};
    color: {danger_disabled_fg};
    border-color: {danger_disabled_border};
}}

QPushButton#CollapsibleHeader {{
    background-color: {card_bg};
    color: {fg};
    border: 1px solid {border};
    border-radius: 8px;
    padding: 8px 12px;
    text-align: left;
    font-weight: 700;
}}

QPushButton#CollapsibleHeader:hover {{
    background-color: {tab_hover_bg};
    border-color: {border_strong};
}}

QPushButton#SocialPresetButton {{
    background-color: {social_bg};
    color: {social_fg};
    border: 1px solid {social_border};
    padding: 7px 14px;
}}

QPushButton#SocialPresetButton:checked {{
    background-color: {social_checked_bg};
    color: #ffffff;
    border-color: {social_checked_border};
}}

QCheckBox {{
    spacing: 7px;
}}

QCheckBox:disabled {{
    color: {disabled_fg};
}}

QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid {checkbox_border};
    background-color: {input_bg};
}}

QCheckBox::indicator:checked {{
    background-color: {primary_bg};
    border: 2px solid {checkbox_checked_ring};
}}

QCheckBox::indicator:disabled {{
    background-color: {disabled_bg};
    border-color: {disabled_border};
}}

QProgressBar {{
    background-color: {progress_bg};
    border: 1px solid {border};
    border-radius: 6px;
    text-align: center;
    color: {title_fg};
    font-size: 11px;
    font-weight: 600;
    min-height: 18px;
}}

QProgressBar::chunk {{
    background-color: {primary_bg};
    border-radius: 5px;
}}

QTableWidget {{
    background-color: {input_bg};
    alternate-background-color: {table_alt_bg};
    gridline-color: {table_grid};
    border: 1px solid {border};
    border-radius: 8px;
    selection-background-color: {table_sel_bg};
    selection-color: {table_sel_fg};
}}

QHeaderView::section {{
    background-color: {table_header_bg};
    color: {section_fg};
    border: none;
    border-bottom: 1px solid {border};
    padding: 6px 8px;
    font-weight: 700;
    font-size: 12px;
}}

QLabel[badge="ok"] {{
    background-color: {badge_ok_bg};
    color: {badge_ok_fg};
    border: 1px solid {badge_ok_border};
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel[badge="warn"] {{
    background-color: {badge_warn_bg};
    color: {badge_warn_fg};
    border: 1px solid {badge_warn_border};
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel[badge="err"] {{
    background-color: {badge_err_bg};
    color: {badge_err_fg};
    border: 1px solid {badge_err_border};
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel[badge="pending"] {{
    background-color: {badge_pending_bg};
    color: {badge_pending_fg};
    border: 1px solid {badge_pending_border};
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#CookieHint[hintState="ok"] {{
    background-color: {badge_ok_bg};
    color: {badge_ok_fg};
    border: 1px solid {badge_ok_border};
    border-radius: 7px;
    padding: 6px 10px;
    font-size: 12px;
}}

QLabel#CookieHint[hintState="warn"] {{
    background-color: {badge_warn_bg};
    color: {badge_warn_fg};
    border: 1px solid {badge_warn_border};
    border-radius: 7px;
    padding: 6px 10px;
    font-size: 12px;
}}

QLabel#CookieHint[hintState="muted"] {{
    color: {muted_fg};
    font-size: 12px;
    padding: 2px 2px;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: {scroll_handle};
    border-radius: 4px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: {scroll_handle_hover};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0px;
}}
"""

_DARK_PALETTE = {
    "bg": "#14161b",
    "fg": "#e6e9ef",
    "title_fg": "#f4f6fa",
    "muted_fg": "#939bb0",
    "section_fg": "#9aa5be",
    "card_bg": "#1c1f26",
    "footer_bg": "#181b22",
    "tab_bg": "#181b22",
    "tab_hover_bg": "#212530",
    "border": "#2b303b",
    "border_strong": "#3a4254",
    "accent": "#4f8cff",
    "input_bg": "#13161c",
    "input_border": "#303645",
    "disabled_bg": "#181b22",
    "disabled_fg": "#646c7d",
    "disabled_border": "#262a35",
    "selection_bg": "#3558b5",
    "selection_fg": "#ffffff",
    "preview_bg": "#0f1117",
    "preview_fg": "#a8d1ff",
    "preview_border": "#2b3344",
    "console_bg": "#0e1015",
    "console_fg": "#cfd6e4",
    "tooltip_bg": "#232834",
    "tooltip_fg": "#eef2fa",
    "btn_bg": "#262b36",
    "btn_border": "#363d4d",
    "btn_hover_bg": "#2f3543",
    "btn_hover_border": "#464f64",
    "btn_pressed_bg": "#20242e",
    "primary_bg": "#3b76f6",
    "primary_border": "#4e84fa",
    "primary_hover": "#4c83fa",
    "primary_pressed": "#2d66e3",
    "primary_disabled_bg": "#24304a",
    "primary_disabled_fg": "#7e8eab",
    "primary_disabled_border": "#2d3c5c",
    "danger_bg": "#c73c46",
    "danger_border": "#d94b55",
    "danger_hover": "#d64650",
    "danger_pressed": "#a8313a",
    "danger_disabled_bg": "#382428",
    "danger_disabled_fg": "#8a6d71",
    "danger_disabled_border": "#472c31",
    "social_bg": "#27223a",
    "social_fg": "#d8c8ff",
    "social_border": "#52418a",
    "social_checked_bg": "#6b4ce6",
    "social_checked_border": "#8669f5",
    "checkbox_border": "#475066",
    "checkbox_checked_ring": "#8cb4ff",
    "progress_bg": "#13161c",
    "table_alt_bg": "#171a22",
    "table_grid": "#262b36",
    "table_sel_bg": "#273c66",
    "table_sel_fg": "#f4f6fa",
    "table_header_bg": "#1c1f26",
    "badge_ok_bg": "#153324",
    "badge_ok_fg": "#6be09b",
    "badge_ok_border": "#21573b",
    "badge_warn_bg": "#382a14",
    "badge_warn_fg": "#f6c453",
    "badge_warn_border": "#63481b",
    "badge_err_bg": "#3b191d",
    "badge_err_fg": "#ff8089",
    "badge_err_border": "#6b252d",
    "badge_pending_bg": "#232833",
    "badge_pending_fg": "#9ca5b8",
    "badge_pending_border": "#353c4c",
    "scroll_handle": "#353c4d",
    "scroll_handle_hover": "#485168",
}

_LIGHT_PALETTE = {
    "bg": "#f3f5f9",
    "fg": "#1b2230",
    "title_fg": "#111827",
    "muted_fg": "#5b6578",
    "section_fg": "#475569",
    "card_bg": "#ffffff",
    "footer_bg": "#eaedf3",
    "tab_bg": "#e7ebf2",
    "tab_hover_bg": "#f0f3f8",
    "border": "#d9dfe9",
    "border_strong": "#bcc6d8",
    "accent": "#2563eb",
    "input_bg": "#ffffff",
    "input_border": "#c9d2e0",
    "disabled_bg": "#f1f4f8",
    "disabled_fg": "#8a94a6",
    "disabled_border": "#dce2ec",
    "selection_bg": "#2563eb",
    "selection_fg": "#ffffff",
    "preview_bg": "#f6f8fc",
    "preview_fg": "#1d4ed8",
    "preview_border": "#cfd8ea",
    "console_bg": "#f8fafc",
    "console_fg": "#1e293b",
    "tooltip_bg": "#1e293b",
    "tooltip_fg": "#f8fafc",
    "btn_bg": "#eef1f6",
    "btn_border": "#cbd3e1",
    "btn_hover_bg": "#e2e7f0",
    "btn_hover_border": "#b5c0d4",
    "btn_pressed_bg": "#d5dce8",
    "primary_bg": "#2563eb",
    "primary_border": "#1d4ed8",
    "primary_hover": "#1d4ed8",
    "primary_pressed": "#1e40af",
    "primary_disabled_bg": "#bfdbfe",
    "primary_disabled_fg": "#64748b",
    "primary_disabled_border": "#93c5fd",
    "danger_bg": "#dc2626",
    "danger_border": "#b91c1c",
    "danger_hover": "#b91c1c",
    "danger_pressed": "#991b1b",
    "danger_disabled_bg": "#f3d4d6",
    "danger_disabled_fg": "#8f6568",
    "danger_disabled_border": "#e5b8bc",
    "social_bg": "#f3efff",
    "social_fg": "#5b21b6",
    "social_border": "#c4b5fd",
    "social_checked_bg": "#6d28d9",
    "social_checked_border": "#5b21b6",
    "checkbox_border": "#94a3b8",
    "checkbox_checked_ring": "#93c5fd",
    "progress_bg": "#e9edf5",
    "table_alt_bg": "#f8fafd",
    "table_grid": "#e3e8f0",
    "table_sel_bg": "#dbeafe",
    "table_sel_fg": "#111827",
    "table_header_bg": "#f1f4f9",
    "badge_ok_bg": "#dcfce7",
    "badge_ok_fg": "#166534",
    "badge_ok_border": "#86efac",
    "badge_warn_bg": "#fef3c7",
    "badge_warn_fg": "#92400e",
    "badge_warn_border": "#fcd34d",
    "badge_err_bg": "#fee2e2",
    "badge_err_fg": "#991b1b",
    "badge_err_border": "#fca5a5",
    "badge_pending_bg": "#e5e7eb",
    "badge_pending_fg": "#4b5563",
    "badge_pending_border": "#d1d5db",
    "scroll_handle": "#c5cedd",
    "scroll_handle_hover": "#a5b2c7",
}

@lru_cache(maxsize=2)
def get_stylesheet(theme: str = "dark") -> str:
    palette = _LIGHT_PALETTE if theme == "light" else _DARK_PALETTE
    return _STYLE_TEMPLATE.format(**palette)
