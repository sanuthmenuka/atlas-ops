# MCPilot MVP

MCPilot is an agentic CI/CD assistant that deploys GitLab projects through MCP tools only. This MVP provides a FastAPI service, CLI, SQLite-backed run history, policy checks, deployment-note generation, and mocked MCP mode for local development and tests.

## Stack

- Python 3.11+
- FastAPI
- SQLModel + SQLite
- Pydantic
- Pytest

## What this MVP includes

- API endpoints:
  - `POST /runs`
  - `GET /runs/{id}`
- CLI:
  - `mcpilot run --project ... --ref ... --env staging`
- MCP client abstraction:
  - tool discovery
  - capability mapping
  - typed wrappers
  - retries/timeouts
- Orchestrator:
  - repo inspection via GitLab MCP
  - clarification gating (max 2 questions)
  - plan creation and execution
  - OCI build/push/digest
  - Kubernetes deploy + rollout verify
  - deployment notes generation and GitLab commit/MR write-back
- State store in SQLite:
  - runs
  - events (with redacted payloads)
  - artifacts
- Mock MCP mode (in-process)
- Unit + integration tests
- Docker Compose local environment
- Kustomize deployment manifests
- Architecture diagram: `docs/architecture.puml`

## Repository structure

- `mcpilot/app.py`: FastAPI app and routes
- `mcpilot/cli.py`: Typer CLI
- `mcpilot/orchestrator/`: planner, policy, notes, run execution
- `mcpilot/mcp/`: MCP client, tool wrappers, mock backend
- `mcpilot/models.py`: SQLModel tables
- `config/default.yaml`: YAML config defaults
- `scripts/demo_e2e.sh`: end-to-end demo against mocked MCP
- `k8s/`: Kustomize manifests
- `tests/`: unit + integration tests

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run API:

```bash
uvicorn mcpilot.app:app --reload
```

Run CLI:

```bash
python -m mcpilot run --project platform/mcpilot --ref main --env staging
```

## Config

Configuration is loaded from `config/default.yaml` and environment variables.

Key env vars:

- `MCPILOT_MCP_MODE=mock|vendor`
- `MCPILOT_MCP_BASE_URL=http://...` (used in `vendor` mode)
- `MCPILOT_DB_URL=sqlite:///./mcpilot.db`
- `MCPILOT_CONFIG=config/default.yaml`
- `ALLOW_PROD=false|true`
- `MCPILOT_PROD_ENV_ALLOWLIST=production,prod`

## Clarification behavior

If critical data is missing/ambiguous, run status becomes `NEEDS_INPUT` and the API returns up to 2 questions.

Defaults applied when safe:

- environment: `staging`
- namespace: `staging`
- image tag: short git SHA
- deploy method: `helm` if chart exists, else `kubectl` path
- notes path: `docs/deploy-notes/<timestamp>-<env>.md`
- production deploy blocked unless `ALLOW_PROD=true`

## MCP tool usage

All external integrations are routed through MCP wrappers:

- `gitlab.*`: repo inspect, commit/MR/comment/release/pipeline URL
- `oci.*`: build, push, digest
- `k8s.*`: helm/apply/rollout/contexts
- `secrets.*`: registry + kube defaults

Tool names are discovered and mapped at runtime to support vendor naming differences.

## Docker Compose

```bash
docker compose up --build
```

Default compose mode runs with `MCPILOT_MCP_MODE=mock` unless overridden.

## Kubernetes manifests

```bash
kubectl apply -k k8s/
```

## Demo flow

```bash
./scripts/demo_e2e.sh
```

Script behavior:

1. Starts API in mock MCP mode
2. Creates run via `POST /runs`
3. Fetches run details via `GET /runs/{id}`

## Testing

```bash
pytest
```

Coverage focus:

- planning logic
- clarification gating
- notes generation
- orchestrator integration with mocked MCP

## Vendor MCP endpoint contract (assumed)

- `GET /tools` -> `{ "tools": ["gitlab.read_repo_tree", ...] }` or objects with `name`
- `POST /tools/{tool_name}` with JSON payload -> returns `{ "result": {...} }` or direct object

## Security and least privilege guidance

Use narrowly scoped credentials in MCP providers:

- GitLab token: repo read/write for notes path, MR/comment/release as needed
- Kubernetes creds: target namespace deploy/rollout read
- Registry creds: push to configured repo only
- Secrets MCP: read only required keys

MCPilot redacts secret-like keys from persisted event payloads.
