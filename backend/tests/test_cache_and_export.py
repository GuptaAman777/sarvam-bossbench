from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.adapters.base import build_sanitized_curl
from backend.config import Settings, get_settings
from backend.core.cache import BudgetExceededError, CacheAndLedger, compute_cache_key
from backend.db.database import init_db
from backend.export.report_generator import generate_feedback_report, sanitize_secrets
from backend.main import app


def test_bosses_fixture_respects_v4_pro_500_char_limit():
    fixtures = json.loads(Path("backend/fixtures/bosses.json").read_text(encoding="utf-8"))
    bosses = fixtures["bosses"]
    assert len(bosses) == 5
    for boss in bosses:
        assert len(boss["cases"]) == 3
        for case in boss["cases"]:
            assert len(case["text"]) <= 500, (
                f"{case['id']} is {len(case['text'])} chars (exceeds bulbul:v4-pro 500-char limit)"
            )


def test_sanitized_curl_and_secret_redaction():
    fake_secret = "sk_sarvam_super_secret_123456"
    curl = build_sanitized_curl(
        method="POST",
        url="https://api.sarvam.ai/text-to-speech",
        json_payload={"model": "bulbul:v4-pro", "text": "hi"},
    )
    assert "$SARVAM_API_KEY" in curl
    assert fake_secret not in curl

    leaked = f'curl -H "api-subscription-key: {fake_secret}" https://api.sarvam.ai/text-to-speech'
    cleaned = sanitize_secrets(leaked, fake_secret)
    assert fake_secret not in cleaned
    assert "$SARVAM_API_KEY" in cleaned


async def test_cache_isolation_and_budget_guard(tmp_path: Path):
    db_path = tmp_path / "test.db"
    audio_dir = tmp_path / "audio"
    await init_db(db_path, audio_dir)
    cache = CacheAndLedger(db_path=db_path, audio_dir=audio_dir, max_live_api_calls=1)

    payload = {"model": "bulbul:v4-pro", "text": "Namaste"}
    mock_key = compute_cache_key("/text-to-speech", "bulbul:v4-pro", payload, is_mock=True)
    live_key = compute_cache_key("/text-to-speech", "bulbul:v4-pro", payload, is_mock=False)
    assert mock_key != live_key

    await cache.store(
        cache_key=live_key,
        product="tts",
        model="bulbul:v4-pro",
        endpoint="/text-to-speech",
        request_json=payload,
        response_status=200,
        response_headers={"x-request-id": "req1"},
        response_meta={"request_id": "req1"},
        audio_bytes=b"RIFF0000WAVE",
        is_mock=False,
    )
    hit = await cache.lookup(live_key)
    assert hit is not None and hit.cached is True and hit.credits_delta == 0

    with pytest.raises(BudgetExceededError):
        await cache.assert_budget_available()

    stats = await cache.get_stats()
    assert stats["live_calls_used"] == 1
    assert stats["cache_hits"] == 1


def test_phase2_endpoints_end_to_end_dry_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DRY_RUN", "true")
    monkeypatch.setenv("SARVAM_API_KEY", "sk_never_export_this_999")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "bossbench.db"))
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("MAX_LIVE_API_CALLS", "50")
    get_settings.cache_clear()

    # Redirect FEEDBACK.md output into tmp_path so tests stay clean
    settings = get_settings()
    with TestClient(app) as client:
        # 1. Health check
        h = client.get("/api/health")
        assert h.status_code == 200
        hdata = h.json()
        assert hdata["dry_run"] is True
        assert hdata["beta_tts_model"] == "bulbul:v4-pro"
        assert hdata["baseline_tts_model"] == "bulbul:v4-flash"
        assert hdata["stt_model"] == "saaras:v4"
        assert hdata["prism_model"] == "sarvam-prism"
        assert hdata["live_calls_used"] == 0

        # 2. Bosses list
        b = client.get("/api/bosses")
        assert b.status_code == 200
        assert len(b.json()["bosses"]) == 5

        # 3. Battle run #1 (cache miss in DRY_RUN)
        req_body = {"boss_id": "boss_2_numbers", "case_id": "b2_t3", "chaos_tier": 3}
        r1 = client.post("/api/battle/run", json=req_body)
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["beta"]["cached"] is False
        assert d1["beta"]["http_status"] == 200
        assert d1["beta"]["audio_url"].startswith("/api/audio/")
        assert d1["prism_verdict"]["model"] == "sarvam-prism"
        assert "winner" in d1["prism_verdict"]["answers"]

        # Serve cached WAV audio
        wav_resp = client.get(d1["beta"]["audio_url"])
        assert wav_resp.status_code == 200
        assert wav_resp.headers["content-type"] == "audio/wav"
        assert wav_resp.headers.get("accept-ranges") == "bytes"
        assert len(wav_resp.content) > 100

        # 4. Battle run #2 (identical request -> MUST hit cache!)
        r2 = client.post("/api/battle/run", json=req_body)
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["beta"]["cached"] is True
        assert d2["baseline"]["cached"] is True
        assert d2["beta"]["credits_delta"] == 0
        assert d2["prism_cached"] is True

        # 5. Blind vote (including both_fail) + inline comment + notes API
        v = client.post(f"/api/battle/{d1['id']}/vote", json={"vote": "both_fail"})
        assert v.status_code == 200
        assert v.json()["blind_human_vote"] == "both_fail"

        cm = client.post(f"/api/battle/{d1['id']}/comment", json={"comment": "Test listening remark"})
        assert cm.status_code == 200
        assert cm.json()["user_comment"] == "Test listening remark"

        notes = client.get("/api/notes")
        assert notes.status_code == 200
        assert any(x["user_comment"] == "Test listening remark" for x in notes.json()["battles"])

        # 5b. AI prompt generator & triage-notes (DRY_RUN safe)
        gen = client.post("/api/generate/prompt", json={"chaos_type": "code_tech", "language_code": "hi-IN"})
        assert gen.status_code == 200
        assert gen.json()["dry_run"] is True
        assert "<speak>" not in gen.json()["text"]

        tri = client.post("/api/bugs/triage-notes")
        assert tri.status_code == 200
        assert tri.json()["created_count"] == 0

        # 6. Boss 4 Drift Loop + latest + feedback
        dr = client.post("/api/drift/run", json={"case_id": "b4_t1", "hops": 4, "compare_baseline": True})
        assert dr.status_code == 200
        assert len(dr.json()["beta"]["hops"]) == 4
        assert len(dr.json()["baseline"]["hops"]) == 4
        assert len(dr.json()["beta"]["hops"][0]["waveform_peaks"]) == 120
        ds_id = dr.json()["id"]
        dfb = client.post(f"/api/drift/{ds_id}/feedback", json={"human_vote": "beta", "user_comment": "Drift OK"})
        assert dfb.status_code == 200
        assert dfb.json()["human_vote"] == "beta"
        assert client.get("/api/drift/latest?case_id=b4_t1").json()["session"]["id"] == ds_id

        # 7. Boss 5 Burst Gauntlet
        bu = client.post("/api/burst/run", json={"model_target": "beta", "concurrency": 5, "text": "हाँ।"})
        assert bu.status_code == 200
        bud = bu.json()
        assert bud["concurrency"] == 5
        assert len(bud["results"]) == 5
        assert bud["cutoff_count"] == 5  # micro utterance mock triggers cutoff flag!

        # 8. Bugs CRUD with secret sanitization
        bug = client.post(
            "/api/bugs",
            json={
                "battle_run_id": d1["id"],
                "severity": "P1",
                "category": "Digit / Entity Drop",
                "title": "OTP leading zero dropped on bulbul:v4-pro",
                "repro_curl": 'curl -H "api-subscription-key: sk_never_export_this_999" https://api.sarvam.ai/text-to-speech',
                "expected_behavior": "004912 spoken clearly",
                "actual_behavior": "04912 transcribed by saaras:v4",
                "audio_path": d1["beta"]["audio_path"],
            },
        )
        assert bug.status_code == 200
        bug_id = bug.json()["id"]
        assert "sk_never_export_this_999" not in bug.json()["repro_curl"]
        assert "$SARVAM_API_KEY" in bug.json()["repro_curl"]

        blist = client.get("/api/bugs")
        assert blist.status_code == 200
        assert any(x["id"] == bug_id for x in blist.json()["bugs"])

        # 9. History
        hist = client.get("/api/runs/history")
        assert hist.status_code == 200
        assert len(hist.json()["runs"]) == 2

        # 10. Export FEEDBACK_EXPORT.md (never clobber curated FEEDBACK.md!) & verify zero live calls + sanitized output
        exp = client.post(
            "/api/export/feedback",
            json={"ai_model": "none", "output_filename": "FEEDBACK_EXPORT.md"},
        )
        assert exp.status_code == 200
        md = exp.json()["markdown"]
        assert "bulbul:v4-pro" in md
        assert "sk_never_export_this_999" not in md
        assert "$SARVAM_API_KEY" in md
        assert Path(exp.json()["feedback_path"]).is_file()

        # Delete bug ticket
        del_r = client.delete(f"/api/bugs/{bug_id}")
        assert del_r.status_code == 200

        # Confirm zero live calls burned
        h2 = client.get("/api/health").json()
        assert h2["live_calls_used"] == 0
        assert h2["cache_hits"] >= 3

    # Clean up generated temp export file from repo root during dry-run unit test
    temp_export = Path(exp.json()["feedback_path"])
    if temp_export.name == "FEEDBACK_EXPORT.md" and temp_export.is_file():
        temp_export.unlink()
    get_settings.cache_clear()
