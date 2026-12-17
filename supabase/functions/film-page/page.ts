// Public film pages: OFF until the owner publishes (nothing here ever publishes by itself). Two callers:
//   GET  ?s=<slug>                       anyone: the page's data, with short-lived signed links
//   POST { version_id, title? } + JWT    the owner: publish (or refresh) the page, get its slug
// Unpublishing is the film_unpublish RPC, straight from the app. Tested in tests/film-page.test.mjs.
import { summarize } from "./summary.ts";
import { type RemixData, remixFromSummary, remixOf } from "./remix.ts";

export interface Deps {
  allowedOrigins: string[];
  siteUrl: string;
  verifyUser(jwt: string): Promise<{ id: string } | null>;
  publishContext(owner: string, versionId: string): Promise<{ project_title: string; story: unknown; uploaded_data: boolean;
                                                              receipt_path: string; slug: string | null }>;
  readFile(path: string): Promise<string>;
  publish(owner: string, versionId: string, title: string, summary: unknown, confirmed: boolean): Promise<string>;
  publicFilm(slug: string): Promise<{ title: string; summary: unknown; published_at: string;
                                      video_path: string | null; thumb_path: string | null } | null>;
  signedUrl(path: string, seconds: number): Promise<string>;
  remixData?: RemixData;      // tests only: the table of datasets and places files for the county block (the real one is remix.ts's)
}

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const SLUG = /^[A-Za-z0-9_-]{22}$/;
const LINK_SECONDS = 3600;
// the 42501 sentences our own SQL raises on purpose for the person (film_pages.sql, film_publish_confirmed.sql)
const FILM_403_SAID = new Set(["Only a finished film can have a public page.",
                               "This film's files are no longer stored, so it can't be published."]);

const statusOf = (e: unknown) => {
  const code = (e as { code?: string })?.code ?? "";
  return /^PT\d{3}$/.test(code) ? Number(code.slice(2)) : code === "42501" ? 403 : null;
};

export async function handle(req: Request, deps: Deps): Promise<Response> {
  const origin = req.headers.get("origin");
  const allowed = !!origin && deps.allowedOrigins.includes(origin);
  const headers: Record<string, string> = allowed
    ? { "Access-Control-Allow-Origin": origin!, "Vary": "Origin",
        "Access-Control-Allow-Headers": "authorization, content-type, apikey, x-client-info",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS" }
    : { "Vary": "Origin" };
  const reply = (status: number, body: Record<string, unknown>, extra: Record<string, string> = {}) =>
    new Response(JSON.stringify(body), { status, headers: { ...headers, "Content-Type": "application/json", ...extra } });
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers });

  if (req.method === "GET") {
    const slug = new URL(req.url).searchParams.get("s") ?? "";
    if (!SLUG.test(slug)) return reply(404, { error: "No film here." });
    const film = await deps.publicFilm(slug).catch(() => null);
    if (!film) return reply(404, { error: "No film here. It may have been unpublished." }, { "Cache-Control": "no-store" });
    const [video, poster] = await Promise.all([
      film.video_path ? deps.signedUrl(film.video_path, LINK_SECONDS).catch(() => null) : null,
      film.thumb_path ? deps.signedUrl(film.thumb_path, LINK_SECONDS).catch(() => null) : null]);
    // Cached briefly, well inside the links' hour, so an unpublish takes effect within minutes.
    // "See this for your county?" (assets/film-remix.js reads page.remix): the block stored with the summary at publish, checked again here and handed over beside it, never inside it
    const stored = film.summary as Record<string, unknown> | null;
    const { remix: _stored, ...rest } = stored && typeof stored === "object" ? stored : {} as Record<string, unknown>;
    const summary = stored && typeof stored === "object" ? rest : film.summary;
    const remix = remixFromSummary(film.summary, deps.remixData);
    return reply(200, { title: film.title, summary, published_at: film.published_at,
                        video_url: video, poster_url: poster, ...(remix ? { remix } : {}) }, { "Cache-Control": "public, max-age=300" });
  }

  if (req.method !== "POST") return reply(405, { error: "Use GET or POST." });
  if (!allowed) return reply(403, { error: "Not allowed from this page." });
  const jwt = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  const user = jwt ? await deps.verifyUser(jwt).catch(() => null) : null;
  if (!user) return reply(401, { error: "Sign in first." });

  let body: { version_id?: unknown; title?: unknown; confirm_uploaded?: unknown };
  try { body = await req.json(); } catch { return reply(400, { error: "Bad request." }); }
  const versionId = String(body.version_id ?? "");
  if (!UUID.test(versionId)) return reply(400, { error: "Bad version." });
  const title = typeof body.title === "string" ? body.title.replace(/\s+/g, " ").trim().slice(0, 120) : "";

  try {
    const ctx = await deps.publishContext(user.id, versionId);
    // A film made from the owner's own upload (which includes every "Don't keep my data" project) is never public by accident: the owner must say, in
    // this request, that they know anyone with the link will see what the film shows (the values and pattern of their data, frame by frame), while the
    // page lists the film's sources, not their file. Only the publishContext metadata is read before that; the receipt is not read and nothing is written.
    if (ctx.uploaded_data && body.confirm_uploaded !== true) {
      return reply(409, { code: "confirm_uploaded",
        error: "This film was drawn from data you uploaded, so anyone with the link will see what it shows — your data's values and pattern, frame by frame. The page lists the film's sources, not your file. Publish it anyway?" });
    }
    let receipt: unknown;
    try { receipt = JSON.parse(await deps.readFile(ctx.receipt_path)); }
    catch { return reply(409, { error: "This film's receipt couldn't be read, so its sources can't be shown." }); }
    const remix = remixOf(ctx.story, ctx.uploaded_data, deps.remixData);                       // a film of county population gets "See this for your county?"; every other film gets nothing
    const summary = { ...summarize(receipt, ctx.story, { uploaded: ctx.uploaded_data }), ...(remix ? { remix } : {}) };
    const slug = await deps.publish(user.id, versionId, title || summary.headline || ctx.project_title, summary, body.confirm_uploaded === true);
    return reply(200, { slug, url: `${deps.siteUrl}/film/?s=${slug}` });
  } catch (e) {
    const status = statusOf(e);
    // GEO 11-21 (review L11): a 42501 may be Postgres's own 'permission denied for function ...'; only our own sentences
    // go back as they are, anything else gets a fixed one, and the code is still logged
    if (status === 403 && !FILM_403_SAID.has((e as Error).message)) {
      console.error(`film-page 42501: ${(e as Error).message}`);
      return reply(403, { error: "This film can't be published from your account." });
    }
    if (status) return reply(status, { error: (e as Error).message });
    console.error(`film-page: ${(e as Error).message}`);
    return reply(500, { error: "Couldn't publish just now. Try again in a minute." });
  }
}
