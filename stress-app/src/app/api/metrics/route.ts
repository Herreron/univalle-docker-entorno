import os from 'os';
import { NextResponse } from 'next/server';
import { ensureStressSchema, getDbPool } from '@/lib/db';
import { getStressStatus } from '@/lib/stressManager';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

interface CpuSample {
  idle: number;
  total: number;
  ts: number;
}

declare global {
  // Muestra previa de os.cpus() para calcular el porcentaje delta real de CPU
  // eslint-disable-next-line no-var
  var __prevCpuSample: CpuSample | undefined;
  // eslint-disable-next-line no-var
  var __lastCpuPct: number | undefined;
}

function readCpuTotals(): CpuSample {
  const cpus = os.cpus();
  let idle = 0;
  let total = 0;
  for (const cpu of cpus) {
    idle += cpu.times.idle;
    total +=
      cpu.times.user +
      cpu.times.nice +
      cpu.times.sys +
      cpu.times.idle +
      cpu.times.irq;
  }
  return { idle, total, ts: Date.now() };
}

async function computeCpuPercent(): Promise<number> {
  if (!globalThis.__prevCpuSample) {
    const sampleA = readCpuTotals();
    await new Promise((resolve) => setTimeout(resolve, 80));
    const sampleB = readCpuTotals();
    globalThis.__prevCpuSample = sampleB;

    const deltaTotal = sampleB.total - sampleA.total;
    const deltaIdle = sampleB.idle - sampleA.idle;
    const pct =
      deltaTotal > 0
        ? Math.min(100, Math.max(0, (1 - deltaIdle / deltaTotal) * 100))
        : 0;
    globalThis.__lastCpuPct = Number(pct.toFixed(1));
    return globalThis.__lastCpuPct;
  }

  const prev = globalThis.__prevCpuSample;
  const now = Date.now();
  if (now - prev.ts < 200 && typeof globalThis.__lastCpuPct === 'number') {
    return globalThis.__lastCpuPct;
  }

  const current = readCpuTotals();
  const deltaTotal = current.total - prev.total;
  const deltaIdle = current.idle - prev.idle;
  globalThis.__prevCpuSample = current;

  if (deltaTotal <= 0) {
    return globalThis.__lastCpuPct ?? 0;
  }

  const pct = Math.min(100, Math.max(0, (1 - deltaIdle / deltaTotal) * 100));
  globalThis.__lastCpuPct = Number(pct.toFixed(1));
  return globalThis.__lastCpuPct;
}

/**
 * GET /api/metrics
 * Consolida CPU% (delta de os.cpus()), RAM del sistema + RSS de Node.js,
 * actividad de PostgreSQL (pg_stat_activity / pg_locks) y estado del StressManager.
 */
export async function GET() {
  try {
    await ensureStressSchema();
    const pool = getDbPool();

    const [cpuPercent, pgRes] = await Promise.all([
      computeCpuPercent(),
      pool.query<{
        total_connections: number;
        active_connections: number;
        idle_connections: number;
        lock_waits: number;
        ungranted_locks: number;
        stress_orders_count: number;
        lock_counter: number;
      }>(`
        SELECT
          (SELECT COUNT(*)::int FROM pg_stat_activity WHERE datname = current_database()) AS total_connections,
          (SELECT COUNT(*)::int FROM pg_stat_activity WHERE datname = current_database() AND state = 'active') AS active_connections,
          (SELECT COUNT(*)::int FROM pg_stat_activity WHERE datname = current_database() AND state = 'idle') AS idle_connections,
          (SELECT COUNT(*)::int FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock') AS lock_waits,
          (SELECT COUNT(*)::int FROM pg_locks WHERE NOT granted) AS ungranted_locks,
          (SELECT COUNT(*)::int FROM stress_orders) AS stress_orders_count,
          (SELECT COALESCE(counter, 0)::int FROM stress_inventory_locks WHERE id = 1) AS lock_counter;
      `),
    ]);

    const totalMemBytes = os.totalmem();
    const freeMemBytes = os.freemem();
    const usedMemBytes = Math.max(0, totalMemBytes - freeMemBytes);
    const ramPercent = Number(((usedMemBytes / totalMemBytes) * 100).toFixed(1));
    const totalMemGb = Number((totalMemBytes / 1024 ** 3).toFixed(2));
    const usedMemGb = Number((usedMemBytes / 1024 ** 3).toFixed(2));
    const nodeRssMb = Number((process.memoryUsage().rss / 1024 ** 2).toFixed(1));

    const mechanisms = getStressStatus();
    const totalOps = mechanisms.reduce((acc, m) => acc + m.completedOps, 0);
    const weightedLatency = mechanisms.reduce(
      (acc, m) => acc + m.avgLatencyMs * m.completedOps,
      0
    );
    const globalAvgLatencyMs =
      totalOps > 0 ? Number((weightedLatency / totalOps).toFixed(2)) : 0;

    const pg = pgRes.rows[0];
    return NextResponse.json({
      timestamp: new Date().toISOString(),
      system: {
        cpuPercent,
        cpuCores: os.cpus().length,
        ramPercent,
        usedMemGb,
        totalMemGb,
        nodeRssMb,
      },
      postgres: {
        totalConnections: pg.total_connections,
        activeConnections: pg.active_connections,
        idleConnections: pg.idle_connections,
        lockWaits: pg.lock_waits,
        ungrantedLocks: pg.ungranted_locks,
        stressOrdersCount: pg.stress_orders_count,
        lockCounter: pg.lock_counter,
      },
      globalAvgLatencyMs,
      mechanisms,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Metrics query failed';
    return NextResponse.json({ error: message }, { status: 500 });
  }
}
