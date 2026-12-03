"""Overview national KPIs and filter options router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.deps import build_adj_filters, get_db

router = APIRouter(prefix="/overview", tags=["Overview"])


@router.get("")
def get_overview(
    anio: int | None = Query(None, ge=2000, le=2100),
    departamento: str | None = None,
    provincia: str | None = None,
    entidad_key: str | None = None,
    tipo_procedimiento: str | None = None,
    objeto_contractual: str | None = None,
    db: Session = Depends(get_db),
):
    where_sql, params = build_adj_filters(
        anio=anio,
        departamento=departamento,
        provincia=provincia,
        entidad_key=entidad_key,
        tipo_procedimiento=tipo_procedimiento,
        objeto_contractual=objeto_contractual,
    )

    base_join = """
        FROM fact_adjudicaciones f
        JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id
        JOIN dim_procedimientos pr ON f.procedimiento_id = pr.procedimiento_id
        LEFT JOIN dim_entidades e ON f.entidad_id = e.entidad_id
        LEFT JOIN dim_proveedores p ON f.proveedor_id = p.proveedor_id
        LEFT JOIN dim_ubicacion u ON f.ubicacion_id = u.ubicacion_id
    """

    kpi_row = db.execute(
        text(
            f"""
            SELECT
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_total_pen,
                COUNT(DISTINCT f.adjudicacion_id) AS total_adjudicaciones,
                COUNT(DISTINCT f.proveedor_id) AS total_proveedores,
                COUNT(DISTINCT f.entidad_id) AS total_entidades,
                COALESCE(AVG(f.monto_adjudicado), 0) AS promedio_adjudicacion
            {base_join}
            WHERE {where_sql}
            """
        ),
        params,
    ).mappings().one()

    by_objeto = db.execute(
        text(
            f"""
            SELECT
                COALESCE(f.objeto_contractual, 'No especificado') AS objeto_contractual,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            {base_join}
            WHERE {where_sql}
            GROUP BY 1
            ORDER BY monto_pen DESC
            """
        ),
        params,
    ).mappings().all()

    by_month = db.execute(
        text(
            f"""
            SELECT
                t.anio,
                t.mes,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            {base_join}
            WHERE {where_sql}
            GROUP BY t.anio, t.mes
            ORDER BY t.anio ASC, t.mes ASC
            """
        ),
        params,
    ).mappings().all()

    by_depto = db.execute(
        text(
            f"""
            SELECT
                COALESCE(u.departamento, 'NO ESPECIFICADO') AS departamento,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            {base_join}
            WHERE {where_sql}
            GROUP BY 1
            ORDER BY monto_pen DESC
            LIMIT 15
            """
        ),
        params,
    ).mappings().all()

    by_tipo_proc = db.execute(
        text(
            f"""
            SELECT
                COALESCE(pr.tipo_procedimiento, 'No especificado') AS tipo_procedimiento,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            {base_join}
            WHERE {where_sql}
            GROUP BY 1
            ORDER BY monto_pen DESC
            LIMIT 8
            """
        ),
        params,
    ).mappings().all()

    by_postores = db.execute(
        text(
            f"""
            SELECT
                CASE
                    WHEN f.cantidad_postores IS NULL THEN 'No registrado'
                    WHEN f.cantidad_postores = 1 THEN '1 postor (único)'
                    WHEN f.cantidad_postores BETWEEN 2 AND 3 THEN '2 a 3 postores'
                    WHEN f.cantidad_postores BETWEEN 4 AND 5 THEN '4 a 5 postores'
                    ELSE '6+ postores'
                END AS rango_postores,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            {base_join}
            WHERE {where_sql}
            GROUP BY 1
            ORDER BY cantidad DESC
            """
        ),
        params,
    ).mappings().all()

    by_variacion = db.execute(
        text(
            f"""
            SELECT
                CASE
                    WHEN ((f.monto_adjudicado - f.monto_referencial) / f.monto_referencial) < -0.10 THEN 'Ahorro > 10%'
                    WHEN ((f.monto_adjudicado - f.monto_referencial) / f.monto_referencial) < -0.01 THEN 'Ahorro 1% - 10%'
                    WHEN ((f.monto_adjudicado - f.monto_referencial) / f.monto_referencial) <= 0.01 THEN 'Igual al referencial (±1%)'
                    ELSE 'Sobre referencial (> +1%)'
                END AS rango_variacion,
                COUNT(DISTINCT f.adjudicacion_id) AS cantidad,
                COALESCE(SUM(f.monto_adjudicado), 0) AS monto_pen
            {base_join}
            WHERE {where_sql} AND f.monto_referencial IS NOT NULL AND f.monto_referencial > 0
            GROUP BY 1
            ORDER BY cantidad DESC
            """
        ),
        params,
    ).mappings().all()

    # Available filter options
    anios = [r[0] for r in db.execute(text("SELECT DISTINCT anio FROM dim_tiempo ORDER BY anio DESC")).all()]
    deptos = [
        r[0]
        for r in db.execute(
            text("SELECT DISTINCT departamento FROM dim_ubicacion WHERE departamento != 'NO ESPECIFICADO' ORDER BY 1")
        ).all()
    ]
    objetos = [
        r[0]
        for r in db.execute(
            text("SELECT DISTINCT objeto_contractual FROM fact_adjudicaciones WHERE objeto_contractual IS NOT NULL ORDER BY 1")
        ).all()
    ]
    tipos = [
        r[0]
        for r in db.execute(
            text("SELECT DISTINCT tipo_procedimiento FROM dim_procedimientos WHERE tipo_procedimiento IS NOT NULL ORDER BY 1")
        ).all()
    ]

    return {
        "kpis": {
            "monto_total_pen": round(float(kpi_row["monto_total_pen"]), 2),
            "total_adjudicaciones": int(kpi_row["total_adjudicaciones"]),
            "total_proveedores": int(kpi_row["total_proveedores"]),
            "total_entidades": int(kpi_row["total_entidades"]),
            "promedio_adjudicacion": round(float(kpi_row["promedio_adjudicacion"]), 2),
        },
        "distribucion_objeto": [dict(r) for r in by_objeto],
        "evolucion_mensual": [
            {**dict(r), "periodo": f"{r['anio']}-{int(r['mes']):02d}"} for r in by_month
        ],
        "distribucion_geografica": [dict(r) for r in by_depto],
        "distribucion_procedimiento": [dict(r) for r in by_tipo_proc],
        "competencia_postores": [dict(r) for r in by_postores],
        "variacion_referencial": [dict(r) for r in by_variacion],
        "filtros_disponibles": {
            "anios": anios,
            "departamentos": deptos,
            "objetos_contractuales": objetos,
            "tipos_procedimiento": tipos,
        },
    }
