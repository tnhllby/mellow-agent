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
  
  ## Implementation Discipline

MELLOW is intentionally a small, resource-efficient modular monolith. Avoid unnecessary complexity.

### Scope

- Implement only the explicitly requested task.
    
- Do not add features, abstractions, dependencies, services, configuration options, or infrastructure unless required by the task.
    
- Do not anticipate future phases by implementing their functionality early.
    
- Prefer the smallest correct change over a generalized framework.
    
- Do not refactor unrelated code.
    

### Efficiency

- Inspect only files relevant to the current task.
    
- Reuse existing code and patterns where appropriate.
    
- Do not repeatedly read or summarize documents whose requirements are already clear.
    
- Do not repeat expensive checks unless relevant files changed or a previous check failed.
    
- Do not use subagents or parallel implementation unless explicitly requested.
    
- Avoid generating large documentation sections that duplicate existing material.
    

### Dependencies

- Python standard library first.
    
- Add a dependency only when the task genuinely requires it.
    
- Explain the purpose and maintenance cost of every new dependency.
    
- Do not introduce additional services or infrastructure without approval.
    

### Decisions

- Follow existing ADRs and accepted architecture.
    
- Do not silently change architectural decisions.
    
- If a small implementation choice is obvious and reversible, make it and report it briefly.
    
- If a decision changes scope, security, dependencies, or architecture, stop and ask.
    

### Reporting

After each task, report only:

1. What changed.
    
2. Tests executed and results.
    
3. Security or architectural decisions.
    
4. Remaining blockers.
    

Do not repeat the full project architecture or previous reports.

### Safety

- Never expand permissions or introduce unrestricted execution.
    
- Never access production data or modify the live server unless explicitly authorized.
    
- Preserve the approval-before-mutation principle.
    
- A passing test suite does not justify expanding the task scope.
