from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class RunCreateRequest(BaseModel):
    gitlab_project: str
    ref: str
    environment: Optional[str] = None
    deploy_target: Optional[str] = None
    options: dict[str, Any] = Field(default_factory=dict)
    answers: dict[str, Any] = Field(default_factory=dict)


class ClarificationQuestion(BaseModel):
    id: str
    prompt: str
    default: Optional[str] = None


class RunResponse(BaseModel):
    id: str
    status: str
    gitlab_project: str
    ref: str
    env: str
    notes_path: Optional[str] = None
    plan: Optional[dict[str, Any]] = None
    result: Optional[dict[str, Any]] = None
    errors: Optional[str] = None
    questions: list[ClarificationQuestion] = Field(default_factory=list)


class EventResponse(BaseModel):
    ts: datetime
    level: str
    message: str
    tool_name: Optional[str] = None
    payload_redacted: Optional[dict[str, Any]] = None


class ArtifactResponse(BaseModel):
    type: str
    uri: str
    digest: Optional[str] = None


class RunDetailResponse(RunResponse):
    events: list[EventResponse] = Field(default_factory=list)
    artifacts: list[ArtifactResponse] = Field(default_factory=list)


class PlanStep(BaseModel):
    step_id: str
    action: str
    tool: str
    payload: dict[str, Any]


class RunPlan(BaseModel):
    summary: str
    short_sha: str
    image_tag: str
    deploy_method: str
    cluster_context: str
    namespace: str
    registry_repo: str
    notes_path: str
    notes_mode: str = "commit"
    steps: list[PlanStep]


class ToolCallResult(BaseModel):
    ok: bool
    data: dict[str, Any] = Field(default_factory=dict)


class RepoInspection(BaseModel):
    files: list[str]
    has_dockerfile: bool
    has_helm_chart: bool
    has_kustomize: bool
    has_manifests: bool
