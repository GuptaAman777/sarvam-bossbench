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

        # Zero live calls used
        health = client.get("/api/health").json()
        assert health["live_calls_used"] == 0

    get_settings.cache_clear()
