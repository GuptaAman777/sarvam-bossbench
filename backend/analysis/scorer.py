from __future__ import annotations

from typing import Any


def compute_verdict(
    *,
    dsp: dict[str, Any],
    text_eval: dict[str, Any],
    http_status: int,
) -> dict[str, Any]:
    """Assign PASS / WARN / FAIL status and highest severity P0-P3."""
    all_flags = list(dsp.get("flags", [])) + list(text_eval.get("flags", []))
    if http_status >= 400:
        all_flags.insert(0, f"P0_HTTP_{http_status}")

    severities: list[str] = []
    for f in all_flags:
        if f.startswith("P0_"):
            severities.append("P0")
        elif f.startswith("P1_"):
            severities.append("P1")
        elif f.startswith("P2_"):
            severities.append("P2")
        elif f.startswith("P3_"):
            severities.append("P3")

    if "P0" in severities:
        severity = "P0"
        status = "FAIL"
    elif "P1" in severities:
        severity = "P1"
        status = "FAIL"
    elif "P2" in severities:
        severity = "P2"
        status = "WARN"
    elif "P3" in severities or any(f.startswith("WARN_") for f in all_flags):
        severity = "P3" if "P3" in severities else None
        status = "WARN"
    else:
        severity = None
        status = "PASS"

    # Quality score (0-100) for quick delta pills & tie-breaking
    score = 100.0
    score -= min(float(text_eval.get("wer", 0.0)) * 55.0, 55.0)
    score -= (1.0 - float(text_eval.get("entity_survival_rate", 1.0))) * 45.0
    for f in all_flags:
        if f.startswith("P0_"):
            score -= 100.0
        elif f.startswith("P1_"):
            score -= 28.0
        elif f.startswith("P2_"):
            score -= 16.0
        elif f.startswith("P3_"):
            score -= 8.0
        elif f.startswith("WARN_"):
            score -= 6.0

    return {
        "status": status,
        "severity": severity,
        "score": round(max(0.0, min(100.0, score)), 1),
        "anomaly_flags": all_flags,
    }


def pick_battle_winner(
    *,
    baseline_verdict: dict[str, Any],
    beta_verdict: dict[str, Any],
    prism_verdict: dict[str, Any] | None = None,
) -> str:
    """Return 'beta' | 'baseline' | 'tie' | 'both_fail'."""
    if baseline_verdict["status"] == "FAIL" and beta_verdict["status"] == "FAIL":
        return "both_fail"

    # If Prism returned a high-confidence calibrated choice (>= 0.65), respect it
    if prism_verdict:
        winner_ans = (prism_verdict.get("answers") or {}).get("winner") or {}
        choice = winner_ans.get("choice")
        probs = winner_ans.get("probabilities") or {}
        top_p = float(probs.get(choice, 0.0)) if choice else 0.0
        if choice and top_p >= 0.65:
            mapping = {
                "BETA_BETTER": "beta",
                "BASELINE_BETTER": "baseline",
                "TIE": "tie",
                "BOTH_FAILED": "both_fail",
            }
            if choice in mapping:
                return mapping[choice]

    delta = float(beta_verdict["score"]) - float(baseline_verdict["score"])
    if delta >= 4.0:
        return "beta"
    if delta <= -4.0:
        return "baseline"
    return "tie"
