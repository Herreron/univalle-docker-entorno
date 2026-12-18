#!/usr/bin/env python3
"""
Punto de entrada principal de Univalle StressLab — Consola de Control (Qt6 MVC).
"""

from __future__ import annotations

import sys
from pathlib import Path

# Asegura que el directorio raíz de stress-console-ui esté en sys.path
UI_ROOT = Path(__file__).resolve().parent
if str(UI_ROOT) not in sys.path:
    sys.path.insert(0, str(UI_ROOT))

from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtWidgets import QApplication


def run_app() -> int:
    # Requerido por QtWebEngine antes de instanciar QApplication
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)

    app = QApplication(sys.argv)
    app.setApplicationName("Univalle StressLab — Consola de Control")
    app.setOrganizationName("Universidad del Valle — Sede Tuluá")

    # Importa el controlador después de configurar AA_ShareOpenGLContexts
    from controllers.app_controller import AppController

    controller = AppController()
    controller.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(run_app())
