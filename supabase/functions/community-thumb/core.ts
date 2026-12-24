// Community video pictures (WEB 12-23; Ryan: no visitor's browser contacts YouTube until they press Play). When the admin adds a Ryagram video, this fetches that video's
// picture from YouTube ONCE, here on the server, and keeps our own copy in the public bucket community-thumbs as <video id>.jpg. Admin only: the caller's own login is
// checked and the DATABASE says whether they are an admin. The only address it ever fetches is built from an 11-character video id on i.ytimg.com. Tests: tests/community-thumb.test.mjs.
export const BUCKET = "community-thumbs";
export const MAX_BYTES = 1024 * 1024;
const YT = /^[A-Za-z0-9_-]{11}$/;
export const SOURCES = (id: string) => [`https://i.ytimg.com/vi/${id}/maxresdefault.jpg`, `https://i.ytimg.com/vi/${id}/mqdefault.jpg`];   // both 16:9

export interface Deps {
  allowedOrigins: string[];
  verifyUser(jwt: string): Promise<{ id: string } | null>;
  isAdmin(jwt: string): Promise<boolean>;                                  // runs as the caller
  fetch(url: string, init: { redirect: "error"; signal: AbortSignal }): Promise<Response>;
  store(path: string, bytes: Uint8Array): Promise<void>;
}

export async function picture(id: string, deps: Pick<Deps, "fetch">): Promise<Uint8Array | null> {
  for (const url of SOURCES(id)) {
    try {
      const r = await deps.fetch(url, { redirect: "error", signal: AbortSignal.timeout(10000) });
      if (r.status !== 200 || !(r.headers.get("content-type") ?? "").startsWith("image/jpeg") || Number(r.headers.get("content-length") ?? 0) > MAX_BYTES) continue;
      const b = new Uint8Array(await r.arrayBuffer());
      if (b.length > 3 && b.length <= MAX_BYTES && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return b;
    } catch { /* the next address */ }
  }
  return null;
}

export async function handle(req: Request, deps: Deps): Promise<Response> {
  const origin = req.headers.get("origin");
  const allowed = !!origin && deps.allowedOrigins.includes(origin);
  const headers: Record<string, string> = allowed
    ? { "Access-Control-Allow-Origin": origin!, "Vary": "Origin",
        "Access-Control-Allow-Headers": "authorization, content-type, apikey, x-client-info", "Access-Control-Allow-Methods": "POST, OPTIONS" }
    : { "Vary": "Origin" };
  const reply = (status: number, body: Record<string, unknown>) =>
    new Response(JSON.stringify(body), { status, headers: { ...headers, "Content-Type": "application/json" } });
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers });
  if (req.method !== "POST") return reply(405, { error: "Use POST." });
  if (!allowed) return reply(403, { error: "Not allowed from this page." });

  const jwt = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  const user = jwt ? await deps.verifyUser(jwt).catch(() => null) : null;
  if (!user) return reply(401, { error: "Sign in first." });
  if (!(await deps.isAdmin(jwt).catch(() => false))) return reply(403, { error: "Only an admin can do this." });

  let body: { youtube_id?: unknown };
  try { body = await req.json(); } catch { return reply(400, { error: "Bad request." }); }
  const id = typeof body?.youtube_id === "string" ? body.youtube_id : "";
  if (!YT.test(id)) return reply(400, { error: "That is not a video id." });

  const bytes = await picture(id, deps);
  if (!bytes) return reply(502, { error: "YouTube gave no picture for that video." });
  try { await deps.store(`${id}.jpg`, bytes); }
  catch (err) { console.error(`community-thumb store: ${(err as Error).message}`); return reply(500, { error: "The picture could not be stored." }); }
  return reply(200, { stored: true });
}
