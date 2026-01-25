import json

from sqlmodel import Session, SQLModel, create_engine

from mcpilot.orchestrator.service import RunOrchestrator
from mcpilot.schemas import RunCreateRequest


def test_orchestrator_executes_successful_mock_run() -> None:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)

    orchestrator = RunOrchestrator()
    request = RunCreateRequest(
        gitlab_project="platform/mcpilot",
        ref="main",
        environment="staging",
        options={"notes_mode": "commit"},
    )

    with Session(engine) as session:
        run = orchestrator.start_run(session=session, request=request)
        assert run.status == "SUCCESS"
        assert run.plan_json is not None
        result = json.loads(run.result_json or "{}")
        assert result.get("image", {}).get("digest", "").startswith("sha256:")
        assert result.get("notes_path", "").startswith("docs/deploy-notes/")

        artifacts = orchestrator.get_artifacts(session=session, run_id=run.id)
        assert len(artifacts) >= 2

        events = orchestrator.get_events(session=session, run_id=run.id)
        assert any(event.tool_name == "oci.build_image" for event in events)
