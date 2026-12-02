# Guía técnica — Entorno de desarrollo con contenedores Docker

**Universidad del Valle — Sede Tuluá · Ingeniería de Sistemas · Sistemas Operativos · 2026**

Esta guía explica, paso a paso y con enfoque pedagógico, cómo construir un entorno de
desarrollo basado en contenedores Docker. Para cada procedimiento se indica **qué se hace**,
**por qué se realiza**, **qué resultado se espera** y **cómo verificarlo**.

Aunque el enunciado original plantea Windows + WSL2 con Ubuntu, esta implementación se
desarrolló **nativamente en Fedora Linux** con **Docker Desktop / Docker Compose v2**. Las
diferencias se señalan en cada sección; el funcionamiento de los contenedores es equivalente.

---

## Índice

1. [Requisitos previos](#1-requisitos-previos)
2. [Configuración inicial y permisos](#2-configuración-inicial-y-permisos)
3. [Estructura de carpetas](#3-estructura-de-carpetas)
4. [Desarrollo del entorno Docker](#4-desarrollo-del-entorno-docker)
5. [Configuración detallada de cada servicio](#5-configuración-detallada-de-cada-servicio)
6. [Administración del entorno](#6-administración-del-entorno)
7. [Buenas prácticas](#7-buenas-prácticas)
8. [Errores comunes y soluciones](#8-errores-comunes-y-soluciones)
9. [Publicación en GitHub](#9-publicación-en-github)

---

## 1. Requisitos previos

### 1.1 Instalación (Linux nativo / Fedora)

- **Docker Engine o Docker Desktop** con el motor funcionando.
- **Docker Compose v2** (se invoca como `docker compose`, sin guion).
- **Git** para control de versiones.

```bash
# Fedora: instalar Docker y Git (si no se usa Docker Desktop)
sudo dnf install -y docker git
sudo systemctl enable --now docker

# Verificar versiones
docker --version
docker compose version
git --version
```

### 1.2 Instalación en WSL2 + Ubuntu (enunciado original)

```bash
# Dentro de Ubuntu en WSL2
sudo apt update
sudo apt install -y docker.io docker-compose-plugin git
sudo systemctl enable --now docker
```

> **Nota Fedora:** en esta implementación el daemon se ejecuta a través de Docker Desktop
> (contexto `desktop-linux`). Se comprobó con `docker context show` y `docker info`.

### 1.3 Ajuste de permisos de usuario

**Qué:** agregar el usuario al grupo `docker`.
**Por qué:** permite ejecutar Docker sin `sudo`.
**Resultado:** `docker ps` funciona con el usuario normal.
**Verificación:**

```bash
sudo usermod -aG docker $USER
newgrp docker          # o cerrar y abrir sesión
docker ps              # no debe pedir sudo
```

---

## 2. Configuración inicial y permisos

**Qué:** crear el proyecto, el archivo de variables y el `.gitignore`.
**Por qué:** centralizar la configuración y evitar subir secretos al repositorio.

```bash
mkdir -p ~/univalle-docker-entorno/docs/capturas
cd ~/univalle-docker-entorno

cp .env.example .env
chmod 600 .env
```

El archivo `.env` concentra puertos, credenciales y el token de Jupyter. El `.gitignore`
excluye `.env`, `node_modules/`, `__pycache__/`, `*.pyc` e `.ipynb_checkpoints/`, pero
**permite** subir las capturas en `docs/capturas/`.

**Verificación:**

```bash
ls -l .env            # debe mostrar -rw------- (600)
docker compose config # valida la sintaxis del compose
```

---

## 3. Estructura de carpetas

```
univalle-docker-entorno/
├── .env / .env.example
├── docker-compose.yml
├── nginx/       (Dockerfile, default.conf, html/)
├── node-api/    (Dockerfile, package.json, server.js)
├── postgres-init/ (01-init.sql)
├── jupyter/     (Dockerfile, requirements.txt, notebooks/)
├── monitor/     (Dockerfile, app.py, templates/)
└── docs/        (GUIA_TECNICA.md, capturas/)
```

**Por qué:** separar cada servicio en su carpeta facilita el mantenimiento, el build
independiente y la lectura del repositorio.

---

## 4. Desarrollo del entorno Docker

### 4.1 Dockerfiles

Cada servicio con código propio tiene su `Dockerfile`. Se usan imágenes base ligeras
(`alpine`, `slim`) para reducir tamaño.

Ejemplo (Node.js):

```dockerfile
FROM node:20-alpine
WORKDIR /usr/src/app
COPY package.json ./
RUN npm install --omit=dev
COPY server.js ./
EXPOSE 3000
CMD ["node", "server.js"]
```

**Por qué copiar primero `package.json`:** aprovecha la caché de capas. Si solo cambia el
código, Docker no reinstala dependencias.

### 4.2 `docker-compose.yml`

**Qué:** declarar los seis servicios, la red y los volúmenes.
**Por qué:** un solo comando levanta y conecta todo el entorno.
**Resultado:** red `lab_net`, volúmenes `pgdata` y `pgadmin_data`, servicios enlazados.

Fragmento representativo:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    container_name: univalle_postgres
    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "${PG_HOST_PORT}:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./postgres-init:/docker-entrypoint-initdb.d:ro,Z
    networks:
      - lab_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 10s
```

### 4.3 Redes Docker

**Qué:** una red bridge llamada `lab_net`.
**Por qué:** permite comunicación por nombre de servicio (DNS interno), sin exponer los
puertos internos al host.
**Verificación:**

```bash
docker network ls
# univalle_lab_lab_net   bridge   local
```

Dentro de `lab_net`, un contenedor resuelve `postgres`, `nginx`, `node-api`, `monitor`, etc.

### 4.4 Variables de entorno (`.env`)

**Qué:** parametrizar puertos y credenciales fuera del compose.
**Por qué:** evita valores hardcodeados y permite cambiar configuración sin editar el YAML.
**Verificación:** `docker compose config` muestra los valores resueltos.

### 4.5 Puertos

| Host | Contenedor | Servicio | Nota |
|---|---|---|---|
| 8080 | 80 | Nginx | Portal |
| 3000 | 3000 | Node.js | API |
| 5433 | 5432 | PostgreSQL | **5433 evita conflicto con PostgreSQL local en 5432** |
| 5050 | 80 | pgAdmin | Administración |
| 8888 | 8888 | Jupyter | Token |
| 8000 | 8000 | Monitor | Dashboard |

### 4.6 SELinux (Fedora)

En Fedora, los bind mounts requieren contexto adecuado. Se usan sufijos `:Z` (por ejemplo
`./postgres-init:/docker-entrypoint-initdb.d:ro,Z` y `./jupyter/notebooks:/workspace/notebooks:Z`)
para reetiquetar el volumen y evitar `Permission denied`.

---

## 5. Configuración detallada de cada servicio

### 5.1 Servidor web (Nginx)

- Imagen personalizada `nginx:alpine`.
- `default.conf` sirve estáticos desde `/usr/share/nginx/html` y expone `/health` (texto `OK`).
- `index.html` oscuro con datos del grupo y tarjetas a los servicios.
- **Verificación:** `curl -I http://localhost:8080` → `200 OK`; `curl http://localhost:8080/health` → `OK`.

### 5.2 Node.js (Express)

- `server.js` configura un `Pool` de `pg` leyendo `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`.
- Endpoints: `/`, `/api/status`, `/api/db-check`, `/api/integrantes`.
- Escucha en `0.0.0.0:3000` (necesario para aceptar tráfico fuera del contenedor).
- Se conecta a `postgres:5432` por DNS interno (nunca `localhost`).
- **Verificación:**

```bash
curl -s http://localhost:3000/api/db-check
# {"connected":true,"database":"entorno_univalle","server_time":"..."}
curl -s http://localhost:3000/api/integrantes
# {"total":3,"integrantes":[{"id":1,...}]}
```

### 5.3 PostgreSQL

- `postgres:16-alpine`, base `entorno_univalle`.
- `postgres-init/01-init.sql` crea la tabla `integrantes` e inserta los registros iniciales
  del grupo (solo se ejecuta la primera vez que el volumen está vacío).
- Persistencia en el volumen `pgdata`.
- **Verificación:**

```bash
docker exec univalle_postgres psql -U admin_univalle -d entorno_univalle \
  -c "SELECT * FROM integrantes;"
```

### 5.4 pgAdmin 4

- `dpage/pgadmin4:latest`, credenciales por `.env`.
- Datos persistidos en `pgadmin_data`.
- **Registro del servidor:** host `postgres`, puerto `5432`, DB `entorno_univalle`,
  usuario `admin_univalle`. No usar `localhost` ni `5433` (esos son del host).
- **Verificación:** en http://localhost:5050 iniciar sesión y navegar
  `Databases → entorno_univalle → Schemas → public → Tables → integrantes`.

### 5.5 Jupyter Lab

- Imagen `python:3.12-slim` con `jupyterlab`, `requests`, `psycopg2-binary`.
- Usuario no-root `jupyter` (UID 1000) para que los notebooks montados conserven permisos.
- Autenticación con `--IdentityProvider.token` vía `JUPYTER_TOKEN`.
- Notebook `01_prueba_entorno.ipynb`: consulta la API (`http://node-api:3000/api/integrantes`)
  y PostgreSQL (`postgres:5432`).
- **Verificación:** `GET /lab` sin token → `302`; con token → `200`.

### 5.6 Monitor del SO (Python + Flask + psutil)

- `app.py` recolecta métricas: sistema, CPU (total y por núcleo), memoria, swap, disco,
  red y hasta 8 procesos.
- Frontend autocontenido (sin CDNs) que consulta `/api/metrics` cada 2 s, con barras
  de color (verde < 60 %, amarillo 60–85 %, rojo > 85 %), pausa/reanudación y hora de actualización.
- Usuario no-root `monitor` (UID 1000).
- **Verificación:**

```bash
curl -s http://localhost:8000/health
# {"service":"os-monitor","status":"ok"}
curl -s http://localhost:8000/api/metrics | python3 -m json.tool | head
```

> **Nota:** con Docker Desktop, el contenedor observa la VM Linux de Docker (p. ej. kernel
> `linuxkit` y su RAM asignada), no directamente el Fedora anfitrión. Las métricas son reales
> del entorno donde corre el contenedor.

---

## 6. Administración del entorno

### 6.1 Estado, redes y volúmenes

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
docker network ls
docker volume ls
```

Salida validada:

```
NAMES               STATUS                    PORTS
univalle_monitor    Up                        0.0.0.0:8000->8000/tcp
univalle_jupyter    Up                        0.0.0.0:8888->8888/tcp
univalle_node_api   Up                        0.0.0.0:3000->3000/tcp
univalle_nginx      Up                        0.0.0.0:8080->80/tcp
univalle_pgadmin    Up                        0.0.0.0:5050->80/tcp
univalle_postgres   Up (healthy)              0.0.0.0:5433->5432/tcp
```

### 6.2 Inspección de un contenedor

```bash
docker inspect -f '{{.State.Health.Status}}' univalle_postgres
# healthy
docker inspect -f '{{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}}{{println}}{{end}}' univalle_postgres
```

### 6.3 Logs

```bash
docker logs --tail 5 univalle_nginx
docker logs -f univalle_node_api     # seguir en vivo; salir con Ctrl+C
```

### 6.4 Acceso interactivo

```bash
docker exec -it univalle_postgres psql -U admin_univalle -d entorno_univalle
# \dt
# SELECT * FROM integrantes;
# \q

docker exec -it univalle_node_api sh
# env | grep DB_
# ps aux
# exit
```

> En automatizaciones sin TTY, omitir `-it` (`docker exec ...`) para evitar
> `the input device is not a TTY`.

### 6.5 Consumo de recursos

```bash
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}'
docker system df
```

### 6.6 Validación de conectividad interna

Desde `univalle_jupyter`:

```bash
docker exec -i univalle_jupyter python - <<'PY'
import socket, requests
for name, url in [("nginx","http://nginx:80/health"),
                  ("node-api","http://node-api:3000/api/status"),
                  ("monitor","http://monitor:8000/health")]:
    print(name, socket.gethostbyname(name), requests.get(url, timeout=5).status_code)
s = socket.create_connection(("postgres", 5432), timeout=5); s.close()
print("TCP postgres:5432 OK")
PY
```

### 6.7 Reinicio y ciclo de vida

```bash
docker compose restart nginx
docker compose down        # conserva volúmenes
docker compose up -d
```

**Persistencia validada:** tras `down` (sin `-v`) y `up -d`, la consulta devuelve el mismo
registro y el mismo `creado_en`, confirmando que `pgdata` sobrevive al ciclo.

---

## 7. Buenas prácticas

- No versionar `.env`; publicar solo `.env.example`.
- Ejecutar contenedores con usuarios no-root (Jupyter y Monitor usan UID 1000).
- Usar imágenes ligeras (`alpine`, `slim`) y `npm install --omit=dev`.
- Copiar primero manifiestos de dependencias para aprovechar la caché.
- Validar la configuración con `docker compose config` antes de levantar.
- Usar `docker compose down` (sin `-v`) para conservar datos; `-v` solo si se quiere reiniciar.
- En Fedora, usar `:Z` en bind mounts por SELinux.
- Evitar CDNs en el frontend del monitor para que funcione sin internet.

---

## 8. Errores comunes y soluciones

| Síntoma | Causa | Solución |
|---|---|---|
| `ECONNREFUSED 127.0.0.1:5432` en Node | `DB_HOST=localhost` | Usar `DB_HOST=postgres` (DNS interno) |
| `permission denied` al guardar notebooks | Falta `:Z` o UID distinto | Montar con `:Z` y UID 1000 |
| `port is already allocated` en 5432 | PostgreSQL local ocupando el puerto | Usar `PG_HOST_PORT=5433` |
| `TemplateNotFound: index.html` | Ruta/COPY incorrecta | Verificar `monitor/templates/index.html` y el `COPY` |
| CPU siempre 0.0 % | Lectura sin intervalo | Usar `psutil.cpu_percent(interval=...)`/`percpu=True` |
| `docker exec -it` falla en scripts | No hay TTY | Quitar `-it` en automatizaciones |
| API no responde desde el host | Escucha en `127.0.0.1` | Escuchar en `0.0.0.0` |
| `Updates were rejected` en push | README remoto inicial | Repo vacío o `git pull --allow-unrelated-histories` |
| `Password authentication was removed` | GitHub no acepta contraseña | Usar PAT, SSH o `gh auth login` |
| Imágenes no se ven en README | Ruta absoluta o ignoradas | Ruta relativa `docs/capturas/...` y no ignorar PNG |

---

## 9. Publicación en GitHub

```bash
cd ~/univalle-docker-entorno
git init -b main
git status                 # confirmar que .env NO aparece
git add .
git commit -m "Implementar entorno de desarrollo Docker multi-servicio y monitor del SO"

# Crear el repositorio vacío en GitHub y luego:
git remote add origin https://github.com/Herreron/univalle-docker-entorno.git
git push -u origin main
```

Alternativa con GitHub CLI:

```bash
sudo dnf install -y gh
gh auth login
gh repo create univalle-docker-entorno --public --source=. --remote=origin --push
```

**Verificación final:** en GitHub deben verse `README.md`, `docs/GUIA_TECNICA.md`,
`.env.example` y las capturas; **`.env` no debe aparecer**.

---

**Integrantes del grupo:**

- Juan Esteban Herrera Jaramillo — Código 2569084 — Infraestructura Docker y Backend
- Juan Camilo Bolaños Riascos — Código 2569260 — Integrante del grupo
- Miguel Ángel Marín Romero — Código 2477008 — Integrante del grupo

Universidad del Valle — Sede Tuluá · Ingeniería de Sistemas · 2026
