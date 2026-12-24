from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.db.database import open_db


class BudgetExceededError(RuntimeError):
    """Raised when live API calls would exceed MAX_LIVE_API_CALLS."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_cache_key(
    endpoint: str,
    model: str,
    payload: dict[str, Any],
    *,
    is_mock: bool = False,
) -> str:
    """Deterministic SHA-256 hash isolating mock and live namespaces."""
    canonical = json.dumps(
        {
            "endpoint": endpoint,
            "model": model,
            "is_mock": is_mock,
            "payload": payload,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class CacheEntry:
    cache_key: str
    product: str
    model: str
    endpoint: str
    request_json: dict[str, Any]
    response_status: int
    response_headers: dict[str, Any]
    response_meta: dict[str, Any]
    audio_path: str | None
    ttfa_ms: float
    total_latency_ms: float
    is_mock: bool
    created_at: str
    cached: bool = True
    credits_delta: int = 0


class CacheAndLedger:
    def __init__(self, db_path: Path, audio_dir: Path, max_live_api_calls: int) -> None:
        self.db_path = db_path
        self.audio_dir = audio_dir
        self.max_live_api_calls = max_live_api_calls
        self.audio_dir.mkdir(parents=True, exist_ok=True)

    def save_audio(self, cache_key: str, audio_bytes: bytes, ext: str = "wav") -> str:
        clean_ext = ext.lstrip(".").lower() or "wav"
        filename = f"{cache_key}.{clean_ext}"
        dest = self.audio_dir / filename
        dest.write_bytes(audio_bytes)
        return str(dest)

    async def lookup(self, cache_key: str, *, record_hit: bool = True) -> CacheEntry | None:
        conn = await open_db(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT * FROM api_cache WHERE cache_key = ?",
                (cache_key,),
            )
            row = await cur.fetchone()
            if not row:
                return None

            entry = CacheEntry(
                cache_key=row["cache_key"],
                product=row["product"],
                model=row["model"],
                endpoint=row["endpoint"],
                request_json=json.loads(row["request_json"]),
                response_status=int(row["response_status"]),
                response_headers=json.loads(row["response_headers_json"]),
                response_meta=json.loads(row["response_meta_json"]),
                audio_path=row["audio_path"],
                ttfa_ms=float(row["ttfa_ms"]),
                total_latency_ms=float(row["total_latency_ms"]),
                is_mock=bool(row["is_mock"]),
                created_at=row["created_at"],
                cached=True,
                credits_delta=0,
            )

            if record_hit:
                await conn.execute(
                    """
                    INSERT INTO credit_ledger (cache_key, product, model, event_type, credits_delta, created_at)
                    VALUES (?, ?, ?, 'cache_hit', 0, ?)
                    """,
                    (entry.cache_key, entry.product, entry.model, utc_now_iso()),
                )
                await conn.commit()
            return entry
        finally:
            await conn.close()

    async def get_live_calls_used(self) -> int:
        conn = await open_db(self.db_path)
        try:
            cur = await conn.execute(
                "SELECT COUNT(*) AS cnt FROM credit_ledger WHERE event_type = 'live_call'"
            )
            row = await cur.fetchone()
            return int(row["cnt"]) if row else 0
        finally:
            await conn.close()

    async def assert_budget_available(self) -> int:
        used = await self.get_live_calls_used()
        if used >= self.max_live_api_calls:
            raise BudgetExceededError(
                f"Live API budget exceeded: {used}/{self.max_live_api_calls} calls used. "
                "Raise MAX_LIVE_API_CALLS in .env or switch DRY_RUN=true."
            )
        return used

    async def store(
        self,
        *,
        cache_key: str,
        product: str,
        model: str,
        endpoint: str,
        request_json: dict[str, Any],
        response_status: int,
        response_headers: dict[str, Any],
        response_meta: dict[str, Any],
        audio_bytes: bytes | None = None,
        audio_ext: str = "wav",
        ttfa_ms: float = 0.0,
        total_latency_ms: float = 0.0,
        is_mock: bool = False,
        persist_cache: bool = True,
    ) -> CacheEntry:
        now = utc_now_iso()
        audio_path: str | None = None
        if audio_bytes is not None:
            audio_path = self.save_audio(cache_key, audio_bytes, ext=audio_ext)

        event_type = "mock_call" if is_mock else "live_call"
        credits_delta = 0 if is_mock else 1

        # Sanitize sensitive headers before storing
        safe_headers = {
            k: v
            for k, v in response_headers.items()
            if k.lower() not in {"api-subscription-key", "authorization", "x-api-key"}
        }

        conn = await open_db(self.db_path)
        try:
            if persist_cache:
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO api_cache (
                        cache_key, product, model, endpoint, request_json,
                        response_status, response_headers_json, response_meta_json,
                        audio_path, ttfa_ms, total_latency_ms, is_mock, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cache_key,
                        product,
                        model,
                        endpoint,
                        json.dumps(request_json, ensure_ascii=False),
                        response_status,
                        json.dumps(safe_headers, ensure_ascii=False),
                        json.dumps(response_meta, ensure_ascii=False),
                        audio_path,
                        ttfa_ms,
                        total_latency_ms,
                        1 if is_mock else 0,
                        now,
                    ),
                )
            await conn.execute(
                """
                INSERT INTO credit_ledger (cache_key, product, model, event_type, credits_delta, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (cache_key, product, model, event_type, credits_delta, now),
            )
            await conn.commit()
        finally:
            await conn.close()

        return CacheEntry(
            cache_key=cache_key,
            product=product,
            model=model,
            endpoint=endpoint,
            request_json=request_json,
            response_status=response_status,
            response_headers=safe_headers,
            response_meta=response_meta,
            audio_path=audio_path,
            ttfa_ms=ttfa_ms,
            total_latency_ms=total_latency_ms,
            is_mock=is_mock,
            created_at=now,
            cached=False,
            credits_delta=credits_delta,
        )

    async def get_stats(self) -> dict[str, int]:
        conn = await open_db(self.db_path)
        try:
            cur = await conn.execute(
                """
                SELECT
                    SUM(CASE WHEN event_type = 'live_call' THEN 1 ELSE 0 END) AS live_calls,
                    SUM(CASE WHEN event_type = 'cache_hit' THEN 1 ELSE 0 END) AS cache_hits,
                    SUM(CASE WHEN event_type = 'mock_call' THEN 1 ELSE 0 END) AS mock_calls
                FROM credit_ledger
                """
            )
            ledger = await cur.fetchone()
            cur2 = await conn.execute("SELECT COUNT(*) AS cnt FROM api_cache")
            cached_entries = (await cur2.fetchone())["cnt"]
            return {
                "live_calls_used": int(ledger["live_calls"] or 0),
                "cache_hits": int(ledger["cache_hits"] or 0),
                "mock_calls": int(ledger["mock_calls"] or 0),
                "cached_entries": int(cached_entries or 0),
            }
        finally:
            await conn.close()
