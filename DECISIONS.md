# Architecture Decision Records

## ADR-001 — Modular monolith
**Status:** Accepted

Use one Python application with explicit domain modules rather than microservices. This reduces RAM use and operational complexity on the ThinkCentre M83. Modules may be extracted later when a concrete need exists.

## ADR-002 — FastAPI and Python
**Status:** Accepted

Use Python/FastAPI for API, orchestration and domain logic. Python also provides a strong media-processing ecosystem. Avoid adding a second backend runtime without a demonstrated requirement.

## ADR-003 — React + TypeScript PWA
**Status:** Accepted

Use one responsive web application for the Redmi Note 4 and desktop. No native Android app in v1.

## ADR-004 — SQLite for v1
**Status:** Accepted

Use SQLite for single-user state, audit records, approvals and jobs. Reconsider PostgreSQL only when usage or concurrency requires it.

## ADR-005 — Gemini behind a provider interface
**Status:** Accepted

Start with Gemini, but isolate provider-specific API calls behind an interface. Model identifier and credentials are configuration. No provider is allowed to execute tools directly.

## ADR-006 — Approval-first mutations
**Status:** Accepted

Every state-changing operation requires approval. Approval is bound to an immutable plan hash and expires. Destructive/security-sensitive actions require separate confirmation and recovery planning.

## ADR-007 — No arbitrary shell tool
**Status:** Accepted

The model can call only typed, registered tools. No generic command execution tool is exposed.

## ADR-008 — Tailscale-only access
**Status:** Accepted for v1

Do not expose MELLOW publicly. Use Tailscale and server-side authentication. Revisit only if there is a concrete need.

## ADR-009 — Staged media operations
**Status:** Accepted

New media is validated in staging. The existing library remains unchanged until a specific plan is approved. Replacements preserve the old file until the new file is verified.

## ADR-010 — Native systemd deployment initially
**Status:** Accepted for initial deployment

Avoid Dockerizing MELLOW initially. This keeps the runtime simple and avoids broad Docker daemon access. Deployment is a later, separately approved task.

## ADR-011 — Dependency locking with pip-tools
**Status:** Accepted (to be introduced in F7)

`pyproject.toml` declares bounded ranges. `pip-compile --generate-hashes` (pip-tools, dev-only) produces committed `requirements.txt` (runtime) and `requirements-dev.txt` (dev) with exact versions and SHA-256 hashes. Deployment installs with `pip install --require-hashes --no-deps -r requirements.txt`, then the project with `--no-deps`. Upgrades are deliberate regenerations reviewed as diffs. Revisit `pylock.toml` (PEP 751) once pip's support is no longer experimental.

