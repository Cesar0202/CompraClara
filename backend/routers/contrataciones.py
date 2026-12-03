"""Procurements / Awards (Contrataciones) explorer router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.deps import build_adj_filters, get_db

router = APIRouter(prefix="/contrataciones", tags=["Contrataciones"])


@router.get("")
def list_contrataciones(
    q: str | None = Query(None, description="Buscar por OCID, título, entidad o proveedor"),
    anio: int | None = Query(None, ge=2000, le=2100),
    departamento: str | None = None,
    objeto_contractual: str | None = None,
    tipo_procedimiento: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    where_sql, params = build_adj_filters(
        anio=anio,
        departamento=departamento,
        objeto_contractual=objeto_contractual,
        tipo_procedimiento=tipo_procedimiento,
    )
    if q:
        where_sql += (
            " AND (LOWER(f.ocid) LIKE :q OR LOWER(COALESCE(pr.titulo, '')) LIKE :q "
            "OR LOWER(COALESCE(e.nombre, '')) LIKE :q OR LOWER(COALESCE(p.razon_social, '')) LIKE :q)"
        )
        params["q"] = f"%{q.strip().lower()}%"

    offset = (page - 1) * page_size
    params["limit"] = page_size
    params["offset"] = offset

    base_join = """
        FROM fact_adjudicaciones f
        JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id
        JOIN dim_procedimientos pr ON f.procedimiento_id = pr.procedimiento_id
        LEFT JOIN dim_entidades e ON f.entidad_id = e.entidad_id
        LEFT JOIN dim_proveedores p ON f.proveedor_id = p.proveedor_id
        LEFT JOIN dim_ubicacion u ON f.ubicacion_id = u.ubicacion_id
    """

    total = db.execute(text(f"SELECT COUNT(*) {base_join} WHERE {where_sql}"), params).scalar() or 0

    rows = db.execute(
        text(
            f"""
            SELECT
                f.adjudicacion_id,
                f.ocid,
                f.fecha_adjudicacion,
                f.objeto_contractual,
                f.moneda,
                f.monto_referencial,
                f.monto_adjudicado,
                f.cantidad_items,
                f.cantidad_postores,
                pr.titulo,
                pr.tipo_procedimiento,
                e.entidad_key,
                e.nombre AS entidad_nombre,
                p.proveedor_key,
                p.ruc AS proveedor_ruc,
                p.razon_social AS proveedor_nombre,
                u.departamento,
                u.provincia
            {base_join}
            WHERE {where_sql}
            ORDER BY f.fecha_adjudicacion DESC, f.monto_adjudicado DESC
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
