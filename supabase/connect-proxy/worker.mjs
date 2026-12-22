// Ryagram connector address proxy (CONNECT, Ryan 12-19): a tiny Cloudflare Worker that answers at https://mcp.ryagram.com and passes every
// request, unchanged, to the connector function that runs today at the project's supabase.co address. PREPARED, NOT SWITCHED ON: nothing here
// runs until Ryan deploys it and attaches the custom domain (see packets-1219/CLOUDFLARE-MCP-DOMAIN.md in supabase/directory).
//
// What it does
//   https://mcp.ryagram.com/<path>?<query>  ->  <UPSTREAM_BASE>/<path>?<query>      (UPSTREAM_BASE ends in /functions/v1/connect)
//   method, body, Authorization, Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version and Origin go through; redirects are NOT followed
//   (the sign-in answers with a 302 that the client must receive); the answer, its status and its headers come back unchanged.
//   GET /.well-known/openai-apps-challenge answers the exact OPENAI_CHALLENGE_TOKEN as plain text (ChatGPT's domain check; 404 while unset).
// What it never does: keep, log, cache or look at a token, a code or a body; add a login of its own; call any address but UPSTREAM_BASE;
// answer for any host but PUBLIC_HOST (so the free workers.dev address, if it were ever on, would say 404).
// Free plan fit: one request in, one out, no waiting on CPU; the Workers Free limits are 100,000 requests a day and 10 ms of CPU each.

const METHODS = new Set(["GET", "HEAD", "POST", "DELETE", "OPTIONS"]);
// Headers that must not be copied to the upstream request: connection-level ones, Cloudflare's own, and the client's address.
const DROP_REQUEST = /^(host|connection|keep-alive|transfer-encoding|upgrade|te|trailer|proxy-.*|content-length|cf-.*|x-forwarded-.*|x-real-ip|true-client-ip|forwarded|cookie)$/i;
// content-encoding and content-length are dropped because the runtime hands over a decoded body and encodes the answer again for the client.
const DROP_RESPONSE = /^(content-encoding|content-length|connection|keep-alive|transfer-encoding|upgrade|te|trailer|proxy-.*|set-cookie)$/i;
export const CHALLENGE_PATH = "/.well-known/openai-apps-challenge";

const plain = (status, text, extra = {}) =>
  new Response(text, { status, headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", ...extra } });

/** The upstream address for a request: the fixed base, then the request's own path and query. A request path always starts with a slash and has its dot segments already
 *  collapsed by the URL parser (they stop at the root), so the result can only be under the base: it cannot reach another host or another function. */
export function upstreamUrl(base, requestUrl) {
  const b = new URL(base);
  const u = new URL(requestUrl);
  return new URL(b.origin + b.pathname.replace(/\/+$/, "") + u.pathname + u.search);
}

// No forwarding headers are added: the connector pins its own public address (CONNECT_PUBLIC_URL), and without that pin it keeps naming its supabase.co address,
// which still works. Adding the new host here would make an unpinned connector name a half-right address.
export function forwardHeaders(incoming) {
  const out = new Headers();
  for (const [k, v] of incoming) if (!DROP_REQUEST.test(k)) out.set(k, v);
  return out;
}

export default {
  async fetch(request, env) {
    const publicHost = String(env.PUBLIC_HOST || "");
    const base = String(env.UPSTREAM_BASE || "");
    const url = new URL(request.url);
    if (!publicHost || !/^https:\/\/[a-z0-9.-]+\/functions\/v1\/connect\/?$/.test(base)) return plain(500, "This address is not set up.");
    if (url.hostname !== publicHost) return plain(404, "Not found.");
    if (!METHODS.has(request.method)) return plain(405, "Method not allowed.", { Allow: [...METHODS].join(", ") });

    if (url.pathname === CHALLENGE_PATH) {
      const token = String(env.OPENAI_CHALLENGE_TOKEN || "");
      if (!token || (request.method !== "GET" && request.method !== "HEAD")) return plain(404, "Not found.");
      return request.method === "HEAD" ? plain(200, "") : plain(200, token);
    }

    const target = upstreamUrl(base, request.url);
    const hasBody = request.method !== "GET" && request.method !== "HEAD";
    let upstream;
    try {
      upstream = await fetch(target.toString(), {
        method: request.method,
        headers: forwardHeaders(request.headers),
        body: hasBody ? request.body : undefined,
        redirect: "manual",
        cf: { cacheTtl: 0, cacheEverything: false },
      });
    } catch {
      return plain(502, "Ryagram could not be reached just now. Try again in a moment.");
    }
    const headers = new Headers();
    for (const [k, v] of upstream.headers) if (!DROP_RESPONSE.test(k)) headers.set(k, v);
    if (!headers.has("Cache-Control")) headers.set("Cache-Control", "no-store");
    return new Response(upstream.body, { status: upstream.status, statusText: upstream.statusText, headers });
  },
};
