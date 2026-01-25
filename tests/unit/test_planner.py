from mcpilot.config import settings
from mcpilot.orchestrator.planner import Planner
from mcpilot.schemas import RepoInspection, RunCreateRequest


class FakeTools:
    def get_secret(self, key: str):
        data = {
            "kube_context": "staging-cluster",
            "registry_repo": "registry.example.com/platform/mcpilot",
        }
        return data.get(key)

    def available_contexts(self):
        return {"contexts": ["staging-cluster"]}


def test_helm_preferred_when_chart_exists() -> None:
    planner = Planner(FakeTools(), settings)  # type: ignore[arg-type]
    request = RunCreateRequest(gitlab_project="platform/mcpilot", ref="main")
    inspection = RepoInspection(
        files=["charts/mcpilot/Chart.yaml", "manifests/deploy.yaml"],
        has_dockerfile=True,
        has_helm_chart=True,
        has_kustomize=False,
        has_manifests=True,
    )

    output = planner.build_plan(request=request, inspection=inspection, short_sha="1234abcd")

    assert output.plan is not None
    assert output.plan.deploy_method == "helm"
    assert output.plan.steps[3].tool == "k8s.helm_upgrade_install"
