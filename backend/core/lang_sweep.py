from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from backend.analysis.scorer import pick_battle_winner
from backend.config import REPO_ROOT, Settings
from backend.core.cache import BudgetExceededError, utc_now_iso
from backend.core.runner import BossBenchRunner
from backend.db.database import open_db

LANG_SWEEP_FIXTURES = REPO_ROOT / "backend" / "fixtures" / "lang_sweep.json"


def load_lang_sweep_fixtures() -> list[dict[str, Any]]:
    data = json.loads(LANG_SWEEP_FIXTURES.read_text(encoding="utf-8"))
    return list(data.get("languages", []))


def _sanitize_missing_audio(side_obj: dict[str, Any]) -> dict[str, Any]:
    ap = side_obj.get("audio_path")
    if ap and not Path(ap).is_file():
        return {**side_obj, "audio_url": None, "cached": False}
    return side_obj


async def get_lang_sweep_state(settings: Settings) -> dict[str, Any]:
    fixtures = load_lang_sweep_fixtures()
    conn = await open_db(settings.db_path)
    try:
        rows = await (await conn.execute("SELECT * FROM lang_sweep_runs")).fetchall()
    finally:
        await conn.close()

    saved_by_code = {r["language_code"]: dict(r) for r in rows}
    items: list[dict[str, Any]] = []
    for fx in fixtures:
        code = fx["language_code"]
        row = saved_by_code.get(code)
        result_obj: dict[str, Any] | None = None
        if row:
            beta_m = _sanitize_missing_audio(json.loads(row["beta_metrics_json"]))
            base_m = _sanitize_missing_audio(json.loads(row["baseline_metrics_json"]))
            # If cached audio was wiped, hide audio_url cleanly while preserving telemetry/comment
            result_obj = {
                "language_code": code,
                "label": row["label"],
                "input_text": row["input_text"],
                "beta": beta_m,
                "baseline": base_m,
                "winner": row["winner"],
                "user_comment": row["user_comment"] or "",
                "created_at": row["created_at"],
                "audio_available": bool(beta_m.get("audio_url") and base_m.get("audio_url")),
            }
        items.append({**fx, "result": result_obj})

    return {
        "beta_model": settings.sarvam_beta_tts_model,
        "baseline_model": settings.sarvam_baseline_tts_model,
        "stt_model": settings.sarvam_stt_model,
        "dry_run": settings.dry_run,
        "languages": items,
    }


async def run_lang_sweep(
    settings: Settings,
    *,
    language_codes: list[str] | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Run 11-language comparison sequentially (max 2 in-flight TTS calls) to avoid 429s."""
    fixtures = load_lang_sweep_fixtures()
    allowed = set(language_codes) if language_codes else None
    targets = [fx for fx in fixtures if allowed is None or fx["language_code"] in allowed]
    if not targets:
        raise ValueError("No valid language_code selected.")

    runner = BossBenchRunner(settings)
    errors: list[dict[str, str]] = []
    completed: list[str] = []

    for fx in targets:
        code = fx["language_code"]
        text = fx["text"]
        invariants = fx.get("invariants") or []
        beta_speaker = fx["beta_speaker"]
        base_speaker = (
            fx["baseline_speaker"]
            if settings.sarvam_baseline_tts_model == "bulbul:v4-flash"
            else settings.default_speaker_for_model(settings.sarvam_baseline_tts_model)
        )
        try:
            # Fire baseline & beta concurrently (only 2 in-flight -> safely under v4-pro's cap of 4!)
            (_, base_res), (_, beta_res) = await asyncio.gather(
                runner._evaluate_side(
                    side="baseline",
                    model=settings.sarvam_baseline_tts_model,
                    text_sent=text,
                    reference_text=text,
                    language_code=code,
                    speaker=base_speaker,
                    extra_params={},
                    stt_mode="transcribe",
                    invariants=invariants,
                    use_stream=False,
                    force_refresh=force_refresh,
                ),
                runner._evaluate_side(
                    side="beta",
                    model=settings.sarvam_beta_tts_model,
                    text_sent=text,
                    reference_text=text,
                    language_code=code,
                    speaker=beta_speaker,
                    extra_params={},
                    stt_mode="transcribe",
                    invariants=invariants,
                    use_stream=False,
                    force_refresh=force_refresh,
                ),
            )
            winner = pick_battle_winner(
                baseline_verdict=base_res["verdict"],
                beta_verdict=beta_res["verdict"],
                prism_verdict=None,
            )
            now = utc_now_iso()
            conn = await open_db(settings.db_path)
            try:
                prev = await (
                    await conn.execute(
                        "SELECT user_comment FROM lang_sweep_runs WHERE language_code = ?",
                        (code,),
                    )
                ).fetchone()
                keep_comment = (prev["user_comment"] or "") if prev else ""
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO lang_sweep_runs (
                        language_code, label, input_text,
                        beta_metrics_json, baseline_metrics_json,
                        winner, user_comment, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        code,
                        fx["name"],
                        text,
                        json.dumps(beta_res, ensure_ascii=False),
                        json.dumps(base_res, ensure_ascii=False),
                        winner,
                        keep_comment,
                        now,
                    ),
                )
                await conn.commit()
            finally:
                await conn.close()
            completed.append(code)
        except BudgetExceededError:
            raise
        except Exception as exc:
            errors.append({"language_code": code, "error": str(exc)})

    state = await get_lang_sweep_state(settings)
    return {
        **state,
        "completed": completed,
        "errors": errors,
    }


async def save_lang_sweep_comment(settings: Settings, language_code: str, comment: str) -> dict[str, Any]:
    conn = await open_db(settings.db_path)
    try:
        cur = await conn.execute(
            "UPDATE lang_sweep_runs SET user_comment = ? WHERE language_code = ?",
            (comment.strip(), language_code),
        )
        await conn.commit()
        if cur.rowcount == 0:
            raise ValueError(f"No sweep run found for '{language_code}'")
    finally:
        await conn.close()
    return {"language_code": language_code, "user_comment": comment.strip()}
