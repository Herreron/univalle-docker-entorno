"""
Modelo de escenas y mecanismos de estrés (MVC).
Define los datos inmutables de las 6 escenas (E2/E5) y los 4 mecanismos de StressLab.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SceneSpec:
    index: int
    code: str
    title: str
    subtitle: str
    default_samples: int
    actions: tuple[str, ...]


@dataclass(frozen=True)
class MechanismMeta:
    key: str
    title: str
    tag: str
    default_conc: int
    default_dur: int
    max_conc: int
    extra_param: str | None = None  # "batchSize" | "lockHoldMs" | None
    extra_label: str = ""
    default_extra: int = 0
    min_extra: int = 0
    max_extra: int = 0


SCENES: tuple[SceneSpec, ...] = (
    SceneSpec(
        index=1,
        code="01_baseline",
        title="Presentación y estado en reposo",
        subtitle="Línea base sin carga artificial",
        default_samples=30,
        actions=("pg_diag", "htop", "tab_portal", "tab_monitor"),
    ),
    SceneSpec(
        index=2,
        code="02_web_stress",
        title="Solo app web: HTTP/Query/Insert/Lock",
        subtitle="Estrés controlado desde StressLab (:3001)",
        default_samples=30,
        actions=("pg_diag", "stop_web", "cleanup_db", "htop", "tab_pgadmin"),
    ),
    SceneSpec(
        index=3,
        code="03_ai_stress",
        title="Solo entrenamiento IA en JupyterLab",
        subtitle="Red convolucional PyTorch en CPU",
        default_samples=30,
        actions=("tab_jupyter", "stop_web", "htop"),
    ),
    SceneSpec(
        index=4,
        code="04_simultaneo",
        title="Carga web + IA al mismo tiempo",
        subtitle="Competencia crítica por CPU, RAM e I/O",
        default_samples=60,
        actions=("tab_jupyter", "pg_diag", "stop_web", "htop"),
    ),
    SceneSpec(
        index=5,
        code="05_optimizacion",
        title="docker update y renice",
        subtitle="Mitigación con cgroups v2 y prioridades",
        default_samples=30,
        actions=("limit_jupyter", "tab_jupyter", "stop_web", "htop"),
    ),
    SceneSpec(
        index=6,
        code="06_recuperacion",
        title="Detención, limpieza y vuelta al reposo",
        subtitle="Liberación de locks y limpieza de BD",
        default_samples=30,
        actions=("stop_web", "cleanup_db", "pg_diag", "restore_jupyter", "htop"),
    ),
)


MECHANISMS: tuple[MechanismMeta, ...] = (
    MechanismMeta(
        key="http_flood",
        title="HTTP Flood",
        tag="Node Event Loop + SHA-256",
        default_conc=20,
        default_dur=30,
        max_conc=60,
    ),
    MechanismMeta(
        key="query_flood",
        title="Query Flood",
        tag="PostgreSQL CPU (JOIN + series)",
        default_conc=10,
        default_dur=30,
        max_conc=45,
    ),
    MechanismMeta(
        key="insert_flood",
        title="Insert Flood",
        tag="WAL & Disco I/O (UNNEST)",
        default_conc=8,
        default_dur=30,
        max_conc=45,
        extra_param="batchSize",
        extra_label="Lote",
        default_extra=250,
        min_extra=10,
        max_extra=2000,
    ),
    MechanismMeta(
        key="lock_contention",
        title="Lock Contention",
        tag="FOR UPDATE + pg_sleep (id=1)",
        default_conc=12,
        default_dur=30,
        max_conc=45,
        extra_param="lockHoldMs",
        extra_label="Lock ms",
        default_extra=2000,
        min_extra=200,
        max_extra=10000,
    ),
)
