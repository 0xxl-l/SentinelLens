from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel


DISCORD_EPOCH_MS = 1420070400000


class SnowflakeInfo(BaseModel):
    id: str
    valid: bool
    timestamp_ms: int
    created_at_utc: str
    relative_age: str
    worker_id: int
    process_id: int
    increment: int


def is_valid_discord_id(value: str) -> bool:
    """Return True if value is a 17-20 digit numeric Discord Snowflake."""
    s = value.strip()
    if not s.isdigit() or not (17 <= len(s) <= 20):
        return False
    snowflake = int(s)
    ts_ms = (snowflake >> 22) + DISCORD_EPOCH_MS
    # Discord launched in 2015; ensure decoded timestamp is >= Discord epoch and <= far future (2100)
    return DISCORD_EPOCH_MS <= ts_ms <= 4102444800000


def format_relative_age(dt: datetime, now: Optional[datetime] = None) -> str:
    """Format a human-readable relative age string like '4y 3mo ago'."""
    now = now or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = now - dt
    total_seconds = int(delta.total_seconds())
    if total_seconds < 0:
        return "in the future"
    if total_seconds < 60:
        return f"{total_seconds}s ago"
    minutes = total_seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    if days < 30:
        return f"{days}d ago"
    years = days // 365
    rem_days = days % 365
    months = rem_days // 30
    if years > 0:
        return f"{years}y {months}mo ago" if months > 0 else f"{years}y ago"
    return f"{days // 30}mo {days % 30}d ago" if (days % 30) > 0 else f"{days // 30}mo ago"


def decode_snowflake(snowflake_str: str) -> Optional[SnowflakeInfo]:
    """Decode a Discord Snowflake ID into exact UTC creation timestamp and internal IDs."""
    s = snowflake_str.strip()
    if not is_valid_discord_id(s):
        return None
    snowflake = int(s)
    timestamp_ms = (snowflake >> 22) + DISCORD_EPOCH_MS
    worker_id = (snowflake & 0x3E0000) >> 17
    process_id = (snowflake & 0x1F000) >> 12
    increment = snowflake & 0xFFF

    dt = datetime.fromtimestamp(timestamp_ms / 1000.0, tz=timezone.utc)
    return SnowflakeInfo(
        id=s,
        valid=True,
        timestamp_ms=timestamp_ms,
        created_at_utc=dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        relative_age=format_relative_age(dt),
        worker_id=worker_id,
        process_id=process_id,
        increment=increment,
    )
