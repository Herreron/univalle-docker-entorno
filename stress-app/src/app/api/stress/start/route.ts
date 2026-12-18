import { NextRequest, NextResponse } from 'next/server';
import { ensureStressSchema } from '@/lib/db';
import { isValidMechanism, startMechanism } from '@/lib/stressManager';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

/**
 * POST /api/stress/start
 * Inicia de forma independiente cualquiera de los 4 mecanismos de estrés controlado.
 */
export async function POST(req: NextRequest) {
  try {
    const body = (await req.json()) as {
      mechanism?: unknown;
      concurrency?: number;
      durationSec?: number;
      batchSize?: number;
      lockHoldMs?: number;
    };

    if (!isValidMechanism(body.mechanism)) {
      return NextResponse.json(
        {
          ok: false,
          error:
            'Mecanismo inválido. Usa: http_flood, query_flood, insert_flood o lock_contention.',
        },
        { status: 400 }
      );
    }

    await ensureStressSchema();

    const state = startMechanism({
      mechanism: body.mechanism,
      concurrency: body.concurrency,
      durationSec: body.durationSec,
      batchSize: body.batchSize,
      lockHoldMs: body.lockHoldMs,
    });

    return NextResponse.json({ ok: true, state });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Failed to start mechanism';
    return NextResponse.json({ ok: false, error: message }, { status: 500 });
  }
}
