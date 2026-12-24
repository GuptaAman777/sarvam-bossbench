from __future__ import annotations

import io
import math
import re
import wave
from typing import Any

import numpy as np

_TAG_STRIP_RE = re.compile(r"</?(?:happy|sad|angry|fear|confused|lust|whisper|shout)>|\[(?:LAUGH|CRY|SIGH|COUGH)\]", re.IGNORECASE)


def _spoken_char_count(text: str) -> int:
    cleaned = _TAG_STRIP_RE.sub(" ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return len(cleaned)


def decode_wav_mono_float32(audio_bytes: bytes) -> tuple[np.ndarray, int]:
    """Decode PCM WAV bytes into mono float32 array in [-1.0, 1.0] and sample rate."""
    if not audio_bytes:
        return np.zeros(0, dtype=np.float32), 22050

    with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if not raw or n_frames == 0:
        return np.zeros(0, dtype=np.float32), sr

    if sampwidth == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        ints = (
            b[:, 0].astype(np.int32)
            | (b[:, 1].astype(np.int32) << 8)
            | (b[:, 2].astype(np.int32) << 16)
        )
        ints = np.where(ints & 0x800000, ints - 0x1000000, ints)
        data = ints.astype(np.float32) / 8388608.0
    elif sampwidth == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")

    if n_channels > 1:
        usable = (len(data) // n_channels) * n_channels
        data = data[:usable].reshape(-1, n_channels).mean(axis=1)

    return np.clip(data, -1.0, 1.0), sr


def _dbfs(linear: float) -> float:
    return round(20.0 * math.log10(max(float(linear), 0.0) + 1e-12), 2)


def _count_clipping_runs(samples: np.ndarray, threshold: float = 0.999, min_consecutive: int = 3) -> tuple[int, list[tuple[int, int]]]:
    clipped = np.abs(samples) >= threshold
    if not np.any(clipped):
        return 0, []

    padded = np.concatenate(([False], clipped, [False]))
    changes = np.diff(padded.astype(np.int8))
    starts = np.where(changes == 1)[0]
    ends = np.where(changes == -1)[0]
    runs = [(int(s), int(e)) for s, e in zip(starts, ends) if (e - s) >= min_consecutive]
    return len(runs), runs


def _downsample_peaks(samples: np.ndarray, buckets: int = 120) -> list[float]:
    n = len(samples)
    if n == 0:
        return [0.0] * buckets
    if n < buckets:
        arr = np.abs(samples).tolist()
        return [round(float(x), 4) for x in arr] + [0.0] * (buckets - n)

    edges = np.linspace(0, n, buckets + 1, dtype=np.int64)
    peaks: list[float] = []
    abs_s = np.abs(samples)
    for i in range(buckets):
        seg = abs_s[edges[i] : max(edges[i + 1], edges[i] + 1)]
        peaks.append(round(float(np.max(seg)), 4))
    return peaks


def analyze_audio_dsp(
    *,
    audio_bytes: bytes | None,
    input_text: str,
    ttfa_ms: float,
    total_latency_ms: float,
) -> dict[str, Any]:
    """Compute deterministic acoustic DSP metrics & anomaly flags (zero API credits)."""
    anomalies: list[dict[str, Any]] = []
    flags: list[str] = []

    if not audio_bytes:
        return {
            "sample_rate": 0,
            "duration_sec": 0.0,
            "ttfa_ms": round(ttfa_ms, 1),
            "total_latency_ms": round(total_latency_ms, 1),
            "rtf": 0.0,
            "chars_per_sec": 0.0,
            "spoken_char_count": _spoken_char_count(input_text),
            "peak_dbfs": -240.0,
            "rms_dbfs": -240.0,
            "clipping_count": 0,
            "leading_silence_ms": 0.0,
            "trailing_silence_ms": 0.0,
            "max_internal_dead_air_ms": 0.0,
            "final_30ms_rms_dbfs": -240.0,
            "abrupt_cutoff_flag": False,
            "waveform_peaks": [0.0] * 120,
            "anomaly_markers": [],
            "flags": ["P0_EMPTY_AUDIO"],
            "decode_error": None,
        }

    try:
        samples, sr = decode_wav_mono_float32(audio_bytes)
    except Exception as exc:
        return {
            "sample_rate": 0,
            "duration_sec": 0.0,
            "ttfa_ms": round(ttfa_ms, 1),
            "total_latency_ms": round(total_latency_ms, 1),
            "rtf": 0.0,
            "chars_per_sec": 0.0,
            "spoken_char_count": _spoken_char_count(input_text),
            "peak_dbfs": -240.0,
            "rms_dbfs": -240.0,
            "clipping_count": 0,
            "leading_silence_ms": 0.0,
            "trailing_silence_ms": 0.0,
            "max_internal_dead_air_ms": 0.0,
            "final_30ms_rms_dbfs": -240.0,
            "abrupt_cutoff_flag": False,
            "waveform_peaks": [0.0] * 120,
            "anomaly_markers": [],
            "flags": ["P0_AUDIO_DECODE_ERROR"],
            "decode_error": str(exc),
        }

    n = len(samples)
    duration_sec = round(n / float(sr), 4) if sr > 0 else 0.0
    if n == 0 or duration_sec <= 0.0:
        flags.append("P0_EMPTY_AUDIO")
        return {
            "sample_rate": sr,
            "duration_sec": 0.0,
            "ttfa_ms": round(ttfa_ms, 1),
            "total_latency_ms": round(total_latency_ms, 1),
            "rtf": 0.0,
            "chars_per_sec": 0.0,
            "spoken_char_count": _spoken_char_count(input_text),
            "peak_dbfs": -240.0,
            "rms_dbfs": -240.0,
            "clipping_count": 0,
            "leading_silence_ms": 0.0,
            "trailing_silence_ms": 0.0,
            "max_internal_dead_air_ms": 0.0,
            "final_30ms_rms_dbfs": -240.0,
            "abrupt_cutoff_flag": False,
            "waveform_peaks": [0.0] * 120,
            "anomaly_markers": [],
            "flags": flags,
            "decode_error": None,
        }

    spoken_chars = _spoken_char_count(input_text)
    rtf = round((total_latency_ms / 1000.0) / duration_sec, 3)
    chars_per_sec = round(spoken_chars / duration_sec, 2) if spoken_chars > 0 else 0.0

    peak_lin = float(np.max(np.abs(samples)))
    rms_lin = float(np.sqrt(np.mean(samples * samples)))
    peak_dbfs = _dbfs(peak_lin)
    rms_dbfs = _dbfs(rms_lin)

    clip_count, clip_runs = _count_clipping_runs(samples, threshold=0.999, min_consecutive=3)

    # Frame-based silence analysis (10ms frames, threshold -45 dBFS)
    frame_len = max(int(0.010 * sr), 1)
    n_frames = max(n // frame_len, 1)
    trimmed = samples[: n_frames * frame_len]
    if len(trimmed) >= frame_len:
        frames = trimmed.reshape(n_frames, frame_len)
        frame_rms = np.sqrt(np.mean(frames * frames, axis=1))
        frame_dbfs = 20.0 * np.log10(frame_rms + 1e-12)
    else:
        frame_dbfs = np.array([rms_dbfs], dtype=np.float32)

    speech_mask = frame_dbfs >= -45.0
    if np.any(speech_mask):
        first_idx = int(np.argmax(speech_mask))
        last_idx = int(len(speech_mask) - 1 - np.argmax(speech_mask[::-1]))
        leading_silence_ms = round(first_idx * 10.0, 1)
        trailing_silence_ms = round((len(speech_mask) - 1 - last_idx) * 10.0, 1)

        # Internal dead air between speech start and end
        internal = ~speech_mask[first_idx : last_idx + 1]
        max_dead_frames = 0
        best_start = best_end = 0
        cur_start = None
        for idx, is_sil in enumerate(internal):
            if is_sil and cur_start is None:
                cur_start = idx
            elif not is_sil and cur_start is not None:
                if (idx - cur_start) > max_dead_frames:
                    max_dead_frames = idx - cur_start
                    best_start = first_idx + cur_start
                    best_end = first_idx + idx
                cur_start = None
        max_internal_dead_air_ms = round(max_dead_frames * 10.0, 1)
        dead_air_span = (best_start / float(n_frames), best_end / float(n_frames)) if max_internal_dead_air_ms > 1500.0 else None
    else:
        leading_silence_ms = round(duration_sec * 1000.0, 1)
        trailing_silence_ms = round(duration_sec * 1000.0, 1)
        max_internal_dead_air_ms = 0.0
        dead_air_span = None

    # Abrupt tail truncation: RMS of final 30ms > -24 dBFS AND trailing silence < 25ms
    final_30_n = min(max(int(0.030 * sr), 1), n)
    final_30_rms = float(np.sqrt(np.mean(samples[-final_30_n:] ** 2)))
    final_30ms_rms_dbfs = _dbfs(final_30_rms)
    abrupt_cutoff = bool(final_30ms_rms_dbfs > -24.0 and trailing_silence_ms < 25.0)

    # Anomaly flags & markers
    if ttfa_ms > 2500.0:
        flags.append("P3_LATENCY_SPIKE")
    elif ttfa_ms > 1200.0:
        flags.append("WARN_SLOW_TTFA")

    if rtf > 1.0:
        flags.append("WARN_SLOWER_THAN_REALTIME")

    if spoken_chars >= 6 and chars_per_sec < 4.0:
        flags.append("WARN_EXTREME_DRAG")
    elif spoken_chars >= 6 and chars_per_sec > 32.0:
        flags.append("WARN_FAST_SKIP")

    if peak_dbfs >= -0.1:
        flags.append("WARN_HOT_PEAK")

    if clip_count > 0:
        flags.append("P2_DIGITAL_CLIPPING")
        for s_idx, e_idx in clip_runs[:12]:
            anomalies.append(
                {
                    "kind": "clipping",
                    "start_ratio": round(s_idx / float(n), 4),
                    "end_ratio": round(max(e_idx, s_idx + 1) / float(n), 4),
                    "detail": f"Clipped run ({e_idx - s_idx} samples >= 0.999)",
                }
            )

    if rms_dbfs < -38.0:
        flags.append("WARN_LOW_VOLUME")

    if leading_silence_ms > 1000.0 or trailing_silence_ms > 1000.0:
        flags.append("WARN_DEAD_PADDING")

    if max_internal_dead_air_ms > 1500.0 and dead_air_span is not None:
        flags.append("WARN_INTERNAL_DEAD_AIR")
        anomalies.append(
            {
                "kind": "dead_air",
                "start_ratio": round(dead_air_span[0], 4),
                "end_ratio": round(dead_air_span[1], 4),
                "detail": f"Internal silence {max_internal_dead_air_ms:.0f} ms (< -45 dBFS)",
            }
        )

    if abrupt_cutoff:
        flags.append("P1_ABRUPT_CUTOFF")
        anomalies.append(
            {
                "kind": "cutoff",
                "start_ratio": round(max(0.0, 1.0 - (0.04 / duration_sec)), 4),
                "end_ratio": 1.0,
                "detail": f"Final 30ms RMS {final_30ms_rms_dbfs} dBFS (trail {trailing_silence_ms:.0f} ms)",
            }
        )

    return {
        "sample_rate": sr,
        "duration_sec": duration_sec,
        "ttfa_ms": round(ttfa_ms, 1),
        "total_latency_ms": round(total_latency_ms, 1),
        "rtf": rtf,
        "chars_per_sec": chars_per_sec,
        "spoken_char_count": spoken_chars,
        "peak_dbfs": peak_dbfs,
        "rms_dbfs": rms_dbfs,
        "clipping_count": clip_count,
        "leading_silence_ms": leading_silence_ms,
        "trailing_silence_ms": trailing_silence_ms,
        "max_internal_dead_air_ms": max_internal_dead_air_ms,
        "final_30ms_rms_dbfs": final_30ms_rms_dbfs,
        "abrupt_cutoff_flag": abrupt_cutoff,
        "waveform_peaks": _downsample_peaks(samples, buckets=120),
        "anomaly_markers": anomalies,
        "flags": flags,
        "decode_error": None,
    }
