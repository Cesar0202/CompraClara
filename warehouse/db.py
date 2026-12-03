"""SQLAlchemy models, engine factory, and schema initialization for CompraClara Data Warehouse."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    create_engine,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from ingestion.config import Settings, get_settings


class Base(DeclarativeBase):
    metadata = MetaData()


class DimTiempo(Base):
    __tablename__ = "dim_tiempo"

    tiempo_id = Column(Integer, primary_key=True)  # YYYYMMDD
    fecha = Column(Date, unique=True, nullable=False)
    dia = Column(Integer, nullable=False)
    mes = Column(Integer, nullable=False)
    trimestre = Column(Integer, nullable=False)
    anio = Column(Integer, nullable=False, index=True)


class DimUbicacion(Base):
    __tablename__ = "dim_ubicacion"

    ubicacion_id = Column(Integer, primary_key=True, autoincrement=True)
    departamento = Column(String(100), nullable=False, index=True)
    provincia = Column(String(120), nullable=False, default="NO ESPECIFICADO")
    distrito = Column(String(120), nullable=False, default="NO ESPECIFICADO")
    ubigeo = Column(String(10), nullable=True)

    __table_args__ = (
        Index("ix_dim_ubicacion_geo", "departamento", "provincia", "distrito", unique=True),
    )


class DimEntidades(Base):
    __tablename__ = "dim_entidades"

    entidad_id = Column(Integer, primary_key=True, autoincrement=True)
    entidad_key = Column(String(64), unique=True, nullable=False, index=True)
    codconsucode = Column(String(32), nullable=True, index=True)
    ruc = Column(String(11), nullable=True, index=True)
    nombre = Column(String(300), nullable=False, index=True)
    departamento = Column(String(100), nullable=True, index=True)
    provincia = Column(String(120), nullable=True)
    distrito = Column(String(120), nullable=True)
    codigo_siaf = Column(String(32), nullable=True)
    estado = Column(String(40), nullable=True)
    source_system = Column(String(32), nullable=False, default="ocds")


class DimProveedores(Base):
    __tablename__ = "dim_proveedores"

    proveedor_id = Column(Integer, primary_key=True, autoincrement=True)
    proveedor_key = Column(String(80), unique=True, nullable=False, index=True)
    ruc = Column(String(11), nullable=True, index=True)
    razon_social = Column(String(300), nullable=False, index=True)
    tipo_proveedor = Column(String(64), nullable=True)
    departamento = Column(String(100), nullable=True)
    provincia = Column(String(120), nullable=True)
    distrito = Column(String(120), nullable=True)
    cantidad_sanciones = Column(Integer, nullable=False, default=0)
    cantidad_penalidades = Column(Integer, nullable=False, default=0)


class DimProcedimientos(Base):
    __tablename__ = "dim_procedimientos"

    procedimiento_id = Column(Integer, primary_key=True, autoincrement=True)
    ocid = Column(String(100), unique=True, nullable=False, index=True)
    tender_id = Column(String(64), nullable=True, index=True)
    titulo = Column(String(500), nullable=True)
    tipo_procedimiento = Column(String(180), nullable=True, index=True)
    modalidad = Column(String(80), nullable=True)
    objeto_contractual = Column(String(80), nullable=True, index=True)
    estado = Column(String(80), nullable=True, index=True)
    fecha_publicacion = Column(DateTime, nullable=True)


class FactAdjudicaciones(Base):
    __tablename__ = "fact_adjudicaciones"

    adjudicacion_sk = Column(Integer, primary_key=True, autoincrement=True)
    adjudicacion_id = Column(String(120), unique=True, nullable=False, index=True)
    procedimiento_id = Column(Integer, ForeignKey("dim_procedimientos.procedimiento_id"), nullable=False, index=True)
    proveedor_id = Column(Integer, ForeignKey("dim_proveedores.proveedor_id"), nullable=True, index=True)
    entidad_id = Column(Integer, ForeignKey("dim_entidades.entidad_id"), nullable=True, index=True)
    tiempo_id = Column(Integer, ForeignKey("dim_tiempo.tiempo_id"), nullable=False, index=True)
    ubicacion_id = Column(Integer, ForeignKey("dim_ubicacion.ubicacion_id"), nullable=True, index=True)

    ocid = Column(String(100), nullable=False, index=True)
    objeto_contractual = Column(String(80), nullable=True, index=True)
    moneda = Column(String(10), nullable=False, default="PEN")
    monto_referencial = Column(Float, nullable=True)
    monto_adjudicado = Column(Float, nullable=False)
    cantidad_items = Column(Integer, nullable=False, default=1)
    cantidad_postores = Column(Integer, nullable=True)
    fecha_adjudicacion = Column(Date, nullable=False, index=True)
    run_id = Column(String(64), nullable=False, index=True)


class FactContratos(Base):
    __tablename__ = "fact_contratos"

    contrato_sk = Column(Integer, primary_key=True, autoincrement=True)
    contrato_id = Column(String(120), unique=True, nullable=False, index=True)
    adjudicacion_id = Column(String(120), nullable=True, index=True)
    procedimiento_id = Column(Integer, ForeignKey("dim_procedimientos.procedimiento_id"), nullable=False, index=True)
    ocid = Column(String(100), nullable=False, index=True)
    titulo = Column(String(500), nullable=True)
    moneda = Column(String(10), nullable=False, default="PEN")
    monto_contrato = Column(Float, nullable=True)
    fecha_firma = Column(Date, nullable=True)
    fecha_inicio = Column(Date, nullable=True)
    fecha_fin = Column(Date, nullable=True)
    duracion_dias = Column(Integer, nullable=True)
    run_id = Column(String(64), nullable=False)


class OpsPipelineRun(Base):
    __tablename__ = "ops_pipeline_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), unique=True, nullable=False, index=True)
    pipeline_name = Column(String(100), nullable=False)
    source_name = Column(String(100), nullable=False)
    status = Column(String(32), nullable=False)  # running, success, failed
    started_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    finished_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    rows_extracted = Column(Integer, nullable=False, default=0)
    rows_processed = Column(Integer, nullable=False, default=0)
    rows_inserted = Column(Integer, nullable=False, default=0)
    rows_updated = Column(Integer, nullable=False, default=0)
    rows_rejected = Column(Integer, nullable=False, default=0)
    duplicates_detected = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)


class OpsQualityCheck(Base):
    __tablename__ = "ops_quality_checks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), nullable=False, index=True)
    dataset = Column(String(100), nullable=False)
    check_name = Column(String(120), nullable=False)
    passed = Column(Boolean, nullable=False)
    metric_value = Column(Float, nullable=True)
    threshold = Column(String(64), nullable=True)
    details = Column(Text, nullable=True)
    checked_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class AnalyticsAnomalia(Base):
    __tablename__ = "analytics_anomalias"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), nullable=False, index=True)
    indicador = Column(String(120), nullable=False, index=True)
    tipo_entidad_afectada = Column(String(40), nullable=False)  # adjudicacion, proveedor, entidad
    registro_id = Column(String(120), nullable=False, index=True)
    registro_nombre = Column(String(300), nullable=True)
    grupo_comparacion = Column(String(200), nullable=False)
    metodo = Column(String(80), nullable=False)
    valor_observado = Column(Float, nullable=False)
    referencia_estadistica = Column(Float, nullable=False)
    score_anomalia = Column(Float, nullable=False)
    severidad = Column(String(20), nullable=False)  # alta, media, baja
    explicacion = Column(Text, nullable=False)
    fecha_analisis = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


def get_engine(settings: Settings | None = None) -> Engine:
    cfg = settings or get_settings()
    url = cfg.database_url
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    if url.startswith("sqlite:///"):
        db_path = Path(url.replace("sqlite:///", "", 1))
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return create_engine(url, connect_args={"check_same_thread": False})
    return create_engine(url, pool_pre_ping=True)


def init_warehouse_schema(engine: Engine | None = None) -> Engine:
    from sqlalchemy import inspect, text

    eng = engine or get_engine()
    Base.metadata.create_all(bind=eng)
    insp = inspect(eng)
    if "dim_proveedores" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("dim_proveedores")}
        with eng.begin() as conn:
            if "cantidad_sanciones" not in cols:
                conn.execute(text("ALTER TABLE dim_proveedores ADD COLUMN cantidad_sanciones INTEGER NOT NULL DEFAULT 0"))
            if "cantidad_penalidades" not in cols:
                conn.execute(text("ALTER TABLE dim_proveedores ADD COLUMN cantidad_penalidades INTEGER NOT NULL DEFAULT 0"))
    return eng


def get_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    eng = engine or get_engine()
    return sessionmaker(bind=eng, autoflush=False, autocommit=False)
