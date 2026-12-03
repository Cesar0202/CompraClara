"""Connector for Peru's Official OECE OCDS Portal (contratacionesabiertas.oece.gob.pe)."""

from __future__ import annotations

import hashlib
import re
import time
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from ingestion.config import Settings, get_settings
from ingestion.logging_utils import get_logger
from ingestion.storage import DataLakeStorage


class OCDSConnector:
    """Downloads and verifies monthly OCDS bulk packages from OECE API v1."""

    def __init__(self, storage: DataLakeStorage, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.storage = storage
        self.base_url = self.settings.ocds_base_url.rstrip("/")
        self.logger = get_logger(__name__, self.settings.log_level)
        self.client = httpx.Client(
            base_url=self.base_url,
            timeout=self.settings.ingestion_timeout_seconds,
            headers={"User-Agent": "CompraClara-ETL/1.0 (+https://contratacionesabiertas.oece.gob.pe)"},
            follow_redirects=True,
        )

    def close(self) -> None:
        self.client.close()

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=15),
        retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
    )
    def _get(self, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        time.sleep(self.settings.ingestion_rate_limit_delay)
        resp = self.client.get(path, params=params)
        if resp.status_code >= 500 or resp.status_code == 429:
            resp.raise_for_status()
        return resp

    def list_available_files(self, source: str = "seace_v3", max_pages: int = 2) -> list[dict[str, Any]]:
        """Query /api/v1/files to discover available monthly bulk packages."""
        results: list[dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            resp = self._get("/api/v1/files", params={"page": page, "paginateBy": 20})
            resp.raise_for_status()
            payload = resp.json()
            for item in payload.get("results", []):
                if not source or item.get("source") == source:
                    results.append(item)
            if not payload.get("pagination", {}).get("has_next"):
                break
        return results

    def fetch_expected_sha256(self, source: str, year: int, month: int) -> str | None:
        """Fetch official SHA-256 checksum for a monthly OCDS package if available."""
        try:
            resp = self._get(f"/api/v1/file/{source}/sha/{year}/{month:02d}/")
            if resp.status_code == 200:
                match = re.search(r"([a-fA-F0-9]{64})", resp.text)
                if match:
                    return match.group(1).lower()
        except Exception as exc:
            self.logger.warning(
                "Could not fetch SHA-256 checksum; continuing without remote hash",
                extra={"extra_fields": {"source": source, "year": year, "month": month, "error": str(exc)}},
            )
        return None

    def download_monthly_csv_zip(
        self,
        source: str,
        year: int,
        month: int,
        run_id: str,
        force: bool = False,
    ) -> dict[str, Any]:
        """Download a monthly OCDS CSV ZIP package into Bronze if new or modified."""
        import io
        import zipfile

        key = f"ocds/{source}/{year}/{month:02d}/ocds_{source}_{year}_{month:02d}.zip"
        manifest_key = f"{key}.manifest.json"
        remote_sha = self.fetch_expected_sha256(source, year, month)

        if not force and self.storage.exists("bronze", key) and self.storage.exists("bronze", manifest_key):
            existing_manifest = self.storage.read_json("bronze", manifest_key)
            if not remote_sha or existing_manifest.get("remote_sha_ref") == remote_sha:
                self.logger.info(
                    "Bronze artifact already up to date; skipping download",
                    extra={"extra_fields": {"key": key, "sha256": existing_manifest.get("sha256")}},
                )
                return {**existing_manifest, "skipped": True}

        endpoint = f"/api/v1/file/{source}/csv/{year}/{month:02d}/"
        resp = self._get(endpoint)
        resp.raise_for_status()
        raw_bytes = resp.content

        if len(raw_bytes) == 0:
            raise ValueError(f"Empty response downloaded from {self.base_url}{endpoint}")

        # Verify ZIP integrity before persisting to Bronze
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            bad_file = zf.testzip()
            if bad_file is not None:
                raise ValueError(f"Corrupted file '{bad_file}' inside ZIP from {endpoint}")

        manifest = self.storage.write_bronze_artifact(
            key=key,
            raw_bytes=raw_bytes,
            source=f"oece_ocds_{source}",
            source_url=f"{self.base_url}{endpoint}",
            run_id=run_id,
            expected_sha256=None,
        )
        if remote_sha:
            manifest["remote_sha_ref"] = remote_sha
            self.storage.write_json("bronze", manifest_key, manifest)
        self.logger.info(
            "Persisted OCDS monthly CSV ZIP to Bronze",
            extra={"extra_fields": {"key": key, "size_bytes": manifest["size_bytes"], "sha256": manifest["sha256"]}},
        )
        return {**manifest, "skipped": False}

    def fetch_records_sample(self, page: int = 1, paginate_by: int = 10) -> dict[str, Any]:
        """Fetch a paginated page of OCDS 1.1 Record Packages."""
        resp = self._get("/api/v1/records", params={"page": page, "paginateBy": paginate_by})
        resp.raise_for_status()
        return resp.json()
