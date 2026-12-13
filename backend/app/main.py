from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from backend.providers.registry import ProviderRegistry
from .config import settings
from .db import IntelRepository, SQLiteIntelRepository
from .ingestor import SafeIngestError, stream_parse_binary
from .models import (
    CollectorStatusResponse,
    IngestResponse,
    IPIntelResponse,
    ProviderCatalogItem,
    QueryType,
    SearchResponse,
    StatsResponse,
)


def create_repository() -> IntelRepository:
    return SQLiteIntelRepository(settings.resolved_db_path)


repo: IntelRepository = create_repository()
providers = ProviderRegistry(repo)

app = FastAPI(
    title="SentinelLens — Discord OSINT & Breach Intelligence API",
    version="1.0.0",
    description="Multi-provider OSINT enrichment, Snowflake decoding, live username scanning, and 2-hop breach correlation.",
    contact={"name": "0xxl-l", "url": "https://github.com/0xxl-l"},
    license_info={"name": "MIT"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/providers", response_model=list[ProviderCatalogItem])
def list_providers() -> list[ProviderCatalogItem]:
    return [ProviderCatalogItem(**item) for item in providers.get_provider_catalog()]


@app.get("/api/v1/stats", response_model=StatsResponse)
def get_stats() -> StatsResponse:
    return repo.get_stats()


@app.get("/api/v1/search", response_model=SearchResponse)
async def search_intel(
    q: str = Query(..., min_length=1, max_length=256, description="Discord ID, username, email, or IP address"),
    type: QueryType = Query("auto", description="Query type override or auto-detection"),
) -> SearchResponse:
    cleaned = q.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Search query cannot be empty.")
    return await providers.execute_pipelined_search(cleaned, type)


@app.post("/api/v1/ingest", response_model=IngestResponse)
def ingest_dataset(
    file: UploadFile = File(...),
    source: Optional[str] = Form(None),
) -> IngestResponse:
    t0 = time.perf_counter()
    filename = file.filename or "dataset.csv"
    default_source = (source or Path(filename).stem or "UploadedDataset").strip()

    max_bytes = settings.max_ingest_file_mb * 1024 * 1024
    batch: list[dict] = []
    batch_size = 2000
    rows_processed = 0
    rows_inserted = 0
    rows_deduplicated = 0

    try:
        file.file.seek(0)
        for record in stream_parse_binary(
            file.file,
            filename=filename,
            default_source=default_source,
            content_type=file.content_type,
            max_bytes=max_bytes,
            max_line_bytes=settings.max_ingest_line_bytes,
            max_rows=settings.max_ingest_rows,
        ):
            rows_processed += 1
            batch.append(record)
            if len(batch) >= batch_size:
                ins, dedup = repo.bulk_insert_breaches(batch)
                rows_inserted += ins
                rows_deduplicated += dedup
                batch.clear()

        if batch:
            ins, dedup = repo.bulk_insert_breaches(batch)
            rows_inserted += ins
            rows_deduplicated += dedup
    except SafeIngestError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    duration_ms = round((time.perf_counter() - t0) * 1000, 2)
    return IngestResponse(
        filename=filename,
        source=default_source,
        rows_processed=rows_processed,
        rows_inserted=rows_inserted,
        rows_deduplicated=rows_deduplicated,
        duration_ms=duration_ms,
    )


@app.get("/api/v1/ip/{ip_address}", response_model=IPIntelResponse)
async def get_ip_intelligence(ip_address: str) -> IPIntelResponse:
    data = await providers.live_ip.lookup(ip_address)
    return IPIntelResponse(**data)


@app.get("/api/v1/collector/status", response_model=CollectorStatusResponse)
def get_collector_status() -> CollectorStatusResponse:
    return repo.get_collector_status()
