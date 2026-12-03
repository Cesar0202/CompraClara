"""Centralized configuration for CompraClara pipelines and services."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"

    # Data Lake
    lake_backend: str = "local"  # "local" or "s3"
    local_lake_path: Path = Path("./data_lake")
    minio_endpoint: str = "http://localhost:9000"
    minio_access_key: str = "compraclara_minio"
    minio_secret_key: str = "compraclara_minio_secret"
    minio_bucket_bronze: str = "bronze"
    minio_bucket_silver: str = "silver"
    minio_bucket_gold: str = "gold"

    # Data Warehouse
    database_url: str = "sqlite:///./data_lake/compraclara_dw.db"

    # Official Sources
    ocds_base_url: str = "https://contratacionesabiertas.oece.gob.pe"
    conosce_base_url: str = "https://conosce.osce.gob.pe/buscador/assets/67ae6c4a/reportes"
    ingestion_timeout_seconds: int = 60
    ingestion_max_retries: int = 3
    ingestion_rate_limit_delay: float = 0.5


@lru_cache
def get_settings() -> Settings:
    return Settings()
