# Step-by-step Plan

Work proceeds one step at a time. Each step is one session/task: implement, test, commit, stop.
Phases come from `ROADMAP.md`; only the current phase is broken into steps. Later phases are
detailed when they start.

## Tooling decisions
- Python 3.13, pip + venv, `pyproject.toml`.
- Ruff (lint + format), Pyright (type check), pytest.
- Health endpoints: `/api/v1/health/live` and `/api/v1/health/ready`.

## Phase 1 — Foundation

- [x] **F0 — Repository bootstrap.** Git repo, docs, `.gitignore`, this plan.
- [x] **F1 — Project skeleton.** `pyproject.toml` with pinned/bounded deps, `src/mellow/` package,
      ruff/pyright/pytest config, one trivial test, dev setup instructions in README.
- [x] **F2 — Settings.** pydantic-settings config from env and `.env`, `.env.example` with
      placeholders, secrets as `SecretStr`, bind address default `127.0.0.1`, validation tests.
- [x] **F3 — App factory and liveness.** `create_app()`, `/api/v1/health/live`, stable error
      shape without stack traces, tests.
- [x] **F4 — Logging.** Structured logs, request/correlation ID middleware (`X-Request-ID`),
      secret redaction, tests.
- [x] **F5 — Database.** SQLAlchemy 2.x engine/session/base for SQLite, Alembic setup with an
      initial empty migration, tests on a temporary database.
- [x] **F6 — Readiness.** `/api/v1/health/ready` checks SQLite, returns 503 with sanitized error
      when unavailable, tests.
- [~] **F7 — Foundation acceptance.** pip-tools lock files (ADR-011), fresh-clone run per README,
      ruff + pyright + pytest green,
      security review of the diff (secrets, subprocess, paths, scope), check ROADMAP criteria.

### F7 findings
- M1 fixed: settings validation errors no longer include input values.
- M2 fixed: migrations ship in the package (`python -m mellow.migrate`); production
  (`MELLOW_ENVIRONMENT=production`) reads only the process environment and requires an absolute
  database path; verified from a built wheel outside the checkout.
- L1 recorded (SECURITY §7): Host allowlist mandatory before browser/authenticated endpoints.
- L2: `chmod 600 .env` in README; systemd `UMask=0077` and `0700` data dir recorded (SECURITY §10).
- L3 fixed: wheel built with the locked setuptools; target installs the wheel, no build step.
- L4 fixed: `prepend_sys_path` removed.
- Deferred: I1 (server header), I3 (dependency audit). I2 (repo visibility): owner decision.
- FND-005 boundary: Foundation covers secrets in logs, API responses and Git. Audit events do
  not exist in Foundation; excluding secrets from them is a Phase 2 acceptance criterion.

## Later phases (detailed when started)
- Phase 2 — Core platform
- Phase 3 — MELLOW Control (PWA)
- Phase 4 — Read-only Server Manager
- Phase 5 — Media Auditor
- Phase 6 — Media Librarian and staged import
- Phase 7 — Controlled server operations
- Phase 8 — Hardening and expansion

## Notes carried forward
- Deployment: any production entry point must call `configure_logging()` before starting uvicorn
  and pass `log_config=None, access_log=False` (as `python -m mellow` does).
- Deployment: database backup/restore, absolute data path and packaged migrations are required
  before production use (SECURITY §10). Not implemented in Foundation.
- Phase 2 jobs: one `Session` per unit of work; never shared across threads or tasks.
