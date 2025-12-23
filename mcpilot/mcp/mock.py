from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any


@dataclass
class MockMCPBackend:
    commits: list[dict[str, Any]] = field(default_factory=list)
    comments: list[dict[str, Any]] = field(default_factory=list)
    merge_requests: list[dict[str, Any]] = field(default_factory=list)

    def discover_tools(self) -> list[str]:
        return [
            "gitlab.read_repo_tree",
            "gitlab.read_file",
            "gitlab.get_commit",
            "gitlab.create_commit",
            "gitlab.create_mr",
            "gitlab.comment",
            "gitlab.create_release",
            "gitlab.get_pipeline_url",
            "oci.build_image",
            "oci.push_image",
            "oci.resolve_digest",
            "k8s.helm_upgrade_install",
            "k8s.apply_manifests",
            "k8s.rollout_status",
            "k8s.get_contexts",
            "secrets.get",
        ]

    def call(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        if tool_name == "gitlab.read_repo_tree":
            return {
                "files": [
                    "Dockerfile",
                    "charts/mcpilot/Chart.yaml",
                    "charts/mcpilot/templates/deployment.yaml",
                    "manifests/service.yaml",
                    ".gitlab-ci.yml",
                ]
            }
        if tool_name == "gitlab.read_file":
            path = payload.get("path", "")
            if path.endswith("Chart.yaml"):
                return {"content": "apiVersion: v2\nname: mcpilot\nversion: 0.1.0\n"}
            return {"content": ""}
        if tool_name == "gitlab.get_commit":
            return {"sha": "abcdef1234567890abcdef1234567890abcdef12"}
        if tool_name == "gitlab.create_commit":
            commit = {
                "commit_id": f"c{len(self.commits) + 1:04d}",
                "url": f"https://gitlab.example.com/{payload['project']}/-/commit/{len(self.commits) + 1:04d}",
                **payload,
            }
            self.commits.append(commit)
            return commit
        if tool_name == "gitlab.create_mr":
            mr = {
                "id": len(self.merge_requests) + 1,
                "url": f"https://gitlab.example.com/{payload['project']}/-/merge_requests/{len(self.merge_requests) + 1}",
                **payload,
            }
            self.merge_requests.append(mr)
            return mr
        if tool_name == "gitlab.comment":
            comment = {
                "id": len(self.comments) + 1,
                **payload,
            }
            self.comments.append(comment)
            return comment
        if tool_name == "gitlab.create_release":
            return {
                "url": f"https://gitlab.example.com/{payload['project']}/-/releases/{payload.get('tag', 'v0')}",
            }
        if tool_name == "gitlab.get_pipeline_url":
            return {"url": f"https://gitlab.example.com/{payload['project']}/-/pipelines/1234"}

        if tool_name == "oci.build_image":
            image = payload["image"]
            tag = payload["tag"]
            return {"image": f"{image}:{tag}", "build_id": "build-001"}
        if tool_name == "oci.push_image":
            full_image = payload["full_image"]
            digest = f"sha256:{sha256(full_image.encode('utf-8')).hexdigest()}"
            return {"full_image": full_image, "digest": digest}
        if tool_name == "oci.resolve_digest":
            full_image = payload["full_image"]
            digest = f"sha256:{sha256(full_image.encode('utf-8')).hexdigest()}"
            return {"digest": digest}

        if tool_name == "k8s.helm_upgrade_install":
            return {
                "release": payload.get("release_name", "mcpilot"),
                "namespace": payload.get("namespace"),
                "chart": payload.get("chart_path"),
                "revision": 3,
                "applied": ["Deployment", "Service"],
            }
        if tool_name == "k8s.apply_manifests":
            return {
                "namespace": payload.get("namespace"),
                "applied": ["Deployment", "Service", "ConfigMap"],
            }
        if tool_name == "k8s.rollout_status":
            return {
                "ok": True,
                "summary": "Deployment/mcpilot successfully rolled out",
            }
        if tool_name == "k8s.get_contexts":
            return {
                "contexts": ["dev-cluster", "staging-cluster"],
                "current": "staging-cluster",
            }

        if tool_name == "secrets.get":
            key = payload.get("key")
            values = {
                "gitlab_token": "mock-gitlab-token",
                "registry_repo": "registry.example.com/platform/mcpilot",
                "kube_context": "staging-cluster",
                "registry_username": "mock-user",
                "registry_password": "mock-password",
            }
            return {"key": key, "value": values.get(key)}

        raise ValueError(f"Unsupported mock tool: {tool_name}")

    @staticmethod
    def utc_timestamp() -> str:
        return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
