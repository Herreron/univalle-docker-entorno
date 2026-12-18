#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Uso: $0 <escenario> [duracion_muestras_vmstat]" >&2
  echo "Ejemplo: $0 01_baseline 30" >&2
  exit 1
fi

ESCENARIO="$1"
MUESTRAS_VMSTAT="${2:-30}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT_DIR="${REPO_ROOT}/docs/evidencias/${ESCENARIO}"
SQL_FILE="${REPO_ROOT}/scripts/pg_diagnostics.sql"

mkdir -p "$OUT_DIR"

# Detecta si el usuario puede invocar docker directamente o requiere sg docker
USE_SG_DOCKER=0
if ! docker info >/dev/null 2>&1; then
  if sg docker -c "docker info" >/dev/null 2>&1; then
    USE_SG_DOCKER=1
  else
    echo "Error: no hay permisos para acceder al daemon de Docker." >&2
    exit 1
  fi
fi

run_docker() {
  if [[ "$USE_SG_DOCKER" -eq 0 ]]; then
    docker "$@"
  else
    local cmd="docker"
    local arg
    for arg in "$@"; do
      cmd+=" $(printf '%q' "$arg")"
    done
    sg docker -c "$cmd"
  fi
}

# Cargar variables de PostgreSQL desde .env si existe
PG_DB="entorno_univalle"
PG_USER="admin_univalle"
if [[ -f "${REPO_ROOT}/.env" ]]; then
  ENV_DB="$(grep -E '^POSTGRES_DB=' "${REPO_ROOT}/.env" | cut -d= -f2- | tr -d '\r' || true)"
  ENV_USER="$(grep -E '^POSTGRES_USER=' "${REPO_ROOT}/.env" | cut -d= -f2- | tr -d '\r' || true)"
  [[ -n "$ENV_DB" ]] && PG_DB="$ENV_DB"
  [[ -n "$ENV_USER" ]] && PG_USER="$ENV_USER"
fi

echo "=== Iniciando captura de escenario: ${ESCENARIO} ==="
echo "Salida en: ${OUT_DIR}"
echo "Muestras vmstat (cada 2s): ${MUESTRAS_VMSTAT}"

# 1. Resumen del sistema
{
  echo "=== FECHA Y HORA ==="
  date '+%Y-%m-%d %H:%M:%S %Z'
  echo ""
  echo "=== NPROC ==="
  nproc
  echo ""
  echo "=== UPTIME ==="
  uptime
  echo ""
  echo "=== FREE -H ==="
  free -h
  echo ""
  echo "=== DF -H / ==="
  df -h /
} > "${OUT_DIR}/resumen_sistema.txt" 2>&1

# 2. Capturas en paralelo: vmstat, iostat y docker stats (5 muestras cada 5s)
vmstat -t 2 "$MUESTRAS_VMSTAT" > "${OUT_DIR}/vmstat.txt" 2>&1 &
PID_VMSTAT=$!

iostat -xz 2 10 > "${OUT_DIR}/iostat.txt" 2>&1 &
PID_IOSTAT=$!

{
  : > "${OUT_DIR}/docker_stats.txt"
  for i in 1 2 3 4 5; do
    {
      echo "=== Muestra ${i}/5 — $(date '+%Y-%m-%d %H:%M:%S %Z') ==="
      run_docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}\t{{.BlockIO}}'
      echo ""
    } >> "${OUT_DIR}/docker_stats.txt" 2>&1
    if [[ "$i" -lt 5 ]]; then
      sleep 5
    fi
  done
} &
PID_DOCKER_STATS=$!

# 3. Diagnóstico SQL de PostgreSQL
{
  echo "=== Diagnóstico PostgreSQL — $(date '+%Y-%m-%d %H:%M:%S %Z') ==="
  run_docker exec -i univalle_postgres psql -U "$PG_USER" -d "$PG_DB" < "$SQL_FILE"
} > "${OUT_DIR}/pg_diagnostico.txt" 2>&1

wait "$PID_VMSTAT" "$PID_IOSTAT" "$PID_DOCKER_STATS"

echo "=== Captura completada: ${ESCENARIO} ==="
ls -lh "${OUT_DIR}"/*.txt
