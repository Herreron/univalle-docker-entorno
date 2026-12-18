import { NextResponse } from 'next/server';
import { ensureStressSchema, getDbPool } from '@/lib/db';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

/**
 * GET /api/health
 * Verifica conectividad con PostgreSQL y confirma la inicialización del esquema StressLab.
 */
export async function GET() {
  try {
    await ensureStressSchema();
    const pool = getDbPool();
    const res = await pool.query<{
      server_time: string;
      database_name: string;
      products_count: number;
      orders_count: number;
    }>(`
      SELECT
        NOW()::text AS server_time,
        current_database() AS database_name,
        (SELECT COUNT(*)::int FROM stress_products) AS products_count,
        (SELECT COUNT(*)::int FROM stress_orders) AS orders_count;
    `);

    const row = res.rows[0];
    return NextResponse.json({
      status: 'ok',
      service: 'univalle-stress-app',
      database: {
        connected: true,
        name: row.database_name,
        serverTime: row.server_time,
        productsCount: row.products_count,
        ordersCount: row.orders_count,
      },
      timestamp: new Date().toISOString(),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Unknown database error';
    return NextResponse.json(
      {
        status: 'error',
        service: 'univalle-stress-app',
        database: { connected: false, error: message },
        timestamp: new Date().toISOString(),
      },
      { status: 500 }
    );
  }
}
