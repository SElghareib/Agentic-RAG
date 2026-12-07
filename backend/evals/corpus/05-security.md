# Security and access control

Requests use JWT bearer authentication. Organization membership is checked before organization-scoped operations.

Every search filters by organization_id. Documents have organization or private visibility. Organization documents are readable by every member. Private documents are readable only by their uploader.

The visibility condition is reused for search, document listing, document detail, duplicate detection, and chunk lookup. Authorization is enforced in application SQL, not PostgreSQL row-level security.

There are no roles, sharing lists, or administrator overrides beyond the two visibility modes. JSONB metadata exists, but there is no general metadata-filter query API.

Rate limiting is per client IP with a default of 60 requests per minute. It is not per user. CORS currently allows all origins and must be tightened for production.
