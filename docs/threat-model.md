# Threat model

## Assets

- Uploaded documents and extracted chunks
- Organization membership and private-document boundaries
- JWT signing secret and provider API keys
- Conversation history and citations

## Trust boundaries

1. Browser → FastAPI over HTTP.
2. FastAPI → PostgreSQL.
3. API → Redis → Celery worker.
4. Worker/API → local model files and external Qwen API.

## Threats and controls

| Threat | Current control | Residual gap |
|---|---|---|
| Cross-organization access | Organization filters + membership checks | Application-level; no RLS |
| Private document leak | Shared visibility SQL clause | Requires disciplined reuse |
| Fake file upload | MIME allowlist + PDF/DOCX signatures + UTF-8 check | No antivirus or deep parser sandbox |
| Path traversal | Deterministic storage paths, sanitized suffixes | Local volume still requires OS permissions |
| Duplicate ingestion race | Partial unique indexes + integrity handling | File/database crash window remains |
| Prompt injection | Input regex guardrail, grounded prompt | Not a complete defense |
| Secret leakage | Environment variables, non-root containers | Secret manager not implemented |
| Abuse | Per-IP rate limiting | Not per-user; no quota/billing |
| Excessive CORS trust | Configurable origin allowlist | Deployment must set it correctly |

## High-priority follow-ups

- Add PostgreSQL RLS or a documented decision to retain application-level authorization.
- Add dependency and container scanning to CI.
- Add secret management and rotation guidance.
- Add backup/restore and disaster-recovery tests.
- Evaluate document parser isolation for untrusted files.
