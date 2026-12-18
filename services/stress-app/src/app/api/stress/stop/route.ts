import { NextRequest, NextResponse } from 'next/server';
import { isValidMechanism, stopMechanism } from '@/lib/stressManager';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

/**
 * POST /api/stress/stop
 * Detiene inmediatamente un mecanismo específico o "all" cancelando peticiones y PIDs en PostgreSQL.
 */
export async function POST(req: NextRequest) {
  try {
    let mechanism: unknown = 'all';
    try {
      const body = (await req.json()) as { mechanism?: unknown };
      if (body && body.mechanism !== undefined) {
        mechanism = body.mechanism;
      }
    } catch {
      // Si el cuerpo viene vacío, detiene todos los mecanismos por seguridad
      mechanism = 'all';
    }

    if (mechanism !== 'all' && !isValidMechanism(mechanism)) {
      return NextResponse.json(
        { ok: false, error: 'Mecanismo inválido para detener.' },
        { status: 400 }
      );
    }

    const mechanisms = stopMechanism(mechanism);
    return NextResponse.json({ ok: true, stopped: mechanism, mechanisms });
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Failed to stop mechanism';
    return NextResponse.json({ ok: false, error: message }, { status: 500 });
  }
}
