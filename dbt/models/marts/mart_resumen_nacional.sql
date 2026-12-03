{{ config(materialized='table') }}

SELECT
    anio,
    mes,
    departamento,
    objeto_contractual,
    COUNT(DISTINCT adjudicacion_id) AS total_adjudicaciones,
    COUNT(DISTINCT proveedor_key) AS total_proveedores,
    COUNT(DISTINCT entidad_key) AS total_entidades,
    SUM(CASE WHEN moneda = 'PEN' THEN monto_adjudicado ELSE 0 END) AS monto_total_pen,
    AVG(CASE WHEN moneda = 'PEN' THEN monto_adjudicado ELSE NULL END) AS monto_promedio_pen
FROM {{ ref('stg_adjudicaciones') }}
GROUP BY 1, 2, 3, 4
