"""Núcleo da ingestão incremental."""
from __future__ import annotations
import asyncio
import json
from datetime import datetime
from pathlib import Path

import aiosqlite
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

STATE_DB = Path(__file__).resolve().parent.parent / "state" / "ingestion.db"
STATE_DB.parent.mkdir(exist_ok=True)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"; DATA_DIR.mkdir(exist_ok=True)


async def init_db() -> None:
    async with aiosqlite.connect(STATE_DB) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS watermarks (
            source TEXT PRIMARY KEY,
            last_watermark TEXT,
            last_run_at TEXT,
            rows_ingested INTEGER DEFAULT 0
        );
        """)
        await db.commit()


async def get_watermark(source: str) -> str | None:
    async with aiosqlite.connect(STATE_DB) as db:
        async with db.execute("SELECT last_watermark FROM watermarks WHERE source = ?", (source,)) as c:
            row = await c.fetchone()
            return row[0] if row else None


async def set_watermark(source: str, watermark: str, rows: int) -> None:
    async with aiosqlite.connect(STATE_DB) as db:
        await db.execute("""
            INSERT INTO watermarks(source, last_watermark, last_run_at, rows_ingested)
            VALUES(?, ?, ?, ?)
            ON CONFLICT(source) DO UPDATE SET
              last_watermark=excluded.last_watermark,
              last_run_at=excluded.last_run_at,
              rows_ingested=watermarks.rows_ingested + excluded.rows_ingested
        """, (source, watermark, datetime.utcnow().isoformat(), rows))
        await db.commit()


@retry(stop=stop_after_attempt(5), wait=wait_exponential(min=1, max=30))
async def fetch_page(client: httpx.AsyncClient, url: str, params: dict) -> dict:
    r = await client.get(url, params=params, timeout=30)
    if r.status_code == 429:
        retry_after = int(r.headers.get("Retry-After", "5"))
        await asyncio.sleep(retry_after)
        r.raise_for_status()
    r.raise_for_status()
    return r.json()


async def ingest(source: str, url: str, max_pages: int = 100) -> int:
    await init_db()
    since = await get_watermark(source)
    all_rows: list[dict] = []
    watermark_new = since

    async with httpx.AsyncClient() as client:
        page = 1
        while page <= max_pages:
            payload = await fetch_page(client, url, {"since": since, "page": page})
            rows = payload.get("data", [])
            all_rows.extend(rows)
            for r in rows:
                if not watermark_new or r.get("updated_at", "") > watermark_new:
                    watermark_new = r["updated_at"]
            if not payload.get("next_page"):
                break
            page = payload["next_page"]

    if all_rows:
        out = DATA_DIR / f"{source}_{datetime.utcnow():%Y%m%dT%H%M%S}.json"
        out.write_text(json.dumps(all_rows, indent=2, ensure_ascii=False))
        await set_watermark(source, watermark_new, len(all_rows))
    return len(all_rows)
