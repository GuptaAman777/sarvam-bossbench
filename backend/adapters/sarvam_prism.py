from __future__ import annotations

import time
from typing import Any

import httpx

from backend.adapters.base import build_sanitized_curl, parse_json_safe, sanitize_headers
from backend.adapters.mock_provider import mock_prism
from backend.config import Settings
from backend.core.cache import CacheAndLedger, CacheEntry, compute_cache_key


class SarvamPrismAdapter:
    """Raw HTTP adapter for Sarvam Prism System-1 Decisions API (POST /v2/systemone)."""

    def __init__(self, settings: Settings, cache: CacheAndLedger) -> None:
        self.settings = settings
        self.cache = cache

    @staticmethod
    def build_questions() -> dict[str, Any]:
        # Per docs/SCHEMA_NOTES.md: ONLY 'type', 'instructions', 'criteria' allowed per question.
        return {
            "winner": {
                "type": "choice",
                "instructions": (
                    "Compare the beta TTS model (bulbul:v4-pro) and the baseline TTS model using "
                    "their Saaras STT round-trip transcripts, entity survival rates, WER/CER, and DSP anomaly flags. "
                    "Which model performed better on this prompt?"
                ),
                "criteria": {
                    "BETA_BETTER": "Beta has equal or higher entity survival, fewer severe DSP/STT anomalies, or clearly cleaner round-trip fidelity",
                    "BASELINE_BETTER": "Baseline has clearly higher entity survival, lower WER, or fewer severe DSP/STT anomalies than Beta",
                    "TIE": "Both models have comparable round-trip intelligibility and no major anomaly advantage for either",
                    "BOTH_FAILED": "Both models suffered critical failures (HTTP error, empty audio, abrupt cutoff, leaked tags, or major entity drop)",
                },
            },
            "needs_human_review": {
                "type": "noul",
                "instructions": "Does the beta TTS output show anomalies, leaked tags, entity drops, or high error rate that merit human listening triage?",
                "criteria": {
                    "true": "At least one anomaly flag, missing entity, leaked tag, or high WER is present",
                    "false": "Clean round-trip transcript, all entities intact, and no DSP anomalies",
                },
            },
            "beta_intelligibility": {
                "type": "score",
                "instructions": "Rate the overall production readiness of the beta TTS output from its round-trip transcript and DSP telemetry.",
                "criteria": [
                    "unusable (empty/error/corrupt)",
                    "poor (major drops or cutoff)",
                    "acceptable (minor errors or clipping)",
                    "good (clean speech, tiny drift)",
                    "excellent (exact match, clean DSP)",
                ],
            },
            "improvisation_quality": {
                "type": "choice",
                "instructions": (
                    "Compare target_text against beta.transcript. When beta differs from target_text "
                    "(e.g., 17:45 spoken as 5:45, 145678.50 as 145678.5, script switching, or spelling out numbers), "
                    "judge whether the spoken variation/improvisation is good and natural or harmful/wrong."
                ),
                "criteria": {
                    "EXACT_MATCH": "Meaning, numbers, and wording match target_text directly",
                    "GOOD_IMPROVISATION": "Differences are natural, semantically equivalent Indian spoken normalizations (e.g., 17:45->5:45, trailing zeros, script transliteration)",
                    "MINOR_DRIFT": "Slightly awkward phrasing, accent/script flip, or minor non-critical word change",
                    "HARMFUL_MUTATION": "Wrong digits, hallucinated words, garbled acronyms/codes, leaked tags, or missing key facts",
                },
            },
            "baseline_improvisation_quality": {
                "type": "choice",
                "instructions": (
                    "Compare target_text against baseline.transcript. When baseline differs from target_text "
                    "(e.g., 17:45 spoken as 5:45, 145678.50 as 145678.5, script switching, or तीन->3), "
                    "judge whether the spoken variation/improvisation is good and natural or harmful/wrong."
                ),
                "criteria": {
                    "EXACT_MATCH": "Meaning, numbers, and wording match target_text directly",
                    "GOOD_IMPROVISATION": "Differences are natural, semantically equivalent Indian spoken normalizations (e.g., 17:45->5:45, trailing zeros, script transliteration)",
                    "MINOR_DRIFT": "Slightly awkward phrasing, accent/script flip, or minor non-critical word change",
                    "HARMFUL_MUTATION": "Wrong digits, hallucinated words, garbled acronyms/codes, leaked tags, or missing key facts",
                },
            },
        }

    def build_repro_curl(self, payload: dict[str, Any]) -> str:
        url = f"{self.settings.sarvam_base_url.rstrip('/')}/v2/systemone"
        return build_sanitized_curl(method="POST", url=url, json_payload=payload, max_time_sec=60)

    async def judge_battle(
        self,
        *,
        input_text: str,
        boss_name: str,
        chaos_tier: int,
        baseline_summary: dict[str, Any],
        beta_summary: dict[str, Any],
        force_refresh: bool = False,
    ) -> CacheEntry:
        endpoint = "/v2/systemone"
        model = self.settings.sarvam_prism_model
        is_mock = self.settings.dry_run

        state: dict[str, Any] = {
            "boss": boss_name,
            "chaos_tier": chaos_tier,
            "target_text": input_text,
            "baseline": baseline_summary,
            "beta": beta_summary,
        }
        payload: dict[str, Any] = {
            "model": model,
            "state": state,
            "questions": self.build_questions(),
        }
        cache_key = compute_cache_key(endpoint, model, payload, is_mock=is_mock)

        if not force_refresh:
            hit = await self.cache.lookup(cache_key)
            if hit is not None:
                return hit

        if is_mock:
            res = mock_prism(model=model, state=state, questions=payload["questions"])
            return await self.cache.store(
                cache_key=cache_key,
                product="prism",
                model=model,
                endpoint=endpoint,
                request_json=payload,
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
        headers = {
            "api-subscription-key": self.settings.sarvam_api_key,
            "Content-Type": "application/json",
        }
        t0 = time.perf_counter()
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
        total_ms = (time.perf_counter() - t0) * 1000.0
        meta = parse_json_safe(resp.content)

        return await self.cache.store(
            cache_key=cache_key,
            product="prism",
            model=model,
            endpoint=endpoint,
            request_json=payload,
            response_status=resp.status_code,
            response_headers=sanitize_headers(dict(resp.headers)),
            response_meta=meta,
            audio_bytes=None,
            ttfa_ms=round(total_ms, 1),
            total_latency_ms=round(total_ms, 1),
            is_mock=False,
        )
