# MELLOW Home — Technical Package

**Status:** Architecture baseline v1.0  
**Target host:** Lenovo ThinkCentre M83, Debian 13, 8 GB RAM  
**Primary user:** single-user personal homelab  
**Primary goals:** safe server management, music library management, controlled AI-assisted workflows.

## Package contents

- `docs/ARCHITECTURE.md` — system architecture and component boundaries.
- `docs/REQUIREMENTS.md` — functional and non-functional requirements.
- `docs/SECURITY.md` — threat model, permissions, approval rules and operational safeguards.
- `docs/API_CONTRACT.md` — initial API shape and domain objects.
- `docs/ROADMAP.md` — phased implementation plan and acceptance criteria.
- `AGENTS.md` — instructions for Claude Code and Codex.
- `DECISIONS.md` — architecture decision records.

## Baseline decisions

| Area | Decision |
|---|---|
| Backend | Python 3.12+ compatible code, FastAPI |
| Frontend | React + TypeScript + PWA |
| Database | SQLite, SQLAlchemy 2.x, Alembic |
| AI | Gemini through a provider abstraction; model ID configurable |
| Media metadata | Mutagen, ffprobe |
| Music identification | MusicBrainz integration, confidence-scored suggestions |
| Deployment | Debian 13, systemd |
| Remote access | Tailscale-only initially |
| Architecture | Modular monolith |
| Execution | Allowlisted tools; no arbitrary model-generated shell commands |
| Approval | Required for every state-changing action |

The current music library is `/home/tnhllby/Music` (approximately 11 GB, 1,248 audio files in the first audit). Navidrome currently reads this directory as user `navidrome`. Preserve this working setup.

## Important scope boundary

This package describes the approved target architecture. It does not authorize deployment, permission changes, package installation, downloads, file moves, tag edits, service restarts, or any other mutation on the home server. Foundation implementation should happen in a Git working copy and be tested before deployment.

## Development setup

Requires Python 3.13.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # local settings; never commit .env
```

Checks (run all before committing):

```bash
ruff format --check .
ruff check .
pyright
pytest
```

Create or upgrade the SQLite database (path from `MELLOW_DATABASE_PATH`, default `./mellow.db`).
The application never creates the database itself; it must be migrated first:

```bash
alembic upgrade head
```

Run locally (binds to `MELLOW_HOST`:`MELLOW_PORT`, default `127.0.0.1:8000`):

```bash
python -m mellow
curl http://127.0.0.1:8000/api/v1/health/live    # process alive (no DB check)
curl http://127.0.0.1:8000/api/v1/health/ready   # 200 if SQLite usable, else 503
```

Logs are JSON lines on stderr. Every response carries an `X-Request-ID` header; the same ID
appears in error bodies and in all log lines for that request. Query strings, request headers
and configured secrets are never logged.
