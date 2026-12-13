from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


ProviderStatus = Literal[
    "active",
    "not_configured",
    "rate_limited",
    "error",
    "unsupported",
]


class ProviderResult(BaseModel):
    provider_id: str
    name: str
    tier: Literal[1, 2]
    status: ProviderStatus
    cached: bool = False
    latency_ms: float = 0.0
    message: Optional[str] = None
    records: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class TTLCache:
    """Async-safe in-memory TTL cache with bounded capacity."""

    def __init__(self, ttl_seconds: int = 1800, max_items: int = 2048) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_items = max_items
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[Any]:
        now = time.monotonic()
        async with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                return None
            return value

    async def set(self, key: str, value: Any, ttl_override: Optional[int] = None) -> None:
        now = time.monotonic()
        ttl = ttl_override if ttl_override is not None else self.ttl_seconds
        async with self._lock:
            if len(self._store) >= self.max_items:
                # Evict expired first, then oldest
                expired = [k for k, (exp, _) in self._store.items() if now >= exp]
                for k in expired:
                    del self._store[k]
                if len(self._store) >= self.max_items:
                    oldest_key = min(self._store.items(), key=lambda item: item[1][0])[0]
                    del self._store[oldest_key]
            self._store[key] = (now + ttl, value)


class BaseProvider(ABC):
    """Extensible interface for Tier 1 (zero-key) and Tier 2 (API-key) OSINT providers."""

    provider_id: str
    name: str
    tier: Literal[1, 2]
    supported_types: tuple[str, ...] = ("discord_id", "username", "email", "ip")

    def is_configured(self) -> bool:
        return True

    def supports(self, query_type: str) -> bool:
        return query_type in self.supported_types

    @abstractmethod
    async def query(self, target: str, query_type: str) -> ProviderResult:
        """Execute an intelligence lookup for target & query_type."""
        ...
