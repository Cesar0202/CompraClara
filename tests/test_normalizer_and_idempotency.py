"""Unit & integration tests for OCDS normalization, quarantine, deduplication, and DW idempotency.

NOTE: Uses isolated synthetic test fixtures in tmp_path — never mixed with real data.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from sqlalchemy import create_engine, text

from ingestion.extractors.ocds_normalizer import OCDSNormalizer
from ingestion.storage import LocalLakeStorage
from warehouse.db import init_warehouse_schema
from warehouse.loader import WarehouseLoader


def _build_synthetic_ocds_zip() -> bytes:
    """Create a minimal synthetic OCDS CSV ZIP fixture in memory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(
            "records.csv",
            (
                "ocid,compiledRelease/tender/id,compiledRelease/tender/title,"
                "compiledRelease/buyer/id,compiledRelease/buyer/name,"
                "compiledRelease/tender/datePublished,compiledRelease/tender/procurementMethodDetails,"
                "compiledRelease/tender/procurementMethod,compiledRelease/tender/mainProcurementCategory,"
                "compiledRelease/tender/value/amount_PEN,compiledRelease/tender/value/currency,"
                "compiledRelease/tender/numberOfTenderers\n"
                "ocds-synth-1,1001,Adquisicion Sintetica 1,PE-CONSUCODE-9999,ENTIDAD SINTETICA,"
                "2026-10-05T10:00:00-05:00,Licitacion Publica,open,goods,120000.0,PEN,3\n"
            ),
        )
        zf.writestr(
            "com_parties.csv",
            (
                "ocid,compiledRelease/parties/0/id,compiledRelease/parties/0/name,"
                "compiledRelease/parties/0/address/department,compiledRelease/parties/0/address/region,"
                "compiledRelease/parties/0/address/locality,compiledRelease/parties/0/roles\n"
                "ocds-synth-1,PE-CONSUCODE-9999,ENTIDAD SINTETICA,LIMA,LIMA,MIRAFLORES,buyer\n"
                "ocds-synth-1,PE-RUC-20999999991,PROVEEDOR SINTETICO SAC,LIMA,LIMA,SAN ISIDRO,supplier\n"
            ),
        )
        zf.writestr("com_par_additionalIdentifiers.csv", "ocid,compiledRelease/parties/0/id,compiledRelease/parties/0/additionalIdentifiers/0/id,compiledRelease/parties/0/additionalIdentifiers/0/scheme\n")
        zf.writestr(
            "com_awards.csv",
            (
                "ocid,compiledRelease/awards/0/id,compiledRelease/awards/0/value/amount,"
                "compiledRelease/awards/0/value/currency,compiledRelease/awards/0/date\n"
                "ocds-synth-1,ADJ-SYNTH-1,115000.0,PEN,2026-10-15T12:00:00-05:00\n"
                "ocds-synth-1,ADJ-SYNTH-1,115000.0,PEN,2026-10-15T12:00:00-05:00\n"
                "ocds-synth-1,ADJ-SYNTH-BAD,-500.0,PEN,2026-10-15T12:00:00-05:00\n"
            ),
        )
        zf.writestr(
            "com_awa_suppliers.csv",
            (
                "ocid,compiledRelease/awards/0/id,compiledRelease/awards/0/suppliers/0/id,compiledRelease/awards/0/suppliers/0/name\n"
                "ocds-synth-1,ADJ-SYNTH-1,PE-RUC-20999999991,PROVEEDOR SINTETICO SAC\n"
            ),
        )
        zf.writestr("com_awa_items.csv", "ocid,compiledRelease/awards/0/id,compiledRelease/awards/0/items/0/id\nocds-synth-1,ADJ-SYNTH-1,1\n")
        zf.writestr("com_contracts.csv", "ocid,compiledRelease/contracts/0/id,compiledRelease/contracts/0/awardID,compiledRelease/contracts/0/title,compiledRelease/contracts/0/value/amount,compiledRelease/contracts/0/value/currency,compiledRelease/contracts/0/dateSigned\n")
    return buf.getvalue()


def test_normalizer_quarantine_dedup_and_dw_idempotency(tmp_path: Path):
    storage = LocalLakeStorage(tmp_path / "lake")
    zip_bytes = _build_synthetic_ocds_zip()
    storage.write_bronze_artifact(
        key="ocds/seace_v3/2026/10/ocds_seace_v3_2026_10.zip",
        raw_bytes=zip_bytes,
        source="synthetic_test",
        source_url="synthetic://test",
        run_id="test_run_1",
    )

    normalizer = OCDSNormalizer(storage)
    stats = normalizer.normalize_ocds_month("seace_v3", 2026, 10, run_id="test_run_1")
    assert stats.rejected_rows == 1  # ADJ-SYNTH-BAD negative amount quarantined
    assert stats.duplicates_removed == 1  # ADJ-SYNTH-1 deduplicated
    assert storage.exists("silver", "quarantine/ocds/seace_v3/2026/10/adjudicaciones_invalid.parquet")

    engine = init_warehouse_schema(create_engine(f"sqlite:///{tmp_path / 'dw.db'}"))
    loader = WarehouseLoader(storage, engine)

    # First load
    res1 = loader.load_all_silver("seace_v3", 2026, 10, run_id="test_run_1")
    assert res1["rows_inserted"] > 0

    # Second load with same run_id -> strictly idempotent (0 new inserts, 0 duplicates)
    res2 = loader.load_all_silver("seace_v3", 2026, 10, run_id="test_run_1")
    assert res2["rows_inserted"] == 0

    with engine.connect() as conn:
        count = conn.execute(text("SELECT COUNT(*) FROM fact_adjudicaciones")).scalar()
        assert count == 1
