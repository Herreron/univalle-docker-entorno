"""
Tema oscuro moderno (Slate Dark QSS) para PySide6.
Corrige fondos de QScrollArea, estiliza scrollbars delgados y da mayor respiro visual.
"""

from __future__ import annotations

BG_MAIN = "#0f141c"
BG_SURFACE = "#171d27"
BG_ELEVATED = "#1f2735"
BG_CARD = "#141a24"
BG_TERMINAL = "#0b0f16"
BORDER_COLOR = "#2b3545"
BORDER_SUBTLE = "#232c3a"
TEXT_PRIMARY = "#edf2f7"
TEXT_MUTED = "#94a3b8"
ACCENT_BLUE = "#3b82f6"
ACCENT_GREEN = "#22c55e"
ACCENT_AMBER = "#eab308"
ACCENT_RED = "#ef4444"


def metric_hex_color(pct: float) -> str:
    if pct >= 80.0:
        return ACCENT_RED
    if pct >= 55.0:
        return ACCENT_AMBER
    return ACCENT_GREEN


APP_STYLESHEET = f"""
QMainWindow, QWidget#CentralRoot {{
    background-color: {BG_MAIN};
    color: {TEXT_PRIMARY};
    font-family: "Inter", "Segoe UI", "Noto Sans", sans-serif;
    font-size: 12px;
}}

QWidget {{
    color: {TEXT_PRIMARY};
}}

QLabel {{
    color: {TEXT_PRIMARY};
    background: transparent;
}}

QFrame#SurfacePanel {{
    background-color: {BG_SURFACE};
    border: 1px solid {BORDER_COLOR};
    border-radius: 12px;
}}

QFrame#InnerCard {{
    background-color: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 10px;
}}

QFrame#TerminalFrame {{
    background-color: {BG_TERMINAL};
    border: 1px solid {BORDER_COLOR};
    border-radius: 12px;
}}

QFrame#TerminalHeader {{
    background-color: {BG_ELEVATED};
    border-bottom: 1px solid {BORDER_COLOR};
    border-top-left-radius: 11px;
    border-top-right-radius: 11px;
}}

QFrame#TerminalInputBar {{
    background-color: {BG_SURFACE};
    border-top: 1px solid {BORDER_COLOR};
    border-bottom-left-radius: 11px;
    border-bottom-right-radius: 11px;
}}

/* Elimina por completo el fondo blanco/gris por defecto de QScrollArea en Qt */
QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

QWidget#ScrollContent {{
    background-color: transparent;
}}

/* Scrollbars oscuros y minimalistas */
QScrollBar:vertical {{
    background: transparent;
    width: 7px;
    margin: 2px 0;
}}

QScrollBar::handle:vertical {{
    background: #334155;
    min-height: 24px;
    border-radius: 3px;
}}

QScrollBar::handle:vertical:hover {{
    background: #475569;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0px;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 7px;
}}

QScrollBar::handle:horizontal {{
    background: #334155;
    border-radius: 3px;
}}

QTabWidget::pane {{
    background-color: {BG_SURFACE};
    border: 1px solid {BORDER_COLOR};
    border-radius: 12px;
    top: -1px;
}}

QTabBar::tab {{
    background-color: {BG_CARD};
    color: {TEXT_MUTED};
    border: 1px solid {BORDER_SUBTLE};
    border-bottom: none;
    border-top-left-radius: 9px;
    border-top-right-radius: 9px;
    padding: 7px 16px;
    margin-right: 5px;
    font-weight: 600;
}}

QTabBar::tab:selected {{
    background-color: {BG_SURFACE};
    color: {TEXT_PRIMARY};
    border-color: {ACCENT_BLUE};
}}

QTabBar::tab:hover:!selected {{
    background-color: {BG_ELEVATED};
    color: {TEXT_PRIMARY};
}}

QPushButton {{
    background-color: {BG_ELEVATED};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 8px;
    padding: 6px 12px;
    font-weight: 600;
}}

QPushButton:hover {{
    border-color: {ACCENT_BLUE};
    background-color: #273244;
}}

QPushButton:disabled {{
    color: #526075;
    border-color: #232c3a;
    background-color: #161d28;
}}

QPushButton[variant="primary"] {{
    background-color: #1d3a68;
    border-color: {ACCENT_BLUE};
    color: #93c5fd;
}}

QPushButton[variant="primary"]:hover {{
    background-color: #244880;
}}

QPushButton[variant="success"] {{
    background-color: #14532d;
    border: 1.5px solid {ACCENT_GREEN};
    color: #ffffff;
    font-weight: 700;
}}

QPushButton[variant="success"]:hover {{
    background-color: #166534;
    border-color: #4ade80;
    color: #ffffff;
}}

QPushButton[variant="warning"] {{
    background-color: #42320e;
    border-color: {ACCENT_AMBER};
    color: #fde047;
}}

QPushButton[variant="warning"]:hover {{
    background-color: #574212;
}}

QPushButton[variant="danger"] {{
    background-color: #451a1a;
    border-color: {ACCENT_RED};
    color: #fca5a5;
}}

QPushButton[variant="danger"]:hover {{
    background-color: #5c2121;
}}

QLineEdit, QSpinBox {{
    background-color: {BG_MAIN};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 7px;
    padding: 4px 8px;
    font-family: "Roboto Mono", "JetBrains Mono", monospace;
    font-size: 11.5px;
}}

QLineEdit:focus, QSpinBox:focus {{
    border-color: {ACCENT_BLUE};
}}

QPlainTextEdit#TerminalOutput {{
    background-color: {BG_TERMINAL};
    color: {TEXT_PRIMARY};
    border: none;
    font-family: "Roboto Mono", "JetBrains Mono", monospace;
    font-size: 11.5px;
    padding: 8px 10px;
}}

QProgressBar {{
    background-color: #0b0f16;
    border: 1px solid #232c3a;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}}

QProgressBar::chunk {{
    background-color: {ACCENT_GREEN};
    border-radius: 3px;
}}

QTableWidget {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: none;
    gridline-color: #232c3a;
    font-family: "Roboto Mono", "JetBrains Mono", monospace;
    font-size: 11px;
}}

QHeaderView::section {{
    background-color: {BG_SURFACE};
    color: {TEXT_MUTED};
    border: none;
    border-bottom: 1px solid {BORDER_COLOR};
    padding: 4px 5px;
    font-size: 10.5px;
    font-weight: 600;
}}

QSplitter::handle {{
    background-color: transparent;
}}

QSplitter::handle:horizontal {{
    width: 7px;
}}

QSplitter::handle:vertical {{
    height: 8px;
}}

QSplitter::handle:hover {{
    background-color: #2b3a55;
    border-radius: 3px;
}}
"""
