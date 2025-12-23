from __future__ import annotations

import time
from typing import Any

import httpx

from mcpilot.config import settings
from mcpilot.mcp.mock import MockMCPBackend


class MCPClient:
    def __init__(self) -> None:
        self.mode = settings.mcp_mode.lower()
        self.base_url = settings.mcp_base_url.rstrip("/")
        self.timeout_seconds = settings.mcp_request_timeout_seconds
        self.max_retries = settings.mcp_max_retries
        self.backoff_seconds = settings.mcp_retry_backoff_seconds
        self._mock_backend = MockMCPBackend() if self.mode == "mock" else None

    def discover_tools(self) -> list[str]:
        if self.mode == "mock" and self._mock_backend:
            return self._mock_backend.discover_tools()
        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.get(f"{self.base_url}/tools")
            response.raise_for_status()
            payload = response.json()

        tools = payload.get("tools", [])
        if tools and isinstance(tools[0], dict):
            return [item["name"] for item in tools if "name" in item]
        return [str(item) for item in tools]

    def call_tool(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                return self._call_once(tool_name, payload)
            except Exception as exc:  # pragma: no cover - exercised by integration failures
                last_error = exc
                if attempt >= self.max_retries:
                    break
                time.sleep(self.backoff_seconds * (2**attempt))
        if last_error is None:
            raise RuntimeError("MCP call failed with unknown error")
        raise last_error

    def _call_once(self, tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self.mode == "mock" and self._mock_backend:
            return self._mock_backend.call(tool_name, payload)

        with httpx.Client(timeout=self.timeout_seconds) as client:
            response = client.post(f"{self.base_url}/tools/{tool_name}", json=payload)
            response.raise_for_status()
            body = response.json()
            return body.get("result", body)
