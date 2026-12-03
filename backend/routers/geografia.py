"""Geographic distribution (Análisis geográfico) router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.deps import get_db

router = APIRouter(prefix="/geografia", tags=["Geografía"])


@router.get("")
def get_geografia(
    anio: int | None = Query(None, ge=2000, le=2100),
    departamento: str | None = None,
    db: Session = Depends(get_db),
):
    clauses = ["f.moneda = 'PEN'"]
    params: dict = {}
    if anio is not None:
        clauses.append("t.anio = :anio")
        params["anio"] = anio
    if departamento:
        clauses.append("u.departamento = :departamento")
        params["departamento"] = departamento.upper()

    where_sql = " AND ".join(clauses)

    departamentos = db.execute(
        text(
            f"""
            SELECT
                COALESCE(u.departamento, 'NO ESPECIFICADO') AS departamento,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad_adjudicaciones,
                COUNT(DISTINCT f.procedimiento_id) AS cantidad_procedimientos,
                COUNT(DISTINCT f.proveedor_id) AS cantidad_proveedores,
                COUNT(DISTINCT f.entidad_id) AS cantidad_entidades,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_total_pen
            FROM fact_adjudicaciones f
            JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id
            LEFT JOIN dim_ubicacion u ON f.ubicacion_id = u.ubicacion_id
            WHERE {where_sql}
            GROUP BY 1
            ORDER BY monto_total_pen DESC
            """
        ),
        params,
    ).mappings().all()

    provincias = db.execute(
        text(
            f"""
            SELECT
                COALESCE(u.departamento, 'NO ESPECIFICADO') AS departamento,
                COALESCE(u.provincia, 'NO ESPECIFICADO') AS provincia,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad_adjudicaciones,
                COUNT(DISTINCT f.proveedor_id) AS cantidad_proveedores,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_total_pen
            FROM fact_adjudicaciones f
            JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id
            LEFT JOIN dim_ubicacion u ON f.ubicacion_id = u.ubicacion_id
            WHERE {where_sql}
            GROUP BY 1, 2
            ORDER BY monto_total_pen DESC
            LIMIT 30
            """
        ),
        params,
    ).mappings().all()

    return {
        "departamentos": [dict(r) for r in departamentos],
        "provincias": [dict(r) for r in provincias],
    }
