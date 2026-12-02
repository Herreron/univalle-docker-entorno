CREATE TABLE IF NOT EXISTS integrantes (
    id SERIAL PRIMARY KEY,
    codigo VARCHAR(20),
    nombre VARCHAR(100) NOT NULL,
    rol VARCHAR(100) NOT NULL,
    creado_en TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO integrantes (codigo, nombre, rol)
VALUES
    ('2569084', 'Juan Esteban Herrera Jaramillo', 'Infraestructura Docker y Backend'),
    ('2569260', 'Juan Camilo Bolaños Riascos', 'Integrante del grupo'),
    ('2477008', 'Miguel Ángel Marín Romero', 'Integrante del grupo');
