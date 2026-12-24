from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import get_settings
from backend.core.lang_sweep import load_lang_sweep_fixtures
from backend.main import app


def test_lang_sweep_fixtures_cover_all_11_exact_codes():
    fixtures = load_lang_sweep_fixtures()
    codes = {fx["language_code"] for fx in fixtures}
    expected = {
        "hi-IN", "en-IN", "bn-IN", "ta-IN", "te-IN",
        "gu-IN", "kn-IN", "ml-IN", "mr-IN", "pa-IN", "od-IN",
    }
    assert codes == expected
    assert "or-IN" not in codes
    for fx in fixtures:
        assert len(fx["text"]) <= 500
        assert fx["beta_speaker"] == fx["beta_speaker"].lower()
        assert fx["baseline_speaker"] == fx["baseline_speaker"].lower()
        assert fx["invariants"] == ["4821", "1250"]


def test_lang_sweep_end_to_end_dry_run_and_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DRY_RUN", "true")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "sweep.db"))
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("MAX_LIVE_API_CALLS", "50")
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Initial state lists all 11 languages
        g0 = client.get("/api/lang-sweep")
        assert g0.status_code == 200
        assert len(g0.json()["languages"]) == 11
        assert all(l["result"] is None for l in g0.json()["languages"])

        # Run subset including Odia (od-IN), Hindi (hi-IN), Tamil (ta-IN)
        r1 = client.post("/api/lang-sweep/run", json={"language_codes": ["od-IN", "hi-IN", "ta-IN"]})
        assert r1.status_code == 200
        d1 = r1.json()
        assert set(d1["completed"]) == {"od-IN", "hi-IN", "ta-IN"}
        assert d1["errors"] == []

        by_code = {l["language_code"]: l for l in d1["languages"]}
        odia = by_code["od-IN"]["result"]
        assert odia is not None
        assert odia["beta"]["http_status"] == 200
        assert odia["beta"]["stt"]["mode"] == "verbatim"
        assert odia["baseline"]["stt"]["mode"] == "verbatim"
        assert odia["beta"]["audio_url"].startswith("/api/audio/")
        assert odia["audio_available"] is True

        # Re-run Odia -> must hit cache & burn 0 live calls
        r2 = client.post("/api/lang-sweep/run", json={"language_codes": ["od-IN"]})
        assert r2.status_code == 200
        odia2 = {l["language_code"]: l for l in r2.json()["languages"]}["od-IN"]["result"]
        assert odia2["beta"]["cached"] is True
        assert odia2["baseline"]["cached"] is True

        # Save comment on Odia & verify persistence across re-run
        c = client.post("/api/lang-sweep/od-IN/comment", json={"comment": "Odia accent clear"})
        assert c.status_code == 200
        r3 = client.post("/api/lang-sweep/run", json={"language_codes": ["od-IN"]})
        odia3 = {l["language_code"]: l for l in r3.json()["languages"]}["od-IN"]["result"]
        assert odia3["user_comment"] == "Odia accent clear"

        # Invalid language code returns clean 400
        bad = client.post("/api/lang-sweep/run", json={"language_codes": ["xx-ZZ"]})
        assert bad.status_code == 400

        # AI draft bug for Odia (dry-run deterministic) -> valid sanitized draft
        ai_res = client.post("/api/lang-sweep/od-IN/ai-draft-bug")
        assert ai_res.status_code == 200
        ai_data = ai_res.json()
        assert ai_data["dry_run"] is True
        draft = ai_data["bug_draft"]
        assert draft["severity"] in {"P0", "P1", "P2", "P3"}
        assert draft["title"]
        assert draft["summary"]
        assert "api-subscription-key" not in draft["repro_curl"] or "$SARVAM_API_KEY" in draft["repro_curl"]

        # Clear BOTH variants of Odia audio -> files removed, comment preserved, hi-IN untouched
        clr = client.post("/api/lang-sweep/od-IN/clear-audio")
        assert clr.status_code == 200
        clr_data = clr.json()
        assert clr_data["deleted_audio_files"] == 2
        assert clr_data["deleted_cache_rows"] == 2
        by_code_after = {l["language_code"]: l for l in clr_data["languages"]}
        assert by_code_after["od-IN"]["result"]["audio_available"] is False
        assert by_code_after["od-IN"]["result"]["beta"]["audio_url"] is None
        assert by_code_after["od-IN"]["result"]["baseline"]["audio_url"] is None
        assert by_code_after["od-IN"]["result"]["user_comment"] == "Odia accent clear"
        assert by_code_after["hi-IN"]["result"]["audio_available"] is True

        # Battle run clear-audio (both variants) -> /api/battle/latest returns None, vote/comment kept in DB
        b_run = client.post(
            "/api/battle/run",
            json={"boss_id": "boss_1_codemix", "case_id": "b1_t1", "chaos_tier": 1},
        )
        assert b_run.status_code == 200
        run_id = b_run.json()["id"]
        assert client.post(f"/api/battle/{run_id}/vote", json={"vote": "beta"}).status_code == 200
        assert client.post(f"/api/battle/{run_id}/comment", json={"comment": "Keep my note"}).status_code == 200
        assert client.get("/api/battle/latest?boss_id=boss_1_codemix&case_id=b1_t1").json()["run"] is not None

        b_clr = client.post(f"/api/battle/{run_id}/clear-audio")
        assert b_clr.status_code == 200
        assert b_clr.json()["deleted_audio_files"] == 2
        assert client.get("/api/battle/latest?boss_id=boss_1_codemix&case_id=b1_t1").json()["run"] is None

        # Presets: apply banking_otp, expressive (tags stripped on baseline), then reset to order_default
        p1 = client.post("/api/lang-sweep/preset", json={"preset_id": "banking_otp"})
        assert p1.status_code == 200
        assert p1.json()["active_preset"] == "banking_otp"
        hi_p1 = {l["language_code"]: l for l in p1.json()["languages"]}["hi-IN"]
        assert "004912" in hi_p1["active_text"]
        assert hi_p1["active_invariants"] == ["14500", "18:30", "004912"]

        p_expr = client.post("/api/lang-sweep/preset", json={"preset_id": "expressive"})
        assert p_expr.status_code == 200
        r_expr = client.post("/api/lang-sweep/run", json={"language_codes": ["en-IN"]})
        assert r_expr.status_code == 200
        en_res = {l["language_code"]: l for l in r_expr.json()["languages"]}["en-IN"]["result"]
        assert "<whisper>" in en_res["beta"]["request_json"]["text"]
        assert "<whisper>" not in en_res["baseline"]["request_json"]["text"]
        assert "[LAUGH]" not in en_res["baseline"]["request_json"]["text"]

        # AI generate prompts for ALL 11 (dry-run, custom hint + blank random)
        g_custom = client.post("/api/lang-sweep/generate-prompts", json={"custom_hint": "cricket match"})
        assert g_custom.status_code == 200
        assert g_custom.json()["generated_count"] == 11
        assert g_custom.json()["active_preset"] == "ai_custom"
        assert "cricket match" in g_custom.json()["theme"]

        g_rand = client.post("/api/lang-sweep/generate-prompts", json={"custom_hint": ""})
        assert g_rand.status_code == 200
        assert g_rand.json()["generated_count"] == 11
        assert g_rand.json()["theme"]

        # Zero live calls used
        health = client.get("/api/health").json()
        assert health["live_calls_used"] == 0

    get_settings.cache_clear()
