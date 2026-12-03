"""End-to-end ETL/ELT pipeline runner for CompraClara."""

from __future__ import annotations

import argparse
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from analytics.anomaly_detection.detector import AnomalyDetector
from data_quality.checks import DataQualityRunner
from ingestion.config import Settings, get_settings
from ingestion.connectors.conosce_connector import CONOSCEConnector
from ingestion.connectors.ocds_connector import OCDSConnector
from ingestion.extractors.ocds_normalizer import OCDSNormalizer
from ingestion.logging_utils import get_logger
from ingestion.storage import get_lake_storage
from warehouse.db import OpsPipelineRun, get_engine, get_session_factory, init_warehouse_schema
from warehouse.loader import WarehouseLoader


def run_etl_pipeline(
    months: list[tuple[int, int]],
    source: str = "seace_v3",
    force_download: bool = False,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Execute Bronze -> Silver -> Warehouse -> Gold -> Quality -> Anomalies pipeline."""
    cfg = settings or get_settings()
    logger = get_logger("compraclara.pipeline", cfg.log_level)
    run_id = f"run_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:6]}"
    t0 = time.perf_counter()

    storage = get_lake_storage(cfg)
    engine = init_warehouse_schema(get_engine(cfg))
    SessionFactory = get_session_factory(engine)

    with SessionFactory() as session:
        run_rec = OpsPipelineRun(
            run_id=run_id,
            pipeline_name="compraclara_etl_ocds_conosce",
            source_name=f"oece_{source}+conosce",
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        session.add(run_rec)
        session.commit()

    ocds = OCDSConnector(storage, cfg)
    conosce = CONOSCEConnector(storage, cfg)
    normalizer = OCDSNormalizer(storage, cfg.log_level)
    loader = WarehouseLoader(storage, engine, cfg.log_level)
    dq = DataQualityRunner(engine, cfg.log_level)
    detector = AnomalyDetector(engine, cfg.log_level)

    total_extracted = 0
    total_processed = 0
    total_inserted = 0
    total_updated = 0
    total_rejected = 0
    total_dups = 0

    try:
        # Step 1: CONOSCE Entities, Sanctions & Penalties references
        conosce.download_dataset("entidades_contratantes", run_id=run_id, force=force_download)
        ent_stats = normalizer.normalize_conosce_entities(run_id=run_id)
        total_extracted += ent_stats["extracted_rows"]
        total_rejected += ent_stats["rejected_rows"]
        total_dups += ent_stats["duplicates_removed"]

        for ref_ds in ("sancionados", "penalidades"):
            try:
                conosce.download_dataset(ref_ds, run_id=run_id, force=force_download)
            except Exception as ref_exc:
                logger.warning(f"Optional CONOSCE dataset {ref_ds} skipped: {ref_exc}")
        sanc_stats = normalizer.normalize_conosce_sanciones_penalidades(run_id=run_id)
        total_extracted += sanc_stats["extracted_rows"]

        # Step 2: OCDS monthly packages
        for year, month in months:
            ocds.download_monthly_csv_zip(source=source, year=year, month=month, run_id=run_id, force=force_download)
            norm_stats = normalizer.normalize_ocds_month(source=source, year=year, month=month, run_id=run_id)
            total_extracted += norm_stats.extracted_rows
            total_rejected += norm_stats.rejected_rows
            total_dups += norm_stats.duplicates_removed

            load_stats = loader.load_all_silver(source=source, year=year, month=month, run_id=run_id)
            total_processed += load_stats["rows_processed"]
            total_inserted += load_stats["rows_inserted"]
            total_updated += load_stats["rows_updated"]

        # Step 3: Data Quality & Anomaly Detection
        qc_results = dq.run_all(run_id=run_id)
        anomalies_count = detector.run_detection(run_id=run_id)

        duration = round(time.perf_counter() - t0, 2)
        with SessionFactory() as session:
            rec = session.query(OpsPipelineRun).filter_by(run_id=run_id).one()
            rec.status = "success"
            rec.finished_at = datetime.now(timezone.utc)
            rec.duration_seconds = duration
            rec.rows_extracted = total_extracted
            rec.rows_processed = total_processed
            rec.rows_inserted = total_inserted
            rec.rows_updated = total_updated
            rec.rows_rejected = total_rejected
            rec.duplicates_detected = total_dups
            session.commit()

        summary = {
            "run_id": run_id,
            "status": "success",
            "duration_seconds": duration,
            "months": [f"{y}-{m:02d}" for y, m in months],
            "rows_extracted": total_extracted,
            "rows_processed": total_processed,
            "rows_inserted": total_inserted,
            "rows_updated": total_updated,
            "rows_rejected": total_rejected,
            "duplicates_detected": total_dups,
            "quality_checks_passed": sum(1 for c in qc_results if c.passed),
            "quality_checks_total": len(qc_results),
            "anomalies_detected": anomalies_count,
        }
        logger.info("Pipeline completed successfully", extra={"extra_fields": summary})
        return summary

    except Exception as exc:
        duration = round(time.perf_counter() - t0, 2)
        with SessionFactory() as session:
            rec = session.query(OpsPipelineRun).filter_by(run_id=run_id).one()
            rec.status = "failed"
            rec.finished_at = datetime.now(timezone.utc)
            rec.duration_seconds = duration
            rec.error_message = str(exc)
            session.commit()
        logger.error("Pipeline failed", extra={"extra_fields": {"run_id": run_id, "error": str(exc)}})
        raise
    finally:
        ocds.close()
        conosce.close()


def _parse_months(months_arg: list[str]) -> list[tuple[int, int]]:
    parsed: list[tuple[int, int]] = []
    for item in months_arg:
        y, m = item.split("-")
        parsed.append((int(y), int(m)))
    return parsed


def _discover_months_from_api(source: str, years: list[int] | None, load_all: bool) -> list[tuple[int, int]]:
    cfg = get_settings()
    storage = get_lake_storage(cfg)
    conn = OCDSConnector(storage, cfg)
    try:
        files = conn.list_available_files(source=source, max_pages=40)
    finally:
        conn.close()

    discovered: list[tuple[int, int]] = []
    target_years = set(years) if years else None
    for item in files:
        y = int(item["year"])
        m = int(item["month"])
        if load_all or (target_years and y in target_years):
            discovered.append((y, m))
    return sorted(set(discovered))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CompraClara ETL/ELT pipeline")
    parser.add_argument(
        "--months",
        nargs="+",
        default=["2026-11", "2026-12"],
        help="Months to ingest in YYYY-MM format (default: 2026-11 2026-12)",
    )
    parser.add_argument(
        "--years",
        nargs="+",
        type=int,
        default=None,
        help="Discover and ingest all available months for the given year(s), e.g. --years 2025 2026",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Discover and ingest all available historical months from OCDS /api/v1/files",
    )
    parser.add_argument("--source", default="seace_v3", help="OCDS source (default: seace_v3)")
    parser.add_argument("--force", action="store_true", help="Force re-download even if Bronze exists")
    args = parser.parse_args()

    if args.all or args.years:
        months = _discover_months_from_api(source=args.source, years=args.years, load_all=args.all)
    else:
        months = _parse_months(args.months)

    result = run_etl_pipeline(
        months=months,
        source=args.source,
        force_download=args.force,
    )
    print(result)


if __name__ == "__main__":
    main()
