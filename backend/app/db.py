from __future__ import annotations

import sqlite3
from abc import ABC, abstractmethod
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

from .models import (
    BreachRecord,
    CollectorStatusResponse,
    DiscordUserProfile,
    IndexedMessageEntry,
    StatsResponse,
    UsernameHistoryEntry,
)


SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA foreign_keys = ON;
PRAGMA temp_store = MEMORY;

CREATE TABLE IF NOT EXISTS discord_users (
    discord_id TEXT PRIMARY KEY,
    current_username TEXT,
    global_name TEXT,
    avatar_url TEXT,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS username_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT NOT NULL,
    old_username TEXT,
    new_username TEXT NOT NULL,
    changed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_username_history_discord_id ON username_history(discord_id);
CREATE INDEX IF NOT EXISTS idx_username_history_new_username ON username_history(new_username COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_username_history_old_username ON username_history(old_username COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS indexed_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT UNIQUE NOT NULL,
    discord_id TEXT NOT NULL,
    guild_id TEXT,
    channel_id TEXT,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_indexed_messages_discord_id ON indexed_messages(discord_id);
CREATE INDEX IF NOT EXISTS idx_indexed_messages_created_at ON indexed_messages(created_at DESC);

CREATE TABLE IF NOT EXISTS breaches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discord_id TEXT,
    email TEXT,
    username TEXT,
    ip_address TEXT,
    password_hash TEXT,
    source TEXT NOT NULL,
    leaked_at TEXT,
    dedup_key TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS idx_breaches_discord_id ON breaches(discord_id);
CREATE INDEX IF NOT EXISTS idx_breaches_email ON breaches(email COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_breaches_username ON breaches(username COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_breaches_ip_address ON breaches(ip_address);
CREATE INDEX IF NOT EXISTS idx_breaches_source ON breaches(source);

CREATE TABLE IF NOT EXISTS collector_heartbeat (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    status TEXT NOT NULL,
    bot_tag TEXT,
    guilds_count INTEGER NOT NULL DEFAULT 0,
    events_buffered INTEGER NOT NULL DEFAULT 0,
    events_written INTEGER NOT NULL DEFAULT 0,
    last_heartbeat TEXT
);
"""


def compute_breach_dedup_key(row: dict[str, Any]) -> str:
    """Deterministic key used for idempotent breach deduplication."""
    parts = [
        (row.get("discord_id") or "").strip(),
        (row.get("email") or "").strip().lower(),
        (row.get("username") or "").strip().lower(),
        (row.get("ip_address") or "").strip(),
        (row.get("password_hash") or "").strip(),
        (row.get("source") or "").strip().lower(),
    ]
    return "|".join(parts)


class IntelRepository(ABC):
    """Repository abstraction allowing seamless swap from SQLite to PostgreSQL/ClickHouse."""

    @abstractmethod
    def init_schema(self) -> None: ...

    @abstractmethod
    def get_stats(self) -> StatsResponse: ...

    @abstractmethod
    def get_user(self, discord_id: str) -> Optional[DiscordUserProfile]: ...

    @abstractmethod
    def get_users_by_ids(self, discord_ids: Iterable[str]) -> list[DiscordUserProfile]: ...

    @abstractmethod
    def find_users_by_username(self, username: str) -> list[DiscordUserProfile]: ...

    @abstractmethod
    def get_username_history(self, discord_ids: Iterable[str]) -> list[UsernameHistoryEntry]: ...

    @abstractmethod
    def get_messages(self, discord_ids: Iterable[str], limit: int = 100) -> list[IndexedMessageEntry]: ...

    @abstractmethod
    def query_breaches(
        self,
        *,
        discord_ids: Optional[Iterable[str]] = None,
        emails: Optional[Iterable[str]] = None,
        usernames: Optional[Iterable[str]] = None,
        ips: Optional[Iterable[str]] = None,
    ) -> list[BreachRecord]: ...

    @abstractmethod
    def bulk_insert_breaches(self, rows: list[dict[str, Any]]) -> tuple[int, int]:
        """Insert normalized breach dicts in a transaction. Returns (inserted, deduplicated)."""
        ...

    @abstractmethod
    def get_collector_status(self) -> CollectorStatusResponse: ...


class SQLiteIntelRepository(IntelRepository):
    """High-performance SQLite implementation with WAL mode and indexed lookups."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 5000;")
        try:
            yield conn
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            conn.commit()

    def get_stats(self) -> StatsResponse:
        with self.connect() as conn:
            total_breaches = conn.execute("SELECT COUNT(*) FROM breaches").fetchone()[0]
            tracked_users = conn.execute("SELECT COUNT(*) FROM discord_users").fetchone()[0]
            unique_ips = conn.execute(
                "SELECT COUNT(DISTINCT ip_address) FROM breaches WHERE ip_address IS NOT NULL AND ip_address != ''"
            ).fetchone()[0]
            unique_emails = conn.execute(
                "SELECT COUNT(DISTINCT LOWER(email)) FROM breaches WHERE email IS NOT NULL AND email != ''"
            ).fetchone()[0]
            username_history_count = conn.execute("SELECT COUNT(*) FROM username_history").fetchone()[0]
            indexed_messages_count = conn.execute("SELECT COUNT(*) FROM indexed_messages").fetchone()[0]
            breach_sources_count = conn.execute("SELECT COUNT(DISTINCT source) FROM breaches").fetchone()[0]
            last_user_seen = conn.execute("SELECT MAX(last_seen) FROM discord_users").fetchone()[0]
            last_hb = conn.execute("SELECT last_heartbeat FROM collector_heartbeat WHERE id = 1").fetchone()
            last_sync = (last_hb[0] if last_hb and last_hb[0] else None) or last_user_seen

            samples: list[dict[str, str]] = []
            sample_user = conn.execute(
                """
                SELECT u.discord_id, u.current_username
                FROM discord_users u
                INNER JOIN breaches b ON b.discord_id = u.discord_id
                GROUP BY u.discord_id
                ORDER BY COUNT(b.id) DESC
                LIMIT 1
                """
            ).fetchone()
            if sample_user:
                samples.append({"label": sample_user["discord_id"], "query": sample_user["discord_id"], "type": "discord_id"})
                if sample_user["current_username"]:
                    samples.append({"label": sample_user["current_username"], "query": sample_user["current_username"], "type": "username"})

            sample_email = conn.execute(
                "SELECT email FROM breaches WHERE email IS NOT NULL AND email != '' GROUP BY LOWER(email) ORDER BY COUNT(*) DESC LIMIT 1"
            ).fetchone()
            if sample_email:
                samples.append({"label": sample_email["email"], "query": sample_email["email"], "type": "email"})

            sample_ip = conn.execute(
                "SELECT ip_address FROM breaches WHERE ip_address IS NOT NULL AND ip_address != '' GROUP BY ip_address ORDER BY COUNT(*) DESC LIMIT 1"
            ).fetchone()
            if sample_ip:
                samples.append({"label": sample_ip["ip_address"], "query": sample_ip["ip_address"], "type": "ip"})

        return StatsResponse(
            total_breaches=total_breaches,
            tracked_users=tracked_users,
            unique_ips=unique_ips,
            unique_emails=unique_emails,
            username_history_count=username_history_count,
            indexed_messages_count=indexed_messages_count,
            breach_sources_count=breach_sources_count,
            last_sync=last_sync,
            sample_queries=samples,
        )

    def get_user(self, discord_id: str) -> Optional[DiscordUserProfile]:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT discord_id, current_username, global_name, avatar_url, first_seen, last_seen FROM discord_users WHERE discord_id = ?",
                (discord_id.strip(),),
            ).fetchone()
            return DiscordUserProfile(**dict(row)) if row else None

    def get_users_by_ids(self, discord_ids: Iterable[str]) -> list[DiscordUserProfile]:
        ids = [i.strip() for i in discord_ids if i and i.strip()]
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        with self.connect() as conn:
            rows = conn.execute(
                f"SELECT discord_id, current_username, global_name, avatar_url, first_seen, last_seen FROM discord_users WHERE discord_id IN ({placeholders})",
                ids,
            ).fetchall()
            return [DiscordUserProfile(**dict(r)) for r in rows]

    def find_users_by_username(self, username: str) -> list[DiscordUserProfile]:
        u = username.strip().lstrip("@").strip()
        if not u:
            return []
        variants = [u]
        if "#" in u:
            base = u.split("#", 1)[0].strip()
            if base and base.lower() != u.lower():
                variants.append(base)
        placeholders = ",".join("?" for _ in variants)
        lowered = [v.lower() for v in variants]
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT DISTINCT u.discord_id, u.current_username, u.global_name, u.avatar_url, u.first_seen, u.last_seen
                FROM discord_users u
                LEFT JOIN username_history h ON h.discord_id = u.discord_id
                LEFT JOIN breaches b ON b.discord_id = u.discord_id
                WHERE LOWER(u.current_username) IN ({placeholders})
                   OR LOWER(u.global_name) IN ({placeholders})
                   OR LOWER(h.new_username) IN ({placeholders})
                   OR LOWER(h.old_username) IN ({placeholders})
                   OR LOWER(b.username) IN ({placeholders})
                """,
                lowered * 5,
            ).fetchall()
            return [DiscordUserProfile(**dict(r)) for r in rows]

    def get_username_history(self, discord_ids: Iterable[str]) -> list[UsernameHistoryEntry]:
        ids = [i.strip() for i in discord_ids if i and i.strip()]
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT id, discord_id, old_username, new_username, changed_at
                FROM username_history
                WHERE discord_id IN ({placeholders})
                ORDER BY changed_at DESC, id DESC
                """,
                ids,
            ).fetchall()
            return [UsernameHistoryEntry(**dict(r)) for r in rows]

    def get_messages(self, discord_ids: Iterable[str], limit: int = 100) -> list[IndexedMessageEntry]:
        ids = [i.strip() for i in discord_ids if i and i.strip()]
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT id, message_id, discord_id, guild_id, channel_id, content, created_at
                FROM indexed_messages
                WHERE discord_id IN ({placeholders})
                ORDER BY created_at DESC
                LIMIT ?
                """,
                [*ids, limit],
            ).fetchall()
            return [IndexedMessageEntry(**dict(r)) for r in rows]

    def query_breaches(
        self,
        *,
        discord_ids: Optional[Iterable[str]] = None,
        emails: Optional[Iterable[str]] = None,
        usernames: Optional[Iterable[str]] = None,
        ips: Optional[Iterable[str]] = None,
    ) -> list[BreachRecord]:
        clauses: list[str] = []
        params: list[Any] = []

        d_ids = [x.strip() for x in (discord_ids or []) if x and x.strip()]
        if d_ids:
            clauses.append(f"discord_id IN ({','.join('?' for _ in d_ids)})")
            params.extend(d_ids)

        em = [x.strip().lower() for x in (emails or []) if x and x.strip()]
        if em:
            clauses.append(f"LOWER(email) IN ({','.join('?' for _ in em)})")
            params.extend(em)

        un = [x.strip().lower() for x in (usernames or []) if x and x.strip()]
        if un:
            clauses.append(f"LOWER(username) IN ({','.join('?' for _ in un)})")
            params.extend(un)

        ip_list = [x.strip() for x in (ips or []) if x and x.strip()]
        if ip_list:
            clauses.append(f"ip_address IN ({','.join('?' for _ in ip_list)})")
            params.extend(ip_list)

        if not clauses:
            return []

        where_sql = " OR ".join(clauses)
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT id, discord_id, email, username, ip_address, password_hash, source, leaked_at
                FROM breaches
                WHERE {where_sql}
                ORDER BY COALESCE(leaked_at, '') DESC, id DESC
                """,
                params,
            ).fetchall()
            return [BreachRecord(**dict(r)) for r in rows]

    def bulk_insert_breaches(self, rows: list[dict[str, Any]]) -> tuple[int, int]:
        if not rows:
            return 0, 0

        prepared: list[tuple[Any, ...]] = []
        for row in rows:
            dedup_key = compute_breach_dedup_key(row)
            prepared.append(
                (
                    row.get("discord_id") or None,
                    row.get("email") or None,
                    row.get("username") or None,
                    row.get("ip_address") or None,
                    row.get("password_hash") or None,
                    row.get("source") or "UploadedDataset",
                    row.get("leaked_at") or None,
                    dedup_key,
                )
            )

        with self.connect() as conn:
            before_changes = conn.total_changes
            conn.executemany(
                """
                INSERT OR IGNORE INTO breaches (
                    discord_id, email, username, ip_address, password_hash, source, leaked_at, dedup_key
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                prepared,
            )
            conn.commit()
            inserted = conn.total_changes - before_changes

        deduplicated = len(prepared) - inserted
        return inserted, max(0, deduplicated)

    def get_collector_status(self) -> CollectorStatusResponse:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT status, bot_tag, guilds_count, events_buffered, events_written, last_heartbeat FROM collector_heartbeat WHERE id = 1"
            ).fetchone()

        if not row:
            return CollectorStatusResponse(
                status="unconfigured",
                storage_engine="SQLite (WAL Mode)",
            )

        status = row["status"]
        last_hb = row["last_heartbeat"]
        if status == "online" and last_hb:
            try:
                hb_dt = datetime.fromisoformat(last_hb.replace("Z", "+00:00"))
                age_sec = (datetime.now(timezone.utc) - hb_dt).total_seconds()
                if age_sec > 30:
                    status = "offline"
            except ValueError:
                pass

        return CollectorStatusResponse(
            status=status,
            bot_tag=row["bot_tag"],
            guilds_count=row["guilds_count"],
            events_buffered=row["events_buffered"],
            events_written=row["events_written"],
            last_heartbeat=last_hb,
            storage_engine="SQLite (WAL Mode)",
        )
