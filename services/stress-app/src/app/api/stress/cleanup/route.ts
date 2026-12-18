import { NextResponse } from 'next/server';
import { ensureStressSchema, getDbPool } from '@/lib/db';
import { stopMechanism } from '@/lib/stressManager';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

/**
 * POST /api/stress/cleanup
 * Detiene insert_flood si está activo y elimina únicamente las órdenes masivas
 * creadas por la prueba (STRESS_FLOOD_%), preservando el dataset semilla base y `integrantes`.
 */
export async function POST() {
  try {
    stopMechanism('insert_flood');
    await new Promise((resolve) => setTimeout(resolve, 100));

    await ensureStressSchema();
    const pool = getDbPool();

    const delRes = await pool.query(
      "DELETE FROM stress_orders WHERE customer_name LIKE 'STRESS_FLOOD_%'"
    );
    const remRes = await pool.query<{ count: number }>(
      'SELECT COUNT(*)::int AS count FROM stress_orders'
    );

    return NextResponse.json({
      ok: true,
      deletedRows: delRes.rowCount ?? 0,
      remainingOrders: remRes.rows[0].count,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Cleanup failed';
    return NextResponse.json({ ok: false, error: message }, { status: 500 });
  }
}
