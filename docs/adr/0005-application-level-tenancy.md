# ADR 0005: Tenant isolation and document visibility in application queries

Status: Accepted (not yet validated at runtime)

## Context
Users belong to organizations and some documents should be visible only to their uploader.

## Decision
Every chunk and document query filters by `organization_id`; document visibility (`organization` or `private`) is enforced by a shared SQL clause (`visible_documents_clause`, `chunk_access_clause`) used by search, listing, chunk lookup and duplicate detection. Membership comes from the JWT user and the optional `X-Organization-ID` header.

## Consequences
+ Simple, easy to test, no per-request database role switching.
- Not defence in depth: Postgres row-level security would protect against a query that forgets the filter; this design does not.
- No roles, groups or sharing lists. Adding them means extending the clause helpers and the schema.
