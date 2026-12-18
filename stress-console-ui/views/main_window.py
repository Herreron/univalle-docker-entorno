"""
Ventana principal QMainWindow (MVC).
Integra en una sola ventana: Stepper de escenas, Control nativo StressLab,
JupyterLab (:8888) embebido, Servicios Web embebidos, Terminal y Monitor en vivo,
usando QSplitters arrastrables para adaptarse a cualquier resolución en Hyprland/Fedora.
"""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QMainWindow,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from models.config_model import AppConfig
from views.header_view import HeaderView
from views.monitor_sidebar_view import MonitorSidebarView
from views.scenes_sidebar_view import ScenesSidebarView
from views.stress_control_view import StressControlView
from views.terminal_view import TerminalView
from views.theme import APP_STYLESHEET
from views.web_service_view import EmbeddedWebTab


class MainWindow(QMainWindow):
    closing = Signal()

    def __init__(self, config: AppConfig, has_htop: bool, htop_term: str) -> None:
        super().__init__()
        self.config = config
        self.setWindowTitle("Univalle StressLab — Consola Centralizada (Qt6 MVC)")
        # En Linux usa Dialog con controles completos para abrir flotante en Hyprland sin mosaico;
        # en Windows usa ventana estándar con icono nativo en barra de tareas.
        if sys.platform.startswith("linux"):
            self.setWindowFlags(
                Qt.WindowType.Dialog
                | Qt.WindowType.WindowTitleHint
                | Qt.WindowType.WindowSystemMenuHint
                | Qt.WindowType.WindowMinimizeButtonHint
                | Qt.WindowType.WindowMaximizeButtonHint
                | Qt.WindowType.WindowCloseButtonHint
            )
        self.resize(1400, 840)
        self.setMinimumSize(1060, 620)
        self.setStyleSheet(APP_STYLESHEET)

        central = QWidget()
        central.setObjectName("CentralRoot")
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(10)

        # 1. Encabezado institucional
        self.header = HeaderView()
        root.addWidget(self.header)

        # 2. Sub-vistas principales
        self.scenes_sidebar = ScenesSidebarView()
        self.stress_tab = StressControlView(has_htop=has_htop, htop_term=htop_term)

        self.jupyter_tab = EmbeddedWebTab(
            default_url=config.jupyter_url,
            presets=[("📓 JupyterLab (/lab)", config.jupyter_url)],
            eager_load=False,
        )

        self.services_tab = EmbeddedWebTab(
            default_url=config.nginx_url,
            presets=[
                (f"🏛 Portal :{config.nginx_port}", config.nginx_url),
                (f"⚡ StressLab :{config.stress_port}", config.stress_url),
                (f"📊 Monitor :{config.monitor_port}", config.monitor_url),
                (f"🗄 pgAdmin :{config.pgadmin_port}", config.pgadmin_url),
                (f"🔗 Node API :{config.node_port}", f"http://localhost:{config.node_port}"),
            ],
            eager_load=False,
        )

        self.tabs = QTabWidget()
        self.tabs.addTab(self.stress_tab, "⚡ Control StressLab")
        self.tabs.addTab(self.jupyter_tab, f"🧪 JupyterLab IA (:{config.jupyter_port})")
        self.tabs.addTab(self.services_tab, "🌐 Servicios Localhost")
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self.terminal = TerminalView()
        self.monitor_sidebar = MonitorSidebarView()

        # 3. QSplitter vertical central (Pestañas arriba / Terminal abajo, 100% redimensionable)
        self.center_splitter = QSplitter(Qt.Orientation.Vertical)
        self.center_splitter.setChildrenCollapsible(False)
        self.center_splitter.addWidget(self.tabs)
        self.center_splitter.addWidget(self.terminal)
        self.center_splitter.setStretchFactor(0, 56)
        self.center_splitter.setStretchFactor(1, 44)
        self.center_splitter.setSizes([450, 340])

        # 4. QSplitter horizontal principal (Stepper | Centro | Monitor en vivo)
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.addWidget(self.scenes_sidebar)
        self.main_splitter.addWidget(self.center_splitter)
        self.main_splitter.addWidget(self.monitor_sidebar)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setStretchFactor(2, 0)
        self.main_splitter.setSizes([245, 900, 330])

        root.addWidget(self.main_splitter, 1)
        self.setCentralWidget(central)

    def _on_tab_changed(self, idx: int) -> None:
        widget = self.tabs.widget(idx)
        if isinstance(widget, EmbeddedWebTab):
            widget.ensure_loaded()

    def open_jupyter_in_tab(self) -> None:
        self.tabs.setCurrentWidget(self.jupyter_tab)
        self.jupyter_tab.ensure_loaded()

    def open_service_in_tab(self, url: str) -> None:
        self.tabs.setCurrentWidget(self.services_tab)
        self.services_tab.navigate_to(url)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.closing.emit()
        super().closeEvent(event)
