// Community v1 for the person's AI (CONNECT 12-21; design: Ryagram-logs/proposals/CC1-COMMUNITY-V1-1221.md). TWO READ-ONLY TOOLS:
//   community_feed      -> public.community_feed     (the newest public posts, optionally one kind)
//   community_profile   -> public.community_profile  (one handle's public posts)
// There is NO posting tool, on purpose: the database refuses a connected AI on every my_community_* call, and this file calls none of them.
// What is public is decided in the database (status, the hidden list, the profile, the film page); a card carries no status, so nothing is filtered here.
// Titles are other people's words: in the text they are wrapped as untrusted. The handle, the post id, the film slug are checked before they go into a link.
import { untrusted } from "../ai-editor/prompt.ts";
import { COMMUNITY_APP_URL, COMMUNITY_POST_URL, COMMUNITY_SITE, COMMUNITY_WORDS as W } from "./community_words.ts";
import type { CommunityRow, ToolCtx, ToolDef, ToolResult } from "./types.ts";

export const COMMUNITY_KINDS = ["film", "recipe", "video"] as const;
export const COMMUNITY_FEED_LIMIT = 20;
export const COMMUNITY_PROFILE_LIMIT = 50;

const HANDLE = /^[a-z0-9][a-z0-9-]{2,29}$/;
const POST_ID = /^p[A-Za-z0-9_-]{22}$/;
const SLUG = /^[A-Za-z0-9_-]{1,80}$/;

export interface CommunityCard { title: string; kind: string; by: string; link: string }

/** Where a person reads a post: a film's own public page; otherwise its card on the poster's profile page (the credit line and "Use this recipe" are there). */
export function cardLink(p: CommunityRow): string {
  if (p.kind === "film" && typeof p.film_slug === "string" && SLUG.test(p.film_slug)) return `${COMMUNITY_SITE}/film/?s=${p.film_slug}`;
  if (typeof p.handle !== "string" || !HANDLE.test(p.handle)) return `${COMMUNITY_SITE}/community/`;
  return `${COMMUNITY_SITE}/community/profile/?h=${p.handle}${typeof p.id === "string" && POST_ID.test(p.id) ? "#" + p.id : ""}`;
}

/** The four things a card says, and nothing else the database sent (no summary, no owner, no id). */
export function toCard(p: CommunityRow): CommunityCard {
  return {
    title: String(p.title ?? "").replace(/\s+/g, " ").trim().slice(0, 80),
    kind: (COMMUNITY_KINDS as readonly string[]).includes(String(p.kind)) ? String(p.kind) : "post",
    by: typeof p.handle === "string" && HANDLE.test(p.handle) ? p.handle : "unknown",
    link: cardLink(p),
  };
}

const HOW_TO_POST = Object.freeze({ recipe: COMMUNITY_POST_URL, film: COMMUNITY_APP_URL });
const howWords = () => [W.about, W.selfPost, W.recipeWhere, W.filmWhere].join(" ");
const line = (c: CommunityCard) => `${c.kind} ${untrusted("post-title", c.title)} by ${c.by}: ${c.link}`;
const ok = (text: string, data: Record<string, unknown>): ToolResult => ({ text, data });
const unavailable = (): ToolResult => ({ text: W.unavailable, isError: true, code: "unavailable", data: { ok: false, looked_up: false } });

/** The database read; a database without the migration, or without the grant to this role, is "not available", never a database text. */
async function read<T>(call: (() => Promise<T>) | undefined): Promise<{ value: T } | null> {
  if (!call) return null;
  try { return { value: await call() }; }
  catch (e) {
    if ((e as { code?: string })?.code === "unavailable") return null;
    throw e;
  }
}

export function makeCommunityTools(): ToolDef[] {
  const feed: ToolDef = {
    name: "community_feed", title: W.feedTitle, scope: "read", readOnly: true, idempotent: true,
    description: W.feedDescription,
    inputSchema: { type: "object", properties: { kind: { type: "string", enum: [...COMMUNITY_KINDS], description: W.feedKind } }, required: [], additionalProperties: false },
    async run(a: Record<string, unknown>, ctx: ToolCtx) {
      const kind = typeof a.kind === "string" ? a.kind : null;
      const got = await read(ctx.data.communityFeed && (() => ctx.data.communityFeed!(kind, COMMUNITY_FEED_LIMIT)));
      if (!got) return unavailable();
      const cards = (Array.isArray(got.value) ? got.value : []).slice(0, COMMUNITY_FEED_LIMIT).map(toCard);
      const body = cards.length ? [W.feedHeader, ...cards.map(line)] : [W.feedEmpty];
      return ok([...body, howWords()].join("\n"), { cards, how_to_post: HOW_TO_POST });
    },
  };

  const profile: ToolDef = {
    name: "community_profile", title: W.profileTitle, scope: "read", readOnly: true, idempotent: true,
    description: W.profileDescription,
    inputSchema: { type: "object", properties: { handle: { type: "string", pattern: "^[A-Za-z0-9][A-Za-z0-9-]{2,29}$", description: W.profileHandle } }, required: ["handle"], additionalProperties: false },
    async run(a: Record<string, unknown>, ctx: ToolCtx) {
      const handle = String(a.handle).toLowerCase();
      const got = await read(ctx.data.communityProfile && (() => ctx.data.communityProfile!(handle)));
      if (!got) return unavailable();
      const p = got.value;
      if (!p) return { text: `${W.profileNone} ${howWords()}`, isError: true, code: "not_found", data: { ok: false, how_to_post: HOW_TO_POST } };
      const cards = (Array.isArray(p.posts) ? p.posts : []).slice(0, COMMUNITY_PROFILE_LIMIT).map(toCard);
      const who = `${handle}${p.official === true ? ` (${W.official})` : ""}`;
      const body = cards.length ? [`${W.profileHeader} ${who}:`, ...cards.map(line)] : [`${W.profileEmpty} (${who})`];
      return ok([...body, howWords()].join("\n"),
        { handle, official: p.official === true, link: `${COMMUNITY_SITE}/community/profile/?h=${handle}`, cards, how_to_post: HOW_TO_POST });
    },
  };

  return [feed, profile];
}
