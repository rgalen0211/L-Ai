// The real database layer: every call is a node_* function, run as the role node_runner, which can execute NOTHING else (WORKER's r9_node_draft.sql).
// No function takes an owner id; the person is resolved inside the database from the token's SHA-256 hash, on every call. The query function is injected
// (index.ts wires npm:postgres), so this mapping is plain TypeScript and unit-testable. The function names marked REQUESTED are not in the 49033a5 draft yet.
import type { BetaFeedback, CalibrateAnswersResult, CalibrateReport, CompilationProgress, CompilationRequestRow, CompilationStatus, DownloadPlanRow, EditPendingRow, EditSummaryResult, ExchangeResult, NodeAccount, NodeDb, NodeJob } from "../node-core/types.ts";

export type Query = (sql: string, params: unknown[]) => Promise<Record<string, unknown>[]>;

/** Text-protocol parameters: objects as JSON text, cast in SQL (the driver is never asked to know jsonb). */
const wire = (v: unknown) => (v !== null && typeof v === "object" ? JSON.stringify(v) : v);
const placeholders = (types: string[]) => types.map((t, i) => (t === "jsonb" ? `$${i + 1}::text::jsonb` : `$${i + 1}::${t}`)).join(", ");

export class NodeSql implements NodeDb {
  private q: Query;
  constructor(q: Query) { this.q = q; }

  private async scalar<T>(name: string, types: string[], args: unknown[]): Promise<T> {
    const rows = await this.q(`select public.${name}(${placeholders(types)}) as r`, args.map(wire));
    return rows[0]?.r as T;
  }
  private async row(name: string, types: string[], args: unknown[]): Promise<Record<string, unknown> | null> {
    const rows = await this.q(`select * from public.${name}(${placeholders(types)})`, args.map(wire));
    return rows[0] ?? null;
  }

  hit(caller: string, bucket: string, max: number, windowSeconds: number) { return this.scalar<boolean>("node_hit", ["text", "text", "int", "int"], [caller, bucket, max, windowSeconds]); }      // REQUESTED
  deviceBegin(deviceHash: string, userCode: string, computerName: string) { return this.scalar<{ user_code: string; expires_in: number; interval: number }>("node_device_begin", ["text", "text", "text"], [deviceHash, userCode, computerName]); }
  deviceExchange(deviceHash: string, tokenHash: string) { return this.scalar<ExchangeResult>("node_device_exchange", ["text", "text"], [deviceHash, tokenHash]); }
  account(accessHash: string) { return this.scalar<{ account: NodeAccount }>("node_account", ["text"], [accessHash]); }
  signout(accessHash: string) { return this.scalar<{ ok: boolean }>("node_signout", ["text"], [accessHash]); }
  claim(accessHash: string): Promise<NodeJob | null> { return this.row("node_claim", ["text"], [accessHash]) as Promise<NodeJob | null>; }
  async heartbeat(accessHash: string, jobId: string, progress: number | null, note: string | null, detail: unknown | null) {
    return !!(await this.scalar<boolean>("node_heartbeat", ["text", "uuid", "numeric", "text", "jsonb"], [accessHash, jobId, progress, note, detail]));
  }
  async reportState(accessHash: string, jobId: string, state: string, errorCode: string | null, errorDetail: string | null, engineCommit: string | null, engineDirty: boolean | null) {
    const r = await this.row("node_report_state", ["text", "uuid", "public.job_state", "text", "text", "text", "boolean"], [accessHash, jobId, state, errorCode, errorDetail, engineCommit, engineDirty]);
    return (r ?? {}) as NodeJob;
  }
  async retry(accessHash: string, jobId: string, errorCode: string, errorDetail: string | null) { return String(await this.scalar("node_retry", ["text", "uuid", "text", "text"], [accessHash, jobId, errorCode, errorDetail])); }
  compilationRequests(accessHash: string) { return this.scalar<CompilationRequestRow[]>("node_compilation_requests", ["text"], [accessHash]); }
  // migrations/20261127000300_compilations_for_everyone.sql (NOT APPLIED until Ryan applies it, live step 81)
  // with progress: the 11-argument form (migrations/20261128000100); without: the 8-argument form, so a report with no progress works before and after that migration
  async compilationReport(accessHash: string, projectId: string, requestSha256: string, state: string, matches: number | null, clips: number | null, filmSeconds: number | null, errorCode: string | null,
                          progress?: CompilationProgress | null, hitsConfirmed?: boolean | null) {
    if (typeof hitsConfirmed === "boolean") {                // migrations/20261213000200: the 12-argument form, only when the app sent a yes or no (a word counter's done)
      return Number(await this.scalar("node_compilation_report", ["text", "uuid", "text", "text", "int", "int", "numeric", "text", "int", "int", "int", "boolean"],
                                      [accessHash, projectId, requestSha256, state, matches, clips, filmSeconds, errorCode, progress?.stepDone ?? null, progress?.stepTotal ?? null, progress?.percent ?? null, hitsConfirmed]));
    }
    if (progress) {
      return Number(await this.scalar("node_compilation_report", ["text", "uuid", "text", "text", "int", "int", "numeric", "text", "int", "int", "int"],
                                      [accessHash, projectId, requestSha256, state, matches, clips, filmSeconds, errorCode, progress.stepDone, progress.stepTotal, progress.percent]));
    }
    return Number(await this.scalar("node_compilation_report", ["text", "uuid", "text", "text", "int", "int", "numeric", "text"], [accessHash, projectId, requestSha256, state, matches, clips, filmSeconds, errorCode]));
  }
  // migrations/20261027000500_download_plans.sql (NOT APPLIED until Ryan applies it)
  downloadPlans(accessHash: string) { return this.scalar<DownloadPlanRow[]>("node_download_plans", ["text"], [accessHash]); }
  downloadUpdate(accessHash: string, id: string, state: string, receipt: Record<string, unknown> | null) { return this.scalar<string | null>("node_download_update", ["text", "uuid", "text", "jsonb"], [accessHash, id, state, receipt]); }
  // migrations/20261027000400_live_editor.sql (NOT APPLIED until Ryan applies it)
  editPending(accessHash: string) { return this.scalar<EditPendingRow[]>("node_edit_pending", ["text"], [accessHash]); }
  editPostSummary(accessHash: string, projectId: string, mirror: boolean, aiVisible: boolean, summary: Record<string, unknown> | null, applied: { op_id: number; ok: boolean }[]) {
    return this.scalar<EditSummaryResult>("node_edit_post_summary", ["text", "uuid", "boolean", "boolean", "jsonb", "jsonb"], [accessHash, projectId, mirror, aiVisible, summary, applied]);
  }
  // migrations/20261128000400_compilation_match_labels.sql (NOT APPLIED until Ryan applies it, live step 88)
  calibrateAnswers(accessHash: string, r: CalibrateReport) {
    return this.scalar<CalibrateAnswersResult>("node_calibrate_answers", ["text", "uuid", "text", "int", "int", "int", "int", "int", "jsonb"],
      [accessHash, r.projectId, r.requestSha256, r.confirmed, r.rejected, r.total, r.repeatTotal, r.repeatAgree, JSON.stringify(r.gold)]);
  }
  // migrations/20261129000100_beta_feedback.sql (NOT APPLIED until Ryan applies it, live step 89)
  betaFeedback(accessHash: string, f: BetaFeedback) {
    return this.scalar<{ saved: boolean; id: number; left_today: number }>("node_beta_feedback", ["text", "text", "text", "text", "text", "text"],
      [accessHash, f.part, f.subjectKind, f.subjectId, f.choice, f.note]);
  }
  compilationStatus(accessHash: string) { return this.scalar<CompilationStatus>("node_compilation_status", ["text"], [accessHash]); }
  compilationBegin(accessHash: string, title: string, bytes: number, sha256: string, rights: boolean, durationS: number | null, width: number | null, height: number | null) {
    return this.scalar<{ id: string; path: string }>("node_compilation_begin", ["text", "text", "bigint", "text", "boolean", "numeric", "int", "int"], [accessHash, title, bytes, sha256, rights, durationS, width, height]);
  }
  compilationFinish(accessHash: string, id: string) { return this.scalar<{ id: string; expires_at: string }>("node_compilation_finish", ["text", "uuid"], [accessHash, id]); }
  async compilationCancel(accessHash: string, id: string) { return !!(await this.scalar<boolean>("node_compilation_cancel", ["text", "uuid"], [accessHash, id])); }
  async registerArtifact(accessHash: string, jobId: string, kind: string, bytes: number, sha256: string, durationS: number | null, width: number | null, height: number | null) {
    return String(await this.scalar("node_register_artifact", ["text", "uuid", "public.artifact_kind", "bigint", "text", "numeric", "int", "int"], [accessHash, jobId, kind, bytes, sha256, durationS, width, height]));
  }
}
