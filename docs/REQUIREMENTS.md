# Requirements

## 1. Product goals

1. Provide a convenient mobile-first control panel for the home server.
2. Offer AI-assisted natural-language interaction through Gemini.
3. Keep all server and media changes under explicit user approval.
4. Audit every proposed and executed action.
5. Organize and validate the existing music library without damaging it.
6. Keep the system lightweight enough for an i5-4590T / 8 GB RAM host.

## 2. Functional requirements

### Foundation (FND)
- FND-001: Application starts from a documented local development command.
- FND-002: FastAPI exposes `/api/v1/health/live` and `/api/v1/health/ready`.
- FND-003: Health response distinguishes application liveness from database readiness.
- FND-004: Configuration is loaded from environment variables and a local `.env` file for development.
- FND-005: Secrets are excluded from logs, API responses, Git and audit events.
- FND-006: SQLite database is initialized through migrations.
- FND-007: Automated tests cover health, configuration validation and database connectivity.
- FND-008: API version prefix is `/api/v1`.
- FND-009: Structured logs include request/correlation IDs and redact sensitive values.

### Agent and approvals (later phase)
- AGT-001: AI output is parsed into a validated structured plan.
- AGT-002: AI cannot invoke arbitrary shell commands.
- AGT-003: Every state-changing tool requires approval.
- AGT-004: Approval is bound to exact plan content and expires.
- AGT-005: Changed arguments invalidate approval.
- AGT-006: Tool execution rechecks authorization and preconditions.
- AGT-007: Read-only tools are explicitly registered and scoped.
- AGT-008: Tool results are size-limited and treated as untrusted data.

### Media (later phase)
- MED-001: Inventory scans are read-only.
- MED-002: Initial supported formats: MP3, M4A, FLAC.
- MED-003: Metadata audit reports title, artist, album, track number, date and artwork presence.
- MED-004: File integrity checks use ffprobe or equivalent validation.
- MED-005: Exact duplicate detection uses cryptographic hashes; acoustic similarity is a separate, lower-confidence feature.
- MED-006: External metadata matches include source and confidence; never silently overwrite tags.
- MED-007: Every mutation is previewed and approved.
- MED-008: Imports are staged and validated before entering the library.
- MED-009: Replacement retains the old file in a recoverable backup/quarantine location until verification.
- MED-010: The library root is configurable and defaults to `/home/tnhllby/Music`.

### Server management (later phase)
- SRV-001: Initial system inspection is read-only.
- SRV-002: Only named services and operations are eligible for later management.
- SRV-003: Docker management is disabled until a separate security design is approved.
- SRV-004: No arbitrary sudo or shell command execution.

## 3. Non-functional requirements

- NFR-001: Single-user deployment in v1.
- NFR-002: API should remain responsive during background scans.
- NFR-003: Mutating jobs must be durable and auditable.
- NFR-004: AI provider outage must not prevent non-AI health checks and deterministic operations.
- NFR-005: Mobile UI should work on a small Android display.
- NFR-006: No public internet exposure in v1.
- NFR-007: Dependencies must be pinned or bounded and reproducible.
- NFR-008: Tests must not access the real music library or host services by default.
- NFR-009: Destructive operations must be impossible in Foundation.
- NFR-010: All user-facing times are localized in the UI; storage uses UTC.

## 4. Explicit non-goals for v1

- Multi-user accounts and role administration.
- Autonomous operation without approval.
- Arbitrary terminal access.
- Local LLM inference.
- Public-facing deployment.
- Automatic copyrighted music acquisition or DRM circumvention.
- Automatic deletion of duplicates.
- Automatic mass retagging or folder reorganization.
- Docker socket access.
- Self-modifying code or agent-managed deployments.
