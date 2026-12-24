from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from backend.adapters.sarvam_prism import SarvamPrismAdapter
from backend.adapters.sarvam_stt import SarvamSTTAdapter
from backend.adapters.sarvam_tts import SarvamTTSAdapter
from backend.analysis.dsp import analyze_audio_dsp
from backend.analysis.scorer import compute_verdict, pick_battle_winner
from backend.analysis.text_eval import evaluate_roundtrip
from backend.config import Settings
from backend.core.cache import CacheAndLedger, utc_now_iso
from backend.core.mutator import merge_tts_params, strip_tags_for_baseline
from backend.db.database import open_db


class BossBenchRunner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.cache = CacheAndLedger(
            db_path=settings.db_path,
            audio_dir=settings.audio_path,
            max_live_api_calls=settings.max_live_api_calls,
        )
        self.tts = SarvamTTSAdapter(settings, self.cache)
        self.stt = SarvamSTTAdapter(settings, self.cache)
        self.prism = SarvamPrismAdapter(settings, self.cache)

    def load_fixtures(self) -> dict[str, Any]:
        return json.loads(self.settings.fixtures_path.read_text(encoding="utf-8"))

    def find_case(self, boss_id: str | None, case_id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        data = self.load_fixtures()
        for boss in data.get("bosses", []):
            if boss_id and boss["id"] != boss_id:
                continue
            for case in boss.get("cases", []):
                if case["id"] == case_id:
                    return boss, case
        # Fallback search ignoring boss_id
        for boss in data.get("bosses", []):
            for case in boss.get("cases", []):
                if case["id"] == case_id:
                    return boss, case
        return None, None

    @staticmethod
    def _audio_url(audio_path: str | None) -> str | None:
        if not audio_path:
            return None
        return f"/api/audio/{Path(audio_path).name}"

    async def _evaluate_side(
        self,
        *,
        side: str,
        model: str,
        text_sent: str,
        reference_text: str,
        language_code: str,
        speaker: str | None,
        extra_params: dict[str, Any],
        stt_mode: str,
        invariants: list[str] | None,
        use_stream: bool,
        force_refresh: bool,
    ) -> tuple[str, dict[str, Any]]:
        tts_entry = await self.tts.synthesize(
            text=text_sent,
            model=model,
            language_code=language_code,
            speaker=speaker,
            extra_params=extra_params,
            use_stream=use_stream,
            force_refresh=force_refresh,
        )

        audio_bytes: bytes | None = None
        if tts_entry.audio_path and Path(tts_entry.audio_path).is_file():
            audio_bytes = Path(tts_entry.audio_path).read_bytes()

        dsp = analyze_audio_dsp(
            audio_bytes=audio_bytes,
            input_text=text_sent,
            ttfa_ms=tts_entry.ttfa_ms,
            total_latency_ms=tts_entry.total_latency_ms,
        )

        stt_entry = None
        transcript = ""
        stt_cached = False
        if audio_bytes and tts_entry.response_status == 200:
            stt_entry = await self.stt.transcribe(
                audio_bytes=audio_bytes,
                audio_filename=Path(tts_entry.audio_path).name if tts_entry.audio_path else "audio.wav",
                original_text_hint=text_sent,
                tts_model_hint=model,
                mode=stt_mode,
                language_code=language_code,
                force_refresh=force_refresh,
            )
            stt_cached = stt_entry.cached
            if stt_entry.response_status == 200:
                transcript = str(stt_entry.response_meta.get("transcript", ""))

        stt_ok = stt_entry is not None and stt_entry.response_status == 200
        if stt_entry is not None and not stt_ok:
            # Never emit fake P1_ENTITY_DROP / WER 100% / FAIL when STT itself failed!
            text_eval = {
                "reference_normalized": reference_text,
                "transcript_raw": "",
                "transcript_normalized": "",
                "wer": 0.0,
                "cer": 0.0,
                "expected_entities": list(invariants or []),
                "matched_entities": [],
                "normalized_matches": [],
                "missing_entities": [],
                "entity_survival_rate": 1.0,
                "script_mismatch": False,
                "leaked_tags": [],
                "word_diff": [],
                "flags": ["WARN_STT_UNAVAILABLE"],
            }
        else:
            text_eval = evaluate_roundtrip(
                reference_text=reference_text if side == "beta" else strip_tags_for_baseline(reference_text),
                transcript=transcript,
                invariants=invariants,
            )
        verdict = compute_verdict(dsp=dsp, text_eval=text_eval, http_status=tts_entry.response_status)

        repro_curl = self.tts.build_repro_curl(tts_entry.request_json, use_stream=use_stream)
        side_result: dict[str, Any] = {
            "side": side,
            "model": model,
            "endpoint": tts_entry.endpoint,
            "cache_key": tts_entry.cache_key,
            "cached": tts_entry.cached,
            "credits_delta": tts_entry.credits_delta + (stt_entry.credits_delta if stt_entry else 0),
            "is_mock": tts_entry.is_mock,
            "http_status": tts_entry.response_status,
            "request_json": tts_entry.request_json,
            "response_headers": tts_entry.response_headers,
            "response_meta": tts_entry.response_meta,
            "warnings": tts_entry.response_meta.get("warnings") or [],
            "audio_path": tts_entry.audio_path,
            "audio_url": self._audio_url(tts_entry.audio_path),
            "stt": {
                "model": stt_entry.model if stt_entry else self.settings.sarvam_stt_model,
                "mode": stt_mode,
                "cached": stt_cached,
                "http_status": stt_entry.response_status if stt_entry else None,
                "transcript": transcript,
                "latency_ms": stt_entry.total_latency_ms if stt_entry else 0.0,
                "request_id": stt_entry.response_meta.get("request_id") if stt_entry else None,
                "chunks": int(stt_entry.response_meta.get("chunks", 1)) if stt_entry else 1,
            },
            "dsp": dsp,
            "text_eval": text_eval,
            "verdict": verdict,
            "repro_curl": repro_curl,
        }
        return tts_entry.cache_key, side_result

    async def run_battle(
        self,
        *,
        boss_id: str,
        case_id: str,
        chaos_tier: int,
        custom_text: str | None = None,
        invariants: list[str] | None = None,
        stt_mode: str = "codemix",
        language_code: str | None = None,
        beta_params: dict[str, Any] | None = None,
        baseline_params: dict[str, Any] | None = None,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        boss, case = self.find_case(boss_id, case_id)
        text = custom_text if custom_text is not None else (case["text"] if case else "")
        if not text.strip():
            raise ValueError("Input text cannot be empty.")

        resolved_lang = language_code or (case.get("language_code") if case else "hi-IN") or "hi-IN"
        resolved_stt_mode = (case.get("stt_mode") if (case and not custom_text) else stt_mode) or "codemix"
        resolved_invariants = (
            invariants
            if invariants is not None
            else (case.get("invariants") if (case and not custom_text) else None)
        )

        # Always strip valid bulbul:v4-pro tags for baseline (v4-flash / v3 don't support them
        # and literally read them aloud as "less than whisper greater than").
        baseline_text = strip_tags_for_baseline(text)

        beta_defaults: dict[str, Any] = {}
        base_defaults: dict[str, Any] = {}
        if case:
            if case.get("beta_speaker"):
                beta_defaults["speaker"] = case["beta_speaker"]
            if case.get("baseline_speaker") and self.settings.sarvam_baseline_tts_model == "bulbul:v4-flash":
                base_defaults["speaker"] = case["baseline_speaker"]

        merged_beta = merge_tts_params(defaults=beta_defaults, overrides=beta_params)
        merged_base = merge_tts_params(defaults=base_defaults, overrides=baseline_params)
        beta_stream = bool(merged_beta.pop("use_stream", False))
        base_stream = bool(merged_base.pop("use_stream", False))

        (base_key, base_res), (beta_key, beta_res) = await asyncio.gather(
            self._evaluate_side(
                side="baseline",
                model=self.settings.sarvam_baseline_tts_model,
                text_sent=baseline_text,
                reference_text=baseline_text,
                language_code=resolved_lang,
                speaker=merged_base.get("speaker"),
                extra_params=merged_base,
                stt_mode=resolved_stt_mode,
                invariants=resolved_invariants,
                use_stream=base_stream,
                force_refresh=force_refresh,
            ),
            self._evaluate_side(
                side="beta",
                model=self.settings.sarvam_beta_tts_model,
                text_sent=text,
                reference_text=text,
                language_code=resolved_lang,
                speaker=merged_beta.get("speaker"),
                extra_params=merged_beta,
                stt_mode=resolved_stt_mode,
                invariants=resolved_invariants,
                use_stream=beta_stream,
                force_refresh=force_refresh,
            ),
        )

        # Optional Sarvam Prism probabilistic judge
        prism_meta: dict[str, Any] | None = None
        prism_cached = False
        prism_curl: str | None = None
        both_stt_ok = (
            base_res["stt"]["http_status"] in (None, 200)
            and beta_res["stt"]["http_status"] in (None, 200)
        )
        if self.settings.enable_prism_judge and both_stt_ok:
            prism_entry = await self.prism.judge_battle(
                input_text=text,
                boss_name=boss["name"] if boss else boss_id,
                chaos_tier=chaos_tier,
                baseline_summary={
                    "model": base_res["model"],
                    "transcript": base_res["stt"]["transcript"],
                    "wer": base_res["text_eval"]["wer"],
                    "cer": base_res["text_eval"]["cer"],
                    "entity_survival_rate": base_res["text_eval"]["entity_survival_rate"],
                    "missing_entities": base_res["text_eval"]["missing_entities"],
                    "anomaly_flags": base_res["verdict"]["anomaly_flags"],
                    "ttfa_ms": base_res["dsp"]["ttfa_ms"],
                },
                beta_summary={
                    "model": beta_res["model"],
                    "transcript": beta_res["stt"]["transcript"],
                    "wer": beta_res["text_eval"]["wer"],
                    "cer": beta_res["text_eval"]["cer"],
                    "entity_survival_rate": beta_res["text_eval"]["entity_survival_rate"],
                    "missing_entities": beta_res["text_eval"]["missing_entities"],
                    "leaked_tags": beta_res["text_eval"]["leaked_tags"],
                    "warnings": beta_res["warnings"],
                    "anomaly_flags": beta_res["verdict"]["anomaly_flags"],
                    "ttfa_ms": beta_res["dsp"]["ttfa_ms"],
                },
                force_refresh=force_refresh,
            )
            prism_meta = prism_entry.response_meta
            prism_cached = prism_entry.cached
            prism_curl = self.prism.build_repro_curl(prism_entry.request_json)

        winner = pick_battle_winner(
            baseline_verdict=base_res["verdict"],
            beta_verdict=beta_res["verdict"],
            prism_verdict=prism_meta,
        )

        # Delta pills (Beta minus Baseline)
        deltas = {
            "ttfa_ms_delta": round(beta_res["dsp"]["ttfa_ms"] - base_res["dsp"]["ttfa_ms"], 1),
            "latency_ms_delta": round(beta_res["dsp"]["total_latency_ms"] - base_res["dsp"]["total_latency_ms"], 1),
            "wer_delta": round(beta_res["text_eval"]["wer"] - base_res["text_eval"]["wer"], 4),
            "cer_delta": round(beta_res["text_eval"]["cer"] - base_res["text_eval"]["cer"], 4),
            "entity_survival_delta": round(
                beta_res["text_eval"]["entity_survival_rate"] - base_res["text_eval"]["entity_survival_rate"], 4
            ),
            "score_delta": round(beta_res["verdict"]["score"] - base_res["verdict"]["score"], 1),
        }

        run_id = f"run_{uuid.uuid4().hex[:12]}"
        created_at = utc_now_iso()
        params_snapshot = {
            "language_code": resolved_lang,
            "stt_mode": resolved_stt_mode,
            "beta_params": merged_beta,
            "baseline_params": merged_base,
            "beta_stream": beta_stream,
            "baseline_stream": base_stream,
        }

        conn = await open_db(self.settings.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO battle_runs (
                    id, boss_id, case_id, chaos_tier, input_text, params_json,
                    baseline_cache_key, beta_cache_key,
                    baseline_metrics_json, beta_metrics_json,
                    prism_verdict_json, winner, blind_human_vote, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
                """,
                (
                    run_id,
                    boss_id,
                    case_id,
                    chaos_tier,
                    text,
                    json.dumps(params_snapshot, ensure_ascii=False),
                    base_key,
                    beta_key,
                    json.dumps(base_res, ensure_ascii=False),
                    json.dumps(beta_res, ensure_ascii=False),
                    json.dumps(prism_meta, ensure_ascii=False) if prism_meta is not None else None,
                    winner,
                    created_at,
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

        return {
            "id": run_id,
            "boss_id": boss_id,
            "boss_name": boss["name"] if boss else "Custom Sandbox",
            "case_id": case_id,
            "chaos_tier": chaos_tier,
            "input_text": text,
            "params": params_snapshot,
            "baseline": base_res,
            "beta": beta_res,
            "deltas": deltas,
            "prism_verdict": prism_meta,
            "prism_cached": prism_cached,
            "prism_curl": prism_curl,
            "winner": winner,
            "blind_human_vote": None,
            "user_comment": "",
            "dry_run": self.settings.dry_run,
            "created_at": created_at,
        }

    async def _run_drift_chain(
        self,
        *,
        model: str,
        start_text: str,
        language_code: str,
        speaker: str | None,
        invariants: list[str] | None,
        stt_mode: str,
        hops: int,
        force_refresh: bool,
    ) -> dict[str, Any]:
        chain_hops: list[dict[str, Any]] = []
        current_text = start_text
        for hop in range(1, hops + 1):
            tts_entry = await self.tts.synthesize(
                text=current_text,
                model=model,
                language_code=language_code,
                speaker=speaker,
                force_refresh=force_refresh,
            )
            audio_bytes = (
                Path(tts_entry.audio_path).read_bytes()
                if tts_entry.audio_path and Path(tts_entry.audio_path).is_file()
                else None
            )
            dsp = analyze_audio_dsp(
                audio_bytes=audio_bytes,
                input_text=current_text,
                ttfa_ms=tts_entry.ttfa_ms,
                total_latency_ms=tts_entry.total_latency_ms,
            )
            transcript = ""
            if audio_bytes and tts_entry.response_status == 200:
                stt_entry = await self.stt.transcribe(
                    audio_bytes=audio_bytes,
                    audio_filename=Path(tts_entry.audio_path).name if tts_entry.audio_path else "hop.wav",
                    original_text_hint=current_text,
                    tts_model_hint=model,
                    mode=stt_mode,
                    language_code=language_code,
                    force_refresh=force_refresh,
                )
                if stt_entry.response_status == 200:
                    transcript = str(stt_entry.response_meta.get("transcript", ""))

            text_eval = evaluate_roundtrip(
                reference_text=start_text,
                transcript=transcript,
                invariants=invariants,
            )
            chain_hops.append(
                {
                    "hop": hop,
                    "input_text": current_text,
                    "transcript": transcript,
                    "audio_url": self._audio_url(tts_entry.audio_path),
                    "audio_path": tts_entry.audio_path,
                    "duration_sec": dsp["duration_sec"],
                    "waveform_peaks": dsp["waveform_peaks"],
                    "anomaly_markers": dsp["anomaly_markers"],
                    "cer": text_eval["cer"],
                    "wer": text_eval["wer"],
                    "entity_survival_rate": text_eval["entity_survival_rate"],
                    "missing_entities": text_eval["missing_entities"],
                    "dsp_flags": dsp["flags"],
                    "cached": tts_entry.cached,
                }
            )
            if transcript.strip():
                current_text = transcript
            else:
                break

        run_id = f"drift_{uuid.uuid4().hex[:10]}"
        created_at = utc_now_iso()
        conn = await open_db(self.settings.db_path)
        try:
            await conn.execute(
                "INSERT INTO drift_runs (id, case_id, model, hops_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (run_id, f"{model}", model, json.dumps(chain_hops, ensure_ascii=False), created_at),
            )
            await conn.commit()
        finally:
            await conn.close()

        return {"id": run_id, "model": model, "hops": chain_hops, "created_at": created_at}

    async def run_drift(
        self,
        *,
        case_id: str,
        text: str | None = None,
        language_code: str = "hi-IN",
        invariants: list[str] | None = None,
        hops: int = 4,
        compare_baseline: bool = True,
        beta_speaker: str | None = None,
        baseline_speaker: str | None = None,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        _, case = self.find_case("boss_4_drift", case_id)
        start_text = text or (case["text"] if case else "नमस्ते अमन, आपका order #4821 ₹2,499 में confirm हो गया है।")
        lang = (case.get("language_code") if (case and not text) else language_code) or language_code
        invs = invariants if invariants is not None else (case.get("invariants") if (case and not text) else None)
        stt_mode = (case.get("stt_mode") if case else "codemix") or "codemix"
        b_spk = beta_speaker or (case.get("beta_speaker") if case else None)
        base_spk = baseline_speaker or (
            case.get("baseline_speaker") if (case and self.settings.sarvam_baseline_tts_model == "bulbul:v4-flash") else None
        )

        tasks = [
            self._run_drift_chain(
                model=self.settings.sarvam_beta_tts_model,
                start_text=start_text,
                language_code=lang,
                speaker=b_spk,
                invariants=invs,
                stt_mode=stt_mode,
                hops=hops,
                force_refresh=force_refresh,
            )
        ]
        if compare_baseline:
            tasks.append(
                self._run_drift_chain(
                    model=self.settings.sarvam_baseline_tts_model,
                    start_text=strip_tags_for_baseline(start_text),
                    language_code=lang,
                    speaker=base_spk,
                    invariants=invs,
                    stt_mode=stt_mode,
                    hops=hops,
                    force_refresh=force_refresh,
                )
            )
        results = await asyncio.gather(*tasks)
        session_id = f"dsess_{uuid.uuid4().hex[:10]}"
        beta_chain = results[0]
        base_chain = results[1] if compare_baseline else None
        created_at = utc_now_iso()

        conn = await open_db(self.settings.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO drift_sessions (
                    id, case_id, start_text, invariants_json, beta_json, baseline_json,
                    human_vote, user_comment, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, NULL, '', ?)
                """,
                (
                    session_id,
                    case_id,
                    start_text,
                    json.dumps(invs or [], ensure_ascii=False),
                    json.dumps(beta_chain, ensure_ascii=False),
                    json.dumps(base_chain, ensure_ascii=False) if base_chain else None,
                    created_at,
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

        return {
            "id": session_id,
            "case_id": case_id,
            "start_text": start_text,
            "invariants": invs or [],
            "beta": beta_chain,
            "baseline": base_chain,
            "human_vote": None,
            "user_comment": "",
            "dry_run": self.settings.dry_run,
            "created_at": created_at,
        }

    async def run_burst(
        self,
        *,
        model_target: str,
        concurrency: int,
        text: str,
        language_code: str = "hi-IN",
        speaker: str | None = None,
        use_stream: bool = False,
        force_refresh: bool = False,
    ) -> dict[str, Any]:
        model = (
            self.settings.sarvam_beta_tts_model
            if model_target == "beta"
            else self.settings.sarvam_baseline_tts_model
        )

        async def _one(idx: int) -> dict[str, Any]:
            # Burst requests bypass cache lookup when force_refresh=True so real concurrency hits API
            entry = await self.tts.synthesize(
                text=text,
                model=model,
                language_code=language_code,
                speaker=speaker,
                use_stream=use_stream,
                force_refresh=force_refresh,
                persist_cache=(idx == 0),
            )
            audio_bytes = (
                Path(entry.audio_path).read_bytes()
                if entry.audio_path and Path(entry.audio_path).is_file()
                else None
            )
            dsp = analyze_audio_dsp(
                audio_bytes=audio_bytes,
                input_text=text,
                ttfa_ms=entry.ttfa_ms,
                total_latency_ms=entry.total_latency_ms,
            )
            return {
                "index": idx + 1,
                "status_code": entry.response_status,
                "ttfa_ms": entry.ttfa_ms,
                "total_latency_ms": entry.total_latency_ms,
                "cached": entry.cached,
                "abrupt_cutoff": dsp["abrupt_cutoff_flag"],
                "clipping_count": dsp["clipping_count"],
                "error": entry.response_meta.get("error") if entry.response_status >= 400 else None,
                "request_id": entry.response_meta.get("request_id"),
            }

        results = await asyncio.gather(*[_one(i) for i in range(concurrency)])
        latencies = [float(r["total_latency_ms"]) for r in results]
        p50 = round(float(np.percentile(latencies, 50)), 1) if latencies else 0.0
        p95 = round(float(np.percentile(latencies, 95)), 1) if latencies else 0.0
        errors = sum(1 for r in results if r["status_code"] >= 400)
        error_rate = round(errors / float(max(len(results), 1)), 4)

        status_histogram: dict[str, int] = {}
        for r in results:
            k = str(r["status_code"])
            status_histogram[k] = status_histogram.get(k, 0) + 1

        run_id = f"burst_{uuid.uuid4().hex[:10]}"
        created_at = utc_now_iso()
        conn = await open_db(self.settings.db_path)
        try:
            await conn.execute(
                """
                INSERT INTO burst_runs (id, model, concurrency, results_json, p50_ms, p95_ms, error_rate, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (run_id, model, concurrency, json.dumps(results, ensure_ascii=False), p50, p95, error_rate, created_at),
            )
            await conn.commit()
        finally:
            await conn.close()

        return {
            "id": run_id,
            "model": model,
            "model_target": model_target,
            "concurrency": concurrency,
            "p50_ms": p50,
            "p95_ms": p95,
            "error_rate": error_rate,
            "cutoff_count": sum(1 for r in results if r["abrupt_cutoff"]),
            "status_histogram": status_histogram,
            "results": results,
            "user_comment": "",
            "dry_run": self.settings.dry_run,
            "created_at": created_at,
        }
