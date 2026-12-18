import { PoolClient } from 'pg';
import { getDbPool } from './db';

export type StressMechanism =
  | 'http_flood'
  | 'query_flood'
  | 'insert_flood'
  | 'lock_contention';

export interface MechanismConfig {
  concurrency: number;
  durationSec: number;
  batchSize: number;
  lockHoldMs: number;
}

export interface MechanismSnapshot {
  mechanism: StressMechanism;
  status: 'running' | 'idle';
  completedOps: number;
  rowsInserted: number;
  errors: number;
  avgLatencyMs: number;
  remainingSec: number;
  startedAt: string | null;
  config: MechanismConfig;
}

interface MechanismInternalState {
  mechanism: StressMechanism;
  status: 'running' | 'idle';
  completedOps: number;
  rowsInserted: number;
  errors: number;
  totalLatencyMs: number;
  startedAt: string | null;
  endsAt: number | null;
  config: MechanismConfig;
  runId: number;
  cancelled: boolean;
  abortController: AbortController | null;
  timeoutId: ReturnType<typeof setTimeout> | null;
  activeBackendPids: Set<number>;
}

type StressManagerStore = Record<StressMechanism, MechanismInternalState>;

declare global {
  // Almacén global para compartir trabajos activos entre todas las rutas API de Next.js
  // eslint-disable-next-line no-var
  var __stressManager: StressManagerStore | undefined;
}

const DEFAULT_CONFIGS: Record<StressMechanism, MechanismConfig> = {
  http_flood: { concurrency: 20, durationSec: 30, batchSize: 250, lockHoldMs: 2000 },
  query_flood: { concurrency: 10, durationSec: 30, batchSize: 250, lockHoldMs: 2000 },
  insert_flood: { concurrency: 8, durationSec: 30, batchSize: 250, lockHoldMs: 2000 },
  lock_contention: { concurrency: 12, durationSec: 30, batchSize: 250, lockHoldMs: 2000 },
};

function createInitialState(mechanism: StressMechanism): MechanismInternalState {
  return {
    mechanism,
    status: 'idle',
    completedOps: 0,
    rowsInserted: 0,
    errors: 0,
    totalLatencyMs: 0,
    startedAt: null,
    endsAt: null,
    config: { ...DEFAULT_CONFIGS[mechanism] },
    runId: 0,
    cancelled: false,
    abortController: null,
    timeoutId: null,
    activeBackendPids: new Set<number>(),
  };
}

function getStore(): StressManagerStore {
  if (!globalThis.__stressManager) {
    globalThis.__stressManager = {
      http_flood: createInitialState('http_flood'),
      query_flood: createInitialState('query_flood'),
      insert_flood: createInitialState('insert_flood'),
      lock_contention: createInitialState('lock_contention'),
    };
  }
  return globalThis.__stressManager;
}

function clampInt(value: unknown, min: number, max: number, fallback: number): number {
  const num = Number(value);
  if (!Number.isFinite(num)) return fallback;
  return Math.min(max, Math.max(min, Math.round(num)));
}

function toSnapshot(entry: MechanismInternalState): MechanismSnapshot {
  const remainingSec =
    entry.status === 'running' && entry.endsAt
      ? Math.max(0, Math.ceil((entry.endsAt - Date.now()) / 1000))
      : 0;
  const avgLatencyMs =
    entry.completedOps > 0
      ? Number((entry.totalLatencyMs / entry.completedOps).toFixed(2))
      : 0;

  return {
    mechanism: entry.mechanism,
    status: entry.status,
    completedOps: entry.completedOps,
    rowsInserted: entry.rowsInserted,
    errors: entry.errors,
    avgLatencyMs,
    remainingSec,
    startedAt: entry.startedAt,
    config: { ...entry.config },
  };
}

export function isValidMechanism(value: unknown): value is StressMechanism {
  return (
    value === 'http_flood' ||
    value === 'query_flood' ||
    value === 'insert_flood' ||
    value === 'lock_contention'
  );
}

export function getStressStatus(): MechanismSnapshot[] {
  const store = getStore();
  return (
    ['http_flood', 'query_flood', 'insert_flood', 'lock_contention'] as StressMechanism[]
  ).map((m) => toSnapshot(store[m]));
}

function isExpectedCancellationError(entry: MechanismInternalState, err: unknown): boolean {
  if (entry.cancelled) return true;
  if (err && typeof err === 'object') {
    const e = err as { name?: string; code?: string };
    // 57014 = query_canceled lanzado por pg_cancel_backend() al detener un bloqueo/consulta
    if (e.name === 'AbortError' || e.code === '57014') return true;
  }
  return false;
}

function trackClientPid(entry: MechanismInternalState, client: PoolClient): number | null {
  const pid = (client as unknown as { processID?: number }).processID;
  if (typeof pid === 'number' && pid > 0) {
    entry.activeBackendPids.add(pid);
    return pid;
  }
  return null;
}

function untrackClientPid(entry: MechanismInternalState, pid: number | null): void {
  if (pid !== null) {
    entry.activeBackendPids.delete(pid);
  }
}

export interface StartMechanismInput {
  mechanism: StressMechanism;
  concurrency?: number;
  durationSec?: number;
  batchSize?: number;
  lockHoldMs?: number;
}

export function startMechanism(input: StartMechanismInput): MechanismSnapshot {
  const store = getStore();
  const entry = store[input.mechanism];

  if (entry.status === 'running') {
    stopMechanism(input.mechanism);
  }

  const defaults = DEFAULT_CONFIGS[input.mechanism];
  // Limita la concurrencia por mecanismo para no agotar el pool (max: 60) ni bloquear /api/metrics
  const maxConcurrency = input.mechanism === 'http_flood' ? 60 : 45;

  const config: MechanismConfig = {
    concurrency: clampInt(input.concurrency, 1, maxConcurrency, defaults.concurrency),
    durationSec: clampInt(input.durationSec, 1, 600, defaults.durationSec),
    batchSize: clampInt(input.batchSize, 10, 2000, defaults.batchSize),
    lockHoldMs: clampInt(input.lockHoldMs, 200, 10000, defaults.lockHoldMs),
  };

  entry.runId += 1;
  const currentRunId = entry.runId;
  entry.cancelled = false;
  entry.status = 'running';
  entry.completedOps = 0;
  entry.rowsInserted = 0;
  entry.errors = 0;
  entry.totalLatencyMs = 0;
  entry.startedAt = new Date().toISOString();
  entry.endsAt = Date.now() + config.durationSec * 1000;
  entry.config = config;
  entry.activeBackendPids.clear();

  const abortController = new AbortController();
  entry.abortController = abortController;

  entry.timeoutId = setTimeout(() => {
    if (entry.runId === currentRunId) {
      stopMechanism(input.mechanism);
    }
  }, config.durationSec * 1000);

  const workers: Promise<void>[] = [];
  for (let i = 0; i < config.concurrency; i++) {
    workers.push(runWorkerLoop(entry, currentRunId, i, abortController.signal));
  }

  Promise.allSettled(workers).then(() => {
    if (entry.runId === currentRunId) {
      entry.status = 'idle';
      entry.endsAt = null;
      if (entry.timeoutId) {
        clearTimeout(entry.timeoutId);
        entry.timeoutId = null;
      }
    }
  });

  return toSnapshot(entry);
}

export function stopMechanism(target: StressMechanism | 'all'): MechanismSnapshot[] {
  const store = getStore();
  const list: StressMechanism[] =
    target === 'all'
      ? ['http_flood', 'query_flood', 'insert_flood', 'lock_contention']
      : [target];

  for (const mechanism of list) {
    const entry = store[mechanism];
    entry.cancelled = true;
    entry.status = 'idle';
    entry.endsAt = null;

    if (entry.timeoutId) {
      clearTimeout(entry.timeoutId);
      entry.timeoutId = null;
    }
    if (entry.abortController) {
      entry.abortController.abort();
      entry.abortController = null;
    }

    // Cancela en PostgreSQL cualquier worker bloqueado en FOR UPDATE o pg_sleep para liberar locks al instante
    if (entry.activeBackendPids.size > 0) {
      const pids = Array.from(entry.activeBackendPids);
      entry.activeBackendPids.clear();
      getDbPool()
        .query(
          'SELECT pg_cancel_backend(pid) FROM unnest($1::int[]) AS pid WHERE pid <> pg_backend_pid()',
          [pids]
        )
        .catch(() => {});
    }
  }

  return getStressStatus();
}

async function runWorkerLoop(
  entry: MechanismInternalState,
  runId: number,
  workerIdx: number,
  signal: AbortSignal
): Promise<void> {
  while (!entry.cancelled && entry.runId === runId && entry.endsAt && Date.now() < entry.endsAt) {
    switch (entry.mechanism) {
      case 'http_flood':
        await executeHttpFloodStep(entry, runId, signal);
        break;
      case 'query_flood':
        await executeQueryFloodStep(entry, runId);
        break;
      case 'insert_flood':
        await executeInsertFloodStep(entry, runId, workerIdx);
        break;
      case 'lock_contention':
        await executeLockContentionStep(entry, runId);
        break;
    }
  }
}

/**
 * HTTP Flood: envía peticiones concurrentes reales contra /api/stress/http-target,
 * saturando el event loop de Node.js (SHA-256 + ordenamiento JSON) y el socket loopback.
 */
async function executeHttpFloodStep(
  entry: MechanismInternalState,
  runId: number,
  signal: AbortSignal
): Promise<void> {
  const port = process.env.PORT || '3000';
  const start = performance.now();
  try {
    const res = await fetch(`http://127.0.0.1:${port}/api/stress/http-target`, {
      method: 'GET',
      signal,
      cache: 'no-store',
    });
    await res.json();
    if (!res.ok) {
      if (entry.runId === runId && !entry.cancelled) entry.errors += 1;
      return;
    }
    const elapsed = performance.now() - start;
    if (entry.runId === runId && !entry.cancelled) {
      entry.completedOps += 1;
      entry.totalLatencyMs += elapsed;
    }
  } catch (err) {
    if (!isExpectedCancellationError(entry, err) && entry.runId === runId) {
      entry.errors += 1;
    }
  }
}

/**
 * Query Flood: ejecuta consultas analíticas pesadas con JOIN de 3 tablas,
 * agregaciones y CROSS JOIN generate_series para exigir CPU en los procesos postgres.
 */
async function executeQueryFloodStep(
  entry: MechanismInternalState,
  runId: number
): Promise<void> {
  const pool = getDbPool();
  const start = performance.now();
  let client: PoolClient | null = null;
  let pid: number | null = null;

  try {
    client = await pool.connect();
    pid = trackClientPid(entry, client);

    await client.query(`
      SELECT
        p.category,
        o.status,
        COUNT(oi.id) AS item_count,
        SUM(oi.quantity * oi.unit_price) AS gross_revenue,
        AVG(oi.unit_price) AS avg_unit_price,
        SUM(LN(oi.quantity + p.price + gs.n)) AS cpu_burn_score
      FROM stress_orders o
      JOIN stress_order_items oi ON oi.order_id = o.id
      JOIN stress_products p ON p.id = oi.product_id
      CROSS JOIN generate_series(1, 12) AS gs(n)
      WHERE o.total > 20 AND p.stock >= 10
      GROUP BY p.category, o.status
      HAVING COUNT(oi.id) > 5
      ORDER BY gross_revenue DESC, avg_unit_price DESC;
    `);

    const elapsed = performance.now() - start;
    if (entry.runId === runId && !entry.cancelled) {
      entry.completedOps += 1;
      entry.totalLatencyMs += elapsed;
    }
  } catch (err) {
    if (!isExpectedCancellationError(entry, err) && entry.runId === runId) {
      entry.errors += 1;
    }
  } finally {
    untrackClientPid(entry, pid);
    if (client) client.release();
  }
}

/**
 * Insert Flood: inserta lotes transaccionales con UNNEST en stress_orders,
 * presionando el Write-Ahead Log (WAL) y las operaciones de escritura en disco (I/O).
 */
async function executeInsertFloodStep(
  entry: MechanismInternalState,
  runId: number,
  workerIdx: number
): Promise<void> {
  const pool = getDbPool();
  const batchSize = entry.config.batchSize;
  const start = performance.now();
  let client: PoolClient | null = null;
  let pid: number | null = null;

  const names = new Array<string>(batchSize);
  const statuses = new Array<string>(batchSize);
  const totals = new Array<number>(batchSize);
  const ts = Date.now();
  const statusPalette = ['PAID', 'PROCESSING', 'PENDING'];

  for (let i = 0; i < batchSize; i++) {
    names[i] = `STRESS_FLOOD_W${workerIdx}_${ts}_${i}`;
    statuses[i] = statusPalette[i % statusPalette.length];
    totals[i] = Number((25 + ((i * 19 + workerIdx * 7) % 950) + 0.49).toFixed(2));
  }

  try {
    client = await pool.connect();
    pid = trackClientPid(entry, client);

    await client.query('BEGIN');
    await client.query(
      `
      INSERT INTO stress_orders (customer_name, status, total, created_at)
      SELECT u.n, u.s, u.t, NOW()
      FROM UNNEST($1::varchar[], $2::varchar[], $3::numeric[]) AS u(n, s, t);
      `,
      [names, statuses, totals]
    );
    await client.query('COMMIT');

    const elapsed = performance.now() - start;
    if (entry.runId === runId && !entry.cancelled) {
      entry.completedOps += 1;
      entry.rowsInserted += batchSize;
      entry.totalLatencyMs += elapsed;
    }
  } catch (err) {
    if (client) {
      await client.query('ROLLBACK').catch(() => {});
    }
    if (!isExpectedCancellationError(entry, err) && entry.runId === runId) {
      entry.errors += 1;
    }
  } finally {
    untrackClientPid(entry, pid);
    if (client) client.release();
  }
}

/**
 * Lock Contention: serializa transacciones sobre la fila id = 1 usando FOR UPDATE
 * y pg_sleep(), provocando esperas visibles en pg_locks (granted = false) y pg_stat_activity.
 */
async function executeLockContentionStep(
  entry: MechanismInternalState,
  runId: number
): Promise<void> {
  const pool = getDbPool();
  const holdSeconds = Math.max(0.1, entry.config.lockHoldMs / 1000);
  const start = performance.now();
  let client: PoolClient | null = null;
  let pid: number | null = null;

  try {
    client = await pool.connect();
    pid = trackClientPid(entry, client);

    await client.query('BEGIN');
    await client.query('SELECT * FROM stress_inventory_locks WHERE id = 1 FOR UPDATE');
    await client.query('SELECT pg_sleep($1)', [holdSeconds]);
    await client.query(
      'UPDATE stress_inventory_locks SET counter = counter + 1, updated_at = NOW() WHERE id = 1'
    );
    await client.query('COMMIT');

    const elapsed = performance.now() - start;
    if (entry.runId === runId && !entry.cancelled) {
      entry.completedOps += 1;
      entry.totalLatencyMs += elapsed;
    }
  } catch (err) {
    if (client) {
      await client.query('ROLLBACK').catch(() => {});
    }
    if (!isExpectedCancellationError(entry, err) && entry.runId === runId) {
      entry.errors += 1;
    }
  } finally {
    untrackClientPid(entry, pid);
    if (client) client.release();
  }
}
