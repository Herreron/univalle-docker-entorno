#!/usr/bin/env python3
"""
Lanzador directo de Univalle StressLab — Consola de Control (Qt6 MVC).
Ubicado en la raíz del proyecto junto a README.md para que cualquier integrante
pueda abrirlo y ejecutarlo directamente (Botón ▶ en VS Code o `python3 iniciar_consola.py`)
sin tener que buscar scripts .sh ni activar manualmente entornos virtuales.
"""

from __future__ import annotations

import os
import runpy
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
UI_DIR = REPO_ROOT / "stress-console-ui"
VENV_DIR = UI_DIR / ".venv"
VENV_PYTHON = VENV_DIR / "bin" / "python"
REQ_FILE = UI_DIR / "requirements.txt"
MAIN_SCRIPT = UI_DIR / "main.py"


def ensure_virtualenv() -> Path:
    """Crea stress-console-ui/.venv e instala PySide6 + psutil si todavía no existe."""
    if not VENV_PYTHON.is_file():
        print(f"[Univalle StressLab] Creando entorno virtual en {VENV_DIR} ...")
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])
        print("[Univalle StressLab] Instalando dependencias (PySide6 y psutil)...")
        subprocess.check_call([str(VENV_DIR / "bin" / "pip"), "install", "-r", str(REQ_FILE)])
    return VENV_PYTHON


def main() -> int:
    # Mantiene compatibilidad estable con Hyprland/Wayland y QtWebEngine
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb;wayland")

    venv_py = ensure_virtualenv()
    current_py = Path(sys.executable).resolve()

    # Si el IDE o el usuario ejecutó con el Python del sistema, relanza con el Python del .venv
    if current_py != venv_py.resolve():
        os.execv(str(venv_py), [str(venv_py), str(MAIN_SCRIPT), *sys.argv[1:]])

    if str(UI_DIR) not in sys.path:
        sys.path.insert(0, str(UI_DIR))

    runpy.run_path(str(MAIN_SCRIPT), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
