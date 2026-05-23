-- ============================================================
--  SISTEMA DE FACTURAS - Script de creación de tablas
--  Base de datos: PostgreSQL
--  Ejecutar en pgAdmin o psql
-- ============================================================

-- ── 1. PROVEEDORES (catálogo de clientes) ───────────────────
CREATE TABLE IF NOT EXISTS proveedores (
    id               SERIAL PRIMARY KEY,
    nombre           VARCHAR(255) NOT NULL UNIQUE,
    usuarios         VARCHAR(100),               -- responsable interno: Karina, Gaby, etc.
    correo_destino   VARCHAR(255),               -- correo al que se envía la factura
    created_at       TIMESTAMP DEFAULT NOW()
);

-- ── 2. SERVICIOS (catálogo de conceptos/descripciones) ──────
CREATE TABLE IF NOT EXISTS servicios (
    id               SERIAL PRIMARY KEY,
    descripcion      TEXT NOT NULL UNIQUE,
    created_at       TIMESTAMP DEFAULT NOW()
);

-- ── 3. ARCHIVOS CARGADOS (log de cada upload) ───────────────
CREATE TABLE IF NOT EXISTS archivos_cargados (
    id               SERIAL PRIMARY KEY,
    nombre_archivo   VARCHAR(255) NOT NULL,
    fecha_carga      TIMESTAMP DEFAULT NOW(),
    total_registros  INTEGER DEFAULT 0,
    registros_nuevos INTEGER DEFAULT 0,
    registros_dup    INTEGER DEFAULT 0,
    status           VARCHAR(50) DEFAULT 'procesado'  -- procesado | error | parcial
);

-- ── 4. FACTURAS (tabla principal) ───────────────────────────
CREATE TABLE IF NOT EXISTS facturas (
    id                         SERIAL PRIMARY KEY,
    folio_fiscal               VARCHAR(100) UNIQUE,    -- UUID del SAT — clave anti-duplicados
    fecha                      DATE,
    hora                       TIME,
    cliente_id                 INTEGER REFERENCES proveedores(id) ON DELETE SET NULL,
    servicio_id                INTEGER REFERENCES servicios(id)   ON DELETE SET NULL,
    total                      NUMERIC(12, 2) NOT NULL,
    total_impuestos_trasladado NUMERIC(12, 2),
    total_retenciones          NUMERIC(12, 2),
    total_a_pagar              NUMERIC(12, 2),
    adjunto_xml                VARCHAR(500),
    adjunto_pdf                VARCHAR(500),
    archivo_id                 INTEGER REFERENCES archivos_cargados(id) ON DELETE SET NULL,
    created_at                 TIMESTAMP DEFAULT NOW()
);

-- ── 5. LOGS DE PROCESAMIENTO ─────────────────────────────────
CREATE TABLE IF NOT EXISTS logs_procesamiento (
    id               SERIAL PRIMARY KEY,
    archivo_id       INTEGER REFERENCES archivos_cargados(id) ON DELETE CASCADE,
    folio_fiscal     VARCHAR(100),
    accion           VARCHAR(50),    -- insertado | duplicado | error
    mensaje          TEXT,
    created_at       TIMESTAMP DEFAULT NOW()
);

-- ── ÍNDICES para consultas rápidas ───────────────────────────
CREATE INDEX IF NOT EXISTS idx_facturas_fecha        ON facturas(fecha);
CREATE INDEX IF NOT EXISTS idx_facturas_cliente_id   ON facturas(cliente_id);
CREATE INDEX IF NOT EXISTS idx_facturas_servicio_id  ON facturas(servicio_id);
CREATE INDEX IF NOT EXISTS idx_facturas_folio        ON facturas(folio_fiscal);
CREATE INDEX IF NOT EXISTS idx_logs_archivo_id       ON logs_procesamiento(archivo_id);

-- ── VISTA útil para el dashboard ─────────────────────────────
CREATE OR REPLACE VIEW vista_facturas AS
SELECT
    f.id,
    f.folio_fiscal,
    f.fecha,
    f.hora,
    p.nombre            AS cliente,
    p.usuarios          AS responsable,
    p.correo_destino,
    s.descripcion       AS servicio,
    f.total,
    f.total_impuestos_trasladado,
    f.total_retenciones,
    f.total_a_pagar,
    f.adjunto_xml,
    f.adjunto_pdf,
    f.created_at
FROM facturas f
LEFT JOIN proveedores p ON f.cliente_id   = p.id
LEFT JOIN servicios   s ON f.servicio_id  = s.id;

-- ── DATOS INICIALES: proveedores desde correos.xlsx ──────────
INSERT INTO proveedores (nombre, usuarios, correo_destino) VALUES
    ('Plimei',                                         'Karina',    'soporte@updata.com.mx'),
    ('Comercializadora Simbs',                         'Fer / Pau', 'soporte@updata.com.mx'),
    ('Legromex',                                       'Gaby',      'soporte@updata.com.mx'),
    ('G&G Facilitadores En Logistica Y Distribucion',  'Moni',      'soporte@updata.com.mx'),
    ('Servicio Integral Empresarial Castillo',          'Usuario',   'soporte@updata.com.mx'),
    ('Quantum Global Shipping',                        'Patty',     'soporte@updata.com.mx'),
    ('Minimalist Agency',                              'Usuario',   'soporte@updata.com.mx'),
    ('Kilpatrick',                                     'Usuario',   'soporte@updata.com.mx'),
    ('JC Group',                                       'Usuario',   'soporte@updata.com.mx')
ON CONFLICT (nombre) DO NOTHING;
