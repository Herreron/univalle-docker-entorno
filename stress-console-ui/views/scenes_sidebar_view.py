"""
Vista del panel lateral izquierdo (MVC): Stepper de las 6 escenas y marcador de eventos.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from models.scenes_model import SCENES
from views.theme import ACCENT_BLUE, BG_CARD, BORDER_COLOR, BORDER_SUBTLE, TEXT_MUTED, TEXT_PRIMARY


class ScenesSidebarView(QFrame):
    scene_selected = Signal(int)
    mark_event_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("SurfacePanel")
        self.setMinimumWidth(235)
        self.setMaximumWidth(290)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Cabecera del stepper
        head_row = QHBoxLayout()
        title_lbl = QLabel("Escenas (1–6)")
        title_lbl.setStyleSheet("font-size: 13.5px; font-weight: 700;")
        self.counter_lbl = QLabel("Escena 1 de 6")
        self.counter_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {ACCENT_BLUE};")
        head_row.addWidget(title_lbl)
        head_row.addStretch(1)
        head_row.addWidget(self.counter_lbl)
        root.addLayout(head_row)

        # Botones Ant. / Sig.
        nav_row = QHBoxLayout()
        nav_row.setSpacing(8)
        self.btn_prev = QPushButton("← Ant.")
        self.btn_next = QPushButton("Sig. →")
        self.btn_next.setProperty("variant", "primary")
        self.btn_prev.clicked.connect(self._go_prev)
        self.btn_next.clicked.connect(self._go_next)
        nav_row.addWidget(self.btn_prev)
        nav_row.addWidget(self.btn_next)
        root.addLayout(nav_row)

        # Lista scrollable sin barra horizontal y con fondo transparente
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setStyleSheet("background-color: transparent;")

        list_container = QWidget()
        list_container.setObjectName("ScrollContent")
        self.tiles_layout = QVBoxLayout(list_container)
        self.tiles_layout.setContentsMargins(0, 2, 2, 2)
        self.tiles_layout.setSpacing(8)

        self.scene_buttons: list[QPushButton] = []
        for idx, sp in enumerate(SCENES):
            short_title = sp.title if len(sp.title) <= 28 else sp.title[:26] + "…"
            btn = QPushButton(f"{sp.index}. {sp.code}\n{short_title}")
            btn.setToolTip(f"{sp.code}: {sp.title}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, i=idx: self.scene_selected.emit(i))
            self.scene_buttons.append(btn)
            self.tiles_layout.addWidget(btn)

        self.tiles_layout.addStretch(1)
        scroll.setWidget(list_container)
        root.addWidget(scroll, 1)

        # Caja inferior para marcar timestamps de eventos relevantes (Sección 9.2 del PDF)
        marker_box = QFrame()
        marker_box.setObjectName("InnerCard")
        m_layout = QVBoxLayout(marker_box)
        m_layout.setContentsMargins(10, 10, 10, 10)
        m_layout.setSpacing(7)

        m_title = QLabel("Bitácora de Eventos (E5)")
        m_title.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {TEXT_MUTED};")
        self.note_input = QLineEdit()
        self.note_input.setPlaceholderText("Ej: Pico CPU / Lock wait...")
        self.note_input.returnPressed.connect(self._emit_marker)

        btn_mark = QPushButton("📌 Marcar timestamp")
        btn_mark.setToolTip(
            "Guarda hora exacta + CPU/RAM/Locks en docs/evidencias/<escenario>/eventos_timestamps.txt"
        )
        btn_mark.clicked.connect(self._emit_marker)

        m_layout.addWidget(m_title)
        m_layout.addWidget(self.note_input)
        m_layout.addWidget(btn_mark)
        root.addWidget(marker_box)

        self._current_idx = 0
        self.set_active_scene(0)

    def _go_prev(self) -> None:
        if self._current_idx > 0:
            self.scene_selected.emit(self._current_idx - 1)

    def _go_next(self) -> None:
        if self._current_idx < len(SCENES) - 1:
            self.scene_selected.emit(self._current_idx + 1)

    def _emit_marker(self) -> None:
        text = self.note_input.text().strip()
        self.note_input.clear()
        self.mark_event_requested.emit(text)

    def set_active_scene(self, idx: int) -> None:
        self._current_idx = idx
        self.counter_lbl.setText(f"Escena {idx + 1} de {len(SCENES)}")
        self.btn_prev.setEnabled(idx > 0)
        self.btn_next.setEnabled(idx < len(SCENES) - 1)

        for i, btn in enumerate(self.scene_buttons):
            selected = i == idx
            fg = TEXT_PRIMARY if selected else TEXT_MUTED
            bg = "#1b2e4d" if selected else BG_CARD
            border = f"1.5px solid {ACCENT_BLUE}" if selected else f"1px solid {BORDER_SUBTLE}"
            btn.setStyleSheet(
                f"""
                QPushButton {{
                    text-align: left;
                    background-color: {bg};
                    color: {fg};
                    border: {border};
                    border-radius: 9px;
                    padding: 8px 10px;
                    font-size: 11px;
                    font-weight: {'700' if selected else '500'};
                }}
                QPushButton:hover {{
                    border-color: {BORDER_COLOR if not selected else ACCENT_BLUE};
                    background-color: {'#21385e' if selected else '#1a2230'};
                }}
                """
            )
