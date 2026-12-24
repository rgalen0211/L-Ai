// Community video pictures (WEB 12-23; Ryan: no visitor's browser contacts YouTube until they press Play). We keep our own copy of each video's YouTube picture in the
// PRIVATE bucket community-thumbs as <video id>.jpg, and this function is the only way to it:
//   GET ?id=   anyone: the picture, ONLY while a post the public can see uses that video. A hidden, taken-down or withdrawn post's picture is not served (copyright
//              notices; WEB 12-24). "Can see" is the public feed itself (community_feed), so the rule is the same as the page's. No copy yet: fetched and kept then.
//   POST       admin only, when a video is added: fetch and keep the copy now. The caller's own login is checked and the DATABASE says whether they are an admin.
// The only address it ever fetches is built from an 11-character video id on i.ytimg.com. Tests: tests/community-thumb.test.mjs.
export const BUCKET = "community-thumbs";
export const MAX_BYTES = 1024 * 1024;
const YT = /^[A-Za-z0-9_-]{11}$/;
export const PAGE = 100, MAX_PAGES = 20;                                    // how far back the visible-post search goes: 2000 videos
export const KEEP_SECONDS = 60;                                              // a hidden picture is gone from browsers within a minute
export const SOURCES = (id: string) => [`https://i.ytimg.com/vi/${id}/maxresdefault.jpg`, `https://i.ytimg.com/vi/${id}/mqdefault.jpg`];   // both 16:9

export interface Deps {
  allowedOrigins: string[];
  verifyUser(jwt: string): Promise<{ id: string } | null>;
  isAdmin(jwt: string): Promise<boolean>;                                  // runs as the caller
  fetch(url: string, init: { redirect: "error"; signal: AbortSignal }): Promise<Response>;
  store(path: string, bytes: Uint8Array): Promise<void>;
  load(path: string): Promise<Uint8Array | null>;                          // our kept copy, or null
  feed(before: string | null): Promise<{ youtube_id?: unknown; at?: unknown }[]>;   // one page of community_feed('video'), asked as a visitor
  lock(): Promise<void>;                                                   // the bucket is not public
}

export async function shown(id: string, deps: Pick<Deps, "feed">): Promise<boolean> {
  let before: string | null = null;
  for (let page = 0; page < MAX_PAGES; page++) {
    const rows = await deps.feed(before);
    if (rows.some((r) => r.youtube_id === id)) return true;
    const last = rows[rows.length - 1]?.at;
    if (rows.length < PAGE || typeof last !== "string") return false;
    before = last;
  }
  return false;
}

async function serveImage(req: Request, deps: Deps): Promise<Response> {
  const no = (status: number) => new Response(null, { status, headers: { "Cache-Control": "no-store" } });
  const id = new URL(req.url).searchParams.get("id") ?? "";
  if (!YT.test(id)) return no(404);
  await deps.lock().catch((err) => console.error(`community-thumb lock: ${(err as Error).message}`));
  let visible: boolean;
  try { visible = await shown(id, deps); }
  catch (err) { console.error(`community-thumb feed: ${(err as Error).message}`); return no(503); }   // not known to be visible: not served
  if (!visible) return no(404);
  let bytes = await deps.load(`${id}.jpg`).catch(() => null);
  if (!bytes) {
    bytes = await picture(id, deps);
    if (!bytes) return no(404);
    await deps.store(`${id}.jpg`, bytes).catch((err) => console.error(`community-thumb store: ${(err as Error).message}`));
  }
  return new Response(bytes, { status: 200, headers: { "Content-Type": "image/jpeg", "Cache-Control": `public, max-age=${KEEP_SECONDS}`, "X-Content-Type-Options": "nosniff" } });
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
  if (req.method === "GET") return serveImage(req, deps);              // an <img> sends no Origin and no login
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
