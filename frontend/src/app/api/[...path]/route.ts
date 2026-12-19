/**
 * Same-origin API proxy for the browser-facing Next.js application.
 *
 * The browser calls /api/v1/* on this origin. Next.js forwards the request to
 * the backend over the private service network, keeping internal Docker host
 * names and API origins out of the client bundle. Request/response bodies stay
 * streamed so chat SSE responses and larger document uploads are supported.
 */

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type RouteContext = {
  params: {
    path: string[];
  };
};

const HOP_BY_HOP_HEADERS = [
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailers",
  "transfer-encoding",
  "upgrade",
];

async function proxy(request: Request, { params }: RouteContext): Promise<Response> {
  // This is intentionally read at request time, not embedded in NEXT_PUBLIC_*
  // during next build. Docker Compose supplies the backend's private DNS name;
  // standalone local frontend development can use localhost:8003.
  const backendOrigin = (
    process.env.RAG_BACKEND_URL || "http://localhost:8003"
  ).replace(/\/+$/, "");

  const incomingUrl = new URL(request.url);
  const backendPath = params.path.map(segment => encodeURIComponent(segment)).join("/");
  const targetUrl = `${backendOrigin}/api/${backendPath}${incomingUrl.search}`;

  const headers = new Headers(request.headers);
  // These describe the browser-to-Next.js hop, not the server-to-backend hop.
  for (const name of [
    ...HOP_BY_HOP_HEADERS,
    "host",
    "content-length",
    "accept-encoding",
    "origin",
    "referer",
  ]) {
    headers.delete(name);
  }

  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  const init: RequestInit & { duplex?: "half" } = {
    method: request.method,
    headers,
    body: hasBody ? request.body : undefined,
    cache: "no-store",
    redirect: "manual",
  };

  // Node's fetch requires the half-duplex opt-in when forwarding a stream.
  if (hasBody && request.body) init.duplex = "half";

  let upstream: Response;
  try {
    upstream = await fetch(targetUrl, init);
  } catch (error) {
    console.error("[RAG API proxy] Backend request failed:", error);
    return Response.json(
      { detail: "The API server could not be reached. Check that the backend service is running." },
      { status: 502 },
    );
  }

  const responseHeaders = new Headers(upstream.headers);
  for (const name of HOP_BY_HOP_HEADERS) responseHeaders.delete(name);
  // Node fetch transparently decodes compressed upstream bodies.
  responseHeaders.delete("content-encoding");
  responseHeaders.delete("content-length");

  return new Response(upstream.body, {
    status: upstream.status,
    statusText: upstream.statusText,
    headers: responseHeaders,
  });
}

export {
  proxy as GET,
  proxy as HEAD,
  proxy as POST,
  proxy as PUT,
  proxy as PATCH,
  proxy as DELETE,
  proxy as OPTIONS,
};
