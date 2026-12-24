from __future__ import annotations

import json
import re
import time
import uuid
from typing import Any

import httpx

from backend.adapters.base import parse_json_safe, sanitize_headers
from backend.config import Settings
from backend.core.cache import CacheAndLedger, compute_cache_key, utc_now_iso
from backend.db.database import open_db
from backend.export.report_generator import sanitize_secrets


def _extract_json_array(raw: str) -> list[dict[str, Any]]:
    s = (raw or "").strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.IGNORECASE).strip()
    start = s.find("[")
    end = s.rfind("]")
    if start == -1 or end <= start:
        return []
    try:
        parsed = json.loads(s[start : end + 1])
        return [x for x in parsed if isinstance(x, dict)] if isinstance(parsed, list) else []
    except Exception:
        return []


async def triage_notes_to_bugs(
    settings: Settings,
    *,
    model: str = "sarvam-105b-conversations",
) -> dict[str, Any]:
    """Scan saved SQLite listening notes and convert new genuine issues into P0-P3 bug tickets."""
    conn = await open_db(settings.db_path)
    try:
        b_rows = await (
            await conn.execute(
                """
                SELECT id, boss_id, case_id, chaos_tier, input_text, blind_human_vote,
                       user_comment, beta_metrics_json, baseline_metrics_json
                FROM battle_runs
                WHERE user_comment IS NOT NULL AND TRIM(user_comment) != ''
                ORDER BY created_at DESC
                """
            )
        ).fetchall()

        d_rows = await (
            await conn.execute(
                """
                SELECT id, case_id, human_vote, user_comment, start_text
                FROM drift_sessions
                WHERE user_comment IS NOT NULL AND TRIM(user_comment) != ''
                ORDER BY created_at DESC
                """
            )
        ).fetchall()

        existing_rows = await (
            await conn.execute("SELECT id, battle_run_id, title, category FROM bug_tickets")
        ).fetchall()
    finally:
        await conn.close()

    existing_titles = {r["title"].strip().lower() for r in existing_rows}
    existing_run_ids = {r["battle_run_id"] for r in existing_rows if r["battle_run_id"]}

    run_lookup: dict[str, dict[str, Any]] = {}
    notes_payload: list[dict[str, Any]] = []
    for r in b_rows:
        bm = json.loads(r["beta_metrics_json"])
        run_lookup[r["id"]] = {
            "case_id": r["case_id"],
            "input_text": r["input_text"],
            "repro_curl": bm.get("repro_curl", ""),
            "audio_path": bm.get("audio_path"),
            "dsp_snapshot": {k: v for k, v in (bm.get("dsp") or {}).items() if k != "waveform_peaks"},
            "transcript": (bm.get("stt") or {}).get("transcript", ""),
        }
        notes_payload.append(
            {
                "source_type": "battle",
                "battle_run_id": r["id"],
                "case_id": r["case_id"],
                "vote": r["blind_human_vote"],
                "already_has_bug_ticket": r["id"] in existing_run_ids,
                "comment": r["user_comment"].strip(),
            }
        )

    for d in d_rows:
        notes_payload.append(
            {
                "source_type": "drift",
                "battle_run_id": None,
                "case_id": d["case_id"],
                "vote": d["human_vote"],
                "already_has_bug_ticket": False,
                "comment": d["user_comment"].strip(),
            }
        )

    if not notes_payload:
        return {
            "created_count": 0,
            "created_bugs": [],
            "scanned_notes": 0,
            "model": model,
            "latency_ms": 0.0,
            "message": "No saved listening notes found to triage.",
        }

    if settings.dry_run:
        return {
            "created_count": 0,
            "created_bugs": [],
            "scanned_notes": len(notes_payload),
            "model": f"{model} (dry-run)",
            "latency_ms": 0.0,
            "message": "DRY_RUN is active; switch to LIVE mode to run AI triage.",
        }

    cache = CacheAndLedger(
        db_path=settings.db_path,
        audio_dir=settings.audio_path,
        max_live_api_calls=settings.max_live_api_calls,
    )
    await cache.assert_budget_available()

    system_msg = (
        "You are a senior TTS QA triage engineer. Read the user's raw listening comments and compare them "
        "against `existing_bugs`. Extract ONLY genuine, concrete NEW bugs or regressions that are NOT already "
        "covered by `existing_bugs` (skip praise, pure comparisons, ties, or notes marked already_has_bug_ticket=true "
        "unless they describe a completely different unlogged defect).\n"
        "Return ONLY a JSON array (use [] if no new bugs are found). Each object must have exactly:\n"
        '{"battle_run_id": "run_id or null", "severity": "P0|P1|P2|P3", "category": "short category", '
        '"title": "concise professional bug title", "summary": "neutral engineering summary (no slang/profanity)", '
        '"expected_behavior": "...", "actual_behavior": "..."}'
    )
    user_payload = {
        "notes": notes_payload,
        "existing_bugs": [
            {"id": r["id"], "battle_run_id": r["battle_run_id"], "category": r["category"], "title": r["title"]}
            for r in existing_rows
        ],
    }

    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ],
        "temperature": 0.2,
        "top_p": 0.9,
        "max_tokens": 1800,
    }
    endpoint = "/v2/chat/completions"
    url = f"{settings.sarvam_base_url.rstrip('/')}{endpoint}"
    headers = {
        "api-subscription-key": settings.sarvam_api_key,
        "Content-Type": "application/json",
    }

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(url, headers=headers, json=payload)
    total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    parsed = parse_json_safe(resp.content)

    cache_key = compute_cache_key(endpoint, model, {"triage_ts": round(time.time(), 1), **payload}, is_mock=False)
    await cache.store(
        cache_key=cache_key,
        product="llm",
        model=model,
        endpoint=endpoint,
        request_json=payload,
        response_status=resp.status_code,
        response_headers=sanitize_headers(dict(resp.headers)),
        response_meta={"request_id": parsed.get("id") or resp.headers.get("x-request-id"), "usage": parsed.get("usage")},
        ttfa_ms=total_ms,
        total_latency_ms=total_ms,
        is_mock=False,
        persist_cache=False,
    )

    if resp.status_code >= 400:
        raise RuntimeError(f"AI Triage HTTP {resp.status_code}: {parsed.get('error') or parsed}")

    choices = parsed.get("choices") or []
    content = str(((choices[0].get("message") or {}).get("content") or "")) if choices else ""
    candidates = _extract_json_array(content)

    created_bugs: list[dict[str, Any]] = []
    conn = await open_db(settings.db_path)
    try:
        for item in candidates:
            title = str(item.get("title") or "").strip()
            if not title or title.lower() in existing_titles:
                continue
            sev = str(item.get("severity") or "P2").upper()
            if sev not in {"P0", "P1", "P2", "P3"}:
                sev = "P2"

            run_id = item.get("battle_run_id")
            if run_id and run_id not in run_lookup:
                run_id = None
            meta = run_lookup.get(run_id, {}) if run_id else {}
            safe_curl = sanitize_secrets(
                str(meta.get("repro_curl") or "# No direct curl attached — check battle_run_id in BossBench"),
                settings.sarvam_api_key,
            )

            bug_id = f"BUG-{uuid.uuid4().hex[:8].upper()}"
            created_at = utc_now_iso()
            bug_obj = {
                "id": bug_id,
                "battle_run_id": run_id,
                "severity": sev,
                "category": str(item.get("category") or "Human Listening Finding")[:80],
                "title": title[:200],
                "summary": str(item.get("summary") or "").strip(),
                "repro_curl": safe_curl,
                "expected_behavior": str(item.get("expected_behavior") or "").strip(),
                "actual_behavior": str(item.get("actual_behavior") or "").strip(),
                "audio_path": meta.get("audio_path"),
                "dsp_snapshot": meta.get("dsp_snapshot"),
                "created_at": created_at,
            }
            await conn.execute(
                """
                INSERT INTO bug_tickets (
                    id, battle_run_id, severity, category, title, summary,
                    repro_curl, expected_behavior, actual_behavior,
                    audio_path, dsp_snapshot_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    bug_obj["id"],
                    bug_obj["battle_run_id"],
                    bug_obj["severity"],
                    bug_obj["category"],
                    bug_obj["title"],
                    bug_obj["summary"],
                    bug_obj["repro_curl"],
                    bug_obj["expected_behavior"],
                    bug_obj["actual_behavior"],
                    bug_obj["audio_path"],
                    json.dumps(bug_obj["dsp_snapshot"], ensure_ascii=False) if bug_obj["dsp_snapshot"] else None,
                    created_at,
                ),
            )
            existing_titles.add(title.lower())
            created_bugs.append(bug_obj)
        await conn.commit()
    finally:
        await conn.close()

    msg = (
        f"Created {len(created_bugs)} new bug ticket(s) from {len(notes_payload)} note(s)."
        if created_bugs
        else f"Scanned {len(notes_payload)} note(s) — all genuine bugs are already logged in BUG DOSSIER."
    )
    return {
        "created_count": len(created_bugs),
        "created_bugs": created_bugs,
        "scanned_notes": len(notes_payload),
        "model": model,
        "latency_ms": total_ms,
        "message": msg,
    }
