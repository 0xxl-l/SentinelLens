from __future__ import annotations

import time

from backend.app.correlator import run_correlated_search
from backend.app.db import IntelRepository
from .base import BaseProvider, ProviderResult


class LocalIndexedDBProvider(BaseProvider):
    provider_id = "local_indexed_db"
    name = "Local SQLite 2-Hop Index"
    tier = 1
    supported_types = ("discord_id", "username", "email", "ip")

    def __init__(self, repo: IntelRepository) -> None:
        self.repo = repo

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        res = run_correlated_search(self.repo, target, query_type)  # type: ignore[arg-type]
        latency = round((time.perf_counter() - t0) * 1000, 2)
        return ProviderResult(
            provider_id=self.provider_id,
            name=self.name,
            tier=self.tier,
            status="active",
            latency_ms=latency,
            message=f"{len(res.breaches)} breach rows · {len(res.username_history)} handle events",
            records=[b.model_dump() for b in res.breaches],
            metadata={
                "search_response": res,
            },
        )
