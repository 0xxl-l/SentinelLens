from __future__ import annotations

import codecs
import csv
import json
import re
from pathlib import Path
from typing import Any, BinaryIO, Iterator, Optional


ALLOWED_EXTENSIONS = {".csv", ".json", ".jsonl", ".txt"}

BINARY_MAGIC_PREFIXES: tuple[bytes, ...] = (
    b"MZ",
    b"\x7fELF",
    b"PK\x03\x04",
    b"PK\x05\x06",
    b"\x1f\x8b",
    b"%PDF-",
    b"\x89PNG",
    b"Rar!",
    b"7z\xbc\xaf",
    b"BZh",
    b"\xfd7zXZ",
    b"\xca\xfe\xba\xbe",
)

DISALLOWED_MIME_PREFIXES = (
    "application/x-msdownload",
    "application/x-executable",
    "application/x-dosexec",
    "application/zip",
    "application/x-zip",
    "application/x-rar",
    "application/x-7z",
    "application/gzip",
    "application/x-tar",
    "application/pdf",
    "image/",
    "video/",
    "audio/",
)

COLUMN_ALIASES: dict[str, list[str]] = {
    "discord_id": ["discord_id", "discordid", "userid", "user_id", "uid", "snowflake", "id"],
    "email": ["email", "e-mail", "mail", "email_address", "user_email"],
    "username": ["username", "user", "handle", "name", "nick", "discord_username", "login"],
    "ip_address": ["ip_address", "ip", "ipaddr", "last_ip", "reg_ip", "remote_addr"],
    "password_hash": ["password_hash", "hash", "password", "pass_hash", "pwd_hash", "pass"],
    "source": ["source", "breach", "breach_name", "leak", "origin", "dataset"],
    "leaked_at": ["leaked_at", "date", "leak_date", "breach_date", "timestamp", "created_at"],
}

EMAIL_EXTRACT_RE = re.compile(r"[^@\s:;,]+\@[^@\s:;,]+\.[^@\s:;,]+")
IP_EXTRACT_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
SNOWFLAKE_EXTRACT_RE = re.compile(r"\b\d{17,20}\b")


class SafeIngestError(ValueError):
    """Raised when an uploaded or local dataset violates text-only / size / line guardrails."""


def validate_filename_and_mime(filename: str, content_type: Optional[str] = None) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise SafeIngestError(
            f"Unsupported file extension '{ext or 'none'}'. Only UTF-8 .csv, .json, .jsonl, and .txt files are permitted."
        )
    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        if any(ct.startswith(prefix) for prefix in DISALLOWED_MIME_PREFIXES):
            raise SafeIngestError(f"Disallowed MIME type '{ct}'. Binary or archive uploads are rejected.")
    return ext


def validate_text_chunk(chunk: bytes, is_first_chunk: bool = False) -> None:
    if is_first_chunk:
        for magic in BINARY_MAGIC_PREFIXES:
            if chunk.startswith(magic):
                raise SafeIngestError("Binary or archive file signature detected. Only plain UTF-8 text datasets are allowed.")
    if b"\x00" in chunk:
        raise SafeIngestError("NUL bytes detected in stream; binary files are rejected.")


def iter_safe_utf8_lines(
    binary_stream: BinaryIO,
    *,
    filename: str,
    content_type: Optional[str] = None,
    max_bytes: int = 50 * 1024 * 1024,
    max_line_bytes: int = 65536,
) -> Iterator[str]:
    """
    Strictly validate and stream UTF-8 lines from a binary file handle without loading
    unbounded payloads into memory. Rejects binaries, NUL bytes, invalid UTF-8, and oversized lines/files.
    """
    validate_filename_and_mime(filename, content_type)

    decoder = codecs.getincrementaldecoder("utf-8")("strict")
    total_bytes = 0
    pending = bytearray()
    first_chunk = True

    while True:
        chunk = binary_stream.read(65536)
        if not chunk:
            break

        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            raise SafeIngestError(
                f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
            )

        validate_text_chunk(chunk, is_first_chunk=first_chunk)
        first_chunk = False

        pending.extend(chunk)
        while True:
            nl_idx = pending.find(b"\n")
            if nl_idx == -1:
                if len(pending) > max_line_bytes:
                    raise SafeIngestError(
                        f"Line exceeds maximum length of {max_line_bytes} bytes."
                    )
                break

            line_bytes = bytes(pending[: nl_idx + 1])
            del pending[: nl_idx + 1]
            if len(line_bytes) > max_line_bytes:
                raise SafeIngestError(
                    f"Line exceeds maximum length of {max_line_bytes} bytes."
                )

            try:
                text_line = decoder.decode(line_bytes, final=False)
            except UnicodeDecodeError as exc:
                raise SafeIngestError("Invalid UTF-8 byte sequence detected; file rejected.") from exc

            if text_line.startswith("\ufeff"):
                text_line = text_line.lstrip("\ufeff")
            yield text_line

    if total_bytes == 0:
        raise SafeIngestError("Dataset file is empty.")

    if pending:
        if len(pending) > max_line_bytes:
            raise SafeIngestError(f"Final line exceeds maximum length of {max_line_bytes} bytes.")
        try:
            tail = decoder.decode(bytes(pending), final=True)
        except UnicodeDecodeError as exc:
            raise SafeIngestError("Invalid UTF-8 byte sequence detected; file rejected.") from exc
        if tail.startswith("\ufeff"):
            tail = tail.lstrip("\ufeff")
        if tail:
            yield tail
    else:
        try:
            rem = decoder.decode(b"", final=True)
            if rem:
                yield rem
        except UnicodeDecodeError as exc:
            raise SafeIngestError("Invalid UTF-8 byte sequence detected; file rejected.") from exc


def normalize_record(raw: dict[str, Any], default_source: str) -> Optional[dict[str, Any]]:
    """Normalize arbitrary column names into canonical breach record fields."""
    lowered = {str(k).strip().lower(): v for k, v in raw.items() if k is not None}
    out: dict[str, Any] = {}

    for canonical, aliases in COLUMN_ALIASES.items():
        val = None
        for alias in aliases:
            if alias in lowered and lowered[alias] not in (None, ""):
                val = str(lowered[alias]).strip()
                break
        out[canonical] = val

    if not out.get("source"):
        out["source"] = default_source

    if not any([out.get("discord_id"), out.get("email"), out.get("username"), out.get("ip_address")]):
        return None
    return out


def iter_csv_lines(lines: Iterator[str], default_source: str) -> Iterator[dict[str, Any]]:
    reader = csv.DictReader(lines)
    for row in reader:
        norm = normalize_record(row, default_source)
        if norm:
            yield norm


def iter_jsonl_lines(lines: Iterator[str], default_source: str) -> Iterator[dict[str, Any]]:
    for line in lines:
        s = line.strip()
        if not s:
            continue
        try:
            item = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            norm = normalize_record(item, default_source)
            if norm:
                yield norm


def iter_json_lines(lines: Iterator[str], default_source: str) -> Iterator[dict[str, Any]]:
    # Stream-collected up to max_bytes enforced by iter_safe_utf8_lines
    buf = "".join(lines).strip()
    if not buf:
        return

    if buf.startswith("[") or buf.startswith("{"):
        try:
            parsed = json.loads(buf)
            items = parsed if isinstance(parsed, list) else parsed.get("records", [parsed])
            for item in items:
                if isinstance(item, dict):
                    norm = normalize_record(item, default_source)
                    if norm:
                        yield norm
            return
        except json.JSONDecodeError:
            pass

    yield from iter_jsonl_lines(iter(buf.splitlines()), default_source)


def iter_txt_lines(lines: Iterator[str], default_source: str) -> Iterator[dict[str, Any]]:
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("{"):
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    norm = normalize_record(obj, default_source)
                    if norm:
                        yield norm
                    continue
            except json.JSONDecodeError:
                pass

        tokens = [t.strip() for t in re.split(r"[:|;\t,]+", line) if t.strip()]
        record: dict[str, Any] = {"source": default_source}
        for tok in tokens:
            if EMAIL_EXTRACT_RE.fullmatch(tok) and "email" not in record:
                record["email"] = tok
            elif IP_EXTRACT_RE.fullmatch(tok) and "ip_address" not in record:
                record["ip_address"] = tok
            elif SNOWFLAKE_EXTRACT_RE.fullmatch(tok) and "discord_id" not in record:
                record["discord_id"] = tok
            elif "username" not in record and not EMAIL_EXTRACT_RE.search(tok) and len(tok) <= 40:
                record["username"] = tok
            elif "password_hash" not in record:
                record["password_hash"] = tok

        if any(k in record for k in ("discord_id", "email", "username", "ip_address")):
            yield record


def stream_parse_binary(
    binary_stream: BinaryIO,
    *,
    filename: str,
    default_source: str,
    content_type: Optional[str] = None,
    max_bytes: int = 50 * 1024 * 1024,
    max_line_bytes: int = 65536,
    max_rows: int = 250000,
) -> Iterator[dict[str, Any]]:
    """
    Validate binary stream as strict UTF-8 text and stream normalized breach records
    with enforced file-size, line-length, and row-count limits.
    """
    ext = validate_filename_and_mime(filename, content_type)
    lines = iter_safe_utf8_lines(
        binary_stream,
        filename=filename,
        content_type=content_type,
        max_bytes=max_bytes,
        max_line_bytes=max_line_bytes,
    )

    if ext == ".csv":
        rec_iter = iter_csv_lines(lines, default_source)
    elif ext == ".jsonl":
        rec_iter = iter_jsonl_lines(lines, default_source)
    elif ext == ".json":
        rec_iter = iter_json_lines(lines, default_source)
    else:
        rec_iter = iter_txt_lines(lines, default_source)

    count = 0
    for rec in rec_iter:
        count += 1
        if count > max_rows:
            raise SafeIngestError(f"Dataset exceeds maximum row limit of {max_rows:,} records.")
        yield rec
