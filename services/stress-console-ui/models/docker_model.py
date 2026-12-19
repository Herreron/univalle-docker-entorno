"""
Modelo Docker (MVC).
Gestiona detección automática de permisos (directo vs sg docker),
consulta de métricas de contenedores (docker stats) y comandos de control.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass

IS_WINDOWS = sys.platform == "win32"


@dataclass(frozen=True)
class ContainerStat:
    name: str
    short_name: str
    cpu_str: str
    cpu_pct: float
    mem_used: str
    mem_pct: str


class DockerModel:
    """Encapsula acceso al daemon Docker y construcción segura de comandos."""

    def __init__(self) -> None:
        self.mode: str = "checking"  # "direct" | "sg_docker" | "unavailable"
        self.detect_permissions()

    def detect_permissions(self) -> str:
        try:
            res = subprocess.run(
                ["docker", "info"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            if res.returncode == 0:
                self.mode = "direct"
                return self.mode
        except Exception:
            pass

        if not IS_WINDOWS and shutil.which("sg"):
            try:
                res = subprocess.run(
                    ["sg", "docker", "-c", "docker info"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                    timeout=6,
                    check=False,
                )
                if res.returncode == 0:
                    self.mode = "sg_docker"
                    return self.mode
            except Exception:
                pass

        self.mode = "unavailable"
        return self.mode

    def build_docker_cmd(self, docker_args: list[str]) -> tuple[list[str], str]:
        pretty = "docker " + " ".join(shlex.quote(a) for a in docker_args)
        if self.mode == "sg_docker":
            return ["sg", "docker", "-c", pretty], f"sg docker -c {shlex.quote(pretty)}"
        return ["docker", *docker_args], pretty

    def build_shell_cmd(self, raw_cmd: str) -> list[str]:
        if IS_WINDOWS:
            return ["cmd", "/c", raw_cmd]
        stripped = raw_cmd.lstrip()
        if self.mode == "sg_docker" and not stripped.startswith(("sudo ", "pkexec ", "sg ")):
            return ["sg", "docker", "-c", raw_cmd]
        return ["bash", "-lc", raw_cmd]

    def badge_text(self, container_count: int | None) -> str:
        if self.mode == "unavailable":
            return "Docker: Sin conexión"
        suffix = " (sg docker)" if self.mode == "sg_docker" else ""
        if container_count is not None:
            return f"Docker: Activo · {container_count} cont.{suffix}"
        return f"Docker: Activo{suffix}"

    def collect_stats(self) -> list[ContainerStat]:
        if self.mode == "unavailable":
            return []
        argv, _ = self.build_docker_cmd(
            [
                "stats",
                "--no-stream",
                "--format",
                "{{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}",
            ]
        )
        try:
            res = subprocess.run(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                text=True,
                timeout=6,
                check=False,
            )
            if res.returncode != 0:
                return []
            stats: list[ContainerStat] = []
            for line in res.stdout.strip().splitlines():
                parts = line.split("\t")
                if len(parts) < 4:
                    continue
                name = parts[0].strip()
                cpu_str = parts[1].strip()
                mem_used = parts[2].split("/")[0].strip()
                mem_pct = parts[3].strip()
                try:
                    cpu_num = float(cpu_str.rstrip("%"))
                except ValueError:
                    cpu_num = 0.0
                stats.append(
                    ContainerStat(
                        name=name,
                        short_name=name.replace("univalle_", ""),
                        cpu_str=cpu_str,
                        cpu_pct=cpu_num,
                        mem_used=mem_used,
                        mem_pct=mem_pct,
                    )
                )
            stats.sort(key=lambda s: s.short_name)
            return stats
        except Exception:
            return []

    def limit_jupyter_cmd(self) -> tuple[list[str], str]:
        """Limita CPU y RAM en caliente (cgroups v2) y muestra la inspección resultante."""
        raw = (
            "docker update --cpus 1.5 --memory 6g --memory-swap 8g univalle_jupyter && "
            "docker inspect --format 'Límites activos -> NanoCpus={{.HostConfig.NanoCpus}} | Memory={{.HostConfig.Memory}} bytes' univalle_jupyter"
        )
        return self.build_shell_cmd(raw), raw

    def restore_jupyter_cmd(self) -> tuple[list[str], str]:
        max_cpus = str(os.cpu_count() or 4)
        raw = (
            f"docker update --cpus {max_cpus} --memory 8g --memory-swap 8g univalle_jupyter && "
            "docker inspect --format 'Límites restaurados -> NanoCpus={{.HostConfig.NanoCpus}} | Memory={{.HostConfig.Memory}} bytes' univalle_jupyter"
        )
        return self.build_shell_cmd(raw), raw
