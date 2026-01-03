from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def build_deploy_notes(payload: dict[str, Any]) -> str:
    ts = payload.get("timestamp_utc") or datetime.now(timezone.utc).isoformat()
    links = payload.get("links", {})
    applied = payload.get("applied", [])

    lines = [
        f"# Deployment Notes - {payload['env']}",
        "",
        f"- Timestamp (UTC): {ts}",
        f"- Environment: {payload['env']}",
        f"- Git ref: {payload['ref']}",
        f"- Git SHA: {payload['sha']}",
        f"- Registry URI: {payload['registry_uri']}",
        f"- Image tag: {payload['image_tag']}",
        f"- Image digest: {payload['image_digest']}",
        f"- Deploy method: {payload['deploy_method']}",
        f"- Cluster/context: {payload['cluster_context']}",
        f"- Namespace: {payload['namespace']}",
        "",
        "## Applied/Changed",
    ]

    if applied:
        for item in applied:
            lines.append(f"- {item}")
    else:
        lines.append("- Best effort: no resource list returned by deploy tool")

    lines.extend(
        [
            "",
            "## Verification",
            f"- Rollout: {payload['rollout_summary']}",
            "",
            "## Links",
            f"- Pipeline URL: {links.get('pipeline_url', 'n/a')}",
            f"- Merge Request URL: {links.get('mr_url', 'n/a')}",
            f"- Release URL: {links.get('release_url', 'n/a')}",
        ]
    )

    return "\n".join(lines) + "\n"
