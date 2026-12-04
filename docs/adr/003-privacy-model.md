# ADR 003: Privacy model

## Status
Accepted

## Context
Assistive narration may include sensitive images, transcripts, and page text.

## Decision
- Encrypt stored files/transcripts with per-user keys via `KeyManager` (Fernet derived from master key).
- Retention: `session`, `24h`, or `7d`, enforced by cleanup job.
- `DELETE /api/privacy/me` removes sessions, segments, QA, chunks/vectors, and files; tests assert emptiness.
- Structured logs redact image bytes, transcripts, page text, and secrets.
- Local mode: zero third-party AI uploads.

## Consequences
Operators can prove deletion. Logs remain useful for latency without leaking content.
