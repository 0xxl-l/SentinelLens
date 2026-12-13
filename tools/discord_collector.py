#!/usr/bin/env python3
"""
Discord Gateway passive metadata collector.
Reads DISCORD_BOT_TOKEN and DATABASE_PATH from .env, listens to official Gateway events
(on_user_update, on_member_update, on_message), and batch-flushes updates into SQLite.
"""
from __future__ import annotations

import asyncio
import os
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT_DIR / ".env")
except ImportError:
    pass

import discord

from backend.app.config import settings
from backend.app.db import SQLiteIntelRepository


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class CollectorBuffer:
    def __init__(self, repo: SQLiteIntelRepository) -> None:
        self.repo = repo
        self.users: dict[str, tuple[str, str | None, str | None, str]] = {}
        self.history: list[tuple[str, str | None, str, str]] = []
        self.messages: list[tuple[str, str, str | None, str | None, str, str]] = []
        self.total_written = 0
        self.lock = asyncio.Lock()

    async def queue_user(self, user: discord.abc.User, timestamp: str | None = None) -> None:
        ts = timestamp or utc_now_iso()
        avatar_url = str(user.display_avatar.url) if user.display_avatar else None
        global_name = getattr(user, "global_name", None)
        async with self.lock:
            self.users[str(user.id)] = (user.name, global_name, avatar_url, ts)

    async def queue_username_change(self, discord_id: str, old_name: str | None, new_name: str) -> None:
        ts = utc_now_iso()
        async with self.lock:
            self.history.append((discord_id, old_name, new_name, ts))

    async def queue_message(self, message: discord.Message) -> None:
        ts = message.created_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        guild_id = str(message.guild.id) if message.guild else None
        channel_id = str(message.channel.id)
        async with self.lock:
            self.messages.append(
                (str(message.id), str(message.author.id), guild_id, channel_id, message.content[:2000], ts)
            )

    async def flush(self, bot_tag: str | None, guilds_count: int, status: str = "online") -> int:
        async with self.lock:
            users_batch = list(self.users.items())
            history_batch = list(self.history)
            messages_batch = list(self.messages)
            self.users.clear()
            self.history.clear()
            self.messages.clear()

        written = 0
        with self.repo.connect() as conn:
            for did, (uname, gname, avatar, ts) in users_batch:
                conn.execute(
                    """
                    INSERT INTO discord_users (discord_id, current_username, global_name, avatar_url, first_seen, last_seen)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(discord_id) DO UPDATE SET
                        current_username = excluded.current_username,
                        global_name = COALESCE(excluded.global_name, discord_users.global_name),
                        avatar_url = COALESCE(excluded.avatar_url, discord_users.avatar_url),
                        last_seen = excluded.last_seen
                    """,
                    (did, uname, gname, avatar, ts, ts),
                )
                written += 1

            if history_batch:
                conn.executemany(
                    "INSERT INTO username_history (discord_id, old_username, new_username, changed_at) VALUES (?, ?, ?, ?)",
                    history_batch,
                )
                written += len(history_batch)

            if messages_batch:
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO indexed_messages (message_id, discord_id, guild_id, channel_id, content, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    messages_batch,
                )
                written += len(messages_batch)

            self.total_written += written
            conn.execute(
                """
                INSERT INTO collector_heartbeat (id, status, bot_tag, guilds_count, events_buffered, events_written, last_heartbeat)
                VALUES (1, ?, ?, ?, 0, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status = excluded.status,
                    bot_tag = excluded.bot_tag,
                    guilds_count = excluded.guilds_count,
                    events_buffered = 0,
                    events_written = excluded.events_written,
                    last_heartbeat = excluded.last_heartbeat
                """,
                (status, bot_tag, guilds_count, self.total_written, utc_now_iso()),
            )
            conn.commit()
        return written


class SentinelCollectorClient(discord.Client):
    def __init__(self, buffer: CollectorBuffer, flush_interval: float, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.buffer = buffer
        self.flush_interval = flush_interval
        self._flush_task: asyncio.Task[None] | None = None

    async def setup_hook(self) -> None:
        self._flush_task = asyncio.create_task(self._flush_loop())

    async def _flush_loop(self) -> None:
        await self.wait_until_ready()
        while not self.is_closed():
            try:
                bot_tag = str(self.user) if self.user else None
                await self.buffer.flush(bot_tag=bot_tag, guilds_count=len(self.guilds), status="online")
            except Exception as exc:
                print(f"[collector] flush error: {exc}", file=sys.stderr)
            await asyncio.sleep(self.flush_interval)

    async def on_ready(self) -> None:
        print(f"[collector] Connected as {self.user} across {len(self.guilds)} guild(s)")
        for guild in self.guilds:
            for member in guild.members:
                await self.buffer.queue_user(member)

    async def on_user_update(self, before: discord.User, after: discord.User) -> None:
        await self.buffer.queue_user(after)
        if before.name != after.name:
            await self.buffer.queue_username_change(str(after.id), before.name, after.name)

    async def on_member_update(self, before: discord.Member, after: discord.Member) -> None:
        await self.buffer.queue_user(after)
        if before.nick != after.nick:
            old_label = before.nick or before.name
            new_label = after.nick or after.name
            await self.buffer.queue_username_change(str(after.id), old_label, new_label)

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot:
            return
        await self.buffer.queue_user(message.author)
        if message.content:
            await self.buffer.queue_message(message)

    async def close(self) -> None:
        bot_tag = str(self.user) if self.user else None
        await self.buffer.flush(bot_tag=bot_tag, guilds_count=len(self.guilds), status="offline")
        if self._flush_task:
            self._flush_task.cancel()
        await super().close()


def main() -> int:
    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    if not token or token == "your_discord_bot_token_here":
        print(
            "[collector] DISCORD_BOT_TOKEN is not set in .env.\n"
            "Set a valid bot token from https://discord.com/developers/applications to start live Gateway collection.",
            file=sys.stderr,
        )
        return 1

    flush_interval = float(os.getenv("COLLECTOR_FLUSH_INTERVAL", "3.0"))
    repo = SQLiteIntelRepository(settings.resolved_db_path)
    buffer = CollectorBuffer(repo)

    intents = discord.Intents.default()
    intents.members = True
    intents.message_content = True

    client = SentinelCollectorClient(buffer=buffer, flush_interval=flush_interval, intents=intents)

    def _handle_sig(*_: Any) -> None:
        asyncio.create_task(client.close())

    try:
        signal.signal(signal.SIGINT, _handle_sig)
        signal.signal(signal.SIGTERM, _handle_sig)
    except Exception:
        pass

    client.run(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
