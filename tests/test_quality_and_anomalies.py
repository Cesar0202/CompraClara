"""Tests for DataQualityRunner and AnomalyDetector using synthetic DW fixtures."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from sqlalchemy import create_engine

from analytics.anomaly_detection.detector import AnomalyDetector
from data_quality.checks import DataQualityRunner
from warehouse.db import (
    DimEntidades,
    DimProcedimientos,
    DimProveedores,
    DimTiempo,
    DimUbicacion,
    FactAdjudicaciones,
    get_session_factory,
    init_warehouse_schema,
)


def test_quality_checks_and_anomaly_detector(tmp_path: Path):
    engine = init_warehouse_schema(create_engine(f"sqlite:///{tmp_path / 'dw_qa.db'}"))
    Session = get_session_factory(engine)

    with Session() as s:
        t = DimTiempo(tiempo_id=20261015, fecha=date(2026, 10, 15), dia=15, mes=10, trimestre=4, anio=2026)
        u = DimUbicacion(departamento="LIMA", provincia="LIMA", distrito="LIMA")
        e = DimEntidades(entidad_key="PE-CONSUCODE-1", nombre="ENTIDAD SINTETICA", departamento="LIMA")
        p1 = DimProveedores(proveedor_key="PE-RUC-20111111111", ruc="20111111111", razon_social="PROV CONCENTRADO SAC")
        p2 = DimProveedores(proveedor_key="PE-RUC-20222222222", ruc="20222222222", razon_social="PROV MINORITARIO SAC")
        pr = DimProcedimientos(ocid="ocds-synth-qa", tipo_procedimiento="Licitación Pública", objeto_contractual="Bienes")
        s.add_all([t, u, e, p1, p2, pr])
        s.flush()

        # Create 12 comparable awards: 11 normal (~10k) and 1 extreme outlier (1M) by p1
        for i in range(11):
            s.add(
                FactAdjudicaciones(
                    adjudicacion_id=f"ADJ-{i}",
                    procedimiento_id=pr.procedimiento_id,
                    proveedor_id=p1.proveedor_id if i < 9 else p2.proveedor_id,
                    entidad_id=e.entidad_id,
                    tiempo_id=t.tiempo_id,
                    ubicacion_id=u.ubicacion_id,
                    ocid="ocds-synth-qa",
                    objeto_contractual="Bienes",
                    moneda="PEN",
                    monto_adjudicado=10000.0 + i * 200.0,
                    fecha_adjudicacion=date(2026, 10, 15),
                    run_id="test_qa",
                )
            )
        s.add(
            FactAdjudicaciones(
                adjudicacion_id="ADJ-OUTLIER",
                procedimiento_id=pr.procedimiento_id,
                proveedor_id=p1.proveedor_id,
                entidad_id=e.entidad_id,
                tiempo_id=t.tiempo_id,
                ubicacion_id=u.ubicacion_id,
                ocid="ocds-synth-qa",
                objeto_contractual="Bienes",
                moneda="PEN",
                monto_adjudicado=2_500_000.0,
                fecha_adjudicacion=date(2026, 10, 15),
                run_id="test_qa",
            )
        )
        s.commit()

    dq = DataQualityRunner(engine)
    checks = dq.run_all("test_qa")
    assert len(checks) == 7
    assert all(c.passed for c in checks)

    detector = AnomalyDetector(engine)
    alerts_count = detector.run_detection("test_qa")
    assert alerts_count >= 2  # Should detect outlier amount + supplier/entity concentration
