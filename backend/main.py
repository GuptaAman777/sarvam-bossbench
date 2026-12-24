from __future__ import annotations

import json
import uuid
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.adapters.sarvam_llm import CHAOS_PRESETS, SarvamLLMGenerator
from backend.config import REPO_ROOT, get_settings
from backend.core.cache import BudgetExceededError, utc_now_iso
from backend.core.lang_sweep import (
    ai_draft_lang_sweep_bug,
    apply_lang_sweep_preset,
    clear_lang_sweep_audio,
    generate_lang_sweep_prompts,
    get_lang_sweep_state,
    run_lang_sweep,
    save_lang_sweep_comment,
)
from backend.core.runner import BossBenchRunner
from backend.core.triager import triage_notes_to_bugs
from backend.db.database import init_db, open_db
from backend.db.models import (
    BattleRunRequest,
    BugCreateRequest,
    BurstRunRequest,
    CacheResetRequest,
    CommentRequest,
    DriftFeedbackRequest,
    DriftRunRequest,
    ExportFeedbackRequest,
    GeneratePromptRequest,
    HealthResponse,
    LangSweepGenerateRequest,
    LangSweepPresetRequest,
    LangSweepRunRequest,
    SettingsUpdateRequest,
    VoteRequest,
)
from backend.export.report_generator import generate_feedback_report, sanitize_secrets


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    await init_db(settings.db_path, settings.audio_path)
    yield


app = FastAPI(
    title="Sarvam BossBench API",
    description="Adversarial QA harness, acoustic DSP analyzer & blind A/B suite for bulbul:v4-pro",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(BudgetExceededError)
async def budget_exceeded_handler(_, exc: BudgetExceededError):
    return JSONResponse(status_code=429, content={"detail": str(exc), "code": "budget_exceeded"})


def _get_runner() -> BossBenchRunner:
    return BossBenchRunner(get_settings())


FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")


@app.get("/")
async def root():
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(
            path=str(index_file),
            media_type="text/html",
            headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
        )
    settings = get_settings()
    return {
        "name": "Sarvam BossBench API",
        "status": "ok",
        "dry_run": settings.dry_run,
        "docs": "/docs",
    }


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    settings = get_settings()
    runner = _get_runner()
    cache_stats = await runner.cache.get_stats()

    conn = await open_db(settings.db_path)
    try:
        bugs_cnt = int((await (await conn.execute("SELECT COUNT(*) AS cnt FROM bug_tickets")).fetchone())["cnt"])
        battles_cnt = int((await (await conn.execute("SELECT COUNT(*) AS cnt FROM battle_runs")).fetchone())["cnt"])
    finally:
        await conn.close()

    return HealthResponse(
        status="ok",
        dry_run=settings.dry_run,
        beta_tts_model=settings.sarvam_beta_tts_model,
        baseline_tts_model=settings.sarvam_baseline_tts_model,
        stt_model=settings.sarvam_stt_model,
        prism_model=settings.sarvam_prism_model,
        enable_prism_judge=settings.enable_prism_judge,
        live_calls_used=cache_stats["live_calls_used"],
        max_live_api_calls=settings.max_live_api_calls,
        cache_hits=cache_stats["cache_hits"],
        mock_calls=cache_stats["mock_calls"],
        cached_entries=cache_stats["cached_entries"],
        bugs_logged=bugs_cnt,
        battles_total=battles_cnt,
    )


@app.get("/api/bosses")
async def get_bosses() -> dict[str, Any]:
    settings = get_settings()
    runner = _get_runner()
    fixtures = runner.load_fixtures()

    conn = await open_db(settings.db_path)
    try:
        rows = await (
            await conn.execute("SELECT boss_id, beta_metrics_json, winner FROM battle_runs")
        ).fetchall()
    finally:
        await conn.close()

    stats_by_boss: dict[str, dict[str, int]] = {}
    for row in rows:
        bid = row["boss_id"]
        entry = stats_by_boss.setdefault(bid, {"runs": 0, "beta_pass": 0, "beta_warn": 0, "beta_fail": 0, "beta_wins": 0})
        entry["runs"] += 1
        beta_m = json.loads(row["beta_metrics_json"])
        st = (beta_m.get("verdict") or {}).get("status", "PASS")
        if st == "PASS":
            entry["beta_pass"] += 1
        elif st == "WARN":
            entry["beta_warn"] += 1
        else:
            entry["beta_fail"] += 1
        if row["winner"] == "beta":
            entry["beta_wins"] += 1

    bosses_out = []
    for boss in fixtures.get("bosses", []):
        st = stats_by_boss.get(boss["id"], {"runs": 0, "beta_pass": 0, "beta_warn": 0, "beta_fail": 0, "beta_wins": 0})
        pass_rate = round((st["beta_pass"] / st["runs"]) * 100.0, 1) if st["runs"] > 0 else None
        bosses_out.append({**boss, "stats": {**st, "pass_rate_pct": pass_rate}})

    return {
        "schema_source": fixtures.get("schema_source"),
        "beta_model": settings.sarvam_beta_tts_model,
        "beta_max_chars": settings.max_chars_for_model(settings.sarvam_beta_tts_model),
        "baseline_model": settings.sarvam_baseline_tts_model,
        "bosses": bosses_out,
    }


@app.post("/api/battle/run")
async def battle_run(req: BattleRunRequest) -> dict[str, Any]:
    runner = _get_runner()
    try:
        return await runner.run_battle(
            boss_id=req.boss_id,
            case_id=req.case_id,
            chaos_tier=req.chaos_tier,
            custom_text=req.custom_text,
            invariants=req.invariants,
            stt_mode=req.stt_mode,
            language_code=req.language_code,
            beta_params=req.beta_params,
            baseline_params=req.baseline_params,
            force_refresh=req.force_refresh,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/battle/{run_id}/vote")
async def battle_vote(run_id: str, req: VoteRequest) -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        cur = await conn.execute("UPDATE battle_runs SET blind_human_vote = ? WHERE id = ?", (req.vote, run_id))
        await conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Battle run '{run_id}' not found")
    finally:
        await conn.close()
    return {"id": run_id, "blind_human_vote": req.vote}


@app.post("/api/battle/{run_id}/comment")
async def battle_comment(run_id: str, req: CommentRequest) -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        cur = await conn.execute("UPDATE battle_runs SET user_comment = ? WHERE id = ?", (req.comment.strip(), run_id))
        await conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Battle run '{run_id}' not found")
    finally:
        await conn.close()
    return {"id": run_id, "user_comment": req.comment.strip()}


@app.post("/api/battle/{run_id}/clear-audio")
async def battle_clear_audio(run_id: str) -> dict[str, Any]:
    """Delete cached audio files & api_cache rows for BOTH Baseline and Beta variants of a battle run."""
    settings = get_settings()
    conn = await open_db(settings.db_path)
    cache_keys: set[str] = set()
    audio_paths: set[str] = set()
    deleted_rows = 0
    try:
        row = await (
            await conn.execute(
                """
                SELECT baseline_cache_key, beta_cache_key, baseline_metrics_json, beta_metrics_json
                FROM battle_runs WHERE id = ?
                """,
                (run_id,),
            )
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Battle run '{run_id}' not found")

        for ck_col in ("baseline_cache_key", "beta_cache_key"):
            if row[ck_col]:
                cache_keys.add(str(row[ck_col]))
        for m_col in ("baseline_metrics_json", "beta_metrics_json"):
            m = json.loads(row[m_col])
            if m.get("cache_key"):
                cache_keys.add(str(m["cache_key"]))
            if m.get("audio_path"):
                audio_paths.add(str(m["audio_path"]))

        for ck in cache_keys:
            r = await (
                await conn.execute("SELECT audio_path FROM api_cache WHERE cache_key = ?", (ck,))
            ).fetchone()
            if r and r["audio_path"]:
                audio_paths.add(str(r["audio_path"]))
            cur = await conn.execute("DELETE FROM api_cache WHERE cache_key = ?", (ck,))
            deleted_rows += cur.rowcount or 0
        await conn.commit()
    finally:
        await conn.close()

    deleted_files = 0
    for ap in audio_paths:
        p = Path(ap)
        try:
            if p.is_file() and p.resolve().parent == settings.audio_path.resolve():
                p.unlink()
                deleted_files += 1
        except OSError:
            pass

    return {
        "run_id": run_id,
        "deleted_cache_rows": deleted_rows,
        "deleted_audio_files": deleted_files,
        "message": (
            f"Cleared both audio variants for run {run_id[:8]} "
            f"({deleted_rows} cache entry/entries, {deleted_files} audio file(s)). Votes & notes preserved."
        ),
    }


@app.get("/api/battle/latest")
async def battle_latest(case_id: str | None = None, boss_id: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    runner = _get_runner()
    conn = await open_db(settings.db_path)
    try:
        if case_id and boss_id:
            row = await (
                await conn.execute(
                    "SELECT * FROM battle_runs WHERE boss_id = ? AND case_id = ? ORDER BY created_at DESC LIMIT 1",
                    (boss_id, case_id),
                )
            ).fetchone()
        elif case_id:
            row = await (
                await conn.execute(
                    "SELECT * FROM battle_runs WHERE case_id = ? ORDER BY created_at DESC LIMIT 1",
                    (case_id,),
                )
            ).fetchone()
        else:
            row = await (
                await conn.execute("SELECT * FROM battle_runs ORDER BY created_at DESC LIMIT 1")
            ).fetchone()
    finally:
        await conn.close()

    if not row:
        return {"run": None}

    base_res = json.loads(row["baseline_metrics_json"])
    beta_res = json.loads(row["beta_metrics_json"])
    # Dynamically hide stale battle runs whose cached audio files were wiped
    for side_obj in (base_res, beta_res):
        ap = side_obj.get("audio_path")
        if ap and not Path(ap).is_file():
            return {"run": None}
    prism_meta = json.loads(row["prism_verdict_json"]) if row["prism_verdict_json"] else None
    boss, _ = runner.find_case(row["boss_id"], row["case_id"])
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
    keys = set(row.keys())
    return {
        "run": {
            "id": row["id"],
            "boss_id": row["boss_id"],
            "boss_name": boss["name"] if boss else "Custom Sandbox",
            "case_id": row["case_id"],
            "chaos_tier": row["chaos_tier"],
            "input_text": row["input_text"],
            "params": json.loads(row["params_json"]),
            "baseline": base_res,
            "beta": beta_res,
            "deltas": deltas,
            "prism_verdict": prism_meta,
            "prism_cached": True,
            "prism_curl": None,
            "winner": row["winner"],
            "blind_human_vote": row["blind_human_vote"],
            "user_comment": (row["user_comment"] or "") if "user_comment" in keys else "",
            "dry_run": bool(beta_res.get("is_mock", settings.dry_run)),
            "created_at": row["created_at"],
        }
    }


@app.post("/api/drift/run")
async def drift_run(req: DriftRunRequest) -> dict[str, Any]:
    runner = _get_runner()
    return await runner.run_drift(
        case_id=req.case_id,
        text=req.text,
        language_code=req.language_code,
        invariants=req.invariants,
        hops=req.hops,
        compare_baseline=req.compare_baseline,
        beta_speaker=req.beta_speaker,
        baseline_speaker=req.baseline_speaker,
        force_refresh=req.force_refresh,
    )


@app.get("/api/drift/latest")
async def drift_latest(case_id: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        if case_id:
            row = await (
                await conn.execute(
                    "SELECT * FROM drift_sessions WHERE case_id = ? ORDER BY created_at DESC LIMIT 1",
                    (case_id,),
                )
            ).fetchone()
        else:
            row = await (
                await conn.execute("SELECT * FROM drift_sessions ORDER BY created_at DESC LIMIT 1")
            ).fetchone()
    finally:
        await conn.close()
    if not row:
        return {"session": None}
    beta_chain = json.loads(row["beta_json"])
    base_chain = json.loads(row["baseline_json"]) if row["baseline_json"] else None
    # Dynamically hide stale drift sessions whose cached audio files were wiped
    for ch in (beta_chain, base_chain):
        if not ch:
            continue
        for hp in ch.get("hops", []):
            ap = hp.get("audio_path")
            if ap and not Path(ap).is_file():
                return {"session": None}
    return {
        "session": {
            "id": row["id"],
            "case_id": row["case_id"],
            "start_text": row["start_text"],
            "invariants": json.loads(row["invariants_json"]),
            "beta": beta_chain,
            "baseline": base_chain,
            "human_vote": row["human_vote"],
            "user_comment": row["user_comment"] or "",
            "dry_run": settings.dry_run,
            "created_at": row["created_at"],
        }
    }


@app.post("/api/drift/{session_id}/feedback")
async def drift_feedback(session_id: str, req: DriftFeedbackRequest) -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        row = await (await conn.execute("SELECT * FROM drift_sessions WHERE id = ?", (session_id,))).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Drift session '{session_id}' not found")
        new_vote = req.human_vote if req.human_vote is not None else row["human_vote"]
        new_comment = req.user_comment.strip() if req.user_comment is not None else (row["user_comment"] or "")
        await conn.execute(
            "UPDATE drift_sessions SET human_vote = ?, user_comment = ? WHERE id = ?",
            (new_vote, new_comment, session_id),
        )
        await conn.commit()
    finally:
        await conn.close()
    return {"id": session_id, "human_vote": new_vote, "user_comment": new_comment}


@app.post("/api/burst/run")
async def burst_run(req: BurstRunRequest) -> dict[str, Any]:
    runner = _get_runner()
    return await runner.run_burst(
        model_target=req.model_target,
        concurrency=req.concurrency,
        text=req.text,
        language_code=req.language_code,
        speaker=req.speaker,
        use_stream=req.use_stream,
        force_refresh=req.force_refresh,
    )


@app.get("/api/burst/latest")
async def burst_latest() -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        row = await (await conn.execute("SELECT * FROM burst_runs ORDER BY created_at DESC LIMIT 1")).fetchone()
    finally:
        await conn.close()
    if not row:
        return {"burst": None}
    results = json.loads(row["results_json"])
    hist: dict[str, int] = {}
    for r in results:
        k = str(r["status_code"])
        hist[k] = hist.get(k, 0) + 1
    keys = set(row.keys())
    return {
        "burst": {
            "id": row["id"],
            "model": row["model"],
            "model_target": "beta" if row["model"] == settings.sarvam_beta_tts_model else "baseline",
            "concurrency": row["concurrency"],
            "p50_ms": row["p50_ms"],
            "p95_ms": row["p95_ms"],
            "error_rate": row["error_rate"],
            "cutoff_count": sum(1 for r in results if r.get("abrupt_cutoff")),
            "status_histogram": hist,
            "results": results,
            "user_comment": (row["user_comment"] or "") if "user_comment" in keys else "",
            "dry_run": settings.dry_run,
            "created_at": row["created_at"],
        }
    }


@app.post("/api/burst/{run_id}/comment")
async def burst_comment(run_id: str, req: CommentRequest) -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        cur = await conn.execute("UPDATE burst_runs SET user_comment = ? WHERE id = ?", (req.comment.strip(), run_id))
        await conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Burst run '{run_id}' not found")
    finally:
        await conn.close()
    return {"id": run_id, "user_comment": req.comment.strip()}


@app.get("/api/notes")
async def get_all_notes() -> dict[str, Any]:
    """Return every human vote and saved comment across battles, drift loops, and bursts."""
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        b_rows = await (
            await conn.execute(
                """
                SELECT id, boss_id, case_id, chaos_tier, blind_human_vote, user_comment, created_at
                FROM battle_runs
                WHERE (user_comment IS NOT NULL AND TRIM(user_comment) != '') OR blind_human_vote IS NOT NULL
                ORDER BY created_at DESC
                """
            )
        ).fetchall()
        d_rows = await (
            await conn.execute(
                """
                SELECT id, case_id, human_vote, user_comment, created_at
                FROM drift_sessions
                WHERE (user_comment IS NOT NULL AND TRIM(user_comment) != '') OR human_vote IS NOT NULL
                ORDER BY created_at DESC
                """
            )
        ).fetchall()
        bu_rows = await (
            await conn.execute(
                """
                SELECT id, model, concurrency, user_comment, created_at
                FROM burst_runs
                WHERE user_comment IS NOT NULL AND TRIM(user_comment) != ''
                ORDER BY created_at DESC
                """
            )
        ).fetchall()
    finally:
        await conn.close()
    return {
        "battles": [dict(r) for r in b_rows],
        "drifts": [dict(r) for r in d_rows],
        "bursts": [dict(r) for r in bu_rows],
    }


@app.get("/api/runs/history")
async def runs_history(limit: int = 30) -> dict[str, Any]:
    settings = get_settings()
    capped = max(1, min(limit, 200))
    conn = await open_db(settings.db_path)
    try:
        rows = await (
            await conn.execute(
                "SELECT * FROM battle_runs ORDER BY created_at DESC LIMIT ?", (capped,)
            )
        ).fetchall()
    finally:
        await conn.close()

    items = []
    for r in rows:
        base_m = json.loads(r["baseline_metrics_json"])
        beta_m = json.loads(r["beta_metrics_json"])
        items.append(
            {
                "id": r["id"],
                "boss_id": r["boss_id"],
                "case_id": r["case_id"],
                "chaos_tier": r["chaos_tier"],
                "input_text": r["input_text"],
                "winner": r["winner"],
                "blind_human_vote": r["blind_human_vote"],
                "beta_status": (beta_m.get("verdict") or {}).get("status"),
                "baseline_status": (base_m.get("verdict") or {}).get("status"),
                "beta_ttfa_ms": (beta_m.get("dsp") or {}).get("ttfa_ms"),
                "beta_wer": (beta_m.get("text_eval") or {}).get("wer"),
                "created_at": r["created_at"],
            }
        )
    return {"runs": items}


@app.get("/api/audio/{filename}")
async def serve_audio(filename: str):
    settings = get_settings()
    safe_name = Path(filename).name
    target = settings.audio_path / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Audio clip not found")
    ext = target.suffix.lower()
    media_type = {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".flac": "audio/flac",
        ".aac": "audio/aac",
        ".opus": "audio/opus",
        ".ogg": "audio/ogg",
    }.get(ext, "application/octet-stream")
    return FileResponse(path=str(target), media_type=media_type, headers={"Accept-Ranges": "bytes"})


@app.get("/api/bugs")
async def list_bugs(severity: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        if severity:
            rows = await (
                await conn.execute(
                    "SELECT * FROM bug_tickets WHERE severity = ? ORDER BY created_at DESC",
                    (severity.upper(),),
                )
            ).fetchall()
        else:
            rows = await (
                await conn.execute("SELECT * FROM bug_tickets ORDER BY created_at DESC")
            ).fetchall()
    finally:
        await conn.close()

    bugs = [
        {
            "id": r["id"],
            "battle_run_id": r["battle_run_id"],
            "severity": r["severity"],
            "category": r["category"],
            "title": r["title"],
            "summary": r["summary"],
            "repro_curl": sanitize_secrets(r["repro_curl"], settings.sarvam_api_key),
            "expected_behavior": r["expected_behavior"],
            "actual_behavior": r["actual_behavior"],
            "audio_path": r["audio_path"],
            "dsp_snapshot": json.loads(r["dsp_snapshot_json"]) if r["dsp_snapshot_json"] else None,
            "created_at": r["created_at"],
        }
        for r in rows
    ]
    return {"bugs": bugs}


@app.post("/api/bugs")
async def create_bug(req: BugCreateRequest) -> dict[str, Any]:
    settings = get_settings()
    bug_id = f"BUG-{uuid.uuid4().hex[:8].upper()}"
    created_at = utc_now_iso()
    safe_curl = sanitize_secrets(req.repro_curl, settings.sarvam_api_key)

    conn = await open_db(settings.db_path)
    try:
        await conn.execute(
            """
            INSERT INTO bug_tickets (
                id, battle_run_id, severity, category, title, summary,
                repro_curl, expected_behavior, actual_behavior,
                audio_path, dsp_snapshot_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                bug_id,
                req.battle_run_id,
                req.severity,
                req.category,
                req.title,
                req.summary,
                safe_curl,
                req.expected_behavior,
                req.actual_behavior,
                req.audio_path,
                json.dumps(req.dsp_snapshot, ensure_ascii=False) if req.dsp_snapshot else None,
                created_at,
            ),
        )
        await conn.commit()
    finally:
        await conn.close()

    return {
        "id": bug_id,
        "battle_run_id": req.battle_run_id,
        "severity": req.severity,
        "category": req.category,
        "title": req.title,
        "summary": req.summary,
        "repro_curl": safe_curl,
        "expected_behavior": req.expected_behavior,
        "actual_behavior": req.actual_behavior,
        "audio_path": req.audio_path,
        "dsp_snapshot": req.dsp_snapshot,
        "created_at": created_at,
    }


@app.delete("/api/bugs/{bug_id}")
async def delete_bug(bug_id: str) -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    try:
        cur = await conn.execute("DELETE FROM bug_tickets WHERE id = ?", (bug_id,))
        await conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Bug ticket '{bug_id}' not found")
    finally:
        await conn.close()
    return {"deleted": True, "id": bug_id}


@app.post("/api/bugs/triage-notes")
async def api_triage_notes() -> dict[str, Any]:
    settings = get_settings()
    try:
        return await triage_notes_to_bugs(settings, model="sarvam-105b-conversations")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/export/feedback")
async def export_feedback(req: ExportFeedbackRequest | None = None) -> dict[str, Any]:
    settings = get_settings()
    body = req or ExportFeedbackRequest(ai_model="none", output_filename="FEEDBACK.md")
    try:
        return await generate_feedback_report(
            settings,
            ai_model=body.ai_model,
            output_filename=body.output_filename,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/generate/presets")
async def generate_presets() -> dict[str, Any]:
    return {
        "presets": [{"id": k, "label": v["label"]} for k, v in CHAOS_PRESETS.items()],
        "models": ["sarvam-105b-conversations", "sarvam-105b"],
    }


@app.post("/api/generate/prompt")
async def generate_prompt(req: GeneratePromptRequest) -> dict[str, Any]:
    settings = get_settings()
    runner = _get_runner()
    gen = SarvamLLMGenerator(settings, runner.cache)
    try:
        return await gen.generate_chaos_prompt(
            chaos_type=req.chaos_type,
            language_code=req.language_code,
            chaos_tier=req.chaos_tier,
            boss_name=req.boss_name,
            custom_hint=req.custom_hint,
            model=req.model,
            temperature=req.temperature,
            max_chars=req.max_chars,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def _upsert_env_file(env_path: Path, updates: dict[str, str]) -> None:
    """Safely update keys in local .env file and lock permissions to 0600."""
    if env_path.is_file():
        text = env_path.read_text(encoding="utf-8")
    else:
        example = REPO_ROOT / ".env.example"
        text = example.read_text(encoding="utf-8") if example.is_file() else ""
    for key, val in updates.items():
        line = f"{key}={val}"
        pattern = rf"^{re.escape(key)}=.*$"
        if re.search(pattern, text, flags=re.MULTILINE):
            text = re.sub(pattern, lambda _m, rep=line: rep, text, flags=re.MULTILINE)
        else:
            if text and not text.endswith("\n"):
                text += "\n"
            text += line + "\n"
    env_path.write_text(text, encoding="utf-8")
    try:
        env_path.chmod(0o600)
    except OSError:
        pass


@app.get("/api/settings")
async def get_app_settings() -> dict[str, Any]:
    settings = get_settings()
    runner = _get_runner()
    cache_stats = await runner.cache.get_stats()
    conn = await open_db(settings.db_path)
    try:
        tts_cnt = int(
            (await (await conn.execute("SELECT COUNT(*) AS cnt FROM api_cache WHERE product='tts'")).fetchone())["cnt"]
        )
    finally:
        await conn.close()
    audio_files_list = [p for p in settings.audio_path.iterdir() if p.is_file()] if settings.audio_path.is_dir() else []
    audio_files = len(audio_files_list)
    audio_size_bytes = sum(p.stat().st_size for p in audio_files_list)

    db_size_bytes = 0
    for suffix in ("", "-wal", "-shm"):
        p = Path(f"{settings.db_path}{suffix}")
        if p.is_file():
            db_size_bytes += p.stat().st_size

    data_dir = settings.db_path.parent
    other_data_bytes = 0
    if data_dir.is_dir():
        db_names = {f"{settings.db_path.name}{s}" for s in ("", "-wal", "-shm")}
        for p in data_dir.iterdir():
            if p.is_file() and p.name not in db_names:
                other_data_bytes += p.stat().st_size

    total_data_bytes = audio_size_bytes + db_size_bytes + other_data_bytes
    key = (settings.sarvam_api_key or "").strip()
    is_real_key = bool(key and key != "your_key_here")
    return {
        "dry_run": settings.dry_run,
        "max_live_api_calls": settings.max_live_api_calls,
        "sarvam_llm_model": settings.sarvam_llm_model,
        "live_calls_used": cache_stats["live_calls_used"],
        "cache_hits": cache_stats["cache_hits"],
        "cached_entries": cache_stats["cached_entries"],
        "cached_tts_entries": tts_cnt,
        "cached_audio_files": audio_files,
        "storage": {
            "audio_bytes": audio_size_bytes,
            "db_bytes": db_size_bytes,
            "other_bytes": other_data_bytes,
            "total_bytes": total_data_bytes,
        },
        "has_api_key": is_real_key,
        "api_key_masked": f"••••{key[-4:]}" if is_real_key and len(key) >= 4 else ("••••" if is_real_key else ""),
        "env_storage_note": "Stored locally in .env (chmod 600, gitignored) — never exposed to exports, logs, or Git.",
    }


@app.post("/api/settings")
async def update_app_settings(req: SettingsUpdateRequest) -> dict[str, Any]:
    updates: dict[str, str] = {}
    if req.max_live_api_calls is not None:
        updates["MAX_LIVE_API_CALLS"] = str(int(req.max_live_api_calls))
    if req.dry_run is not None:
        updates["DRY_RUN"] = "true" if req.dry_run else "false"
    if req.sarvam_llm_model is not None:
        updates["SARVAM_LLM_MODEL"] = req.sarvam_llm_model
    if req.sarvam_api_key is not None:
        clean_key = req.sarvam_api_key.strip().strip('"').strip("'")
        if clean_key:
            updates["SARVAM_API_KEY"] = clean_key

    if updates:
        _upsert_env_file(REPO_ROOT / ".env", updates)
        get_settings.cache_clear()

    return await get_app_settings()


@app.post("/api/cache/reset")
async def reset_cache(req: CacheResetRequest) -> dict[str, Any]:
    settings = get_settings()
    conn = await open_db(settings.db_path)
    deleted_rows = 0
    deleted_files = 0
    try:
        if req.scope == "voices":
            rows = await (
                await conn.execute("SELECT audio_path FROM api_cache WHERE product = 'tts'")
            ).fetchall()
            cur = await conn.execute("DELETE FROM api_cache WHERE product = 'tts'")
            deleted_rows = cur.rowcount or 0
        else:
            rows = await (await conn.execute("SELECT audio_path FROM api_cache")).fetchall()
            cur = await conn.execute("DELETE FROM api_cache")
            deleted_rows = cur.rowcount or 0
        await conn.commit()
    finally:
        await conn.close()

    for r in rows:
        ap = r["audio_path"]
        if ap:
            p = Path(ap)
            try:
                if p.is_file() and p.resolve().parent == settings.audio_path.resolve():
                    p.unlink()
                    deleted_files += 1
            except OSError:
                pass

    if req.scope == "all" and settings.audio_path.is_dir():
        for p in settings.audio_path.iterdir():
            if p.is_file():
                try:
                    p.unlink()
                    deleted_files += 1
                except OSError:
                    pass

    return {
        "scope": req.scope,
        "deleted_cache_rows": deleted_rows,
        "deleted_audio_files": deleted_files,
        "message": (
            f"Cleared {deleted_rows} cached {'voice' if req.scope == 'voices' else 'API'} entries and {deleted_files} audio file(s). Votes, notes & bug tickets preserved."
        ),
    }


@app.get("/api/lang-sweep")
async def api_get_lang_sweep() -> dict[str, Any]:
    return await get_lang_sweep_state(get_settings())


@app.post("/api/lang-sweep/run")
async def api_run_lang_sweep(req: LangSweepRunRequest | None = None) -> dict[str, Any]:
    body = req or LangSweepRunRequest()
    try:
        return await run_lang_sweep(
            get_settings(),
            language_codes=body.language_codes,
            custom_texts=body.custom_texts,
            stt_mode=body.stt_mode,
            force_refresh=body.force_refresh,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/lang-sweep/preset")
async def api_lang_sweep_preset(req: LangSweepPresetRequest) -> dict[str, Any]:
    try:
        return await apply_lang_sweep_preset(get_settings(), req.preset_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/lang-sweep/generate-prompts")
async def api_lang_sweep_generate_prompts(req: LangSweepGenerateRequest | None = None) -> dict[str, Any]:
    body = req or LangSweepGenerateRequest()
    try:
        return await generate_lang_sweep_prompts(
            get_settings(),
            custom_hint=body.custom_hint,
            model=body.model,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/lang-sweep/{language_code}/comment")
async def api_lang_sweep_comment(language_code: str, req: CommentRequest) -> dict[str, Any]:
    try:
        return await save_lang_sweep_comment(get_settings(), language_code, req.comment)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/lang-sweep/{language_code}/clear-audio")
async def api_lang_sweep_clear_audio(language_code: str) -> dict[str, Any]:
    try:
        return await clear_lang_sweep_audio(get_settings(), language_code)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/lang-sweep/{language_code}/ai-draft-bug")
async def api_lang_sweep_ai_draft_bug(language_code: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    model = str(body.get("model")).strip() if body and body.get("model") else None
    try:
        return await ai_draft_lang_sweep_bug(get_settings(), language_code, model=model)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
