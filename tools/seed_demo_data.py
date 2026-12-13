#!/usr/bin/env python3
"""
Seeds the SentinelLens SQLite database with 60+ realistic synthetic records
(interconnected Discord IDs, username histories, sample messages, and multi-hop
email/IP correlations) so the UI, search, and correlation graph work out of the box.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.config import settings
from backend.app.db import SQLiteIntelRepository
from backend.app.snowflake import DISCORD_EPOCH_MS


def make_snowflake(iso_ts: str, worker_id: int = 1, process_id: int = 0, increment: int = 1) -> str:
    dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
    ms = int(dt.timestamp() * 1000) - DISCORD_EPOCH_MS
    val = (ms << 22) | ((worker_id & 0x1F) << 17) | ((process_id & 0x1F) << 12) | (increment & 0xFFF)
    return str(val)


def make_msg_snowflake(iso_ts: str, idx: int) -> str:
    return make_snowflake(iso_ts, worker_id=(idx % 8) + 1, process_id=(idx % 4), increment=idx + 10)


USERS = [
    {
        "discord_id": make_snowflake("2018-04-12T14:22:10Z", worker_id=3, process_id=1, increment=42),
        "current_username": "kestrel_ops",
        "global_name": "Kestrel",
        "avatar_url": None,
        "first_seen": "2022-03-10T08:15:00Z",
        "last_seen": "2026-12-10T19:40:00Z",
    },
    {
        "discord_id": make_snowflake("2020-09-18T21:05:44Z", worker_id=7, process_id=2, increment=109),
        "current_username": "kestrel_alt",
        "global_name": "Kestrel Backup",
        "avatar_url": None,
        "first_seen": "2023-01-19T12:00:00Z",
        "last_seen": "2026-11-28T03:11:00Z",
    },
    {
        "discord_id": make_snowflake("2017-01-25T09:14:33Z", worker_id=1, process_id=0, increment=7),
        "current_username": "nyx_archive",
        "global_name": "Nyx",
        "avatar_url": None,
        "first_seen": "2021-07-04T16:30:00Z",
        "last_seen": "2026-12-12T22:05:00Z",
    },
    {
        "discord_id": make_snowflake("2019-06-03T18:45:12Z", worker_id=4, process_id=3, increment=88),
        "current_username": "mira_cloud",
        "global_name": "Mira K.",
        "avatar_url": None,
        "first_seen": "2022-11-01T10:12:00Z",
        "last_seen": "2026-12-09T14:20:00Z",
    },
    {
        "discord_id": make_snowflake("2021-11-29T04:50:00Z", worker_id=2, process_id=1, increment=55),
        "current_username": "vortex_sys",
        "global_name": "Vortex",
        "avatar_url": None,
        "first_seen": "2023-05-14T20:00:00Z",
        "last_seen": "2026-12-11T09:30:00Z",
    },
    {
        "discord_id": make_snowflake("2022-08-15T11:30:20Z", worker_id=5, process_id=2, increment=31),
        "current_username": "solaris_dev",
        "global_name": "Solaris",
        "avatar_url": None,
        "first_seen": "2024-02-02T07:45:00Z",
        "last_seen": "2026-12-01T18:10:00Z",
    },
    {
        "discord_id": make_snowflake("2016-11-08T16:12:05Z", worker_id=0, process_id=1, increment=12),
        "current_username": "ash_sec",
        "global_name": "Ash",
        "avatar_url": None,
        "first_seen": "2021-02-18T11:20:00Z",
        "last_seen": "2026-12-13T08:00:00Z",
    },
    {
        "discord_id": make_snowflake("2023-03-22T23:18:50Z", worker_id=6, process_id=0, increment=91),
        "current_username": "cobalt_node",
        "global_name": "Cobalt",
        "avatar_url": None,
        "first_seen": "2024-06-11T15:00:00Z",
        "last_seen": "2026-12-08T12:40:00Z",
    },
    {
        "discord_id": make_snowflake("2020-02-14T07:20:00Z", worker_id=2, process_id=4, increment=19),
        "current_username": "lyra_net",
        "global_name": "Lyra",
        "avatar_url": None,
        "first_seen": "2023-08-19T19:00:00Z",
        "last_seen": "2026-12-07T21:15:00Z",
    },
    {
        "discord_id": make_snowflake("2024-01-05T13:10:10Z", worker_id=1, process_id=1, increment=4),
        "current_username": "clean_observer",
        "global_name": "Observer (Clean)",
        "avatar_url": None,
        "first_seen": "2025-01-10T09:00:00Z",
        "last_seen": "2026-12-13T10:00:00Z",
    },
    {
        "discord_id": make_snowflake("2019-12-19T02:44:31Z", worker_id=8, process_id=2, increment=63),
        "current_username": "talon_rt",
        "global_name": "Talon",
        "avatar_url": None,
        "first_seen": "2022-09-05T13:12:00Z",
        "last_seen": "2026-11-30T17:50:00Z",
    },
    {
        "discord_id": make_snowflake("2021-05-11T15:02:18Z", worker_id=3, process_id=3, increment=77),
        "current_username": "ember_proxy",
        "global_name": "Ember",
        "avatar_url": None,
        "first_seen": "2023-11-22T06:30:00Z",
        "last_seen": "2026-12-04T20:22:00Z",
    },
]

# Shortcuts to IDs for cross-table references
ID_KESTREL = USERS[0]["discord_id"]
ID_KESTREL_ALT = USERS[1]["discord_id"]
ID_NYX = USERS[2]["discord_id"]
ID_MIRA = USERS[3]["discord_id"]
ID_VORTEX = USERS[4]["discord_id"]
ID_SOLARIS = USERS[5]["discord_id"]
ID_ASH = USERS[6]["discord_id"]
ID_COBALT = USERS[7]["discord_id"]
ID_LYRA = USERS[8]["discord_id"]
ID_CLEAN = USERS[9]["discord_id"]
ID_TALON = USERS[10]["discord_id"]
ID_EMBER = USERS[11]["discord_id"]


USERNAME_HISTORY = [
    (ID_KESTREL, "kestrel#4091", "kestrel_v1", "2022-06-14T10:12:00Z"),
    (ID_KESTREL, "kestrel_v1", "kestrel_dev", "2023-08-21T18:40:00Z"),
    (ID_KESTREL, "kestrel_dev", "kestrel_ops", "2025-02-03T09:05:00Z"),
    (ID_KESTREL_ALT, "kestrel_bkp#1102", "kestrel_alt", "2024-04-11T22:15:00Z"),
    (ID_NYX, "nyx#0009", "nyx_sec", "2022-01-19T14:00:00Z"),
    (ID_NYX, "nyx_sec", "nyx_archive", "2024-09-30T11:25:00Z"),
    (ID_MIRA, "mira.k#8821", "miracloud", "2023-03-17T08:50:00Z"),
    (ID_MIRA, "miracloud", "mira_cloud", "2025-06-12T19:10:00Z"),
    (ID_VORTEX, "vx_core#3310", "vortex_net", "2023-12-01T15:30:00Z"),
    (ID_VORTEX, "vortex_net", "vortex_sys", "2025-10-08T07:45:00Z"),
    (ID_SOLARIS, "solaris#5510", "solaris_dev", "2024-05-18T13:20:00Z"),
    (ID_ASH, "ash_01#0404", "ash_ir", "2021-11-11T11:11:00Z"),
    (ID_ASH, "ash_ir", "ash_sec", "2024-01-22T16:40:00Z"),
    (ID_COBALT, "cobalt_io", "cobalt_node", "2025-03-09T20:15:00Z"),
    (ID_LYRA, "lyra#2219", "lyra_net", "2024-07-04T12:00:00Z"),
    (ID_TALON, "talon_old#7720", "talon_rt", "2023-09-14T04:55:00Z"),
    (ID_EMBER, "ember_box", "ember_proxy", "2024-11-02T17:05:00Z"),
]


MESSAGES = [
    (ID_KESTREL, "981234567890123001", "981234567890123101", "Migrated our test cluster to the Ashburn edge node last night.", "2026-10-14T18:22:00Z"),
    (ID_KESTREL, "981234567890123001", "981234567890123102", "Wait, check if kestrel.ops@example.com was on the old forum DB.", "2026-11-02T09:45:00Z"),
    (ID_KESTREL, "981234567890123002", "981234567890123205", "Rotating API keys across all staging runners tonight.", "2026-12-01T21:10:00Z"),
    (ID_KESTREL_ALT, "981234567890123002", "981234567890123205", "Using backup account while main 2FA token is re-provisioned.", "2026-11-20T03:05:00Z"),
    (ID_NYX, "981234567890123003", "981234567890123301", "Published the synthetic IOC feed parser to the archive repo.", "2026-12-05T14:30:00Z"),
    (ID_NYX, "981234567890123003", "981234567890123302", "Ping @ash_sec when the Frankfurt relay finishes syncing.", "2026-12-10T11:18:00Z"),
    (ID_MIRA, "981234567890123001", "981234567890123101", "Anyone else seeing packet loss from 198.51.100.0/24?", "2026-12-06T16:40:00Z"),
    (ID_VORTEX, "981234567890123004", "981234567890123401", "Confirmed credential stuffing alert on old PixelForum dataset.", "2026-12-08T08:12:00Z"),
    (ID_SOLARIS, "981234567890123004", "981234567890123402", "Deploying Vite frontend build to staging.", "2026-11-29T19:55:00Z"),
    (ID_ASH, "981234567890123003", "981234567890123302", "Indexed 140k normalized rows in under 2 seconds via WAL mode.", "2026-12-12T20:00:00Z"),
    (ID_COBALT, "981234567890123005", "981234567890123501", "Testing ASN enrichment cache for Amsterdam egress nodes.", "2026-12-07T10:15:00Z"),
    (ID_LYRA, "981234567890123005", "981234567890123502", "Cross-referencing Snowflake timestamps with account registration logs.", "2026-12-03T13:45:00Z"),
    (ID_CLEAN, "981234567890123001", "981234567890123103", "Monitoring channel health — zero exposures detected.", "2026-12-13T09:50:00Z"),
    (ID_TALON, "981234567890123006", "981234567890123601", "Legacy gaming guild server dump needs deduplication.", "2026-11-25T23:10:00Z"),
    (ID_EMBER, "981234567890123006", "981234567890123602", "Shared exit IP flagged across two unrelated forum leaks.", "2026-12-04T19:30:00Z"),
]


# 45+ synthetic breach rows designed for multi-hop correlation (Hop 1 -> Hop 2)
BREACHES = [
    # --- Cluster 1: Kestrel (Primary ID -> shared email & IP -> Alt ID & cross-breaches) ---
    {
        "discord_id": ID_KESTREL,
        "email": "kestrel.ops@example.com",
        "username": "kestrel_dev",
        "ip_address": "192.0.2.44",
        "password_hash": "$2b$12$SynthDemoHashKestrel0000000000000000000000001",
        "source": "VoxelCraftForums_2023",
        "leaked_at": "2023-07-14",
    },
    {
        "discord_id": ID_KESTREL,
        "email": "kestrel.ops@example.com",
        "username": "kestrel_v1",
        "ip_address": "198.51.100.19",
        "password_hash": "5e884898da28047151d0e56f8dc6292773603d0d6aabbdd62a11ef721d1542d8",
        "source": "CloudPasteArchive_2024",
        "leaked_at": "2024-02-19",
    },
    {
        "discord_id": ID_KESTREL,
        "email": "j.mercer.dev@example.org",
        "username": "kestrel_ops",
        "ip_address": "192.0.2.44",
        "password_hash": None,
        "source": "DevTrackerDB_2025",
        "leaked_at": "2025-01-08",
    },
    # Hop 2 pivot via shared email kestrel.ops@example.com -> reveals ID_KESTREL_ALT
    {
        "discord_id": ID_KESTREL_ALT,
        "email": "kestrel.ops@example.com",
        "username": "kestrel_alt",
        "ip_address": "203.0.113.82",
        "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$SynthSalt01$SynthHash01",
        "source": "ModHubPortal_2024",
        "leaked_at": "2024-09-03",
    },
    # Hop 2 pivot via shared IP 198.51.100.19 -> reveals secondary shared household/VPN user (Mira)
    {
        "discord_id": ID_MIRA,
        "email": "mira.k@example.net",
        "username": "miracloud",
        "ip_address": "198.51.100.19",
        "password_hash": "$2b$10$SynthDemoHashMira0000000000000000000000000002",
        "source": "ApexHostingLeak_2024",
        "leaked_at": "2024-05-22",
    },
    {
        "discord_id": None,
        "email": "j.mercer.dev@example.org",
        "username": "jmercer99",
        "ip_address": "192.0.2.88",
        "password_hash": "d74ff0ee8da3b9806b18c877dbf29bbde50b5bd8e4dad7a3a725000feb82e8f1",
        "source": "LegacyGitMirror_2022",
        "leaked_at": "2022-11-12",
    },
    {
        "discord_id": ID_KESTREL_ALT,
        "email": "kestrel.backup@example.net",
        "username": "kestrel_bkp#1102",
        "ip_address": "203.0.113.82",
        "password_hash": None,
        "source": "BotPanelExposure_2025",
        "leaked_at": "2025-04-01",
    },

    # --- Cluster 2: Nyx & Ash (Shared research VPN & cross-linked sources) ---
    {
        "discord_id": ID_NYX,
        "email": "nyx.archive@example.org",
        "username": "nyx_sec",
        "ip_address": "198.51.100.77",
        "password_hash": "$2b$12$SynthDemoHashNyx00000000000000000000000000003",
        "source": "SecBoardDump_2023",
        "leaked_at": "2023-04-10",
    },
    {
        "discord_id": ID_NYX,
        "email": "nyx.archive@example.org",
        "username": "nyx#0009",
        "ip_address": "198.51.100.78",
        "password_hash": "8d969eef6ecad3c29a3a629280e686cf0c3f5d5a86aff3ca12020c923adc6c92",
        "source": "PixelForum_2021",
        "leaked_at": "2021-08-29",
    },
    {
        "discord_id": ID_ASH,
        "email": "ash.ir@example.com",
        "username": "ash_ir",
        "ip_address": "198.51.100.77",
        "password_hash": "$2b$12$SynthDemoHashAsh00000000000000000000000000004",
        "source": "SecBoardDump_2023",
        "leaked_at": "2023-04-10",
    },
    {
        "discord_id": ID_ASH,
        "email": "ash.sec@example.org",
        "username": "ash_sec",
        "ip_address": "192.0.2.15",
        "password_hash": None,
        "source": "CloudPasteArchive_2024",
        "leaked_at": "2024-02-19",
    },
    {
        "discord_id": None,
        "email": "nyx.archive@example.org",
        "username": "nyx_mirror",
        "ip_address": "203.0.113.14",
        "password_hash": "4813494d137e1631bba301d5acab6e7bb7aa74ce1185d456565ef51d737677b2",
        "source": "CryptoFaucetDB_2022",
        "leaked_at": "2022-03-04",
    },

    # --- Cluster 3: Mira, Vortex, Solaris ---
    {
        "discord_id": ID_MIRA,
        "email": "mira.k@example.net",
        "username": "mira_cloud",
        "ip_address": "192.0.2.110",
        "password_hash": None,
        "source": "SaaSInviteList_2025",
        "leaked_at": "2025-03-15",
    },
    {
        "discord_id": ID_VORTEX,
        "email": "vortex.sys@example.com",
        "username": "vx_core#3310",
        "ip_address": "203.0.113.45",
        "password_hash": "$2b$12$SynthDemoHashVortex0000000000000000000000005",
        "source": "PixelForum_2021",
        "leaked_at": "2021-08-29",
    },
    {
        "discord_id": ID_VORTEX,
        "email": "vortex.sys@example.com",
        "username": "vortex_net",
        "ip_address": "203.0.113.46",
        "password_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "source": "VoxelCraftForums_2023",
        "leaked_at": "2023-07-14",
    },
    {
        "discord_id": ID_SOLARIS,
        "email": "solaris.dev@example.org",
        "username": "solaris_dev",
        "ip_address": "203.0.113.45",
        "password_hash": "$2b$10$SynthDemoHashSolaris000000000000000000000006",
        "source": "DevTrackerDB_2025",
        "leaked_at": "2025-01-08",
    },
    {
        "discord_id": None,
        "email": "vortex.sys@example.com",
        "username": "vx_admin",
        "ip_address": "192.0.2.201",
        "password_hash": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
        "source": "ApexHostingLeak_2024",
        "leaked_at": "2024-05-22",
    },

    # --- Cluster 4: Cobalt, Lyra, Talon, Ember ---
    {
        "discord_id": ID_COBALT,
        "email": "cobalt.node@example.net",
        "username": "cobalt_io",
        "ip_address": "203.0.113.99",
        "password_hash": "$2b$12$SynthDemoHashCobalt0000000000000000000000007",
        "source": "BotPanelExposure_2025",
        "leaked_at": "2025-04-01",
    },
    {
        "discord_id": ID_LYRA,
        "email": "lyra.net@example.com",
        "username": "lyra#2219",
        "ip_address": "198.51.100.120",
        "password_hash": None,
        "source": "ModHubPortal_2024",
        "leaked_at": "2024-09-03",
    },
    {
        "discord_id": ID_TALON,
        "email": "talon.rt@example.org",
        "username": "talon_old#7720",
        "ip_address": "192.0.2.175",
        "password_hash": "2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae",
        "source": "VoxelCraftForums_2023",
        "leaked_at": "2023-07-14",
    },
    {
        "discord_id": ID_EMBER,
        "email": "ember.proxy@example.net",
        "username": "ember_box",
        "ip_address": "192.0.2.175",
        "password_hash": "$2b$12$SynthDemoHashEmber00000000000000000000000008",
        "source": "CryptoFaucetDB_2022",
        "leaked_at": "2022-03-04",
    },
    {
        "discord_id": ID_EMBER,
        "email": "talon.rt@example.org",
        "username": "ember_proxy",
        "ip_address": "203.0.113.99",
        "password_hash": None,
        "source": "SaaSInviteList_2025",
        "leaked_at": "2025-03-15",
    },
]

# Add additional realistic synthetic background breach records so total breaches > 40+ and total records > 80
for idx in range(1, 25):
    BREACHES.append(
        {
            "discord_id": make_snowflake(f"202{(idx % 4) + 0}-0{(idx % 9) + 1}-15T12:00:00Z", worker_id=idx % 16, increment=idx),
            "email": f"analyst{idx:02d}@example.{'com' if idx % 3 == 0 else ('org' if idx % 3 == 1 else 'net')}",
            "username": f"node_user_{idx:02d}",
            "ip_address": f"{'192.0.2' if idx % 3 == 0 else ('198.51.100' if idx % 3 == 1 else '203.0.113')}.{(idx * 7) % 240 + 10}",
            "password_hash": f"$2b$12$SynthBgHash{idx:02d}0000000000000000000000000000000" if idx % 2 == 0 else None,
            "source": [
                "VoxelCraftForums_2023",
                "CloudPasteArchive_2024",
                "ModHubPortal_2024",
                "DevTrackerDB_2025",
                "PixelForum_2021",
            ][idx % 5],
            "leaked_at": f"202{(idx % 4) + 1}-0{(idx % 9) + 1}-18",
        }
    )


def seed() -> None:
    db_path = settings.resolved_db_path
    repo = SQLiteIntelRepository(db_path)

    with repo.connect() as conn:
        for u in USERS:
            conn.execute(
                """
                INSERT INTO discord_users (discord_id, current_username, global_name, avatar_url, first_seen, last_seen)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(discord_id) DO UPDATE SET
                    current_username = excluded.current_username,
                    global_name = excluded.global_name,
                    last_seen = excluded.last_seen
                """,
                (
                    u["discord_id"],
                    u["current_username"],
                    u["global_name"],
                    u["avatar_url"],
                    u["first_seen"],
                    u["last_seen"],
                ),
            )

        existing_hist = {
            (r[0], r[1], r[2], r[3])
            for r in conn.execute("SELECT discord_id, old_username, new_username, changed_at FROM username_history").fetchall()
        }
        for row in USERNAME_HISTORY:
            if row not in existing_hist:
                conn.execute(
                    "INSERT INTO username_history (discord_id, old_username, new_username, changed_at) VALUES (?, ?, ?, ?)",
                    row,
                )

        for idx, (did, gid, cid, content, ts) in enumerate(MESSAGES, start=1):
            msg_id = make_msg_snowflake(ts, idx)
            conn.execute(
                """
                INSERT OR IGNORE INTO indexed_messages (message_id, discord_id, guild_id, channel_id, content, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (msg_id, did, gid, cid, content, ts),
            )

        conn.commit()

    inserted, dedup = repo.bulk_insert_breaches(BREACHES)
    stats = repo.get_stats()

    print(f"[seed] Database: {db_path}")
    print(f"[seed] Users: {stats.tracked_users} | Username History: {stats.username_history_count} | Messages: {stats.indexed_messages_count}")
    print(f"[seed] Breaches inserted: {inserted}, deduplicated: {dedup}, total indexed: {stats.total_breaches}")
    print(f"[seed] Primary multi-hop demo Discord ID: {ID_KESTREL} (username: kestrel_ops)")


if __name__ == "__main__":
    seed()
