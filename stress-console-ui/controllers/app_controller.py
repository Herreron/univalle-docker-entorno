"""
Controlador principal de la aplicación (MVC).
Coordina interacciones entre Modelos (SO, Docker, API REST, Escenas) y Vistas Qt6.
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
import sys
from datetime import datetime
from typing import Any

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from controllers.workers import (
    ApiActionWorker,
    CommandStreamWorker,
    DockerStatsWorker,
    FastMetricsWorker,
)
from models.config_model import AppConfig
from models.docker_model import ContainerStat, DockerModel
from models.scenes_model import SCENES
from models.stress_api_model import StressApiModel
from models.system_model import HostMetricsSnapshot, SystemModel
from views.main_window import MainWindow
from views.theme import ACCENT_AMBER, ACCENT_BLUE, ACCENT_GREEN, ACCENT_RED


class AppController(QObject):
    def __init__(self) -> None:
        super().__init__()
        # 1. Inicialización de Modelos
        self.config = AppConfig.load()
        self.system_model = SystemModel()
        self.docker_model = DockerModel()
        self.stress_api = StressApiModel(self.config.stress_port)
        self.htop_info = self.system_model.detect_htop_terminal()

        self.current_scene_idx = 0
        self.last_host_snapshot: HostMetricsSnapshot | None = None
        self.last_pg_snapshot: dict[str, Any] | None = None
        self._active_workers: list[QObject] = []
        self._busy_count = 0

        # 2. Inicialización de Vista Principal
        has_htop = self.htop_info is not None
        htop_term = self.htop_info[0] if self.htop_info else "terminal"
        self.window = MainWindow(self.config, has_htop=has_htop, htop_term=htop_term)

        # 3. Conexión de señales Vista -> Controlador
        self.window.closing.connect(self.shutdown)
        self.window.header.recheck_docker_requested.connect(self.on_recheck_docker)
        self.window.scenes_sidebar.scene_selected.connect(self.on_scene_selected)
        self.window.scenes_sidebar.mark_event_requested.connect(self.on_mark_event)

        self.window.stress_tab.capture_requested.connect(self.on_capture_scene)
        self.window.stress_tab.action_triggered.connect(self.on_scene_action)
        self.window.stress_tab.mechanism_toggled.connect(self.on_mechanism_toggled)

        self.window.terminal.command_submitted.connect(self.on_manual_command)
        self.window.monitor_sidebar.pid_clicked.connect(self.on_pid_clicked)

        # Estado inicial de escena y banner de consola
        self.on_scene_selected(0)
        self._update_docker_header(None)
        self._log_startup_banner()

        # 4. Hilos paralelos de monitoreo continuo
        self.fast_worker = FastMetricsWorker(self.system_model, self.stress_api)
        self.fast_worker.metrics_ready.connect(self._on_fast_metrics)
        self.fast_worker.start()

        self.docker_worker = DockerStatsWorker(self.docker_model)
        self.docker_worker.stats_ready.connect(self._on_docker_stats)
        self.docker_worker.start()

    def show(self) -> None:
        self.window.show()

    def _now(self) -> str:
        return datetime.now().strftime("%H:%M:%S")

    def _log_startup_banner(self) -> None:
        self.window.terminal.append_line(
            f"[{self._now()}] Consola Qt6 MVC iniciada en {self.config.repo_root}",
            ACCENT_BLUE,
        )
        mode_map = {
            "direct": "acceso directo al socket Docker",
            "sg_docker": "acceso automático vía 'sg docker'",
            "unavailable": "sin acceso al daemon Docker",
        }
        color = ACCENT_GREEN if self.docker_model.mode != "unavailable" else ACCENT_RED
        self.window.terminal.append_line(
            f"[{self._now()}] Docker: {mode_map.get(self.docker_model.mode, self.docker_model.mode)} · StressLab API en :{self.config.stress_port}",
            color,
        )
        if sys.platform.startswith("linux"):
            missing = [t for t in ("htop", "vmstat", "iostat") if not shutil.which(t)]
            if missing:
                self.window.terminal.append_line(
                    f"[Aviso] Faltan utilidades de monitoreo ({', '.join(missing)}). Instálalas con: sudo apt install -y htop sysstat procps  (Mint/Ubuntu) o sudo dnf install -y htop sysstat procps-ng (Fedora)",
                    ACCENT_AMBER,
                )

    def _update_docker_header(self, container_count: int | None) -> None:
        ok = self.docker_model.mode != "unavailable"
        self.window.header.set_docker_status(ok, self.docker_model.badge_text(container_count))

    # -----------------------------------------------------------------------
    # Slots de hilos de monitoreo en vivo
    # -----------------------------------------------------------------------
    def _on_fast_metrics(
        self, host_snap: HostMetricsSnapshot, stress_data: dict[str, Any] | None
    ) -> None:
        self.last_host_snapshot = host_snap
        self.window.monitor_sidebar.update_host_metrics(host_snap)
        if stress_data:
            self.last_pg_snapshot = stress_data.get("postgres", {})
            self.window.stress_tab.update_stress_metrics(stress_data)

    def _on_docker_stats(self, rows: list[ContainerStat]) -> None:
        self.window.monitor_sidebar.update_docker_stats(rows)
        count = len(rows) if self.docker_model.mode != "unavailable" else None
        self._update_docker_header(count)

    # -----------------------------------------------------------------------
    # Gestión de workers transitorios (comandos y llamadas HTTP)
    # -----------------------------------------------------------------------
    def _inc_busy(self, delta: int) -> None:
        self._busy_count = max(0, self._busy_count + delta)
        self.window.terminal.set_busy_count(self._busy_count)

    def _spawn_command(
        self, argv: list[str], display_cmd: str, stdin_text: str | None = None
    ) -> None:
        worker = CommandStreamWorker(
            argv=argv,
            display_cmd=display_cmd,
            cwd=self.config.repo_root,
            stdin_text=stdin_text,
        )
        self._active_workers.append(worker)
        self._inc_busy(1)
        worker.line_emitted.connect(self.window.terminal.append_line)

        def _cleanup(_rc: int, w: CommandStreamWorker = worker) -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)
            self._inc_busy(-1)
            w.deleteLater()

        worker.task_finished.connect(_cleanup)
        worker.start()

    def _spawn_api_post(self, path: str, payload: dict[str, Any] | None = None) -> None:
        worker = ApiActionWorker(self.stress_api, path, payload)
        self._active_workers.append(worker)
        self._inc_busy(1)
        worker.line_emitted.connect(self.window.terminal.append_line)

        def _cleanup(w: ApiActionWorker = worker) -> None:
            if w in self._active_workers:
                self._active_workers.remove(w)
            self._inc_busy(-1)
            w.deleteLater()

        worker.task_finished.connect(_cleanup)
        worker.start()

    # -----------------------------------------------------------------------
    # Slots de acciones de usuario
    # -----------------------------------------------------------------------
    def on_recheck_docker(self) -> None:
        mode = self.docker_model.detect_permissions()
        self._update_docker_header(None)
        self.window.terminal.append_line(
            f"[{self._now()}] Re-verificación Docker -> modo={mode}",
            ACCENT_BLUE,
        )

    def on_scene_selected(self, idx: int) -> None:
        if 0 <= idx < len(SCENES):
            self.current_scene_idx = idx
            scene = SCENES[idx]
            self.window.scenes_sidebar.set_active_scene(idx)
            self.window.stress_tab.apply_scene(scene)

    def on_mark_event(self, note: str) -> None:
        scene = SCENES[self.current_scene_idx]
        try:
            saved_path = self.system_model.append_event_marker(
                evidences_dir=self.config.evidences_dir,
                scene_code=scene.code,
                note=note,
                host=self.last_host_snapshot,
                pg_info=self.last_pg_snapshot,
            )
            rel = saved_path.relative_to(self.config.repo_root)
            self.window.terminal.append_line(
                f"[{self._now()}] Timestamp registrado en {rel}: '{note or 'Evento marcado'}'",
                ACCENT_GREEN,
            )
        except Exception as exc:
            self.window.terminal.append_line(f"[Error guardando evento] {exc}", ACCENT_RED)

    def on_capture_scene(self, samples: int) -> None:
        scene = SCENES[self.current_scene_idx]
        if sys.platform == "win32":
            self.window.terminal.append_line(
                "[Aviso Windows] La captura automática de vmstat/iostat (capturar_escenario.sh) requiere Linux o WSL2. En Windows puedes usar los controles de StressLab, JupyterLab, pg_diagnostics.sql y el Monitor en vivo normalmente.",
                ACCENT_AMBER,
            )
            return
        if not self.config.capture_script.is_file():
            self.window.terminal.append_line(
                f"[Error] No se encontró {self.config.capture_script}",
                ACCENT_RED,
            )
            return
        argv = [str(self.config.capture_script), scene.code, str(samples)]
        pretty = f"./scripts/capturar_escenario.sh {scene.code} {samples}"
        self._spawn_command(argv, pretty)

    def on_mechanism_toggled(self, mechanism_key: str, payload: dict[str, Any]) -> None:
        if payload.get("stop"):
            self._spawn_api_post("/api/stress/stop", {"mechanism": mechanism_key})
        else:
            self._spawn_api_post("/api/stress/start", payload)

    def on_scene_action(self, action_key: str) -> None:
        if action_key == "tab_jupyter":
            self.window.open_jupyter_in_tab()
            self.window.terminal.append_line(
                f"[{self._now()}] Pestaña activa -> JupyterLab IA (:{self.config.jupyter_port})",
                ACCENT_BLUE,
            )
        elif action_key == "tab_portal":
            self.window.open_service_in_tab(self.config.nginx_url)
        elif action_key == "tab_monitor":
            self.window.open_service_in_tab(self.config.monitor_url)
        elif action_key == "tab_pgadmin":
            self.window.open_service_in_tab(self.config.pgadmin_url)
        elif action_key == "pg_diag":
            if not self.config.pg_diag_sql.is_file():
                self.window.terminal.append_line(
                    f"[Error] No existe {self.config.pg_diag_sql}",
                    ACCENT_RED,
                )
                return
            sql = self.config.pg_diag_sql.read_text(encoding="utf-8")
            argv, pretty = self.docker_model.build_docker_cmd(
                [
                    "exec",
                    "-i",
                    "univalle_postgres",
                    "psql",
                    "-U",
                    self.config.pg_user,
                    "-d",
                    self.config.pg_db,
                ]
            )
            self._spawn_command(argv, f"{pretty} < ./scripts/pg_diagnostics.sql", stdin_text=sql)
        elif action_key == "stop_web":
            self._spawn_api_post("/api/stress/stop", {"mechanism": "all"})
        elif action_key == "cleanup_db":
            self._spawn_api_post("/api/stress/cleanup", None)
        elif action_key == "limit_jupyter":
            argv, pretty = self.docker_model.limit_jupyter_cmd()
            self._spawn_command(argv, pretty)
        elif action_key == "restore_jupyter":
            argv, pretty = self.docker_model.restore_jupyter_cmd()
            self._spawn_command(argv, pretty)
        elif action_key == "htop":
            self._launch_htop()

    def _launch_htop(self) -> None:
        if self.htop_info is None:
            self.window.terminal.append_line(
                "[Aviso] No se detectó emulador de terminal o htop instalado.",
                ACCENT_AMBER,
            )
            return
        _, cmd = self.htop_info
        pretty = " ".join(shlex.quote(c) for c in cmd)
        self.window.terminal.append_line(f"$ {pretty} &", ACCENT_GREEN)
        try:
            subprocess.Popen(
                cmd,
                cwd=str(self.config.repo_root),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except Exception as exc:
            self.window.terminal.append_line(f"[Error lanzando htop] {exc}", ACCENT_RED)

    def on_manual_command(self, raw_cmd: str) -> None:
        if raw_cmd.lstrip().startswith("sudo "):
            self.window.terminal.append_line(
                "[Aviso] En interfaz gráfica sin TTY usa 'pkexec <comando>' si sudo pide contraseña.",
                ACCENT_AMBER,
            )
        argv = self.docker_model.build_shell_cmd(raw_cmd)
        self._spawn_command(argv, raw_cmd)

    def on_pid_clicked(self, pid: int, name: str) -> None:
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(str(pid))
        scene = SCENES[self.current_scene_idx]
        if scene.code == "05_optimizacion" and sys.platform.startswith("linux"):
            self.window.terminal.cmd_input.setText(f"pkexec renice -n 10 -p {pid}")
            self.window.terminal.cmd_input.setFocus()
            self.window.terminal.append_line(
                f"[{self._now()}] PID {pid} ({name}) copiado y comando renice preparado en la barra inferior.",
                ACCENT_BLUE,
            )
        else:
            self.window.terminal.append_line(
                f"[{self._now()}] PID {pid} ({name}) copiado al portapapeles.",
                ACCENT_BLUE,
            )

    def shutdown(self) -> None:
        self.fast_worker.stop()
        self.docker_worker.stop()
        for w in list(self._active_workers):
            if isinstance(w, CommandStreamWorker):
                w.cancel()
        self.fast_worker.wait(1500)
        self.docker_worker.wait(1500)
