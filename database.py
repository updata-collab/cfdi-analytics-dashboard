"""
database.py — Conexión, inserción, consultas y anti-duplicados PostgreSQL
"""

import psycopg2
import psycopg2.extras
import pandas as pd
from datetime import datetime
from config import DB_CONFIG


# ── Conexión ─────────────────────────────────────────────────────────────────

def get_connection():
    """Devuelve una conexión activa a PostgreSQL."""
    return psycopg2.connect(**DB_CONFIG)


def test_connection() -> tuple[bool, str]:
    """Verifica que la conexión a la base de datos funcione."""
    try:
        conn = get_connection()
        conn.close()
        return True, "Conexión exitosa"
    except Exception as e:
        return False, str(e)


# ── Proveedores ───────────────────────────────────────────────────────────────

def get_or_create_proveedor(conn, nombre: str) -> int:
    """
    Busca un proveedor por nombre (coincidencia parcial flexible).
    Si no existe, lo crea con datos mínimos.
    Devuelve el id del proveedor.
    """
    with conn.cursor() as cur:
        # Búsqueda exacta primero
        cur.execute("SELECT id FROM proveedores WHERE nombre = %s", (nombre,))
        row = cur.fetchone()
        if row:
            return row[0]

        # Búsqueda flexible: el nombre del XML contiene el nombre canónico
        cur.execute("SELECT id, nombre FROM proveedores")
        todos = cur.fetchall()
        for pid, pnombre in todos:
            if pnombre.lower() in nombre.lower() or nombre.lower() in pnombre.lower():
                return pid

        # No existe → crear nuevo proveedor
        cur.execute(
            """
            INSERT INTO proveedores (nombre, usuarios, correo_destino)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (nombre, "Sin asignar", "")
        )
        return cur.fetchone()[0]


def get_proveedores_df() -> pd.DataFrame:
    """Devuelve todos los proveedores como DataFrame."""
    with get_connection() as conn:
        return pd.read_sql("SELECT * FROM proveedores ORDER BY nombre", conn)


# ── Servicios ─────────────────────────────────────────────────────────────────

def get_or_create_servicio(conn, descripcion: str) -> int:
    """
    Busca o crea un servicio por su descripción exacta.
    Devuelve el id del servicio.
    """
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM servicios WHERE descripcion = %s", (descripcion,))
        row = cur.fetchone()
        if row:
            return row[0]
        cur.execute(
            "INSERT INTO servicios (descripcion) VALUES (%s) RETURNING id",
            (descripcion,)
        )
        return cur.fetchone()[0]


# ── Archivos cargados ─────────────────────────────────────────────────────────

def registrar_archivo(conn, nombre_archivo: str) -> int:
    """Registra un nuevo archivo en archivos_cargados. Devuelve su id."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO archivos_cargados (nombre_archivo, fecha_carga, status)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (nombre_archivo, datetime.now(), "procesando")
        )
        return cur.fetchone()[0]


def actualizar_archivo(conn, archivo_id: int, total: int, nuevos: int, duplicados: int, status: str):
    """Actualiza el resumen de un archivo ya registrado."""
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE archivos_cargados
            SET total_registros  = %s,
                registros_nuevos = %s,
                registros_dup    = %s,
                status           = %s
            WHERE id = %s
            """,
            (total, nuevos, duplicados, status, archivo_id)
        )


# ── Anti-duplicados ───────────────────────────────────────────────────────────

def folio_existe(conn, folio_fiscal: str) -> bool:
    """Devuelve True si el folio_fiscal ya está en la base de datos."""
    if not folio_fiscal or folio_fiscal == "UUID_NO_ENCONTRADO":
        return False
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM facturas WHERE folio_fiscal = %s LIMIT 1",
            (folio_fiscal,)
        )
        return cur.fetchone() is not None


# ── Inserción de facturas ─────────────────────────────────────────────────────

def insertar_factura(conn, factura: dict, archivo_id: int) -> tuple[bool, str]:
    """
    Inserta una factura en la BD.
    Valida duplicados por folio_fiscal antes de insertar.
    Devuelve (éxito, mensaje).
    """
    folio = factura.get("folio_fiscal", "")

    # Verificar duplicado
    if folio_existe(conn, folio):
        _log(conn, archivo_id, folio, "duplicado", f"Folio {folio} ya existe en BD")
        return False, "duplicado"

    # Resolver IDs de proveedor y servicio
    cliente_id  = get_or_create_proveedor(conn, factura["cliente"])
    servicio_id = get_or_create_servicio(conn, factura["servicio"])

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO facturas (
                folio_fiscal, fecha, hora,
                cliente_id, servicio_id,
                total, total_impuestos_trasladado,
                total_retenciones, total_a_pagar,
                adjunto_xml, adjunto_pdf, archivo_id
            ) VALUES (
                %s, %s, %s,
                %s, %s,
                %s, %s,
                %s, %s,
                %s, %s, %s
            )
            """,
            (
                folio or None,
                factura.get("fecha"),
                factura.get("hora"),
                cliente_id,
                servicio_id,
                factura.get("total"),
                factura.get("total_impuestos_trasladado"),
                factura.get("total_retenciones"),
                factura.get("total_a_pagar"),
                factura.get("adjunto_xml"),
                factura.get("adjunto_pdf"),
                archivo_id,
            )
        )

    _log(conn, archivo_id, folio, "insertado", "OK")
    return True, "insertado"


def insertar_lote(df: pd.DataFrame, nombre_archivo: str) -> dict:
    """
    Inserta un DataFrame completo de facturas procesadas.
    Maneja la conexión, commit y rollback.
    Devuelve resumen: {total, nuevos, duplicados, errores}.
    """
    resumen = {"total": len(df), "nuevos": 0, "duplicados": 0, "errores": 0}

    with get_connection() as conn:
        archivo_id = registrar_archivo(conn, nombre_archivo)
        conn.commit()

        for _, row in df.iterrows():
            try:
                ok, msg = insertar_factura(conn, row.to_dict(), archivo_id)
                if ok:
                    resumen["nuevos"] += 1
                else:
                    resumen["duplicados"] += 1
                conn.commit()
            except Exception as e:
                conn.rollback()
                resumen["errores"] += 1
                _log(conn, archivo_id, row.get("folio_fiscal", ""), "error", str(e))
                conn.commit()

        actualizar_archivo(
            conn, archivo_id,
            resumen["total"], resumen["nuevos"], resumen["duplicados"],
            "procesado" if resumen["errores"] == 0 else "parcial"
        )
        conn.commit()

    return resumen


# ── Consultas para el dashboard ───────────────────────────────────────────────

def _filtro_fechas(fecha_inicio=None, fecha_fin=None) -> tuple:
    """Genera cláusula WHERE y params para filtros de fecha."""
    condiciones = []
    params = []
    if fecha_inicio:
        condiciones.append("fecha >= %s")
        params.append(str(fecha_inicio))
    if fecha_fin:
        condiciones.append("fecha <= %s")
        params.append(str(fecha_fin))
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""
    return where, params


def get_facturas_df(fecha_inicio=None, fecha_fin=None, cliente_id=None) -> pd.DataFrame:
    query = "SELECT * FROM vista_facturas WHERE 1=1"
    params = []

    if fecha_inicio:
        query += " AND fecha >= %s"
        params.append(str(fecha_inicio))
    if fecha_fin:
        query += " AND fecha <= %s"
        params.append(str(fecha_fin))
    if cliente_id:
        query += " AND cliente_id = %s"
        params.append(cliente_id)

    query += " ORDER BY fecha DESC"

    with get_connection() as conn:
        return pd.read_sql(query, conn, params=params if params else None)


def get_kpis(fecha_inicio=None, fecha_fin=None) -> dict:
    where, params = _filtro_fechas(fecha_inicio, fecha_fin)
    query = f"""
        SELECT
            COUNT(*)                        AS total_facturas,
            COALESCE(SUM(total), 0)         AS total_facturado,
            COALESCE(AVG(total), 0)         AS promedio_factura,
            COUNT(DISTINCT cliente_id)      AS total_clientes
        FROM facturas
        {where}
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            return dict(cur.fetchone())


def get_por_cliente(fecha_inicio=None, fecha_fin=None) -> pd.DataFrame:
    where, params = _filtro_fechas(fecha_inicio, fecha_fin)
    query = f"""
        SELECT p.nombre AS cliente, SUM(f.total) AS total, COUNT(*) AS facturas
        FROM facturas f
        JOIN proveedores p ON f.cliente_id = p.id
        {where}
        GROUP BY p.nombre
        ORDER BY total DESC
    """
    with get_connection() as conn:
        return pd.read_sql(query, conn, params=params if params else None)


def get_por_mes(fecha_inicio=None, fecha_fin=None) -> pd.DataFrame:
    where, params = _filtro_fechas(fecha_inicio, fecha_fin)
    query = f"""
        SELECT
            TO_CHAR(fecha, 'YYYY-MM') AS mes,
            SUM(total)                AS total,
            COUNT(*)                  AS facturas
        FROM facturas
        WHERE fecha IS NOT NULL
        {where.replace('WHERE', 'AND') if where else ''}
        GROUP BY mes
        ORDER BY mes
    """
    with get_connection() as conn:
        return pd.read_sql(query, conn, params=params if params else None)


def get_por_servicio(fecha_inicio=None, fecha_fin=None) -> pd.DataFrame:
    where, params = _filtro_fechas(fecha_inicio, fecha_fin)
    query = f"""
        SELECT s.descripcion AS servicio, COUNT(*) AS facturas, SUM(f.total) AS total
        FROM facturas f
        JOIN servicios s ON f.servicio_id = s.id
        {where}
        GROUP BY s.descripcion
        ORDER BY facturas DESC
        LIMIT 15
    """
    with get_connection() as conn:
        return pd.read_sql(query, conn, params=params if params else None)


def get_historial_archivos() -> pd.DataFrame:
    """Devuelve el historial de archivos cargados."""
    with get_connection() as conn:
        return pd.read_sql(
            "SELECT * FROM archivos_cargados ORDER BY fecha_carga DESC",
            conn
        )


# ── Logs internos ─────────────────────────────────────────────────────────────

def _log(conn, archivo_id: int, folio: str, accion: str, mensaje: str):
    """Inserta un registro en logs_procesamiento."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO logs_procesamiento (archivo_id, folio_fiscal, accion, mensaje)
            VALUES (%s, %s, %s, %s)
            """,
            (archivo_id, folio or None, accion, mensaje)
        )
