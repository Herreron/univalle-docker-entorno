# Universidad del Valle — Sede Tuluá

## Ingeniería de Sistemas · Sistemas Operativos

### Entorno Contenerizado y Mini-Proyecto: *Servidor de Aplicaciones Bajo Estrés*

Repositorio del entorno de desarrollo en contenedores Docker y del mini-proyecto **Servidor de Aplicaciones Bajo Estrés** (**Univalle StressLab**), desplegado nativamente sobre **Fedora Linux** con **Docker Engine** y **Docker Compose v2**.

Integra **7 contenedores aislados** sobre una red interna (`lab_net`), una aplicación web generadora de carga controlada en **Next.js 14 + TypeScript + `pg`** (`stress-app`), un notebook de entrenamiento intensivo en **PyTorch CPU** (`jupyter/notebooks/training_ai_model.ipynb`), scripts automatizados de monitoreo del sistema operativo (`scripts/`) y una consola centralizada de escritorio en **Python + PySide6 (Qt6 + QtWebEngine) con arquitectura MVC** (`iniciar_consola.py` / `stress-console-ui/`).

---

## Arquitectura del entorno (7 servicios)

```text
                        Anfitrión (Fedora Linux + Consola Qt6 MVC)
      ┌───────────┬───────────┬───────────┬───────────┬───────────┬───────────┐
      │ :8080     │ :3000     │ :3001     │ :5050     │ :8888     │ :8000     │
      ▼           ▼           ▼           ▼           ▼           ▼           │
 ┌─────────┐ ┌─────────┐ ┌───────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐    │
 │  Nginx  │ │Node API │ │StressLab  │ │pgAdmin 4│ │Jupyter  │ │ Monitor │    │
 │ (portal)│ │(Express)│ │(Next.js14)│ │         │ │(PyTorch)│ │ (Flask) │    │
 └────┬────┘ └────┬────┘ └─────┬─────┘ └────┬────┘ └────┬────┘ └────┬────┘    │
      └───────────┴────────────┴────────────┴───────────┴───────────┘         │
                               Red interna: lab_net                           │
                                        │                                     │
                               ┌────────▼─────────┐                           │
                               │   PostgreSQL 16  │◄─── puerto host :5433 ────┘
                               │ univalle_postgres│
                               │  volumen pgdata  │
                               └──────────────────┘
```

### Tabla de servicios

| Servicio | Contenedor | Imagen / Build | Puerto host | Puerto interno | Rol |
|---|---|---|---|---|---|
| **StressLab (E1)** | `univalle_stress_app` | build `./stress-app` (Next.js 14 standalone) | **3001** | 3000 | Generador de carga controlada (HTTP, Query, Insert, Lock) |
| **PostgreSQL 16** | `univalle_postgres` | `postgres:16-alpine` | **5433** | 5432 | Base de datos relacional (`integrantes` + tablas `stress_*`) |
| **JupyterLab IA** | `univalle_jupyter` | build `./jupyter` (`python:3.12-slim` + PyTorch CPU) | **8888** | 8888 | Entrenamiento de modelo neuronal (`training_ai_model.ipynb`) |
| **pgAdmin 4** | `univalle_pgadmin` | `dpage/pgadmin4:latest` | **5050** | 80 | Administración gráfica y consultas `pg_stat_activity` / `pg_locks` |
| **Monitor del SO** | `univalle_monitor` | build `./monitor` (Flask + `psutil`) | **8000** | 8000 | Dashboard web de recursos del SO |
| **Nginx** | `univalle_nginx` | build `./nginx` (`nginx:alpine`) | **8080** | 80 | Portal web de presentación e integrantes |
| **Node.js API** | `univalle_node_api` | build `./node-api` (`node:20-alpine`) | **3000** | 3000 | API JSON base conectada a PostgreSQL |

> **Nota técnica:** PostgreSQL se publica en el puerto host **5433** (`5433:5432`) para evitar conflicto con un PostgreSQL local en `5432`. Dentro de `lab_net`, los contenedores se comunican hacia `postgres:5432`.

---

## Aplicación Web de Estrés — Univalle StressLab (`stress-app/`)

Construida con **Next.js 14 (App Router)**, **TypeScript**, driver nativo **`pg`** (pool singleton en `globalThis` con `max: 60` conexiones) y empaquetada con Dockerfile multi-stage (`output: 'standalone'`, usuario no-root `nextjs`).

### Tablas aisladas y dataset semilla (`stress-app/src/lib/db.ts`)
Al iniciar, `ensureStressSchema()` crea de forma idempotente (sin alterar `integrantes`) las tablas `stress_products`, `stress_orders`, `stress_order_items` y `stress_inventory_locks`, sembrando automáticamente **500 productos**, **2,000 órdenes base**, **6,000 ítems** y **5 recursos de bloqueo**.

### Mecanismos de carga controlada (`stress-app/src/lib/stressManager.ts`)

| Mecanismo | Qué ejecuta | Recurso saturado | Qué observar en `htop` / PostgreSQL |
|---|---|---|---|
| **HTTP Flood** | Loops concurrentes con `fetch` hacia `GET /api/stress/http-target` (1,500 hashes SHA-256 + ordenamiento/serialización JSON + `SELECT count(*)`) | Event Loop de Node.js, CPU de `node` y loopback | CPU% del proceso `node server.js`, aumento de latencia HTTP |
| **Query Flood** | Consultas analíticas con `JOIN` entre 3 tablas, `GROUP BY`, `SUM`, `AVG`, `ORDER BY` y `CROSS JOIN generate_series(1, 12)` | CPU de los workers de PostgreSQL | Procesos `postgres` en lo más alto de `htop`, `state = 'active'` en `pg_stat_activity` |
| **Insert Flood** | Inserciones masivas por lotes (`batchSize` filas por transacción `BEGIN/COMMIT` usando `UNNEST`) en `stress_orders` | Write-Ahead Log (WAL) e I/O de disco | `iostat -xz`, crecimiento de `stress_orders` y escritura en disco en `docker stats` |
| **Lock Contention** | Transacciones concurrentes sobre `stress_inventory_locks (id = 1)` con `SELECT ... FOR UPDATE`, `pg_sleep(...)` y `UPDATE` | Cola de bloqueos exclusivos de fila en PostgreSQL | Filas con `granted = f` en `pg_locks` y `wait_event_type = 'Lock'` en `pg_stat_activity` |

### Endpoints REST (`stress-app/src/app/api/`)
- `GET /api/health` — Estado del servicio, conectividad PostgreSQL y conteo de tablas.
- `GET /api/metrics` — Delta real de `CPU%` (`os.cpus()`), `RAM%` + RSS de Node.js, estadísticas de `pg_stat_activity` / `pg_locks` y estado de los 4 mecanismos.
- `POST /api/stress/start` — Inicia individualmente un mecanismo (`{ mechanism, concurrency, durationSec, batchSize, lockHoldMs }`).
- `POST /api/stress/stop` — Detiene un mecanismo o `"all"` (cancelando sesiones bloqueadas con `pg_cancel_backend`).
- `POST /api/stress/cleanup` — Elimina las órdenes masivas generadas por `insert_flood` preservando las `2,000` órdenes base.

---

## Entrenamiento de Modelo IA (`jupyter/`)

- **`jupyter/Dockerfile`** preinstala `torch`, `torchvision` y `torchaudio` versión CPU (`--index-url https://download.pytorch.org/whl/cpu`) junto con `psutil`, `matplotlib` y `numpy`, ejecutando JupyterLab como usuario no-root `jupyter` (UID `1000`).
- **`jupyter/notebooks/training_ai_model.ipynb`** entrena una red convolucional pesada (~262M parámetros) sobre imágenes sintéticas con `IMG_SIZE = 2500` y `BATCH_SIZE = 1` (ajustado para equipos con 16 GB de RAM).

---

## Consola de Control Centralizada (`iniciar_consola.py` / `stress-console-ui/`)

Aplicación de escritorio en **Python + PySide6 (Qt6 + QtWebEngine)** estructurada en **MVC** (`models/`, `views/`, `controllers/`) para dirigir las 6 escenas del mini-proyecto desde una sola ventana flotante:
- **Pestaña 1:** Control nativo de los 4 mecanismos de StressLab + KPIs de PostgreSQL + captura E5.
- **Pestaña 2:** **JupyterLab IA (`:8888`)** embebido y autenticado automáticamente con `JUPYTER_TOKEN` desde `.env`.
- **Pestaña 3:** Navegador embebido para `:8080`, `:3001`, `:8000`, `:5050` y `:3000`.
- **Terminal interactiva inferior** + **Monitor en vivo paralelo (`QThread`)** con CPU, RAM, Swap, Load Avg, `docker stats` y Top 6 procesos del SO.

---

## Estructura del repositorio

```text
univalle-docker-entorno/
├── .vscode/                      # Configuración local del editor (ignorada en Git)
├── docs/                         # Documentación, capturas y evidencias E5
│   ├── GUIA_TECNICA.md
│   ├── GUIA_EXPOSICION_Y_OPERACION.pdf
│   ├── capturas/
│   └── evidencias/               # Evidencias E5 por escenario (01_baseline .. 06_recuperacion)
├── infra/                        # Configuración de servicios base / infraestructura
│   ├── nginx/                    # Portal web (:8080)
│   ├── postgres-init/            # Inicialización de tabla integrantes
│   └── monitor/                  # Monitor web Flask (:8000)
├── services/                     # Aplicaciones y microservicios propios
│   ├── node-api/                 # API Express (:3000)
│   ├── stress-app/               # Actividad 1: App Next.js 14 + TS + pg (:3001)
│   ├── stress-console-ui/        # Consola de escritorio Qt6 en arquitectura MVC
│   │   ├── main.py
│   │   ├── models/
│   │   ├── views/
│   │   └── controllers/
│   └── jupyter/                  # Actividad 2: JupyterLab + PyTorch CPU (:8888)
├── scripts/                      # Scripts de automatización y diagnóstico
│   ├── capturar_escenario.sh
│   └── pg_diagnostics.sql
├── iniciar_consola.py            # Lanzador directo multiplataforma de la consola Qt6 MVC
├── docker-compose.yml            # Orquestación de los 7 servicios
├── .env.example                  # Plantilla de variables (sin secretos)
├── .gitignore                    # Protege .env y temporales; permite evidencias .txt
└── README.md                     # Este documento
```

---

## Requisitos previos e instalación desde cero

### Requisitos
- Linux (probado en **Fedora Linux** con **Docker Engine** nativo y **Docker Compose v2**).
- Herramientas de monitoreo del SO: `htop`, `sysstat` (`iostat`), `procps-ng` (`vmstat`).
- Python 3.10+ (para ejecutar la consola de escritorio `iniciar_consola.py`).

### Instalación y despliegue

```bash
# 1. Clonar el repositorio
git clone https://github.com/Herreron/univalle-docker-entorno.git
cd univalle-docker-entorno

# 2. Crear .env a partir de la plantilla y ajustar credenciales/tokens
cp .env.example .env
chmod 600 .env

# 3. Construir y levantar los 7 contenedores
docker compose up -d --build

# 4. Verificar que todos los contenedores estén activos
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

### Ejecución de la consola centralizada (recomendado)
Desde VS Code/IDE basta abrir **`iniciar_consola.py`** y pulsar **Ejecutar**, o desde terminal:
```bash
python3 iniciar_consola.py
```

### Recolección manual de evidencias E5 (por consola)
```bash
# 30 muestras de vmstat (cada 2s = 60s) para baseline u otros escenarios
./scripts/capturar_escenario.sh 01_baseline 30

# 60 muestras (2 minutos) para el escenario principal simultáneo
./scripts/capturar_escenario.sh 04_simultaneo 60
```

---

## URLs de acceso

| Servicio | URL |
|---|---|
| **Univalle StressLab (E1)** | http://localhost:3001 |
| **JupyterLab IA (E2)** | http://localhost:8888/lab?token=TU_TOKEN |
| **Monitor del SO** | http://localhost:8000 |
| **pgAdmin 4** | http://localhost:5050 |
| **Portal web (Nginx)** | http://localhost:8080 |
| **API Node.js** | http://localhost:3000/api/integrantes |

---

## Integrantes del grupo

| Nombre | Código |
|---|---|
| Juan Esteban Herrera Jaramillo | 2569084 |
| Juan Camilo Bolaños Riascos | 2569260 |
| Miguel Ángel Marín Romero | 2477008 |

Universidad del Valle — Sede Tuluá · Ingeniería de Sistemas · 2026
