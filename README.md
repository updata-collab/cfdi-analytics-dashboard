# 📊 CFDI Analytics Dashboard

> Herramienta profesional para empresas que buscan organizar, procesar y analizar su facturación desde un solo lugar — sin hojas de cálculo manuales, sin procesos repetitivos.

Construida con **Python + Streamlit + PostgreSQL**, permite cargar archivos CFDI del SAT, procesarlos automáticamente, almacenarlos en una base de datos local y visualizar KPIs e indicadores clave en un dashboard interactivo.

---

## 🎯 ¿Qué problema resuelve?

Las empresas que emiten facturas desde el portal del SAT terminan con decenas de archivos XML y PDF dispersos, sin visibilidad de su facturación acumulada, sin historial organizado y con procesos manuales que consumen tiempo.

**CFDI Analytics Dashboard** centraliza todo ese flujo:

```
Descargas tus XML y PDF del SAT
        ↓
Los subes a la app
        ↓
Se procesan, renombran y organizan automáticamente
        ↓
Se guardan en PostgreSQL con validación de duplicados
        ↓
Visualizas KPIs, gráficas y tabla limpia en el dashboard
        ↓
Copias el texto del correo listo para enviar en Outlook
```

---

## ✨ Funcionalidades principales

- 📤 **Carga masiva** de archivos XML y PDF del SAT en un solo paso
- 🔍 **Extracción automática** de UUID, cliente, servicio, total, fecha e impuestos directamente del CFDI
- 🔒 **Anti-duplicados** por `folio_fiscal` (UUID del SAT) — nunca se inserta una factura dos veces
- 📁 **Organización automática** — crea carpetas por mes (`Facturas/YYYY-MM/`) usando la fecha real de la factura, sin importar cuándo se procese. Todos los archivos del mismo mes se consolidan en un solo directorio con el patrón `Factura {Cliente} {Servicio} ${Total}`
- 💾 **Almacenamiento en PostgreSQL** con historial completo de archivos procesados y logs de cada operación
- 📊 **Dashboard interactivo** con filtros por fecha y gráficas de:
  - Total facturado por cliente
  - Número de facturas por cliente
  - Facturación mensual con línea de tendencia
  - Distribución por tipo de servicio
- 📈 **KPIs principales**: total facturado, número de facturas, promedio por factura, clientes activos
- 📧 **Generador de correos** con plantilla editable lista para copiar en Outlook
- 📥 **Exportación** a Excel y CSV desde el dashboard

---

## 🛠️ Stack tecnológico

| Tecnología | Uso |
|---|---|
| Python 3.11+ | Lenguaje principal |
| Streamlit | Interfaz web interactiva |
| PostgreSQL | Base de datos relacional |
| psycopg2 | Conexión a PostgreSQL |
| Pandas | Procesamiento y análisis de datos |
| Plotly | Gráficas interactivas |
| openpyxl | Exportación a Excel |
| python-dotenv | Gestión de variables de entorno |

---

## 🗂️ Estructura del proyecto

```
cfdi-analytics-dashboard/
├── app.py                  ← Interfaz principal Streamlit (4 pestañas)
├── procesamiento.py        ← Parseo de XML CFDI, limpieza, renombrado, correos
├── visualizaciones.py      ← Gráficas con Plotly
├── database.py             ← Conexión, inserción, anti-duplicados, consultas
├── config.py               ← Configuración desde variables de entorno
├── sql/
│   └── crear_tablas.sql    ← Script completo para crear la BD en PostgreSQL
├── .env.example            ← Plantilla de credenciales
├── .gitignore              ← Protege .env y archivos de facturas
├── requirements.txt
└── README.md
```

---

## 🗄️ Modelo de base de datos

```
proveedores          servicios
     │                   │
     └────────┬──────────┘
              ▼
           facturas ──────── archivos_cargados
              │
              ▼
     logs_procesamiento
```

| Tabla | Descripción |
|---|---|
| `proveedores` | Catálogo de clientes con responsable y correo |
| `servicios` | Catálogo de conceptos/descripciones de facturas |
| `facturas` | Tabla principal con todos los campos del CFDI |
| `archivos_cargados` | Log de cada sesión de carga con totales y status |
| `logs_procesamiento` | Registro detallado: insertado, duplicado o error |

---

## 🚀 Instalación

### Requisitos previos
- Python 3.11+
- PostgreSQL instalado localmente (pgAdmin recomendado)

### 1. Clonar el repositorio

```bash
git clone https://github.com/updata-collab/cfdi-analytics-dashboard.git
cd cfdi-analytics-dashboard
```

### 2. Crear entorno virtual e instalar dependencias

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac / Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Crear la base de datos en PostgreSQL

1. Abre **pgAdmin** y crea una base de datos llamada `facturas_db`
2. Abre el **Query Tool** sobre esa base de datos
3. Ejecuta el archivo `sql/crear_tablas.sql`

### 4. Configurar credenciales

```bash
cp .env.example .env
```

Edita `.env` con tus datos:

```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=facturas_db
DB_USER=postgres
DB_PASSWORD=tu_contraseña
```

### 5. Ejecutar la aplicación

```bash
streamlit run app.py
```

La app se abre en `http://localhost:8501`

---

## 📋 Flujo de uso

1. **Cargar facturas** — sube tus archivos XML y PDF del SAT juntos
2. **Procesar** — la app extrae los datos, valida duplicados y guarda en PostgreSQL
3. **Archivos renombrados** — descarga o revisa la carpeta `Facturas/{fecha}/` con los archivos organizados
4. **Dashboard** — filtra por fecha y analiza KPIs y gráficas
5. **Correos** — copia el texto del correo listo para cada cliente en Outlook
6. **Exportar** — descarga el reporte en Excel o CSV

---

## 🔐 Seguridad

- Las credenciales de PostgreSQL se manejan exclusivamente en el archivo `.env`
- El `.env` está protegido en `.gitignore` y nunca se sube al repositorio
- Los archivos XML, PDF y Excel de facturas también están excluidos del repositorio

---

## 📌 Roadmap

- [ ] Integración directa con Outlook para envío automático de correos con adjuntos
- [ ] Importación masiva desde `historico.xlsx`
- [ ] Módulo de reportes mensuales en PDF
- [ ] Soporte multi-empresa

---

## 👨‍💻 Autor

Desarrollado por **Fernando** — [github.com/updata-collab](https://github.com/updata-collab)
