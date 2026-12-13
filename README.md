<div align="center">

<!-- Optional: add a logo at docs/logo.png -->
<!-- <img src="docs/logo.png" alt="SentinelLens" width="120" /> -->

# SentinelLens

### Discord OSINT · Multi-Provider Recon · Breach Correlation

**Investigate Discord IDs, usernames, emails and IPs through a 2-stage pivot engine,<br/>an interactive correlation graph, and a sandboxed local dataset indexer.**

<br/>

[![License: MIT](https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge)](LICENSE)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.11+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React%2018-TypeScript-3178C6?style=for-the-badge&logo=react&logoColor=white)](https://react.dev/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

<br/>

[**Features**](#features) ·
[**How it works**](#how-it-works) ·
[**Quick start**](#quick-start) ·
[**Providers**](#intelligence-providers) ·
[**Safe indexing**](#isolated-dataset-indexing) ·
[**Disclaimer**](#legal--ethical-disclaimer)

</div>

---

<div align="center">
  <img src="docs/screenshot-dashboard.png" alt="SentinelLens dashboard" width="90%" />
</div>

## Overview

**SentinelLens** is a self-hosted, modular OSINT and breach-intelligence workbench.

It works **out of the box with free, keyless public APIs**, and supports a **Bring Your Own Data / Keys (BYOD / BYOK)** model for local breach datasets and optional commercial providers.

Findings are chained automatically across providers and visualized as an interactive **click-to-pivot** graph:

```text
Discord ID  ──▶  Username  ──▶  Email  ──▶  Breaches & IPs
```

---

## Features

| Feature | Description |
| :-- | :-- |
| **Omnibox auto-detection** | Paste a Discord ID, username, email or IP. The query is detected, routed and normalized automatically. |
| **2-stage pivot engine** | Stage 1 resolves the primary identity. Stage 2 chains discovered handles, emails and IPs into more providers. |
| **Interactive correlation graph** | Built with React Flow. Click any node (Email, Username, IP, Discord ID) to launch a new investigation. |
| **Zero-key mode** | Runs immediately on free public sources: Shodan InternetDB, Gravatar, public breach lookups and more. |
| **Hardened text-only ingestion** | Strict UTF-8 streaming parser that rejects binaries, NUL bytes and disguised archives (`MZ`, `ELF`, `ZIP`, `PDF`). |
| **Network-isolated indexer** | Datasets are imported by a non-root Docker container with no network access and all capabilities dropped. |
| **Exportable reports** | Export investigations as structured JSON or print-ready reports. |
| **Minimal dark UI** | Clean two-tone interface designed for long investigation sessions. |

---

## Screenshots

<div align="center">
  <img src="docs/screenshot-investigation.png" alt="SentinelLens investigation view with snowflake decoder, handle timeline and pivot chain" width="90%" />
  <br/>
  <sub>Investigation view: Snowflake decoder, handle timeline, linked accounts, 2-stage pivot chain and exposure score.</sub>
</div>

---

## How it works

```mermaid
flowchart LR
    Q([Omnibox query]) --> D{Detect type}
    D -->|Discord ID| S1[Stage 1<br/>Primary resolvers]
    D -->|Username| S1
    D -->|Email| S1
    D -->|IP| S1
    S1 -->|handles, emails, IPs| S2[Stage 2<br/>Pivot providers]
    S2 --> G[Graph builder]
    L[(Local SQLite<br/>2-hop index)] <--> S2
    G --> UI([Interactive graph<br/>+ JSON export])
    UI -. click a node to pivot .-> Q
```

---

## Architecture

```mermaid
flowchart TB
    subgraph FE["Frontend · React + TypeScript"]
        UI1["Omnibox · Timeline · Breaches · IP · React Flow"]
    end

    subgraph BE["Backend · FastAPI + async provider registry"]
        R1["Stage 1 Resolver"] --> R2["2-Stage Pivot Engine"] --> R3["Graph Builder"]
    end

    subgraph T1["Tier 1 · Free / keyless"]
        P1["Snowflake Decoder<br/>IP + Shodan InternetDB<br/>Username Scanner<br/>ProxyNova COMB<br/>XposedOrNot · Gravatar<br/>Hudson Rock Free · LeakCheck Public"]
    end

    subgraph T2["Tier 2 · Optional .env keys"]
        P2["Discord REST v10<br/>Have I Been Pwned v3<br/>LeakCheck v2 · Snusbase<br/>Hudson Rock v3"]
    end

    DB[("Local SQLite<br/>WAL mode + indexes")]
    IDX["Isolated offline indexer"]

    FE <-->|REST / JSON| BE
    BE --> T1
    BE -.-> T2
    BE <--> DB
    IDX --> DB
```

---

## Quick start

### Option 1 · Docker Compose (recommended)

```bash
# 1. Clone
git clone https://github.com/0xxl-l/SentinelLens.git
cd SentinelLens

# 2. (Optional) configure API keys. Tier 1 works without any.
cp .env.example .env

# 3. Build and run
docker compose up --build
```

| Service | URL |
| :-- | :-- |
| Web UI | http://127.0.0.1:5173 |
| API docs (Swagger) | http://127.0.0.1:8000/docs |

<details>
<summary><b>Option 2 · Local development</b></summary>

<br/>

**Backend**

```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

**Seed demo data** (optional): synthetic records to try local 2-hop correlation right away.

```bash
python tools/seed_demo_data.py
```

</details>

---

## Intelligence providers

### Tier 1 · Active out of the box (free, no API key)

| Provider | Input | What it gives you |
| :-- | :-: | :-- |
| **Discord Snowflake Decoder** | `Discord ID` | Exact UTC creation date, account age, worker and process IDs via pure bitwise extraction |
| **Live IP + Shodan InternetDB** | `IP` | GeoIP, ISP/ASN, proxy/VPN/hosting flags, open ports, hostnames, CVEs |
| **Username OSINT Scanner** | `Username` | Concurrent live profile checks across 18 public platforms |
| **ProxyNova COMB** | `Email` `Username` | Search across 3.2B+ COMB records and pivot on discovered emails |
| **XposedOrNot** | `Email` | Free public breach lookup for searched and pivoted emails |
| **LeakCheck (Public)** | `Email` `Username` | Public breach sources, dates and exposed field types |
| **Hudson Rock Cavalier (Free)** | `Email` `Username` | Infostealer exposure lookup through the public OSINT v2 endpoint |
| **Gravatar** | `Email` | Public avatar and linked profile discovery |
| **Local SQLite 2-hop index** | `All` | Fast correlation across imported datasets and handle history |

### Tier 2 · Optional upgrades via `.env`

Add a key and the matching provider activates automatically.

| Variable | Provider | Unlocks |
| :-- | :-- | :-- |
| `DISCORD_BOT_TOKEN` | Discord REST API v10 | Live avatar, banner, global name and badges for any numeric Discord ID |
| `HIBP_API_KEY` | Have I Been Pwned v3 | Verified breach history for email addresses |
| `LEAKCHECK_API_KEY` | LeakCheck v2 | Full breach records and linked fields |
| `SNUSBASE_API_KEY` | Snusbase | Multi-field breach and IP correlation |
| `HUDSONROCK_API_KEY` | Hudson Rock v3 | Commercial infostealer intelligence |

---

## Isolated dataset indexing

Import your own `.csv`, `.json`, `.jsonl` or `.txt` datasets into the local SQLite store using the **non-root, network-isolated** indexer container:

```yaml
network_mode: "none"
cap_drop: [ALL]
```

```bash
# Put your UTF-8 text dataset in ./datasets/
docker compose --profile indexer run --rm indexer \
  --file /app/datasets/sample.csv \
  --source "CustomDataset"
```

> [!NOTE]
> The parser streams input as strict UTF-8 text and rejects binaries, executables, NUL bytes and files disguised as `MZ`, `ELF`, `ZIP` or `PDF`.

---

## Legal & ethical disclaimer

> [!WARNING]
> SentinelLens is built strictly for **education, authorized security research and defensive OSINT**.
> You are solely responsible for complying with applicable laws and each platform's Terms of Service.
> The author assumes no liability for misuse of this software.

---

## Contributing

Issues and pull requests are welcome. For larger changes, please open an issue first to discuss what you would like to change.

## License

Released under the [MIT License](LICENSE).

<div align="center">

<br/>

Created and maintained by **[0xxl-l](https://github.com/0xxl-l)**

If this project helps you, consider giving it a star.

</div>