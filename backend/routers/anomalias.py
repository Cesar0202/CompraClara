"""Statistical anomalies (Anomalías estadísticas) router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.deps import get_db

router = APIRouter(prefix="/anomalias", tags=["Anomalías"])


@router.get("")
def list_anomalias(
    indicador: str | None = None,
    severidad: str | None = None,
    tipo_entidad_afectada: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    clauses = ["1=1"]
    params: dict = {}
    if indicador:
        clauses.append("indicador = :indicador")
        params["indicador"] = indicador
    if severidad:
        clauses.append("severidad = :severidad")
        params["severidad"] = severidad
    if tipo_entidad_afectada:
        clauses.append("tipo_entidad_afectada = :tipo")
        params["tipo"] = tipo_entidad_afectada

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * page_size
    params["limit"] = page_size
    params["offset"] = offset

    total = db.execute(text(f"SELECT COUNT(*) FROM analytics_anomalias WHERE {where_sql}"), params).scalar() or 0

    rows = db.execute(
        text(
            f"""
            SELECT
                id,
                run_id,
                indicador,
                tipo_entidad_afectada,
                registro_id,
                registro_nombre,
                grupo_comparacion,
                metodo,
                valor_observado,
                referencia_estadistica,
                score_anomalia,
                severidad,
                explicacion,
                fecha_analisis
            FROM analytics_anomalias
            WHERE {where_sql}
            ORDER BY score_anomalia DESC, id ASC
            LIMIT :limit OFFSET :offset
            """
        ),
        params,
    ).mappings().all()

    resumen_severidad = db.execute(
        text("SELECT severidad, COUNT(*) AS cantidad FROM analytics_anomalias GROUP BY severidad")
    ).mappings().all()

    resumen_indicador = db.execute(
        text("SELECT indicador, COUNT(*) AS cantidad FROM analytics_anomalias GROUP BY indicador ORDER BY cantidad DESC")
    ).mappings().all()

    return {
        "disclaimer": (
            "Las alertas mostradas son señales estadísticas exploratorias basadas en distribuciones "
            "comparables. No constituyen prueba de irregularidad, fraude o ilegalidad."
        ),
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "resumen_severidad": [dict(r) for r in resumen_severidad],
        "resumen_indicador": [dict(r) for r in resumen_indicador],
        "items": [dict(r) for r in rows],
    }
