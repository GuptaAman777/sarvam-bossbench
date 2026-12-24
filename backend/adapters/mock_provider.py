from __future__ import annotations

import hashlib
import io
import re
import wave
from typing import Any

import numpy as np

KNOWN_EMOTION_TAGS = {
    "happy", "sad", "angry", "fear", "confused", "lust", "whisper", "shout"
}
KNOWN_SOUND_TAGS = {"LAUGH", "CRY", "SIGH", "COUGH"}

_TAG_RE = re.compile(r"</?([a-zA-Z_]+)>|\[([A-Za-z_/-]+)\]")


def _seed_int(text: str) -> int:
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)


def strip_known_tags(text: str) -> tuple[str, list[str]]:
    """Strip valid bulbul:v4-pro tags and return (spoken_text, unknown_tags)."""
    unknown: list[str] = []

    def _repl(match: re.Match[str]) -> str:
        angle = match.group(1)
        bracket = match.group(2)
        if angle is not None:
            if angle.lower() in KNOWN_EMOTION_TAGS:
                return " "
            unknown.append(match.group(0))
            return f" {angle} "
        if bracket is not None:
            if bracket in KNOWN_SOUND_TAGS:
                return " "
            unknown.append(match.group(0))
            return f" {bracket} "
        return match.group(0)

    cleaned = _TAG_RE.sub(_repl, text)
    return re.sub(r"\s+", " ", cleaned).strip(), unknown


def synthesize_wav_bytes(
    *,
    duration_sec: float,
    sample_rate: int = 22050,
    base_freq_hz: float = 190.0,
    seed: int = 42,
    inject_clipping: bool = False,
    inject_cutoff: bool = False,
    inject_dead_air: bool = False,
    amplitude: float = 0.52,
    leading_silence_sec: float = 0.08,
    trailing_silence_sec: float = 0.14,
) -> bytes:
    """Create a deterministic 16-bit PCM mono WAV with speech-like amplitude envelope."""
    rng = np.random.default_rng(seed)
    total_samples = max(int(duration_sec * sample_rate), 1)
    t = np.arange(total_samples, dtype=np.float32) / float(sample_rate)

    # Formant-ish harmonic stack + subtle syllable modulation
    f0 = base_freq_hz * (1.0 + 0.08 * np.sin(2.0 * np.pi * 1.4 * t))
    phase = 2.0 * np.pi * np.cumsum(f0) / float(sample_rate)
    carrier = (
        0.55 * np.sin(phase)
        + 0.25 * np.sin(2.0 * phase + 0.3)
        + 0.12 * np.sin(3.0 * phase + 0.8)
        + 0.05 * rng.normal(0.0, 1.0, size=total_samples).astype(np.float32)
    )

    syllable_env = 0.45 + 0.55 * np.abs(np.sin(2.0 * np.pi * 3.8 * t + 0.2))
    sig = carrier * syllable_env * amplitude

    lead_n = min(int(leading_silence_sec * sample_rate), total_samples // 3)
    trail_n = 0 if inject_cutoff else min(int(trailing_silence_sec * sample_rate), total_samples // 3)

    if lead_n > 0:
        sig[:lead_n] = 0.0
    if trail_n > 0:
        sig[-trail_n:] = 0.0
        fade_n = min(int(0.03 * sample_rate), total_samples - lead_n - trail_n)
        if fade_n > 0:
            sig[total_samples - trail_n - fade_n : total_samples - trail_n] *= np.linspace(
                1.0, 0.0, fade_n, dtype=np.float32
            )

    if inject_dead_air and total_samples > int(2.2 * sample_rate):
        mid = total_samples // 2
        gap_half = int(0.85 * sample_rate)  # 1.7s internal dead air
        sig[max(lead_n, mid - gap_half) : min(total_samples - trail_n, mid + gap_half)] = 0.0

    if inject_clipping and total_samples > 100:
        start = min(max(lead_n + 200, total_samples // 3), total_samples - 60)
        sig[start : start + 24] = 1.0
        sig[start + 24 : start + 48] = -1.0

    if inject_cutoff:
        tail_n = min(int(0.05 * sample_rate), total_samples)
        sig[-tail_n:] = 0.72 * np.sin(2.0 * np.pi * 240.0 * t[-tail_n:])

    pcm = np.clip(sig, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()


def mock_tts(
    *,
    model: str,
    payload: dict[str, Any],
    use_stream: bool = False,
) -> dict[str, Any]:
    """Deterministic zero-credit mock for bulbul:v4-pro / bulbul:v4-flash / bulbul:v3."""
    text = str(payload.get("text", ""))
    sr = int(payload.get("speech_sample_rate") or 22050)
    pace = float(payload.get("pace") or 1.0)
    seed = _seed_int(f"{model}|{text}|{payload.get('speaker', '')}|{pace}")

    spoken_text, unknown_tags = strip_known_tags(text)
    is_beta = model == "bulbul:v4-pro"

    # Simulate realistic Sarvam char-length validation on bulbul:v4-pro
    if is_beta and len(text) > 500:
        return {
            "status_code": 400,
            "headers": {"content-type": "application/json", "x-bossbench-mock": "true"},
            "meta": {
                "error": {
                    "code": "invalid_request_error",
                    "message": f"text length {len(text)} exceeds max 500 characters for bulbul:v4-pro",
                    "request_id": f"mock_{seed:08x}",
                }
            },
            "audio_bytes": None,
            "audio_ext": "wav",
            "ttfa_ms": 48.0,
            "total_latency_ms": 52.0,
        }

    # Estimate duration (~14 chars/sec adjusted by pace)
    base_dur = max(0.55, min(22.0, (max(len(spoken_text), 1) / 14.0) / max(pace, 0.5)))

    # Deterministic anomaly injection for exercising DSP detectors in DRY_RUN
    lower = text.lower()
    inject_clipping = is_beta and ("shout" in lower or "clip_test" in lower or "🔥" in text)
    inject_cutoff = is_beta and (len(text) > 430 or len(spoken_text) <= 5 or "cutoff_test" in lower)
    inject_dead_air = (not is_beta) and ("..." in text and len(spoken_text) > 90)

    if is_beta and inject_cutoff and len(spoken_text) <= 5:
        base_dur = 0.28

    audio_bytes = synthesize_wav_bytes(
        duration_sec=base_dur,
        sample_rate=sr,
        base_freq_hz=205.0 if is_beta else 172.0,
        seed=seed,
        inject_clipping=inject_clipping,
        inject_cutoff=inject_cutoff,
        inject_dead_air=inject_dead_air,
        leading_silence_sec=0.06 if is_beta else 0.11,
        trailing_silence_sec=0.12 if is_beta else 0.18,
    )

    ttfa_ms = round((420.0 if use_stream else 890.0) + (seed % 260) if is_beta else (260.0 if use_stream else 540.0) + (seed % 180), 1)
    total_ms = round(ttfa_ms + (base_dur * (115.0 if is_beta else 80.0)), 1)

    warnings: list[str] = []
    if is_beta and unknown_tags:
        warnings.append(f"Unsupported or unknown tags may be spoken aloud: {', '.join(unknown_tags)}")
    if is_beta and len(text) > 450:
        warnings.append("Text approaches 500-character limit; quality check skipped for final chunk (mock).")

    headers = {
        "content-type": "audio/wav" if use_stream else "application/json",
        "x-request-id": f"mock_{seed:08x}",
        "x-bossbench-mock": "true",
    }
    if use_stream and warnings:
        import json
        headers["x-tts-warnings"] = json.dumps(warnings)

    meta: dict[str, Any] = {
        "request_id": f"mock_{seed:08x}",
        "warnings": warnings,
        "codec": payload.get("output_audio_codec") or "wav",
        "sample_rate": sr,
        "char_count": len(text),
        "unknown_tags": unknown_tags,
        "mock": True,
    }

    return {
        "status_code": 200,
        "headers": headers,
        "meta": meta,
        "audio_bytes": audio_bytes,
        "audio_ext": "wav",
        "ttfa_ms": ttfa_ms,
        "total_latency_ms": total_ms,
    }


def mock_stt(
    *,
    model: str,
    original_text: str,
    tts_model: str,
    mode: str = "codemix",
    language_code: str | None = None,
) -> dict[str, Any]:
    """Deterministic mock Saaras v4 transcript simulating realistic round-trip errors."""
    spoken, unknown_tags = strip_known_tags(original_text)
    words = spoken.split()
    seed = _seed_int(f"stt|{tts_model}|{original_text}|{mode}")
    is_beta = tts_model == "bulbul:v4-pro"

    # Lightly mutate a word/digit on tricky prompts so diffs & entity checks are testable
    out_words = list(words)
    if len(out_words) > 6 and not is_beta and (seed % 3 == 0):
        # Baseline occasionally swaps a Hindi/number token
        for i, w in enumerate(out_words):
            if any(ch.isdigit() for ch in w):
                out_words[i] = re.sub(r"\d", lambda m: str((int(m.group(0)) + 1) % 10), w, count=1)
                break
    elif len(out_words) > 10 and is_beta and ("004912" in original_text or "12301" in original_text):
        # Simulate one subtle digit mutation on dense Boss 2 Tier 3 prompt
        for i, w in enumerate(out_words):
            if "004912" in w:
                out_words[i] = w.replace("004912", "04912")
                break
    elif len(out_words) > 5 and is_beta and unknown_tags:
        # Unknown tags stay leaked as spoken words
        pass

    transcript = " ".join(out_words)
    return {
        "status_code": 200,
        "headers": {"content-type": "application/json", "x-bossbench-mock": "true"},
        "meta": {
            "request_id": f"mock_stt_{seed:08x}",
            "transcript": transcript,
            "language_code": language_code or "hi-IN",
            "language_probability": 0.94,
            "mode": mode,
            "model": model,
            "mock": True,
        },
        "ttfa_ms": round(180.0 + (seed % 90), 1),
        "total_latency_ms": round(210.0 + (seed % 110), 1),
    }


def mock_prism(
    *,
    model: str,
    state: dict[str, Any],
    questions: dict[str, Any],
) -> dict[str, Any]:
    """Deterministic mock matching Sarvam Prism /v2/systemone exact response schema."""
    seed = _seed_int(str(state))
    beta_m = state.get("beta", {})
    base_m = state.get("baseline", {})

    beta_wer = float(beta_m.get("wer", 0.05))
    base_wer = float(base_m.get("wer", 0.08))
    beta_ent = float(beta_m.get("entity_survival_rate", 1.0))
    base_ent = float(base_m.get("entity_survival_rate", 1.0))
    beta_flags = len(beta_m.get("anomaly_flags", []))
    base_flags = len(base_m.get("anomaly_flags", []))

    beta_score = (beta_ent * 2.0) - beta_wer - (0.35 * beta_flags)
    base_score = (base_ent * 2.0) - base_wer - (0.35 * base_flags)

    if beta_flags >= 2 and base_flags >= 2:
        probs = {"BETA_BETTER": 0.12, "BASELINE_BETTER": 0.14, "TIE": 0.10, "BOTH_FAILED": 0.64}
    elif beta_score > base_score + 0.08:
        probs = {"BETA_BETTER": 0.78, "BASELINE_BETTER": 0.09, "TIE": 0.11, "BOTH_FAILED": 0.02}
    elif base_score > beta_score + 0.08:
        probs = {"BETA_BETTER": 0.11, "BASELINE_BETTER": 0.76, "TIE": 0.11, "BOTH_FAILED": 0.02}
    else:
        probs = {"BETA_BETTER": 0.34, "BASELINE_BETTER": 0.28, "TIE": 0.36, "BOTH_FAILED": 0.02}

    top_choice = max(probs, key=lambda k: probs[k])
    p_top = probs[top_choice]
    conf = round((p_top - 0.25) / (1.0 - 0.25), 4)

    answers: dict[str, Any] = {}
    for qid, qdef in questions.items():
        qtype = qdef.get("type")
        if qtype == "choice" and qid in ("improvisation_quality", "baseline_improvisation_quality"):
            m = base_m if qid == "baseline_improvisation_quality" else beta_m
            m_ent = float(m.get("entity_survival_rate", 1.0))
            m_flags = len(m.get("anomaly_flags", []))
            m_wer = float(m.get("wer", 0.0))
            if m_ent < 1.0 or m_flags > 0:
                ip = {"EXACT_MATCH": 0.05, "GOOD_IMPROVISATION": 0.15, "MINOR_DRIFT": 0.18, "HARMFUL_MUTATION": 0.62}
            elif m_wer > 0.0:
                ip = {"EXACT_MATCH": 0.12, "GOOD_IMPROVISATION": 0.72, "MINOR_DRIFT": 0.12, "HARMFUL_MUTATION": 0.04}
            else:
                ip = {"EXACT_MATCH": 0.88, "GOOD_IMPROVISATION": 0.09, "MINOR_DRIFT": 0.02, "HARMFUL_MUTATION": 0.01}
            ic = max(ip, key=lambda k: ip[k])
            answers[qid] = {
                "type": "choice",
                "choice": ic,
                "confidence": round((ip[ic] - 0.25) / 0.75, 4),
                "probabilities": ip,
            }
        elif qtype == "choice":
            answers[qid] = {
                "type": "choice",
                "choice": top_choice,
                "confidence": conf,
                "probabilities": probs,
            }
        elif qtype == "noul":
            has_risk = 0.72 if beta_flags > 0 or beta_wer > 0.25 else 0.08
            answers[qid] = {"type": "noul", "noul": has_risk}
        elif qtype == "score":
            levels = qdef.get("criteria", ["unusable", "poor", "acceptable", "good", "excellent"])
            n = len(levels)
            est = max(0.0, min(float(n - 1), (n - 1) * (0.9 - min(beta_wer, 0.7) - 0.12 * beta_flags)))
            weights = [max(0.01, 1.0 - abs(i - est) * 0.55) for i in range(n)]
            s = sum(weights)
            sprobs = {str(i): round(w / s, 4) for i, w in enumerate(weights)}
            answers[qid] = {
                "type": "score",
                "score": round(sum(i * p for i, p in enumerate(w / s for w in weights)), 3),
                "confidence": round(max(sprobs.values()), 4),
                "legend": {str(i): label for i, label in enumerate(levels)},
                "probabilities": sprobs,
            }

    return {
        "status_code": 200,
        "headers": {"content-type": "application/json", "x-bossbench-mock": "true"},
        "meta": {
            "model": model,
            "answers": answers,
            "usage": {"input_tokens": 180 + (seed % 70), "output_tokens": 0},
            "mock": True,
        },
        "ttfa_ms": 145.0,
        "total_latency_ms": round(160.0 + (seed % 65), 1),
    }
