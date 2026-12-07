# Roadmap

## Phase 0 — Architecture baseline
- [x] Select Python + FastAPI backend.
- [x] Select React + TypeScript PWA.
- [x] Select SQLite for v1.
- [x] Select Gemini provider abstraction.
- [x] Establish approval-first execution policy.
- [x] Establish modular monolith architecture.
- [x] Define Tailscale-only initial access.
- [x] Define media library and staging boundaries.

## Phase 1 — Foundation
Deliver:
- Python package and project configuration.
- FastAPI application factory.
- Settings loaded from environment.
- SQLite connection and SQLAlchemy base.
- Alembic migration setup.
- `/api/v1/health/live`.
- `/api/v1/health/ready`.
- Structured logging with request IDs and redaction.
- Pytest suite.
- Developer documentation and `.env.example`.

Acceptance criteria:
- Fresh clone can install dependencies and run locally using documented steps.
- Liveness endpoint works without database or Gemini.
- Readiness accurately reports SQLite availability.
- No Gemini API call is required for startup or health.
- Tests pass without access to real music files or host services.
- No destructive tool or shell execution interface exists.
- Secrets are not committed or returned in API responses.
- Ruff (or equivalent) and type checking pass.

## Phase 2 — Core platform
- Authentication suitable for a single-user Tailscale deployment.
- SQLite models and migrations for plans, approvals, jobs and audit events.
- Tool registry and typed tool interface.
- Approval state machine and plan hashing.
- Persistent job manager.
- Tests for stale approvals, changed plans, expiry and duplicate execution.

Acceptance criteria:
- An unapproved write action cannot execute.
- A changed plan cannot reuse an old approval.
- Every tool execution is auditable.
- No arbitrary shell tool exists.

## Phase 3 — MELLOW Control
- React + TypeScript + PWA.
- Overview, chat shell, approvals, jobs/history.
- Responsive mobile layout for Redmi Note 4.
- Server-side authorization for every action.
- No secrets stored in frontend bundle or local storage.

## Phase 4 — Read-only Server Manager
- Host metrics and disk usage.
- Navidrome status and selected logs.
- Named read-only systemd queries.
- Docker remains disabled until separately designed.

## Phase 5 — Media Auditor
- Read-only inventory of `/home/tnhllby/Music`.
- Metadata audit with Mutagen.
- ffprobe integrity checks.
- Artwork inventory.
- Exact duplicate hashes.
- Reports and confidence labels.
- Never mutate files.

## Phase 6 — Media Librarian and staged import
- MusicBrainz candidate matching.
- Proposed metadata edits and preview.
- Staging and validation.
- Local file import.
- Permitted source adapters.
- Approved tag edits and file operations.
- Backups/quarantine and recovery.

## Phase 7 — Controlled server operations
- Carefully allowlisted service operations.
- Explicit approvals, preconditions and audit.
- Docker support only if a restricted helper can be designed without broad daemon access.

## Phase 8 — Hardening and expansion
- Backup/restore drills.
- Security review by Codex.
- Resource profiling on the actual M83.
- Additional integrations and model providers.

## Scope rule

Each phase must be usable and tested before the next phase begins. Do not ask a coding agent to implement multiple phases in one task.
