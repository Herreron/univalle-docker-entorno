"""
Vista del panel lateral derecho (MVC): Monitor en vivo del SO y contenedores Docker.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from models.docker_model import ContainerStat
from models.system_model import HostMetricsSnapshot
from views.theme import (
    ACCENT_AMBER,
    ACCENT_BLUE,
    ACCENT_GREEN,
    ACCENT_RED,
    TEXT_MUTED,
    TEXT_PRIMARY,
    metric_hex_color,
)


class MetricBarWidget(QVBoxLayout):
    def __init__(self, label: str) -> None:
        super().__init__()
        self.setSpacing(3)
        head = QHBoxLayout()
        self.name_lbl = QLabel(label)
        self.name_lbl.setStyleSheet(f"font-size: 11px; color: {TEXT_MUTED};")
        self.val_lbl = QLabel("0.0%")
        self.val_lbl.setStyleSheet(
            "font-size: 11.5px; font-weight: 700; font-family: 'Roboto Mono', monospace;"
        )
        head.addWidget(self.name_lbl)
        head.addStretch(1)
        head.addWidget(self.val_lbl)

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(7)

        self.addLayout(head)
        self.addWidget(self.bar)

    def update_bar(self, ratio_0_to_100: float, text: str) -> None:
        clamped = max(0.0, min(100.0, ratio_0_to_100))
        self.val_lbl.setText(text)
        self.bar.setValue(int(clamped * 10))
        color = metric_hex_color(clamped)
        self.bar.setStyleSheet(
            f"""
            QProgressBar {{
                background-color: #0b0f14;
                border: 1px solid #22272e;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 2px;
            }}
            """
        )


class MonitorSidebarView(QFrame):
    pid_clicked = Signal(int, str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("SurfacePanel")
        self.setMinimumWidth(295)
        self.setMaximumWidth(400)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Cabecera del monitor
        head = QHBoxLayout()
        title = QLabel("💚 Monitor en Vivo (1.5s)")
        title.setStyleSheet("font-size: 13px; font-weight: 700;")
        self.clock_lbl = QLabel("--:--:--")
        self.clock_lbl.setStyleSheet(
            f"font-size: 11px; font-family: 'Roboto Mono', monospace; color: {ACCENT_GREEN};"
        )
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.clock_lbl)
        root.addLayout(head)

        # Bloque de barras de progreso
        bars_card = QFrame()
        bars_card.setObjectName("InnerCard")
        b_layout = QVBoxLayout(bars_card)
        b_layout.setContentsMargins(9, 8, 9, 8)
        b_layout.setSpacing(7)

        self.cpu_bar = MetricBarWidget("CPU Total")
        self.ram_bar = MetricBarWidget("Memoria RAM")
        self.swap_bar = MetricBarWidget("Swap")
        self.load_bar = MetricBarWidget("Load Avg")

        b_layout.addLayout(self.cpu_bar)
        b_layout.addLayout(self.ram_bar)
        b_layout.addLayout(self.swap_bar)
        b_layout.addLayout(self.load_bar)
        root.addWidget(bars_card)

        # Tabla compacta de contenedores Docker
        docker_card = QFrame()
        docker_card.setObjectName("InnerCard")
        d_layout = QVBoxLayout(docker_card)
        d_layout.setContentsMargins(8, 7, 8, 7)
        d_layout.setSpacing(4)

        d_title = QLabel("Contenedores Docker (2.0s)")
        d_title.setStyleSheet(f"font-size: 11.5px; font-weight: 700; color: {ACCENT_BLUE};")
        self.docker_table = self._make_table(["Contenedor", "CPU%", "RAM"])
        d_layout.addWidget(d_title)
        d_layout.addWidget(self.docker_table)
        root.addWidget(docker_card, 1)

        # Tabla compacta de Top 6 procesos del SO
        proc_card = QFrame()
        proc_card.setObjectName("InnerCard")
        p_layout = QVBoxLayout(proc_card)
        p_layout.setContentsMargins(8, 7, 8, 7)
        p_layout.setSpacing(4)

        p_head = QHBoxLayout()
        p_title = QLabel("Top 6 Procesos del SO")
        p_title.setStyleSheet(f"font-size: 11.5px; font-weight: 700; color: {ACCENT_BLUE};")
        p_hint = QLabel("(clic copia PID)")
        p_hint.setStyleSheet(f"font-size: 10px; color: {TEXT_MUTED};")
        p_head.addWidget(p_title)
        p_head.addStretch(1)
        p_head.addWidget(p_hint)

        self.proc_table = self._make_table(["PID", "Proceso", "CPU%", "RAM%"])
        self.proc_table.cellClicked.connect(self._on_proc_cell_clicked)
        p_layout.addLayout(p_head)
        p_layout.addWidget(self.proc_table)
        root.addWidget(proc_card, 1)

    @staticmethod
    def _make_table(headers: list[str]) -> QTableWidget:
        tbl = QTableWidget(0, len(headers))
        tbl.setHorizontalHeaderLabels(headers)
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tbl.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tbl.setShowGrid(False)
        tbl.verticalHeader().setDefaultSectionSize(21)
        hdr = tbl.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        if len(headers) == 3:
            hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        else:
            hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        return tbl

    def _on_proc_cell_clicked(self, row: int, _col: int) -> None:
        pid_item = self.proc_table.item(row, 0)
        name_item = self.proc_table.item(row, 1)
        if pid_item and name_item:
            try:
                self.pid_clicked.emit(int(pid_item.text()), name_item.text())
            except ValueError:
                pass

    def update_host_metrics(self, snap: HostMetricsSnapshot) -> None:
        self.clock_lbl.setText(snap.timestamp_str)
        self.cpu_bar.update_bar(snap.cpu_pct, f"{snap.cpu_pct:.1f}%")
        self.ram_bar.update_bar(
            snap.ram_pct,
            f"{snap.ram_pct:.1f}% ({snap.ram_used_gb:.1f}/{snap.ram_total_gb:.1f}G)",
        )
        self.swap_bar.update_bar(
            snap.swap_pct,
            f"{snap.swap_pct:.1f}% ({snap.swap_used_gb:.1f}/{snap.swap_total_gb:.1f}G)",
        )
        load_pct = (snap.load_1m / max(1, snap.cpu_cores)) * 100.0
        self.load_bar.name_lbl.setText(f"Load Avg ({snap.cpu_cores} cores)")
        self.load_bar.update_bar(
            load_pct,
            f"{snap.load_1m:.2f} · {snap.load_5m:.2f} · {snap.load_15m:.2f}",
        )

        self.proc_table.setRowCount(len(snap.top_processes))
        for r, proc in enumerate(snap.top_processes):
            fg = QColor(ACCENT_RED if proc.cpu_pct >= 90 else (ACCENT_AMBER if proc.cpu_pct >= 45 else TEXT_PRIMARY))
            vals = [
                (str(proc.pid), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                (proc.name, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                (f"{proc.cpu_pct:.1f}%", Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                (f"{proc.mem_pct:.1f}%", Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            ]
            for c, (txt, align) in enumerate(vals):
                item = QTableWidgetItem(txt)
                item.setTextAlignment(align)
                if c >= 2:
                    item.setForeground(fg)
                self.proc_table.setItem(r, c, item)

    def update_docker_stats(self, rows: list[ContainerStat]) -> None:
        self.docker_table.setRowCount(len(rows))
        for r, st in enumerate(rows):
            fg = QColor(ACCENT_RED if st.cpu_pct >= 80 else (ACCENT_AMBER if st.cpu_pct >= 35 else TEXT_PRIMARY))
            cells = [
                (st.short_name, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                (st.cpu_str, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                (st.mem_used, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            ]
            for c, (txt, align) in enumerate(cells):
                item = QTableWidgetItem(txt)
                item.setTextAlignment(align)
                if c >= 1:
                    item.setForeground(fg)
                self.docker_table.setItem(r, c, item)
