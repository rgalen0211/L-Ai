// An in-memory stand-in for WORKER's r9_node_draft.sql (never applied), with the same rules, so the HTTP face can be proven end to end without a database.
// The SQL is the authority and has its own tests (supabase/tests/test_r9_node.py); the places where this goes beyond that draft are marked REQUESTED
// (node_hit) and are also listed in docs/node-function-contract.md for WORKER. Aligned with r9-node-draft rev3 (3ce2c65).
import type { BetaFeedback, CalibrateAnswersResult, CalibrateReport, CompilationRequestRow, CompilationStatus, DownloadPlanRow, ExchangeResult, NodeAccount, NodeDb, NodeJob } from "./types.ts";

const mask = (e: string) => e.split("@")[0].slice(0, 1) + "***@" + e.split("@")[1];
const err = (code: string, m: string) => Object.assign(new Error(m), { code });
const FILES: Record<string, { name: string; max: number }> = {
  contact_sheet: { name: "sheet.png", max: 20_000_000 }, preview: { name: "preview.mp4", max: 60_000_000 }, final_video: { name: "film.mp4", max: 500_000_000 },
  thumbnail: { name: "thumb.jpg", max: 5_000_000 }, receipt: { name: "receipt.sequence.json", max: 5_000_000 }, receipt_text: { name: "receipt.txt", max: 5_000_000 },
  metering: { name: "metering.json", max: 5_000_000 },
};
const ALLOWED: Record<string, string[]> = {
  contact_sheet: ["contact_sheet", "receipt", "receipt_text", "metering"], preview: ["preview", "thumbnail", "receipt", "receipt_text", "metering"],
  final_render: ["final_video", "thumbnail", "receipt", "receipt_text", "metering"],
};

interface Device { userCode: string; name: string; owner?: string; approved: boolean; denied: boolean; used: boolean; expires: number; interval: number; nextPoll: number }
interface Token { id: string; owner: string; name: string; expires: number; revoked: boolean }

export class FakeNodeWorld implements NodeDb {
  now = () => Date.now();
  users = new Map<string, { email: string; local_compute: boolean; worker: boolean }>();
  devices = new Map<string, Device>();
  tokens = new Map<string, Token>();
  jobs = new Map<string, NodeJob & { run_on: string; worker_user_id: string | null }>();
  stored = new Map<string, number>();                                      // what Storage holds: path -> bytes (tests set it)
  artifacts_: { job: string; kind: string; path: string; bytes: number }[] = [];
  hitLog = new Map<string, number[]>();
  calls: string[] = [];                                     // every database function the function called, in order (the tests read it)
  claimsEnabled = true;

  addUser(id: string, email: string, local_compute = false, worker = false) { this.users.set(id, { email, local_compute, worker }); }
  addJob(j: { id: string; owner_id: string; run_on: string; job_type?: string; state?: string }) {
    this.jobs.set(j.id, { project_id: "00000000-0000-4000-8000-0000000000a1", version_id: "00000000-0000-4000-8000-0000000000b1", attempt: 1, job_type: "preview",
      state: "queued", story: { clips: [] }, params: {}, worker_user_id: null, lease_expires_at: "x", worker_id: null, ...j } as never);
  }
  approve(userCode: string, owner: string): boolean {
    for (const d of this.devices.values()) if (d.userCode === userCode && !d.approved && !d.denied && !d.used && this.now() < d.expires) { d.approved = true; d.owner = owner; return true; }
    return false;
  }
  deny(userCode: string): boolean {
    for (const d of this.devices.values()) if (d.userCode === userCode && !d.approved && !d.denied) { d.denied = true; return true; }
    return false;
  }
  removeAll() { for (const t of this.tokens.values()) t.revoked = true; }
  /** What the connector's connect_scopes would answer for a node token: nothing (audience separation). */
  connectVerify(_accessHash: string): string[] | null { return null; }

  async hit(caller: string, bucket: string, max: number, windowSeconds: number): Promise<boolean> {
    this.calls.push("hit");
    if (!/^[0-9a-f]{64}$/.test(caller ?? "") || !/^[a-z0-9_]{1,30}$/.test(bucket) || !(windowSeconds >= 1 && windowSeconds <= 86400) || !(max >= 1)) throw err("22023", "bad limit");     // WORKER rev4 node_hit refuses these
    const k = bucket + "|" + caller, t = this.now(), arr = (this.hitLog.get(k) ?? []).filter((x) => t - x < windowSeconds * 1000);
    if (arr.length >= max) { this.hitLog.set(k, arr); return false; }
    arr.push(t); this.hitLog.set(k, arr); return true;
  }
  async deviceBegin(deviceHash: string, userCode: string, computerName: string) {
    this.calls.push("node_device_begin");
    if (this.devices.has(deviceHash)) throw err("23505", "dup");
    if ([...this.devices.values()].filter((d) => !d.used && this.now() < d.expires).length >= 500) throw err("PT429", "Too many sign-in codes are waiting right now.");
    this.devices.set(deviceHash, { userCode, name: computerName, approved: false, denied: false, used: false, expires: this.now() + 600_000, interval: 5, nextPoll: 0 });
    return { user_code: userCode, expires_in: 600, interval: 5 };
  }
  /** node_device_exchange (rev3): the database owns the states and the poll interval; the token is stored only as a hash and minted once. */
  async deviceExchange(deviceHash: string, tokenHash: string): Promise<ExchangeResult> {
    this.calls.push("node_device_exchange");
    const d = this.devices.get(deviceHash);
    if (!d || d.used) return { state: "expired_token" };
    if (d.denied) return { state: "access_denied" };
    if (this.now() >= d.expires) return { state: "expired_token" };
    if (this.now() < d.nextPoll) { d.interval = Math.min(d.interval + 5, 60); d.nextPoll = this.now() + d.interval * 1000; return { state: "slow_down", interval: d.interval }; }
    d.nextPoll = this.now() + d.interval * 1000;
    if (!d.approved) return { state: "authorization_pending" };
    d.used = true;
    const expires = this.now() + 30 * 86400_000;
    this.tokens.set(tokenHash, { id: "tok-" + this.tokens.size, owner: d.owner!, name: d.name, expires, revoked: false });
    const u = this.users.get(d.owner!)!;
    return { state: "ok", expires_in: 30 * 86400, account: { email: mask(u.email), computer_name: d.name, local_compute: u.local_compute } };
  }
  /** node_actor: the person comes ONLY from the live token. A worker account is not a person. */
  private actor(accessHash: string): { owner: string; token: Token } {
    if (!/^[0-9a-f]{64}$/.test(accessHash ?? "")) throw err("PT401", "Sign this computer in to Ryagram first.");
    const t = this.tokens.get(accessHash);
    if (!t || t.revoked || this.now() >= t.expires) throw err("PT401", "Sign this computer in to Ryagram first.");
    if (this.users.get(t.owner)?.worker) throw err("42501", "A worker account is not a person.");
    return { owner: t.owner, token: t };
  }
  async account(accessHash: string): Promise<{ account: NodeAccount }> {
    this.calls.push("node_account");
    const { owner, token } = this.actor(accessHash);
    const u = this.users.get(owner)!;
    return { account: { email: mask(u.email), computer_name: token.name, local_compute: u.local_compute, approved_until: new Date(token.expires).toISOString() } };
  }
  async signout(accessHash: string) {
    this.calls.push("node_signout");
    this.actor(accessHash).token.revoked = true;
    return { ok: true };
  }
  private held(a: { owner: string; token: Token }, jobId: string) {
    const j = this.jobs.get(jobId);
    if (!j || j.owner_id !== a.owner || j.run_on !== "owner_local" || j.worker_user_id !== a.owner || (j as { node_token_id?: string }).node_token_id !== a.token.id) throw err("42501", "This computer does not hold that job.");     // rev3: pinned to THIS computer's token
    return j;
  }
  async claim(accessHash: string): Promise<NodeJob | null> {
    this.calls.push("node_claim");
    const { owner, token } = this.actor(accessHash);
    if (!this.users.get(owner)!.local_compute) throw err("42501", "This account is not set to render on its own computer.");
    if (!this.claimsEnabled) return null;
    const busy = [...this.jobs.values()].some((j) => j.worker_user_id === owner && ["claimed", "running", "validating", "uploading"].includes(String(j.state)));
    if (busy) return null;
    const j = [...this.jobs.values()].find((x) => x.state === "queued" && x.owner_id === owner && x.run_on === "owner_local");       // never a house job, never another person's
    if (!j) return null;
    j.state = "claimed"; j.worker_user_id = owner; j.worker_id = "node"; (j as { node_token_id?: string }).node_token_id = token.id;
    return { ...j };
  }
  async heartbeat(accessHash: string, jobId: string, _p: number | null, _n: string | null, _d: unknown): Promise<boolean> {
    this.calls.push("node_heartbeat");
    this.held(this.actor(accessHash), jobId);
    return true;
  }
  async reportState(accessHash: string, jobId: string, state: string): Promise<NodeJob> {
    this.calls.push("node_report_state");
    const j = this.held(this.actor(accessHash), jobId);
    if (state === "complete") {                                       // rev4: every registered file must be in Storage at exactly the registered size
      for (const a of this.artifacts_.filter((x) => x.job === jobId)) {
        if (this.stored.get(a.path) !== a.bytes) throw err("42501", "The stored file is not the size this computer registered: not completed.");
      }
    }
    j.state = state;
    return { ...j };
  }
  async retry(accessHash: string, jobId: string): Promise<string> {
    this.calls.push("node_retry");
    const j = this.held(this.actor(accessHash), jobId);
    j.state = "queued"; j.worker_user_id = null;
    return "requeued";
  }
  async registerArtifact(accessHash: string, jobId: string, kind: string, bytes: number): Promise<string> {
    this.calls.push("node_register_artifact");
    const j = this.held(this.actor(accessHash), jobId);
    if (j.state !== "uploading") throw err("42501", "This worker does not hold the job in the uploading state.");
    if (!(ALLOWED[String(j.job_type)] ?? []).includes(kind)) throw err("22023", "not allowed");
    const f = FILES[kind];
    if (bytes > f.max) throw err("22023", "too big");
    const path = `${j.owner_id}/${j.project_id}/${j.version_id}/${j.id}/${f.name}`;           // derived from the JOB; nothing the request said
    this.artifacts_.push({ job: jobId, kind, path, bytes });
    return path;
  }

  // ------------------------------------------------------------------------------------- private links for films made on the person's own computer (NEXT-CONNECT 120)
  // The same rules as supabase/connect-drafts/compilation_delivery_draft.sql (the SQL is the authority and has its own check): the switch, the ACTIVE PLAN, the plan's config row, one upload at a time,
  // the kept total, the rights tick, the stored size at finish, the plan again at finish. Nothing here knows about a tester flag.
  compilationSwitchOn = false;
  plans = new Map<string, string | null>();              // owner -> the code of their ACTIVE plan (absent or null = no active plan)
  planLimits = new Map<string, { enabled: boolean; max_film_bytes: number; max_kept_bytes: number; starts_per_hour: number }>();
  compilations = new Map<string, { id: string; owner: string; title: string; bytes: number; sha256: string; path: string; state: string; rights: boolean; expires_at?: string }>();
  private compLimits(owner: string) {
    if (!this.compilationSwitchOn) throw err("42501", "Private links for films made on your computer are not switched on yet.");
    const plan = this.plans.get(owner) ?? null;
    if (!plan) throw err("42501", "Private links are part of a Ryagram plan. Choose a plan on the website, then try again.");
    const lim = this.planLimits.get(plan);
    if (!lim || !lim.enabled) throw err("42501", "Your plan does not include private links for films made on your computer.");
    return lim;
  }
  /** requests the person's AI wrote, by owner (the tests fill it with addRequest) */
  requests: { owner: string; project_id: string; title: string; request: Record<string, unknown>; sha256: string; updated_at: string }[] = [];
  addRequest(owner: string, projectId: string, title: string, request: Record<string, unknown>, updatedAt = new Date().toISOString()) {
    this.requests.push({ owner, project_id: projectId, title, request, sha256: "a".repeat(64), updated_at: updatedAt });
  }
  async compilationRequests(accessHash: string): Promise<CompilationRequestRow[]> {
    this.calls.push("node_compilation_requests");
    const { owner } = this.actor(accessHash);
    return this.requests.filter((r) => r.owner === owner).sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 20)
      .map((r) => ({ project_id: r.project_id, title: r.title, request: r.request, sha256: r.sha256, updated_at: r.updated_at }));
  }
  /** compilation build reports (migrations/20261127000300): the accounts with compilations on, and the runs (the SQL is the authority and has its own suite) */
  compilationsOn = new Set<string>();
  runs: { id: number; owner: string; project_id: string; sha: string; state: string; matches: number | null; clips: number | null; film_seconds: number | null; error_code: string | null; started: number }[] = [];
  async compilationReport(accessHash: string, projectId: string, sha: string, state: string, matches: number | null, clips: number | null, filmSeconds: number | null, errorCode: string | null,
                          progress: { stepDone: number | null; stepTotal: number | null; percent: number | null } | null = null, hitsConfirmed: boolean | null = null): Promise<number> {
    this.calls.push("node_compilation_report");
    this.lastProgress = progress;
    this.lastHits = hitsConfirmed;
    const { owner } = this.actor(accessHash);
    if (!this.compilationsOn.has(owner)) throw err("42501", "Compilations are not open for this account yet.");
    if (!["planning", "matching", "building", "done", "failed", "cancelled"].includes(state)) throw err("22023", "That is not a compilation state.");
    if (!this.requests.some((r) => r.owner === owner && r.project_id === projectId && r.sha256 === sha)) throw err("PT404", "That request is not the project's current one. Load it again.");
    const active = this.runs.find((r) => r.owner === owner && ["planning", "matching", "building"].includes(r.state));
    if (active && (active.project_id !== projectId || active.sha !== sha)) throw err("55000", "Another compilation is still being made on your computer. Let it finish or cancel it first.");
    if (!active) {
      if (["done", "failed", "cancelled"].includes(state)) throw err("22023", "There is no build running for this request: a new build starts with planning.");
      if (state !== "planning") throw err("22023", "There is no build running for this request: a new build starts with planning, even after one ended.");
      if (this.runs.filter((r) => r.owner === owner && this.now() - r.started < 86400_000).length >= 30) throw err("PT429", "You have started 30 compilations in the last 24 hours. Try again later.");
      const run = { id: this.runs.length + 1, owner, project_id: projectId, sha, state, matches, clips, film_seconds: filmSeconds, error_code: errorCode, started: this.now() };
      this.runs.push(run);
      return run.id;
    }
    active.state = state; active.matches = matches ?? active.matches; active.clips = clips ?? active.clips; active.film_seconds = filmSeconds ?? active.film_seconds;
    active.error_code = state === "failed" ? errorCode : null;
    return active.id;
  }
  /** checked-match reports (migrations/20261128000400; the SQL is the authority and has its own suite): the switch, and the reported requests by owner */
  calibrateOn = false;
  calibrated = new Map<string, CalibrateReport>();
  async calibrateAnswers(accessHash: string, r: CalibrateReport): Promise<CalibrateAnswersResult> {
    this.calls.push("node_calibrate_answers");
    const { owner } = this.actor(accessHash);
    if (!this.calibrateOn) throw err("42501", "Checking matches for free renders is not open yet. Nothing was saved.");
    if (!this.compilationsOn.has(owner)) throw err("42501", "Compilations are not open for this account yet.");
    if (this.calibrated.has(owner + "|" + r.requestSha256)) return { ok: true, already: true, credits_held: 0, credits_added: 0, release_at: null, not_earned: "already_sent" };
    const runs = this.runs.filter((x) => x.owner === owner && x.project_id === r.projectId && x.sha === r.requestSha256);
    if (!runs.length) throw err("PT404", "This computer has not reported a build of that request, so its answers cannot be taken.");
    const most = Math.max(...runs.map((x) => x.matches ?? -1));
    if (most >= 0 && r.total > most) throw err("22023", "There are more answers than the matches this request found. Nothing was saved.");
    this.calibrated.set(owner + "|" + r.requestSha256, r);
    const earn = r.confirmed >= 10 && r.repeatAgree === r.repeatTotal;
    return { ok: true, already: false, credits_held: earn ? 1 : 0, credits_added: 0, release_at: earn ? new Date(this.now() + 86400_000).toISOString() : null,
             not_earned: earn ? null : r.confirmed < 10 ? "too_few" : "repeats" };
  }
  /** Beta feedback (migrations/20261129000100; the SQL is the authority and has its own suite): the open parts, and the rows */
  betaParts = new Set(["compilations", "compilations_app", "games", "geo_intelligence", "editor", "amv_maker", "calibrate", "data_films", "zoom_map"]);
  feedback: { owner: string; part: string; subjectKind: string; subjectId: string | null; choice: string; note: string | null }[] = [];
  async betaFeedback(accessHash: string, f: BetaFeedback) {
    this.calls.push("node_beta_feedback");
    const { owner } = this.actor(accessHash);
    if (!this.betaParts.has(f.part)) throw err("22023", "That part of Ryagram is not taking feedback.");
    if (f.subjectKind === "compilation_run" && !this.runs.some((r) => String(r.id) === f.subjectId && r.owner === owner)) throw err("PT404", "That build is not one of yours.");
    if (f.note !== null && f.note.length > 300) throw err("22023", "The note is at most 300 characters.");
    if (f.note !== null && /[a-z]:[\\/]|:\/\//i.test(f.note)) throw err("22023", "Leave out file names, folders and links: say what happened in your own words.");
    const n = this.feedback.filter((x) => x.owner === owner).length;
    if (n >= 30) throw err("PT429", "You have sent 30 notes today. Thank you: try again tomorrow.");
    this.feedback.push({ owner, ...f });
    return { saved: true, id: this.feedback.length, left_today: 29 - n };
  }
  /** the progress the route passed on with the last report (null = none: the 8-argument call) */
  lastProgress: { stepDone: number | null; stepTotal: number | null; percent: number | null } | null = null;
  lastHits: boolean | null = null;   // migrations/20261213000200
  /** download plans by owner (the tests fill it), and what the app told about them */
  dlPlans: { owner: string; id: string; request: Record<string, unknown>; state: string; receipt: Record<string, unknown> | null }[] = [];
  async downloadPlans(accessHash: string): Promise<DownloadPlanRow[]> {
    this.calls.push("node_download_plans");
    const { owner } = this.actor(accessHash);
    return this.dlPlans.filter((p) => p.owner === owner && ["waiting", "downloading", "unpacking"].includes(p.state)).slice(0, 5).map((p) => ({ id: p.id, request: p.request, state: p.state }));
  }
  async downloadUpdate(accessHash: string, id: string, state: string, receipt: Record<string, unknown> | null) {
    this.calls.push("node_download_update");
    const { owner } = this.actor(accessHash);
    const p = this.dlPlans.find((x) => x.owner === owner && x.id === id);
    if (!p) return null;
    if (receipt && state !== "done") throw err("22023", "A receipt comes with a finished download only.");
    p.state = state; if (receipt) p.receipt = receipt;
    return state;
  }
  /** the live editor, as far as the router can tell (the SQL is the authority): waiting changes by owner, and what was mirrored */
  editQueue: { owner: string; id: number; project_id: string; revision: number; client: string | null; op: Record<string, unknown> }[] = [];
  editProjects = new Map<string, string>();                                   // project id -> owner (the tests fill it)
  editPosts: { owner: string; project_id: string; mirror: boolean; ai_visible: boolean; summary: Record<string, unknown> | null; applied: { op_id: number; ok: boolean }[] }[] = [];
  async editPending(accessHash: string) {
    this.calls.push("node_edit_pending");
    const { owner } = this.actor(accessHash);
    return this.editQueue.filter((r) => r.owner === owner).slice(0, 100).map((r) => ({ id: r.id, project_id: r.project_id, revision: r.revision, client: r.client, op: r.op }));
  }
  async editPostSummary(accessHash: string, projectId: string, mirror: boolean, aiVisible: boolean, summary: Record<string, unknown> | null, applied: { op_id: number; ok: boolean }[]) {
    this.calls.push("node_edit_post_summary");
    const { owner } = this.actor(accessHash);
    if (this.editProjects.get(projectId) !== owner) throw err("PT404", "That project was not found among your projects.");
    this.editPosts.push({ owner, project_id: projectId, mirror, ai_visible: mirror && aiVisible, summary: mirror ? summary : null, applied });
    for (const a of applied) { const i = this.editQueue.findIndex((r) => r.owner === owner && r.project_id === projectId && r.id === a.op_id); if (i >= 0) this.editQueue.splice(i, 1); }
    if (!mirror || !aiVisible) this.editQueue = this.editQueue.filter((r) => !(r.owner === owner && r.project_id === projectId && r.client !== null));
    return { revision: this.editPosts.length, mirrored: mirror, ai_visible: mirror && aiVisible };
  }
  async compilationStatus(accessHash: string): Promise<CompilationStatus> {
    this.calls.push("node_compilation_status");
    const { owner } = this.actor(accessHash);
    const plan = this.plans.get(owner) ?? null, lim = plan ? this.planLimits.get(plan) : undefined;
    const kept = [...this.compilations.values()].filter((c) => c.owner === owner && c.state === "ready").reduce((a, c) => a + c.bytes, 0);
    return { switch_on: this.compilationSwitchOn, plan, active: !!plan, allowed: this.compilationSwitchOn && !!lim && lim.enabled,
             max_film_bytes: lim?.enabled ? lim.max_film_bytes : null, max_kept_bytes: lim?.enabled ? lim.max_kept_bytes : null, starts_per_hour: lim?.enabled ? lim.starts_per_hour : null, kept_bytes: kept };
  }
  async compilationBegin(accessHash: string, title: string, bytes: number, sha256: string, rights: boolean) {
    this.calls.push("node_compilation_begin");
    const { owner } = this.actor(accessHash);
    const lim = this.compLimits(owner);
    if (rights !== true) throw err("22023", "Tick that you have the right to share what is in this film.");
    if (!title || title.trim().length < 1 || title.trim().length > 200) throw err("22023", "Give the film a title of 1 to 200 letters.");
    if (!(bytes >= 1 && bytes <= lim.max_film_bytes)) throw err("22023", `A film can be at most ${Math.floor(lim.max_film_bytes / 1048576)} MB on your plan to get a private link. Make it shorter or smaller.`);
    if (!/^[0-9a-f]{64}$/.test(sha256 ?? "")) throw err("22023", "That file fingerprint is not valid.");
    if ([...this.compilations.values()].some((c) => c.owner === owner && c.state === "uploading")) throw err("42501", "One upload is already in progress. Wait for it to finish.");
    const kept = [...this.compilations.values()].filter((c) => c.owner === owner && c.state === "ready").reduce((a, c) => a + c.bytes, 0);
    if (kept + bytes > lim.max_kept_bytes) throw err("42501", `Your plan keeps ${Math.floor(lim.max_kept_bytes / 1048576)} MB of private links. Delete one you no longer need, then try again.`);
    const id = crypto.randomUUID(), path = `${owner}/compilations/${id}.mp4`;
    this.compilations.set(id, { id, owner, title: title.trim(), bytes, sha256, path, state: "uploading", rights: true });
    return { id, path };
  }
  async compilationFinish(accessHash: string, id: string) {
    this.calls.push("node_compilation_finish");
    const { owner } = this.actor(accessHash);
    const c = this.compilations.get(id);
    if (!c || c.owner !== owner) throw err("PT404", "Upload not found.");
    if (c.state === "ready") return { id, expires_at: c.expires_at! };
    if (c.state !== "uploading") throw err("42501", "This upload is over. Start again.");
    this.compLimits(owner);
    if (this.stored.get(c.path) !== c.bytes) throw err("42501", "The stored file is not the size this computer said. Cancel and start again.");
    c.state = "ready"; c.expires_at = new Date(this.now() + 30 * 86400_000).toISOString();
    return { id, expires_at: c.expires_at };
  }
  async compilationCancel(accessHash: string, id: string) {
    this.calls.push("node_compilation_cancel");
    const { owner } = this.actor(accessHash);
    const c = this.compilations.get(id);
    if (!c || c.owner !== owner || c.state !== "uploading") return false;
    c.state = "failed";
    return true;
  }
}
