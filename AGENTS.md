# Instructions for Coding Agents

You are working on MELLOW Home, a safety-sensitive single-user homelab application.

## Read first
Before editing, read:
- `README.md`
- `docs/ARCHITECTURE.md`
- `docs/REQUIREMENTS.md`
- `docs/SECURITY.md`
- `docs/ROADMAP.md`
- `DECISIONS.md`
- `docs/PLAN.md` — current step and progress

## Non-negotiable rules
1. Implement only the phase and task explicitly requested by the user.
2. Do not invent or silently change architecture decisions.
3. Never add arbitrary shell execution, Python execution, SQL execution, or unrestricted filesystem tools for the AI model.
4. Never run the application as root.
5. Never access or modify `/home/tnhllby/Music` during unit tests.
6. Do not install packages or alter the actual Debian server unless explicitly requested.
7. Do not edit Navidrome configuration or restart Navidrome.
8. Do not grant Docker socket access or add users to the `docker` group.
9. Do not add secrets to source files, tests, fixtures, logs or documentation.
10. Do not create destructive operations in Foundation.
11. Use typed request/response models and validate all external data.
12. Add tests for every behavior and security-relevant branch.
13. Keep dependencies minimal and justify additions.
14. Prefer simple, readable code over speculative abstractions.
15. Never claim a test passed unless you ran it and observed the result.

## Workflow
1. Inspect the repository and report its current state.
2. Propose a short implementation plan.
3. Implement only the agreed task.
4. Run formatting, linting, type checks and tests available for the task.
5. Review the diff for secrets, unsafe subprocess use, path traversal and scope creep.
6. Summarize changed files, commands run, test results and remaining risks.
7. Stop. Do not continue to the next roadmap phase without instruction.

## Foundation-specific constraints
- Build FastAPI app factory and health endpoints only, plus configuration/database scaffolding and tests.
- `/health/live` must not depend on SQLite or Gemini.
- `/health/ready` may check SQLite only.
- Gemini integration is not part of Foundation; do not call the external API.
- Do not implement agent tools, approvals, shell access, media writes or server management yet.
- Use a local temporary/test SQLite database in tests.
- Use `.env.example` with placeholders only; `.env` must be gitignored.
- Keep the service bind address configurable. Do not expose publicly by default.
