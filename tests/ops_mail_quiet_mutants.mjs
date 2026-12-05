// Must-fail proof for the quiet ops mail (tests/ops-mail.test.mjs, CONNECT 2026-12-04): each mutant breaks ONE thing in a scratch copy (supabase/functions + the tests, on D:) and the tests must then FAIL.
// A baseline run on the unbroken copy must PASS first, and every text must occur exactly once. A nonzero exit that is not a test failure is "ran badly", not "caught".
// Run: node tests/ops_mail_quiet_mutants.mjs   (exit 0 only when every mutant is caught). One runner at a time per tree.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-opsmail-${process.pid}`);   // CONNECT 12-05 (CC1 01:07): the caller's TEMP, one folder per run; MUT_SCRATCH still wins (and is emptied: give it a NEW folder)
const OM = 'supabase/functions/_shared/ops_mail.ts';
const TK = 'supabase/functions/ops-tick/tick.ts';
const DG = 'supabase/functions/ops-digest/digest.ts';
const TESTS = ['tests/ops-mail.test.mjs', 'tests/cron-job-secrets.test.mjs'];
const mutants = [
  ['a routine key (support_overdue) is on the keep list', OM, '"restore_test_failed"] as const;', '"restore_test_failed", "support_overdue"] as const;'],
  ['creator applications are on the keep list', OM, '"restore_test_failed"] as const;', '"restore_test_failed", "creator"] as const;'],
  ['every key is worth an email', OM, 'return (MAIL_KEEP_KEYS as readonly string[]).includes(String(key).split(":")[0]);', 'return true;'],
  ['the outage key worker_stale is no longer kept', OM, '"stripe_needs_review", "cost", "worker_stale", ', '"stripe_needs_review", "cost", '],
  ['the payment key stripe_needs_review is no longer kept', OM, '"abuse", "stripe_needs_review", ', '"abuse", '],
  ['abuse reports are no longer kept', OM, '["urgent", "abuse", ', '["urgent", '],
  ['the key is matched whole, so abuse:7 is no longer kept', OM, 'String(key).split(":")[0]', 'String(key)'],
  ['routine alerts are mailed anyway', TK, 'const mailable = r.new_alerts.filter((a) => !a.urgent && worthAnEmail(a.key));', 'const mailable = r.new_alerts.filter((a) => !a.urgent);'],
  ['routine alerts are not marked notified', TK, 'if (quiet.length) { try { await deps.markNotified(quiet.map((a) => a.key)); }', 'if (false) { try { await deps.markNotified(quiet.map((a) => a.key)); }'],
  ['the urgent mail ignores the secret address', TK, 'await deps.sender.send({ kind: "urgent", to: deps.to ?? OPS_TO,', 'await deps.sender.send({ kind: "urgent", to: OPS_TO,'],
  ['the alert mail ignores the secret address', TK, 'await deps.sender.send({ kind: "alert", to: deps.to ?? OPS_TO,', 'await deps.sender.send({ kind: "alert", to: OPS_TO,'],
  ['the daily digest is not retired', DG, '  if (!deps.digestOn) return reply(caller, 200, { sent: false, reason: "the daily email is retired" });', ''],
  ['the digest is retired before it checks the caller (answers a stranger)', DG, '  const caller = whoCalls(req, deps.serviceKey, deps.jobSecret);\n  if (!caller) return json(403, { error: "Not allowed." });\n  if (!deps.digestOn)', '  const caller = whoCalls(req, deps.serviceKey, deps.jobSecret);\n  if (!deps.digestOn)'],
  ['any text is accepted as the recipient', OM, 'return v.length <= 254 && ADDRESS.test(v) ? v : null;', 'return v.length > 0 ? v : null;'],
  ['a list of addresses is accepted as the recipient', OM, 'const ADDRESS = /^[A-Za-z0-9._%+-]+@', 'const ADDRESS = /^[A-Za-z0-9._%+,@-]+@'],
  ['a missing recipient still lets ops mail go live', OM, 'return opsRecipient(env) ? chooseSender(env, outbox, fetchFn) : dryRunSender(outbox);', 'return chooseSender(env, outbox, fetchFn);'],
  ['customer mail is held back by the missing ops recipient', OM, '  if (env("OPS_MAIL_MODE") === "resend" && env("RESEND_API_KEY") && env("OPS_MAIL_FROM")) {', '  if (opsRecipient(env) && env("OPS_MAIL_MODE") === "resend" && env("RESEND_API_KEY") && env("OPS_MAIL_FROM")) {'],
  ['the old uselai.com mailbox is the placeholder again', OM, 'export const OPS_TO = "ops-alerts-unset@invalid";', 'export const OPS_TO = "ryagram@uselai.com";'],
  ['a personal mailbox is written into the code', OM, 'export const OPS_TO = "ops-alerts-unset@invalid";', 'export const OPS_TO = "someone@gmail.com";'],
];

function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(path.join(scratch, 'tests'), { recursive: true });
  fs.cpSync(path.join(root, 'supabase', 'functions'), path.join(scratch, 'supabase', 'functions'), { recursive: true });
  fs.copyFileSync(path.join(root, 'supabase', 'README.md'), path.join(scratch, 'supabase', 'README.md'));
  for (const t of TESTS) fs.copyFileSync(path.join(root, t), path.join(scratch, t));
}
function run() {
  const r = spawnSync(process.execPath, ['--test', ...TESTS], { cwd: scratch, encoding: 'utf8', timeout: 180000 });
  const out = String(r.stdout) + String(r.stderr);
  return { pass: r.status === 0, ranBadly: r.error || !/ℹ tests \d+/.test(out), out };
}

fresh();
const base = run();
if (!base.pass || base.ranBadly) { console.log('BASELINE FAILS (nothing proved)'); process.exit(2); }
let missed = 0;
for (const [name, rel, from, to] of mutants) {
  fresh();
  const f = path.join(scratch, rel);
  const s = fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n');
  const n = s.split(from).length - 1;
  if (n !== 1) { console.log(`BAD MUTANT (text occurs ${n} times): ${name}`); process.exit(2); }
  fs.writeFileSync(f, s.replace(from, to));
  const r = run();
  if (r.ranBadly) { console.log(`RAN BADLY: ${name}`); process.exit(2); }
  if (r.pass) { missed++; console.log(`MISSED  ${name}`); } else console.log(`caught  ${name}`);
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) MISSED` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
