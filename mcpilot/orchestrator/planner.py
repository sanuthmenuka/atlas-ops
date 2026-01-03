from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from mcpilot.config import Settings
from mcpilot.mcp.wrappers import MCPToolLayer
from mcpilot.orchestrator.policy import PolicyGate
from mcpilot.schemas import ClarificationQuestion, RepoInspection, RunCreateRequest, RunPlan, PlanStep


@dataclass(slots=True)
class PlannerOutput:
    inspection: RepoInspection
    plan: RunPlan | None
    questions: list[ClarificationQuestion]


class Planner:
    def __init__(self, tools: MCPToolLayer, settings: Settings) -> None:
        self.tools = tools
        self.settings = settings
        self.policy = PolicyGate(settings)

    def inspect_repo(self, project: str, ref: str) -> RepoInspection:
        tree = self.tools.read_repo_tree(project=project, ref=ref)
        files = tree.files
        return RepoInspection(
            files=files,
            has_dockerfile=any(path.endswith("Dockerfile") for path in files),
            has_helm_chart=any(path.endswith("Chart.yaml") for path in files),
            has_kustomize=any(path.endswith("kustomization.yaml") for path in files),
            has_manifests=any(path.startswith("manifests/") for path in files),
        )

    def build_plan(self, request: RunCreateRequest, inspection: RepoInspection, short_sha: str) -> PlannerOutput:
        env = request.environment or self.settings.default_environment
        self.policy.ensure_environment_allowed(env)

        answers = request.answers or {}
        options = request.options or {}

        namespace = answers.get("namespace") or options.get("namespace") or self.settings.default_namespace
        cluster_context = (
            answers.get("cluster_context")
            or options.get("cluster_context")
            or self.tools.get_secret("kube_context")
        )
        registry_repo = (
            answers.get("registry_repo")
            or options.get("registry_repo")
            or self.tools.get_secret("registry_repo")
        )

        preferred_method = answers.get("deploy_method") or options.get("deploy_method")
        deploy_method = self.policy.choose_deploy_method(
            preferred=preferred_method,
            has_helm=inspection.has_helm_chart,
            has_kustomize=inspection.has_kustomize,
            has_manifests=inspection.has_manifests,
        )

        questions: list[ClarificationQuestion] = []

        if not cluster_context:
            questions.append(
                ClarificationQuestion(
                    id="cluster_context",
                    prompt="Which Kubernetes cluster context should be used for deployment?",
                    default="staging-cluster",
                )
            )

        if not registry_repo:
            questions.append(
                ClarificationQuestion(
                    id="registry_repo",
                    prompt="Which OCI registry repository should receive the built image?",
                    default="registry.example.com/team/app",
                )
            )

        has_multiple_deploy_options = inspection.has_helm_chart and (inspection.has_kustomize or inspection.has_manifests)
        if has_multiple_deploy_options and not preferred_method:
            questions.append(
                ClarificationQuestion(
                    id="deploy_method",
                    prompt="Both Helm and kubectl-compatible manifests were detected. Which deploy method do you prefer?",
                    default="helm",
                )
            )

        contexts_payload = self.tools.available_contexts()
        available_contexts = set(contexts_payload.get("contexts", []))
        if cluster_context and available_contexts and cluster_context not in available_contexts:
            confirmed = str(answers.get("confirm_unknown_cluster", "false")).lower() in {"1", "true", "yes"}
            if not confirmed:
                questions.append(
                    ClarificationQuestion(
                        id="confirm_unknown_cluster",
                        prompt=(
                            f"Cluster context '{cluster_context}' is not in MCP-discovered contexts {sorted(available_contexts)}. "
                            "Continue anyway?"
                        ),
                        default="false",
                    )
                )

        if len(questions) > 2:
            questions = questions[:2]

        if questions:
            return PlannerOutput(inspection=inspection, plan=None, questions=questions)

        notes_timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        notes_path = f"{self.settings.default_notes_path}/{notes_timestamp}-{env}.md"
        image_tag = short_sha
        notes_mode = str(options.get("notes_mode", "commit"))

        chart_path = next((path.rsplit("/", 1)[0] for path in inspection.files if path.endswith("Chart.yaml")), "charts")
        manifests_path = "manifests"

        steps = [
            PlanStep(
                step_id="build_image",
                action="Build OCI image",
                tool="oci.build_image",
                payload={"image": registry_repo, "tag": image_tag, "context": options.get("build_context", ".")},
            ),
            PlanStep(
                step_id="push_image",
                action="Push OCI image",
                tool="oci.push_image",
                payload={"full_image": f"{registry_repo}:{image_tag}"},
            ),
            PlanStep(
                step_id="resolve_digest",
                action="Resolve OCI digest",
                tool="oci.resolve_digest",
                payload={"full_image": f"{registry_repo}:{image_tag}"},
            ),
            PlanStep(
                step_id="deploy",
                action="Deploy to Kubernetes",
                tool="k8s.helm_upgrade_install" if deploy_method == "helm" else "k8s.apply_manifests",
                payload={
                    "chart_path": chart_path,
                    "manifests_path": manifests_path,
                    "cluster_context": cluster_context,
                    "namespace": namespace,
                },
            ),
            PlanStep(
                step_id="verify",
                action="Verify rollout",
                tool="k8s.rollout_status",
                payload={"cluster_context": cluster_context, "namespace": namespace},
            ),
            PlanStep(
                step_id="write_notes",
                action="Write deployment notes to GitLab",
                tool="gitlab.create_commit" if notes_mode == "commit" else "gitlab.create_mr",
                payload={"path": notes_path},
            ),
        ]

        plan = RunPlan(
            summary=f"Deploy {request.gitlab_project}@{request.ref} to {env}",
            short_sha=short_sha,
            image_tag=image_tag,
            deploy_method=deploy_method,
            cluster_context=cluster_context,
            namespace=namespace,
            registry_repo=registry_repo,
            notes_path=notes_path,
            notes_mode=notes_mode,
            steps=steps,
        )
        return PlannerOutput(inspection=inspection, plan=plan, questions=[])
