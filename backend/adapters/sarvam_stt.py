from __future__ import annotations

import hashlib
import io
import json
import time
import wave
from typing import Any

import httpx
import numpy as np

from backend.adapters.base import build_sanitized_curl, parse_json_safe, sanitize_headers
from backend.adapters.mock_provider import mock_stt
from backend.config import Settings
from backend.core.cache import CacheAndLedger, CacheEntry, compute_cache_key


def _split_wav_for_saaras(audio_bytes: bytes, *, max_chunk_sec: float = 27.0, min_chunk_sec: float = 18.0) -> list[bytes]:
    """Split a WAV buffer longer than ~28s into <=max_chunk_sec chunks at the quietest pause (pure stdlib + numpy)."""
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            framerate = wf.getframerate()
            n_frames = wf.getnframes()
            raw_frames = wf.readframes(n_frames)
    except Exception:
        return [audio_bytes]

    if framerate <= 0 or n_frames <= 0:
        return [audio_bytes]
    duration_sec = n_frames / float(framerate)
    if duration_sec <= 28.0:
        return [audio_bytes]

    frame_size = n_channels * sampwidth
    max_frames = int(max_chunk_sec * framerate)
    min_frames = int(min_chunk_sec * framerate)
    win_frames = max(int(0.05 * framerate), 1)  # 50ms energy window

    # Decode mono float envelope only for silence-boundary search (keep exact raw PCM bytes for output!)
    samples = None
    if sampwidth == 2:
        arr = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32)
        if n_channels > 1:
            arr = arr.reshape(-1, n_channels).mean(axis=1)
        samples = np.abs(arr)

    chunks: list[bytes] = []
    pos = 0
    while pos < n_frames:
        remaining = n_frames - pos
        if remaining <= int(28.0 * framerate):
            cut = n_frames
        else:
            search_start = pos + min_frames
            search_end = min(pos + max_frames, n_frames - 1)
            cut = search_end
            if samples is not None and search_end > search_start + win_frames:
                best_energy = float("inf")
                step = max(win_frames // 2, 1)
                for idx in range(search_start, search_end - win_frames, step):
                    energy = float(samples[idx : idx + win_frames].mean())
                    if energy < best_energy:
                        best_energy = energy
                        cut = idx + win_frames // 2

        slice_bytes = raw_frames[pos * frame_size : cut * frame_size]
        buf = io.BytesIO()
        with wave.open(buf, "wb") as out_wf:
            out_wf.setnchannels(n_channels)
            out_wf.setsampwidth(sampwidth)
            out_wf.setframerate(framerate)
            out_wf.writeframes(slice_bytes)
        chunks.append(buf.getvalue())
        pos = cut

    return chunks if len(chunks) > 1 else [audio_bytes]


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
        _skip_chunking: bool = False,
    ) -> CacheEntry:
        # Auto-chunk WAV audio > 28s so Saaras v4 sync REST never fails with HTTP 400!
        if not _skip_chunking and not self.settings.dry_run:
            wav_chunks = _split_wav_for_saaras(audio_bytes)
            if len(wav_chunks) > 1:
                endpoint = "/speech-to-text"
                model = self.settings.sarvam_stt_model
                audio_hash = hashlib.sha256(audio_bytes).hexdigest()
                chunk_transcripts: list[str] = []
                total_latency_ms = 0.0
                total_credits = 0
                all_cached = True
                last_headers: dict[str, str] = {}
                last_req_id: str | None = None
                for ci, chunk_bytes in enumerate(wav_chunks):
                    c_entry = await self.transcribe(
                        audio_bytes=chunk_bytes,
                        audio_filename=f"chunk_{ci}_{audio_filename}",
                        original_text_hint=original_text_hint,
                        tts_model_hint=tts_model_hint,
                        mode=mode,
                        language_code=language_code,
                        keyterms=keyterms,
                        timestamp_granularity=timestamp_granularity,
                        force_refresh=force_refresh,
                        _skip_chunking=True,
                    )
                    total_latency_ms += c_entry.total_latency_ms
                    total_credits += c_entry.credits_delta
                    all_cached = all_cached and c_entry.cached
                    last_headers = c_entry.response_headers
                    last_req_id = c_entry.response_meta.get("request_id") or last_req_id
                    if c_entry.response_status != 200:
                        return CacheEntry(
                            cache_key=c_entry.cache_key,
                            product="stt",
                            model=model,
                            endpoint=endpoint,
                            request_json={"audio_sha256": audio_hash, "chunks": len(wav_chunks), "failed_chunk": ci},
                            response_status=c_entry.response_status,
                            response_headers=c_entry.response_headers,
                            response_meta=c_entry.response_meta,
                            audio_path=None,
                            ttfa_ms=round(total_latency_ms, 1),
                            total_latency_ms=round(total_latency_ms, 1),
                            is_mock=False,
                            cached=all_cached,
                            credits_delta=total_credits,
                            created_at=c_entry.created_at,
                        )
                    t_part = str(c_entry.response_meta.get("transcript", "")).strip()
                    if t_part:
                        chunk_transcripts.append(t_part)

                stitched = " ".join(chunk_transcripts).strip()
                combined_key = compute_cache_key(
                    endpoint,
                    model,
                    {"audio_sha256": audio_hash, "mode": mode, "language_code": language_code, "chunked": len(wav_chunks)},
                    is_mock=False,
                )
                return CacheEntry(
                    cache_key=combined_key,
                    product="stt",
                    model=model,
                    endpoint=endpoint,
                    request_json={"audio_sha256": audio_hash, "mode": mode, "language_code": language_code, "chunks": len(wav_chunks)},
                    response_status=200,
                    response_headers=last_headers,
                    response_meta={"transcript": stitched, "request_id": last_req_id, "chunks": len(wav_chunks)},
                    audio_path=None,
                    ttfa_ms=round(total_latency_ms, 1),
                    total_latency_ms=round(total_latency_ms, 1),
                    is_mock=False,
                    cached=all_cached,
                    credits_delta=total_credits,
                    created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                )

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
