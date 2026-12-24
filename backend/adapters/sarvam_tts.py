from __future__ import annotations

import base64
import json
import time
from typing import Any

import httpx

from backend.adapters.base import build_sanitized_curl, parse_json_safe, sanitize_headers
from backend.adapters.mock_provider import mock_tts
from backend.config import Settings
from backend.core.cache import CacheAndLedger, CacheEntry, compute_cache_key


class SarvamTTSAdapter:
    def __init__(self, settings: Settings, cache: CacheAndLedger) -> None:
        self.settings = settings
        self.cache = cache

    def build_payload(
        self,
        *,
        text: str,
        model: str,
        language_code: str = "hi-IN",
        speaker: str | None = None,
        extra_params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        params = dict(extra_params or {})
        resolved_speaker = speaker or params.pop("speaker", None) or self.settings.default_speaker_for_model(model)
        # Ensure we don't leak internal wrapper keys into Sarvam API body
        params.pop("use_stream", None)

        payload: dict[str, Any] = {
            "text": text,
            "language_code": params.pop("language_code", language_code),
            "model": model,
            "speaker": resolved_speaker,
            "output_audio_codec": params.pop("output_audio_codec", "wav") or "wav",
            "speech_sample_rate": int(params.pop("speech_sample_rate", 22050) or 22050),
        }

        allowed_optional = ("pace", "pitch", "loudness", "dict_id", "temperature", "enable_preprocessing")
        for key in allowed_optional:
            if key in params and params[key] is not None:
                # Per docs/SCHEMA_NOTES.md, temperature & enable_preprocessing have no effect on bulbul:v4-pro
                if model == "bulbul:v4-pro" and key in {"temperature", "enable_preprocessing"}:
                    continue
                payload[key] = params[key]
        return payload

    def build_repro_curl(self, payload: dict[str, Any], *, use_stream: bool = False) -> str:
        endpoint = "/text-to-speech/stream" if use_stream else "/text-to-speech"
        url = f"{self.settings.sarvam_base_url.rstrip('/')}{endpoint}"
        timeout = 90 if payload.get("model") == "bulbul:v4-pro" else int(self.settings.default_timeout_sec)
        curl = build_sanitized_curl(method="POST", url=url, json_payload=payload, max_time_sec=timeout)
        if use_stream:
            return f"{curl} \\\n  --output output.{payload.get('output_audio_codec', 'wav')}"
        return curl

    async def synthesize(
        self,
        *,
        text: str,
        model: str,
        language_code: str = "hi-IN",
        speaker: str | None = None,
        extra_params: dict[str, Any] | None = None,
        use_stream: bool = False,
        force_refresh: bool = False,
        persist_cache: bool = True,
    ) -> CacheEntry:
        endpoint = "/text-to-speech/stream" if use_stream else "/text-to-speech"
        payload = self.build_payload(
            text=text,
            model=model,
            language_code=language_code,
            speaker=speaker,
            extra_params=extra_params,
        )
        is_mock = self.settings.dry_run
        cache_key = compute_cache_key(endpoint, model, payload, is_mock=is_mock)

        if not force_refresh and persist_cache:
            hit = await self.cache.lookup(cache_key)
            if hit is not None:
                return hit

        if is_mock:
            res = mock_tts(model=model, payload=payload, use_stream=use_stream)
            return await self.cache.store(
                cache_key=cache_key,
                product="tts",
                model=model,
                endpoint=endpoint,
                request_json=payload,
                response_status=res["status_code"],
                response_headers=res["headers"],
                response_meta=res["meta"],
                audio_bytes=res["audio_bytes"],
                audio_ext=res["audio_ext"],
                ttfa_ms=res["ttfa_ms"],
                total_latency_ms=res["total_latency_ms"],
                is_mock=True,
                persist_cache=persist_cache,
            )

        # Live path: enforce budget guardrail BEFORE sending HTTP request
        await self.cache.assert_budget_available()

        url = f"{self.settings.sarvam_base_url.rstrip('/')}{endpoint}"
        timeout_sec = max(self.settings.default_timeout_sec, 90.0) if model == "bulbul:v4-pro" else self.settings.default_timeout_sec
        headers = {
            "api-subscription-key": self.settings.sarvam_api_key,
            "Content-Type": "application/json",
        }
        codec = str(payload.get("output_audio_codec") or "wav")

        t0 = time.perf_counter()
        ttfa_ms = 0.0
        total_ms = 0.0
        audio_bytes: bytes | None = None
        meta: dict[str, Any] = {}
        resp_headers: dict[str, str] = {}
        status_code = 0

        async with httpx.AsyncClient(timeout=timeout_sec) as client:
            if use_stream:
                async with client.stream("POST", url, headers=headers, json=payload) as resp:
                    status_code = resp.status_code
                    resp_headers = sanitize_headers(dict(resp.headers))
                    chunks: list[bytes] = []
                    async for chunk in resp.aiter_bytes():
                        if not chunks and chunk:
                            ttfa_ms = (time.perf_counter() - t0) * 1000.0
                        chunks.append(chunk)
                    total_ms = (time.perf_counter() - t0) * 1000.0
                    if ttfa_ms == 0.0:
                        ttfa_ms = total_ms
                    raw = b"".join(chunks)
                    if status_code == 200:
                        audio_bytes = raw
                        warnings_hdr = resp.headers.get("x-tts-warnings")
                        parsed_warnings: list[Any] = []
                        if warnings_hdr:
                            try:
                                parsed_warnings = json.loads(warnings_hdr)
                            except Exception:
                                parsed_warnings = [warnings_hdr]
                        meta = {
                            "request_id": resp.headers.get("x-request-id"),
                            "warnings": parsed_warnings,
                            "codec": codec,
                            "sample_rate": payload.get("speech_sample_rate"),
                            "stream": True,
                            "char_count": len(text),
                        }
                    else:
                        meta = parse_json_safe(raw)
            else:
                resp = await client.post(url, headers=headers, json=payload)
                total_ms = (time.perf_counter() - t0) * 1000.0
                ttfa_ms = total_ms
                status_code = resp.status_code
                resp_headers = sanitize_headers(dict(resp.headers))
                parsed = parse_json_safe(resp.content)
                if status_code == 200 and parsed.get("audios"):
                    audio_bytes = base64.b64decode(parsed["audios"][0])
                    meta = {
                        "request_id": parsed.get("request_id") or resp.headers.get("x-request-id"),
                        "warnings": parsed.get("warnings") or [],
                        "codec": codec,
                        "sample_rate": payload.get("speech_sample_rate"),
                        "stream": False,
                        "char_count": len(text),
                    }
                else:
                    meta = parsed

        return await self.cache.store(
            cache_key=cache_key,
            product="tts",
            model=model,
            endpoint=endpoint,
            request_json=payload,
            response_status=status_code,
            response_headers=resp_headers,
            response_meta=meta,
            audio_bytes=audio_bytes,
            audio_ext=codec,
            ttfa_ms=round(ttfa_ms, 1),
            total_latency_ms=round(total_ms, 1),
            is_mock=False,
            persist_cache=persist_cache,
        )
