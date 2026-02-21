<h1 align="center" style="font-size: 3.2rem; margin-bottom: 0.4rem;">MCPilot - Agentic CI/CD Assistant</h1>

<div align="center">
  <img src="https://images.unsplash.com/photo-1667372393119-3d4c48d07fc9?auto=format&fit=crop&w=1400&q=80" alt="Cloud native deployment infrastructure" width="760" />
</div>

<h2 align="center">Overview</h2>

MCPilot is a FastAPI-based agentic CI/CD service that deploys applications from GitLab using MCP tools.
It inspects repos, plans deployments, builds and pushes OCI images, deploys to Kubernetes, verifies rollout, and writes deployment notes back to GitLab.

<h2 align="center">Functionality</h2>

- Starts deployment runs via `POST /runs`
- Tracks run status, events, and artifacts via `GET /runs/{id}`
- Uses MCP integrations for all external operations:
  - `gitlab.*` for repo reads, commits, MRs, comments, releases
  - `oci.*` for image build/push/digest
  - `k8s.*` for helm/apply/rollout
  - `secrets.*` for credentials and defaults
- Applies policy/safety defaults:
  - non-prod by default
  - max two clarification questions when critical input is missing
  - `ALLOW_PROD=true` required for production-like envs
- Generates deployment notes at `docs/deploy-notes/<timestamp>-<env>.md`

<h2 align="center">Basic Installation</h2>

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn mcpilot.app:app --reload
```

API runs on `http://localhost:8000`.

<h2 align="center">CLI Usage</h2>

```bash
python -m mcpilot run --project platform/mcpilot --ref main --env staging
python -m mcpilot status <run_id>
```

<h2 align="center">Local Demo</h2>

```bash
./scripts/demo_e2e.sh
```

<h2 align="center">Docker Compose</h2>

```bash
docker compose up --build
```

<h2 align="center">Testing</h2>

```bash
python3 -m pytest -q
```
