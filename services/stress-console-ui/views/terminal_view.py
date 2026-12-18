"""
Vista de la consola interactiva estilo terminal (MVC).
Incluye historial de comandos (flechas Arriba/Abajo) y streaming en tiempo real.
"""

from __future__ import annotations

import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from views.theme import ACCENT_AMBER, ACCENT_GREEN, TEXT_MUTED, TEXT_PRIMARY


class CommandInputLine(QLineEdit):
    """Campo de comandos con soporte de historial mediante flechas Arriba/Abajo."""

    def __init__(self) -> None:
        super().__init__()
        self._history: list[str] = []
        self._hist_idx: int = 0

    def record_command(self, cmd: str) -> None:
        if cmd and (not self._history or self._history[-1] != cmd):
            self._history.append(cmd)
        self._hist_idx = len(self._history)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Up and self._history:
            self._hist_idx = max(0, self._hist_idx - 1)
            self.setText(self._history[self._hist_idx])
            return
        if event.key() == Qt.Key.Key_Down and self._history:
            self._hist_idx = min(len(self._history), self._hist_idx + 1)
            if self._hist_idx == len(self._history):
                self.clear()
            else:
                self.setText(self._history[self._hist_idx])
            return
        super().keyPressEvent(event)


class TerminalView(QFrame):
    command_submitted = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("TerminalFrame")
        self.setMinimumHeight(175)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Barra superior con los 3 puntos tipo ventana de terminal
        header = QFrame()
        header.setObjectName("TerminalHeader")
        header.setFixedHeight(34)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(10, 4, 10, 4)
        h_layout.setSpacing(6)

        for dot_hex in ("#ff5f56", "#ffbd2e", "#27c93f"):
            dot = QLabel()
            dot.setFixedSize(10, 10)
            dot.setStyleSheet(f"background-color: {dot_hex}; border-radius: 5px;")
            h_layout.addWidget(dot)

        title_lbl = QLabel("  terminal — ~/univalle-docker-entorno")
        title_lbl.setStyleSheet(
            f"color: {TEXT_MUTED}; font-family: 'Roboto Mono', monospace; font-size: 11px;"
        )
        h_layout.addWidget(title_lbl)
        h_layout.addStretch(1)

        self.status_lbl = QLabel("Listo")
        self.status_lbl.setStyleSheet(
            f"color: {ACCENT_GREEN}; font-family: 'Roboto Mono', monospace; font-size: 11px; font-weight: 700;"
        )
        btn_clear = QPushButton("Limpiar")
        btn_clear.setFixedHeight(24)
        btn_clear.clicked.connect(self.clear_terminal)

        h_layout.addWidget(self.status_lbl)
        h_layout.addWidget(btn_clear)
        root.addWidget(header)

        # Área scrollable de salida monoespaciada
        self.output = QPlainTextEdit()
        self.output.setObjectName("TerminalOutput")
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(1500)
        root.addWidget(self.output, 1)

        # Barra inferior de entrada manual
        input_bar = QFrame()
        input_bar.setObjectName("TerminalInputBar")
        input_bar.setFixedHeight(40)
        i_layout = QHBoxLayout(input_bar)
        i_layout.setContentsMargins(10, 4, 10, 4)
        i_layout.setSpacing(8)

        prompt_lbl = QLabel("$")
        prompt_lbl.setStyleSheet(
            f"color: {ACCENT_GREEN}; font-family: 'Roboto Mono', monospace; font-size: 13px; font-weight: 700;"
        )
        self.cmd_input = CommandInputLine()
        self.cmd_input.setPlaceholderText(
            "Escribe un comando manual (ej. docker ps, vmstat 1 3, pkexec renice -n 10 -p <PID>) y pulsa Enter..."
        )
        self.cmd_input.returnPressed.connect(self._submit)

        btn_exec = QPushButton("▶ Ejecutar")
        btn_exec.setProperty("variant", "primary")
        btn_exec.setFixedHeight(28)
        btn_exec.clicked.connect(self._submit)

        i_layout.addWidget(prompt_lbl)
        i_layout.addWidget(self.cmd_input, 1)
        i_layout.addWidget(btn_exec)
        root.addWidget(input_bar)

    def _submit(self) -> None:
        raw = self.cmd_input.text().strip()
        if not raw:
            return
        self.cmd_input.record_command(raw)
        self.cmd_input.clear()
        if raw in ("clear", "cls"):
            self.clear_terminal()
            return
        self.command_submitted.emit(raw)

    def append_line(self, text: str, color: str = TEXT_PRIMARY) -> None:
        escaped = html.escape(text).replace(" ", "&nbsp;")
        self.output.appendHtml(f'<span style="color:{color};">{escaped}</span>')
        sb = self.output.verticalScrollBar()
        sb.setValue(sb.maximum())

    def clear_terminal(self) -> None:
        self.output.clear()

    def set_busy_count(self, active_count: int) -> None:
        if active_count > 0:
            self.status_lbl.setText(f"Ejecutando ({active_count})...")
            self.status_lbl.setStyleSheet(
                f"color: {ACCENT_AMBER}; font-family: 'Roboto Mono', monospace; font-size: 11px; font-weight: 700;"
            )
        else:
            self.status_lbl.setText("Listo")
            self.status_lbl.setStyleSheet(
                f"color: {ACCENT_GREEN}; font-family: 'Roboto Mono', monospace; font-size: 11px; font-weight: 700;"
            )
