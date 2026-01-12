from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlmodel import Session

from mcpilot.config import settings
from mcpilot.context import request_id_ctx
from mcpilot.db import get_session, init_db
from mcpilot.logging_utils import configure_logging
from mcpilot.models import Run
from mcpilot.orchestrator import RunOrchestrator
from mcpilot.schemas import (
    ArtifactResponse,
    EventResponse,
    RunCreateRequest,
    RunDetailResponse,
    RunResponse,
)

orchestrator = RunOrchestrator()


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    init_db()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get(settings.request_id_header) or str(uuid.uuid4())
    token = request_id_ctx.set(request_id)
    try:
        response = await call_next(request)
    finally:
        request_id_ctx.reset(token)
    response.headers[settings.request_id_header] = request_id
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(_: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": str(exc)})


def _json_load(value: str | None) -> dict[str, Any] | None:
    if not value:
        return None
    return json.loads(value)


def _serialize_run(run: Run) -> RunResponse:
    questions = []
    result_json = _json_load(run.result_json)
    if run.status == "NEEDS_INPUT" and result_json:
        questions = result_json.get("questions", [])

    return RunResponse(
        id=run.id,
        status=run.status,
        gitlab_project=run.gitlab_project,
        ref=run.ref,
        env=run.env,
        notes_path=run.notes_path,
        plan=_json_load(run.plan_json),
        result=result_json,
        errors=run.errors,
        questions=questions,
    )


@app.post("/runs", response_model=RunResponse)
def create_run(payload: RunCreateRequest, session: Session = Depends(get_session)):
    run = orchestrator.start_run(session=session, request=payload)
    return _serialize_run(run)


@app.get("/runs/{run_id}", response_model=RunDetailResponse)
def get_run(run_id: str, session: Session = Depends(get_session)):
    run = orchestrator.get_run(session=session, run_id=run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")

    events = []
    for event in orchestrator.get_events(session=session, run_id=run_id):
        events.append(
            EventResponse(
                ts=event.ts,
                level=event.level,
                message=event.message,
                tool_name=event.tool_name,
                payload_redacted=_json_load(event.payload_redacted),
            )
        )

    artifacts = []
    for artifact in orchestrator.get_artifacts(session=session, run_id=run_id):
        artifacts.append(ArtifactResponse(type=artifact.type, uri=artifact.uri, digest=artifact.digest))

    base = _serialize_run(run)
    return RunDetailResponse(**base.model_dump(), events=events, artifacts=artifacts)
