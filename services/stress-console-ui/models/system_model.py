"""
Modelo del Sistema Operativo (MVC).
Recolecta métricas reales del host con psutil y detecta terminal/htop.
"""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psutil


@dataclass(frozen=True)
class ProcessStat:
    pid: int
    name: str
    cpu_pct: float
    mem_pct: float


@dataclass(frozen=True)
class HostMetricsSnapshot:
    timestamp_str: str
    cpu_pct: float
    cpu_cores: int
    ram_pct: float
    ram_used_gb: float
    ram_total_gb: float
    swap_pct: float
    swap_used_gb: float
    swap_total_gb: float
    load_1m: float
    load_5m: float
    load_15m: float
    top_processes: list[ProcessStat]


class SystemModel:
    """Encapsula lecturas de psutil y utilidades del SO anfitrión."""

    def __init__(self) -> None:
        self.cpu_cores = max(1, os.cpu_count() or 1)
        self.prime_counters()

    def prime_counters(self) -> None:
        psutil.cpu_percent(interval=None)
        for proc in psutil.process_iter():
            try:
                proc.cpu_percent(interval=None)
            except Exception:
                pass

    def collect_snapshot(self, top_n: int = 6) -> HostMetricsSnapshot:
        cpu_pct = psutil.cpu_percent(interval=None)
        vm = psutil.virtual_memory()
        sw = psutil.swap_memory()
        try:
            l1, l5, l15 = os.getloadavg()
        except (OSError, AttributeError):
            l1, l5, l15 = 0.0, 0.0, 0.0

        procs: list[ProcessStat] = []
        for proc in psutil.process_iter(["pid", "name", "memory_percent"]):
            try:
                c_pct = proc.cpu_percent(interval=None)
                m_pct = float(proc.info.get("memory_percent") or 0.0)
                name = str(proc.info.get("name") or "?")[:18]
                procs.append(
                    ProcessStat(
                        pid=int(proc.info["pid"]),
                        name=name,
                        cpu_pct=c_pct,
                        mem_pct=m_pct,
                    )
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, KeyError):
                continue

        procs.sort(key=lambda p: (p.cpu_pct, p.mem_pct), reverse=True)

        return HostMetricsSnapshot(
            timestamp_str=datetime.now().strftime("%H:%M:%S"),
            cpu_pct=cpu_pct,
            cpu_cores=self.cpu_cores,
            ram_pct=vm.percent,
            ram_used_gb=(vm.total - vm.available) / (1024**3),
            ram_total_gb=vm.total / (1024**3),
            swap_pct=sw.percent,
            swap_used_gb=sw.used / (1024**3),
            swap_total_gb=sw.total / (1024**3),
            load_1m=l1,
            load_5m=l5,
            load_15m=l15,
            top_processes=procs[:top_n],
        )

    @staticmethod
    def detect_htop_terminal() -> tuple[str, list[str]] | None:
        if sys.platform == "win32" or not shutil.which("htop"):
            return None
        candidates: list[tuple[str, list[str]]] = [
            ("kitty", ["kitty", "--title", "Univalle StressLab — htop", "-e", "htop"]),
            ("alacritty", ["alacritty", "-t", "Univalle StressLab — htop", "-e", "htop"]),
            ("foot", ["foot", "--title=Univalle StressLab — htop", "htop"]),
            ("gnome-terminal", ["gnome-terminal", "--title=Univalle StressLab — htop", "--", "htop"]),
            ("xfce4-terminal", ["xfce4-terminal", "--title=Univalle StressLab — htop", "-e", "htop"]),
            ("mate-terminal", ["mate-terminal", "--title=Univalle StressLab — htop", "-e", "htop"]),
            ("ptyxis", ["ptyxis", "--", "htop"]),
            ("konsole", ["konsole", "-e", "htop"]),
            ("x-terminal-emulator", ["x-terminal-emulator", "-e", "htop"]),
        ]
        for binary, cmd in candidates:
            if shutil.which(binary):
                return binary, cmd
        return None

    @staticmethod
    def append_event_marker(
        evidences_dir: Path,
        scene_code: str,
        note: str,
        host: HostMetricsSnapshot | None,
        pg_info: dict[str, object] | None,
    ) -> Path:
        """Guarda un hito con timestamp en docs/evidencias/<escenario>/eventos_timestamps.txt."""
        scene_dir = evidences_dir / scene_code
        scene_dir.mkdir(parents=True, exist_ok=True)
        target = scene_dir / "eventos_timestamps.txt"

        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cpu_info = f"CPU={host.cpu_pct:.1f}% RAM={host.ram_pct:.1f}% Load1m={host.load_1m:.2f}" if host else "SO=N/A"
        if pg_info:
            pg_str = (
                f"PG_activas={pg_info.get('activeConnections', 0)}/{pg_info.get('totalConnections', 0)} "
                f"LockWaits={pg_info.get('lockWaits', 0)} "
                f"Ungranted={pg_info.get('ungrantedLocks', 0)} "
                f"Ordenes={pg_info.get('stressOrdersCount', 0)}"
            )
        else:
            pg_str = "PG=N/A"

        label = note.strip() or "Evento marcado desde consola"
        line = f"[{now_iso}] [{scene_code}] {label} | {cpu_info} | {pg_str}\n"
        with target.open("a", encoding="utf-8") as fh:
            fh.write(line)
        return target
