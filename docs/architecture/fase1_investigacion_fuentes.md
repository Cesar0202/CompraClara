# Fase 1 — Investigación de Fuentes Oficiales y Viabilidad

**Fecha de verificación:** 2026-12-02  
**Estado:** Completada con descargas reales y verificación de esquemas.

---

## 1. Resumen Ejecutivo

Se verificó la accesibilidad, estructura, formatos, identificadores naturales y limitaciones de las dos fuentes oficiales de contrataciones públicas del Estado peruano:

1. **Portal de Contrataciones Abiertas OCDS (OECE)** — Fuente principal.
2. **Portal de Datos Abiertos CONOSCE / OECE** — Fuente complementaria.

> **Hallazgo crítico de dominio:** El dominio histórico `contratacionesabiertas.osce.gob.pe` ya no resuelve DNS (`no such host`) debido a la transición institucional de OSCE a **OECE** (Organismo Especializado para las Contrataciones Públicas Eficientes). El portal oficial vigente es `https://contratacionesabiertas.oece.gob.pe/`.

---

## 2. Fuente Principal: Portal de Contrataciones Abiertas OCDS (OECE)

- **URL base:** `https://contratacionesabiertas.oece.gob.pe`
- **Licencia:** Creative Commons Attribution 4.0 International (CC BY 4.0). Acceso abierto sin API key.
- **Estándar:** OCDS 1.1 con extensiones oficiales de Perú (`ocds_department_extension`, `ocds_currencyname_extension`, `ocds_exchangeRate_extension`, `ocds_releasesource_extension`, `ocds_datasegmentation_extension`).

### Endpoints verificados

| Endpoint | Método | Descripción | Formato |
| :--- | :--- | :--- | :--- |
| `/api/v1/files?page=1&paginateBy=10` | `GET` | Catálogo paginado de paquetes mensuales (`seace_v3`, `seace_v2`, `seace_v1`) | JSON |
| `/api/v1/file/{source}/{type}/{year}/{month}/` | `GET` | Descarga masiva mensual (`type`: `csv`, `csv_es`, `xlsx`, `xlsx_es`, `json`, `sha`) | ZIP / SHA-256 |
| `/api/v1/records?page=N&paginateBy=M` | `GET` | Paquetes compilados OCDS (`compiledRelease`, `ocid`, `releases`) | JSON |
| `/api/v1/releases?page=N&paginateBy=M` | `GET` | Paquetes de releases individuales OCDS | JSON |

### Estructura real del paquete CSV mensual (`seace_v3/csv/{year}/{month}/`)

Cada archivo ZIP contiene tablas normalizadas derivadas del estándar OCDS:
- `records.csv`: `ocid`, `compiledRelease/id`, `compiledRelease/date`, `compiledRelease/buyer/id`, `compiledRelease/buyer/name`, `compiledRelease/tender/id`, `compiledRelease/tender/title`, `compiledRelease/tender/procurementMethod`, `compiledRelease/tender/procurementMethodDetails`, `compiledRelease/tender/mainProcurementCategory`, `compiledRelease/tender/value/amount`, `compiledRelease/tender/value/currency`, `compiledRelease/tender/value/amount_PEN`, `compiledRelease/tender/numberOfTenderers`, etc.
- `com_parties.csv`: `ocid`, `compiledRelease/parties/0/id`, `name`, `identifier/id`, `identifier/scheme` (`PE-CONSUCODE` o `PE-RUC`), `address/department`, `address/region`, `address/locality`, `roles`.
- `com_par_additionalIdentifiers.csv`: `ocid`, `parties/0/id`, `additionalIdentifiers/0/id` (`PE-RUC`).
- `com_awards.csv`: `ocid`, `awards/0/id`, `awards/0/value/amount`, `currency`, `currencyName`, `date`.
- `com_awa_suppliers.csv`: `ocid`, `awards/0/id`, `suppliers/0/id` (ej. `PE-RUC-20297868790`), `suppliers/0/name`.
- `com_awa_items.csv`: `ocid`, `awards/0/id`, `items/0/id`, `description`, `statusDetails`, `status`, `classification/id` (CUBSO), `classification/description`, `quantity`, `totalValue/amount`, `unit/name`.
- `com_contracts.csv`: `ocid`, `contracts/0/id`, `awardID`, `title`, `period/startDate`, `period/endDate`, `period/durationInDays`, `value/amount`, `currency`, `dateSigned`.

---

## 3. Fuente Complementaria: Portal de Datos Abiertos CONOSCE (OECE)

- **Portal web:** `https://bi.seace.gob.pe/pentaho/api/repos/%3Apublic%3Aportal%3Adatosabiertos.html/content?password=key&userid=public`
- **Repositorio de archivos:** `https://conosce.osce.gob.pe/buscador/assets/67ae6c4a/reportes/`
- **Mecanismo de acceso:** Descarga directa de archivos estáticos/programados (CSV y XLSX), **no cuenta con API REST**.

### Conjuntos y diccionarios verificados

| Conjunto | Ruta / Formato | Claves y Observaciones |
| :--- | :--- | :--- |
| **Diccionario de Datos Oficial** | `Diccionario.xlsx` (52 KB, 23 hojas) | Documenta PAC, Convocatoria, Nulos, Desiertos, Adjudicación, Consorcio, Contratos, Órdenes, Entidades, Penalidades, Sanciones |
| **Entidades Contratantes** | `entidadescontratantes/entidades_contratantes.csv` (CSV delimitado por `\|`, ~378 KB) | `RUC`, `NOMBRE_DE_ENTIDAD`, `DEPARTAMENTO`, `PROVINCIA`, `DISTRITO`, `CODIGO_SIAF`, `CODCONSUCODE`, `ESTADO`, `ULTIMAACTUALIZACION` |
| **Sancionados / Penalidades** | `sancionados/sancionados.csv`, `penalidades/penalidades.csv` | CSV con RUC del proveedor sancionado o penalizado |
| **Adjudicaciones / Consorcios / Órdenes / Desiertos / Nulos** | Archivos anuales `.xlsx` (ej. `adjudicaciones/{y}/ADJUDICACIONES{y}_0.xlsx`) | Descarga por año; requiere `openpyxl` para lectura |

---

## 4. Claves Naturales, Relaciones y Reglas de Resolución

1. **Entidades contratantes (`OCDS` ↔ `CONOSCE Entidades`):**
   - En OCDS, `buyer/id` tiene el formato `PE-CONSUCODE-{CODCONSUCODE}` (ej. `PE-CONSUCODE-10249`).
   - En `com_par_additionalIdentifiers.csv`, las entidades también reportan `scheme = PE-RUC` con su número de RUC.
   - En `entidades_contratantes.csv`, existen ambos identificadores: `CODCONSUCODE` y `RUC`, además de `DEPARTAMENTO`, `PROVINCIA`, `DISTRITO`.
   - **Regla de resolución:** Extraer `codconsucode` numérico de `PE-CONSUCODE-*` y `ruc` de `PE-RUC-*`, enriqueciendo `dim_entidades` y `dim_ubicacion` con la jerarquía geográfica oficial de `entidades_contratantes.csv` cuando falte en OCDS.

2. **Proveedores (`OCDS` ↔ `CONOSCE Sancionados/Consorcios`):**
   - En OCDS `com_awa_suppliers.csv`, `suppliers/0/id` usa el formato `PE-RUC-{RUC}` (o identificador extranjero si aplica).
   - Se normaliza extrayendo el RUC de 11 dígitos como clave natural principal (`ruc`), manteniendo `raw_supplier_id` para trazabilidad.

3. **Procedimientos, Adjudicaciones y Contratos:**
   - `ocid` es la clave natural universal del procedimiento en OCDS (`ocds-dgv273-seacev3-{tender_id}`).
   - `award_id` (`awards/0/id`) vincula `fact_adjudicaciones` con `com_awa_suppliers`, `com_awa_items` y `com_contracts.awardID`.

---

## 5. Limitaciones Conocidas

1. **Monedas mixtas:** Los montos pueden venir en `PEN` o `USD` (u otras monedas). No deben sumarse montos sin filtrar o convertir por moneda; la plataforma reportará montos en `PEN` (Soles) utilizando `amount_PEN` cuando exista o separando claramente la moneda original.
2. **Ubigeos incompletos:** OCDS provee `department`, `region` y `locality` en texto libre en `com_parties`, pero no siempre incluye código UBIGEO INEI de 6 dígitos. Se normalizarán los nombres de departamento/provincia/distrito sin inventar UBIGEOs.
3. **Diferencia temporal entre adjudicación y contrato:** Un procedimiento adjudicado puede no tener contrato suscrito aún (por impugnaciones o plazos legales).
4. **Cobertura de `monto_referencial`:** En ciertos tipos de procedimiento o etapas, `tender/value/amount` puede ser nulo o reservado (`hasTenderInformationProtectedByLaw`).

---

## 6. Arquitectura Definitiva

- **Ingesta (`ingestion/`):** Conectores modulares en Python (`httpx` + `tenacity` para reintentos + `pandas`/`pyarrow`) que descargan paquetes mensuales OCDS (`seace_v3` CSV ZIP + verificación SHA-256) y datasets CONOSCE (`entidades_contratantes.csv`, `sancionados.csv`).
- **Data Lake (`MinIO` / S3):**
  - `bronze/`: Archivos originales intactos (`.zip`, `.csv`, `.json`) particionados por `source/year/month/run_id` + manifiesto `_manifest.json`.
  - `silver/`: Tablas Parquet normalizadas, tipadas, deduplicadas por clave natural, con registros inválidos separados en `silver/quarantine/`.
  - `gold/`: Tablas analíticas curadas en Parquet listas para consumo o respaldo.
- **Data Warehouse (`PostgreSQL`):** Esquema estrella en `dw` (`fact_adjudicaciones`, `fact_contratos`, `dim_proveedores`, `dim_entidades`, `dim_tiempo`, `dim_ubicacion`, `dim_procedimientos`), esquema `silver` para staging, esquema `analytics` para anomalías estadísticas, y esquema `ops` para trazabilidad y observabilidad (`pipeline_runs`, `quality_checks`).
- **Transformaciones (`dbt/`):** Proyecto dbt Core (`dbt-postgres`) con modelos staging, marts dimensionales, tests de integridad (`unique`, `not_null`, `relationships`) y linaje.
- **Calidad de Datos (`data_quality/`):** Motor de validación en Python + SQL que verifica nulos, duplicados, montos negativos, fechas inválidas, integridad referencial y persiste métricas en `ops.quality_checks`.
- **Analítica (`analytics/`):** Detección estadística de anomalías (Z-score robusto / MAD, IQR, índice de concentración HHI y participación por entidad/categoría) sobre grupos homogéneos, almacenando alertas explicables en `analytics.anomalias_estadisticas`.
- **Orquestación (`orchestration/`):** DAGs de Apache Airflow (`compraclara_etl_ocds`, `compraclara_conosce_ref`) con idempotencia, control incremental y registro de métricas.
- **Backend (`backend/`):** FastAPI con SQLAlchemy, paginación, filtros dinámicos, OpenAPI/Swagger y endpoints para Overview, Proveedores, Entidades, Contrataciones, Geografía, Anomalías y Observabilidad.
- **Frontend (`frontend/`):** React + TypeScript + Vite + Tailwind CSS + Recharts + TanStack Query + React Router con diseño sobrio de inteligencia de datos.
