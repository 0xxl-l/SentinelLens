#!/usr/bin/env python3
"""
High-speed streaming breach dataset indexer with strict text-only validation.
Usage:
    python tools/bulk_indexer.py --file dump.csv --source "ExampleLeak"
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.config import settings
from backend.app.db import SQLiteIntelRepository
from backend.app.ingestor import SafeIngestError, stream_parse_binary

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover
    tqdm = None


def count_lines_fast(path: Path) -> int:
    total = 0
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            total += chunk.count(b"\n")
    return total


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safely validate, stream, and index UTF-8 .csv/.json/.jsonl/.txt datasets into SQLite."
    )
    parser.add_argument("--file", required=True, help="Path to UTF-8 .csv, .json, .jsonl, or .txt file")
    parser.add_argument("--source", required=True, help="Breach/dataset source label")
    parser.add_argument("--db", default=None, help="Optional override path to SQLite DB")
    parser.add_argument("--batch-size", type=int, default=2000, help="Rows per SQLite transaction")
    parser.add_argument("--max-mb", type=int, default=250, help="Maximum allowed input file size in MB")
    parser.add_argument("--max-rows", type=int, default=1000000, help="Maximum allowed rows per run")
    args = parser.parse_args()

    file_path = Path(args.file)
    if not file_path.exists() or not file_path.is_file():
        print(f"[error] File not found: {file_path}", file=sys.stderr)
        return 1

    db_path = Path(args.db) if args.db else settings.resolved_db_path
    repo = SQLiteIntelRepository(db_path)

    total_lines = count_lines_fast(file_path)
    t0 = time.perf_counter()
    processed = 0
    inserted = 0
    deduplicated = 0
    batch: list[dict] = []

    pbar = (
        tqdm(total=max(total_lines, 1), unit="rows", desc=f"Indexing {file_path.name}")
        if tqdm is not None
        else None
    )

    try:
        with file_path.open("rb") as stream:
            for record in stream_parse_binary(
                stream,
                filename=file_path.name,
                default_source=args.source,
                max_bytes=args.max_mb * 1024 * 1024,
                max_line_bytes=settings.max_ingest_line_bytes,
                max_rows=args.max_rows,
            ):
                processed += 1
                batch.append(record)
                if pbar is not None:
                    pbar.update(1)

                if len(batch) >= args.batch_size:
                    ins, dedup = repo.bulk_insert_breaches(batch)
                    inserted += ins
                    deduplicated += dedup
                    batch.clear()

            if batch:
                ins, dedup = repo.bulk_insert_breaches(batch)
                inserted += ins
                deduplicated += dedup
    except SafeIngestError as exc:
        if pbar is not None:
            pbar.close()
        print(f"[rejected] Security/validation failure: {exc}", file=sys.stderr)
        return 2

    if pbar is not None:
        pbar.close()

    elapsed = time.perf_counter() - t0
    rate = processed / elapsed if elapsed > 0 else processed
    print(
        f"[done] source={args.source!r} processed={processed} inserted={inserted} "
        f"deduplicated={deduplicated} elapsed={elapsed:.2f}s ({rate:.0f} rows/s) db={db_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
