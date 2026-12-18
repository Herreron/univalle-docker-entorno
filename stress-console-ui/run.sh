#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="${SCRIPT_DIR}/.venv/bin/python"

if [[ ! -x "$VENV_PYTHON" ]]; then
  echo "Creando entorno virtual e instalando dependencias Qt6 en ${SCRIPT_DIR}/.venv ..."
  python3 -m venv "${SCRIPT_DIR}/.venv"
  "${SCRIPT_DIR}/.venv/bin/pip" install -r "${SCRIPT_DIR}/requirements.txt"
fi

# En Wayland/Hyprland, XCB (XWayland) ofrece la mayor estabilidad para Chromium/QtWebEngine embebido,
# con fallback automático a Wayland nativo si XWayland no estuviera disponible.
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-xcb;wayland}"

exec "$VENV_PYTHON" "${SCRIPT_DIR}/main.py" "$@"
