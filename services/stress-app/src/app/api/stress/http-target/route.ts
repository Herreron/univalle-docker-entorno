import crypto from 'crypto';
import { NextResponse } from 'next/server';
import { ensureStressSchema, getDbPool } from '@/lib/db';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

/**
 * GET /api/stress/http-target
 * Endpoint objetivo de http_flood: combina cómputo CPU-bound en el event loop de Node.js
 * (hashes SHA-256 repetidos + ordenamiento/serialización JSON) con una consulta rápida a PostgreSQL.
 */
export async function GET() {
  const started = performance.now();
  try {
    await ensureStressSchema();

    // Carga CPU en Node.js: cadena de 1,500 hashes SHA-256
    let digest = 'univalle-stress-seed';
    for (let i = 0; i < 1500; i++) {
      digest = crypto.createHash('sha256').update(digest).digest('hex');
    }

    // Trabajo de memoria y CPU sobre V8: ordenamiento + serialización/deserialización JSON
    const payload = Array.from({ length: 600 }, (_, idx) => ({
      sku: `SKU-${idx}`,
      score: ((idx * 7919 + digest.charCodeAt(idx % digest.length)) % 10000) / 100,
    }));
    payload.sort((a, b) => b.score - a.score);
    const parsed = JSON.parse(JSON.stringify(payload)) as Array<{ sku: string; score: number }>;

    const pool = getDbPool();
    const dbRes = await pool.query<{ count: number }>(
      'SELECT COUNT(*)::int AS count FROM stress_products'
    );

    return NextResponse.json({
      ok: true,
      totalProducts: dbRes.rows[0].count,
      hashPrefix: digest.slice(0, 12),
      sortedItems: parsed.length,
      elapsedMs: Number((performance.now() - started).toFixed(2)),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Target error';
    return NextResponse.json({ ok: false, error: message }, { status: 500 });
  }
}
