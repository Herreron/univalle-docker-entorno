const express = require('express');
const { Pool } = require('pg');

const app = express();
const port = process.env.PORT || 3000;

// Configuración del pool de conexiones a PostgreSQL usando variables de entorno.
const pool = new Pool({
  host: process.env.DB_HOST || 'postgres',
  port: Number(process.env.DB_PORT) || 5432,
  database: process.env.DB_NAME || 'entorno_univalle',
  user: process.env.DB_USER || 'admin_univalle',
  password: process.env.DB_PASSWORD || ''
});

// Ruta raíz: información básica de la API y endpoints disponibles.
app.get('/', (req, res) => {
  res.json({
    service: 'univalle-node-api',
    version: '1.0.0',
    description: 'API de prueba conectada a PostgreSQL en un entorno Docker',
    endpoints: [
      'GET /api/status',
      'GET /api/db-check',
      'GET /api/integrantes'
    ]
  });
});

// Estado simple del servicio.
app.get('/api/status', (req, res) => {
  res.json({
    status: 'ok',
    service: 'node-api',
    timestamp: new Date().toISOString()
  });
});

// Verifica la conexión real a PostgreSQL.
app.get('/api/db-check', async (req, res) => {
  try {
    const query = 'SELECT NOW() AS server_time, current_database() AS database;';
    const result = await pool.query(query);

    res.json({
      connected: true,
      database: result.rows[0].database,
      server_time: result.rows[0].server_time
    });
  } catch (error) {
    res.status(500).json({
      connected: false,
      error: error.message
    });
  }
});

// Devuelve los integrantes registrados en la base de datos.
app.get('/api/integrantes', async (req, res) => {
  try {
    const query = 'SELECT id, codigo, nombre, rol, creado_en FROM integrantes ORDER BY id;';
    const result = await pool.query(query);

    res.json({
      total: result.rowCount,
      integrantes: result.rows
    });
  } catch (error) {
    res.status(500).json({
      error: error.message
    });
  }
});

// Inicia el servidor escuchando en todas las interfaces del contenedor.
app.listen(port, '0.0.0.0', () => {
  console.log(`node-api escuchando en http://0.0.0.0:${port}`);
});
