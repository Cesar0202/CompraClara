"""Connector for CONOSCE / OECE Datos Abiertos static CSV/XLSX datasets."""

from __future__ import annotations

import hashlib
import time
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from ingestion.config import Settings, get_settings
from ingestion.logging_utils import get_logger
from ingestion.storage import DataLakeStorage


CONOSCE_DATASETS: dict[str, str] = {
    "entidades_contratantes": "entidadescontratantes/entidades_contratantes.csv",
    "sancionados": "sancionados/sancionados.csv",
    "penalidades": "penalidades/penalidades.csv",
    "diccionario_datos": "Diccionario.xlsx",
}


class CONOSCEConnector:
    """Downloads official CONOSCE/OECE reference CSV and XLSX datasets into Bronze."""

    def __init__(self, storage: DataLakeStorage, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.storage = storage
        self.base_url = self.settings.conosce_base_url.rstrip("/")
        self.logger = get_logger(__name__, self.settings.log_level)
        self.client = httpx.Client(
            timeout=self.settings.ingestion_timeout_seconds,
            headers={"User-Agent": "CompraClara-ETL/1.0"},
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
    def _download(self, url: str) -> bytes:
        time.sleep(self.settings.ingestion_rate_limit_delay)
        resp = self.client.get(url)
        resp.raise_for_status()
        return resp.content

    def download_dataset(self, dataset_name: str, run_id: str, force: bool = False) -> dict[str, Any]:
        """Download a registered CONOSCE dataset to Bronze, skipping if hash is unchanged."""
        if dataset_name not in CONOSCE_DATASETS:
            raise ValueError(f"Unknown CONOSCE dataset '{dataset_name}'. Valid: {list(CONOSCE_DATASETS)}")

        rel_path = CONOSCE_DATASETS[dataset_name]
        ext = rel_path.rsplit(".", 1)[-1]
        key = f"conosce/ref/{dataset_name}.{ext}"
        manifest_key = f"{key}.manifest.json"
        url = f"{self.base_url}/{rel_path}"

        raw_bytes = self._download(url)
        new_sha256 = hashlib.sha256(raw_bytes).hexdigest()

        if not force and self.storage.exists("bronze", manifest_key):
            existing = self.storage.read_json("bronze", manifest_key)
            if existing.get("sha256") == new_sha256:
                self.logger.info(
                    "CONOSCE dataset unchanged; skipping Bronze overwrite",
                    extra={"extra_fields": {"dataset": dataset_name, "sha256": new_sha256}},
                )
                return {**existing, "skipped": True}

        manifest = self.storage.write_bronze_artifact(
            key=key,
            raw_bytes=raw_bytes,
            source=f"conosce_{dataset_name}",
            source_url=url,
            run_id=run_id,
        )
        self.logger.info(
            "Persisted CONOSCE dataset to Bronze",
            extra={"extra_fields": {"dataset": dataset_name, "size_bytes": manifest["size_bytes"]}},
        )
        return {**manifest, "skipped": False}
