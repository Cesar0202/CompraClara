-- CompraClara Data Warehouse - PostgreSQL Dimensional Star Schema DDL
-- Esquema estrella: fact_adjudicaciones, fact_contratos y dimensiones conformadas.

CREATE TABLE IF NOT EXISTS dim_tiempo (
    tiempo_id INTEGER PRIMARY KEY, -- YYYYMMDD
    fecha DATE UNIQUE NOT NULL,
    dia INTEGER NOT NULL,
    mes INTEGER NOT NULL,
    trimestre INTEGER NOT NULL,
    anio INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_dim_tiempo_anio ON dim_tiempo (anio);

CREATE TABLE IF NOT EXISTS dim_ubicacion (
    ubicacion_id SERIAL PRIMARY KEY,
    departamento VARCHAR(100) NOT NULL,
    provincia VARCHAR(120) NOT NULL DEFAULT 'NO ESPECIFICADO',
    distrito VARCHAR(120) NOT NULL DEFAULT 'NO ESPECIFICADO',
    ubigeo VARCHAR(10),
    CONSTRAINT uq_dim_ubicacion_geo UNIQUE (departamento, provincia, distrito)
);
CREATE INDEX IF NOT EXISTS ix_dim_ubicacion_depto ON dim_ubicacion (departamento);

CREATE TABLE IF NOT EXISTS dim_entidades (
    entidad_id SERIAL PRIMARY KEY,
    entidad_key VARCHAR(64) UNIQUE NOT NULL,
    codconsucode VARCHAR(32),
    ruc VARCHAR(11),
    nombre VARCHAR(300) NOT NULL,
    departamento VARCHAR(100),
    provincia VARCHAR(120),
    distrito VARCHAR(120),
    codigo_siaf VARCHAR(32),
    estado VARCHAR(40),
    source_system VARCHAR(32) NOT NULL DEFAULT 'ocds'
);
CREATE INDEX IF NOT EXISTS ix_dim_entidades_ruc ON dim_entidades (ruc);
CREATE INDEX IF NOT EXISTS ix_dim_entidades_nombre ON dim_entidades (nombre);

CREATE TABLE IF NOT EXISTS dim_proveedores (
    proveedor_id SERIAL PRIMARY KEY,
    proveedor_key VARCHAR(80) UNIQUE NOT NULL,
    ruc VARCHAR(11),
    razon_social VARCHAR(300) NOT NULL,
    tipo_proveedor VARCHAR(64),
    departamento VARCHAR(100),
    provincia VARCHAR(120),
    distrito VARCHAR(120)
);
CREATE INDEX IF NOT EXISTS ix_dim_proveedores_ruc ON dim_proveedores (ruc);
CREATE INDEX IF NOT EXISTS ix_dim_proveedores_razon ON dim_proveedores (razon_social);

CREATE TABLE IF NOT EXISTS dim_procedimientos (
    procedimiento_id SERIAL PRIMARY KEY,
    ocid VARCHAR(100) UNIQUE NOT NULL,
    tender_id VARCHAR(64),
    titulo VARCHAR(500),
    tipo_procedimiento VARCHAR(180),
    modalidad VARCHAR(80),
    objeto_contractual VARCHAR(80),
    estado VARCHAR(80),
    fecha_publicacion TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_dim_proc_tipo ON dim_procedimientos (tipo_procedimiento);
CREATE INDEX IF NOT EXISTS ix_dim_proc_objeto ON dim_procedimientos (objeto_contractual);

CREATE TABLE IF NOT EXISTS fact_adjudicaciones (
    adjudicacion_sk SERIAL PRIMARY KEY,
    adjudicacion_id VARCHAR(120) UNIQUE NOT NULL,
    procedimiento_id INTEGER NOT NULL REFERENCES dim_procedimientos(procedimiento_id),
    proveedor_id INTEGER REFERENCES dim_proveedores(proveedor_id),
    entidad_id INTEGER REFERENCES dim_entidades(entidad_id),
    tiempo_id INTEGER NOT NULL REFERENCES dim_tiempo(tiempo_id),
    ubicacion_id INTEGER REFERENCES dim_ubicacion(ubicacion_id),
    ocid VARCHAR(100) NOT NULL,
    objeto_contractual VARCHAR(80),
    moneda VARCHAR(10) NOT NULL DEFAULT 'PEN',
    monto_referencial DOUBLE PRECISION,
    monto_adjudicado DOUBLE PRECISION NOT NULL,
    cantidad_items INTEGER NOT NULL DEFAULT 1,
    cantidad_postores INTEGER,
    fecha_adjudicacion DATE NOT NULL,
    run_id VARCHAR(64) NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_fact_adj_entidad ON fact_adjudicaciones (entidad_id);
CREATE INDEX IF NOT EXISTS ix_fact_adj_proveedor ON fact_adjudicaciones (proveedor_id);
CREATE INDEX IF NOT EXISTS ix_fact_adj_tiempo ON fact_adjudicaciones (tiempo_id);
CREATE INDEX IF NOT EXISTS ix_fact_adj_ubicacion ON fact_adjudicaciones (ubicacion_id);
CREATE INDEX IF NOT EXISTS ix_fact_adj_fecha ON fact_adjudicaciones (fecha_adjudicacion);

CREATE TABLE IF NOT EXISTS fact_contratos (
    contrato_sk SERIAL PRIMARY KEY,
    contrato_id VARCHAR(120) UNIQUE NOT NULL,
    adjudicacion_id VARCHAR(120),
    procedimiento_id INTEGER NOT NULL REFERENCES dim_procedimientos(procedimiento_id),
    ocid VARCHAR(100) NOT NULL,
    titulo VARCHAR(500),
    moneda VARCHAR(10) NOT NULL DEFAULT 'PEN',
    monto_contrato DOUBLE PRECISION,
    fecha_firma DATE,
    fecha_inicio DATE,
    fecha_fin DATE,
    duracion_dias INTEGER,
    run_id VARCHAR(64) NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_fact_con_ocid ON fact_contratos (ocid);
