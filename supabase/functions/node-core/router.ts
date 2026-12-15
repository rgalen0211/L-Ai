// The `node` function's one router (NEXT-CONNECT 100, r9 M4): the desktop app's sign-in by device code, and the five calls a signed-in computer makes
// on its OWN owner_local jobs. It is the connector's twin: an opaque narrow token (rgn_...), hashed here, resolved to a person inside the database,
// no Supabase session in the app, no Supabase key in the request path. Kept out of index.ts so tests can run it in Node without Deno.
//
//   POST /device/code      {computer_name, app}   -> {device_code, user_code, verification_uri, verification_uri_complete, expires_in, interval}
//   POST /device/token     {device_code}          -> {node_token, expires_in, account} | 400 {error: authorization_pending|slow_down|access_denied|expired_token}
//   GET  /account          Bearer                 -> {account:{email, computer_name, local_compute, approved_until}}
//   POST /signout          Bearer                 -> {ok:true}
//   POST /node/claim       Bearer                 -> {job: {...} | null}
//   POST /node/heartbeat   Bearer {job_id, progress?, note?, detail?}                        -> {ok}
//   POST /node/state       Bearer {job_id, state, error_code?, error_detail?, engine_commit?, engine_dirty?} -> {job}
//   POST /node/retry       Bearer {job_id, error_code, error_detail?}                         -> {result}
//   POST /node/artifact    Bearer {job_id, kind, bytes, sha256, duration_s?, width?, height?}  -> {path, upload_url}
//   POST /node/compilation-requests  Bearer      -> {requests: [{project_id, title, request, sha256, updated_at}]}   READ ONLY: what the person's AI asked for (data only; starts nothing); always on
//   POST /node/compilation-report    Bearer {project_id, request_sha256, state, matches?, clips?, film_seconds?, error_code?} -> {run_id}   how a build on this computer goes, counts only; always on
//   POST /node/download-plans Bearer {}                                -> {plans: [{id, request, state}]}   READ ONLY: the download plans the person's AI wrote (NEXT-CONNECT 152); the app shows them for the person to approve
//   POST /node/download-update Bearer {id, state, receipt?}            -> {state}   the app tells the state of one plan (a receipt of host, size and SHA-256 only with 'done')
//   POST /node/calibrate-answers     Bearer {schema, project_id, request_sha256, confirmed, rejected, total, repeat_total, repeat_agree, gold, opt_in}
//                                    -> {ok, already, credits_held, credits_added, release_at, not_earned}   FACES v11's one closed counts-only report per request, after the opt-in;
//                                    a capped free render, held first; the database's own switch is off until Ryan's yes
//   POST /node/beta-feedback         Bearer {part, subject_kind, subject_id?, choice, note?} -> {saved, id, left_today}   the app's Beta button: one closed choice and a short note
//   POST /node/edit-pending  Bearer {}                                  -> {changes: [{id, project_id, revision, client, op}]}   READ ONLY: the live editor's waiting changes for this person's open compilation (NEXT-CONNECT 142); always on
//   POST /node/edit-summary  Bearer {project_id, mirror, ai_visible?, summary?, applied?} -> {revision, mirrored, ai_visible}   the app mirrors its track summary (names and times) and says which waiting changes it applied
//   PRIVATE LINKS for a film made on the person's own computer (NEXT-CONNECT 120; the routes EXIST only when the function is switched on, else 404):
//   POST /node/compilation/status  Bearer {}                                              -> {status: {switch_on, plan, active, allowed, max_film_bytes, ...}}   (the app's launch check)
//   POST /node/compilation/start   Bearer {title, bytes, sha256, rights:true, duration_s?, width?, height?} -> {id, path, upload_url}
//   POST /node/compilation/finish  Bearer {id}                                            -> {id, expires_at}
//   POST /node/compilation/cancel  Bearer {id}                                            -> {cancelled}
//
// Rules (CC1 13:20, 13:34, 13:48, 13:51; each has a test that fails without it): the token is never logged and never read from a URL; a bearer that is not
// an rgn_ token is refused before any database call; errors are fixed sentences by code, never the database's text; the upload path comes from the database
// (derived from the job), never from the request; a per-file cap is enforced here as well as in SQL; polling faster than the interval is slow_down.
import { JOB_FIELDS, TOKEN_PREFIX, USER_CODE_ALPHABET, type NodeDeps, type NodeJob } from "./types.ts";

const MAX_BODY = 64_000;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const DEVICE_CODE = /^[A-Za-z0-9_-]{32,512}$/;
const TOKEN = new RegExp("^" + TOKEN_PREFIX + "[A-Za-z0-9_-]{43}$");
const SHA256 = /^[0-9a-f]{64}$/;
const NODE_STATES = ["running", "validating", "uploading", "complete", "failed"];       // a node never sets queued, claimed, cancelled or editorial_action_required
const EDIT_ROUTES = ["/node/edit-pending", "/node/edit-summary"];
const DOWNLOAD_ROUTES = ["/node/download-plans", "/node/download-update"];
const DL_STATES = ["declined", "downloading", "unpacking", "done", "refused", "cancelled"];
const COMPILATION_ROUTES = ["/node/compilation/status", "/node/compilation/start", "/node/compilation/finish", "/node/compilation/cancel"];
// POST /node/compilation-report (BUILDER 11-27, migrations/20261127000300): how a build on the person's own computer goes. ALWAYS ON (it carries no file). Counts only.
const REPORT_ROUTE = "/node/compilation-report";
const RUN_STATES = ["planning", "matching", "building", "done", "failed", "cancelled"];
const REPORT_KEYS = ["project_id", "request_sha256", "state", "matches", "clips", "film_seconds", "error_code", "step_done", "step_total", "percent", "hits_confirmed"];   // progress: three whole numbers only (BUILDER 11-27 23:12); hits_confirmed: a word counter's yes or no, with done only (BUILDER 12-13)
/** The closed list of reasons the app may report for a failed build (the same eleven as the SQL, the page and the connector; 'stale' is set by the server only). */
const REPORT_CODES = ["request_invalid", "song_request", "folder_not_chosen", "folder_missing", "folder_empty", "folders_overlap", "no_speech", "not_said", "edit_failed", "build_failed", "crash"];
const FILE_KEYS = /^(path|paths|url|urls|file|files|filename|video|audio)$/i;
/** The database's refusals for a report, by code, as FIXED sentences (the same words the SQL uses; the database's text itself is never sent). */
function reportRefusal(e: unknown): Response | null {
  const code = (e as { code?: string })?.code, m = String((e as Error)?.message ?? "");
  if (code === "42501" && /not open/i.test(m)) return fail(403, "not_open", "Compilations are not open for this account yet.");
  if (code === "PT404") return fail(404, "not_current", "That request is not the project's current one. Load it again.");
  if (code === "55000") return fail(409, "busy", "Another compilation is still being made on your computer. Let it finish or cancel it first.");
  if (code === "PT429" && /200 builds/.test(m)) return fail(429, "too_many_runs", "This account has started 200 builds in the last 24 hours. Try again tomorrow.");   // the looser cap on runs of any kind (BUILDER 11-27)
  if (code === "PT429") return /30 compilations/.test(m)                               // only the 30-a-day limit says 30 a day; any other rate limit (GAMES 09:54) is a plain wait
    ? fail(429, "too_many", "You have started 30 compilations in the last 24 hours. Try again later.")
    : fail(429, "too_many_tries", "Too many tries. Wait a few minutes and try again.");
  // a report for a build that is no longer running (it finished, or Ryagram closed it as stale after 2 silent hours) or that goes back a step: plain words, not the generic 400 (FACES 11-27)
  if (code === "22023" && /no build running/i.test(m)) return fail(409, "not_running", "There is no build running for this request: a new build starts with planning, even after one ended.");
  if (code === "22023" && /already moved past/i.test(m)) return fail(409, "moved_past", "That build has already moved past that step.");
  if (code === "22023") return fail(400, "invalid_request", "That compilation report was not valid.");
  return null;
}
// POST /node/calibrate-answers (BUILDER 11-28, migrations/20261128000400): FACES v11's ONE closed report of the person's checked matches for a request, after their opt-in. Counts only.
const CALIBRATE_ROUTE = "/node/calibrate-answers";
const CALIBRATE_KEYS = ["schema", "project_id", "request_sha256", "confirmed", "rejected", "total", "repeat_total", "repeat_agree", "gold", "opt_in"];
const CALIBRATE_SCHEMA = "ryagram.calibrate-report/0";
const NOT_EARNED = ["too_few", "repeats", "known_answer", "account_new", "day", "week", "lifetime", "budget", "already_sent"];
/** The database's refusals for a report, matched to FIXED sentences (the database's text itself is never sent). The first match wins. */
const CALIBRATE_REFUSALS: [string, RegExp, number, string, string][] = [
  ["42501", /free renders is not open/i, 403, "calibrate_not_open", "Checking matches for free renders is not open yet. Nothing was saved."],
  ["42501", /not open/i, 403, "not_open", "Compilations are not open for this account yet."],
  ["PT404", /./, 404, "not_built_here", "This computer has not reported a build of that request, so its answers cannot be taken."],
  ["PT429", /./, 429, "too_many_tries", "Too many tries. Wait a few minutes and try again."],
  ["22023", /more answers than the matches/i, 400, "too_many_answers", "There are more answers than the matches this request found. Nothing was saved."],
  ["22023", /can no longer be taken/i, 409, "too_old", "That request was built too long ago for its answers to be taken."],
  ["22023", /faster than a person/i, 429, "too_fast", "Those answers came faster than a person can play the clips. Nothing was saved."],
  ["22023", /./, 400, "invalid_request", "That report of checked matches was not valid. Nothing was saved."],
];
function calibrateRefusal(e: unknown): Response | null {
  const code = (e as { code?: string })?.code, m = String((e as Error)?.message ?? "");
  for (const [c, re, status, error, text] of CALIBRATE_REFUSALS) if (code === c && re.test(m)) return fail(status, error, text);
  }
// POST /node/beta-feedback (BUILDER 11-29, migrations/20261129000100): the desktop app's own Beta button. One closed choice and an optional short note; never a file, a path or a link.
const FEEDBACK_ROUTE = "/node/beta-feedback";
const FEEDBACK_KEYS = ["part", "subject_kind", "subject_id", "choice", "note"];
const FEEDBACK_CHOICES = ["worked", "wrong_result", "broke", "too_slow"];
const FEEDBACK_KINDS = ["none", "compilation_run", "project", "game_room", "geo_spot", "map_view"];
/** The database's refusals for feedback. Its sentences are already the person's words (the SQL is the one list): each is matched to a FIXED copy here, never passed through. */
const FEEDBACK_REFUSALS: [string, RegExp, number, string, string][] = [
  ["PT404", /build is not one of yours/i, 404, "not_yours", "That build is not one of yours."],
  ["PT404", /project is not one of yours/i, 404, "not_yours", "That project is not one of yours."],
  ["PT429", /notes today/i, 429, "too_many", "You have sent 30 notes today. Thank you: try again tomorrow."],
  ["PT429", /./, 429, "too_many_tries", "Too many tries. Wait a few minutes and try again."],
  ["22023", /not taking feedback/i, 400, "part_closed", "That part of Ryagram is not taking feedback."],
  ["22023", /at most \d+ characters/i, 400, "note_too_long", "The note is at most 300 characters."],
  ["22023", /file names, folders and links/i, 400, "note_has_path", "Leave out file names, folders and links: say what happened in your own words."],
  ["22023", /email addresses/i, 400, "note_has_address", "Leave out email addresses: we already know which account sent this."],
  ["22023", /./, 400, "invalid_request", "That feedback was not valid."],
];
function feedbackRefusal(e: unknown): Response | null {
  const code = (e as { code?: string })?.code, m = String((e as Error)?.message ?? "");
  for (const [c, re, status, error, text] of FEEDBACK_REFUSALS) if (code === c && re.test(m)) return fail(status, error, text);
  return null;
}
const intIn = (v: unknown, max: number) => v === undefined || v === null || (typeof v === "number" && Number.isInteger(v) && v >= 0 && v <= max);
/** The database's own plain sentences, matched to FIXED sentences (the database's text is still never sent). The first match wins. */
const COMPILATION_REFUSALS: [RegExp, number, string, string][] = [
  [/not switched on/i, 403, "not_available", "Private links for films made on your computer are not switched on yet."],
  [/part of a ryagram plan/i, 403, "plan_required", "Private links are part of a Ryagram plan. Choose a plan on the website, then try again."],
  [/does not include/i, 403, "plan_excludes", "Your plan does not include private links for films made on your computer."],
  [/right to share/i, 400, "rights_required", "Tick that you have the right to share what is in this film."],
  [/at most \d+ MB on your plan/i, 400, "too_large", "That film is larger than your plan allows for a private link. Make it shorter or smaller."],
  [/keeps \d+ MB of private links/i, 403, "quota_full", "Your plan's space for private links is full. Delete one you no longer need, then try again."],
  [/already in progress/i, 409, "in_progress", "One upload is already in progress. Wait for it to finish."],
  [/not the size/i, 409, "size_mismatch", "The upload did not arrive whole. Cancel it and start again."],
  [/Too many tries/i, 429, "slow_down", "Too many tries. Wait a few minutes and try again."],
  [/upload is over|upload not found/i, 404, "not_found", "That upload is not there any more. Start again."],
];
function compilationRefusal(e: unknown): Response | null {
  const m = String((e as Error)?.message ?? "");
  for (const [re, status, error, text] of COMPILATION_REFUSALS) if (re.test(m)) return fail(status, error, text);
  return null;
}
const COMPILATION_PATH = new RegExp(`^(${"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"})/compilations/(${"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"})\\.mp4$`, "i");
/** The shape the database's node_compilation_begin gives: <person>/compilations/<film id>.mp4, with the film id the one it returned. Anything else is never signed. */
function compilationPathOk(path: unknown, id: string): path is string {
  if (typeof path !== "string" || path.length > 200 || path.includes("..") || path.includes("\\")) return false;
  const m = COMPILATION_PATH.exec(path);
  return !!m && m[2].toLowerCase() === id.toLowerCase();
}
const KINDS = ["contact_sheet", "preview", "final_video", "thumbnail", "receipt", "receipt_text", "metering"];
const CODE_SECONDS = 600;
export const POLL_INTERVAL = 5;

const HEADERS = { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: HEADERS });
const fail = (status: number, error: string, message: string) => reply(status, { error, message });

export async function sha256hex(s: string): Promise<string> {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return Array.from(new Uint8Array(d), (b) => b.toString(16).padStart(2, "0")).join("");
}
function b64url(b: Uint8Array): string {
  return btoa(String.fromCharCode(...b)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
function userCode(): string {
  const out: string[] = [];
  while (out.length < 8) {                      // rejection sampling: no modulo bias
    for (const x of crypto.getRandomValues(new Uint8Array(16))) {
      if (x < 248 && out.length < 8) out.push(USER_CODE_ALPHABET[x % USER_CODE_ALPHABET.length]);        // 248 = 8 * 31
    }
  }
  return out.slice(0, 4).join("") + "-" + out.slice(4).join("");
}

/** The database's error codes (WORKER's draft) to fixed sentences. The database's own text is never sent. */
function dbError(e: unknown): Response {
  const code = (e as { code?: string })?.code;
  if (code === "PT401") return fail(401, "invalid_token", "Sign this computer in to Ryagram first.");
  if (code === "42501") return fail(403, "forbidden", "This account or this computer is not allowed to do that.");
  if (code === "PT404") return fail(404, "not_found", "That code is not valid any more.");
  if (code === "22023") return fail(400, "invalid_request", "That request was not valid.");
  if (code === "PT429") return fail(429, "slow_down", "Too many sign-in codes are waiting right now. Try again in a few minutes.");
  return fail(500, "server_error", "Something went wrong. Try again in a moment.");           // no console output of the error: it could hold a value
}

async function body(req: Request): Promise<Record<string, unknown> | Response> {
  if (!/^application\/json\b/i.test(req.headers.get("content-type") ?? "")) return fail(415, "invalid_request", "Send JSON.");
  const len = Number(req.headers.get("content-length") ?? "0");
  if (len > MAX_BODY) return fail(413, "invalid_request", "That request is too large.");
  const text = await req.text();
  if (text.length > MAX_BODY) return fail(413, "invalid_request", "That request is too large.");
  try {
    const o = text ? JSON.parse(text) : {};
    return o && typeof o === "object" && !Array.isArray(o) ? o as Record<string, unknown> : fail(400, "invalid_request", "That request was not valid.");
  } catch { return fail(400, "invalid_request", "That request was not valid."); }
}

const isStr = (v: unknown, max: number): v is string => typeof v === "string" && v.length > 0 && v.length <= max;
const optStr = (v: unknown, max: number): string | null => (v == null ? null : typeof v === "string" && v.length <= max ? v : null);
const optNum = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

function publicJob(j: NodeJob): NodeJob {
  const o: NodeJob = {};
  for (const k of JOB_FIELDS) if (k in j) o[k] = j[k];
  return o;
}

/** Who is calling, for the rate limits. NEVER a value the client can write: the platform's own cf-connecting-ip, else the LAST hop of X-Forwarded-For (the one the
 *  platform's proxy appended); the first entries are whatever the client sent. (CC1 15:25 MED-1.) */
async function caller(req: Request, salt: string): Promise<string> {
  const cf = req.headers.get("cf-connecting-ip")?.trim();
  const xff = req.headers.get("x-forwarded-for")?.split(",").map((x) => x.trim()).filter(Boolean) ?? [];
  const ip = cf || xff[xff.length - 1] || "unknown";
  return await sha256hex(salt + "|" + ip);                  // the FULL 64 hex characters: the database's node_hit refuses anything else (found by the local end-to-end harness)
}

/** The shape the database's register_artifact gives: owner/project/version/job/filename. Anything else is never signed (the signing key bypasses every RLS). (CC1 15:25 MED-3.) */
const SEG = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}";            // any UUID-shaped hex: the shape is the guard, not the version bits (the local harness has ids that are not version 4)
function pathOk(path: unknown, jobId: string): path is string {
  if (typeof path !== "string" || path.length > 300 || path.includes("..") || path.startsWith("/") || path.includes("//") || path.includes("\\")) return false;
  const m = new RegExp(`^(${SEG})/(${SEG})/(${SEG})/(${SEG})/[A-Za-z0-9][A-Za-z0-9._-]{0,80}$`, "i").exec(path);
  return !!m && m[4].toLowerCase() === jobId.toLowerCase();
}

export async function handleNode(req: Request, route: string, d: NodeDeps): Promise<Response> {
  const method = req.method;
  try {
    // ---------------------------------------------------------------- open: the sign-in
    if (route === "/device/code" && method === "POST") {
      const b = await body(req); if (b instanceof Response) return b;
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "device_code", 6, 60))) return fail(429, "slow_down", "Too many sign-in tries. Wait a minute and try again.");
      const name = typeof b.computer_name === "string" ? b.computer_name.replace(/[^\w .\-]/g, "").trim().slice(0, 60) : "";
      const deviceCode = b64url(crypto.getRandomValues(new Uint8Array(32)));
      const code = userCode();
      const begun = await d.db.deviceBegin(await sha256hex(deviceCode), code, name || "This computer");
      const secs = Math.max(30, Math.min(CODE_SECONDS, Number(begun.expires_in) || CODE_SECONDS));
      const base = d.approvalBase.replace(/\/+$/, "");
      return reply(200, { device_code: deviceCode, user_code: code, verification_uri: `${base}/#/device`, verification_uri_complete: `${base}/#/device?code=${code}`, expires_in: secs, interval: Math.max(1, Math.min(60, Number(begun.interval) || POLL_INTERVAL)) });
    }
    if (route === "/device/token" && method === "POST") {
      const b = await body(req); if (b instanceof Response) return b;
      const dc = b.device_code;
      if (typeof dc !== "string" || !DEVICE_CODE.test(dc)) return fail(400, "expired_token", "The code ended. Start again on your computer.");
      const deviceHash = await sha256hex(dc);
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "device_poll_ip", 120, 60))) return fail(429, "slow_down", "Too many tries.");
      // The database owns the states and the poll interval; the token is minted HERE only so that the database can store its hash, and is handed out only if the database says ok.
      const token = TOKEN_PREFIX + b64url(crypto.getRandomValues(new Uint8Array(32)));
      const r = await d.db.deviceExchange(deviceHash, await sha256hex(token));
      if (r.state === "ok" && r.account) {
        return reply(200, { node_token: token, expires_in: Math.max(60, Number(r.expires_in) || 30 * 86400),
                            account: { email: r.account.email ?? "", computer_name: r.account.computer_name, local_compute: !!r.account.local_compute } });
      }
      if (r.state === "slow_down") return reply(400, { error: "slow_down", interval: Math.max(POLL_INTERVAL, Math.min(60, Number(r.interval) || POLL_INTERVAL + 5)) });
      if (r.state === "authorization_pending" || r.state === "access_denied") return reply(400, { error: r.state });
      return reply(400, { error: "expired_token" });
    }

    // ---------------------------------------------------------------- signed in: a rgn_ bearer in the Authorization header, nowhere else
    const isCompilation = COMPILATION_ROUTES.includes(route);
    if (isCompilation && !d.compilationLinksOn) return fail(404, "not_found", "Not found.");              // the routes do not exist unless the function is switched on
    const isCall = isCompilation || ["/account", "/signout", "/node/claim", "/node/heartbeat", "/node/state", "/node/retry", "/node/artifact", "/node/compilation-requests", REPORT_ROUTE, CALIBRATE_ROUTE, FEEDBACK_ROUTE, ...EDIT_ROUTES, ...DOWNLOAD_ROUTES].includes(route);
    if (!isCall) return fail(404, "not_found", "Not found.");
    const wantGet = route === "/account";
    if ((wantGet && method !== "GET") || (!wantGet && method !== "POST")) return fail(405, "method_not_allowed", "That is not allowed here.");
    const auth = req.headers.get("authorization") ?? "";
    const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
    if (!TOKEN.test(token)) return fail(401, "invalid_token", "Sign this computer in to Ryagram first.");       // a Supabase JWT, a connector token or junk never reaches the database
    const h = await sha256hex(token);

    if (route === "/account") {
      const a = (await d.db.account(h)).account;
      return reply(200, { account: { email: a.email ?? "", computer_name: a.computer_name, local_compute: !!a.local_compute, approved_until: String(a.approved_until ?? "").slice(0, 10) } });
    }
    if (route === "/signout") { await d.db.signout(h); return reply(200, { ok: true }); }
    if (route === "/node/claim") {
      const j = await d.db.claim(h);
      return reply(200, { job: j ? publicJob(j) : null });
    }

    if (route === "/node/compilation-requests") {                                          // READ ONLY (NEXT-CONNECT 131b): the requests the person's AI wrote; always on, it starts nothing
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "compilation_requests_ip", 60, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      const rows = await d.db.compilationRequests(h);
      return reply(200, { requests: (Array.isArray(rows) ? rows : []).slice(0, 20).map((r) => ({ project_id: r.project_id, title: r.title, request: r.request, sha256: r.sha256, updated_at: r.updated_at })) });
    }

    if (route === "/node/download-plans") {                                                // READ ONLY (NEXT-CONNECT 152): the download plans the person's AI wrote; the app shows them and the person decides
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "download_plans_ip", 60, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      const rows = await d.db.downloadPlans(h);
      return reply(200, { plans: (Array.isArray(rows) ? rows : []).slice(0, 5).map((r) => ({ id: r.id, request: r.request, state: r.state })) });
    }

    if (route === "/node/edit-pending") {                                                  // READ ONLY (NEXT-CONNECT 142): what the person's AI or web editor queued for their open compilation
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "edit_pending_ip", 120, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      const rows = await d.db.editPending(h);
      return reply(200, { changes: (Array.isArray(rows) ? rows : []).slice(0, 100).map((r) => ({ id: r.id, project_id: r.project_id, revision: r.revision, client: r.client, op: r.op })) });
    }

    const b = await body(req); if (b instanceof Response) return b;
    if (route === REPORT_ROUTE) {                                                          // counts only; refused here, before the database, if it names a file or has any other key
      const bad = () => fail(400, "invalid_request", "That compilation report was not valid.");
      if (Object.keys(b).some((k) => FILE_KEYS.test(k))) return fail(400, "invalid_request", "A compilation report holds counts only, never a file, a path or a link.");
      if (Object.keys(b).some((k) => !REPORT_KEYS.includes(k))) return bad();
      if (typeof b.project_id !== "string" || !UUID.test(b.project_id) || typeof b.request_sha256 !== "string" || !SHA256.test(b.request_sha256)) return bad();
      if (typeof b.state !== "string" || !RUN_STATES.includes(b.state)) return bad();
      if (!intIn(b.matches, 100000) || !intIn(b.clips, 100000)) return bad();
      if (!(b.film_seconds === undefined || b.film_seconds === null || (typeof b.film_seconds === "number" && Number.isFinite(b.film_seconds) && b.film_seconds >= 0 && b.film_seconds <= 86400))) return bad();
      if (!(b.error_code === undefined || b.error_code === null || (typeof b.error_code === "string" && /^[a-z_]{1,40}$/.test(b.error_code)))) return bad();
      const reason = typeof b.error_code === "string" ? b.error_code : null;
      if (reason !== null && !REPORT_CODES.includes(reason)) return fail(400, "invalid_request", "That is not a reason Ryagram knows for a build to stop.");
      if (b.state === "failed" && reason === null) return fail(400, "invalid_request", "A failed build needs its reason.");
      if (b.state !== "failed" && reason !== null) return fail(400, "invalid_request", "Only a failed build has a reason.");
      // PROGRESS (migrations/20261128000100): step_total 0 to 1000, step_done 0 to step_total and only with it, percent 0 to 100; only while a build runs
      const has = (v: unknown) => v !== undefined && v !== null;
      if (!intIn(b.step_total, 1000) || !intIn(b.percent, 100) || !intIn(b.step_done, 1000)) return bad();
      if (has(b.step_done) && (!has(b.step_total) || (b.step_done as number) > (b.step_total as number))) return bad();
      const progress = has(b.step_done) || has(b.step_total) || has(b.percent);
      if (progress && !["planning", "matching", "building"].includes(b.state)) return fail(400, "invalid_request", "Progress is only sent while a build is running.");
      // HITS CONFIRMED (migrations/20261213000200): a real true or false only, and only with done; absent or null = not sent (every plain compilation)
      if (!(b.hits_confirmed === undefined || b.hits_confirmed === null || typeof b.hits_confirmed === "boolean")) return bad();
      const hits = typeof b.hits_confirmed === "boolean" ? b.hits_confirmed : null;
      if (hits !== null && b.state !== "done") return fail(400, "invalid_request", "Whether every hit is confirmed is only sent with done.");
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "compilation_report_ip", 120, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      const n = (v: unknown) => (typeof v === "number" ? v : null);
      const id = await d.db.compilationReport(h, b.project_id, b.request_sha256, b.state, n(b.matches), n(b.clips), n(b.film_seconds), typeof b.error_code === "string" ? b.error_code : null,
                                              progress ? { stepDone: n(b.step_done), stepTotal: n(b.step_total), percent: n(b.percent) } : null, hits);
      return reply(200, { run_id: Number(id) });
    }
    if (route === CALIBRATE_ROUTE) {                                                       // counts only; refused here, before the database, unless it is exactly the closed report
      const bad = () => fail(400, "invalid_request", "That report of checked matches was not valid. Nothing was saved.");
      if (Object.keys(b).some((k) => FILE_KEYS.test(k))) return fail(400, "invalid_request", "A report of checked matches holds counts only, never a file, a path or a link.");
      if (Object.keys(b).length !== CALIBRATE_KEYS.length || CALIBRATE_KEYS.some((k) => !(k in b))) return bad();
      if (b.schema !== CALIBRATE_SCHEMA || b.opt_in !== true) return bad();                 // nothing is taken without the person's opt-in
      if (typeof b.project_id !== "string" || !UUID.test(b.project_id) || typeof b.request_sha256 !== "string" || !SHA256.test(b.request_sha256)) return bad();
      const counts = ["confirmed", "rejected", "total", "repeat_total", "repeat_agree"].map((k) => b[k]);
      if (counts.some((v) => typeof v !== "number" || !Number.isInteger(v) || v < 0 || v > 200)) return bad();
      const [confirmed, rejected, total, repeatTotal, repeatAgree] = counts as number[];
      if (confirmed + rejected > total || repeatAgree > repeatTotal) return bad();
      const gold = b.gold;
      if (!Array.isArray(gold) || gold.length > 6) return bad();
      const ids = new Set<string>();
      for (const g of gold) {
        if (!g || typeof g !== "object" || Array.isArray(g) || Object.keys(g).length !== 2 || typeof g.gold_id !== "string" || !/^pd-[0-9]{3}$/.test(g.gold_id)
            || (g.answer !== "confirm" && g.answer !== "reject") || ids.has(g.gold_id)) return bad();
        ids.add(g.gold_id);
      }
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "calibrate_answers_ip", 30, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      const r = await d.db.calibrateAnswers(h, { projectId: b.project_id, requestSha256: b.request_sha256, confirmed, rejected, total, repeatTotal, repeatAgree,
                                                 gold: (gold as { gold_id: string; answer: string }[]).map((g) => ({ gold_id: g.gold_id, answer: g.answer })) });
      const num = (v: unknown) => (typeof v === "number" && Number.isInteger(v) && v >= 0 ? v : 0);
      return reply(200, { ok: r?.ok === true, already: r?.already === true, credits_held: num(r?.credits_held), credits_added: num(r?.credits_added),
                          release_at: typeof r?.release_at === "string" ? r.release_at : null,
                          not_earned: typeof r?.not_earned === "string" && NOT_EARNED.includes(r.not_earned) ? r.not_earned : null });
  }
    if (route === FEEDBACK_ROUTE) {                                                        // one closed choice and an optional note; refused here, before the database, if it names a file or has any other key
      const bad = () => fail(400, "invalid_request", "That feedback was not valid.");
      if (Object.keys(b).some((k) => FILE_KEYS.test(k))) return fail(400, "invalid_request", "Feedback holds a choice and a short note only, never a file, a path or a link.");
      if (Object.keys(b).some((k) => !FEEDBACK_KEYS.includes(k))) return bad();
      if (typeof b.part !== "string" || !/^[a-z][a-z0-9_]{1,39}$/.test(b.part)) return bad();
      if (typeof b.choice !== "string" || !FEEDBACK_CHOICES.includes(b.choice)) return bad();
      if (typeof b.subject_kind !== "string" || !FEEDBACK_KINDS.includes(b.subject_kind)) return bad();
      const sid = b.subject_id === undefined || b.subject_id === null ? null : b.subject_id;
      if (sid !== null && (typeof sid !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(sid))) return bad();
      if ((b.subject_kind === "none") !== (sid === null)) return bad();
      const note = b.note === undefined || b.note === null ? null : b.note;
      if (note !== null && (typeof note !== "string" || note.length > 2000)) return bad();
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "beta_feedback_ip", 30, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      const r = await d.db.betaFeedback(h, { part: b.part, subjectKind: b.subject_kind, subjectId: sid as string | null, choice: b.choice, note: note as string | null });
      const num = (v: unknown) => (typeof v === "number" && Number.isInteger(v) && v >= 0 ? v : 0);
      return reply(200, { saved: r?.saved === true, id: num(r?.id), left_today: num(r?.left_today) });
    }
    if (route === "/node/download-update") {                                               // the app tells the STATE of one plan; a receipt only with 'done'
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "download_update_ip", 120, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      const bad = () => fail(400, "invalid_request", "That request was not valid.");
      if (typeof b.id !== "string" || !UUID.test(b.id) || typeof b.state !== "string" || !DL_STATES.includes(b.state)) return bad();
      const receipt = b.receipt === undefined || b.receipt === null ? null : b.receipt;
      if (receipt !== null && (typeof receipt !== "object" || Array.isArray(receipt) || b.state !== "done")) return bad();
      const r = await d.db.downloadUpdate(h, b.id, b.state, receipt as Record<string, unknown> | null);
      if (r === null || r === undefined) return fail(404, "not_found", "That download request was not found.");
      return reply(200, { state: String(r) });
    }
    if (route === "/node/edit-summary") {
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "edit_summary_ip", 60, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      const bad = () => fail(400, "invalid_request", "That request was not valid.");
      if (typeof b.project_id !== "string" || !UUID.test(b.project_id) || typeof b.mirror !== "boolean") return bad();
      if (b.ai_visible !== undefined && typeof b.ai_visible !== "boolean") return bad();
      const summary = b.summary === undefined || b.summary === null ? null : b.summary;
      if (summary !== null && (typeof summary !== "object" || Array.isArray(summary))) return bad();
      if (b.mirror && summary === null) return bad();                                                // mirroring needs the summary; stopping needs none
      const applied = b.applied === undefined ? [] : b.applied;
      if (!Array.isArray(applied) || applied.length > 100 || applied.some((a) => !a || typeof a !== "object" || !Number.isInteger((a as { op_id?: unknown }).op_id) || (a as { op_id: number }).op_id < 1
          || typeof (a as { ok?: unknown }).ok !== "boolean" || Object.keys(a as object).some((k) => k !== "op_id" && k !== "ok"))) return bad();
      const r = await d.db.editPostSummary(h, b.project_id, b.mirror, b.ai_visible === true, summary as Record<string, unknown> | null, applied as { op_id: number; ok: boolean }[]);
      return reply(200, { revision: r.revision, mirrored: r.mirrored, ai_visible: r.ai_visible });
    }
    if (isCompilation) {
      const who = await caller(req, d.salt);
      if (!(await d.db.hit(who, "compilation_ip", 60, 60))) return fail(429, "slow_down", "Too many tries. Wait a minute and try again.");
      if (route === "/node/compilation/status") return reply(200, { status: await d.db.compilationStatus(h) });
      if (route === "/node/compilation/start") {
        if (!isStr(b.title, 200) || !b.title.trim()) return fail(400, "invalid_request", "Give the film a title of 1 to 200 letters.");
        const bytes = b.bytes;
        if (typeof bytes !== "number" || !Number.isInteger(bytes) || bytes < 1) return fail(400, "invalid_request", "That request was not valid.");
        const cap = d.maxCompilationBytes ?? 1_000_000_000;
        if (bytes > cap) return fail(413, "too_large", `That film is larger than this computer may upload (${Math.round(cap / 1_000_000)} MB).`);
        if (typeof b.sha256 !== "string" || !SHA256.test(b.sha256)) return fail(400, "invalid_request", "That request was not valid.");
        if (b.rights !== true) return fail(400, "rights_required", "Tick that you have the right to share what is in this film.");          // explicit true, never implied
        const r = await d.db.compilationBegin(h, b.title.trim(), bytes, b.sha256, true, optNum(b.duration_s), optNum(b.width), optNum(b.height));
        if (!r || typeof r.id !== "string" || !UUID.test(r.id) || !compilationPathOk(r.path, r.id)) return fail(500, "server_error", "Something went wrong. Try again in a moment.");     // nothing is signed for an odd path
        return reply(200, { id: r.id, path: r.path, upload_url: await d.storage.signUpload(r.path) });
      }
      if (typeof b.id !== "string" || !UUID.test(b.id)) return fail(400, "invalid_request", "That request was not valid.");
      if (route === "/node/compilation/finish") { const r = await d.db.compilationFinish(h, b.id); return reply(200, { id: r.id, expires_at: String(r.expires_at ?? "") }); }
      return reply(200, { cancelled: !!(await d.db.compilationCancel(h, b.id)) });
    }
    if (typeof b.job_id !== "string" || !UUID.test(b.job_id)) return fail(400, "invalid_request", "That request was not valid.");
    const jobId = b.job_id;
    if (route === "/node/heartbeat") {
      const ok = await d.db.heartbeat(h, jobId, optNum(b.progress), optStr(b.note, 500), b.detail && typeof b.detail === "object" ? b.detail : null);
      return reply(200, { ok: !!ok });
    }
    if (route === "/node/state") {
      if (typeof b.state !== "string" || !NODE_STATES.includes(b.state)) return fail(400, "invalid_request", "That request was not valid.");
      // At "complete" the DATABASE (rev4 report_state) compares every registered file with what Storage actually holds and refuses a missing or wrong-sized one (42501, so 403 here).
      const j = await d.db.reportState(h, jobId, b.state, optStr(b.error_code, 80), optStr(b.error_detail, 2000), optStr(b.engine_commit, 80), typeof b.engine_dirty === "boolean" ? b.engine_dirty : null);
      return reply(200, { job: publicJob(j) });
    }
    if (route === "/node/retry") {
      if (!isStr(b.error_code, 80)) return fail(400, "invalid_request", "That request was not valid.");
      return reply(200, { result: await d.db.retry(h, jobId, b.error_code, optStr(b.error_detail, 2000)) });
    }
    // /node/artifact: the database validates the job state and kind and DERIVES the path; this function then signs that one path. The request never names a path.
    if (typeof b.kind !== "string" || !KINDS.includes(b.kind)) return fail(400, "invalid_request", "That request was not valid.");
    const bytes = b.bytes;
    if (typeof bytes !== "number" || !Number.isInteger(bytes) || bytes < 0) return fail(400, "invalid_request", "That request was not valid.");
    const cap = d.maxFileBytes ?? 200_000_000;
    if (bytes > cap) return fail(413, "too_large", `That file is larger than this computer may upload (${Math.round(cap / 1_000_000)} MB).`);
    if (typeof b.sha256 !== "string" || !SHA256.test(b.sha256)) return fail(400, "invalid_request", "That request was not valid.");
    const path = await d.db.registerArtifact(h, jobId, b.kind, bytes, b.sha256, optNum(b.duration_s), optNum(b.width), optNum(b.height));
    if (!pathOk(path, jobId)) return fail(500, "server_error", "Something went wrong. Try again in a moment.");          // nothing is signed for a path of an unexpected shape
    return reply(200, { path, upload_url: await d.storage.signUpload(path) });
  } catch (e) {
    if (COMPILATION_ROUTES.includes(route)) { const r = compilationRefusal(e); if (r) return r; }
    if (route === REPORT_ROUTE) { const r = reportRefusal(e); if (r) return r; }
    if (route === CALIBRATE_ROUTE) { const r = calibrateRefusal(e); if (r) return r; }
    if (route === FEEDBACK_ROUTE) { const r = feedbackRefusal(e); if (r) return r; }
    if (DOWNLOAD_ROUTES.includes(route)) {
      if ((e as { code?: string })?.code === "22023") return fail(400, "invalid_request", "That download update was not accepted.");
    }
    if (EDIT_ROUTES.includes(route)) {
      const code = (e as { code?: string })?.code;
      if (code === "PT404") return fail(404, "not_found", "That film was not found among your projects.");
      if (code === "22023") return fail(400, "invalid_request", "The track summary was not accepted.");
    }
    return dbError(e);
  }
}
