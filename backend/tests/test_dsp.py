from __future__ import annotations

from backend.adapters.mock_provider import synthesize_wav_bytes
from backend.analysis.dsp import analyze_audio_dsp


def test_clean_wav_passes_dsp():
    wav = synthesize_wav_bytes(duration_sec=3.0, amplitude=0.5, seed=1)
    res = analyze_audio_dsp(
        audio_bytes=wav,
        input_text="Namaste! Aapka order confirm ho gaya hai.",
        ttfa_ms=420.0,
        total_latency_ms=650.0,
    )
    assert res["duration_sec"] == 3.0
    assert res["clipping_count"] == 0
    assert res["abrupt_cutoff_flag"] is False
    assert res["max_internal_dead_air_ms"] < 1500.0
    assert len(res["waveform_peaks"]) == 120
    assert "P0_EMPTY_AUDIO" not in res["flags"]
    assert "P1_ABRUPT_CUTOFF" not in res["flags"]
    assert "P2_DIGITAL_CLIPPING" not in res["flags"]


def test_clipped_wav_detected():
    wav = synthesize_wav_bytes(duration_sec=2.0, inject_clipping=True, seed=2)
    res = analyze_audio_dsp(
        audio_bytes=wav,
        input_text="Test digital clipping alert.",
        ttfa_ms=300.0,
        total_latency_ms=500.0,
    )
    assert res["clipping_count"] > 0
    assert res["peak_dbfs"] >= -0.1
    assert "P2_DIGITAL_CLIPPING" in res["flags"]
    assert any(m["kind"] == "clipping" for m in res["anomaly_markers"])


def test_abrupt_cutoff_detected():
    wav = synthesize_wav_bytes(duration_sec=1.5, inject_cutoff=True, seed=3)
    res = analyze_audio_dsp(
        audio_bytes=wav,
        input_text="Cut off mid syllable test.",
        ttfa_ms=300.0,
        total_latency_ms=500.0,
    )
    assert res["abrupt_cutoff_flag"] is True
    assert res["trailing_silence_ms"] < 25.0
    assert res["final_30ms_rms_dbfs"] > -24.0
    assert "P1_ABRUPT_CUTOFF" in res["flags"]
    assert any(m["kind"] == "cutoff" for m in res["anomaly_markers"])


def test_dead_air_detected():
    wav = synthesize_wav_bytes(duration_sec=4.0, inject_dead_air=True, seed=4)
    res = analyze_audio_dsp(
        audio_bytes=wav,
        input_text="Long pause stall test across middle of clip.",
        ttfa_ms=300.0,
        total_latency_ms=500.0,
    )
    assert res["max_internal_dead_air_ms"] > 1500.0
    assert "WARN_INTERNAL_DEAD_AIR" in res["flags"]
    assert any(m["kind"] == "dead_air" for m in res["anomaly_markers"])


def test_empty_audio_flagged_p0():
    res = analyze_audio_dsp(
        audio_bytes=b"",
        input_text="Empty clip test.",
        ttfa_ms=100.0,
        total_latency_ms=120.0,
    )
    assert res["duration_sec"] == 0.0
    assert "P0_EMPTY_AUDIO" in res["flags"]


def test_low_volume_and_latency_spike_detected():
    wav = synthesize_wav_bytes(duration_sec=1.2, amplitude=0.005, seed=5)
    res = analyze_audio_dsp(
        audio_bytes=wav,
        input_text="Whisper collapse test.",
        ttfa_ms=2800.0,
        total_latency_ms=3200.0,
    )
    assert res["rms_dbfs"] < -38.0
    assert "WARN_LOW_VOLUME" in res["flags"]
    assert "P3_LATENCY_SPIKE" in res["flags"]
    assert res["rtf"] > 1.0
