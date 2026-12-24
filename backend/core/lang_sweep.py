from __future__ import annotations

import asyncio
import json
import random
import re
import time
from pathlib import Path
from typing import Any

import httpx

from backend.adapters.base import parse_json_safe, sanitize_headers
from backend.analysis.scorer import pick_battle_winner
from backend.analysis.text_eval import strip_tts_control_tags
from backend.config import REPO_ROOT, Settings
from backend.core.cache import BudgetExceededError, CacheAndLedger, compute_cache_key, utc_now_iso
from backend.core.runner import BossBenchRunner
from backend.db.database import open_db
from backend.export.report_generator import sanitize_secrets

LANG_SWEEP_FIXTURES = REPO_ROOT / "backend" / "fixtures" / "lang_sweep.json"

_RANDOM_SWEEP_THEMES = [
    "Late train platform announcement with train number and delay minutes",
    "Food delivery rider calling about a wrong spice level and refund amount",
    "Excited cricket last-over commentary with score and runs needed",
    "Doctor's clinic reminder with appointment time and token number",
    "UPI payment failure troubleshooting during festival shopping sale",
    "Weather alert warning about heavy rain and flight reschedule time",
    "IT helpdesk call mentioning HTTP 502 error, Wi-Fi reset, and ticket ID",
]

LANG_SWEEP_PRESETS: dict[str, dict[str, Any]] = {
    "order_default": {
        "label": "Order + ₹1,250 (Default)",
        "description": "Original 11-language order confirmation baseline",
    },
    "tech_codemix": {
        "label": "Tech / Code-Mix (API · 404 · UPI)",
        "description": "Native script blended with English tech terms & error code",
        "invariants": ["404", "UPI"],
        "texts": {
            "hi-IN": "अरे भाई, production API पर HTTP 404 आ रहा है, UPI webhook अभी retry करो!",
            "en-IN": "Hey, the production API is returning HTTP 404—please retry the UPI webhook now!",
            "bn-IN": "দাদা, production API-তে HTTP 404 আসছে, দয়া করে UPI webhook টা আবার retry করো!",
            "ta-IN": "மச்சான், production API-ல் HTTP 404 வருகிறது, UPI webhook-ஐ உடனே retry பண்ணு!",
            "te-IN": "అన్నా, production API లో HTTP 404 వస్తోంది, దయచేసి UPI webhook ని retry చేయండి!",
            "gu-IN": "ભાઈ, production API પર HTTP 404 આવે છે, જલ્દી UPI webhook retry કરો!",
            "kn-IN": "ಗುರು, production API ನಲ್ಲಿ HTTP 404 ಬರುತ್ತಿದೆ, ದಯವಿಟ್ಟು UPI webhook retry ಮಾಡಿ!",
            "ml-IN": "ചേട്ടാ, production API-ൽ HTTP 404 വരുന്നുണ്ട്, ദയവായി UPI webhook retry ചെയ്യൂ!",
            "mr-IN": "अरे मित्रा, production API वर HTTP 404 येतोय, लगेच UPI webhook retry कर!",
            "pa-IN": "ਵੀਰੇ, production API ਤੇ HTTP 404 ਆ ਰਿਹਾ ਹੈ, ਕਿਰਪਾ ਕਰਕੇ UPI webhook retry ਕਰੋ!",
            "od-IN": "ଭାଇ, production API ରେ HTTP 404 ଆସୁଛି, ଦୟାକରି UPI webhook retry କର!",
        },
    },
    "banking_otp": {
        "label": "Banking / OTP / 24h Time",
        "description": "High-precision ₹14,500, 18:30 time & leading-zero OTP 004912",
        "invariants": ["14500", "18:30", "004912"],
        "texts": {
            "hi-IN": "₹14,500 का भुगतान 18:30 बजे तक करें। आपका गुप्त OTP 004912 है।",
            "en-IN": "Please complete your payment of ₹14,500 by 18:30. Your secret OTP is 004912.",
            "bn-IN": "18:30 টার মধ্যে ₹14,500 পেমেন্ট সম্পন্ন করুন। আপনার গোপন OTP হল 004912।",
            "ta-IN": "18:30 மணிக்குள் ₹14,500 கட்டணத்தை செலுத்தவும். உங்கள் OTP எண் 004912.",
            "te-IN": "18:30 గంటలలోపు ₹14,500 చెల్లించండి. మీ రహస్య OTP సంఖ్య 004912.",
            "gu-IN": "18:30 વાગ્યા સુધીમાં ₹14,500 ચૂકવો. તમારો ગુપ્ત OTP 004912 છે.",
            "kn-IN": "18:30 ರೊಳಗೆ ₹14,500 ಪಾವತಿಸಿ. ನಿಮ್ಮ ರಹಸ್ಯ OTP ಸಂಖ್ಯೆ 004912 ಆಗಿದೆ.",
            "ml-IN": "18:30-ന് മുമ്പ് ₹14,500 അടയ്ക്കുക. നിങ്ങളുടെ രഹസ്യ OTP 004912 ആണ്.",
            "mr-IN": "18:30 वाजेपर्यंत ₹14,500 चे पेमेंट पूर्ण करा. तुमचा गुप्त OTP 004912 आहे.",
            "pa-IN": "18:30 ਵਜੇ ਤੱਕ ₹14,500 ਦੀ ਅਦਾਇਗੀ ਕਰੋ। ਤੁਹਾਡਾ ਗੁਪਤ OTP 004912 ਹੈ।",
            "od-IN": "18:30 ସୁଦ୍ଧା ₹14,500 ପେମେଣ୍ଟ କରନ୍ତୁ। ଆପଣଙ୍କ ଗୋପନୀୟ OTP ହେଉଛି 004912।",
        },
    },
    "expressive": {
        "label": "Expressive Pro Tags",
        "description": "Valid bulbul:v4-pro emotion/sound tags (stripped on baseline)",
        "invariants": [],
        "texts": {
            "hi-IN": "<whisper>सुनो, एक राज़ बताऊँ?</whisper> <happy>हम जीत गए! [LAUGH] सच में!</happy>",
            "en-IN": "<whisper>Listen, can I tell you a secret?</whisper> <happy>We actually won! [LAUGH]</happy>",
            "bn-IN": "<whisper>শোনো, একটা গোপন কথা বলি?</whisper> <happy>আমরা জিতে গেছি! [LAUGH]</happy>",
            "ta-IN": "<whisper>கேளுங்கள், ஒரு ரகசியம் சொல்லவா?</whisper> <happy>நாம் ஜெயித்துவிட்டோம்! [LAUGH]</happy>",
            "te-IN": "<whisper>వినండి, ఒక రహస్యం చెప్పనా?</whisper> <happy>మనం గెలిచాము! [LAUGH]</happy>",
            "gu-IN": "<whisper>સાંભળો, એક રહસ્ય કહું?</whisper> <happy>આપણે જીતી ગયા! [LAUGH]</happy>",
            "kn-IN": "<whisper>ಕೇಳಿ, ಒಂದು ರಹಸ್ಯ ಹೇಳಲಾ?</whisper> <happy>ನಾವು ಗೆದ್ದಿದ್ದೇವೆ! [LAUGH]</happy>",
            "ml-IN": "<whisper>കേൾക്കൂ, ഒരു രഹസ്യം പറയട്ടെ?</whisper> <happy>നമ്മൾ ജയിച്ചു! [LAUGH]</happy>",
            "mr-IN": "<whisper>ऐक, एक गुपित सांगू का?</whisper> <happy>आपण जिंकलो! [LAUGH]</happy>",
            "pa-IN": "<whisper>ਸੁਣੋ, ਇੱਕ ਰਾਜ਼ ਦੱਸਾਂ?</whisper> <happy>ਅਸੀਂ ਜਿੱਤ ਗਏ! [LAUGH]</happy>",
            "od-IN": "<whisper>ଶୁଣନ୍ତୁ, ଗୋଟିଏ ରହସ୍ୟ କହିବି?</whisper> <happy>ଆମେ ଜିତିଗଲୁ! [LAUGH]</happy>",
        },
    },
}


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
        prompt_rows = await (await conn.execute("SELECT * FROM lang_sweep_prompts")).fetchall()
    finally:
        await conn.close()

    saved_by_code = {r["language_code"]: dict(r) for r in rows}
    prompts_by_code = {r["language_code"]: dict(r) for r in prompt_rows}
    active_preset_ids = {p["preset_id"] for p in prompts_by_code.values()}
    if not active_preset_ids:
        active_preset = "order_default"
    elif len(active_preset_ids) == 1:
        active_preset = next(iter(active_preset_ids))
    else:
        active_preset = "custom"

    items: list[dict[str, Any]] = []
    for fx in fixtures:
        code = fx["language_code"]
        row = saved_by_code.get(code)
        p_row = prompts_by_code.get(code)
        active_text = p_row["text"] if p_row else fx["text"]
        active_invariants = (
            json.loads(p_row["invariants_json"]) if p_row else list(fx.get("invariants") or [])
        )
        result_obj: dict[str, Any] | None = None
        if row:
            beta_m = _sanitize_missing_audio(json.loads(row["beta_metrics_json"]))
            base_m = _sanitize_missing_audio(json.loads(row["baseline_metrics_json"]))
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
        items.append(
            {
                **fx,
                "active_text": active_text,
                "active_invariants": active_invariants,
                "active_preset": p_row["preset_id"] if p_row else "order_default",
                "result": result_obj,
            }
        )

    presets_meta = [
        {"id": pid, "label": p["label"], "description": p["description"]}
        for pid, p in LANG_SWEEP_PRESETS.items()
    ]
    return {
        "beta_model": settings.sarvam_beta_tts_model,
        "baseline_model": settings.sarvam_baseline_tts_model,
        "stt_model": settings.sarvam_stt_model,
        "default_stt_mode": "verbatim",
        "dry_run": settings.dry_run,
        "active_preset": active_preset,
        "presets": presets_meta,
        "languages": items,
    }


async def apply_lang_sweep_preset(settings: Settings, preset_id: str) -> dict[str, Any]:
    if preset_id not in LANG_SWEEP_PRESETS:
        raise ValueError(f"Unknown preset '{preset_id}'. Valid: {list(LANG_SWEEP_PRESETS)}")

    conn = await open_db(settings.db_path)
    try:
        if preset_id == "order_default":
            await conn.execute("DELETE FROM lang_sweep_prompts")
        else:
            preset = LANG_SWEEP_PRESETS[preset_id]
            invs = json.dumps(preset.get("invariants") or [], ensure_ascii=False)
            now = utc_now_iso()
            for code, txt in preset["texts"].items():
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO lang_sweep_prompts
                        (language_code, preset_id, text, invariants_json, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (code, preset_id, txt, invs, now),
                )
        await conn.commit()
    finally:
        await conn.close()
    return await get_lang_sweep_state(settings)


def _extract_numeric_invariants(text: str) -> list[str]:
    clean = strip_tts_control_tags(text)
    found = re.findall(r"\b\d[\d:,.]*\d|\b\d{2,}\b", clean)
    out: list[str] = []
    for tok in found:
        norm = tok.replace(",", "").rstrip(".")
        if norm and norm not in out:
            out.append(norm)
    return out[:6]


async def generate_lang_sweep_prompts(
    settings: Settings,
    *,
    custom_hint: str = "",
    model: str | None = None,
) -> dict[str, Any]:
    """Generate native-script TTS test prompts for ALL 11 languages in ONE LLM call."""
    fixtures = load_lang_sweep_fixtures()
    codes = [fx["language_code"] for fx in fixtures]
    hint = (custom_hint or "").strip()
    theme = hint if hint else random.choice(_RANDOM_SWEEP_THEMES)

    chosen_model = (model or settings.sarvam_llm_model or "sarvam-105b-conversations").strip()
    if chosen_model == "sarvam-105b":
        chosen_model = "sarvam-105b-conversations"

    if settings.dry_run:
        now = utc_now_iso()
        conn = await open_db(settings.db_path)
        try:
            for fx in fixtures:
                code = fx["language_code"]
                txt = f"[{theme[:42]}] {fx['text']}"
                if len(txt) > 480:
                    txt = txt[:480]
                invs = _extract_numeric_invariants(txt)
                await conn.execute(
                    """
                    INSERT OR REPLACE INTO lang_sweep_prompts
                        (language_code, preset_id, text, invariants_json, updated_at)
                    VALUES (?, 'ai_custom', ?, ?, ?)
                    """,
                    (code, txt, json.dumps(invs, ensure_ascii=False), now),
                )
            await conn.commit()
        finally:
            await conn.close()
        state = await get_lang_sweep_state(settings)
        return {
            **state,
            "model": f"{chosen_model} (dry-run)",
            "theme": theme,
            "latency_ms": 0.0,
            "generated_count": len(fixtures),
            "dry_run": True,
        }

    cache = CacheAndLedger(
        db_path=settings.db_path,
        audio_dir=settings.audio_path,
        max_live_api_calls=settings.max_live_api_calls,
    )
    await cache.assert_budget_available()

    lang_list = ", ".join(f"{fx['language_code']} ({fx['name']})" for fx in fixtures)
    system_msg = (
        "You generate a fair apples-to-apples TTS QA benchmark across all 11 Indian languages.\n"
        f"Languages: {lang_list}.\n"
        "Rules:\n"
        "- First invent ONE single concise test sentence (under 140 characters) matching the theme/instruction.\n"
        "- Then translate that EXACT SAME sentence faithfully into all 11 languages so every language tests the "
        "identical meaning, EXACT same numbers/codes/times/prices/entities (written as digits, e.g. 12301, ₹1,450, 18:30), "
        "and the exact same emotion/sound tags (if any).\n"
        "- Write each language in its NATIVE script (Latin script for en-IN; natural English tech/brand words allowed if relevant).\n"
        "- Do NOT invent different scenarios, names, or numbers for different languages.\n"
        "- Do NOT use SSML/XML tags (<speak>, <break>, <lang>). If tags fit the theme, ONLY use valid bulbul:v4-pro tags: "
        "<happy>, <sad>, <angry>, <fear>, <confused>, <whisper>, <shout>, [LAUGH], [CRY], [SIGH], [COUGH].\n"
        "- Return ONLY a valid JSON object mapping each exact BCP-47 code to its translated prompt string."
    )
    user_msg = f"Theme / instruction: {theme}\nCreate ONE sentence and translate that exact sentence into all 11 keys: {json.dumps(codes)}"

    payload: dict[str, Any] = {
        "model": chosen_model,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ],
        "temperature": 0.85,
        "max_tokens": 1600,
    }
    if chosen_model.startswith("deepseek"):
        payload["reasoning_effort"] = "none"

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

    ck = compute_cache_key(endpoint, chosen_model, {"sweep_gen_ts": round(time.time(), 1), **payload}, is_mock=False)
    await cache.store(
        cache_key=ck,
        product="llm",
        model=chosen_model,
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
        raise RuntimeError(f"Sarvam AI HTTP {resp.status_code}: {parsed.get('error') or parsed}")

    choices = parsed.get("choices") or []
    content = str(((choices[0].get("message") or {}).get("content") or "")) if choices else ""
    mapping = _extract_json_object(content)
    if not mapping:
        raise RuntimeError("AI returned invalid JSON for 11-language prompt generation. Try again.")

    now = utc_now_iso()
    generated_count = 0
    conn = await open_db(settings.db_path)
    try:
        for code in codes:
            raw_val = mapping.get(code)
            if not raw_val or not isinstance(raw_val, str):
                continue
            cleaned = re.sub(r"\s+", " ", raw_val).strip()[:480]
            if not cleaned:
                continue
            invs = _extract_numeric_invariants(cleaned)
            await conn.execute(
                """
                INSERT OR REPLACE INTO lang_sweep_prompts
                    (language_code, preset_id, text, invariants_json, updated_at)
                VALUES (?, 'ai_custom', ?, ?, ?)
                """,
                (code, cleaned, json.dumps(invs, ensure_ascii=False), now),
            )
            generated_count += 1
        await conn.commit()
    finally:
        await conn.close()

    state = await get_lang_sweep_state(settings)
    return {
        **state,
        "model": chosen_model,
        "theme": theme,
        "latency_ms": total_ms,
        "generated_count": generated_count,
        "dry_run": False,
    }


async def run_lang_sweep(
    settings: Settings,
    *,
    language_codes: list[str] | None = None,
    custom_texts: dict[str, str] | None = None,
    stt_mode: str = "verbatim",
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Run 11-language comparison sequentially (max 2 in-flight TTS calls) to avoid 429s."""
    fixtures = load_lang_sweep_fixtures()
    allowed = set(language_codes) if language_codes else None
    targets = [fx for fx in fixtures if allowed is None or fx["language_code"] in allowed]
    if not targets:
        raise ValueError("No valid language_code selected.")

    conn = await open_db(settings.db_path)
    try:
        p_rows = await (await conn.execute("SELECT * FROM lang_sweep_prompts")).fetchall()
    finally:
        await conn.close()
    prompts_by_code = {r["language_code"]: dict(r) for r in p_rows}

    runner = BossBenchRunner(settings)
    errors: list[dict[str, str]] = []
    completed: list[str] = []

    for fx in targets:
        code = fx["language_code"]
        override_txt = (custom_texts or {}).get(code)
        p_row = prompts_by_code.get(code)
        if override_txt and override_txt.strip():
            text = override_txt.strip()
            invariants = _extract_numeric_invariants(text)
        elif p_row:
            text = str(p_row["text"])
            invariants = json.loads(p_row["invariants_json"])
        else:
            text = fx["text"]
            invariants = fx.get("invariants") or []

        base_text = (
            strip_tts_control_tags(text)
            if settings.sarvam_baseline_tts_model != "bulbul:v4-pro"
            else text
        )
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
                    text_sent=base_text,
                    reference_text=text,
                    language_code=code,
                    speaker=base_speaker,
                    extra_params={},
                    stt_mode=stt_mode,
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
                    stt_mode=stt_mode,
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


def _unlink_audio_safe(audio_dir: Path, audio_path: str | None) -> bool:
    if not audio_path:
        return False
    p = Path(audio_path)
    try:
        if p.is_file() and p.resolve().parent == audio_dir.resolve():
            p.unlink()
            return True
    except OSError:
        pass
    return False


async def clear_lang_sweep_audio(settings: Settings, language_code: str) -> dict[str, Any]:
    """Delete cached audio files & api_cache entries for BOTH variants of one language sweep row."""
    conn = await open_db(settings.db_path)
    deleted_rows = 0
    cache_keys: set[str] = set()
    audio_paths: set[str] = set()
    try:
        row = await (
            await conn.execute(
                "SELECT beta_metrics_json, baseline_metrics_json FROM lang_sweep_runs WHERE language_code = ?",
                (language_code,),
            )
        ).fetchone()
        if not row:
            raise ValueError(f"No sweep run found for '{language_code}'")

        for col in ("beta_metrics_json", "baseline_metrics_json"):
            obj = json.loads(row[col])
            if obj.get("cache_key"):
                cache_keys.add(str(obj["cache_key"]))
            if obj.get("audio_path"):
                audio_paths.add(str(obj["audio_path"]))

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

    deleted_files = sum(1 for ap in audio_paths if _unlink_audio_safe(settings.audio_path, ap))
    state = await get_lang_sweep_state(settings)
    return {
        **state,
        "deleted_cache_rows": deleted_rows,
        "deleted_audio_files": deleted_files,
        "message": (
            f"Cleared both variants for {language_code} "
            f"({deleted_rows} cache entry/entries, {deleted_files} audio file(s)). Notes preserved."
        ),
    }


def _extract_json_object(raw: str) -> dict[str, Any]:
    s = (raw or "").strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.IGNORECASE).strip()
    start = s.find("{")
    end = s.rfind("}")
    if start == -1 or end <= start:
        return {}
    try:
        parsed = json.loads(s[start : end + 1])
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _deterministic_sweep_bug_draft(
    code: str,
    label: str,
    beta: dict[str, Any],
    base: dict[str, Any],
    input_text: str,
    user_comment: str,
    api_key: str,
) -> dict[str, Any]:
    beta_http = int(beta.get("http_status") or 200)
    base_http = int(base.get("http_status") or 200)
    primary = beta if (beta_http >= 400 or (beta.get("verdict") or {}).get("status") != "PASS") else base
    p_http = int(primary.get("http_status") or 200)
    p_flags = list((primary.get("verdict") or {}).get("anomaly_flags") or [])
    p_te = primary.get("text_eval") or {}
    p_dsp = primary.get("dsp") or {}
    wer_pct = round(float(p_te.get("wer") or 0.0) * 100.0, 1)
    ent_pct = round(float(p_te.get("entity_survival_rate") or 1.0) * 100.0)
    missing = list(p_te.get("missing_entities") or [])

    if p_http >= 400:
        sev = "P1"
        category = f"HTTP {p_http} Error ({code})"
        title = f"{primary.get('model')}: HTTP {p_http} on {label} ({code})"
    elif missing:
        sev = "P1"
        category = "Digit / Entity Drop"
        title = f"{primary.get('model')}: Missing entities on {label} ({code})"
    elif wer_pct >= 35:
        sev = "P2"
        category = "Multilingual Pronunciation / WER"
        title = f"{primary.get('model')}: High WER {wer_pct}% on {label} ({code})"
    else:
        sev = "P3"
        category = "Multilingual QA Anomaly"
        title = f"{primary.get('model')}: {p_flags[0] if p_flags else 'Sweep issue'} on {label} ({code})"

    err_detail = (primary.get("response_meta") or {}).get("error") or ""
    note_part = f" User note: {user_comment.strip()}" if user_comment.strip() else ""
    summary = (
        f"11-Language Sweep flagged {label} ({code}). "
        f"Beta HTTP {beta_http} (WER {round(float((beta.get('text_eval') or {}).get('wer') or 0)*100,1)}%), "
        f"Baseline HTTP {base_http} (WER {round(float((base.get('text_eval') or {}).get('wer') or 0)*100,1)}%). "
        f"Primary flags: {', '.join(p_flags) or 'none'}. Missing entities: {', '.join(missing) or 'none'}."
        f"{(' API error: ' + str(err_detail)[:180]) if err_detail else ''}{note_part}"
    ).strip()

    return {
        "battle_run_id": None,
        "severity": sev,
        "category": category,
        "title": title[:200],
        "summary": summary,
        "repro_curl": sanitize_secrets(str(primary.get("repro_curl") or ""), api_key),
        "expected_behavior": input_text,
        "actual_behavior": (
            f"HTTP {p_http} | Transcript: \"{(primary.get('stt') or {}).get('transcript', '')}\" | "
            f"WER {wer_pct}% | ENT {ent_pct}% | Flags: {', '.join(p_flags) or 'none'}"
        ),
        "audio_path": primary.get("audio_path"),
        "dsp_snapshot": {k: v for k, v in p_dsp.items() if k != "waveform_peaks"},
    }


async def ai_draft_lang_sweep_bug(
    settings: Settings,
    language_code: str,
    *,
    model: str | None = None,
) -> dict[str, Any]:
    """Use Sarvam AI to analyze a 11-Language Sweep failure/anomaly and draft a bug ticket."""
    conn = await open_db(settings.db_path)
    try:
        row = await (
            await conn.execute(
                "SELECT * FROM lang_sweep_runs WHERE language_code = ?",
                (language_code,),
            )
        ).fetchone()
    finally:
        await conn.close()

    if not row:
        raise ValueError(f"No sweep run found for '{language_code}'")

    beta = json.loads(row["beta_metrics_json"])
    base = json.loads(row["baseline_metrics_json"])
    input_text = str(row["input_text"] or "")
    label = str(row["label"] or language_code)
    user_comment = str(row["user_comment"] or "")

    fallback_draft = _deterministic_sweep_bug_draft(
        language_code, label, beta, base, input_text, user_comment, settings.sarvam_api_key
    )

    chosen_model = (model or settings.sarvam_llm_model or "sarvam-105b-conversations").strip()
    if chosen_model == "sarvam-105b":
        # Avoid reasoning_content consuming all max_tokens on JSON drafting
        chosen_model = "sarvam-105b-conversations"

    if settings.dry_run:
        return {
            "language_code": language_code,
            "model": f"{chosen_model} (dry-run)",
            "latency_ms": 0.0,
            "dry_run": True,
            "bug_draft": fallback_draft,
        }

    cache = CacheAndLedger(
        db_path=settings.db_path,
        audio_dir=settings.audio_path,
        max_live_api_calls=settings.max_live_api_calls,
    )
    await cache.assert_budget_available()

    def _compact_side(s: dict[str, Any]) -> dict[str, Any]:
        te = s.get("text_eval") or {}
        dsp = s.get("dsp") or {}
        stt = s.get("stt") or {}
        meta = s.get("response_meta") or {}
        return {
            "model": s.get("model"),
            "http_status": s.get("http_status"),
            "warnings": s.get("warnings") or [],
            "error": meta.get("error"),
            "verdict": s.get("verdict"),
            "ttfa_ms": dsp.get("ttfa_ms"),
            "duration_sec": dsp.get("duration_sec"),
            "peak_dbfs": dsp.get("peak_dbfs"),
            "abrupt_cutoff_flag": dsp.get("abrupt_cutoff_flag"),
            "dsp_flags": dsp.get("flags") or [],
            "stt_http_status": stt.get("http_status"),
            "stt_transcript": stt.get("transcript") or "",
            "wer_pct": round(float(te.get("wer") or 0.0) * 100.0, 1),
            "cer_pct": round(float(te.get("cer") or 0.0) * 100.0, 1),
            "entity_survival_pct": round(float(te.get("entity_survival_rate") or 1.0) * 100.0, 1),
            "missing_entities": te.get("missing_entities") or [],
            "leaked_tags": te.get("leaked_tags") or [],
        }

    system_msg = (
        "You are a senior TTS QA engineer reviewing a 11-Language Sweep failure on Sarvam's API. "
        "Analyze the telemetry for both Beta (bulbul:v4-pro) and Baseline and produce ONE crisp, "
        "engineering-grade bug ticket. Do not expose API keys. Return ONLY a JSON object with keys:\n"
        '{"severity":"P0|P1|P2|P3","category":"short category","title":"concise bug title",'
        '"summary":"root-cause analysis comparing beta vs baseline with key metrics",'
        '"expected_behavior":"...","actual_behavior":"...","target_side":"beta|baseline"}'
    )
    user_payload = {
        "language_code": language_code,
        "language_name": label,
        "input_text": input_text,
        "winner": row["winner"],
        "user_comment": user_comment,
        "beta": _compact_side(beta),
        "baseline": _compact_side(base),
    }

    payload: dict[str, Any] = {
        "model": chosen_model,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ],
        "temperature": 0.2,
        "max_tokens": 900,
    }
    if chosen_model.startswith("deepseek"):
        payload["reasoning_effort"] = "none"

    endpoint = "/v2/chat/completions"
    url = f"{settings.sarvam_base_url.rstrip('/')}{endpoint}"
    headers = {
        "api-subscription-key": settings.sarvam_api_key,
        "Content-Type": "application/json",
    }

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, headers=headers, json=payload)
    total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    parsed = parse_json_safe(resp.content)

    ck = compute_cache_key(endpoint, chosen_model, {"sweep_bug_ts": round(time.time(), 1), **payload}, is_mock=False)
    await cache.store(
        cache_key=ck,
        product="llm",
        model=chosen_model,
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
        raise RuntimeError(f"Sarvam AI HTTP {resp.status_code}: {parsed.get('error') or parsed}")

    choices = parsed.get("choices") or []
    content = str(((choices[0].get("message") or {}).get("content") or "")) if choices else ""
    ai_obj = _extract_json_object(content)

    if not ai_obj:
        return {
            "language_code": language_code,
            "model": chosen_model,
            "latency_ms": total_ms,
            "dry_run": False,
            "bug_draft": fallback_draft,
        }

    sev = str(ai_obj.get("severity") or fallback_draft["severity"]).upper()
    if sev not in {"P0", "P1", "P2", "P3"}:
        sev = fallback_draft["severity"]

    target_side = str(ai_obj.get("target_side") or "beta").lower()
    primary = base if target_side == "baseline" else beta
    p_dsp = primary.get("dsp") or {}

    draft = {
        "battle_run_id": None,
        "severity": sev,
        "category": str(ai_obj.get("category") or fallback_draft["category"])[:80],
        "title": str(ai_obj.get("title") or fallback_draft["title"])[:200],
        "summary": str(ai_obj.get("summary") or fallback_draft["summary"]).strip(),
        "repro_curl": sanitize_secrets(str(primary.get("repro_curl") or fallback_draft["repro_curl"]), settings.sarvam_api_key),
        "expected_behavior": str(ai_obj.get("expected_behavior") or fallback_draft["expected_behavior"]).strip(),
        "actual_behavior": str(ai_obj.get("actual_behavior") or fallback_draft["actual_behavior"]).strip(),
        "audio_path": primary.get("audio_path") or fallback_draft["audio_path"],
        "dsp_snapshot": {k: v for k, v in p_dsp.items() if k != "waveform_peaks"},
    }
    return {
        "language_code": language_code,
        "model": chosen_model,
        "latency_ms": total_ms,
        "dry_run": False,
        "bug_draft": draft,
    }
