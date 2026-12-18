"""
Modelo de configuración (MVC).
Lee en modo solo-lectura el archivo ../.env y resuelve rutas y URLs de los servicios.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


def _parse_dotenv_readonly(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            values[key.strip()] = val.strip().strip('"').strip("'")
    except Exception:
        pass
    return values


@dataclass(frozen=True)
class AppConfig:
    ui_dir: Path
    repo_root: Path
    env_file: Path
    capture_script: Path
    pg_diag_sql: Path
    evidences_dir: Path
    nginx_port: str
    node_port: str
    stress_port: str
    jupyter_port: str
    jupyter_token: str
    monitor_port: str
    pgadmin_port: str
    pg_db: str
    pg_user: str

    @classmethod
    def load(cls) -> "AppConfig":
        ui_dir = Path(__file__).resolve().parent.parent
        repo_root = ui_dir.parent.parent
        env_file = repo_root / ".env"
        env = _parse_dotenv_readonly(env_file)

        return cls(
            ui_dir=ui_dir,
            repo_root=repo_root,
            env_file=env_file,
            capture_script=repo_root / "scripts" / "capturar_escenario.sh",
            pg_diag_sql=repo_root / "scripts" / "pg_diagnostics.sql",
            evidences_dir=repo_root / "docs" / "evidencias",
            nginx_port=env.get("NGINX_PORT", "8080"),
            node_port=env.get("NODE_PORT", "3000"),
            stress_port=env.get("STRESS_PORT", "3001"),
            jupyter_port=env.get("JUPYTER_PORT", "8888"),
            jupyter_token=env.get("JUPYTER_TOKEN", ""),
            monitor_port=env.get("MONITOR_PORT", "8000"),
            pgadmin_port=env.get("PGADMIN_PORT", "5050"),
            pg_db=env.get("POSTGRES_DB", "entorno_univalle"),
            pg_user=env.get("POSTGRES_USER", "admin_univalle"),
        )

    @property
    def jupyter_url(self) -> str:
        base = f"http://localhost:{self.jupyter_port}/lab"
        if self.jupyter_token:
            return f"{base}?token={self.jupyter_token}"
        return base

    @property
    def stress_url(self) -> str:
        return f"http://localhost:{self.stress_port}"

    @property
    def monitor_url(self) -> str:
        return f"http://localhost:{self.monitor_port}"

    @property
    def pgadmin_url(self) -> str:
        return f"http://localhost:{self.pgadmin_port}"

    @property
    def nginx_url(self) -> str:
        return f"http://localhost:{self.nginx_port}"
