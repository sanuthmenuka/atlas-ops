You are a senior staff software engineer building an MVP called “MCPilot” (name can be changed): an agentic CI/CD assistant that deploys apps from GitLab using Docker/Kubernetes and OCI artifacts, and writes deployment notes back to the GitLab repo.

IMPORTANT CLARIFICATION
You MUST NOT implement MCP servers. Vendor-provided MCP servers already exist.
You are building an MCP CLIENT that calls those servers/tools.

GOAL
Build an agentic AI service that can:

1. Deploy applications using Docker and/or Kubernetes.
2. Work with GitLab repos and pipelines.
3. Build and publish OCI images to an OCI registry.
4. Generate deployment/release notes and commit them back into the GitLab repo (and optionally create/update GitLab Releases).
5. Ask for clarification when required info is missing or actions are risky/ambiguous.
6. Use MCP tools for ALL external integrations (GitLab, Kubernetes, OCI registry, secrets/config).

OUTPUT EXPECTATION
Deliver a working MVP that contractors can run locally and in staging.
Repository must include:

- A service (API) + CLI
- MCP client/tooling layer (schemas + adapters)
- Local dev environment (Docker Compose) with mocked MCP endpoints OR vendor MCP endpoints configurable
- K8s deployment manifests (Helm chart or Kustomize)
- Clear README + demo flow
- Unit + integration tests (mock MCP responses)

SCOPE (MVP)
Primary path: Kubernetes deployment (helm preferred if chart exists; else kubectl apply/kustomize).
Secondary path (optional): Docker deployment (single host) if easy.
Use SQLite for MVP state. Keep it small and implementable.

CORE USER STORY (MVP)
“As a DevOps engineer, I can point the agent at a GitLab project + ref, and it will:

- inspect the repo,
- ask clarifying questions if needed,
- build an OCI image,
- push it to a configured OCI registry,
- deploy to a Kubernetes cluster,
- verify rollout,
- generate deployment/release notes,
- commit those notes back into the GitLab repo (or open an MR, configurable),
- and optionally add a note/comment to the MR/pipeline.”

CLARIFICATION BEHAVIOR (MANDATORY)
Ask for missing or ambiguous details, max TWO questions at a time.
Ask before destructive actions.
Default assumptions if unanswered:

- environment = “staging”
- namespace = “staging”
- image tag = short git SHA
- deploy method = helm if chart exists, else kubectl apply/kustomize
- notes path = docs/deploy-notes/<timestamp>-<env>.md
- do NOT deploy to prod by default

EXTERNAL INTEGRATIONS (MANDATORY VIA MCP)
All external operations must go through vendor MCP tools.
DO NOT call GitLab/Kubernetes/registry APIs directly except through MCP.

Assume these MCP tools exist (names are illustrative; discover actual tool names at runtime and map them):

- gitlab.\* (read repo tree, read file, create commit, create MR, comment, create release, get pipeline URL)
- oci.\* (build image, push image, resolve digest, list tags)
- k8s.\* (apply manifests, helm upgrade/install, rollout status, get pods/events/logs)
- secrets.\* (get gitlab token, kube creds/context, registry creds, config vars)

You must implement a clean MCP client abstraction:

- Tool discovery and capability checks
- Strongly typed request/response schemas (or JSON schema validation)
- Timeouts, retries, and redaction of secrets in logs

ARCHITECTURE
Implement as a small service with:

- Orchestrator/Planner (agent loop that turns intent -> plan -> tool calls)
- Policy & Safety Layer (preflight checks, allowlists, confirmations, no prod default)
- MCP Tool Layer (client wrappers + schemas + mocks)
- State Store (persist runs, plans, events, artifacts)
- Notes Generator (summaries + links + deployed versions)

Expose:

- POST /runs { gitlab_project, ref, environment?, deploy_target?, options? }
- GET /runs/:id
  Also provide:
- CLI: mcpilot run --project ... --ref ... --env staging

TECH STACK (PICK ONE AND COMMIT)
Option A (TypeScript):

- Node 20+, Fastify, Prisma/Drizzle, zod for validation, vitest for tests
  Option B (Python):
- Python 3.11+, FastAPI, SQLModel, pydantic, pytest
  Choose ONE and implement consistently.

DATA MODEL (MVP)
Persist at minimum:

- Run(id, created_at, status, gitlab_project, ref, env, plan_json, result_json, notes_path, errors)
- Event(id, run_id, ts, level, message, tool_name, payload_redacted)
- Artifact(id, run_id, type=image|manifest|notes, uri, digest)

AGENTIC RUN FLOW

1. Intake request -> create Run(status=PLANNING)
2. GitLab MCP:
   - detect repo structure: Dockerfile, helm chart, kustomize, manifests
   - detect existing .gitlab-ci.yml (informational for MVP)
3. If critical info missing, ask up to 2 questions:
   - Which cluster/context? Which namespace?
   - Which registry/repo path? Any required build args?
   - Deploy method preference if multiple options exist?
4. Create plan (store plan_json):
   - build OCI image (tag=sha)
   - push to OCI registry, record digest
   - deploy (helm upgrade --install OR kubectl apply/kustomize)
   - verify: rollout status, basic health signals
   - generate notes markdown
   - write notes back to GitLab: commit directly OR create MR (config)
   - add comment to MR/pipeline with summary + links
5. Execute plan with:
   - per-step timeouts
   - retries/backoff for transient failures
   - idempotency: re-running should not duplicate notes excessively (e.g., unique filename)
6. Mark Run status SUCCESS/FAILED with result_json + artifacts

NOTES REQUIREMENTS
Notes MUST include:

- timestamp (UTC), env, git SHA/ref
- image tag and digest (OCI)
- registry URI
- deploy method (helm/kubectl), cluster/context, namespace
- what was applied/changed (best effort: helm release version, manifest list, resource kinds)
- verification results (rollout status summary)
- links (best effort): pipeline URL, MR URL, release URL
  Store notes at: docs/deploy-notes/<timestamp>-<env>.md
  Commit message: “chore(deploy-notes): <env> <shortsha>”

SECURITY / POLICY (MVP)

- Never deploy to prod unless ALLOW_PROD=true and env is allowlisted
- Redact secrets in logs/events/state
- Confirm before deleting resources or applying to unknown cluster
- Validate k8s context + namespace preflight
- Document required token scopes/permissions (least privilege)

LOCAL DEV & TESTING

- Provide docker-compose.yml to run API + DB.
- Provide a mock MCP mode (local stub endpoints or in-process mock) for integration tests.
- Unit tests: planning logic, clarification gating, notes generation.
- Integration tests: orchestrator calling mocked MCP tools.
- One e2e demo script:
  - creates a Run
  - uses mocked MCP to simulate repo -> build -> deploy -> notes commit

DELIVERABLES

- Architecture diagram (PlantUML)
- README with:
  - setup
  - env vars
  - demo commands
  - how to point at vendor MCP endpoints
- Production-ish config:
  - env var configuration + one YAML config file
  - structured logging
  - minimal observability (request IDs; run IDs)

NOW START BUILDING

1. Propose folder structure and MCP client abstractions (tool discovery + typed wrappers).
2. Implement API + planner + state store.
3. Implement mock MCP mode for tests/local demo (NOT MCP servers; just mocks in your app).
4. Implement run execution + notes generator + GitLab commit/MR action via MCP.
5. Add docs, tests, demo script, and K8s deployment manifests.
