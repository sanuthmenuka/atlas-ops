from __future__ import annotations

from dataclasses import dataclass

from mcpilot.config import Settings


class PolicyError(RuntimeError):
    pass


@dataclass(slots=True)
class PolicyGate:
    settings: Settings

    def ensure_environment_allowed(self, environment: str) -> None:
        env = environment.lower()
        if env in {item.lower() for item in self.settings.prod_env_allowlist} and not self.settings.allow_prod:
            raise PolicyError(
                "Production deployment blocked: set ALLOW_PROD=true and allowlist the environment to proceed"
            )

    @staticmethod
    def choose_deploy_method(preferred: str | None, has_helm: bool, has_kustomize: bool, has_manifests: bool) -> str:
        if preferred:
            return preferred
        if has_helm:
            return "helm"
        if has_kustomize or has_manifests:
            return "kubectl"
        raise PolicyError("Unable to determine deploy method; no helm chart or manifests found")
