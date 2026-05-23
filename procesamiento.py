"""
procesamiento.py — Lógica de parseo y limpieza de facturas XML (CFDI)
Basado en el notebook manage_pdf_xml_user_new_script_2025.ipynb
"""

import re
import pandas as pd
from xml.dom import minidom
from datetime import datetime
from io import BytesIO


# ── Parseo de XML (CFDI SAT) ─────────────────────────────────────────────────

def parsear_xml(contenido: bytes, nombre_archivo: str) -> dict | None:
    """
    Extrae los campos relevantes de un CFDI XML del SAT.
    Devuelve un dict con los datos de la factura, o None si hay error.
    """
    try:
        xml = minidom.parseString(contenido)

        receptor    = xml.getElementsByTagName("cfdi:Receptor")[0]
        comprobante = xml.getElementsByTagName("cfdi:Comprobante")[0]
        conceptos   = xml.getElementsByTagName("cfdi:Concepto")

        # UUID del timbre fiscal
        complemento = xml.getElementsByTagName("cfdi:Complemento")[0]
        tfd_nodes   = complemento.getElementsByTagName("tfd:TimbreFiscalDigital")
        folio_fiscal = tfd_nodes[0].getAttribute("UUID") if tfd_nodes else "UUID_NO_ENCONTRADO"

        # Campos principales
        cliente  = receptor.getAttribute("Nombre").title().strip()
        total    = float(comprobante.getAttribute("Total") or 0)
        fecha_raw = comprobante.getAttribute("Fecha")   # formato: 2024-01-15T11:52:46

        # Primer concepto como servicio
        servicio = ""
        if conceptos:
            servicio = conceptos[0].getAttribute("Descripcion").title().strip()
            servicio = re.sub(r'[\\/:*?"<>|]', '-', servicio)

        # Impuestos (opcionales en algunos CFDI)
        total_impuestos = _get_impuesto(xml, "Traslado", "Importe")
        total_retenciones = _get_impuesto(xml, "Retencion", "Importe")
        total_a_pagar = total - (total_retenciones or 0)

        # Separar fecha y hora
        fecha, hora = _split_fecha(fecha_raw)

        # Nombre sugerido para los archivos renombrados
        nombre_base = f"Factura {cliente} {servicio} ${total}"
        nombre_base = re.sub(r'[\\/:*?"<>|]', '-', nombre_base)

        return {
            "folio_fiscal":               folio_fiscal,
            "fecha":                      fecha,
            "hora":                       hora,
            "cliente":                    cliente,
            "servicio":                   servicio,
            "total":                      total,
            "total_impuestos_trasladado": total_impuestos,
            "total_retenciones":          total_retenciones,
            "total_a_pagar":              total_a_pagar,
            "adjunto_xml":                nombre_base + ".xml",
            "adjunto_pdf":                nombre_base + ".pdf",
            "archivo_origen":             nombre_archivo,
        }

    except Exception as e:
        return {"_error": str(e), "archivo_origen": nombre_archivo}


def _get_impuesto(xml, tipo_nodo: str, atributo: str) -> float | None:
    """Extrae el importe de un nodo de impuesto (Traslado o Retencion)."""
    nodos = xml.getElementsByTagName(f"cfdi:{tipo_nodo}")
    if nodos:
        val = nodos[0].getAttribute(atributo)
        try:
            return float(val)
        except (ValueError, TypeError):
            return None
    return None


def _split_fecha(fecha_raw: str) -> tuple[str | None, str | None]:
    """Divide '2024-01-15T11:52:46' en ('2024-01-15', '11:52:46')."""
    if not fecha_raw:
        return None, None
    partes = fecha_raw.split("T")
    fecha = partes[0] if len(partes) > 0 else None
    hora  = partes[1] if len(partes) > 1 else None
    return fecha, hora


# ── Procesamiento de múltiples XMLs ──────────────────────────────────────────

def procesar_xmls(archivos: list[tuple[str, bytes]]) -> tuple[pd.DataFrame, list[dict]]:
    """
    Procesa una lista de (nombre_archivo, contenido_bytes).
    Devuelve:
        - DataFrame con facturas exitosas
        - Lista de errores
    """
    registros  = []
    errores    = []

    for nombre, contenido in archivos:
        resultado = parsear_xml(contenido, nombre)
        if resultado and "_error" not in resultado:
            registros.append(resultado)
        else:
            errores.append({
                "archivo": nombre,
                "error":   resultado.get("_error", "Error desconocido") if resultado else "Sin respuesta"
            })

    df = pd.DataFrame(registros) if registros else pd.DataFrame()

    if not df.empty:
        df = limpiar_dataframe(df)

    return df, errores


# ── Limpieza del DataFrame ────────────────────────────────────────────────────

def limpiar_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Aplica limpieza y transformaciones al DataFrame de facturas.
    Replica la lógica del notebook.
    """
    df = df.copy()

    # Tipos de dato correctos
    df["total"] = pd.to_numeric(df["total"], errors="coerce").fillna(0)
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.date

    # Calcular IVA implícito si no viene del XML
    if "iva_calculado" not in df.columns:
        df["iva_calculado"] = df["total"] - (df["total"] / 1.16)

    # Ordenar por total descendente (como en el notebook)
    df = df.sort_values("total", ascending=False).reset_index(drop=True)

    return df


# ── Indicadores principales ───────────────────────────────────────────────────

def calcular_kpis(df: pd.DataFrame) -> dict:
    """
    Calcula los KPIs del lote actual (no de la BD completa).
    """
    if df.empty:
        return {
            "total_facturado": 0,
            "iva":             0,
            "num_facturas":    0,
            "num_clientes":    0,
        }

    total = df["total"].sum()
    return {
        "total_facturado": total,
        "iva":             total - (total / 1.16),
        "num_facturas":    len(df),
        "num_clientes":    df["cliente"].nunique(),
    }


# ── Exportación ───────────────────────────────────────────────────────────────

def exportar_excel(df: pd.DataFrame) -> bytes:
    """Convierte el DataFrame a bytes de Excel para descarga en Streamlit."""
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Facturas")
    return output.getvalue()


def exportar_csv(df: pd.DataFrame) -> bytes:
    """Convierte el DataFrame a bytes de CSV para descarga en Streamlit."""
    return df.to_csv(index=False).encode("utf-8")


# ── Generador de texto de correo ──────────────────────────────────────────────

PLANTILLA_CORREO_DEFAULT = """Hola {usuario},

Envío la facturación del periodo.

{mensaje_extra}

Quedo al pendiente de cualquier duda.

Saludos"""


def generar_correo(
    cliente:        str,
    usuario:        str,
    servicio:       str,
    total:          float,
    adjunto_xml:    str,
    adjunto_pdf:    str,
    plantilla:      str = PLANTILLA_CORREO_DEFAULT,
    mensaje_extra:  str = "",
) -> dict:
    """
    Genera el asunto y cuerpo del correo para una factura.
    Devuelve dict con 'asunto' y 'cuerpo'.
    """
    asunto = adjunto_xml.replace(".xml", "") if adjunto_xml else f"Factura {cliente} - {servicio}"

    cuerpo = plantilla.format(
        usuario       = usuario or cliente,
        mensaje_extra = mensaje_extra,
    ).strip()

    return {
        "asunto":      asunto,
        "cuerpo":      cuerpo,
        "adjunto_xml": adjunto_xml,
        "adjunto_pdf": adjunto_pdf,
    }


def generar_correos_lote(df: pd.DataFrame, plantilla: str = PLANTILLA_CORREO_DEFAULT) -> list[dict]:
    """
    Genera los textos de correo para todas las facturas de un DataFrame.
    """
    correos = []
    for _, row in df.iterrows():
        correo = generar_correo(
            cliente     = row.get("cliente", ""),
            usuario     = row.get("usuarios", row.get("cliente", "")),
            servicio    = row.get("servicio", ""),
            total       = row.get("total", 0),
            adjunto_xml = row.get("adjunto_xml", ""),
            adjunto_pdf = row.get("adjunto_pdf", ""),
            plantilla   = plantilla,
        )
        correos.append(correo)
    return correos


def emparejar_y_renombrar(archivos: list, guardar_en_disco: bool = True) -> tuple:
    """
    Empareja XML con PDF por nombre base, los renombra y 
    los guarda en Facturas/{YYYY-MM}/ usando la fecha de la factura.
    """
    from pathlib import Path

    xmls = {f.name.replace('.xml','').replace('.XML',''): f for f in archivos if f.name.lower().endswith('.xml')}
    pdfs = {f.name.replace('.pdf','').replace('.PDF',''): f for f in archivos if f.name.lower().endswith('.pdf')}

    resultado = []
    for nombre_base, xml_file in xmls.items():
        contenido_xml = xml_file.read()
        xml_file.seek(0)
        datos = parsear_xml(contenido_xml, xml_file.name)

        if datos and "_error" not in datos:
            # Obtener mes de la factura para la carpeta
            fecha_factura = datos.get("fecha")
            if fecha_factura:
                try:
                    mes_carpeta = str(fecha_factura)[:7]  # "2026-03"
                except:
                    mes_carpeta = datetime.now().strftime("%Y-%m")
            else:
                mes_carpeta = datetime.now().strftime("%Y-%m")

            # Crear carpeta del mes
            carpeta = Path("Facturas") / mes_carpeta
            if guardar_en_disco:
                carpeta.mkdir(parents=True, exist_ok=True)

            # Nombre limpio
            nombre_base_nuevo = f"Factura {datos['cliente']} {datos['servicio']} ${datos['total']:.2f}"
            nombre_base_nuevo = re.sub(r'[\\/:*?"<>|]', '-', nombre_base_nuevo)
            nombre_base_nuevo = re.sub(r'[\n\r\t]', ' ', nombre_base_nuevo)
            nombre_base_nuevo = re.sub(r'\s+', ' ', nombre_base_nuevo).strip()
            nombre_base_nuevo = nombre_base_nuevo[:150]

            # Guardar XML renombrado
            if guardar_en_disco:
                (carpeta / f"{nombre_base_nuevo}.xml").write_bytes(contenido_xml)

            # Emparejar PDF
            contenido_pdf = None
            if nombre_base in pdfs:
                contenido_pdf = pdfs[nombre_base].read()
                if guardar_en_disco:
                    (carpeta / f"{nombre_base_nuevo}.pdf").write_bytes(contenido_pdf)

            resultado.append({
                "nombre_original": xml_file.name,
                "nombre_nuevo":    nombre_base_nuevo,
                "contenido_pdf":   contenido_pdf,
                "contenido_xml":   contenido_xml,
                "cliente":         datos["cliente"],
                "total":           datos["total"],
                "carpeta":         str(carpeta),
            })

    carpeta_destino = resultado[0]["carpeta"] if resultado else "Facturas"
    return resultado, carpeta_destino