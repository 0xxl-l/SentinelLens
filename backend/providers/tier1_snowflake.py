from __future__ import annotations

import time

from backend.app.snowflake import decode_snowflake
from .base import BaseProvider, ProviderResult


class SnowflakeProvider(BaseProvider):
    provider_id = "snowflake_decoder"
    name = "Discord Snowflake Decoder"
    tier = 1
    supported_types = ("discord_id",)

    async def query(self, target: str, query_type: str) -> ProviderResult:
        t0 = time.perf_counter()
        if query_type != "discord_id":
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="unsupported",
                message="Applies to 17–20 digit Discord IDs.",
            )

        info = decode_snowflake(target)
        latency = round((time.perf_counter() - t0) * 1000, 2)
        if not info:
            return ProviderResult(
                provider_id=self.provider_id,
                name=self.name,
                tier=self.tier,
                status="error",
                latency_ms=latency,
                message="Invalid Discord Snowflake ID.",
            )

        return ProviderResult(
            provider_id=self.provider_id,
            name=self.name,
            tier=self.tier,
            status="active",
            latency_ms=latency,
            message=f"Created {info.created_at_utc} ({info.relative_age})",
            metadata=info.model_dump(),
        )
