"""Suppliers (Proveedores) explorer and ranking router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.deps import get_db

router = APIRouter(prefix="/proveedores", tags=["Proveedores"])


@router.get("")
def list_proveedores(
    q: str | None = Query(None, description="Buscar por razón social o RUC"),
    anio: int | None = Query(None, ge=2000, le=2100),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    clauses = ["f.moneda = 'PEN'"]
    params: dict = {}
    if q:
        clauses.append("(LOWER(p.razon_social) LIKE :q OR p.ruc LIKE :q)")
        params["q"] = f"%{q.strip().lower()}%"
    if anio is not None:
        clauses.append("t.anio = :anio")
        params["anio"] = anio

    where_sql = " AND ".join(clauses)
    offset = (page - 1) * page_size
    params["limit"] = page_size
    params["offset"] = offset

    total = db.execute(
        text(
            f"""
            SELECT COUNT(DISTINCT p.proveedor_id)
            FROM dim_proveedores p
            JOIN fact_adjudicaciones f ON f.proveedor_id = p.proveedor_id
            JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id
            WHERE {where_sql}
            """
        ),
        params,
    ).scalar() or 0

    rows = db.execute(
        text(
            f"""
            SELECT
                p.proveedor_key,
                p.ruc,
                p.razon_social,
                p.tipo_proveedor,
                p.departamento,
                p.cantidad_sanciones,
                p.cantidad_penalidades,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad_adjudicaciones,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_total_pen,
                COUNT(DISTINCT f.entidad_id) AS entidades_distintas
            FROM dim_proveedores p
            JOIN fact_adjudicaciones f ON f.proveedor_id = p.proveedor_id
            JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id
            WHERE {where_sql}
            GROUP BY p.proveedor_id, p.proveedor_key, p.ruc, p.razon_social, p.tipo_proveedor, p.departamento, p.cantidad_sanciones, p.cantidad_penalidades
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


@router.get("/{proveedor_key}")
def get_proveedor_detail(proveedor_key: str, db: Session = Depends(get_db)):
    prov = db.execute(
        text("SELECT * FROM dim_proveedores WHERE proveedor_key = :k OR ruc = :k LIMIT 1"),
        {"k": proveedor_key},
    ).mappings().first()
    if not prov:
        raise HTTPException(status_code=404, detail="Proveedor no encontrado")

    pid = prov["proveedor_id"]
    summary = db.execute(
        text(
            """
            SELECT
                COUNT(DISTINCT adjudicacion_id) AS cantidad_adjudicaciones,
                COALESCE(SUM(monto_adjudicado), 0) AS monto_total_pen,
                COUNT(DISTINCT entidad_id) AS entidades_distintas
            FROM fact_adjudicaciones
            WHERE proveedor_id = :pid AND moneda = 'PEN'
            """
        ),
        {"pid": pid},
    ).mappings().one()

    top_entidades = db.execute(
        text(
            """
            SELECT
                e.entidad_key,
                e.nombre,
                e.departamento,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            FROM fact_adjudicaciones f
            JOIN dim_entidades e ON f.entidad_id = e.entidad_id
            WHERE f.proveedor_id = :pid AND f.moneda = 'PEN'
            GROUP BY e.entidad_key, e.nombre, e.departamento
            ORDER BY monto_pen DESC
            LIMIT 10
            """
        ),
        {"pid": pid},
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
            WHERE f.proveedor_id = :pid AND f.moneda = 'PEN'
            GROUP BY t.anio, t.mes
            ORDER BY t.anio, t.mes
            """
        ),
        {"pid": pid},
    ).mappings().all()

    por_procedimiento = db.execute(
        text(
            """
            SELECT
                COALESCE(pr.tipo_procedimiento, 'No especificado') AS tipo_procedimiento,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            FROM fact_adjudicaciones f
            JOIN dim_procedimientos pr ON f.procedimiento_id = pr.procedimiento_id
            WHERE f.proveedor_id = :pid AND f.moneda = 'PEN'
            GROUP BY 1
            ORDER BY monto_pen DESC
            """
        ),
        {"pid": pid},
    ).mappings().all()

    return {
        "proveedor": dict(prov),
        "resumen": dict(summary),
        "top_entidades": [dict(r) for r in top_entidades],
        "evolucion_mensual": [{**dict(r), "periodo": f"{r['anio']}-{int(r['mes']):02d}"} for r in evolucion],
        "por_procedimiento": [dict(r) for r in por_procedimiento],
    }
