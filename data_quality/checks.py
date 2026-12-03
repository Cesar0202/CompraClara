"""Data quality validation suite for CompraClara Data Warehouse."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.engine import Engine

from ingestion.logging_utils import get_logger
from warehouse.db import OpsQualityCheck, get_session_factory


@dataclass
class CheckResult:
    dataset: str
    check_name: str
    passed: bool
    metric_value: float
    threshold: str
    details: str


class DataQualityRunner:
    """Executes SQL-based data quality checks and persists results to ops_quality_checks."""

    def __init__(self, engine: Engine, log_level: str = "INFO") -> None:
        self.engine = engine
        self.SessionFactory = get_session_factory(engine)
        self.logger = get_logger(__name__, log_level)

    def run_all(self, run_id: str) -> list[CheckResult]:
        results: list[CheckResult] = []
        with self.engine.connect() as conn:
            total_adj = conn.execute(text("SELECT COUNT(*) FROM fact_adjudicaciones")).scalar() or 0

            # 1. Duplicate adjudicacion_id check
            dup_adj = conn.execute(
                text(
                    "SELECT COUNT(*) FROM ("
                    "SELECT adjudicacion_id FROM fact_adjudicaciones GROUP BY adjudicacion_id HAVING COUNT(*) > 1"
                    ") t"
                )
            ).scalar() or 0
            results.append(
                CheckResult(
                    dataset="fact_adjudicaciones",
                    check_name="no_duplicate_adjudicacion_id",
                    passed=dup_adj == 0,
                    metric_value=float(dup_adj),
                    threshold="== 0",
                    details=f"Duplicados detectados en adjudicacion_id: {dup_adj}",
                )
            )

            # 2. Negative amounts check
            neg_amt = conn.execute(
                text("SELECT COUNT(*) FROM fact_adjudicaciones WHERE monto_adjudicado < 0")
            ).scalar() or 0
            results.append(
                CheckResult(
                    dataset="fact_adjudicaciones",
                    check_name="non_negative_monto_adjudicado",
                    passed=neg_amt == 0,
                    metric_value=float(neg_amt),
                    threshold="== 0",
                    details=f"Registros con monto_adjudicado negativo: {neg_amt}",
                )
            )

            # 3. Null proveedor_id percentage
            null_prov = conn.execute(
                text("SELECT COUNT(*) FROM fact_adjudicaciones WHERE proveedor_id IS NULL")
            ).scalar() or 0
            null_prov_pct = round((null_prov / total_adj * 100.0), 2) if total_adj else 0.0
            results.append(
                CheckResult(
                    dataset="fact_adjudicaciones",
                    check_name="null_pct_proveedor_id",
                    passed=null_prov_pct <= 5.0,
                    metric_value=null_prov_pct,
                    threshold="<= 5.0%",
                    details=f"{null_prov} de {total_adj} adjudicaciones sin proveedor_id ({null_prov_pct}%)",
                )
            )

            # 4. Null entidad_id percentage
            null_ent = conn.execute(
                text("SELECT COUNT(*) FROM fact_adjudicaciones WHERE entidad_id IS NULL")
            ).scalar() or 0
            null_ent_pct = round((null_ent / total_adj * 100.0), 2) if total_adj else 0.0
            results.append(
                CheckResult(
                    dataset="fact_adjudicaciones",
                    check_name="null_pct_entidad_id",
                    passed=null_ent_pct <= 5.0,
                    metric_value=null_ent_pct,
                    threshold="<= 5.0%",
                    details=f"{null_ent} de {total_adj} adjudicaciones sin entidad_id ({null_ent_pct}%)",
                )
            )

            # 5. Referential integrity: fact_adjudicaciones -> dim_procedimientos
            orphan_proc = conn.execute(
                text(
                    "SELECT COUNT(*) FROM fact_adjudicaciones f "
                    "LEFT JOIN dim_procedimientos p ON f.procedimiento_id = p.procedimiento_id "
                    "WHERE p.procedimiento_id IS NULL"
                )
            ).scalar() or 0
            results.append(
                CheckResult(
                    dataset="fact_adjudicaciones",
                    check_name="fk_integrity_procedimientos",
                    passed=orphan_proc == 0,
                    metric_value=float(orphan_proc),
                    threshold="== 0",
                    details=f"Adjudicaciones huérfanas sin procedimiento: {orphan_proc}",
                )
            )

            # 6. Referential integrity: fact_adjudicaciones -> dim_tiempo
            orphan_time = conn.execute(
                text(
                    "SELECT COUNT(*) FROM fact_adjudicaciones f "
                    "LEFT JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id "
                    "WHERE t.tiempo_id IS NULL"
                )
            ).scalar() or 0
            results.append(
                CheckResult(
                    dataset="fact_adjudicaciones",
                    check_name="fk_integrity_tiempo",
                    passed=orphan_time == 0,
                    metric_value=float(orphan_time),
                    threshold="== 0",
                    details=f"Adjudicaciones huérfanas sin tiempo_id: {orphan_time}",
                )
            )

            # 7. Geographic coverage in dim_entidades
            total_ent = conn.execute(text("SELECT COUNT(*) FROM dim_entidades")).scalar() or 0
            ent_with_dept = conn.execute(
                text("SELECT COUNT(*) FROM dim_entidades WHERE departamento IS NOT NULL AND departamento != 'NO ESPECIFICADO'")
            ).scalar() or 0
            geo_cov_pct = round((ent_with_dept / total_ent * 100.0), 2) if total_ent else 0.0
            results.append(
                CheckResult(
                    dataset="dim_entidades",
                    check_name="geographic_coverage_pct",
                    passed=geo_cov_pct >= 50.0,
                    metric_value=geo_cov_pct,
                    threshold=">= 50.0%",
                    details=f"{ent_with_dept} de {total_ent} entidades con departamento ({geo_cov_pct}%)",
                )
            )

        now = datetime.now(timezone.utc)
        with self.SessionFactory() as session:
            for r in results:
                session.add(
                    OpsQualityCheck(
                        run_id=run_id,
                        dataset=r.dataset,
                        check_name=r.check_name,
                        passed=r.passed,
                        metric_value=r.metric_value,
                        threshold=r.threshold,
                        details=r.details,
                        checked_at=now,
                    )
                )
            session.commit()

        self.logger.info(
            "Data quality checks finished",
            extra={"extra_fields": {"run_id": run_id, "total": len(results), "passed": sum(1 for r in results if r.passed)}},
        )
        return results
