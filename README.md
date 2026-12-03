# CompraClara — Ingeniería de Datos y Analítica de Contrataciones Públicas del Perú

Plataforma modular de **Data Engineering**, **Data Lake (Medallion)**, **Data Warehouse Dimensional**, **Calidad/Observabilidad de Datos**, **Analítica Estadística** y **Exploración BI** sobre contrataciones públicas oficiales del Estado peruano.

---

## 1. Problema que resuelve

La información oficial de contrataciones públicas del Perú se distribuye entre múltiples portales y formatos (API JSON/ZIP OCDS, CSV delimitados por tubería y archivos XLSX en CONOSCE). **CompraClara** centraliza, normaliza, valida y modela esta información en un esquema estrella unificado, permitiendo analizar:

- Distribución nacional, regional y temporal del gasto adjudicado.
- Ranking y concentración de proveedores y entidades contratantes.
- Trazabilidad completa por `ocid` (Open Contracting ID) y comparación entre monto referencial y adjudicado.
- Señales estadísticas exploratorias (anomalías de monto y concentración HHI) sobre grupos homogéneos.
- Observabilidad de pipelines (duración, filas procesadas/rechazadas, duplicados) y reglas de calidad.

---

## 2. Arquitectura General y Flujo del Pipeline

```mermaid
flowchart LR
    A["OECE OCDS API v1<br/>(ZIP CSV + SHA)"] --> B["Bronze Layer<br/>(Raw + Manifest)"]
    C["CONOSCE Datos Abiertos<br/>(CSV / XLSX)"] --> B
    B --> D["Normalizador Python<br/>(Pandas + PyArrow)"]
    D --> E["Silver Layer<br/>(Parquet + Quarantine)"]
    E --> F["Data Warehouse<br/>(PostgreSQL / SQLite)"]
    F --> G["dbt Core<br/>(Staging + Marts + Tests)"]
    F --> H["Gold Layer<br/>(Parquet Analítico)"]
    F --> I["Calidad & Anomalías<br/>(ops_* & analytics_*)"]
    F --> J["FastAPI REST<br/>(/api/v1/*)"]
    J --> K["React + TypeScript<br/>(8 Módulos BI)"]
```

**Orquestación:** Apache Airflow (`orchestration/dags/compraclara_etl_dag.py`).

---

## 3. Fuentes Oficiales Utilizadas

1. **Portal de Contrataciones Abiertas OCDS — OECE** (`https://contratacionesabiertas.oece.gob.pe/`)
   - *Nota:* El antiguo dominio `osce.gob.pe` migró a `oece.gob.pe`.
   - Endpoints: `/api/v1/files`, `/api/v1/file/seace_v3/csv/{year}/{month}/`, `/api/v1/records`.
2. **Portal de Datos Abiertos CONOSCE — OECE** (`https://bi.seace.gob.pe/pentaho/api/repos/%3Apublic%3Aportal%3Adatosabiertos.html/content?password=key&userid=public`)
   - `entidades_contratantes.csv`, `Diccionario.xlsx`.

Ver detalle completo en [fase1_investigacion_fuentes.md](docs/architecture/fase1_investigacion_fuentes.md) y [modelo_dimensional.md](docs/data_dictionary/modelo_dimensional.md).

---

## 4. Estructura del Repositorio

```text
compraclara/
├── ingestion/          # Conectores OCDS/CONOSCE, Storage (Local/MinIO S3), Normalizador, Runner
├── orchestration/      # DAGs de Apache Airflow
├── data_lake/          # Capas Bronze, Silver (y Quarantine), Gold
├── warehouse/          # Modelos SQLAlchemy, DDL PostgreSQL y Loader idempotente
├── dbt/                # Modelos SQL staging/marts y tests de integridad
├── data_quality/       # Motor de validaciones SQL + persistencia en ops_quality_checks
├── analytics/          # Detección estadística de anomalías (IQR, MAD Z-score, HHI)
├── backend/            # API REST FastAPI + Swagger/OpenAPI
├── frontend/           # SPA React + TypeScript + Tailwind + Recharts + TanStack Query
├── infrastructure/     # Dockerfiles, Nginx, Postgres init
├── docs/               # Investigación de fuentes y diccionario de datos
├── tests/              # Pruebas unitarias y de integración (fixtures sintéticos aislados)
└── docker-compose.yml
```

---

## 5. Ejecución Local (sin Docker)

### 1. Ejecutar el Pipeline ETL/ELT sobre datos reales
```bash
pip install -r requirements.txt

# Carga incremental por meses específicos
python -m ingestion.run_pipeline --months 2026-10 2026-11 2026-12

# Backfill automático por año(s) completo(s) vía API /api/v1/files
python -m ingestion.run_pipeline --years 2025 2026

# Backfill completo de todo el histórico disponible
python -m ingestion.run_pipeline --all
```

### 2. Levantar el Backend FastAPI
```bash
uvicorn backend.app.main:app --reload --port 8000
# Documentación Swagger: http://localhost:8000/docs
```

### 3. Levantar el Frontend React
```bash
cd frontend
npm install
npm run dev
# Abrir http://localhost:5173
```

---

## 6. Ejecución con Docker Compose (PostgreSQL + MinIO + Airflow + FastAPI + React)

```bash
cp .env.example .env
docker compose up --build -d
```

Servicios expuestos:
- **Frontend:** `http://localhost:3000`
- **FastAPI / Swagger:** `http://localhost:8000/docs`
- **Airflow UI:** `http://localhost:8080` (`admin` / `admin`)
- **MinIO Console:** `http://localhost:9001`

---

## 7. Pruebas Automatizadas

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -v
```

---

## 8. Decisiones Técnicas y Limitaciones Conocidas

- **Monedas mixtas:** Las consultas analíticas reportan montos en `PEN` (Soles) para evitar sumar divisas heterogéneas sin tipo de cambio oficial.
- **Enfoque de anomalías:** Las alertas estadísticas son señales exploratorias (IQR, Z-score robusto por grupo homogéneo, participación porcentual e índice HHI); no constituyen acusación ni prueba de irregularidad.
- **Sin Kafka/Spark:** El volumen mensual (~14 MB comprimidos por mes en `seace_v3`) es procesado eficientemente con `pandas`, `pyarrow` y `PostgreSQL` sin sobre-ingeniería.
