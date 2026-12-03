"""Apache Airflow DAG for CompraClara ETL/ELT pipeline orchestration."""

from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator


DEFAULT_ARGS = {
    "owner": "compraclara-data-eng",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


def _task_extract_conosce(**context):
    from ingestion.config import get_settings
    from ingestion.connectors.conosce_connector import CONOSCEConnector
    from ingestion.storage import get_lake_storage

    run_id = context["run_id"]
    cfg = get_settings()
    storage = get_lake_storage(cfg)
    conn = CONOSCEConnector(storage, cfg)
    try:
        return conn.download_dataset("entidades_contratantes", run_id=run_id)
    finally:
        conn.close()


def _task_extract_ocds(**context):
    from ingestion.config import get_settings
    from ingestion.connectors.ocds_connector import OCDSConnector
    from ingestion.storage import get_lake_storage

    run_id = context["run_id"]
    logical_dt = context["logical_date"]
    cfg = get_settings()
    storage = get_lake_storage(cfg)
    conn = OCDSConnector(storage, cfg)
    try:
        return conn.download_monthly_csv_zip(
            source="seace_v3",
            year=logical_dt.year,
            month=logical_dt.month,
            run_id=run_id,
        )
    finally:
        conn.close()


def _task_normalize_silver(**context):
    from ingestion.config import get_settings
    from ingestion.extractors.ocds_normalizer import OCDSNormalizer
    from ingestion.storage import get_lake_storage

    run_id = context["run_id"]
    logical_dt = context["logical_date"]
    cfg = get_settings()
    storage = get_lake_storage(cfg)
    normalizer = OCDSNormalizer(storage, cfg.log_level)
    normalizer.normalize_conosce_entities(run_id=run_id)
    stats = normalizer.normalize_ocds_month(
        source="seace_v3",
        year=logical_dt.year,
        month=logical_dt.month,
        run_id=run_id,
    )
    return {
        "extracted_rows": stats.extracted_rows,
        "valid_rows": stats.valid_rows,
        "rejected_rows": stats.rejected_rows,
        "duplicates_removed": stats.duplicates_removed,
    }


def _task_load_warehouse(**context):
    from ingestion.config import get_settings
    from ingestion.storage import get_lake_storage
    from warehouse.db import get_engine
    from warehouse.loader import WarehouseLoader

    run_id = context["run_id"]
    logical_dt = context["logical_date"]
    cfg = get_settings()
    storage = get_lake_storage(cfg)
    engine = get_engine(cfg)
    loader = WarehouseLoader(storage, engine, cfg.log_level)
    return loader.load_all_silver(
        source="seace_v3",
        year=logical_dt.year,
        month=logical_dt.month,
        run_id=run_id,
    )


def _task_data_quality(**context):
    from data_quality.checks import DataQualityRunner
    from ingestion.config import get_settings
    from warehouse.db import get_engine

    run_id = context["run_id"]
    cfg = get_settings()
    dq = DataQualityRunner(get_engine(cfg), cfg.log_level)
    results = dq.run_all(run_id=run_id)
    failed = [r.check_name for r in results if not r.passed]
    if failed:
        raise ValueError(f"Data quality checks failed: {failed}")


def _task_anomaly_detection(**context):
    from analytics.anomaly_detection.detector import AnomalyDetector
    from ingestion.config import get_settings
    from warehouse.db import get_engine

    run_id = context["run_id"]
    cfg = get_settings()
    detector = AnomalyDetector(get_engine(cfg), cfg.log_level)
    return detector.run_detection(run_id=run_id)


with DAG(
    dag_id="compraclara_etl_ocds_conosce",
    default_args=DEFAULT_ARGS,
    description="Pipeline diario idempotente OCDS + CONOSCE -> Bronze/Silver/Gold + PostgreSQL DW + Calidad + Anomalías",
    schedule="@daily",
    start_date=datetime(2026, 10, 1),
    catchup=False,
    max_active_runs=1,
    tags=["compraclara", "ocds", "conosce", "etl"],
) as dag:
    extract_conosce = PythonOperator(
        task_id="extract_conosce_bronze",
        python_callable=_task_extract_conosce,
    )
    extract_ocds = PythonOperator(
        task_id="extract_ocds_bronze",
        python_callable=_task_extract_ocds,
    )
    normalize_silver = PythonOperator(
        task_id="normalize_silver_parquet",
        python_callable=_task_normalize_silver,
    )
    load_warehouse = PythonOperator(
        task_id="load_warehouse_gold",
        python_callable=_task_load_warehouse,
    )
    quality_checks = PythonOperator(
        task_id="run_data_quality_checks",
        python_callable=_task_data_quality,
    )
    anomaly_detection = PythonOperator(
        task_id="run_anomaly_detection",
        python_callable=_task_anomaly_detection,
    )
    dbt_models = BashOperator(
        task_id="dbt_run_and_test",
        bash_command="cd /opt/airflow/dbt && dbt run --profiles-dir . && dbt test --profiles-dir .",
    )

    [extract_conosce, extract_ocds] >> normalize_silver >> load_warehouse
    load_warehouse >> [quality_checks, dbt_models]
    quality_checks >> anomaly_detection
