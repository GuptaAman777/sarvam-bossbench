from __future__ import annotations

import hashlib
import json
import time
from typing import Any

import httpx

from backend.adapters.base import build_sanitized_curl, parse_json_safe, sanitize_headers
from backend.adapters.mock_provider import mock_stt
from backend.config import Settings
from backend.core.cache import CacheAndLedger, CacheEntry, compute_cache_key


class SarvamSTTAdapter:
    def __init__(self, settings: Settings, cache: CacheAndLedger) -> None:
        self.settings = settings
        self.cache = cache

    def build_repro_curl(
        self,
        *,
        audio_path: str,
        mode: str = "codemix",
        language_code: str | None = None,
        keyterms: list[str] | None = None,
    ) -> str:
        url = f"{self.settings.sarvam_base_url.rstrip('/')}/speech-to-text"
        fields: dict[str, str] = {
            "model": self.settings.sarvam_stt_model,
            "mode": mode,
        }
        if language_code:
            fields["language_code"] = language_code
        if keyterms:
            fields["keyterms"] = json.dumps(keyterms[:50], ensure_ascii=False)
        return build_sanitized_curl(
            method="POST",
            url=url,
            form_fields=fields,
            file_field=("file", audio_path),
            max_time_sec=60,
        )

    async def transcribe(
        self,
        *,
        audio_bytes: bytes,
        audio_filename: str = "audio.wav",
        original_text_hint: str = "",
        tts_model_hint: str = "",
        mode: str = "codemix",
        language_code: str | None = None,
        keyterms: list[str] | None = None,
        timestamp_granularity: str | None = None,
        force_refresh: bool = False,
    ) -> CacheEntry:
        endpoint = "/speech-to-text"
        model = self.settings.sarvam_stt_model
        audio_hash = hashlib.sha256(audio_bytes).hexdigest()
        is_mock = self.settings.dry_run

        cache_payload: dict[str, Any] = {
            "audio_sha256": audio_hash,
            "model": model,
            "mode": mode,
            "language_code": language_code,
            "keyterms": keyterms[:50] if keyterms else None,
            "timestamp_granularity": timestamp_granularity,
        }
        cache_key = compute_cache_key(endpoint, model, cache_payload, is_mock=is_mock)

        if not force_refresh:
            hit = await self.cache.lookup(cache_key)
            if hit is not None:
                return hit

        if is_mock:
            res = mock_stt(
                model=model,
                original_text=original_text_hint,
                tts_model=tts_model_hint,
                mode=mode,
                language_code=language_code,
            )
            return await self.cache.store(
                cache_key=cache_key,
                product="stt",
                model=model,
                endpoint=endpoint,
                request_json=cache_payload,
                response_status=res["status_code"],
                response_headers=res["headers"],
                response_meta=res["meta"],
                audio_bytes=None,
                ttfa_ms=res["ttfa_ms"],
                total_latency_ms=res["total_latency_ms"],
                is_mock=True,
            )

        await self.cache.assert_budget_available()

        url = f"{self.settings.sarvam_base_url.rstrip('/')}{endpoint}"
        headers = {"api-subscription-key": self.settings.sarvam_api_key}
        data: dict[str, str] = {
            "model": model,
            "mode": mode,
        }
        if language_code:
            data["language_code"] = language_code
        if keyterms:
            data["keyterms"] = json.dumps(keyterms[:50], ensure_ascii=False)
        if timestamp_granularity in {"word", "segment"}:
            data["timestamp_granularity"] = timestamp_granularity

        files = {"file": (audio_filename, audio_bytes, "audio/wav")}
        t0 = time.perf_counter()
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, headers=headers, data=data, files=files)
        total_ms = (time.perf_counter() - t0) * 1000.0
        meta = parse_json_safe(resp.content)

        return await self.cache.store(
            cache_key=cache_key,
            product="stt",
            model=model,
            endpoint=endpoint,
            request_json=cache_payload,
            response_status=resp.status_code,
            response_headers=sanitize_headers(dict(resp.headers)),
            response_meta=meta,
            audio_bytes=None,
            ttfa_ms=round(total_ms, 1),
            total_latency_ms=round(total_ms, 1),
            is_mock=False,
        )
