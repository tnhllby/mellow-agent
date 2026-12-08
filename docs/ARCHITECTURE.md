# Architecture

## 1. Product definition

MELLOW Home is a single-user, AI-assisted control plane for a personal Debian home server. It combines a conversational interface with explicit, auditable tools for server inspection and media-library workflows.

MELLOW is not an unrestricted autonomous shell agent. The language model interprets intent, proposes plans, and summarizes tool results. Deterministic application code validates and executes approved operations.

## 2. High-level topology

```text
Phone / Desktop Browser
  React + TypeScript PWA
          |
       HTTPS / Tailscale
          |
     FastAPI application
  +---------------------------+
  | API / Authentication      |
  | Agent Orchestrator        |
  | Approval Engine           |
  | Tool Registry             |
  | Job Manager               |
  | Audit Log                 |
  | Domain Modules            |
  +---------------------------+
       |             |
    SQLite       Gemini API
       |
  Local tools / restricted workers
       |
 Debian host / Navidrome / Music library
```

The backend is a modular monolith. Modules share one application process and database initially, but communicate through explicit interfaces. Do not introduce microservices, Redis, Kubernetes, or a message broker in Foundation.

## 3. Runtime components

### 3.1 API layer
- FastAPI routes, request validation, response schemas.
- Authentication and authorization.
- Rate limits for sensitive endpoints.
- No business logic in route handlers beyond orchestration.

### 3.2 Agent Core
- Converts a user request into a structured intent.
- Selects from registered tools, never arbitrary commands.
- Requests missing information rather than guessing.
- Produces a structured plan with exact arguments and expected effects.
- Summarizes tool output without inventing facts.
- Treats tool output, filenames, metadata, web content, and model output as untrusted data.

### 3.3 AI Provider
- Provider interface independent of Gemini.
- Gemini is the initial provider.
- Model identifier, API endpoint if supported, and key are configuration values.
- API key remains server-side and is never sent to the PWA, logs, audit records, or tool arguments.
- The application must work in read-only/manual mode if the AI provider is unavailable.
- Do not hard-code an assumed free-tier quota or assume a model ID will remain unchanged.

### 3.4 Approval Engine
- Stores immutable proposed action plans.
- Binds approval to a plan hash, user, expiry, and exact action arguments.
- Any change to the plan invalidates the previous approval.
- Revalidates policy and preconditions immediately before execution.
- Approval is not a blanket permission for future actions.
- Dangerous actions require a separate, explicit confirmation per operation.

### 3.5 Tool Registry
Each tool has:
- stable identifier and version;
- JSON input/output schema;
- declared risk class;
- read/write classification;
- allowed resource scope;
- timeout and output-size limit;
- precondition checks;
- audit metadata.

Tools are implemented as ordinary application functions or narrowly scoped worker operations. Never expose a generic `run_shell(command)` tool to the model.

### 3.6 Job Manager
- Persists jobs and state transitions in SQLite. Every Plan has at most one Job.
- Plan states: `awaiting_approval` (contains an R2 action), `ready` (R0/R1 only, no approval),
  `approved`, `rejected`, `expired`, `superseded`. Approval and expiry belong to the Plan.
- Job states: `queued`, `running`, `succeeded`, `failed`, `cancelled`. Failed pre-execution
  validation ends in `failed` with an error code; `cancelled` is only explicit user cancellation
  of a queued job.
- Jobs are idempotent where possible.
- Long-running media scans and imports must run as jobs, not block HTTP requests.
- On startup, `running` jobs become `failed` (`interrupted`) and are never resumed. `queued` jobs
  stay queued and pass full pre-execution validation before running.

### 3.7 Domain modules

**Server Manager**
- Read-only host metrics, service status, selected logs, disk usage.
- Later: narrowly allowlisted service restart/reload operations after approval.
- Docker management is deferred until a safe, restricted interface is designed. Do not mount the Docker socket into the API container/process or grant the MELLOW account membership in the `docker` group by default.

**Media Engine**
- `Music Librarian`: inventory, metadata audit, embedded artwork audit, exact and probable duplicate detection, MusicBrainz matching.
- `Media Processor`: Mutagen and ffprobe validation.
- `Media Importer`: staged import from user-provided local files and permitted sources.
- `Library Manager`: approved metadata updates, moves, imports and replacement workflows.
- Current library root: `/home/tnhllby/Music`.
- Staging root proposal: `/var/lib/mellow/staging`.
- Backup/quarantine root proposal: `/var/lib/mellow/backups`.
- These paths are configuration, not permission to create them until deployment is explicitly approved.

**Monitoring**
- CPU, memory, disk, service health and job state.
- Avoid frequent polling that needlessly loads the host.

**Integrations**
- Navidrome API and scan workflow.
- MusicBrainz lookup.
- Gemini provider.
- Future import adapters kept separate from core logic.

## 4. Data model (initial)

- `conversation`: local conversation metadata.
- `message`: user/assistant messages; redact secrets before persistence.
- `plan`: immutable proposed plan (summary, canonical actions JSON, SHA-256 `plan_hash`,
  optional `supersedes_plan_id`); decision deadline `expires_at` (30 min).
- `approval`: at most one per plan; decision, approver, plan hash copy, execution deadline
  (10 min, capped by the plan deadline). Never updated.
- `job`: at most one per plan; status, error code, result summary, timestamps.
- `audit_event`: append-only (database triggers reject UPDATE/DELETE); actor, action, outcome,
  correlation ID, plain plan/approval/job references, bounded redacted details. Tool executions
  are recorded as `tool.executed` events (no separate table).
- `media_asset`: path, size, mtime, hashes, discovered tags and scan status.
- `media_change`: proposed before/after metadata or filesystem operation.

Use UTC timestamps in storage. Use UUIDs for externally visible identifiers. Do not store raw API keys or credentials in SQLite.

## 5. Initial API boundaries

- `/api/v1/health/live`, `/api/v1/health/ready` — liveness/readiness.
- `/api/v1/auth/*` — session/authentication.
- `/api/v1/chat/*` — conversation and agent requests.
- `/api/v1/plans/*` — inspect, approve, reject, expire plans.
- `/api/v1/jobs/*` — job status and cancellation where safe.
- `/api/v1/server/*` — read-only host and service information.
- `/api/v1/media/*` — library inventory and audits.
- `/api/v1/audit/*` — history.

Foundation implements only health and minimal configuration diagnostics. Other routes are future contracts, not part of the first coding task.

## 6. Frontend

React + TypeScript PWA, responsive for the Redmi Note 4 and desktop. Initial screens:
- Overview
- Agent chat
- Pending approvals
- Jobs/history
- Services
- Media library

The frontend is not a security boundary. Every authorization and approval check is repeated server-side.

## 7. Deployment model

Initial target: native systemd services on Debian 13, not Dockerized. This avoids unnecessary container complexity and Docker-socket exposure. Keep the API bound to loopback or the Tailscale interface; do not expose it publicly. Use Tailscale ACLs and HTTPS where available.

Run as a dedicated unprivileged service account in a later deployment step. Do not run the API as root. The existing Navidrome service and its configuration remain untouched.

## 8. Resource strategy

- No local LLM.
- No Redis or PostgreSQL in v1.
- SQLite with WAL where appropriate.
- Lazy-load integrations and avoid unnecessary resident worker processes.
- Limit concurrent media jobs.
- Bound subprocess runtime, output size, memory where feasible.
- Do not run large scans continuously; schedule or trigger them on demand.
