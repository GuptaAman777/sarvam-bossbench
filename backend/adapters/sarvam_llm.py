from __future__ import annotations

import random
import re
import time
import uuid
from typing import Any

import httpx

from backend.adapters.base import parse_json_safe, sanitize_headers
from backend.config import Settings
from backend.core.cache import CacheAndLedger, compute_cache_key

_TIER_SPECS: dict[int, dict[str, Any]] = {
    1: {
        "label": "Tier 1 — Clean & Simple",
        "max_chars": 115,
        "guidance": (
            "DIFFICULTY TIER 1 (CLEAN): Write ONE short, clean, natural sentence (under ~110 chars, easy ~5-8s speech). "
            "Include only 1-2 simple target elements (no dense overload, no extreme chaos)."
        ),
    },
    2: {
        "label": "Tier 2 — Realistic Indian Chaos",
        "max_chars": 195,
        "guidance": (
            "DIFFICULTY TIER 2 (REALISTIC CHAOS): Write 1-2 realistic, moderately tricky sentences (under ~190 chars, ~10-16s speech). "
            "Combine natural mid-sentence complexity, multiple target entities/tags, or punctuation pauses."
        ),
    },
    3: {
        "label": "Tier 3 — Adversarial Limit-Break",
        "max_chars": 300,
        "guidance": (
            "DIFFICULTY TIER 3 (ADVERSARIAL): Write a high-difficulty stress-test utterance pushing edge cases to the limit "
            "(dense entities, rapid switches/mood whiplash, rare tags, or punctuation traps), staying concise enough to speak under ~26 seconds."
        ),
    },
}

CHAOS_PRESETS: dict[str, dict[str, str]] = {
    "code_mix": {
        "label": "Mixed Scripts + Slang",
        "instruction": (
            "Write ONE natural, tricky 1-2 sentence Indian code-mixed utterance blending the target language's "
            "native script, Romanized words, English tech/brand acronyms (like GPU, API, UPI, IRCTC, AWS, OAuth), "
            "and colloquial pacing."
        ),
    },
    "numbers_codes": {
        "label": "Numbers / OTP / IFSC",
        "instruction": (
            "Write ONE tricky 1-2 sentence Indian banking/travel/support line packed with exact numbers: "
            "lakh/crore ₹ currency with paise decimals, 24h time, a phone number, a UPI handle, an IFSC code, "
            "and a leading-zero OTP."
        ),
    },
    "expressive_tags": {
        "label": "Pro Emotion & Sound Tags",
        "instruction": (
            "Write ONE dramatic 2-3 sentence mini-scene using ONLY bulbul:v4-pro's valid English tags: "
            "emotions <happy>, <sad>, <angry>, <fear>, <confused>, <lust>, <whisper>, <shout> (closable like </whisper>) "
            "and inline sounds [LAUGH], [CRY], [SIGH], [COUGH] (never closed). Use rapid mood shifts."
        ),
    },
    "code_tech": {
        "label": "Spoken Code & DevOps",
        "instruction": (
            "Write ONE short, messy developer/on-call line containing real inline code syntax, CLI flags, "
            "HTTP status codes, a Python/JS/Rust snippet or JSON key-value, camelCase/snake_case identifiers, "
            "mixed with brief Indian English or Hindi commentary."
        ),
    },
    "adversarial_weird": {
        "label": "Punctuation / Emoji / URL",
        "instruction": (
            "Write ONE adversarial TTS torture line combining ellipses (...), em-dashes (—), ALL-CAPS emphasis, "
            "a short URL with query params, quoted words, 1-2 emojis, abbreviations, and tricky homographs."
        ),
    },
    "random": {
        "label": "Wild Random Chaos",
        "instruction": (
            "Invent a completely unexpected, creative 1-2 sentence TTS stress-test line mixing any combination of "
            "code snippets, Indian scripts, brand names, weird punctuation, currency/IDs, and 1-2 valid tags "
            "from <happy>/<whisper>/<shout>/<fear>/<confused>/[LAUGH]/[SIGH]."
        ),
    },
}

_MOCK_SAMPLES: dict[str, list[str]] = {
    "code_mix": [
        "भाई, Kubernetes pod में OOMKilled error आ रहा है—please Redis cache flush करो और Slack पर Grafana screenshot भेज दो!",
    ],
    "numbers_codes": [
        "Sir, txn #TXN009482 ₹2,34,567.80 failed at 19:05; call 98110-44556, UPI dev.qa@okicici, IFSC HDFC0004321, OTP 007412.",
    ],
    "expressive_tags": [
        "<whisper>Did you hear that server beep?</whisper> <confused>Wait... prod just went 502?</confused> <shout>Rollback NOW! [SIGH]</shout>",
    ],
    "code_tech": [
        "अरे यार, `const res = await fetch('/v2/users?id=42')` returns HTTP 422—check `snake_case_flag` in config.toml!",
    ],
    "adversarial_weird": [
        "WAIT... seriously?! 🚀🔥 See https://sarvam.ai/v4?beta=1&ok=true — \"zero bugs\" (99.9% uptime)!!",
    ],
}


def _clean_output(text: str, max_chars: int = 480, *, strip_ssml: bool = True) -> str:
    s = (text or "").strip()
    # Strip surrounding markdown code fences or outer quotes if LLM adds them
    s = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", s).strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in {'"', "'"}:
        s = s[1:-1].strip()
    if strip_ssml:
        # Remove unsupported SSML/XML/HTML tags (keep ONLY bulbul:v4-pro's 12 valid tags!)
        valid_emotions = {"happy", "sad", "angry", "fear", "confused", "lust", "whisper", "shout"}
        def _keep_valid_angle(m: re.Match[str]) -> str:
            tag_name = m.group(1).lower()
            return m.group(0) if tag_name in valid_emotions else " "
        s = re.sub(r"</?([a-zA-Z][a-zA-Z0-9_:-]*)(?:\s[^>]*)?/?>", _keep_valid_angle, s)
        # Collapse any runaway repeated tokens like "<break .../> <break .../>"
        s = re.sub(r"(\[[^\]]+\])(?:\s*\1){2,}", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > max_chars:
        s = s[:max_chars].rsplit(" ", 1)[0].strip()
    return s


class SarvamLLMGenerator:
    """Raw HTTP adapter for POST /v2/chat/completions (sarvam-105b / sarvam-105b-conversations)."""

    def __init__(self, settings: Settings, cache: CacheAndLedger) -> None:
        self.settings = settings
        self.cache = cache

    async def generate_chaos_prompt(
        self,
        *,
        chaos_type: str = "random",
        language_code: str = "hi-IN",
        chaos_tier: int | None = None,
        boss_name: str | None = None,
        custom_hint: str = "",
        model: str | None = None,
        temperature: float = 0.9,
        max_chars: int = 420,
    ) -> dict[str, Any]:
        selected_type = chaos_type if chaos_type in CHAOS_PRESETS else "random"
        effective_preset = (
            random.choice([k for k in CHAOS_PRESETS if k != "random"])
            if selected_type == "random"
            else selected_type
        )
        preset_info = CHAOS_PRESETS[effective_preset]
        tier_spec = _TIER_SPECS.get(chaos_tier) if chaos_tier in _TIER_SPECS else None
        effective_max_chars = (
            min(max_chars, int(tier_spec["max_chars"]))
            if tier_spec is not None
            else max_chars
        )
        # Special case: Boss 5 Tier 1 targets micro-utterances (1-3 words)
        boss5_t1 = (selected_type == "adversarial_weird" and chaos_tier == 1)
        if boss5_t1:
            effective_max_chars = 35
        resolved_model = model or self.settings.sarvam_llm_model
        nonce = uuid.uuid4().hex[:8]
        endpoint = "/v2/chat/completions"
        is_mock = self.settings.dry_run

        system_msg = (
            "You generate short adversarial test prompts to stress-test an Indian text-to-speech model "
            "(bulbul:v4-pro, hard limit 500 characters including tags). "
            "Output ONLY the raw utterance text to be spoken — no intro, no explanation, no bullet points, "
            "no surrounding quotes, no markdown fences. "
            "STRICT RULE: NEVER emit SSML, XML, or HTML tags such as <speak>, </speak>, <break/>, <lang>, "
            "<roman>, <amazon:...>, <python>, or <rust> — Bulbul reads them literally as 'less than ... greater than'. "
            "The ONLY angle/bracket tags allowed are bulbul:v4-pro's 12 official tags: "
            "<happy>, <sad>, <angry>, <fear>, <confused>, <lust>, <whisper>, <shout> (and closing forms like </whisper>), "
            "plus [LAUGH], [CRY], [SIGH], [COUGH] (never closed)."
        )
        user_parts = [
            f"Target language_code: {language_code}.",
        ]
        if boss_name:
            user_parts.append(f"Arena context: {boss_name}.")
        user_parts.append(f"Category ({preset_info['label']}): {preset_info['instruction']}")
        if boss5_t1:
            user_parts.append(
                "DIFFICULTY TIER 1 (MICRO UTTERANCE): Output ONLY 1-3 words (e.g., a crisp confirmation, short currency amount, or quick question) to test short-clip cutoff/drag."
            )
        elif tier_spec:
            user_parts.append(str(tier_spec["guidance"]))
        user_parts.append(f"Keep strictly under {effective_max_chars} characters total (including any tags/code).")
        user_parts.append(f"Creativity seed: {nonce}.")
        if custom_hint.strip():
            user_parts.append(f"User direction: {custom_hint.strip()}")

        payload: dict[str, Any] = {
            "model": resolved_model,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": " ".join(user_parts)},
            ],
            "temperature": max(0.0, min(2.0, float(temperature))),
            "top_p": 0.95,
            "max_tokens": 1200 if resolved_model == "sarvam-105b" else 300,
        }
        if resolved_model == "sarvam-105b":
            # Keep reasoning brief so message.content populates reliably on /v2
            payload["reasoning_effort"] = "low"
        elif resolved_model.startswith("deepseek"):
            payload["reasoning_effort"] = "none"

        cache_key = compute_cache_key(endpoint, resolved_model, payload, is_mock=is_mock)

        if is_mock:
            sample = random.choice(_MOCK_SAMPLES.get(effective_preset, _MOCK_SAMPLES["code_mix"]))
            if custom_hint.strip():
                sample = _clean_output(f"{sample} [{custom_hint.strip()[:40]}]", max_chars=effective_max_chars, strip_ssml=True)
            else:
                sample = _clean_output(sample, max_chars=effective_max_chars, strip_ssml=True)
            entry = await self.cache.store(
                cache_key=cache_key,
                product="llm",
                model=resolved_model,
                endpoint=endpoint,
                request_json=payload,
                response_status=200,
                response_headers={"x-bossbench-mock": "true"},
                response_meta={"text": sample, "preset": effective_preset, "mock": True},
                ttfa_ms=190.0,
                total_latency_ms=220.0,
                is_mock=True,
                persist_cache=False,
            )
            return {
                "text": sample,
                "model": resolved_model,
                "chaos_type": selected_type,
                "effective_preset": effective_preset,
                "language_code": language_code,
                "char_count": len(sample),
                "latency_ms": entry.total_latency_ms,
                "request_id": None,
                "usage": {"prompt_tokens": 90, "completion_tokens": 45},
                "dry_run": True,
            }

        await self.cache.assert_budget_available()

        url = f"{self.settings.sarvam_base_url.rstrip('/')}{endpoint}"
        headers = {
            "api-subscription-key": self.settings.sarvam_api_key,
            "Content-Type": "application/json",
        }
        t0 = time.perf_counter()
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
        total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        parsed = parse_json_safe(resp.content)

        generated = ""
        if resp.status_code == 200:
            choices = parsed.get("choices") or []
            if choices:
                msg = (choices[0].get("message") or {})
                strip_ssml = effective_preset != "adversarial_weird"
                generated = _clean_output(str(msg.get("content") or ""), max_chars=effective_max_chars, strip_ssml=strip_ssml)

        await self.cache.store(
            cache_key=cache_key,
            product="llm",
            model=resolved_model,
            endpoint=endpoint,
            request_json=payload,
            response_status=resp.status_code,
            response_headers=sanitize_headers(dict(resp.headers)),
            response_meta={
                "request_id": parsed.get("id") or resp.headers.get("x-request-id"),
                "preset": effective_preset,
                "usage": parsed.get("usage"),
                "error": parsed.get("error") if resp.status_code >= 400 else None,
            },
            ttfa_ms=total_ms,
            total_latency_ms=total_ms,
            is_mock=False,
            persist_cache=False,
        )

        if resp.status_code >= 400:
            err_msg = parsed.get("error") or parsed.get("detail") or parsed
            raise RuntimeError(f"Sarvam 105B HTTP {resp.status_code}: {err_msg}")
        if not generated:
            raise RuntimeError("Sarvam 105B returned an empty prompt.")

        return {
            "text": generated,
            "model": resolved_model,
            "chaos_type": selected_type,
            "effective_preset": effective_preset,
            "language_code": language_code,
            "char_count": len(generated),
            "latency_ms": total_ms,
            "request_id": parsed.get("id") or resp.headers.get("x-request-id"),
            "usage": parsed.get("usage"),
            "dry_run": False,
        }
