import { Pool } from 'pg';

declare global {
  // Pool compartido en globalThis para evitar múltiples pools en rutas de Next.js
  // eslint-disable-next-line no-var
  var __stressPgPool: Pool | undefined;
  // Promesa única para garantizar creación e inicialización idempotente del esquema
  // eslint-disable-next-line no-var
  var __stressSchemaReady: Promise<void> | undefined;
}

/**
 * Devuelve un Pool singleton de PostgreSQL con max: 60 conexiones
 * para soportar alta concurrencia sin agotar descriptores de red ni sockets.
 */
export function getDbPool(): Pool {
  if (!globalThis.__stressPgPool) {
    globalThis.__stressPgPool = new Pool({
      host: process.env.DB_HOST || 'postgres',
      port: Number(process.env.DB_PORT || 5432),
      database: process.env.DB_NAME || 'entorno_univalle',
      user: process.env.DB_USER || 'admin_univalle',
      password: process.env.DB_PASSWORD || '',
      max: 60,
      idleTimeoutMillis: 30000,
      connectionTimeoutMillis: 10000,
    });
  }
  return globalThis.__stressPgPool;
}

/**
 * Crea de forma idempotente las tablas aisladas de StressLab (sin tocar `integrantes`)
 * y siembra el catálogo e historial base cuando `stress_products` está vacía.
 */
export async function ensureStressSchema(): Promise<void> {
  if (!globalThis.__stressSchemaReady) {
    globalThis.__stressSchemaReady = initSchemaAndSeed().catch((err) => {
      // Permite reintentar si PostgreSQL aún estaba iniciando al primer intento
      globalThis.__stressSchemaReady = undefined;
      throw err;
    });
  }
  return globalThis.__stressSchemaReady;
}

async function initSchemaAndSeed(): Promise<void> {
  const pool = getDbPool();
  const client = await pool.connect();

  try {
    await client.query('BEGIN');
    // Candado transaccional para evitar condiciones de carrera entre peticiones simultáneas al arranque
    await client.query('SELECT pg_advisory_xact_lock(20261217)');

    await client.query(`
      CREATE TABLE IF NOT EXISTS stress_products (
        id SERIAL PRIMARY KEY,
        sku VARCHAR(40),
        name VARCHAR(120),
        category VARCHAR(60),
        price NUMERIC(10,2),
        stock INT
      );
    `);

    await client.query(`
      CREATE TABLE IF NOT EXISTS stress_orders (
        id SERIAL PRIMARY KEY,
        customer_name VARCHAR(100),
        status VARCHAR(30),
        total NUMERIC(12,2),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      );
    `);

    await client.query(`
      CREATE TABLE IF NOT EXISTS stress_order_items (
        id SERIAL PRIMARY KEY,
        order_id INT REFERENCES stress_orders(id) ON DELETE CASCADE,
        product_id INT REFERENCES stress_products(id),
        quantity INT,
        unit_price NUMERIC(10,2)
      );
    `);

    await client.query(`
      CREATE TABLE IF NOT EXISTS stress_inventory_locks (
        id INT PRIMARY KEY,
        resource_name VARCHAR(80),
        counter INT DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
      );
    `);

    // Garantiza las 5 filas de contención de bloqueos (id = 1 es el recurso principal de Lock Contention)
    await client.query(`
      INSERT INTO stress_inventory_locks (id, resource_name, counter)
      VALUES
        (1, 'flash_sale_gpu_stock', 0),
        (2, 'checkout_gateway_slot', 0),
        (3, 'warehouse_zone_a', 0),
        (4, 'coupon_budget_pool', 0),
        (5, 'shipping_label_seq', 0)
      ON CONFLICT (id) DO NOTHING;
    `);

    const countRes = await client.query<{ count: number }>(
      'SELECT COUNT(*)::int AS count FROM stress_products'
    );

    if (countRes.rows[0].count === 0) {
      // 500 productos semilla para habilitar JOINs pesados y búsquedas de catálogo
      await client.query(`
        INSERT INTO stress_products (sku, name, category, price, stock)
        SELECT
          'SKU-' || LPAD(g::text, 5, '0'),
          'Producto Stress #' || g,
          (ARRAY['Hardware', 'Redes', 'Almacenamiento', 'Perifericos', 'Servidores'])[1 + (g % 5)],
          ROUND((15 + ((g * 37) % 980) + (g % 99) / 100.0)::numeric, 2),
          10 + ((g * 13) % 250)
        FROM generate_series(1, 500) AS g;
      `);

      // 2,000 órdenes base identificadas como 'Cliente Base #' para distinguirlas de insert_flood
      await client.query(`
        INSERT INTO stress_orders (customer_name, status, total, created_at)
        SELECT
          'Cliente Base #' || g,
          (ARRAY['PAID', 'PROCESSING', 'SHIPPED', 'DELIVERED', 'PENDING'])[1 + (g % 5)],
          ROUND((40 + ((g * 53) % 1800))::numeric, 2),
          NOW() - ((g % 90) || ' days')::interval
        FROM generate_series(1, 2000) AS g;
      `);

      // 6,000 ítems de orden (3 por orden base) referenciando IDs reales de órdenes y productos
      await client.query(`
        WITH numbered_orders AS (
          SELECT id, ROW_NUMBER() OVER (ORDER BY id) AS rn
          FROM stress_orders
        ),
        numbered_products AS (
          SELECT id, price, ROW_NUMBER() OVER (ORDER BY id) AS rn, COUNT(*) OVER () AS total_p
          FROM stress_products
        )
        INSERT INTO stress_order_items (order_id, product_id, quantity, unit_price)
        SELECT
          o.id,
          p.id,
          1 + ((o.rn + slot.k) % 5),
          p.price
        FROM numbered_orders o
        CROSS JOIN (VALUES (0), (1), (2)) AS slot(k)
        JOIN numbered_products p
          ON p.rn = 1 + (((o.rn * 3 + slot.k * 17) % p.total_p));
      `);
    }

    await client.query('COMMIT');
  } catch (error) {
    await client.query('ROLLBACK').catch(() => {});
    throw error;
  } finally {
    client.release();
  }
}
