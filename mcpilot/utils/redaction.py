from __future__ import annotations

from typing import Any

SENSITIVE_KEYS = ("token", "secret", "password", "credential", "auth", "key")


def _is_sensitive(key: str) -> bool:
    lower = key.lower()
    return any(marker in lower for marker in SENSITIVE_KEYS)


def redact_payload(payload: Any) -> Any:
    if isinstance(payload, dict):
        sanitized: dict[str, Any] = {}
        for key, value in payload.items():
            sanitized[key] = "***REDACTED***" if _is_sensitive(key) else redact_payload(value)
        return sanitized
    if isinstance(payload, list):
        return [redact_payload(item) for item in payload]
    return payload
