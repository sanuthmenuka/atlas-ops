from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


TRUE_VALUES = {"1", "true", "yes", "on"}


@dataclass(slots=True)
class Settings:
    app_name: str = "MCPilot"
    db_url: str = "sqlite:///./mcpilot.db"
    mcp_mode: str = "mock"
    mcp_base_url: str = "http://localhost:9100"
    mcp_request_timeout_seconds: float = 20.0
    mcp_max_retries: int = 2
    mcp_retry_backoff_seconds: float = 0.5
    default_environment: str = "staging"
    default_namespace: str = "staging"
    default_notes_path: str = "docs/deploy-notes"
    allow_prod: bool = False
    prod_env_allowlist: tuple[str, ...] = ("production", "prod")
    request_id_header: str = "x-request-id"
    log_level: str = "INFO"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in TRUE_VALUES


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name)
    if not raw:
        return default
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    if not isinstance(payload, dict):
        return {}
    return payload


def load_settings() -> Settings:
    config_path = Path(os.getenv("MCPILOT_CONFIG", "config/default.yaml"))
    yaml_config = _load_yaml(config_path)

    return Settings(
        app_name=os.getenv("MCPILOT_APP_NAME", yaml_config.get("app_name", "MCPilot")),
        db_url=os.getenv("MCPILOT_DB_URL", yaml_config.get("db_url", "sqlite:///./mcpilot.db")),
        mcp_mode=os.getenv("MCPILOT_MCP_MODE", yaml_config.get("mcp_mode", "mock")),
        mcp_base_url=os.getenv("MCPILOT_MCP_BASE_URL", yaml_config.get("mcp_base_url", "http://localhost:9100")),
        mcp_request_timeout_seconds=float(
            os.getenv("MCPILOT_MCP_TIMEOUT_SECONDS", yaml_config.get("mcp_request_timeout_seconds", 20.0))
        ),
        mcp_max_retries=int(os.getenv("MCPILOT_MCP_MAX_RETRIES", yaml_config.get("mcp_max_retries", 2))),
        mcp_retry_backoff_seconds=float(
            os.getenv("MCPILOT_MCP_RETRY_BACKOFF_SECONDS", yaml_config.get("mcp_retry_backoff_seconds", 0.5))
        ),
        default_environment=os.getenv("MCPILOT_DEFAULT_ENV", yaml_config.get("default_environment", "staging")),
        default_namespace=os.getenv("MCPILOT_DEFAULT_NAMESPACE", yaml_config.get("default_namespace", "staging")),
        default_notes_path=os.getenv("MCPILOT_NOTES_PATH", yaml_config.get("default_notes_path", "docs/deploy-notes")),
        allow_prod=_env_bool("ALLOW_PROD", bool(yaml_config.get("allow_prod", False))),
        prod_env_allowlist=_env_list(
            "MCPILOT_PROD_ENV_ALLOWLIST",
            tuple(yaml_config.get("prod_env_allowlist", ["production", "prod"])),
        ),
        request_id_header=os.getenv("MCPILOT_REQUEST_ID_HEADER", yaml_config.get("request_id_header", "x-request-id")),
        log_level=os.getenv("MCPILOT_LOG_LEVEL", yaml_config.get("log_level", "INFO")),
    )


settings = load_settings()
