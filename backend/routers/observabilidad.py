"""Pipeline observability and data quality (Calidad y Observabilidad) router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.deps import get_db

router = APIRouter(prefix="/observabilidad", tags=["Observabilidad"])


@router.get("/runs")
def list_pipeline_runs(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        text(
            """
            SELECT
                run_id,
                pipeline_name,
                source_name,
                status,
                started_at,
                finished_at,
                duration_seconds,
                rows_extracted,
                rows_processed,
                rows_inserted,
                rows_updated,
                rows_rejected,
                duplicates_detected,
                error_message
            FROM ops_pipeline_runs
            ORDER BY started_at DESC
            LIMIT :limit
            """
        ),
        {"limit": limit},
    ).mappings().all()

    return {"runs": [dict(r) for r in rows]}


@router.get("/quality")
def list_quality_checks(
    run_id: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    if run_id:
        rows = db.execute(
            text(
                """
                SELECT * FROM ops_quality_checks
                WHERE run_id = :run_id
                ORDER BY id ASC
                LIMIT :limit
                """
            ),
            {"run_id": run_id, "limit": limit},
        ).mappings().all()
    else:
        latest_run = db.execute(
            text("SELECT run_id FROM ops_quality_checks ORDER BY checked_at DESC LIMIT 1")
        ).scalar()
        if not latest_run:
            return {"latest_run_id": None, "checks": []}
        rows = db.execute(
            text(
                """
                SELECT * FROM ops_quality_checks
                WHERE run_id = :run_id
                ORDER BY id ASC
                LIMIT :limit
                """
            ),
            {"run_id": latest_run, "limit": limit},
        ).mappings().all()
        return {"latest_run_id": latest_run, "checks": [dict(r) for r in rows]}

    return {"latest_run_id": run_id, "checks": [dict(r) for r in rows]}
