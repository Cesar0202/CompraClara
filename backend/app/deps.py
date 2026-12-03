"""Database dependency and shared SQL filter helpers for FastAPI."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ingestion.config import get_settings
from warehouse.db import get_engine, get_session_factory, init_warehouse_schema

_engine: Engine | None = None


def get_dw_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = init_warehouse_schema(get_engine(get_settings()))
    return _engine


def get_db() -> Generator[Session, None, None]:
    SessionLocal = get_session_factory(get_dw_engine())
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def build_adj_filters(
    anio: int | None = None,
    departamento: str | None = None,
    provincia: str | None = None,
    entidad_key: str | None = None,
    tipo_procedimiento: str | None = None,
    objeto_contractual: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build parameterized WHERE clause for fact_adjudicaciones queries."""
    clauses = ["f.moneda = 'PEN'"]
    params: dict[str, Any] = {}
    if anio is not None:
        clauses.append("t.anio = :anio")
        params["anio"] = anio
    if departamento:
        clauses.append("u.departamento = :departamento")
        params["departamento"] = departamento.upper()
    if provincia:
        clauses.append("u.provincia = :provincia")
        params["provincia"] = provincia.upper()
    if entidad_key:
        clauses.append("e.entidad_key = :entidad_key")
        params["entidad_key"] = entidad_key
    if tipo_procedimiento:
        clauses.append("pr.tipo_procedimiento = :tipo_procedimiento")
        params["tipo_procedimiento"] = tipo_procedimiento
    if objeto_contractual:
        clauses.append("f.objeto_contractual = :objeto_contractual")
        params["objeto_contractual"] = objeto_contractual
    return " AND ".join(clauses), params
