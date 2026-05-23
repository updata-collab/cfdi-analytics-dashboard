"""
app.py — Aplicación principal de gestión de facturas
Ejecutar con: streamlit run app.py
"""

import streamlit as st
import pandas as pd

from procesamiento import (
    procesar_xmls,
    calcular_kpis,
    exportar_excel,
    exportar_csv,
    generar_correos_lote,
    PLANTILLA_CORREO_DEFAULT,
)
from visualizaciones import (
    grafica_por_cliente,
    grafica_por_mes,
    grafica_pie_servicio,
    grafica_conteo_cliente,
)
import database as db

# ── Configuración de página ───────────────────────────────────────────────────

st.set_page_config(
    page_title = "Gestión de Facturas",
    page_icon  = "🧾",
    layout     = "wide",
    initial_sidebar_state = "expanded",
)

# ── Estilos ───────────────────────────────────────────────────────────────────

st.markdown("""
<style>
    [data-testid="stMetricValue"] { font-size: 1.6rem; font-weight: 700; color: #F8FAFC; }
    [data-testid="stMetricLabel"] { font-size: 0.8rem; color: #94A3B8; }
    .stTabs [data-baseweb="tab"]  { font-size: 0.95rem; font-weight: 500; }
    .correo-box {
        background: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 16px;
        font-family: monospace;
        font-size: 0.85rem;
        white-space: pre-wrap;
        color: #1E293B;
    }
    .tag-nuevo     { color: #16A34A; font-weight: 600; }
    .tag-duplicado { color: #DC2626; font-weight: 600; }
</style>
""", unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/invoice.png", width=60)
    st.title("Facturas MX")
    st.caption("Sistema de gestión de CFDI")
    st.divider()

    # Estado de conexión a BD
    ok, msg = db.test_connection()
    if ok:
        st.success("✅ Base de datos conectada")
    else:
        st.error(f"❌ Sin conexión a BD\n\n`{msg}`")
        st.info("Verifica tu archivo `.env` con las credenciales de PostgreSQL.")

    st.divider()
    st.caption("Flujo de trabajo")
    st.markdown("""
    1. 📤 Sube archivos XML
    2. ⚙️ Procesa automáticamente
    3. 💾 Guarda en PostgreSQL
    4. 📊 Revisa el dashboard
    5. 📧 Copia los correos
    6. 📥 Descarga el reporte
    """)


# ── Tabs principales ──────────────────────────────────────────────────────────

tab_upload, tab_dashboard, tab_historial, tab_correos = st.tabs([
    "📤 Cargar facturas",
    "📊 Dashboard",
    "🗂️ Historial",
    "📧 Correos",
])


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — CARGAR FACTURAS
# ══════════════════════════════════════════════════════════════════════════════

with tab_upload:
    st.header("Cargar archivos de facturas XML")
    st.caption("Sube uno o varios archivos CFDI en formato XML. Los duplicados se detectan automáticamente por UUID.")

    archivos_subidos = st.file_uploader(
        "Selecciona archivos XML",
        type        = ["xml","pdf"],
        accept_multiple_files = True,
        help        = "Archivos CFDI del SAT. Se extrae: UUID, cliente, servicio, total, fecha, impuestos.",
    )

    if archivos_subidos:
        st.info(f"**{len(archivos_subidos)} archivo(s)** seleccionados. Presiona el botón para procesar.")

        if st.button("⚙️ Procesar y guardar en base de datos", type="primary", use_container_width=True):
            with st.spinner("Procesando archivos XML..."):
                # Leer contenido de los archivos
                
                datos = [(f.name, f.read()) for f in archivos_subidos if f.name.lower().endswith('.xml')]
                # Reset para que emparejar_y_renombrar pueda leerlos de nuevo
                for f in archivos_subidos:
                    f.seek(0)

                # Parsear XMLs
                df_procesado, errores = procesar_xmls(datos)

                # Guardar en sesión para usar en otras pestañas
                st.session_state["df_procesado"] = df_procesado
                st.session_state["errores"]       = errores

                # Insertar en BD si hay registros
                resumen = {"total": 0, "nuevos": 0, "duplicados": 0, "errores": 0}
                if not df_procesado.empty and ok:
                    nombre_lote = f"lote_{len(archivos_subidos)}_archivos"
                    resumen = db.insertar_lote(df_procesado, nombre_lote)
                elif not ok:
                    st.warning("⚠️ Sin conexión a BD — los datos se muestran solo en esta sesión.")

            # Resultados del procesamiento
            st.subheader("Resultado del procesamiento")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total procesados",  resumen["total"])
            c2.metric("✅ Nuevos",          resumen["nuevos"])
            c3.metric("⚠️ Duplicados",      resumen["duplicados"])
            c4.metric("❌ Errores",          resumen["errores"])

            # Errores de parseo
            if errores:
                with st.expander(f"⚠️ {len(errores)} archivo(s) con error de lectura"):
                    for e in errores:
                        st.error(f"**{e['archivo']}** — {e['error']}")

            # Vista previa de la tabla procesada
            if not df_procesado.empty:
                st.subheader("Facturas procesadas")

                columnas_mostrar = [
                    "folio_fiscal", "fecha", "cliente",
                    "servicio", "total", "adjunto_xml"
                ]
                cols_presentes = [c for c in columnas_mostrar if c in df_procesado.columns]
                st.dataframe(
                    df_procesado[cols_presentes],
                    use_container_width = True,
                    hide_index          = True,
                )

                # KPIs del lote
                kpis = calcular_kpis(df_procesado)
                st.divider()
                k1, k2, k3, k4 = st.columns(4)
                k1.metric("Total facturado",  f"${kpis['total_facturado']:,.2f}")
                k2.metric("IVA (16%)",         f"${kpis['iva']:,.2f}")
                k3.metric("Facturas",          kpis["num_facturas"])
                k4.metric("Clientes",          kpis["num_clientes"])

                # Archivos renombrados
                st.divider()
                st.subheader("📄 Archivos renombrados")

                from procesamiento import emparejar_y_renombrar
                pdfs_renombrados, carpeta_destino = emparejar_y_renombrar(archivos_subidos)

                if pdfs_renombrados:
                    st.success(f"✅ Archivos guardados en: `{carpeta_destino}`")
                    for item in pdfs_renombrados:
                        col_nombre, col_xml, col_pdf = st.columns([4, 1, 1])
                        with col_nombre:
                            st.markdown(f"📑 `{item['nombre_nuevo']}`")
                        with col_xml:
                            st.download_button(
                                label     = "⬇️ XML",
                                data      = item["contenido_xml"],
                                file_name = item["nombre_nuevo"] + ".xml",
                                mime      = "application/xml",
                                key       = f"xml_{item['nombre_original']}",
                            )
                        with col_pdf:
                            if item["contenido_pdf"]:
                                st.download_button(
                                    label     = "⬇️ PDF",
                                    data      = item["contenido_pdf"],
                                    file_name = item["nombre_nuevo"] + ".pdf",
                                    mime      = "application/pdf",
                                    key       = f"pdf_{item['nombre_original']}",
                                )
                            else:
                                st.caption("Sin PDF")
                else:
                    st.info("Sube los PDF junto con los XML para renombrarlos automáticamente.")

                # Descarga del lote
                st.divider()
                st.subheader("Descargar resultados de este lote")
                col_xl, col_csv = st.columns(2)
                with col_xl:
                    st.download_button(
                        label     = "📥 Descargar Excel",
                        data      = exportar_excel(df_procesado),
                        file_name = "facturas_procesadas.xlsx",
                        mime      = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width = True,
                    )
                with col_csv:
                    st.download_button(
                        label     = "📥 Descargar CSV",
                        data      = exportar_csv(df_procesado),
                        file_name = "facturas_procesadas.csv",
                        mime      = "text/csv",
                        use_container_width = True,
                    )
    else:
        st.markdown("""
        <div style="text-align:center; padding:60px; color:#94A3B8;">
            <div style="font-size:3rem;">📂</div>
            <div style="font-size:1rem; margin-top:8px;">Arrastra aquí tus archivos XML o usa el botón de arriba</div>
        </div>
        """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — DASHBOARD (datos desde PostgreSQL)
# ══════════════════════════════════════════════════════════════════════════════

with tab_dashboard:
    st.header("Dashboard histórico")

    if not ok:
        st.warning("⚠️ No hay conexión a la base de datos. Conecta PostgreSQL para ver el historial completo.")
        st.stop()

    # Filtros

    with st.expander("🔍 Filtros", expanded=True):
            col_f1, col_f2, col_f3 = st.columns([2, 2, 1])
            with col_f1:
                fecha_inicio = st.date_input("Desde", value=None, key="fi")
            with col_f2:
                fecha_fin    = st.date_input("Hasta", value=None, key="ff")
            with col_f3:
                filtrar = st.button("🔍 Filtrar", use_container_width=True)

    if not filtrar:
        fecha_inicio = None
        fecha_fin = None

    # Cargar datos

    with st.spinner("Consultando base de datos..."):
        df_bd       = db.get_facturas_df(fecha_inicio, fecha_fin)
        kpis_bd     = db.get_kpis(fecha_inicio, fecha_fin)
        df_cliente  = db.get_por_cliente(fecha_inicio, fecha_fin)
        df_mes      = db.get_por_mes(fecha_inicio, fecha_fin)
        df_servicio = db.get_por_servicio(fecha_inicio, fecha_fin)

    # KPIs globales
    st.subheader("Indicadores generales")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("💰 Total facturado",  f"${float(kpis_bd.get('total_facturado', 0)):,.2f}")
    m2.metric("🧾 Total facturas",    kpis_bd.get("total_facturas", 0))
    m3.metric("🏢 Clientes activos",  kpis_bd.get("total_clientes", 0))
    m4.metric("📈 Promedio/factura",  f"${float(kpis_bd.get('promedio_factura', 0)):,.2f}")

    st.divider()

    # Gráficas — fila 1
    col_g1, col_g2 = st.columns(2)
    with col_g1:
        st.plotly_chart(grafica_por_cliente(df_cliente), use_container_width=True)
    with col_g2:
        st.plotly_chart(grafica_conteo_cliente(df_cliente), use_container_width=True)

    # Gráficas — fila 2
    col_g3, col_g4 = st.columns([2, 1])
    with col_g3:
        st.plotly_chart(grafica_por_mes(df_mes), use_container_width=True)
    with col_g4:
        st.plotly_chart(grafica_pie_servicio(df_servicio), use_container_width=True)

    # Tabla completa
    st.divider()
    st.subheader("Tabla de facturas")
    if not df_bd.empty:
        st.dataframe(df_bd, use_container_width=True, hide_index=True)

        col_dx, col_dc = st.columns(2)
        with col_dx:
            st.download_button(
                "📥 Descargar Excel",
                data      = exportar_excel(df_bd),
                file_name = "historico_facturas.xlsx",
                mime      = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width = True,
            )
        with col_dc:
            st.download_button(
                "📥 Descargar CSV",
                data      = exportar_csv(df_bd),
                file_name = "historico_facturas.csv",
                mime      = "text/csv",
                use_container_width = True,
            )
    else:
        st.info("No hay facturas registradas aún. Sube archivos XML en la pestaña **Cargar facturas**.")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — HISTORIAL DE ARCHIVOS CARGADOS
# ══════════════════════════════════════════════════════════════════════════════

with tab_historial:
    st.header("Historial de archivos procesados")

    if not ok:
        st.warning("⚠️ Sin conexión a la base de datos.")
    else:
        df_hist = db.get_historial_archivos()
        if df_hist.empty:
            st.info("Aún no se han cargado archivos.")
        else:
            st.dataframe(df_hist, use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 — CORREOS
# ══════════════════════════════════════════════════════════════════════════════

with tab_correos:
    st.header("Generador de correos de factura")
    st.caption("Edita la plantilla y copia el texto listo para pegar en Outlook.")

    # Editor de plantilla
    st.subheader("✏️ Plantilla del correo")
    st.caption("Usa `{usuario}` para el nombre del responsable y `{mensaje_extra}` para texto adicional opcional.")
    plantilla_editada = st.text_area(
        "Cuerpo del correo (editable)",
        value  = PLANTILLA_CORREO_DEFAULT,
        height = 180,
        key    = "plantilla",
    )

    st.divider()

    # Fuente de datos: lote recién procesado o BD
    df_correos = st.session_state.get("df_procesado", pd.DataFrame())

    if df_correos.empty and ok:
        st.info("Mostrando las últimas 20 facturas de la base de datos.")
        df_correos = db.get_facturas_df()
        if not df_correos.empty:
            df_correos = df_correos.head(20)
            # Renombrar columna para compatibilidad con generador
            if "responsable" in df_correos.columns:
                df_correos = df_correos.rename(columns={"responsable": "usuarios"})

    if df_correos.empty:
        st.info("Primero carga y procesa archivos XML en la pestaña **Cargar facturas**.")
    else:
        correos = generar_correos_lote(df_correos, plantilla=plantilla_editada)

        st.subheader(f"📧 {len(correos)} correo(s) generados")

        for i, correo in enumerate(correos):
            cliente_label = df_correos.iloc[i].get("cliente", f"Factura {i+1}")
            with st.expander(f"📩 {cliente_label} — {correo['asunto'][:60]}…" if len(correo['asunto']) > 60 else f"📩 {cliente_label} — {correo['asunto']}"):

                col_asunto, col_copy = st.columns([4, 1])
                with col_asunto:
                    st.markdown(f"**Asunto:** `{correo['asunto']}`")
                with col_copy:
                    # Botón para copiar asunto
                    st.button(
                        "📋 Copiar asunto",
                        key = f"cp_asunto_{i}",
                        on_click = lambda a=correo['asunto']: st.write(f"```\n{a}\n```"),
                    )

                st.markdown("**Adjuntos:**")
                st.markdown(f"- 📄 `{correo['adjunto_xml']}`")
                st.markdown(f"- 📑 `{correo['adjunto_pdf']}`")

                st.markdown("**Cuerpo del correo:**")
                st.markdown(
                    f'<div class="correo-box">{correo["cuerpo"]}</div>',
                    unsafe_allow_html=True
                )

                # Texto completo para copiar
                texto_completo = f"Asunto: {correo['asunto']}\n\n{correo['cuerpo']}"
                st.text_area(
                    "Selecciona y copia todo el texto:",
                    value  = texto_completo,
                    height = 180,
                    key    = f"textarea_{i}",
                )

        st.divider()
        st.info("💡 **Fase 2 planeada:** Integración con Outlook para pre-llenar destinatario, asunto, cuerpo y adjuntos automáticamente.")
