from __future__ import annotations

import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = str(ROOT_DIR / "data" / "intel.db")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_path: str = os.getenv("DATABASE_PATH", DEFAULT_DB_PATH)
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"
    enable_external_geoip: bool = True
    geoip_cache_ttl_seconds: int = 3600

    # Tier 2 Plug-and-Play Provider Keys (.env driven)
    hibp_api_key: str = ""
    leakcheck_api_key: str = ""
    snusbase_api_key: str = ""
    hudsonrock_api_key: str = ""
    enable_hudsonrock_free_osint: bool = True
    discord_bot_token: str = ""

    # Ingestion security limits
    max_ingest_file_mb: int = 50
    max_ingest_rows: int = 250000
    max_ingest_line_bytes: int = 65536

    @property
    def resolved_db_path(self) -> Path:
        p = Path(self.database_path)
        if not p.is_absolute():
            p = ROOT_DIR / p
        return p

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


def is_configured_secret(value: str, placeholders: tuple[str, ...] = ()) -> bool:
    cleaned = (value or "").strip()
    if not cleaned:
        return False
    lower = cleaned.lower()
    if lower.startswith("your_") or "placeholder" in lower or lower in placeholders:
        return False
    return True


settings = Settings()
