#!/usr/bin/env python3
"""
Lanzador multiplataforma de Univalle StressLab — Consola de Control (Qt6 MVC).
Compatible con Fedora Linux, Linux Mint / Ubuntu / Debian y Windows.

Al ejecutarse:
  1. Verifica versión de Python y dependencias del sistema según el SO/distro.
  2. Detecta si falta el entorno virtual (.venv) o librerías (PySide6, psutil)
     y las instala automáticamente con instrucciones claras si falta algún paquete del SO.
  3. Lanza la consola centralizada Qt6 sin requerir comandos manuales.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"
IS_LINUX = sys.platform.startswith("linux")

REPO_ROOT = Path(__file__).resolve().parent
UI_DIR = REPO_ROOT / "services" / "stress-console-ui"
VENV_DIR = UI_DIR / ".venv"
VENV_PYTHON = (
    VENV_DIR / "Scripts" / "python.exe" if IS_WINDOWS else VENV_DIR / "bin" / "python"
)
VENV_PIP = VENV_DIR / "Scripts" / "pip.exe" if IS_WINDOWS else VENV_DIR / "bin" / "pip"
REQ_FILE = UI_DIR / "requirements.txt"
MAIN_SCRIPT = UI_DIR / "main.py"


def detect_linux_distro() -> str:
    """Identifica familia de distro Linux ('debian', 'fedora', 'arch', 'other')."""
    os_release = Path("/etc/os-release")
    if not os_release.is_file():
        return "other"
    content = os_release.read_text(encoding="utf-8", errors="ignore").lower()
    if any(k in content for k in ("ubuntu", "debian", "linuxmint", "mint", "pop")):
        return "debian"
    if any(k in content for k in ("fedora", "rhel", "centos", "rocky")):
        return "fedora"
    if any(k in content for k in ("arch", "manjaro", "endeavouros")):
        return "arch"
    return "other"


def print_preflight_checks() -> None:
    """Revisa dependencias útiles del SO y muestra avisos amigables sin bloquear."""
    if sys.version_info < (3, 10):
        print(
            f"[ERROR] Se requiere Python 3.10 o superior (detectado: {platform.python_version()})."
        )
        sys.exit(1)

    # Aviso si .env aún no ha sido creado a partir de .env.example
    env_file = REPO_ROOT / ".env"
    env_example = REPO_ROOT / ".env.example"
    if not env_file.is_file() and env_example.is_file():
        print("[AVISO] No se encontró el archivo .env en la raíz del proyecto.")
        if IS_WINDOWS:
            print("        Crea uno ejecutando:  copy .env.example .env")
        else:
            print("        Crea uno ejecutando:  cp .env.example .env && chmod 600 .env")

    # Verifica Docker CLI
    if not shutil.which("docker"):
        print("[AVISO] No se detectó 'docker' en el PATH.")
        if IS_WINDOWS:
            print("        Instala Docker Desktop para Windows (con WSL2 habilitado).")
        else:
            distro = detect_linux_distro()
            if distro == "debian":
                print("        En Linux Mint / Ubuntu instala Docker Engine: https://docs.docker.com/engine/install/ubuntu/")
            elif distro == "fedora":
                print("        En Fedora instala Docker Engine: https://docs.docker.com/engine/install/fedora/")

    # Verifica herramientas de monitoreo Linux (htop, vmstat, iostat)
    if IS_LINUX:
        missing_tools = [t for t in ("htop", "vmstat", "iostat") if not shutil.which(t)]
        if missing_tools:
            distro = detect_linux_distro()
            print(f"[AVISO] Herramientas de monitoreo Linux faltantes: {', '.join(missing_tools)}")
            if distro == "debian":
                print("        Instálalas en Linux Mint / Ubuntu con:")
                print("        sudo apt update && sudo apt install -y htop sysstat procps libxcb-cursor0")
            elif distro == "fedora":
                print("        Instálalas en Fedora con:")
                print("        sudo dnf install -y htop sysstat procps-ng")
            elif distro == "arch":
                print("        Instálalas en Arch con:")
                print("        sudo pacman -S htop sysstat procps-ng")


def venv_has_dependencies(python_exe: Path) -> bool:
    """Comprueba si PySide6 (con QtWebEngine) y psutil están instalados en el .venv."""
    if not python_exe.is_file():
        return False
    res = subprocess.run(
        [
            str(python_exe),
            "-c",
            "import PySide6.QtWidgets, PySide6.QtWebEngineWidgets, psutil",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return res.returncode == 0


def ensure_virtualenv() -> Path:
    """Crea services/stress-console-ui/.venv e instala dependencias si falta alguna librería."""
    if not VENV_PYTHON.is_file():
        print(f"[Univalle StressLab] Creando entorno virtual en {VENV_DIR} ...")
        try:
            subprocess.check_call([sys.executable, "-m", "venv", str(VENV_DIR)])
        except subprocess.CalledProcessError:
            print("\n[ERROR] No se pudo crear el entorno virtual (.venv).")
            if IS_LINUX and detect_linux_distro() == "debian":
                print("        En Linux Mint / Ubuntu ejecuta primero:")
                print("        sudo apt update && sudo apt install -y python3-venv python3-pip libxcb-cursor0")
            sys.exit(1)

    if not venv_has_dependencies(VENV_PYTHON):
        print("[Univalle StressLab] Instalando dependencias faltantes (PySide6 + psutil)...")
        try:
            subprocess.check_call([str(VENV_PIP), "install", "--upgrade", "pip"])
            subprocess.check_call([str(VENV_PIP), "install", "-r", str(REQ_FILE)])
        except subprocess.CalledProcessError:
            print("\n[ERROR] Falló la instalación de dependencias en .venv.")
            print(f"        Verifica tu conexión a internet o ejecuta manualmente: {VENV_PIP} install -r {REQ_FILE}")
            sys.exit(1)

    return VENV_PYTHON


def main() -> int:
    print_preflight_checks()

    # Solo en Linux definimos preferencia XCB/Wayland (en Windows/macOS Qt usa su driver nativo)
    if IS_LINUX:
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb;wayland")

    venv_py = ensure_virtualenv()
    current_py = Path(sys.executable).resolve()

    if current_py != venv_py.resolve():
        if IS_WINDOWS:
            return subprocess.call([str(venv_py), str(MAIN_SCRIPT), *sys.argv[1:]])
        os.execv(str(venv_py), [str(venv_py), str(MAIN_SCRIPT), *sys.argv[1:]])

    if str(UI_DIR) not in sys.path:
        sys.path.insert(0, str(UI_DIR))

    import runpy

    runpy.run_path(str(MAIN_SCRIPT), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
