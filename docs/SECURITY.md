# Security Design

## 1. Security posture

MELLOW is a privileged-adjacent control plane. Treat it as security-sensitive even though it is single-user. A compromise of the API could expose personal files or enable server changes.

## 2. Trust boundaries

1. Browser/PWA → API: untrusted client.
2. API → Gemini: external provider; user content may leave the server.
3. Gemini → Agent Core: model output is untrusted data, never executable authority.
4. Agent Core → Tool Registry: only registered typed tools.
5. Tool Registry → host/filesystem/services: constrained local operations.
6. Media metadata and imported files: untrusted content.

## 3. Non-negotiable controls

- Never give the model a generic shell, Python execution, SQL execution, or unrestricted filesystem tool.
- Never run the API as root.
- Never expose API keys to the browser.
- Never put secrets in prompts unless absolutely necessary; default is never.
- Never trust a model-generated path, URL, command, service name or tool argument without schema and policy validation.
- Never use shell string concatenation. If subprocesses are needed, use fixed executable paths and argument arrays.
- Never permit path traversal or symlink escape from configured roots.
- Never accept a plan approval if its hash, arguments, tool version, target resource or preconditions have changed.
- Never make a write operation available in Foundation.
- Do not grant the MELLOW account Docker group membership by default.

## 4. Approval protocol

1. Agent creates a structured plan.
2. Backend validates each action against tool schema and policy.
3. Backend calculates a canonical plan hash.
4. User sees human-readable actions, targets, expected changes and risks.
5. User approves or rejects the exact plan.
6. Approval record stores plan hash, user, expiry and decision.
7. Immediately before execution, backend rechecks hash, policy, target and preconditions.
8. Any mismatch invalidates approval.
9. Execution emits audit events and a result.
10. Failed or interrupted operations are not blindly retried if they may have partially changed state.

Approval is per plan, not a standing grant. Deletion, overwrite, replacement, permission changes, service restarts and configuration changes require explicit, separate confirmation.

## 5. Risk classes

- R0: read-only, bounded inspection. No approval, but audit.
- R1: analysis and preparation only. No mutation; audit.
- R2: reversible mutation. Explicit approval.
- R3: destructive or security-sensitive mutation. Separate explicit approval, backup/recovery plan and clear impact display. Disabled until implemented and tested.

The exact operation policy is authoritative in backend code, not in prompts.

## 6. Filesystem policy

Allowed roots are configured explicitly:
- Read-only library root: `/home/tnhllby/Music`.
- Staging root proposal: `/var/lib/mellow/staging`.
- Backup/quarantine root proposal: `/var/lib/mellow/backups`.

These roots are not automatically writable. The deployment phase must create a dedicated account and narrowly scoped permissions after review. Resolve and validate real paths; reject traversal and symlinks that escape the allowed root. Use atomic writes where possible. For replacement, write and verify a temporary file, preserve the old file, then perform an approved atomic swap where filesystem semantics allow.

## 7. Network and authentication

- Tailscale-only access for v1.
- Bind API to loopback or an explicitly configured Tailscale interface.
- No router port forwarding.
- Use a strong authentication secret or device-bound session; do not rely solely on obscurity of the tailnet.
- Apply CSRF protection if cookie-based auth is used.
- Use secure, HttpOnly, SameSite cookies.
- Rate-limit authentication and approval endpoints.
- Restrict CORS to the deployed PWA origin.
- Validate WebSocket/SSE sessions if used.
- Mandatory before any browser-accessible or authenticated endpoint: reject requests whose `Host` header is not an expected name/address (DNS-rebinding protection). Keep it to a small allowlist, not a host-management framework.

## 8. Gemini and privacy

- Gemini API key is server-side environment configuration.
- Model ID is configurable.
- Do not send raw configuration files, credentials, private keys, full logs or unrelated personal file contents to Gemini.
- Send minimized, redacted context: tool summaries and only the metadata needed for the task.
- Display that AI requests use an external provider.
- AI provider failure must fail closed for mutation; deterministic read-only functions may remain available.
- Treat model output as untrusted and validate it with Pydantic schemas and policy code.

## 9. Audit and logging

Audit events should include:
- actor;
- timestamp;
- correlation ID;
- action/tool identifier and version;
- target resource;
- plan hash and approval reference;
- sanitized arguments;
- outcome and error category.

Do not log API keys, passwords, session tokens, full private file contents or unredacted environment variables. Audit records should be append-only at application level.

Logging requirements (recorded after F4 review):
- Never pass API keys or other secrets in URL query parameters; prefer authorization headers. If a provider requires a query parameter, isolate that client, keep its HTTP-library loggers from emitting URLs, and add tests that prove the secret does not reach logs.
- Media endpoints must not log raw user-controlled file paths or filenames. Log route templates or opaque resource IDs instead.
- Before introducing streaming responses or SSE, add tests for exceptions raised after the response has started (the request middleware re-raises in that case).

## 10. Operational safeguards

- Back up SQLite database before schema migrations.
- Keep a tested restore procedure.
- Pin dependencies and review updates.
- Run tests with temporary directories and mocked host commands.
- Do not execute generated scripts from the model.
- Do not let the agent update or restart itself in v1.
- Disable dangerous tools by default.

Database requirements (recorded after F5 review):
- SQLite backups use the SQLite Backup API or another consistent procedure. Copying only the `.db` file while WAL is active is not a valid backup (`-wal`/`-shm` hold committed data).
- Before production migrations, create a backup and verify it can be restored.
- Production uses an absolute database path under an application-owned data directory (e.g. `/var/lib/mellow/mellow.db`), never the default relative path.
- Alembic migrations ship inside the deployed artifact and run without depending on the working directory or a Git checkout.
- Each SQLAlchemy `Session` belongs to one operation or unit of work and is never shared concurrently between threads or tasks.
- systemd deployment: `UMask=0077`; data directory (e.g. `/var/lib/mellow`) owned by the service account with mode `0700`, so the database, WAL files and backups are not readable by other users.
