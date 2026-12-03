{{ config(materialized='view') }}

SELECT
    f.adjudicacion_id,
    f.ocid,
    f.fecha_adjudicacion,
    t.anio,
    t.mes,
    t.trimestre,
    f.objeto_contractual,
    f.moneda,
    f.monto_referencial,
    f.monto_adjudicado,
    CASE
        WHEN f.monto_referencial IS NOT NULL AND f.monto_referencial > 0
        THEN ROUND(((f.monto_adjudicado - f.monto_referencial) / f.monto_referencial * 100.0)::numeric, 2)
        ELSE NULL
    END AS variacion_referencial_pct,
    f.cantidad_items,
    f.cantidad_postores,
    e.entidad_key,
    e.nombre AS entidad_nombre,
    p.proveedor_key,
    p.ruc AS proveedor_ruc,
    p.razon_social AS proveedor_nombre,
    u.departamento,
    u.provincia,
    pr.tipo_procedimiento,
    pr.estado AS estado_procedimiento
FROM {{ source('compraclara_raw_dw', 'fact_adjudicaciones') }} f
JOIN {{ source('compraclara_raw_dw', 'dim_tiempo') }} t ON f.tiempo_id = t.tiempo_id
JOIN {{ source('compraclara_raw_dw', 'dim_procedimientos') }} pr ON f.procedimiento_id = pr.procedimiento_id
LEFT JOIN {{ source('compraclara_raw_dw', 'dim_entidades') }} e ON f.entidad_id = e.entidad_id
LEFT JOIN {{ source('compraclara_raw_dw', 'dim_proveedores') }} p ON f.proveedor_id = p.proveedor_id
LEFT JOIN {{ source('compraclara_raw_dw', 'dim_ubicacion') }} u ON f.ubicacion_id = u.ubicacion_id
WHERE f.monto_adjudicado >= 0
