"""Public Entities (Entidades Públicas) analysis router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.deps import get_db

router = APIRouter(prefix="/entidades", tags=["Entidades"])


@router.get("")
def list_entidades(
    q: str | None = Query(None, description="Buscar por nombre o RUC"),
    departamento: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    clauses = ["f.moneda = 'PEN'"]
    params: dict = {}
    if q:
        clauses.append("(LOWER(e.nombre) LIKE :q OR e.ruc LIKE :q)")
        params["q"] = f"%{q.strip().lower()}%"
    if departamento:
        clauses.append("e.departamento = :departamento")
        params["departamento"] = departamento.upper()

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * page_size
    params["limit"] = page_size
    params["offset"] = offset

    total = db.execute(
        text(
            f"""
            SELECT COUNT(DISTINCT e.entidad_id)
            FROM dim_entidades e
            JOIN fact_adjudicaciones f ON f.entidad_id = e.entidad_id
            WHERE {where_sql}
            """
        ),
        params,
    ).scalar() or 0

    rows = db.execute(
        text(
            f"""
            SELECT
                e.entidad_key,
                e.ruc,
                e.nombre,
                e.departamento,
                e.provincia,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad_adjudicaciones,
                COUNT(DISTINCT f.procedimiento_id) AS cantidad_procedimientos,
                COUNT(DISTINCT f.proveedor_id) AS proveedores_unicos,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_total_pen
            FROM dim_entidades e
            JOIN fact_adjudicaciones f ON f.entidad_id = e.entidad_id
            WHERE {where_sql}
            GROUP BY e.entidad_id, e.entidad_key, e.ruc, e.nombre, e.departamento, e.provincia
            ORDER BY monto_total_pen DESC
            LIMIT :limit OFFSET :offset
            """
        ),
        params,
    ).mappings().all()

    return {
        "total": int(total),
        "page": page,
        "page_size": page_size,
        "items": [dict(r) for r in rows],
    }


@router.get("/{entidad_key}")
def get_entidad_detail(entidad_key: str, db: Session = Depends(get_db)):
    ent = db.execute(
        text("SELECT * FROM dim_entidades WHERE entidad_key = :k OR ruc = :k LIMIT 1"),
        {"k": entidad_key},
    ).mappings().first()
    if not ent:
        raise HTTPException(status_code=404, detail="Entidad no encontrada")

    eid = ent["entidad_id"]
    summary = db.execute(
        text(
            """
            SELECT
                COUNT(DISTINCT adjudicacion_id) AS cantidad_adjudicaciones,
                COUNT(DISTINCT procedimiento_id) AS cantidad_procedimientos,
                COUNT(DISTINCT proveedor_id) AS proveedores_unicos,
                COALESCE(SUM(monto_adjudicado), 0) AS monto_total_pen
            FROM fact_adjudicaciones
            WHERE entidad_id = :eid AND moneda = 'PEN'
            """
        ),
        {"eid": eid},
    ).mappings().one()

    top_proveedores = db.execute(
        text(
            """
            SELECT
                p.proveedor_key,
                p.ruc,
                p.razon_social,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            FROM fact_adjudicaciones f
            JOIN dim_proveedores p ON f.proveedor_id = p.proveedor_id
            WHERE f.entidad_id = :eid AND f.moneda = 'PEN'
            GROUP BY p.proveedor_key, p.ruc, p.razon_social
            ORDER BY monto_pen DESC
            LIMIT 10
            """
        ),
        {"eid": eid},
    ).mappings().all()

    por_objeto = db.execute(
        text(
            """
            SELECT
                COALESCE(objeto_contractual, 'No especificado') AS objeto_contractual,
                COUNT(DISTINCT adjudicacion_id) AS cantidad,
                COALESCE(SUM(monto_adjudicado), 0) AS monto_pen
            FROM fact_adjudicaciones
            WHERE entidad_id = :eid AND moneda = 'PEN'
            GROUP BY 1
            ORDER BY monto_pen DESC
            """
        ),
        {"eid": eid},
    ).mappings().all()

    evolucion = db.execute(
        text(
            """
            SELECT
                t.anio,
                t.mes,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            FROM fact_adjudicaciones f
            JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id
            WHERE f.entidad_id = :eid AND f.moneda = 'PEN'
            GROUP BY t.anio, t.mes
            ORDER BY t.anio, t.mes
            """
        ),
        {"eid": eid},
    ).mappings().all()

    return {
        "entidad": dict(ent),
        "resumen": dict(summary),
        "top_proveedores": [dict(r) for r in top_proveedores],
        "por_objeto": [dict(r) for r in por_objeto],
        "evolucion_mensual": [{**dict(r), "periodo": f"{r['anio']}-{int(r['mes']):02d}"} for r in evolucion],
    }
