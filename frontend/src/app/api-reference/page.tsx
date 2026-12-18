"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { API_URL } from "@/lib/api";

type Endpoint = {
  method: "GET" | "POST";
  path: string;
  description: string;
  auth: string;
  output: string;
};

const endpoints: Endpoint[] = [
  {
    method: "POST",
    path: "/api/v1/integrations/token",
    description: "Exchange a registered machine client ID and secret for a short-lived service token.",
    auth: "HTTP Basic client credentials · client_credentials grant",
    output: "access_token, token_type, expires_in, and granted scope",
  },
  {
    method: "GET",
    path: "/api/v1/integrations/health",
    description: "Check the integration API using an authenticated machine identity.",
    auth: "Bearer service token · integrations:health",
    output: "Service status and contract version",
  },
  {
    method: "POST",
    path: "/api/v1/integrations/knowledge/search",
    description: "Run hybrid retrieval over documents explicitly shared with the requested organization.",
    auth: "Bearer service token · knowledge:search",
    output: "Ranked citations, insufficient_evidence, and retrieval latency",
  },
];

const tokenExample = `curl -X POST "$RAG_API/api/v1/integrations/token" \\\
  -u "$CLIENT_ID:$CLIENT_SECRET" \\\
  -H "Content-Type: application/x-www-form-urlencoded" \\\
  --data-urlencode "grant_type=client_credentials" \\\
  --data-urlencode "scope=knowledge:search"`;

const searchExample = `curl -X POST "$RAG_API/api/v1/integrations/knowledge/search" \\\
  -H "Authorization: Bearer $ACCESS_TOKEN" \\\
  -H "Content-Type: application/json" \\\
  -d '{"organization_id":"<organization-uuid>","query":"cancellation policy","top_k":5}'`;

function Glyph({ name }: { name: "arrow-left" | "check" | "code" | "copy" | "external" | "search" | "shield" }) {
  const symbols = {
    "arrow-left": "←",
    check: "✓",
    code: "{ }",
    copy: "▣",
    external: "↗",
    search: "⌕",
    shield: "◇",
  };
  return <span className="rag-api-glyph" aria-hidden="true">{symbols[name]}</span>;
}

function CopyButton({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setFailed(false);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
      setFailed(true);
    }
  }

  return (
    <button type="button" className="rag-api-copy" onClick={() => void copy()} aria-label={label}>
      {copied ? <Glyph name="check" /> : <Glyph name="copy" />}
      {copied ? "Copied" : label}
      {failed && <span role="status"> · Clipboard unavailable</span>}
    </button>
  );
}

export default function ApiReferencePage() {
  const [query, setQuery] = useState("");
  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    if (!normalized) return endpoints;
    return endpoints.filter(endpoint =>
      [endpoint.method, endpoint.path, endpoint.description, endpoint.auth, endpoint.output]
        .some(value => value.toLowerCase().includes(normalized))
    );
  }, [query]);

  return (
    <main className="rag-api-page">
      <header className="rag-topbar">
        <Link className="rag-brand" href="/">
          <span className="rag-brand-mark"><Glyph name="shield" /></span>
          <span className="rag-brand-copy"><strong>AGENTIC<span> / RAG</span></strong><small>PRIVATE DOCUMENT INTELLIGENCE</small></span>
        </Link>
        <div className="rag-topbar-actions">
          <Link className="rag-api-back" href="/"><Glyph name="arrow-left" /> Workspace</Link>
        </div>
      </header>

      <section className="rag-api-heading">
        <div>
          <span className="rag-kicker">DEVELOPER REFERENCE / API V1</span>
          <h1>Connect to the<br /><em>knowledge engine.</em></h1>
          <p>
            The machine API gives trusted services read-only access to organization-shared
            document evidence. It does not create conversations or call the language model;
            the consuming application remains responsible for its own answer composition.
          </p>
        </div>
        <span className="rag-api-version"><Glyph name="code" /> REST · V1</span>
      </section>

      <section className="rag-api-principles">
        <article><Glyph name="shield" /><strong>Organization allowlist</strong><p>Each machine client is restricted to explicitly approved organization IDs.</p></article>
        <article><Glyph name="code" /><strong>Read-only retrieval</strong><p>Private uploads stay private; this contract cannot modify documents or conversations.</p></article>
        <article><Glyph name="copy" /><strong>Traceable evidence</strong><p>Results include ranked citations and a clear insufficient-evidence signal.</p></article>
      </section>

      <section>
        <div className="rag-api-section-heading">
          <div><span className="rag-kicker">CONTRACT CATALOGUE</span><h2>Available endpoints</h2></div>
          <span>{filtered.length} of {endpoints.length} routes</span>
        </div>
        <label className="rag-api-search"><Glyph name="search" /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search by route, permission, or purpose…" aria-label="Search API endpoints" /></label>
        <div className="rag-api-endpoints">
          {filtered.map(endpoint => (
            <article className="rag-api-endpoint" key={endpoint.path}>
              <div className="rag-api-endpoint-top">
                <span className={`rag-api-method ${endpoint.method.toLowerCase()}`}>{endpoint.method}</span>
                <code>{endpoint.path}</code>
                <CopyButton value={endpoint.path} label="Copy path" />
              </div>
              <p>{endpoint.description}</p>
              <div className="rag-api-meta">
                <span><small>AUTHORIZATION</small>{endpoint.auth}</span>
                <span><small>RESPONSE</small>{endpoint.output}</span>
              </div>
            </article>
          ))}
          {filtered.length === 0 && <div className="rag-api-empty">No route matches that search. Try a method, scope, or path segment.</div>}
        </div>
      </section>

      <section className="rag-api-examples">
        <div className="rag-api-section-heading">
          <div><span className="rag-kicker">COPY-READY EXAMPLES</span><h2>Request a token, then retrieve evidence</h2></div>
        </div>
        <article className="rag-api-code-card">
          <div className="rag-api-code-head"><div><strong>01 · Service token exchange</strong><span>Use the client ID and secret provisioned for your service.</span></div><CopyButton value={tokenExample} label="Copy cURL" /></div>
          <pre><code>{tokenExample}</code></pre>
        </article>
        <article className="rag-api-code-card">
          <div className="rag-api-code-head"><div><strong>02 · Organization-scoped search</strong><span>Use an organization UUID that is assigned to the service client.</span></div><CopyButton value={searchExample} label="Copy cURL" /></div>
          <pre><code>{searchExample}</code></pre>
        </article>
      </section>

      <div className="rag-api-doc-links">
        <div><strong>Explore the full application schema</strong><p>FastAPI exposes routes for authentication, documents, chat, retrieval, and integrations.</p></div>
        <div className="rag-api-doc-actions">
          <a href={`${API_URL}/docs`} target="_blank" rel="noreferrer">Swagger UI <Glyph name="external" /></a>
          <a href={`${API_URL}/openapi.json`} target="_blank" rel="noreferrer">OpenAPI JSON <ExternalLink size={13} /></a>
        </div>
      </div>

      <p className="rag-api-warning">
        Keep machine credentials on the server. Never send a client secret to a browser or
        embed it in a frontend bundle. The knowledge endpoint only searches organization-visible
        documents; preserve citation metadata and do not treat missing evidence as a positive answer.
      </p>

      <footer className="rag-api-footer"><span>AGENTIC / RAG · DEVELOPER REFERENCE</span><span>SCOPED SERVICE AUTH · HYBRID RETRIEVAL · SOURCE CITATIONS</span></footer>
    </main>
  );
}
