# Universidad del Valle — Sede Tuluá

## Ingeniería de Sistemas

### Entorno de desarrollo basado en contenedores Docker

Proyecto de la asignatura **Sistemas Operativos**: despliegue de un entorno de desarrollo
controlado mediante contenedores Docker y Docker Compose, compuesto por un servidor web,
una API en Node.js, una base de datos PostgreSQL, administración con pgAdmin 4, Jupyter Lab
y una aplicación web de monitoreo de recursos del sistema operativo desarrollada en Python.

---

## Descripción del proyecto

El objetivo es construir un entorno reproducible y aislado que integre varios servicios
comunicados por una red interna de Docker (`lab_net`), con persistencia de datos mediante
volúmenes y documentación suficiente para que cualquier persona pueda clonar el repositorio
y levantar el entorno desde cero.

El entorno incluye:

- **Nginx** con una página HTML personalizada de presentación del grupo.
- **Node.js + Express** con una API JSON conectada a PostgreSQL.
- **PostgreSQL 16** con una tabla de prueba y persistencia en volumen.
- **pgAdmin 4** para administrar la base de datos desde el navegador.
- **Jupyter Lab** con un notebook de validación de conectividad.
- **Monitor del SO** en Python (Flask + psutil) con dashboard web en tiempo real.

### Nota técnica sobre el sistema operativo anfitrión

El enunciado original plantea el desarrollo sobre **Windows + WSL2 con Ubuntu**. Este proyecto
se desarrolló **nativamente en Fedora Linux**, utilizando **Docker Desktop (Docker Engine +
Docker Compose v2)**. El resultado funcional es equivalente: los servicios corren en
contenedores Linux aislados y orquestados por Docker Compose.

> **Importante:** el contenedor de PostgreSQL se publica en el puerto host **5433** (`5433:5432`)
> para evitar el conflicto con un servidor PostgreSQL local que ya escucha en el puerto 5432
> del anfitrión. Dentro de la red `lab_net`, los servicios se comunican por el puerto interno
> `5432` usando el nombre DNS `postgres`.

---

## Arquitectura del entorno

```
                        Navegador del anfitrión (Fedora Linux)
            ┌───────────────┬───────────────┬───────────────┬───────────────┐
            │ :8080         │ :3000         │ :5050         │ :8888  :8000  │
            ▼               ▼               ▼               ▼               ▼
     ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌──────────────────────────┐
     │   Nginx    │  │ Node.js API│  │  pgAdmin 4 │  │  Jupyter Lab / Monitor   │
     │univalle_   │  │univalle_   │  │univalle_   │  │  univalle_jupyter /      │
     │  nginx     │  │ node_api   │  │ pgadmin    │  │  univalle_monitor        │
     └─────┬──────┘  └─────┬──────┘  └─────┬──────┘  └────────────┬─────────────┘
           │               │               │                      │
           └───────────────┴───────────────┴──────────────────────┘
                                   Red interna: lab_net
                                           │
                                  ┌────────▼─────────┐
                                  │   PostgreSQL 16  │
                                  │ univalle_postgres│
                                  │  volumen pgdata  │
                                  └──────────────────┘
```

## Servicios

| Servicio | Contenedor | Imagen / Build | Puerto host | Puerto interno | Rol |
|---|---|---|---|---|---|
| Nginx | `univalle_nginx` | build `./nginx` (nginx:alpine) | 8080 | 80 | Portal web e integrantes |
| Node.js API | `univalle_node_api` | build `./node-api` (node:20-alpine) | 3000 | 3000 | API JSON conectada a PostgreSQL |
| PostgreSQL | `univalle_postgres` | `postgres:16-alpine` | 5433 | 5432 | Base de datos y persistencia |
| pgAdmin 4 | `univalle_pgadmin` | `dpage/pgadmin4:latest` | 5050 | 80 | Administración gráfica de la BD |
| Jupyter Lab | `univalle_jupyter` | build `./jupyter` (python:3.12-slim) | 8888 | 8888 | Notebooks de validación |
| Monitor del SO | `univalle_monitor` | build `./monitor` (python:3.12-slim) | 8000 | 8000 | Dashboard de recursos (Flask + psutil) |

---

## Estructura del repositorio

```
univalle-docker-entorno/
├── .env.example              # Plantilla de variables (sin secretos)
├── .gitignore                # Excluye .env y temporales; permite capturas
├── README.md                 # Este documento
├── docker-compose.yml        # Orquestación de los 6 servicios
├── docs/
│   ├── GUIA_TECNICA.md       # Guía técnico-pedagógica detallada
│   └── capturas/             # Evidencias en imágenes PNG
├── nginx/
│   ├── Dockerfile
│   ├── default.conf
│   └── html/index.html
├── node-api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── package.json
│   └── server.js
├── postgres-init/
│   └── 01-init.sql
├── jupyter/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── notebooks/01_prueba_entorno.ipynb
└── monitor/
    ├── Dockerfile
    ├── .dockerignore
    ├── app.py
    ├── requirements.txt
    └── templates/index.html
```

---

## Requisitos previos

- Linux (probado en Fedora 44) o Windows con WSL2 + Ubuntu.
- Docker Engine o Docker Desktop.
- Docker Compose v2 (`docker compose`).
- Git.
- Puerto 5432 libre en el host, o ajustar `PG_HOST_PORT`.

Verificación rápida:

```bash
docker --version
docker compose version
git --version
```

---

## Instalación desde cero

```bash
# 1. Clonar el repositorio
git clone https://github.com/Herreron/univalle-docker-entorno.git
cd univalle-docker-entorno

# 2. Crear el archivo de variables a partir de la plantilla
cp .env.example .env

# 3. Editar las contraseñas y el token con valores propios
micro .env

# 4. Restringir permisos del archivo de secretos
chmod 600 .env

# 5. Construir imágenes y levantar todos los servicios
docker compose up -d --build

# 6. Verificar el estado
docker ps
```

---

## URLs de acceso

| Servicio | URL |
|---|---|
| Portal web (Nginx) | http://localhost:8080 |
| API Node.js | http://localhost:3000/api/integrantes |
| pgAdmin 4 | http://localhost:5050 |
| Jupyter Lab | http://localhost:8888/lab?token=TU_TOKEN |
| Monitor del SO | http://localhost:8000 |

Credenciales: las definidas en tu `.env` (por plantilla, `admin@univalle.edu.co` /
`CAMBIAR_PASSWORD_PGADMIN` y token `CAMBIAR_TOKEN_JUPYTER`).

---

## Comandos de administración utilizados

```bash
# Estado de los contenedores
docker ps
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

# Logs de un servicio
docker logs --tail 20 univalle_nginx
docker logs -f univalle_node_api

# Acceso interactivo
docker exec -it univalle_postgres psql -U admin_univalle -d entorno_univalle
docker exec -it univalle_node_api sh

# Redes y volúmenes
docker network ls
docker volume ls

# Inspección de un contenedor (IP, salud, montajes)
docker inspect -f '{{.State.Health.Status}}' univalle_postgres
docker inspect univalle_postgres

# Consumo de recursos
docker stats --no-stream
docker system df

# Reinicio de un servicio
docker compose restart nginx

# Levantar / detener el entorno (conservando volúmenes)
docker compose up -d
docker compose down
```

Consulta dentro de PostgreSQL:

```sql
\dt
SELECT * FROM integrantes;
\q
```

---

## Capturas de pantalla

Las evidencias se almacenan en `docs/capturas/`:

| Captura | Contenido |
|---|---|
| ![docker ps](docs/capturas/01_docker_ps.png) | `docker ps`, `docker network ls` y `docker volume ls` |
| ![portal nginx](docs/capturas/02_nginx_portal.png) | Página de integrantes en http://localhost:8080 |
| ![node api](docs/capturas/03_node_api.png) | JSON de `/api/integrantes` y `/api/db-check` |
| ![pgadmin](docs/capturas/04_pgadmin_tabla.png) | pgAdmin conectado al host `postgres` y tabla `integrantes` |
| ![jupyter](docs/capturas/05_jupyter_notebook.png) | Notebook de validación ejecutado |
| ![monitor](docs/capturas/06_monitor_so.png) | Dashboard con CPU, RAM, núcleos y procesos |
| ![persistencia](docs/capturas/07_docker_exec_persistencia.png) | `SELECT * FROM integrantes;` tras el ciclo de vida |

> Si estás clonando el repositorio y las imágenes aún no se han cargado, verás los enlaces
> como texto. Agrega los PNG con los nombres indicados para que se visualicen aquí.

---

## Documentación adicional

La guía técnico-pedagógica completa, con explicaciones de cada comando, salidas esperadas,
buenas prácticas y solución de errores comunes, está disponible en:

- [`docs/GUIA_TECNICA.md`](docs/GUIA_TECNICA.md)

---

## Integrantes del grupo

| Nombre | Código | Rol |
|---|---|---|
| Juan Esteban Herrera Jaramillo | 2569084 | Infraestructura Docker y Backend |
| Juan Camilo Bolaños Riascos | 2569260 | Integrante del grupo |
| Miguel Ángel Marín Romero | 2477008 | Integrante del grupo |

Universidad del Valle — Sede Tuluá · Ingeniería de Sistemas · 2026
