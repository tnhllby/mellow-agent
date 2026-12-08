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

### F7 open findings (awaiting decision)
- M1: settings validation errors print input values (incl. mistyped secrets) to stderr
  before the redacting logger exists.
- M2: installed artifact lacks migrations; `.env` and default DB path depend on the working
  directory (acceptance check 7 fails; deployment blocker).
- L1: no Host header validation (DNS rebinding) — required before any sensitive endpoint.
- L2: `.env` and `mellow.db` created world-readable (0644).
- L3: runtime install builds the project with unpinned, unhashed setuptools (build isolation).
- L4: `alembic.ini` `prepend_sys_path = .` puts the working directory on `sys.path`.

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
