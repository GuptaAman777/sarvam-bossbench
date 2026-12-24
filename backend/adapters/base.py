from __future__ import annotations

import json
import shlex
from typing import Any

SENSITIVE_HEADER_KEYS = {"api-subscription-key", "authorization", "x-api-key"}


def sanitize_headers(headers: dict[str, str]) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() not in SENSITIVE_HEADER_KEYS}


def build_sanitized_curl(
    *,
    method: str,
    url: str,
    json_payload: dict[str, Any] | None = None,
    form_fields: dict[str, str] | None = None,
    file_field: tuple[str, str] | None = None,
    max_time_sec: int = 90,
) -> str:
    """Build copy-pasteable curl repro using $SARVAM_API_KEY (never embeds real key)."""
    parts = [
        f"curl -X {method.upper()} {shlex.quote(url)}",
        f"  --max-time {int(max_time_sec)}",
        '  -H "api-subscription-key: $SARVAM_API_KEY"',
    ]
    if json_payload is not None:
        parts.append('  -H "Content-Type: application/json"')
        body = json.dumps(json_payload, ensure_ascii=False, indent=2)
        parts.append(f"  -d {shlex.quote(body)}")
    elif form_fields is not None or file_field is not None:
        parts.append('  -H "Content-Type: multipart/form-data"')
        for k, v in (form_fields or {}).items():
            parts.append(f"  -F {shlex.quote(f'{k}={v}')}")
        if file_field is not None:
            fname, fpath = file_field
            parts.append(f"  -F {shlex.quote(f'{fname}=@{fpath}')}")
    return " \\\n".join(parts)


def parse_json_safe(raw_bytes: bytes) -> dict[str, Any]:
    if not raw_bytes:
        return {}
    try:
        parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
        return parsed if isinstance(parsed, dict) else {"raw": parsed}
    except Exception:
        return {"raw_text": raw_bytes.decode("utf-8", errors="replace")[:2000]}
