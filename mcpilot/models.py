from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Run(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    status: str = Field(index=True)
    gitlab_project: str = Field(index=True)
    ref: str
    env: str
    deploy_target: Optional[str] = None
    plan_json: Optional[str] = None
    result_json: Optional[str] = None
    notes_path: Optional[str] = None
    errors: Optional[str] = None


class Event(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: str = Field(index=True)
    ts: datetime = Field(default_factory=utcnow, index=True)
    level: str = Field(default="INFO")
    message: str
    tool_name: Optional[str] = None
    payload_redacted: Optional[str] = None


class Artifact(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: str = Field(index=True)
    type: str
    uri: str
    digest: Optional[str] = None
