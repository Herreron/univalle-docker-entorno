"""
Vista del encabezado institucional (MVC).
Muestra título, créditos con jerarquía equitativa para los 3 integrantes y estado Docker.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from views.theme import ACCENT_BLUE, ACCENT_GREEN, ACCENT_RED, BORDER_COLOR, TEXT_MUTED, TEXT_PRIMARY


class HeaderView(QFrame):
    recheck_docker_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("SurfacePanel")
        self.setFixedHeight(56)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 14, 6)
        layout.setSpacing(12)

        # Icono + Título
        icon_badge = QLabel("⚡")
        icon_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_badge.setFixedSize(34, 34)
        icon_badge.setStyleSheet(
            f"background-color: #1b2a41; color: {ACCENT_BLUE}; border-radius: 8px; font-size: 17px;"
        )

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        title_lbl = QLabel("Univalle StressLab — Consola de Control")
        title_lbl.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {TEXT_PRIMARY};")
        sub_lbl = QLabel("Universidad del Valle — Sede Tuluá · Sistemas Operativos · Arquitectura MVC")
        sub_lbl.setStyleSheet(f"font-size: 11px; color: {TEXT_MUTED};")
        title_col.addWidget(title_lbl)
        title_col.addWidget(sub_lbl)

        left_row = QHBoxLayout()
        left_row.setSpacing(10)
        left_row.addWidget(icon_badge)
        left_row.addLayout(title_col)

        # Créditos equitativos en una sola línea con idéntico color y peso
        members_lbl = QLabel(
            "Juan E. Herrera (2569084)  ·  Juan C. Bolaños (2569260)  ·  Miguel Á. Marín (2477008)"
        )
        members_lbl.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {TEXT_PRIMARY};")

        # Badge interactivo de Docker
        self.docker_btn = QPushButton("● Docker: Verificando...")
        self.docker_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.docker_btn.setToolTip("Haz clic para re-verificar permisos y conexión con Docker Engine")
        self.docker_btn.clicked.connect(self.recheck_docker_requested.emit)
        self.set_docker_status(available=True, text="Docker: Verificando...")

        layout.addLayout(left_row)
        layout.addStretch(1)
        layout.addWidget(members_lbl)
        layout.addWidget(self.docker_btn)

    def set_docker_status(self, available: bool, text: str) -> None:
        dot_color = ACCENT_GREEN if available else ACCENT_RED
        self.docker_btn.setText(f"●  {text}")
        self.docker_btn.setStyleSheet(
            f"""
            QPushButton {{
                background-color: #1c222b;
                border: 1px solid {BORDER_COLOR};
                border-radius: 13px;
                padding: 4px 12px;
                font-size: 11px;
                font-weight: 600;
                color: {dot_color};
            }}
            QPushButton:hover {{
                border-color: {ACCENT_BLUE};
            }}
            """
        )
