from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from typing import Any

import httpx
import numpy as np

from backend.adapters.base import parse_json_safe, sanitize_headers
from backend.config import REPO_ROOT, Settings
from backend.core.cache import CacheAndLedger, compute_cache_key
from backend.db.database import open_db


def sanitize_secrets(text: str, api_key: str) -> str:
    """Guarantee real SARVAM_API_KEY never leaks into exported Markdown/JSON."""
    out = text or ""
    if api_key and len(api_key) >= 6:
        out = out.replace(api_key, "$SARVAM_API_KEY")
    out = re.sub(
        r'(api-subscription-key\s*:\s*)(?!\$SARVAM_API_KEY)([^\s"\']+)',
        r"\1$SARVAM_API_KEY",
        out,
        flags=re.IGNORECASE,
    )
    return out


def _safe_mean(values: list[float]) -> str:
    return f"{float(np.mean(values)):.1f}" if values else "—"


def _safe_pct(num: int, denom: int) -> str:
    return f"{(100.0 * num / denom):.1f}%" if denom > 0 else "—"


def _extract_json_block(raw: str) -> dict[str, Any] | None:
    s = (raw or "").strip()
    start = s.find("{")
    end = s.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(s[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def _parse_markdown_sections(raw: str) -> dict[str, str] | None:
    """Parse AI response using robust section markers (immune to JSON escaping issues)."""
    text = (raw or "").strip()
    if not text:
        return None
    # Strip outer code fences if present
    text = re.sub(r"^```(?:markdown|md|json)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()

    # Try JSON first if model returned JSON
    ai_json = _extract_json_block(text)
    if ai_json and any(k in ai_json for k in ("executive_summary", "boss_synthesis_markdown")):
        return {k: str(v).strip() for k, v in ai_json.items() if isinstance(v, (str, int, float))}

    # Robust delimiter parsing
    markers = {
        "executive_summary": r"\[EXECUTIVE_SUMMARY\]",
        "boss_synthesis_markdown": r"\[BOSS_SYNTHESIS\]",
        "dx_learnings_markdown": r"\[DX_LEARNINGS\]",
        "recommendations_markdown": r"\[RECOMMENDATIONS\]",
    }
    found: dict[str, tuple[int, int]] = {}
    for key, pat in markers.items():
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            found[key] = (m.start(), m.end())
    if len(found) < 2:
        return None

    ordered = sorted(found.items(), key=lambda kv: kv[1][0])
    out: dict[str, str] = {}
    for idx, (key, (_, end_pos)) in enumerate(ordered):
        next_start = ordered[idx + 1][1][0] if idx + 1 < len(ordered) else len(text)
        out[key] = text[end_pos:next_start].strip()
    return out


def _default_prose(
    *,
    beta_model: str,
    base_model: str,
    live_count: int,
    beta_human_wins: int,
    base_human_wins: int,
    human_votes_total: int,
    drift_beta_wins: int,
    drift_votes_total: int,
    prism_beta_wins: int,
    prism_base_wins: int,
    prism_total: int,
    bugs: list[dict[str, Any]],
) -> dict[str, str]:
    exec_summary = (
        f"Across **{live_count} live A/B battles**, **`{beta_model}`** won "
        f"**{beta_human_wins}/{human_votes_total}** human listening votes "
        f"({_safe_pct(beta_human_wins, human_votes_total)} vs. {base_human_wins} baseline), "
        f"**{drift_beta_wins}/{drift_votes_total}** multi-hop drift evaluations, and "
        f"**{prism_beta_wins}/{prism_total}** calibrated `sarvam-prism` judgments "
        f"({_safe_pct(prism_beta_wins, prism_total)} vs. {_safe_pct(prism_base_wins, prism_total)} baseline). "
        f"A total of **{len(bugs)} prioritized bug tickets** are documented below with sanitized reproduction cURLs."
    )
    synthesis = (
        "- **Boss 1 — Code-Mix & Script Hydra:** Clean Hinglish performs strongly; hardware/tech acronyms (`BIOS`, `FPS`) and mid-phrase numeral switching (`Gen 4`) remain areas for improvement.\n"
        "- **Boss 2 — Number & Code Guillotine:** Warm, natural prosody on currency/dates; spoken normalizations (`17:45 → 5:45`, trailing zeros) are handled gracefully. Dense banking acronyms (`IFSC SBIN`) require stricter precision.\n"
        "- **Boss 3 — Expressive Whiplash:** Strongest differentiator for `bulbul:v4-pro`, delivering convincing emotional shifts and inline sound tags compared to flatter baseline delivery.\n"
        "- **Boss 4 — Telephone Drift Loop:** `bulbul:v4-pro` maintained higher naturalness and multi-hop consistency across repeated TTS → STT loops.\n"
        "- **Boss 5 — Boundary & Burst Torture:** Clean long-form emotional continuity, with edge-case vulnerabilities on all-caps/emoji/URL openings and documented 4-request concurrency cap."
    )
    dx_notes = (
        "- **Docs vs. Live API:** Verify unsupported tag behavior (`[YAWN]` silently suppressed with empty `warnings: []` on `v4-pro`) and clarify that XML/SSML tags are read literally.\n"
        "- **Streaming Advantage:** `POST /text-to-speech/stream` (`mp3`) delivers sub-second TTFA vs. higher REST tail latency.\n"
        "- **Spoken Equivalence:** Deterministic 24h↔12h/trailing-zero checks plus symmetric `sarvam-prism` improvisation evaluation prevent false `P1_ENTITY_DROP` flags."
    )
    recs = (
        "1. Harden alphanumeric and banking acronym pronunciation (`IFSC`, `SBIN`, `BIOS`, `FPS`) and keep numeral language consistent inside English phrases.\n"
        "2. Guard against opening word hallucinations on uppercase + ellipsis + emoji + URL combinations.\n"
        "3. Emit explicit `response.warnings` entries for unsupported XML/SSML markup and reconcile `[YAWN]` handling with the documentation.\n"
        "4. Target ~`-1.0 dBFS` true-peak mastering headroom for clean downstream transcoding.\n"
        "5. Document the per-subscription concurrency limit (`4`), `~380`-char `30 s` Saaras sync REST guidance, and REST p95 latency expectations."
    )
    return {
        "executive_summary": exec_summary,
        "boss_synthesis_markdown": synthesis,
        "dx_learnings_markdown": dx_notes,
        "recommendations_markdown": recs,
    }


async def _synthesize_prose_with_sarvam(
    *,
    settings: Settings,
    model: str,
    context: dict[str, Any],
    fallback: dict[str, str],
) -> tuple[dict[str, str], str | None]:
    """Use selected Sarvam LLM to synthesize raw human notes & metrics into crisp engineering prose."""
    if model == "none":
        return fallback, "local-template"

    cache = CacheAndLedger(
        db_path=settings.db_path,
        audio_dir=settings.audio_path,
        max_live_api_calls=settings.max_live_api_calls,
    )
    if settings.dry_run:
        return fallback, f"{model} (dry-run fallback)"

    await cache.assert_budget_available()

    system_msg = (
        "You are a senior speech-AI QA engineer writing an executive engineering feedback report for the Sarvam AI team. "
        "Synthesize the provided raw human listening comments, vote counts, and bug summaries into crisp, professional, "
        "neutral engineering prose (NO profanity, NO slang, NO raw quote dumps, NO emojis). "
        "CRITICAL: Use ONLY the exact numbers, model IDs, case IDs, and ticket IDs provided in the input JSON — never invent figures.\n"
        "Output EXACTLY these 4 sections separated by the literal bracket headers below (no extra intro or JSON):\n\n"
        "[EXECUTIVE_SUMMARY]\n"
        "<2 concise paragraphs summarizing overall verdict and top 3-4 gaps.>\n\n"
        "[BOSS_SYNTHESIS]\n"
        "<Markdown bullets covering Boss 1 through Boss 5 as: - **Boss 1 — Name:** ...>\n\n"
        "[DX_LEARNINGS]\n"
        "<Markdown bullets covering 3-4 concise developer-experience / pipeline learnings.>\n\n"
        "[RECOMMENDATIONS]\n"
        "<Numbered Markdown list of 5 concrete, prioritized recommendations for Sarvam.>"
    )
    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
        ],
        "temperature": 0.3,
        "top_p": 0.9,
        "max_tokens": 8000 if model == "sarvam-105b" else 3000,
    }
    if model == "sarvam-105b":
        payload["reasoning_effort"] = "low"
    elif model.startswith("deepseek"):
        # Per GET /v2/models: DeepSeek models disable reasoning cleanly with "reasoning_effort": "none"
        payload["reasoning_effort"] = "none"

    endpoint = "/v2/chat/completions"
    url = f"{settings.sarvam_base_url.rstrip('/')}{endpoint}"
    headers = {
        "api-subscription-key": settings.sarvam_api_key,
        "Content-Type": "application/json",
    }
    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.post(url, headers=headers, json=payload)
    total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    parsed = parse_json_safe(resp.content)

    cache_key = compute_cache_key(endpoint, model, {"export_ts": round(time.time(), 1), **payload}, is_mock=False)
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
        raise RuntimeError(f"Sarvam AI report writer HTTP {resp.status_code}: {parsed.get('error') or parsed}")

    choices = parsed.get("choices") or []
    content = str(((choices[0].get("message") or {}).get("content") or "")) if choices else ""
    ai_sections = _parse_markdown_sections(content)
    if not ai_sections:
        return fallback, f"{model} (parse fallback)"

    merged = {
        "executive_summary": str(ai_sections.get("executive_summary") or fallback["executive_summary"]).strip(),
        "boss_synthesis_markdown": str(ai_sections.get("boss_synthesis_markdown") or fallback["boss_synthesis_markdown"]).strip(),
        "dx_learnings_markdown": str(ai_sections.get("dx_learnings_markdown") or fallback["dx_learnings_markdown"]).strip(),
        "recommendations_markdown": str(ai_sections.get("recommendations_markdown") or fallback["recommendations_markdown"]).strip(),
    }
    return merged, f"{model} ({total_ms:.0f} ms)"


async def generate_feedback_report(
    settings: Settings,
    *,
    ai_model: str = "none",
    output_filename: str = "FEEDBACK.md",
) -> dict[str, Any]:
    conn = await open_db(settings.db_path)
    try:
        cur_runs = await conn.execute("SELECT * FROM battle_runs ORDER BY created_at DESC")
        run_rows = await cur_runs.fetchall()

        cur_bugs = await conn.execute(
            """
            SELECT * FROM bug_tickets
            ORDER BY
                CASE severity WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 WHEN 'P2' THEN 2 ELSE 3 END,
                id ASC
            """
        )
        bug_rows = await cur_bugs.fetchall()

        drift_session_rows = await (
            await conn.execute("SELECT * FROM drift_sessions ORDER BY created_at DESC LIMIT 30")
        ).fetchall()

        burst_rows = await (
            await conn.execute("SELECT * FROM burst_runs ORDER BY created_at DESC LIMIT 20")
        ).fetchall()

        audio_live_cnt = int(
            (await (await conn.execute("SELECT COUNT(*) AS cnt FROM api_cache WHERE audio_path IS NOT NULL AND is_mock=0")).fetchone())["cnt"]
        )
        audio_all_cnt = int(
            (await (await conn.execute("SELECT COUNT(*) AS cnt FROM api_cache WHERE audio_path IS NOT NULL")).fetchone())["cnt"]
        )
        live_calls_cnt = int(
            (await (await conn.execute("SELECT COUNT(*) AS cnt FROM credit_ledger WHERE event_type='live_call'")).fetchone())["cnt"]
        )
        cache_hits_cnt = int(
            (await (await conn.execute("SELECT COUNT(*) AS cnt FROM credit_ledger WHERE event_type='cache_hit'")).fetchone())["cnt"]
        )
    finally:
        await conn.close()

    all_runs = []
    for r in run_rows:
        beta_m = json.loads(r["beta_metrics_json"])
        base_m = json.loads(r["baseline_metrics_json"])
        all_runs.append(
            {
                "id": r["id"],
                "boss_id": r["boss_id"],
                "case_id": r["case_id"],
                "chaos_tier": r["chaos_tier"],
                "input_text": r["input_text"],
                "baseline": base_m,
                "beta": beta_m,
                "is_mock": bool(beta_m.get("is_mock", False)),
                "prism_verdict": json.loads(r["prism_verdict_json"]) if r["prism_verdict_json"] else None,
                "winner": r["winner"],
                "blind_human_vote": r["blind_human_vote"],
                "user_comment": (r["user_comment"] or "") if "user_comment" in r.keys() else "",
                "created_at": r["created_at"],
            }
        )

    # Prefer strictly live runs for scorecard when any live runs exist
    live_runs = [r for r in all_runs if not r["is_mock"]]
    runs = live_runs if live_runs else all_runs
    audio_count = audio_live_cnt if live_runs else audio_all_cnt

    bugs = [
        {
            "id": b["id"],
            "battle_run_id": b["battle_run_id"],
            "severity": b["severity"],
            "category": b["category"],
            "title": b["title"],
            "summary": b["summary"],
            "repro_curl": sanitize_secrets(b["repro_curl"], settings.sarvam_api_key),
            "expected_behavior": b["expected_behavior"],
            "actual_behavior": b["actual_behavior"],
            "audio_path": b["audio_path"],
            "dsp_snapshot": json.loads(b["dsp_snapshot_json"]) if b["dsp_snapshot_json"] else None,
            "created_at": b["created_at"],
        }
        for b in bug_rows
    ]

    beta_ttfa = [float(r["beta"]["dsp"]["ttfa_ms"]) for r in runs]
    base_ttfa = [float(r["baseline"]["dsp"]["ttfa_ms"]) for r in runs]
    beta_rtf = [float(r["beta"]["dsp"]["rtf"]) for r in runs]
    base_rtf = [float(r["baseline"]["dsp"]["rtf"]) for r in runs]
    beta_wer = [float(r["beta"]["text_eval"]["wer"]) * 100.0 for r in runs]
    base_wer = [float(r["baseline"]["text_eval"]["wer"]) * 100.0 for r in runs]
    beta_cer = [float(r["beta"]["text_eval"]["cer"]) * 100.0 for r in runs]
    base_cer = [float(r["baseline"]["text_eval"]["cer"]) * 100.0 for r in runs]
    beta_ent = [float(r["beta"]["text_eval"]["entity_survival_rate"]) * 100.0 for r in runs]
    base_ent = [float(r["baseline"]["text_eval"]["entity_survival_rate"]) * 100.0 for r in runs]

    beta_clips = sum(1 for r in runs if int(r["beta"]["dsp"]["clipping_count"]) > 0)
    base_clips = sum(1 for r in runs if int(r["baseline"]["dsp"]["clipping_count"]) > 0)
    beta_hot = sum(1 for r in runs if float(r["beta"]["dsp"]["peak_dbfs"]) >= -0.1)
    base_hot = sum(1 for r in runs if float(r["baseline"]["dsp"]["peak_dbfs"]) >= -0.1)
    beta_cutoffs = sum(1 for r in runs if bool(r["beta"]["dsp"]["abrupt_cutoff_flag"]))
    base_cutoffs = sum(1 for r in runs if bool(r["baseline"]["dsp"]["abrupt_cutoff_flag"]))

    human_votes = [r for r in runs if r["blind_human_vote"]]
    beta_human_wins = sum(1 for r in human_votes if r["blind_human_vote"] == "beta")
    base_human_wins = sum(1 for r in human_votes if r["blind_human_vote"] == "baseline")
    tie_human_votes = sum(1 for r in human_votes if r["blind_human_vote"] == "tie")
    both_fail_human_votes = sum(1 for r in human_votes if r["blind_human_vote"] == "both_fail")

    drift_votes = [ds for ds in drift_session_rows if ds["human_vote"]]
    drift_beta_wins = sum(1 for ds in drift_votes if ds["human_vote"] == "beta")

    prism_runs = [r for r in runs if r["prism_verdict"] and (r["prism_verdict"].get("answers") or {}).get("winner")]
    beta_prism_wins = sum(1 for r in prism_runs if r["prism_verdict"]["answers"]["winner"].get("choice") == "BETA_BETTER")
    base_prism_wins = sum(1 for r in prism_runs if r["prism_verdict"]["answers"]["winner"].get("choice") == "BASELINE_BETTER")
    both_fail_prism = sum(1 for r in prism_runs if r["prism_verdict"]["answers"]["winner"].get("choice") == "BOTH_FAILED")

    # Build compact context for Sarvam AI synthesis (ZERO raw key / ZERO audio blobs!)
    ai_context = {
        "models": {
            "beta": settings.sarvam_beta_tts_model,
            "baseline": settings.sarvam_baseline_tts_model,
            "stt": settings.sarvam_stt_model,
            "prism": settings.sarvam_prism_model,
        },
        "counts": {
            "battle_runs": len(runs),
            "drift_sessions": len(drift_session_rows),
            "burst_runs": len(burst_rows),
            "unique_audio_clips": audio_count,
            "live_api_calls": live_calls_cnt,
            "cache_hits": cache_hits_cnt,
        },
        "votes": {
            "battle_total": len(human_votes),
            "battle_beta": beta_human_wins,
            "battle_baseline": base_human_wins,
            "battle_tie": tie_human_votes,
            "battle_both_fail": both_fail_human_votes,
            "drift_total": len(drift_votes),
            "drift_beta": drift_beta_wins,
            "prism_total": len(prism_runs),
            "prism_beta": beta_prism_wins,
            "prism_baseline": base_prism_wins,
            "prism_both_fail": both_fail_prism,
        },
        "metrics": {
            "beta_mean_ttfa_ms": _safe_mean(beta_ttfa),
            "base_mean_ttfa_ms": _safe_mean(base_ttfa),
            "beta_mean_wer_pct": _safe_mean(beta_wer),
            "base_mean_wer_pct": _safe_mean(base_wer),
            "beta_mean_cer_pct": _safe_mean(beta_cer),
            "base_mean_cer_pct": _safe_mean(base_cer),
            "beta_hot_peak_pct": _safe_pct(beta_hot, len(runs)),
            "base_hot_peak_pct": _safe_pct(base_hot, len(runs)),
        },
        "human_listening_comments": [
            {
                "case_id": r["case_id"],
                "tier": r["chaos_tier"],
                "vote": r["blind_human_vote"],
                "comment": r["user_comment"].strip(),
            }
            for r in runs
            if r["user_comment"].strip()
        ]
        + [
            {
                "case_id": f"drift:{ds['case_id']}",
                "vote": ds["human_vote"],
                "comment": (ds["user_comment"] or "").strip(),
            }
            for ds in drift_session_rows
            if (ds["user_comment"] or "").strip()
        ],
        "bugs": [
            {"id": b["id"], "severity": b["severity"], "category": b["category"], "title": b["title"], "summary": b["summary"]}
            for b in bugs
        ],
    }

    fallback = _default_prose(
        beta_model=settings.sarvam_beta_tts_model,
        base_model=settings.sarvam_baseline_tts_model,
        live_count=len(runs),
        beta_human_wins=beta_human_wins,
        base_human_wins=base_human_wins,
        human_votes_total=len(human_votes),
        drift_beta_wins=drift_beta_wins,
        drift_votes_total=len(drift_votes),
        prism_beta_wins=beta_prism_wins,
        prism_base_wins=base_prism_wins,
        prism_total=len(prism_runs),
        bugs=bugs,
    )
    prose, author_label = await _synthesize_prose_with_sarvam(
        settings=settings,
        model=ai_model,
        context=ai_context,
        fallback=fallback,
    )

    now_str = datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC")
    lines: list[str] = [
        "# Sarvam BossBench — Final Engineering Evaluation & Feedback Report",
        "",
        f"**Model Under Test:** `{settings.sarvam_beta_tts_model}` (Beta) vs. `{settings.sarvam_baseline_tts_model}` (Public Baseline)  ",
        f"**Supporting Pipeline:** `{settings.sarvam_stt_model}` (Round-Trip STT) · `{settings.sarvam_prism_model}` (`POST /v2/systemone` Calibrated Judge) · `sarvam-105b-conversations` (`POST /v2/chat/completions` Prompt Generator)  ",
        f"**Generated:** {now_str} · **Report Writer:** `{author_label}`  ",
        f"**Campaign Scope:** **{len(runs)} {'live' if live_runs else 'mock'} A/B battles**, **{len(drift_session_rows)} multi-hop drift sessions**, **{len(burst_rows)} burst runs**, **{audio_count} unique audio clips**, **{live_calls_cnt} live API calls** (`{cache_hits_cnt}` cache hits saved).",
        "",
        "---",
        "",
        "## Executive Summary",
        "",
        prose["executive_summary"],
        "",
        "---",
        "",
        f"## 1. Quantitative Scorecard ({len(runs)} {'Live' if live_runs else 'Mock'} A/B Battles)",
        "",
        f"| Metric | `{settings.sarvam_beta_tts_model}` (Beta) | `{settings.sarvam_baseline_tts_model}` (Baseline) |",
        "| --- | ---: | ---: |",
        f"| Human Battle Votes (`n={len(human_votes)}`) | {beta_human_wins} ({_safe_pct(beta_human_wins, len(human_votes))}) | {base_human_wins} ({_safe_pct(base_human_wins, len(human_votes))}) |",
        f"| Human Ties / Both-Fail Votes | {tie_human_votes} / {both_fail_human_votes} | {tie_human_votes} / {both_fail_human_votes} |",
        f"| Human Drift Loop Votes (`n={len(drift_votes)}`) | {drift_beta_wins} ({_safe_pct(drift_beta_wins, len(drift_votes))}) | {len(drift_votes) - drift_beta_wins} |",
        f"| Prism Judge Win % (`n={len(prism_runs)}`, `both_fail={both_fail_prism}`) | {beta_prism_wins} ({_safe_pct(beta_prism_wins, len(prism_runs))}) | {base_prism_wins} ({_safe_pct(base_prism_wins, len(prism_runs))}) |",
        f"| Mean TTFA (ms) | {_safe_mean(beta_ttfa)} | {_safe_mean(base_ttfa)} |",
        f"| p50 / p95 TTFA (ms) | {f'{np.percentile(beta_ttfa, 50):.0f} / {np.percentile(beta_ttfa, 95):.0f}' if beta_ttfa else '—'} | {f'{np.percentile(base_ttfa, 50):.0f} / {np.percentile(base_ttfa, 95):.0f}' if base_ttfa else '—'} |",
        f"| Mean RTF | {f'{float(np.mean(beta_rtf)):.2f}' if beta_rtf else '—'} | {f'{float(np.mean(base_rtf)):.2f}' if base_rtf else '—'} |",
        f"| Mean WER (%) | {_safe_mean(beta_wer)} | {_safe_mean(base_wer)} |",
        f"| Mean CER (%) | {_safe_mean(beta_cer)} | {_safe_mean(base_cer)} |",
        f"| Mean Entity Survival (%) | {_safe_mean(beta_ent)} | {_safe_mean(base_ent)} |",
        f"| Sample-Level Clipping Rate | {_safe_pct(beta_clips, len(runs))} | {_safe_pct(base_clips, len(runs))} |",
        f"| Hot Peak (`>= -0.1 dBFS`) | {beta_hot} / {len(runs)} ({_safe_pct(beta_hot, len(runs))}) | {base_hot} / {len(runs)} ({_safe_pct(base_hot, len(runs))}) |",
        f"| Abrupt Tail Cutoff Rate | {_safe_pct(beta_cutoffs, len(runs))} | {_safe_pct(base_cutoffs, len(runs))} |",
        "",
        "---",
        "",
        "## 2. Qualitative Synthesis by Boss Category",
        "",
        prose["boss_synthesis_markdown"],
        "",
        "---",
        "",
        "## 3. Prioritized Bug & Regression Tickets (`P0` → `P3`)",
        "",
    ]

    if not bugs:
        lines.append("_No bug tickets logged yet._")
    else:
        for b in bugs:
            lines.extend(
                [
                    f"### [{b['severity']}] `{b['id']}` — {b['title']}",
                    f"- **Category:** {b['category']} · **Battle:** `{b['battle_run_id'] or 'N/A'}` · **Artifact:** `{b['audio_path'] or 'N/A'}`",
                    f"- **Summary:** {b['summary'] or '—'}",
                    f"- **Expected:** {b['expected_behavior'] or '—'}",
                    f"- **Actual:** {b['actual_behavior'] or '—'}",
                    "",
                    "```bash",
                    b["repro_curl"] or "# No curl snippet attached",
                    "```",
                    "",
                ]
            )

    lines.extend(
        [
            "---",
            "",
            "## 4. Developer Experience & Harness Learnings",
            "",
            prose["dx_learnings_markdown"],
            "",
            "---",
            "",
            "## 5. Actionable Recommendations for the Sarvam Team",
            "",
            prose["recommendations_markdown"],
            "",
        ]
    )

    markdown = sanitize_secrets("\n".join(lines), settings.sarvam_api_key)
    safe_filename = "FEEDBACK_EXPORT.md" if output_filename == "FEEDBACK_EXPORT.md" else "FEEDBACK.md"
    out_path = REPO_ROOT / safe_filename
    out_path.write_text(markdown, encoding="utf-8")

    bundle = {
        "generated_at": now_str,
        "report_writer": author_label,
        "dry_run": settings.dry_run,
        "models": ai_context["models"],
        "counts": ai_context["counts"],
        "votes": ai_context["votes"],
        "bugs": bugs,
    }
    settings.triage_bundle_path.parent.mkdir(parents=True, exist_ok=True)
    settings.triage_bundle_path.write_text(
        sanitize_secrets(json.dumps(bundle, ensure_ascii=False, indent=2), settings.sarvam_api_key),
        encoding="utf-8",
    )

    return {
        "feedback_path": str(out_path),
        "filename": safe_filename,
        "report_writer": author_label,
        "triage_bundle_path": str(settings.triage_bundle_path),
        "markdown": markdown,
        "bundle": bundle,
    }
