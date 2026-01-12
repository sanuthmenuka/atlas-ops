from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session, select

from mcpilot.config import settings
from mcpilot.mcp.client import MCPClient
from mcpilot.mcp.wrappers import MCPToolLayer
from mcpilot.models import Artifact, Event, Run, utcnow
from mcpilot.orchestrator.notes import build_deploy_notes
from mcpilot.orchestrator.planner import Planner
from mcpilot.schemas import ClarificationQuestion, RunCreateRequest
from mcpilot.utils.redaction import redact_payload

logger = logging.getLogger(__name__)


class RunOrchestrator:
    def __init__(self) -> None:
        self.settings = settings

    def _tool_layer(self) -> MCPToolLayer:
        return MCPToolLayer(MCPClient())

    @staticmethod
    def _save_event(
        session: Session,
        run_id: str,
        level: str,
        message: str,
        tool_name: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> None:
        redacted = redact_payload(payload) if payload is not None else None
        event = Event(
            run_id=run_id,
            level=level,
            message=message,
            tool_name=tool_name,
            payload_redacted=json.dumps(redacted) if redacted is not None else None,
        )
        session.add(event)
        session.commit()

    @staticmethod
    def _save_artifact(session: Session, run_id: str, artifact_type: str, uri: str, digest: str | None = None) -> None:
        artifact = Artifact(run_id=run_id, type=artifact_type, uri=uri, digest=digest)
        session.add(artifact)
        session.commit()

    @staticmethod
    def _questions_payload(questions: list[ClarificationQuestion]) -> dict[str, Any]:
        return {"questions": [question.model_dump() for question in questions]}

    def start_run(self, session: Session, request: RunCreateRequest) -> Run:
        environment = request.environment or self.settings.default_environment
        run = Run(
            status="PLANNING",
            gitlab_project=request.gitlab_project,
            ref=request.ref,
            env=environment,
            deploy_target=request.deploy_target,
        )
        session.add(run)
        session.commit()
        session.refresh(run)

        self._save_event(session, run.id, "INFO", "Run created")

        try:
            tools = self._tool_layer()
            planner = Planner(tools, self.settings)

            inspection = planner.inspect_repo(project=request.gitlab_project, ref=request.ref)
            self._save_event(
                session,
                run.id,
                "INFO",
                "Repository inspection complete",
                tool_name="gitlab.read_repo_tree",
                payload=inspection.model_dump(),
            )

            commit_sha = tools.get_commit_sha(project=request.gitlab_project, ref=request.ref)
            short_sha = commit_sha[:8]

            planning = planner.build_plan(request=request, inspection=inspection, short_sha=short_sha)
            if planning.questions:
                run.status = "NEEDS_INPUT"
                run.result_json = json.dumps(self._questions_payload(planning.questions))
                run.updated_at = utcnow()
                session.add(run)
                session.commit()
                return run

            assert planning.plan is not None
            run.plan_json = planning.plan.model_dump_json()
            run.status = "RUNNING"
            run.updated_at = utcnow()
            session.add(run)
            session.commit()

            result = self._execute_plan(
                session=session,
                run=run,
                request=request,
                plan=planning.plan.model_dump(),
                inspection=inspection.model_dump(),
                short_sha=short_sha,
                commit_sha=commit_sha,
                tools=tools,
            )
            run.status = "SUCCESS"
            run.result_json = json.dumps(result)
            run.notes_path = result.get("notes_path")
            run.updated_at = utcnow()
            session.add(run)
            session.commit()
            return run
        except Exception as exc:
            run.status = "FAILED"
            run.errors = str(exc)
            run.updated_at = utcnow()
            session.add(run)
            session.commit()
            self._save_event(session, run.id, "ERROR", f"Run failed: {exc}")
            logger.exception("run_failed", extra={"run_id": run.id})
            return run

    def _execute_plan(
        self,
        session: Session,
        run: Run,
        request: RunCreateRequest,
        plan: dict[str, Any],
        inspection: dict[str, Any],
        short_sha: str,
        commit_sha: str,
        tools: MCPToolLayer,
    ) -> dict[str, Any]:
        self._save_event(session, run.id, "INFO", "Executing plan")

        build_context = str(request.options.get("build_context", "."))
        build_args = {str(key): str(value) for key, value in request.options.get("build_args", {}).items()}

        build_result = tools.build_image(
            image=plan["registry_repo"],
            tag=plan["image_tag"],
            context=build_context,
            build_args=build_args,
        )
        self._save_event(
            session,
            run.id,
            "INFO",
            "Image build complete",
            tool_name="oci.build_image",
            payload=build_result.model_dump(),
        )

        push_result = tools.push_image(full_image=build_result.image)
        digest = tools.resolve_digest(full_image=push_result.full_image)
        self._save_artifact(session, run.id, "image", push_result.full_image, digest)
        self._save_event(
            session,
            run.id,
            "INFO",
            "Image push complete",
            tool_name="oci.push_image",
            payload={"full_image": push_result.full_image, "digest": digest},
        )

        deploy_method = plan["deploy_method"]
        if deploy_method == "helm":
            deploy_payload = tools.helm_upgrade_install(
                release_name=str(request.options.get("release_name", "mcpilot")),
                chart_path=plan["steps"][3]["payload"]["chart_path"],
                namespace=plan["namespace"],
                context=plan["cluster_context"],
                values={
                    "image": {
                        "repository": plan["registry_repo"],
                        "tag": plan["image_tag"],
                        "digest": digest,
                    }
                },
            )
            applied = deploy_payload.get("applied", ["Helm release updated"])
            deployment_uri = f"helm://{deploy_payload.get('release', 'mcpilot')}"
        else:
            deploy_payload = tools.apply_manifests(
                path=plan["steps"][3]["payload"]["manifests_path"],
                namespace=plan["namespace"],
                context=plan["cluster_context"],
            )
            applied = deploy_payload.get("applied", ["Kubernetes manifests applied"])
            deployment_uri = f"k8s://{plan['namespace']}/manifests"

        self._save_event(
            session,
            run.id,
            "INFO",
            "Deployment complete",
            tool_name=plan["steps"][3]["tool"],
            payload=deploy_payload,
        )
        self._save_artifact(session, run.id, "manifest", deployment_uri)

        rollout = tools.rollout_status(namespace=plan["namespace"], context=plan["cluster_context"])
        self._save_event(
            session,
            run.id,
            "INFO",
            "Rollout verified",
            tool_name="k8s.rollout_status",
            payload=rollout.model_dump(),
        )

        pipeline_url = tools.get_pipeline_url(project=request.gitlab_project, ref=request.ref)

        notes_markdown = build_deploy_notes(
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "env": run.env,
                "ref": request.ref,
                "sha": commit_sha,
                "registry_uri": plan["registry_repo"],
                "image_tag": plan["image_tag"],
                "image_digest": digest,
                "deploy_method": plan["deploy_method"],
                "cluster_context": plan["cluster_context"],
                "namespace": plan["namespace"],
                "applied": applied,
                "rollout_summary": rollout.summary,
                "links": {"pipeline_url": pipeline_url},
            }
        )

        commit_message = f"chore(deploy-notes): {run.env} {short_sha}"
        notes_mode = plan.get("notes_mode", "commit")
        commit_url = None
        mr_url = None

        if notes_mode == "mr":
            source_branch = f"deploy-notes/{run.env}-{short_sha}-{run.id[:8]}"
            commit_result = tools.create_commit(
                project=request.gitlab_project,
                branch=source_branch,
                message=commit_message,
                path=plan["notes_path"],
                content=notes_markdown,
            )
            commit_url = commit_result.get("url")
            mr_result = tools.create_merge_request(
                project=request.gitlab_project,
                source_branch=source_branch,
                target_branch=request.ref,
                title=f"Deployment notes {run.env} {short_sha}",
                description=f"Automated deployment notes for run {run.id}",
            )
            mr_url = mr_result.get("url")
        else:
            commit_result = tools.create_commit(
                project=request.gitlab_project,
                branch=request.ref,
                message=commit_message,
                path=plan["notes_path"],
                content=notes_markdown,
            )
            commit_url = commit_result.get("url")

        self._save_event(
            session,
            run.id,
            "INFO",
            "Deployment notes written to GitLab",
            tool_name="gitlab.create_commit" if notes_mode == "commit" else "gitlab.create_mr",
            payload={"notes_path": plan["notes_path"], "commit_url": commit_url, "mr_url": mr_url},
        )
        self._save_artifact(session, run.id, "notes", f"gitlab://{request.gitlab_project}/{plan['notes_path']}")

        release_url = None
        if bool(request.options.get("create_release", False)):
            release_result = tools.create_release(
                project=request.gitlab_project,
                tag=plan["image_tag"],
                notes=f"Deployment {run.env} {short_sha}",
            )
            release_url = release_result.get("url")

        summary = (
            f"Run {run.id} deployed `{request.gitlab_project}` to `{run.env}` using `{plan['deploy_method']}`. "
            f"Image `{push_result.full_image}` ({digest})."
        )
        comment_body = (
            summary
            + f"\nPipeline: {pipeline_url}"
            + (f"\nMR: {mr_url}" if mr_url else "")
            + (f"\nRelease: {release_url}" if release_url else "")
        )
        tools.comment(project=request.gitlab_project, body=comment_body, target=pipeline_url)

        return {
            "run_id": run.id,
            "status": "SUCCESS",
            "summary": summary,
            "plan": plan,
            "inspection": inspection,
            "notes_path": plan["notes_path"],
            "pipeline_url": pipeline_url,
            "commit_url": commit_url,
            "mr_url": mr_url,
            "release_url": release_url,
            "image": {
                "uri": push_result.full_image,
                "digest": digest,
            },
            "rollout": rollout.model_dump(),
        }

    @staticmethod
    def get_run(session: Session, run_id: str) -> Run | None:
        return session.get(Run, run_id)

    @staticmethod
    def get_events(session: Session, run_id: str) -> list[Event]:
        return list(session.exec(select(Event).where(Event.run_id == run_id).order_by(Event.ts)))

    @staticmethod
    def get_artifacts(session: Session, run_id: str) -> list[Artifact]:
        return list(session.exec(select(Artifact).where(Artifact.run_id == run_id).order_by(Artifact.id)))
