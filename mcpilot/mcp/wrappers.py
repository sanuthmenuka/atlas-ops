from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from mcpilot.mcp.client import MCPClient


class ReadRepoTreeRequest(BaseModel):
    project: str
    ref: str


class ReadRepoTreeResponse(BaseModel):
    files: list[str] = Field(default_factory=list)


class GetCommitRequest(BaseModel):
    project: str
    ref: str


class GetCommitResponse(BaseModel):
    sha: str


class BuildImageRequest(BaseModel):
    image: str
    tag: str
    context: str = "."
    build_args: dict[str, str] = Field(default_factory=dict)


class BuildImageResponse(BaseModel):
    image: str
    build_id: str


class PushImageRequest(BaseModel):
    full_image: str


class PushImageResponse(BaseModel):
    full_image: str
    digest: str


class RolloutResponse(BaseModel):
    ok: bool
    summary: str


class MCPToolLayer:
    """Typed facade for vendor/tool-name variability."""

    def __init__(self, client: MCPClient) -> None:
        self.client = client
        self.available_tools = client.discover_tools()
        self._tool_map = self._resolve_map(self.available_tools)

    @staticmethod
    def _resolve_map(available_tools: list[str]) -> dict[str, str]:
        hints: dict[str, list[str]] = {
            "gitlab.read_repo_tree": ["gitlab.read_repo_tree", "gitlab.repo_tree", "gitlab.tree"],
            "gitlab.read_file": ["gitlab.read_file", "gitlab.get_file"],
            "gitlab.get_commit": ["gitlab.get_commit", "gitlab.commit"],
            "gitlab.create_commit": ["gitlab.create_commit", "gitlab.commit_create"],
            "gitlab.create_mr": ["gitlab.create_mr", "gitlab.merge_request.create"],
            "gitlab.comment": ["gitlab.comment", "gitlab.add_comment"],
            "gitlab.create_release": ["gitlab.create_release", "gitlab.release.create"],
            "gitlab.get_pipeline_url": ["gitlab.get_pipeline_url", "gitlab.pipeline_url"],
            "oci.build_image": ["oci.build_image", "oci.build"],
            "oci.push_image": ["oci.push_image", "oci.push"],
            "oci.resolve_digest": ["oci.resolve_digest", "oci.digest"],
            "k8s.helm_upgrade_install": ["k8s.helm_upgrade_install", "k8s.helm.upgrade_install"],
            "k8s.apply_manifests": ["k8s.apply_manifests", "k8s.apply"],
            "k8s.rollout_status": ["k8s.rollout_status", "k8s.rollout"],
            "k8s.get_contexts": ["k8s.get_contexts", "k8s.contexts"],
            "secrets.get": ["secrets.get", "secrets.read"],
        }

        mapping: dict[str, str] = {}
        for logical_name, candidates in hints.items():
            for candidate in candidates:
                if candidate in available_tools:
                    mapping[logical_name] = candidate
                    break
            if logical_name in mapping:
                continue
            prefix = logical_name.split(".")[0]
            suffix = logical_name.split(".")[-1]
            for tool in available_tools:
                if tool.startswith(f"{prefix}.") and suffix in tool:
                    mapping[logical_name] = tool
                    break
        return mapping

    def _require(self, logical_name: str) -> str:
        if logical_name not in self._tool_map:
            raise RuntimeError(f"Missing required MCP capability: {logical_name}")
        return self._tool_map[logical_name]

    def read_repo_tree(self, project: str, ref: str) -> ReadRepoTreeResponse:
        payload = ReadRepoTreeRequest(project=project, ref=ref).model_dump()
        tool = self._require("gitlab.read_repo_tree")
        result = self.client.call_tool(tool, payload)
        return ReadRepoTreeResponse.model_validate(result)

    def read_file(self, project: str, ref: str, path: str) -> str:
        tool = self._require("gitlab.read_file")
        result = self.client.call_tool(tool, {"project": project, "ref": ref, "path": path})
        return str(result.get("content", ""))

    def get_commit_sha(self, project: str, ref: str) -> str:
        payload = GetCommitRequest(project=project, ref=ref).model_dump()
        tool = self._require("gitlab.get_commit")
        result = self.client.call_tool(tool, payload)
        parsed = GetCommitResponse.model_validate(result)
        return parsed.sha

    def create_commit(self, project: str, branch: str, message: str, path: str, content: str) -> dict[str, Any]:
        tool = self._require("gitlab.create_commit")
        return self.client.call_tool(
            tool,
            {
                "project": project,
                "branch": branch,
                "message": message,
                "actions": [{"action": "upsert", "file_path": path, "content": content}],
            },
        )

    def create_merge_request(self, project: str, source_branch: str, target_branch: str, title: str, description: str) -> dict[str, Any]:
        tool = self._require("gitlab.create_mr")
        return self.client.call_tool(
            tool,
            {
                "project": project,
                "source_branch": source_branch,
                "target_branch": target_branch,
                "title": title,
                "description": description,
            },
        )

    def comment(self, project: str, body: str, target: str) -> dict[str, Any]:
        tool = self._require("gitlab.comment")
        return self.client.call_tool(tool, {"project": project, "body": body, "target": target})

    def get_pipeline_url(self, project: str, ref: str) -> str:
        tool = self._require("gitlab.get_pipeline_url")
        result = self.client.call_tool(tool, {"project": project, "ref": ref})
        return str(result.get("url", ""))

    def create_release(self, project: str, tag: str, notes: str) -> dict[str, Any]:
        tool = self._require("gitlab.create_release")
        return self.client.call_tool(tool, {"project": project, "tag": tag, "notes": notes})

    def build_image(self, image: str, tag: str, context: str, build_args: dict[str, str]) -> BuildImageResponse:
        payload = BuildImageRequest(image=image, tag=tag, context=context, build_args=build_args).model_dump()
        tool = self._require("oci.build_image")
        result = self.client.call_tool(tool, payload)
        return BuildImageResponse.model_validate(result)

    def push_image(self, full_image: str) -> PushImageResponse:
        payload = PushImageRequest(full_image=full_image).model_dump()
        tool = self._require("oci.push_image")
        result = self.client.call_tool(tool, payload)
        return PushImageResponse.model_validate(result)

    def resolve_digest(self, full_image: str) -> str:
        tool = self._require("oci.resolve_digest")
        result = self.client.call_tool(tool, {"full_image": full_image})
        return str(result.get("digest", ""))

    def helm_upgrade_install(
        self,
        release_name: str,
        chart_path: str,
        namespace: str,
        context: str,
        values: dict[str, Any],
    ) -> dict[str, Any]:
        tool = self._require("k8s.helm_upgrade_install")
        return self.client.call_tool(
            tool,
            {
                "release_name": release_name,
                "chart_path": chart_path,
                "namespace": namespace,
                "context": context,
                "values": values,
            },
        )

    def apply_manifests(self, path: str, namespace: str, context: str) -> dict[str, Any]:
        tool = self._require("k8s.apply_manifests")
        return self.client.call_tool(tool, {"path": path, "namespace": namespace, "context": context})

    def rollout_status(self, namespace: str, context: str, selector: str = "app=mcpilot") -> RolloutResponse:
        tool = self._require("k8s.rollout_status")
        result = self.client.call_tool(
            tool,
            {"namespace": namespace, "context": context, "selector": selector},
        )
        return RolloutResponse.model_validate(result)

    def available_contexts(self) -> dict[str, Any]:
        tool = self._require("k8s.get_contexts")
        return self.client.call_tool(tool, {})

    def get_secret(self, key: str) -> str | None:
        tool = self._require("secrets.get")
        result = self.client.call_tool(tool, {"key": key})
        value = result.get("value")
        return None if value is None else str(value)
