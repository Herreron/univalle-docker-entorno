"""
Vista del panel de control nativo de StressLab (:3001) y acciones por escena (MVC).
Diseño espacioso sin desbordamiento horizontal ni fondos blancos en scroll.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from models.scenes_model import MECHANISMS, MechanismMeta, SceneSpec
from views.theme import (
    ACCENT_BLUE,
    ACCENT_GREEN,
    ACCENT_RED,
    BG_CARD,
    BORDER_COLOR,
    BORDER_SUBTLE,
    TEXT_MUTED,
    TEXT_PRIMARY,
)


class KpiCardWidget(QFrame):
    def __init__(self, title: str, initial_val: str, initial_sub: str) -> None:
        super().__init__()
        self.setObjectName("InnerCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(3)

        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(f"font-size: 10.5px; font-weight: 700; color: {TEXT_MUTED};")
        self.val_lbl = QLabel(initial_val)
        self.val_lbl.setStyleSheet(
            f"font-size: 15px; font-weight: 700; font-family: 'Roboto Mono', monospace; color: {TEXT_PRIMARY};"
        )
        self.sub_lbl = QLabel(initial_sub)
        self.sub_lbl.setStyleSheet(f"font-size: 10px; color: {TEXT_MUTED};")

        layout.addWidget(t_lbl)
        layout.addWidget(self.val_lbl)
        layout.addWidget(self.sub_lbl)

    def set_values(self, value: str, sub: str, alert: bool = False) -> None:
        self.val_lbl.setText(value)
        self.sub_lbl.setText(sub)
        fg = ACCENT_RED if alert else TEXT_PRIMARY
        border = f"1.5px solid {ACCENT_RED}" if alert else f"1px solid {BORDER_SUBTLE}"
        self.val_lbl.setStyleSheet(
            f"font-size: 15px; font-weight: 700; font-family: 'Roboto Mono', monospace; color: {fg};"
        )
        self.setStyleSheet(
            f"QFrame#InnerCard {{ background-color: {BG_CARD}; border: {border}; border-radius: 10px; }}"
        )


class MechanismCardWidget(QFrame):
    toggle_clicked = Signal(str, dict)

    def __init__(self, meta: MechanismMeta) -> None:
        super().__init__()
        self.meta = meta
        self.is_running = False
        self.setObjectName("InnerCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # Cabecera: Título + Badge ACTIVO / INACTIVO
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        t_lbl = QLabel(meta.title)
        t_lbl.setStyleSheet("font-size: 13px; font-weight: 700;")
        tag_lbl = QLabel(meta.tag)
        tag_lbl.setStyleSheet(f"font-size: 10.5px; color: {TEXT_MUTED};")
        title_col.addWidget(t_lbl)
        title_col.addWidget(tag_lbl)

        self.badge_lbl = QLabel("INACTIVO")
        self.badge_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_row.addLayout(title_col, 1)
        top_row.addWidget(self.badge_lbl)
        root.addLayout(top_row)

        # Fila de parámetros compactos (sin flechas laterales que roban ancho) + botón Iniciar/Detener
        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(6)

        self.conc_spin = self._make_spin(1, meta.max_conc, meta.default_conc, "Conc ")
        self.dur_spin = self._make_spin(1, 600, meta.default_dur, "Seg ")
        ctrl_row.addWidget(self.conc_spin)
        ctrl_row.addWidget(self.dur_spin)

        self.extra_spin: QSpinBox | None = None
        if meta.extra_param is not None:
            short_lbl = "Lote " if meta.extra_param == "batchSize" else "Ms "
            self.extra_spin = self._make_spin(
                meta.min_extra,
                meta.max_extra,
                meta.default_extra,
                short_lbl,
            )
            if meta.extra_param == "lockHoldMs":
                self.extra_spin.setSingleStep(100)
            ctrl_row.addWidget(self.extra_spin)

        ctrl_row.addStretch(1)

        self.btn_toggle = QPushButton("▶ Iniciar")
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setFixedHeight(28)
        self.btn_toggle.clicked.connect(self._on_toggle)
        ctrl_row.addWidget(self.btn_toggle)
        root.addLayout(ctrl_row)

        # Estadísticas en vivo
        self.stats_lbl = QLabel("Ops: 0  ·  Lat: 0.0 ms  ·  Err: 0")
        self.stats_lbl.setStyleSheet(
            f"font-size: 10.5px; font-family: 'Roboto Mono', monospace; color: {TEXT_MUTED};"
        )
        root.addWidget(self.stats_lbl)

        self._apply_running_style(False, 0)

    @staticmethod
    def _make_spin(lo: int, hi: int, val: int, prefix: str) -> QSpinBox:
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(val)
        sp.setPrefix(prefix)
        sp.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        sp.setFixedHeight(28)
        sp.setMinimumWidth(68)
        sp.setMaximumWidth(86)
        return sp

    def _on_toggle(self) -> None:
        if self.is_running:
            self.toggle_clicked.emit(self.meta.key, {"stop": True})
            return
        payload: dict[str, Any] = {
            "mechanism": self.meta.key,
            "concurrency": self.conc_spin.value(),
            "durationSec": self.dur_spin.value(),
        }
        if self.meta.extra_param and self.extra_spin is not None:
            payload[self.meta.extra_param] = self.extra_spin.value()
        self.toggle_clicked.emit(self.meta.key, payload)

    def _apply_running_style(self, running: bool, remaining_sec: int) -> None:
        self.is_running = running
        self.conc_spin.setEnabled(not running)
        self.dur_spin.setEnabled(not running)
        if self.extra_spin is not None:
            self.extra_spin.setEnabled(not running)

        if running:
            self.badge_lbl.setText(f"ACTIVO ({remaining_sec}s)")
            self.badge_lbl.setStyleSheet(
                f"background-color: #0e2915; color: {ACCENT_GREEN}; border: 1px solid {ACCENT_GREEN}; "
                "border-radius: 10px; padding: 2px 9px; font-size: 10px; font-weight: 700; font-family: 'Roboto Mono', monospace;"
            )
            self.setStyleSheet(
                f"QFrame#InnerCard {{ background-color: {BG_CARD}; border: 1.5px solid {ACCENT_GREEN}; border-radius: 10px; }}"
            )
            self.btn_toggle.setText("⏹ Detener")
            self.btn_toggle.setStyleSheet(
                f"background-color: #451a1a; border: 1px solid {ACCENT_RED}; color: #fca5a5; border-radius: 7px; padding: 4px 10px; font-weight: 700;"
            )
        else:
            self.badge_lbl.setText("INACTIVO")
            self.badge_lbl.setStyleSheet(
                f"background-color: #171d27; color: {TEXT_MUTED}; border: 1px solid {BORDER_COLOR}; "
                "border-radius: 10px; padding: 2px 9px; font-size: 10px; font-weight: 700; font-family: 'Roboto Mono', monospace;"
            )
            self.setStyleSheet(
                f"QFrame#InnerCard {{ background-color: {BG_CARD}; border: 1px solid {BORDER_SUBTLE}; border-radius: 10px; }}"
            )
            self.btn_toggle.setText("▶ Iniciar")
            self.btn_toggle.setStyleSheet(
                f"background-color: #1d3a68; border: 1px solid {ACCENT_BLUE}; color: #93c5fd; border-radius: 7px; padding: 4px 10px; font-weight: 700;"
            )

    def update_from_snapshot(self, snap: dict[str, Any]) -> None:
        running = snap.get("status") == "running"
        rem = int(snap.get("remainingSec", 0))
        ops = int(snap.get("completedOps", 0))
        rows = int(snap.get("rowsInserted", 0))
        lat = float(snap.get("avgLatencyMs", 0.0))
        errs = int(snap.get("errors", 0))

        self._apply_running_style(running, rem)

        if self.meta.key == "insert_flood":
            txt = f"Lotes: {ops:,}  ·  Filas: {rows:,}  ·  Lat: {lat:.1f} ms  ·  Err: {errs}"
        else:
            txt = f"Ops: {ops:,}  ·  Lat: {lat:.1f} ms  ·  Err: {errs}"
        fg = ACCENT_RED if errs > 0 else TEXT_MUTED
        self.stats_lbl.setText(txt)
        self.stats_lbl.setStyleSheet(
            f"font-size: 10.5px; font-family: 'Roboto Mono', monospace; color: {fg};"
        )


class StressControlView(QWidget):
    capture_requested = Signal(int)
    action_triggered = Signal(str)
    mechanism_toggled = Signal(str, dict)

    def __init__(self, has_htop: bool = True, htop_term: str = "kitty") -> None:
        super().__init__()
        self._has_htop = has_htop
        self._htop_term = htop_term

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setStyleSheet("background-color: transparent;")

        content = QWidget()
        content.setObjectName("ScrollContent")
        root = QVBoxLayout(content)
        root.setContentsMargins(2, 2, 4, 4)
        root.setSpacing(12)

        # 1. Barra superior: Escena activa + Captura E5
        top_bar = QHBoxLayout()
        top_bar.setSpacing(10)
        self.scene_badge = QLabel("01_baseline")
        self.scene_badge.setStyleSheet(
            f"background-color: #1d3a68; color: #93c5fd; border-radius: 6px; "
            "padding: 4px 10px; font-family: 'Roboto Mono', monospace; font-size: 11px; font-weight: 700;"
        )
        self.scene_title = QLabel("Presentación y estado en reposo")
        self.scene_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {TEXT_PRIMARY};")

        self.samples_spin = QSpinBox()
        self.samples_spin.setRange(1, 300)
        self.samples_spin.setValue(30)
        self.samples_spin.setPrefix("Muestras: ")
        self.samples_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.samples_spin.setToolTip("Cada muestra de vmstat dura 2 segundos (30 = 1 min, 60 = 2 min)")
        self.samples_spin.setFixedHeight(30)
        self.samples_spin.setFixedWidth(104)

        btn_capture = QPushButton("💾 Capturar (.txt)")
        btn_capture.setProperty("variant", "success")
        btn_capture.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_capture.setFixedHeight(30)
        btn_capture.clicked.connect(lambda: self.capture_requested.emit(self.samples_spin.value()))

        top_bar.addWidget(self.scene_badge)
        top_bar.addWidget(self.scene_title, 1)
        top_bar.addWidget(self.samples_spin)
        top_bar.addWidget(btn_capture)
        root.addLayout(top_bar)

        # 2. Fila de acciones contextuales de la escena
        self.actions_container = QWidget()
        self.actions_container.setObjectName("ScrollContent")
        self.actions_layout = QHBoxLayout(self.actions_container)
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(8)
        root.addWidget(self.actions_container)

        # 3. Franja de 4 KPIs en vivo de PostgreSQL y StressLab
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        self.kpi_conn = KpiCardWidget("Conexiones PG", "—", "idle: —")
        self.kpi_locks = KpiCardWidget("Lock Waits PG", "0", "pg_locks NOT granted: 0")
        self.kpi_orders = KpiCardWidget("Órdenes BD", "—", "stress_orders")
        self.kpi_lat = KpiCardWidget("Latencia Global", "0.0 ms", "promedio ponderado")
        for card in (self.kpi_conn, self.kpi_locks, self.kpi_orders, self.kpi_lat):
            kpi_row.addWidget(card, 1)
        root.addLayout(kpi_row)

        # 4. Grilla 2x2 con las 4 tarjetas nativas de mecanismos
        grid = QGridLayout()
        grid.setSpacing(10)
        self.mech_cards: dict[str, MechanismCardWidget] = {}
        for idx, meta in enumerate(MECHANISMS):
            card = MechanismCardWidget(meta)
            card.toggle_clicked.connect(self.mechanism_toggled.emit)
            self.mech_cards[meta.key] = card
            grid.addWidget(card, idx // 2, idx % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)
        root.addStretch(1)

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def apply_scene(self, scene: SceneSpec) -> None:
        self.scene_badge.setText(scene.code)
        self.scene_title.setText(scene.title)
        self.samples_spin.setValue(scene.default_samples)

        while self.actions_layout.count():
            item = self.actions_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        button_defs: dict[str, tuple[str, str | None]] = {
            "tab_jupyter": ("🧪 Ir a JupyterLab (:8888)", "primary"),
            "tab_portal": ("🏛 Portal (:8080)", None),
            "tab_monitor": ("📊 Monitor (:8000)", None),
            "tab_pgadmin": ("🗄 pgAdmin (:5050)", None),
            "pg_diag": ("🔍 pg_diagnostics.sql", "primary"),
            "stop_web": ("⏹ Detener Todo", "danger"),
            "cleanup_db": ("🧹 Limpiar BD", None),
            "limit_jupyter": ("⚙ Limitar Jupyter (1.5 CPU / 6G)", "warning"),
            "restore_jupyter": ("♻ Restaurar Jupyter", None),
            "htop": (f"🖥 htop ({self._htop_term})", None),
        }

        for act in scene.actions:
            if act == "htop" and not self._has_htop:
                continue
            if act not in button_defs:
                continue
            label, variant = button_defs[act]
            btn = QPushButton(label)
            if variant:
                btn.setProperty("variant", variant)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, a=act: self.action_triggered.emit(a))
            self.actions_layout.addWidget(btn)

        self.actions_layout.addStretch(1)

    def update_stress_metrics(self, data: dict[str, Any]) -> None:
        pg = data.get("postgres", {})
        act_c = pg.get("activeConnections", 0)
        tot_c = pg.get("totalConnections", 0)
        idle_c = pg.get("idleConnections", 0)
        locks = int(pg.get("lockWaits", 0))
        ungranted = int(pg.get("ungrantedLocks", 0))
        orders = int(pg.get("stressOrdersCount", 0))
        glob_lat = float(data.get("globalAvgLatencyMs", 0.0))

        self.kpi_conn.set_values(f"{act_c} / {tot_c}", f"idle: {idle_c}")
        self.kpi_locks.set_values(
            str(locks),
            f"pg_locks NOT granted: {ungranted}",
            alert=(locks > 0 or ungranted > 0),
        )
        self.kpi_orders.set_values(f"{orders:,}", "tabla stress_orders")
        self.kpi_lat.set_values(f"{glob_lat:.1f} ms", "promedio ponderado")

        for m_snap in data.get("mechanisms", []):
            key = m_snap.get("mechanism")
            if key in self.mech_cards:
                self.mech_cards[key].update_from_snapshot(m_snap)
