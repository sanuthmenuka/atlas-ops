from __future__ import annotations

import json
import os

import httpx
import typer

app = typer.Typer(help="MCPilot CLI")


def _api_url(value: str | None) -> str:
    return value or os.getenv("MCPILOT_API_URL", "http://localhost:8000")


@app.command()
def run(
    project: str = typer.Option(..., "--project"),
    ref: str = typer.Option(..., "--ref"),
    env: str = typer.Option("staging", "--env"),
    api_url: str | None = typer.Option(None, "--api-url"),
    namespace: str | None = typer.Option(None, "--namespace"),
    cluster_context: str | None = typer.Option(None, "--cluster-context"),
    registry_repo: str | None = typer.Option(None, "--registry-repo"),
    notes_mode: str = typer.Option("commit", "--notes-mode"),
):
    options: dict[str, str] = {"notes_mode": notes_mode}
    if namespace:
        options["namespace"] = namespace
    if cluster_context:
        options["cluster_context"] = cluster_context
    if registry_repo:
        options["registry_repo"] = registry_repo

    payload = {
        "gitlab_project": project,
        "ref": ref,
        "environment": env,
        "options": options,
    }
    base_url = _api_url(api_url)

    with httpx.Client(timeout=60) as client:
        response = client.post(f"{base_url}/runs", json=payload)
        response.raise_for_status()

    typer.echo(json.dumps(response.json(), indent=2))


@app.command()
def status(run_id: str = typer.Argument(...), api_url: str | None = typer.Option(None, "--api-url")):
    base_url = _api_url(api_url)
    with httpx.Client(timeout=30) as client:
        response = client.get(f"{base_url}/runs/{run_id}")
        response.raise_for_status()
    typer.echo(json.dumps(response.json(), indent=2))


if __name__ == "__main__":
    app()
