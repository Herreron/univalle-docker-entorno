"""
Workers QThread en segundo plano (MVC).
Garantizan que las métricas en vivo (SO, PostgreSQL, Docker) y los subprocesos
se ejecuten en paralelo real y actualicen la UI mediante señales nativas de Qt6.
"""

from __future__ import annotations

import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThread, Signal

from models.docker_model import DockerModel
from models.stress_api_model import StressApiModel
from models.system_model import SystemModel
from views.theme import ACCENT_BLUE, ACCENT_GREEN, ACCENT_RED, TEXT_PRIMARY


class FastMetricsWorker(QThread):
    """Hilo paralelo rápido (1.5s): recolecta psutil y API StressLab (:3001) simultáneamente."""

    metrics_ready = Signal(object, object)  # (HostMetricsSnapshot, dict | None)

    def __init__(self, system_model: SystemModel, stress_api: StressApiModel) -> None:
        super().__init__()
        self._system = system_model
        self._api = stress_api
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        with ThreadPoolExecutor(max_workers=2) as pool:
            while not self._stop.is_set():
                try:
                    fut_host = pool.submit(self._system.collect_snapshot, 6)
                    fut_api = pool.submit(self._api.fetch_metrics, 2.0)
                    host_snap = fut_host.result(timeout=3.5)
                    stress_data = fut_api.result(timeout=3.5)
                    if not self._stop.is_set():
                        self.metrics_ready.emit(host_snap, stress_data)
                except Exception:
                    pass

                if self._stop.wait(1.5):
                    break


class DockerStatsWorker(QThread):
    """Hilo paralelo independiente (2.0s): ejecuta docker stats --no-stream sin frenar la UI."""

    stats_ready = Signal(list)  # list[ContainerStat]

    def __init__(self, docker_model: DockerModel) -> None:
        super().__init__()
        self._docker = docker_model
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                rows = self._docker.collect_stats()
                if not self._stop.is_set():
                    self.stats_ready.emit(rows)
            except Exception:
                pass

            if self._stop.wait(2.0):
                break


class CommandStreamWorker(QThread):
    """Ejecuta un comando del SO/Docker volcando su salida línea a línea en tiempo real."""

    line_emitted = Signal(str, str)  # (texto, hex_color)
    task_finished = Signal(int)

    def __init__(
        self,
        argv: list[str],
        display_cmd: str,
        cwd: Path,
        stdin_text: str | None = None,
    ) -> None:
        super().__init__()
        self._argv = argv
        self._display_cmd = display_cmd
        self._cwd = cwd
        self._stdin_text = stdin_text
        self._cancelled = False
        self._proc: subprocess.Popen[str] | None = None

    def cancel(self) -> None:
        self._cancelled = True
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.terminate()
            except Exception:
                pass

    def run(self) -> None:
        started = time.monotonic()
        self.line_emitted.emit(f"$ {self._display_cmd}", ACCENT_GREEN)
        rc = -1
        try:
            self._proc = subprocess.Popen(
                self._argv,
                cwd=str(self._cwd),
                stdin=subprocess.PIPE if self._stdin_text is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            if self._stdin_text is not None and self._proc.stdin is not None:
                try:
                    self._proc.stdin.write(self._stdin_text)
                finally:
                    self._proc.stdin.close()

            if self._proc.stdout is not None:
                for raw_line in self._proc.stdout:
                    if self._cancelled:
                        break
                    self.line_emitted.emit(raw_line.rstrip("\r\n"), TEXT_PRIMARY)

            rc = self._proc.wait()
            elapsed = time.monotonic() - started
            now = datetime.now().strftime("%H:%M:%S")
            if rc == 0:
                self.line_emitted.emit(
                    f"[{now}] Finalizado OK (código 0 · {elapsed:.1f}s)",
                    ACCENT_BLUE,
                )
            else:
                self.line_emitted.emit(
                    f"[{now}] Finalizado con error (código {rc} · {elapsed:.1f}s)",
                    ACCENT_RED,
                )
        except Exception as exc:
            self.line_emitted.emit(f"[Error ejecutando comando] {exc}", ACCENT_RED)
        finally:
            self.task_finished.emit(rc)


class ApiActionWorker(QThread):
    """Ejecuta peticiones POST contra StressLab (:3001) en un hilo secundario."""

    line_emitted = Signal(str, str)
    task_finished = Signal()

    def __init__(
        self,
        api_model: StressApiModel,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        super().__init__()
        self._api = api_model
        self._path = path
        self._payload = payload

    def run(self) -> None:
        try:
            status, curl_cmd, body = self._api.post_json(self._path, self._payload)
            self.line_emitted.emit(f"$ {curl_cmd}", ACCENT_GREEN)
            for line in body.splitlines():
                self.line_emitted.emit(line, TEXT_PRIMARY)
            now = datetime.now().strftime("%H:%M:%S")
            color = ACCENT_BLUE if 200 <= status < 300 else ACCENT_RED
            self.line_emitted.emit(f"[{now}] HTTP {status}", color)
        except Exception as exc:
            self.line_emitted.emit(f"[Error API StressLab] {exc}", ACCENT_RED)
        finally:
            self.task_finished.emit()
