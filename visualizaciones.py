"""
visualizaciones.py — Gráficas con Plotly para el dashboard de facturas
"""

import plotly.express as px
import plotly.graph_objects as go
import pandas as pd


# Paleta de colores corporativa
COLORES = [
    "#2563EB", "#16A34A", "#DC2626", "#D97706",
    "#7C3AED", "#0891B2", "#BE185D", "#065F46",
]
COLOR_PRIMARIO  = "#2563EB"
COLOR_FONDO     = "rgba(0,0,0,0)"   # transparente para que respete el tema de Streamlit


def _base_layout(fig: go.Figure, titulo: str = "") -> go.Figure:
    """Aplica estilo base consistente a todas las gráficas."""
    fig.update_layout(
        title       = dict(text=titulo, font=dict(size=15, color="#1E293B"), x=0),
        plot_bgcolor = COLOR_FONDO,
        paper_bgcolor= COLOR_FONDO,
        font         = dict(family="Inter, sans-serif", color="#475569"),
        margin       = dict(l=10, r=10, t=40, b=10),
        legend       = dict(bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(showgrid=False, linecolor="#E2E8F0")
    fig.update_yaxes(showgrid=True,  gridcolor="#F1F5F9", linecolor="#E2E8F0")
    return fig


# ── 1. Barras por cliente ─────────────────────────────────────────────────────

def grafica_por_cliente(df: pd.DataFrame) -> go.Figure:
    """
    Barras horizontales: total facturado por cliente.
    df debe tener columnas: cliente, total
    """
    if df.empty:
        return _figura_vacia("Sin datos de clientes")

    df_sorted = df.sort_values("total", ascending=True)

    fig = px.bar(
        df_sorted,
        x           = "total",
        y           = "cliente",
        orientation = "h",
        color       = "total",
        color_continuous_scale = ["#BFDBFE", COLOR_PRIMARIO],
        text        = df_sorted["total"].apply(lambda x: f"${x:,.0f}"),
    )
    fig.update_traces(textposition="outside", marker_line_width=0)
    fig.update_coloraxes(showscale=False)
    fig = _base_layout(fig, "Total facturado por cliente")
    fig.update_layout(yaxis_title="", xaxis_title="MXN")
    return fig


# ── 2. Línea/barras por mes ───────────────────────────────────────────────────

def grafica_por_mes(df: pd.DataFrame) -> go.Figure:
    """
    Barras + línea de tendencia: total facturado por mes.
    df debe tener columnas: mes, total, facturas
    """
    if df.empty:
        return _figura_vacia("Sin datos por mes")

    fig = go.Figure()

    # Barras
    fig.add_trace(go.Bar(
        x           = df["mes"],
        y           = df["total"],
        name        = "Total facturado",
        marker_color = COLOR_PRIMARIO,
        opacity     = 0.85,
        text        = df["total"].apply(lambda x: f"${x:,.0f}"),
        textposition= "outside",
    ))

    # Línea de tendencia
    fig.add_trace(go.Scatter(
        x    = df["mes"],
        y    = df["total"],
        mode = "lines+markers",
        name = "Tendencia",
        line = dict(color="#DC2626", width=2, dash="dot"),
        marker= dict(size=6),
    ))

    fig = _base_layout(fig, "Facturación mensual")
    fig.update_layout(
        xaxis_title  = "Mes",
        yaxis_title  = "MXN",
        barmode      = "group",
        legend       = dict(orientation="h", y=1.1),
    )
    return fig


# ── 3. Pie chart por servicio ─────────────────────────────────────────────────

def grafica_pie_servicio(df: pd.DataFrame, top_n: int = 8) -> go.Figure:
    """
    Pie chart: distribución de facturas por tipo de servicio (top N).
    df debe tener columnas: servicio, facturas
    """
    if df.empty:
        return _figura_vacia("Sin datos de servicios")

    # Agrupar los menores en "Otros"
    df_top = df.nlargest(top_n, "facturas").copy()
    resto  = df["facturas"].sum() - df_top["facturas"].sum()
    if resto > 0:
        otros = pd.DataFrame([{"servicio": "Otros servicios", "facturas": resto, "total": 0}])
        df_top = pd.concat([df_top, otros], ignore_index=True)

    # Acortar etiquetas largas
    df_top["etiqueta"] = df_top["servicio"].apply(
        lambda s: s[:40] + "…" if len(s) > 40 else s
    )

    fig = px.pie(
        df_top,
        names  = "etiqueta",
        values = "facturas",
        color_discrete_sequence = COLORES,
        hole   = 0.4,
    )
    fig.update_traces(
        textposition = "inside",
        textinfo     = "percent+label",
        hovertemplate= "<b>%{label}</b><br>Facturas: %{value}<extra></extra>",
    )
    fig = _base_layout(fig, "Distribución por tipo de servicio")
    fig.update_layout(showlegend=False)
    return fig


# ── 4. Barras por número de facturas por cliente ──────────────────────────────

def grafica_conteo_cliente(df: pd.DataFrame) -> go.Figure:
    """
    Barras: número de facturas por cliente.
    df debe tener columnas: cliente, facturas
    """
    if df.empty:
        return _figura_vacia("Sin datos")

    df_sorted = df.sort_values("facturas", ascending=False)

    fig = px.bar(
        df_sorted,
        x     = "cliente",
        y     = "facturas",
        color = "facturas",
        color_continuous_scale = ["#BFDBFE", COLOR_PRIMARIO],
        text  = "facturas",
    )
    fig.update_traces(textposition="outside", marker_line_width=0)
    fig.update_coloraxes(showscale=False)
    fig = _base_layout(fig, "Número de facturas por cliente")
    fig.update_layout(xaxis_title="", yaxis_title="Facturas", xaxis_tickangle=-30)
    return fig


# ── 5. Tabla de correos generados ────────────────────────────────────────────

def tabla_correos(correos: list[dict]) -> pd.DataFrame:
    """
    Convierte la lista de correos generados en un DataFrame
    ordenado para mostrar en Streamlit.
    """
    if not correos:
        return pd.DataFrame()
    return pd.DataFrame(correos)[["asunto", "cuerpo", "adjunto_xml", "adjunto_pdf"]]


# ── Auxiliar ─────────────────────────────────────────────────────────────────

def _figura_vacia(mensaje: str = "Sin datos disponibles") -> go.Figure:
    """Devuelve una figura con mensaje cuando no hay datos."""
    fig = go.Figure()
    fig.add_annotation(
        text      = mensaje,
        xref      = "paper", yref="paper",
        x=0.5, y=0.5, showarrow=False,
        font      = dict(size=14, color="#94A3B8"),
    )
    fig = _base_layout(fig)
    return fig
