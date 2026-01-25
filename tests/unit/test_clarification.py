from pydantic import BaseModel

from mcpilot.config import settings
from mcpilot.orchestrator.planner import Planner
from mcpilot.schemas import RepoInspection, RunCreateRequest


class FakeToolsNoDefaults:
    def get_secret(self, key: str):
        return None

    def available_contexts(self):
        return {"contexts": ["dev-cluster"]}


class FakeToolsWithDefaults:
    def get_secret(self, key: str):
        if key == "kube_context":
            return "staging-cluster"
        if key == "registry_repo":
            return "registry.example.com/platform/app"
        return None

    def available_contexts(self):
        return {"contexts": ["staging-cluster", "dev-cluster"]}


class FakeInspection(BaseModel):
    files: list[str]
    has_dockerfile: bool
    has_helm_chart: bool
    has_kustomize: bool
    has_manifests: bool


def test_planner_asks_max_two_questions_when_missing_critical_inputs() -> None:
    planner = Planner(FakeToolsNoDefaults(), settings)  # type: ignore[arg-type]
    request = RunCreateRequest(gitlab_project="group/proj", ref="main")
    inspection = RepoInspection(
        files=["Dockerfile", "charts/demo/Chart.yaml"],
        has_dockerfile=True,
        has_helm_chart=True,
        has_kustomize=False,
        has_manifests=False,
    )

    output = planner.build_plan(request=request, inspection=inspection, short_sha="abcdef12")

    assert output.plan is None
    assert len(output.questions) == 2
    assert {q.id for q in output.questions} == {"cluster_context", "registry_repo"}


def test_planner_uses_defaults_and_builds_plan() -> None:
    planner = Planner(FakeToolsWithDefaults(), settings)  # type: ignore[arg-type]
    request = RunCreateRequest(gitlab_project="group/proj", ref="main")
    inspection = RepoInspection(
        files=["Dockerfile", "charts/demo/Chart.yaml"],
        has_dockerfile=True,
        has_helm_chart=True,
        has_kustomize=False,
        has_manifests=False,
    )

    output = planner.build_plan(request=request, inspection=inspection, short_sha="abcdef12")

    assert output.questions == []
    assert output.plan is not None
    assert output.plan.deploy_method == "helm"
    assert output.plan.image_tag == "abcdef12"
