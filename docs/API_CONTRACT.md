# Initial API Contract

This document defines the initial conventions. Foundation implements only health endpoints.

## Conventions

- Prefix: `/api/v1`
- JSON request/response bodies.
- UUID identifiers.
- UTC timestamps in ISO 8601.
- Pydantic validation.
- Errors use a stable shape:

```json
{
  "error": {
    "code": "DATABASE_UNAVAILABLE",
    "message": "The database is unavailable.",
    "request_id": "uuid"
  }
}
```

Do not expose stack traces or secrets to clients.

## Foundation endpoints

### GET `/api/v1/health/live`

Returns process liveness only. Must not require Gemini or inspect the music library.

Example:

```json
{
  "status": "alive",
  "service": "mellow-api",
  "version": "0.1.0"
}
```

### GET `/api/v1/health/ready`

Checks that required local dependencies (initially SQLite) are usable. It must not call Gemini.

Example success:

```json
{
  "status": "ready",
  "checks": {
    "database": "ok"
  }
}
```

Example failure returns HTTP 503 and a sanitized error state.

## Future domain shapes

### Proposed action

```json
{
  "tool_id": "media.update_tags",
  "tool_version": "1",
  "risk": "R2",
  "target": {
    "path": "/home/tnhllby/Music/example.mp3"
  },
  "arguments": {
    "album": "Example Album"
  },
  "expected_effect": "Update only the album tag.",
  "requires_approval": true
}
```

### Plan

```json
{
  "id": "uuid",
  "status": "awaiting_approval",
  "summary": "Update one album tag.",
  "actions": [],
  "plan_hash": "sha256",
  "expires_at": "UTC timestamp"
}
```

### Job

```json
{
  "id": "uuid",
  "status": "queued",
  "progress": 0,
  "created_at": "UTC timestamp",
  "updated_at": "UTC timestamp"
}
```

These are illustrative future contracts, not endpoints to implement during Foundation.
