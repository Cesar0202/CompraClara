"""Data Lake storage abstraction supporting local filesystem and MinIO S3."""

from __future__ import annotations

import hashlib
import io
import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from ingestion.config import Settings, get_settings


class DataLakeStorage(ABC):
    """Unified interface for Bronze, Silver, and Gold Data Lake layers."""

    @abstractmethod
    def write_bytes(self, layer: str, key: str, data: bytes) -> str:
        """Write raw bytes to a Data Lake layer and return the URI."""

    @abstractmethod
    def read_bytes(self, layer: str, key: str) -> bytes:
        """Read raw bytes from a Data Lake layer."""

    @abstractmethod
    def exists(self, layer: str, key: str) -> bool:
        """Check whether an object exists in a layer."""

    @abstractmethod
    def list_keys(self, layer: str, prefix: str = "") -> list[str]:
        """List object keys in a layer under a prefix."""

    def write_json(self, layer: str, key: str, payload: dict[str, Any] | list[Any]) -> str:
        raw = json.dumps(payload, ensure_ascii=False, indent=2, default=str).encode("utf-8")
        return self.write_bytes(layer, key, raw)

    def read_json(self, layer: str, key: str) -> Any:
        return json.loads(self.read_bytes(layer, key).decode("utf-8"))

    def write_parquet(self, layer: str, key: str, df: pd.DataFrame) -> str:
        buf = io.BytesIO()
        df.to_parquet(buf, index=False, engine="pyarrow", compression="snappy")
        return self.write_bytes(layer, key, buf.getvalue())

    def read_parquet(self, layer: str, key: str) -> pd.DataFrame:
        buf = io.BytesIO(self.read_bytes(layer, key))
        return pd.read_parquet(buf, engine="pyarrow")

    def write_bronze_artifact(
        self,
        key: str,
        raw_bytes: bytes,
        source: str,
        source_url: str,
        run_id: str,
        expected_sha256: str | None = None,
    ) -> dict[str, Any]:
        """Persist immutable raw bytes in Bronze alongside a provenance manifest."""
        actual_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        if expected_sha256 and actual_sha256.lower() != expected_sha256.lower():
            raise ValueError(
                f"SHA-256 mismatch for {key}: expected {expected_sha256}, got {actual_sha256}"
            )
        uri = self.write_bytes("bronze", key, raw_bytes)
        manifest = {
            "key": key,
            "uri": uri,
            "source": source,
            "source_url": source_url,
            "run_id": run_id,
            "extracted_at": datetime.now(timezone.utc).isoformat(),
            "size_bytes": len(raw_bytes),
            "sha256": actual_sha256,
        }
        self.write_json("bronze", f"{key}.manifest.json", manifest)
        return manifest


class LocalLakeStorage(DataLakeStorage):
    """Filesystem-backed Data Lake mirroring S3 bucket/key layout."""

    def __init__(self, base_path: Path) -> None:
        self.base_path = base_path.resolve()
        for layer in ("bronze", "silver", "gold"):
            (self.base_path / layer).mkdir(parents=True, exist_ok=True)

    def _resolve(self, layer: str, key: str) -> Path:
        clean_key = key.lstrip("/")
        target = (self.base_path / layer / clean_key).resolve()
        layer_root = (self.base_path / layer).resolve()
        if not str(target).startswith(str(layer_root)):
            raise ValueError(f"Invalid Data Lake key path traversal: {key}")
        return target

    def write_bytes(self, layer: str, key: str, data: bytes) -> str:
        target = self._resolve(layer, key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return f"file://{target.as_posix()}"

    def read_bytes(self, layer: str, key: str) -> bytes:
        return self._resolve(layer, key).read_bytes()

    def exists(self, layer: str, key: str) -> bool:
        return self._resolve(layer, key).exists()

    def list_keys(self, layer: str, prefix: str = "") -> list[str]:
        layer_root = (self.base_path / layer).resolve()
        if not layer_root.exists():
            return []
        keys: list[str] = []
        for path in layer_root.rglob("*"):
            if path.is_file():
                rel = path.relative_to(layer_root).as_posix()
                if rel.startswith(prefix.lstrip("/")):
                    keys.append(rel)
        return sorted(keys)


class MinioS3Storage(DataLakeStorage):
    """S3-compatible Data Lake backed by MinIO."""

    def __init__(self, settings: Settings) -> None:
        import boto3
        from botocore.exceptions import ClientError

        self._client_error = ClientError
        self.buckets = {
            "bronze": settings.minio_bucket_bronze,
            "silver": settings.minio_bucket_silver,
            "gold": settings.minio_bucket_gold,
        }
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.minio_endpoint,
            aws_access_key_id=settings.minio_access_key,
            aws_secret_access_key=settings.minio_secret_key,
        )
        existing = {b["Name"] for b in self.client.list_buckets().get("Buckets", [])}
        for bucket in self.buckets.values():
            if bucket not in existing:
                self.client.create_bucket(Bucket=bucket)

    def write_bytes(self, layer: str, key: str, data: bytes) -> str:
        bucket = self.buckets[layer]
        clean_key = key.lstrip("/")
        self.client.put_object(Bucket=bucket, Key=clean_key, Body=data)
        return f"s3://{bucket}/{clean_key}"

    def read_bytes(self, layer: str, key: str) -> bytes:
        bucket = self.buckets[layer]
        resp = self.client.get_object(Bucket=bucket, Key=key.lstrip("/"))
        return resp["Body"].read()

    def exists(self, layer: str, key: str) -> bool:
        bucket = self.buckets[layer]
        try:
            self.client.head_object(Bucket=bucket, Key=key.lstrip("/"))
            return True
        except self._client_error:
            return False

    def list_keys(self, layer: str, prefix: str = "") -> list[str]:
        bucket = self.buckets[layer]
        paginator = self.client.get_paginator("list_objects_v2")
        keys: list[str] = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix.lstrip("/")):
            for obj in page.get("Contents", []):
                keys.append(obj["Key"])
        return sorted(keys)


def get_lake_storage(settings: Settings | None = None) -> DataLakeStorage:
    cfg = settings or get_settings()
    if cfg.lake_backend.lower() == "s3":
        return MinioS3Storage(cfg)
    return LocalLakeStorage(cfg.local_lake_path)
