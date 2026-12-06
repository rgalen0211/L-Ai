// Must-fail proof for tests/connect-admin-words-1206.test.mjs (CONNECT 2026-12-06, the administrator line on the consent route): each mutant breaks ONE thing in a scratch copy and the suite must then FAIL.
// A baseline run on the unbroken copy must PASS first; every mutant's text must occur EXACTLY once. Run ALONE:  node tests/connect_admin_words_mutants.mjs   (exit 0 only when every mutant is caught; 2 = baseline failed)
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-adminwords');
const SUITE = 'connect-admin-words-1206.test.mjs';
const AC = 'assets/app-connect.js', AL = 'assets/app-library.js', MG = 'supabase/migrations/20261018000100_connect_ai.sql';
const mutants = [
  ['an administrator is still told the plain line (the reason is never used)', AC, "if (c && typeof c.reason === 'string' && ADMIN_REASON.test(c.reason)) {", "if (false) {"],
  ['every reason is shown, not only the administrator one', AC, "if (c && typeof c.reason === 'string' && ADMIN_REASON.test(c.reason)) {", "if (c && typeof c.reason === 'string') {"],
  ['the administrator test matches anywhere in the sentence', AC, "const ADMIN_REASON = /^Administrator accounts cannot be connected/;", "const ADMIN_REASON = /Administrator accounts cannot be connected/;"],
  ['an error from the server breaks the page instead of keeping the plain line', AC, "} catch { /* the plain line stays */ }", "} catch (e) { throw e; }"],
  ['the view asks the server even with no request id', AC, "if (requestId) {", "if (true) {"],
  ['the view decides for the person', AC, "const c = await data.connectConsentCheck(requestId);", "const c = await data.connectConsentCheck(requestId); await data.connectConsentDecide(requestId, true, ['read']);"],
  ['the administrator line still tells them to write to us', AC, "line = c.reason; note = 'Sign in with a regular account to connect an AI.';", "line = c.reason + ' To ask for it, write to hello@ryagram.com.'; note = 'Sign in with a regular account to connect an AI.';"],
  ['the what-to-do line is dropped', AC, "note = 'Sign in with a regular account to connect an AI.';", "note = null;"],
  ['the view offers a button', AC, "switchButton()) : null].filter(Boolean);", "switchButton()) : null, h('button', {}, 'Connect anyway')].filter(Boolean);"],
  ['the refused view no longer says which account is signed in', AC, "email ? h('section', { class: 'consent-account', 'data-key': 'consent-account' }, h('p', {}, 'You are signed in as '", "false ? h('section', { class: 'consent-account', 'data-key': 'consent-account' }, h('p', {}, 'You are signed in as '"],
  ['the switch button no longer signs out', AC, "try { await window.ryagramApp.client.auth.signOut(); } catch { out.disabled = false; }", "try { } catch { out.disabled = false; }"],
  ['the route no longer hands the request id on', AL, "await connectUi().inviteOnlyView(window.ryagramConnect.requestFromHash(hash));", "await connectUi().inviteOnlyView();"],
  ['the server no longer has the administrator sentence', MG, "why := 'Administrator accounts cannot be connected to an AI assistant.';", "why := 'Admin accounts cannot be connected.';"],
];

const run = () => spawnSync(process.execPath, ['--test', '--test-timeout=120000', path.join('tests', SUITE)], { encoding: 'utf8', cwd: scratch, timeout: 300000, killSignal: 'SIGKILL' });
const hung = (r) => { if (r.error || /test timed out after/.test(String(r.stdout) + String(r.stderr))) throw new Error('HUNG: the suite did not end in 5 minutes'); return r; };

for (const f of [AC, AL, MG]) { fs.mkdirSync(path.dirname(path.join(scratch, f)), { recursive: true }); fs.copyFileSync(path.join(root, f), path.join(scratch, f)); }
fs.mkdirSync(path.join(scratch, 'tests'), { recursive: true });
fs.copyFileSync(path.join(root, 'tests', SUITE), path.join(scratch, 'tests', SUITE));
if (fs.existsSync(path.join(root, 'package.json'))) fs.copyFileSync(path.join(root, 'package.json'), path.join(scratch, 'package.json'));

const base = hung(run());
if (base.status !== 0) { console.log('BASELINE FAILS (nothing proved):\n' + String(base.stdout).slice(-1200)); process.exit(2); }
console.log('baseline passes');
let missed = 0;
for (const [name, file, from, to] of mutants) {
  const target = path.join(scratch, file);
  const original = fs.readFileSync(path.join(root, file), 'utf8');
  const src = original.replace(/\r\n/g, '\n');
  const copies = src.split(from).length - 1;
  if (copies !== 1) { console.log(`BROKEN MUTANT (${copies} copies of the text, expected 1): ${name}`); missed++; continue; }
  fs.writeFileSync(target, src.replace(from, () => to));
  const caught = hung(run()).status !== 0;
  fs.writeFileSync(target, original);
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}`);
  if (!caught) missed++;
}
const after = hung(run());
if (after.status !== 0) { console.log('RESTORE CHECK FAILS'); process.exit(2); }
console.log(missed ? `${missed} of ${mutants.length} not caught` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
