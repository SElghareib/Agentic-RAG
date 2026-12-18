# Service integrations

Agentic-RAG exposes a read-only machine API for trusted services. Machine tokens do not represent human users and cannot be used with user-authenticated document, conversation, or administration endpoints.

## Contract

Base path: `/api/v1/integrations`.

| Method | Endpoint | Scope | Purpose |
|---|---|---|---|
| POST | `/token` | Client credentials | Exchange a provisioned client ID/secret for a short-lived token |
| GET | `/health` | `integrations:health` | Authenticated health check |
| POST | `/knowledge/search` | `knowledge:search` | Hybrid search over organization-shared documents |

The search endpoint returns ranked citations and an `insufficient_evidence` flag. It does not call the LLM or create a conversation. The caller controls answer composition and must preserve the citations.

## Configure a client

Generate two independent secrets: one for the client credential and one for this API's token signing key.

```bash
openssl rand -hex 32
openssl rand -hex 32
```

Configure the receiving API:

```json
{
  "nexus-oms": {
    "secret": "<same-value-as-Nexus-AGENTIC_RAG_CLIENT_SECRET>",
    "scopes": ["knowledge:search", "integrations:health"],
    "organization_ids": ["<organization-uuid>"]
  }
}
```

Set this JSON in `SERVICE_CLIENTS_JSON` and set the second random value as `SERVICE_TOKEN_SIGNING_KEY`. Set the first secret in Nexus as `AGENTIC_RAG_CLIENT_SECRET`. Configure the same organization UUID in Nexus as `AGENTIC_RAG_ORGANIZATION_ID`.

Service search is explicitly limited to documents with `visibility=organization`. Private uploads remain private even though the caller has access to the containing organization.

## Token exchange

```bash
curl -X POST http://localhost:8003/api/v1/integrations/token \
  -u "nexus-oms:$AGENTIC_RAG_CLIENT_SECRET" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=client_credentials" \
  --data-urlencode "scope=knowledge:search"
```

## Search

```bash
curl -X POST http://localhost:8003/api/v1/integrations/knowledge/search \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"organization_id":"<organization-uuid>","query":"warehouse cancellation policy","top_k":5}'
```

## Operational notes

- Client IDs are unique per caller and credentials should be unique per environment.
- Tokens are signed with `SERVICE_TOKEN_SIGNING_KEY`, not the human `API_SECRET_KEY`.
- Tokens are audience-restricted to this API and expire after 15 minutes by default.
- Requested scopes must be a subset of the registered scopes.
- Organization IDs are an explicit allowlist. Empty allowlists do not receive usable tokens.
- Remove a client from `SERVICE_CLIENTS_JSON` to revoke future token issuance; rotate its secret and signing key when responding to a suspected compromise.
- Use HTTPS between services outside local development.
