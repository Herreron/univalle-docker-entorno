'use client';

import { useCallback, useEffect, useState } from 'react';

type StressMechanism =
  | 'http_flood'
  | 'query_flood'
  | 'insert_flood'
  | 'lock_contention';

interface MechanismSnapshot {
  mechanism: StressMechanism;
  status: 'running' | 'idle';
  completedOps: number;
  rowsInserted: number;
  errors: number;
  avgLatencyMs: number;
  remainingSec: number;
  startedAt: string | null;
}

interface MetricsResponse {
  timestamp: string;
  system: {
    cpuPercent: number;
    cpuCores: number;
    ramPercent: number;
    usedMemGb: number;
    totalMemGb: number;
    nodeRssMb: number;
  };
  postgres: {
    totalConnections: number;
    activeConnections: number;
    idleConnections: number;
    lockWaits: number;
    ungrantedLocks: number;
    stressOrdersCount: number;
    lockCounter: number;
  };
  globalAvgLatencyMs: number;
  mechanisms: MechanismSnapshot[];
}

interface MechanismFormState {
  concurrency: number;
  durationSec: number;
  batchSize: number;
  lockHoldMs: number;
}

interface MechanismMeta {
  id: StressMechanism;
  title: string;
  subtitle: string;
  saturates: string;
  observe: string;
  extraField?: 'batchSize' | 'lockHoldMs';
}

const MECHANISM_METADATA: MechanismMeta[] = [
  {
    id: 'http_flood',
    title: 'HTTP Flood',
    subtitle: 'Tráfico concurrente hacia /api/stress/http-target',
    saturates: 'Event Loop de Node.js (SHA-256 + JSON) y sockets loopback.',
    observe: 'CPU del proceso node server.js en htop y latencia HTTP.',
  },
  {
    id: 'query_flood',
    title: 'Query Flood',
    subtitle: 'Consultas analíticas pesadas con JOIN y generate_series',
    saturates: 'CPU de los workers de PostgreSQL y buffers de memoria.',
    observe: 'Procesos postgres en htop y state = active en pg_stat_activity.',
  },
  {
    id: 'insert_flood',
    title: 'Insert Flood',
    subtitle: 'Inserciones masivas por lotes (UNNEST) en stress_orders',
    saturates: 'I/O de disco y Write-Ahead Log (WAL) de PostgreSQL.',
    observe: 'Crecimiento de filas en stress_orders y escritura WAL/disco.',
    extraField: 'batchSize',
  },
  {
    id: 'lock_contention',
    title: 'Lock Contention',
    subtitle: 'Transacciones FOR UPDATE + pg_sleep sobre fila id = 1',
    saturates: 'Cola de bloqueos exclusivos por fila en PostgreSQL.',
    observe: 'pg_locks (granted = false) y wait_event_type = Lock en pg_stat_activity.',
    extraField: 'lockHoldMs',
  },
];

const INITIAL_FORMS: Record<StressMechanism, MechanismFormState> = {
  http_flood: { concurrency: 20, durationSec: 30, batchSize: 250, lockHoldMs: 2000 },
  query_flood: { concurrency: 10, durationSec: 30, batchSize: 250, lockHoldMs: 2000 },
  insert_flood: { concurrency: 8, durationSec: 30, batchSize: 250, lockHoldMs: 2000 },
  lock_contention: { concurrency: 12, durationSec: 30, batchSize: 250, lockHoldMs: 2000 },
};

function getBarClass(pct: number): string {
  if (pct >= 80) return 'bar-fill crit';
  if (pct >= 55) return 'bar-fill warn';
  return 'bar-fill';
}

export default function StressLabPage() {
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [forms, setForms] = useState<Record<StressMechanism, MechanismFormState>>(INITIAL_FORMS);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ text: string; isError: boolean } | null>(null);

  const fetchMetrics = useCallback(async () => {
    try {
      const res = await fetch('/api/metrics', { cache: 'no-store' });
      if (!res.ok) return;
      const data = (await res.json()) as MetricsResponse;
      setMetrics(data);
    } catch {
      // Mantiene la última lectura visible si hay saturación momentánea
    }
  }, []);

  useEffect(() => {
    fetchMetrics();
    const timer = setInterval(fetchMetrics, 1500);
    return () => clearInterval(timer);
  }, [fetchMetrics]);

  const updateField = (
    mechanism: StressMechanism,
    field: keyof MechanismFormState,
    rawValue: string
  ) => {
    const parsed = Number(rawValue);
    setForms((prev) => ({
      ...prev,
      [mechanism]: {
        ...prev[mechanism],
        [field]: Number.isFinite(parsed) ? parsed : 1,
      },
    }));
  };

  const handleToggleMechanism = async (
    mechanism: StressMechanism,
    currentlyRunning: boolean
  ) => {
    setBusyAction(mechanism);
    setFeedback(null);
    try {
      if (currentlyRunning) {
        const res = await fetch('/api/stress/stop', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ mechanism }),
        });
        if (!res.ok) throw new Error('No se pudo detener el mecanismo.');
        setFeedback({ text: `Mecanismo ${mechanism} detenido.`, isError: false });
      } else {
        const cfg = forms[mechanism];
        const res = await fetch('/api/stress/start', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            mechanism,
            concurrency: cfg.concurrency,
            durationSec: cfg.durationSec,
            batchSize: cfg.batchSize,
            lockHoldMs: cfg.lockHoldMs,
          }),
        });
        const payload = (await res.json()) as { ok?: boolean; error?: string };
        if (!res.ok || !payload.ok) {
          throw new Error(payload.error || 'No se pudo iniciar el mecanismo.');
        }
        setFeedback({ text: `Mecanismo ${mechanism} iniciado.`, isError: false });
      }
      await fetchMetrics();
    } catch (err) {
      setFeedback({
        text: err instanceof Error ? err.message : 'Error ejecutando operación.',
        isError: true,
      });
    } finally {
      setBusyAction(null);
    }
  };

  const handleStopAll = async (withCleanup: boolean) => {
    setBusyAction(withCleanup ? 'cleanup' : 'stop_all');
    setFeedback(null);
    try {
      await fetch('/api/stress/stop', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mechanism: 'all' }),
      });

      if (withCleanup) {
        const cleanRes = await fetch('/api/stress/cleanup', { method: 'POST' });
        const cleanJson = (await cleanRes.json()) as {
          ok?: boolean;
          deletedRows?: number;
          remainingOrders?: number;
          error?: string;
        };
        if (!cleanRes.ok || !cleanJson.ok) {
          throw new Error(cleanJson.error || 'Error limpiando la BD de prueba.');
        }
        setFeedback({
          text: `Todo detenido. Se eliminaron ${cleanJson.deletedRows ?? 0} filas masivas (órdenes base restantes: ${cleanJson.remainingOrders ?? 0}).`,
          isError: false,
        });
      } else {
        setFeedback({ text: 'Todos los mecanismos fueron detenidos.', isError: false });
      }
      await fetchMetrics();
    } catch (err) {
      setFeedback({
        text: err instanceof Error ? err.message : 'Error al detener o limpiar.',
        isError: true,
      });
    } finally {
      setBusyAction(null);
    }
  };

  const getMechanismSnapshot = (id: StressMechanism): MechanismSnapshot => {
    const found = metrics?.mechanisms.find((m) => m.mechanism === id);
    return (
      found ?? {
        mechanism: id,
        status: 'idle',
        completedOps: 0,
        rowsInserted: 0,
        errors: 0,
        avgLatencyMs: 0,
        remainingSec: 0,
        startedAt: null,
      }
    );
  };

  const cpuPct = metrics?.system.cpuPercent ?? 0;
  const ramPct = metrics?.system.ramPercent ?? 0;
  const lockWaits = metrics?.postgres.lockWaits ?? 0;
  const ungrantedLocks = metrics?.postgres.ungrantedLocks ?? 0;

  return (
    <div className="container">
      <header className="header">
        <div>
          <div className="header-kicker">
            Universidad del Valle — Sede Tuluá · Sistemas Operativos
          </div>
          <h1>Univalle StressLab — Simulador E-Commerce bajo Estrés</h1>
          <p className="header-sub">
            Generador controlado de carga sobre Node.js Event Loop, CPU, I/O WAL y bloqueos en PostgreSQL.
          </p>
        </div>

        <div className="header-actions">
          <span className="poll-indicator">
            Refresco: 1.5s {metrics ? `· ${new Date(metrics.timestamp).toLocaleTimeString()}` : ''}
          </span>
          <button
            type="button"
            className="btn btn-warning"
            disabled={busyAction !== null}
            onClick={() => handleStopAll(false)}
          >
            Detener Todo
          </button>
          <button
            type="button"
            className="btn btn-danger"
            disabled={busyAction !== null}
            onClick={() => handleStopAll(true)}
          >
            {busyAction === 'cleanup' ? 'Limpiando...' : 'Detener Todo + Limpiar BD de prueba'}
          </button>
        </div>
      </header>

      {feedback && (
        <div className={`banner ${feedback.isError ? 'error' : ''}`}>
          <span>{feedback.text}</span>
          <button
            type="button"
            className="banner-close"
            aria-label="Cerrar aviso"
            onClick={() => setFeedback(null)}
          >
            ✕
          </button>
        </div>
      )}

      <h2 className="section-title">Métricas del Sistema y PostgreSQL en Tiempo Real</h2>
      <section className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">CPU del Sistema</div>
          <div className="kpi-value">{cpuPct.toFixed(1)}%</div>
          <div className="bar-track">
            <div className={getBarClass(cpuPct)} style={{ width: `${Math.min(100, cpuPct)}%` }} />
          </div>
          <div className="kpi-sub">Núcleos lógicos: {metrics?.system.cpuCores ?? '—'}</div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">Memoria RAM</div>
          <div className="kpi-value">{ramPct.toFixed(1)}%</div>
          <div className="bar-track">
            <div className={getBarClass(ramPct)} style={{ width: `${Math.min(100, ramPct)}%` }} />
          </div>
          <div className="kpi-sub">
            {metrics
              ? `${metrics.system.usedMemGb} / ${metrics.system.totalMemGb} GB · Node RSS ${metrics.system.nodeRssMb} MB`
              : 'Cargando...'}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">Conexiones Activas PG</div>
          <div className="kpi-value">
            {metrics ? metrics.postgres.activeConnections : '—'}
          </div>
          <div className="kpi-sub">
            {metrics
              ? `Totales: ${metrics.postgres.totalConnections} · Idle: ${metrics.postgres.idleConnections} · Órdenes: ${metrics.postgres.stressOrdersCount.toLocaleString()}`
              : 'Cargando...'}
          </div>
        </div>

        <div className={`kpi-card ${lockWaits > 0 || ungrantedLocks > 0 ? 'alert' : ''}`}>
          <div className="kpi-label">Lock Waits Activos</div>
          <div className="kpi-value">{lockWaits}</div>
          <div className="kpi-sub">
            pg_locks (NOT granted): {ungrantedLocks} · Contador id=1:{' '}
            {metrics?.postgres.lockCounter ?? 0}
          </div>
        </div>

        <div className="kpi-card">
          <div className="kpi-label">Latencia Promedio</div>
          <div className="kpi-value">
            {metrics ? `${metrics.globalAvgLatencyMs.toFixed(1)} ms` : '—'}
          </div>
          <div className="kpi-sub">Promedio ponderado de operaciones completadas</div>
        </div>
      </section>

      <h2 className="section-title">Mecanismos de Estrés Controlado</h2>
      <section className="mechanisms-grid">
        {MECHANISM_METADATA.map((meta) => {
          const snap = getMechanismSnapshot(meta.id);
          const isRunning = snap.status === 'running';
          const form = forms[meta.id];

          return (
            <article
              key={meta.id}
              className={`mech-card ${isRunning ? 'running' : ''}`}
            >
              <div className="mech-head">
                <div>
                  <div className="mech-title">{meta.title}</div>
                  <div className="mech-tag">{meta.subtitle}</div>
                </div>
                <span className={`badge ${isRunning ? 'badge-running' : 'badge-idle'}`}>
                  <span className="dot" />
                  {isRunning ? `ACTIVO (${snap.remainingSec}s)` : 'INACTIVO'}
                </span>
              </div>

              <div className="mech-desc">
                <div>
                  <strong>Satura:</strong> {meta.saturates}
                </div>
                <div>
                  <strong>Observar:</strong> {meta.observe}
                </div>
              </div>

              <div className="params-grid">
                <div className="field">
                  <label htmlFor={`${meta.id}-concurrency`}>Conexiones</label>
                  <input
                    id={`${meta.id}-concurrency`}
                    type="number"
                    min={1}
                    max={meta.id === 'http_flood' ? 60 : 45}
                    disabled={isRunning}
                    value={form.concurrency}
                    onChange={(e) => updateField(meta.id, 'concurrency', e.target.value)}
                  />
                </div>

                <div className="field">
                  <label htmlFor={`${meta.id}-duration`}>Duración (s)</label>
                  <input
                    id={`${meta.id}-duration`}
                    type="number"
                    min={1}
                    max={600}
                    disabled={isRunning}
                    value={form.durationSec}
                    onChange={(e) => updateField(meta.id, 'durationSec', e.target.value)}
                  />
                </div>

                {meta.extraField === 'batchSize' && (
                  <div className="field">
                    <label htmlFor={`${meta.id}-batch`}>Tamaño de lote</label>
                    <input
                      id={`${meta.id}-batch`}
                      type="number"
                      min={10}
                      max={2000}
                      disabled={isRunning}
                      value={form.batchSize}
                      onChange={(e) => updateField(meta.id, 'batchSize', e.target.value)}
                    />
                  </div>
                )}

                {meta.extraField === 'lockHoldMs' && (
                  <div className="field">
                    <label htmlFor={`${meta.id}-lockhold`}>Tiempo bloqueo (ms)</label>
                    <input
                      id={`${meta.id}-lockhold`}
                      type="number"
                      min={200}
                      max={10000}
                      step={100}
                      disabled={isRunning}
                      value={form.lockHoldMs}
                      onChange={(e) => updateField(meta.id, 'lockHoldMs', e.target.value)}
                    />
                  </div>
                )}
              </div>

              <div className="stats-row">
                <div className="stat-item">
                  <span className="stat-label">Operaciones</span>
                  <span className="stat-val">{snap.completedOps.toLocaleString()}</span>
                </div>
                <div className="stat-item">
                  <span className="stat-label">Latencia Prom.</span>
                  <span className="stat-val">{snap.avgLatencyMs.toFixed(1)} ms</span>
                </div>
                <div className="stat-item">
                  <span className="stat-label">Errores</span>
                  <span className={`stat-val ${snap.errors > 0 ? 'err' : ''}`}>
                    {snap.errors}
                  </span>
                </div>
              </div>

              <div className="mech-footer">
                <span className="mech-extra">
                  {meta.id === 'insert_flood'
                    ? `Filas insertadas: ${snap.rowsInserted.toLocaleString()}`
                    : snap.startedAt
                    ? `Inicio: ${new Date(snap.startedAt).toLocaleTimeString()}`
                    : 'Listo para ejecutar'}
                </span>
                <button
                  type="button"
                  className={`btn ${isRunning ? 'btn-danger' : 'btn-primary'}`}
                  disabled={busyAction === meta.id}
                  onClick={() => handleToggleMechanism(meta.id, isRunning)}
                >
                  {busyAction === meta.id
                    ? 'Procesando...'
                    : isRunning
                    ? 'Detener'
                    : 'Iniciar'}
                </button>
              </div>
            </article>
          );
        })}
      </section>

      <footer className="footer">
        <div>Universidad del Valle — Sede Tuluá · Sistemas Operativos</div>
        <div className="footer-members">
          <span>Juan Esteban Herrera Jaramillo (2569084)</span>
          <span>Juan Camilo Bolaños Riascos (2569260)</span>
          <span>Miguel Ángel Marín Romero (2477008)</span>
        </div>
      </footer>
    </div>
  );
}
