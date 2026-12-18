-- ============================================================================
-- Diagnóstico de PostgreSQL para evidencias de monitoreo (Actividad 2 - E5)
-- Base de datos objetivo: entorno_univalle (contenedor univalle_postgres)
-- ============================================================================

-- 1. Conexiones agrupadas por estado (active, idle, idle in transaction, etc.)
SELECT state, count(*)
FROM pg_stat_activity
GROUP BY state
ORDER BY count DESC;

-- 2. Consultas activas de mayor duración y eventos de espera (Lock, IO, CPU)
SELECT
  pid,
  now() - query_start AS duration,
  state,
  wait_event_type,
  wait_event,
  left(query, 80) AS query_snippet
FROM pg_stat_activity
WHERE state != 'idle'
ORDER BY duration DESC;

-- 3. Bloqueos en espera (contención de filas/tablas no concedidos aún)
SELECT
  pid,
  locktype,
  relation::regclass,
  mode,
  granted
FROM pg_locks
WHERE NOT granted;

-- 4. Uso manual en escenario de recuperación (06_recuperacion):
--    Cancela consultas activas que lleven más de 30 segundos ejecutándose.
-- SELECT pg_cancel_backend(pid) FROM pg_stat_activity WHERE state = 'active' AND query_start < now() - interval '30 seconds';
