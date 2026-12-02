# Security Policy

## Reporting a vulnerability

Please report privately; do not open a public issue. Use GitHub's "Report a vulnerability" (private security advisory) on this repository. Include the affected endpoint or file, steps to reproduce, and the impact you see.

Expect an acknowledgement within a few days. This is a personal project maintained part-time, with no bug bounty and no guaranteed fix timeline.

## Supported versions

Only the latest commit on `main` is supported.

## Security model, honestly

| Area | What exists | What does not |
|---|---|---|
| Authentication | JWT bearer tokens (HS256), bcrypt password hashes | No refresh tokens, no token revocation, no MFA, no email verification |
| Tenant isolation | `organization_id` filters in application queries | No Postgres row-level security |
| Document access | `organization` or `private` visibility per document | No roles, groups or sharing lists |
| Rate limiting | Per client IP (default 60/min) via slowapi | Not per user; the in-memory limiter is per process and not shared across replicas |
| Prompt injection | Regex checks on user input; optional LLM check; the prompt tells the model to answer only from context | Cannot reliably stop injection carried inside uploaded documents |
| Output filtering | Optional email/phone masking for non-streaming answers | Streamed answers are not filtered |
| Uploads | Type and size limits, filenames never used as paths, SHA-256 hash | No malware scanning; type is taken from the client's declared content type |
| Secrets | Read from environment variables | `API_SECRET_KEY` has an insecure default in development; the app refuses to start with it when `ENVIRONMENT=production` |
| Transport | None built in | Terminate TLS in front of the API; CORS currently allows all origins and must be restricted for production |

## Deployment checklist

- [ ] Set a long random `API_SECRET_KEY` and `ENVIRONMENT=production`
- [ ] Change the default database credentials; do not expose Postgres or Redis publicly
- [ ] Restrict CORS origins in `app/main.py`
- [ ] Serve behind HTTPS
- [ ] Keep `DEBUG=false` (debug mode returns exception text in 500 responses)
- [ ] Back up the database and the uploads volume
- [ ] Remember that question text and retrieved document excerpts are sent to the LLM provider (DashScope); do not ingest data you cannot send there

## Known gaps

These are open weaknesses, not secrets: no revocation of issued tokens, no per-user rate limits, and documents are trusted as LLM context. Contributions that close them are welcome.
