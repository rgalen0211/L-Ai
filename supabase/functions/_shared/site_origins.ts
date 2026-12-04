// The website address(es) the edge functions trust and build links from (CONNECT 2026-11-27, step 0 of proposals/DOMAIN-MOVE-PLAN-1127.md).
// DOMAIN SWITCH (CONNECT 2026-12-04, branch domain-switch-1204-connect; Ryan: ryagram.com is the primary site, uselai.com stays accepted). With no setting:
//   resolveSiteUrl()     = "https://ryagram.com"   (the address that builds links in emails and Checkout return pages)
//   resolveSiteOrigins() = ryagram.com, www.ryagram.com, uselai.com, www.uselai.com   (every page origin the functions answer; BOTH domains, so nothing breaks in either direction)
// Two secrets still work and need no code change, only a redeploy of the same code:
//   SITE_URL            overrides the link address (one https origin, no path); allowed as a page origin too, with its www twin. Setting it to https://uselai.com keeps every link on the old domain.
//   EXTRA_SITE_ORIGINS  more page origins to allow, comma separated
// Neither domain is ever dropped here: removing uselai.com is a code change on purpose (old emails, shared film links and installed apps point at it), so a bad secret can only ADD an origin, never lock the site out.
// An entry is used only if it is exactly https://<host> (letters, digits, dots, hyphens; no path, no port, no wildcard, no spaces); anything else is ignored and never echoed.
export const NEW_SITE_URL = "https://ryagram.com";
export const OLD_SITE_URL = "https://uselai.com";
const BASE_ORIGINS = ["https://ryagram.com", "https://www.ryagram.com", "https://uselai.com", "https://www.uselai.com"];
const ORIGIN = /^https:\/\/[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$/;

export type Env = (key: string) => string | undefined;
export type Log = (line: string) => void;
const denoEnv: Env = (k) => (globalThis as { Deno?: { env: { get(k: string): string | undefined } } }).Deno?.env.get(k);

const clean = (v: string | undefined): string | null => {
  const s = (v ?? "").trim().toLowerCase().replace(/\/$/, "");
  return ORIGIN.test(s) ? s : null;
};

export function resolveSiteUrl(env: Env = denoEnv, log: Log = console.warn): string {
  const raw = env("SITE_URL");
  const ok = clean(raw);
  if (!ok && (raw ?? "").trim() !== "") log("SITE_URL ignored: not a bare https origin (https://host, no path, no port); the default address is used");
  return ok ?? NEW_SITE_URL;
}

export function resolveSiteOrigins(env: Env = denoEnv, log: Log = console.warn): string[] {
  const out = [...BASE_ORIGINS];
  const add = (o: string | null) => { if (o && !out.includes(o)) out.push(o); };
  const raw = env("SITE_URL");
  const site = clean(raw);
  if (!site && (raw ?? "").trim() !== "") log("SITE_URL ignored: not a bare https origin (https://host, no path, no port); the default address is used");
  if (site) { add(site); add(site.startsWith("https://www.") ? site.replace("https://www.", "https://") : site.replace("https://", "https://www.")); }
  let refused = false;
  for (const piece of (env("EXTRA_SITE_ORIGINS") ?? "").split(",")) {
    if (piece.trim() === "") continue;
    const o = clean(piece);
    if (o) add(o); else refused = true;
  }
  if (refused) log("EXTRA_SITE_ORIGINS: an entry was ignored (not a bare https origin: https://host, no path, no port)");
  return out;
}
