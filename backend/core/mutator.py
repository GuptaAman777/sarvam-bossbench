from __future__ import annotations

from typing import Any


def merge_tts_params(
    *,
    defaults: dict[str, Any] | None,
    overrides: dict[str, Any] | None,
) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    if defaults:
        merged.update({k: v for k, v in defaults.items() if v is not None})
    if overrides:
        merged.update({k: v for k, v in overrides.items() if v is not None})
    return merged


def strip_tags_for_baseline(text: str) -> str:
    """Optionally strip bulbul:v4-pro tags when comparing fairly against v4-flash / v3."""
    import re
    cleaned = re.sub(
        r"</?(?:happy|sad|angry|fear|confused|lust|whisper|shout)>|\[(?:LAUGH|CRY|SIGH|COUGH)\]",
        " ",
        text,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", cleaned).strip()
