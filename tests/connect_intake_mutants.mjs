// Must-fail proof for tests/connect-intake.test.mjs (NEXT-CONNECT 153): each mutant breaks ONE thing in a scratch copy of the connector code and the suite must then FAIL. A baseline run on the unbroken copy must PASS first.
// Run:  node tests/connect_intake_mutants.mjs   (exit 0 only when every mutant is caught)
// The intake is a pure function; there is no SQL half.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
// a planted fault that makes a suite HANG must end the run loudly, never stall it (node:test has no time limit of its own); a timeout is neither "caught" nor "missed" (11-20 audit)
const noHang = (r) => { if (r.error || /test timed out after/.test(String(r.stdout) + String(r.stderr))) throw new Error('HUNG: the suites did not end in 5 minutes (' + (r.error ? r.error.code : 'a test timed out') + '; a test that hangs for 2 minutes fails by itself, so this means a synchronous loop, and its node child may still be running: end it by its own PID): write the fault so a test fails, not hangs'); return r; };

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-in');
const C = 'supabase/functions/connect-core/';
const N = 'supabase/functions/node-core/';
const TOOLS = ['connect-intake.test.mjs'];
const JOBS = ['connect-job-wait.test.mjs'];
const I = C + 'intake.ts';
const mutants = [
  ['the scale is asked even when known', I, 'if (k.scale === undefined) {', 'if (true) {'],
  ['the place is asked even when known', I, 'if (k.place === undefined) {', 'if (true) {'],
  ['the dataset is asked even when known', I, 'if (k.dataset === undefined) {', 'if (true) {'],
  ['the years are asked even when known', I, 'if (k.years === undefined) {', 'if (true) {'],
  ['the picture is asked even when known', I, 'if (k.picture === undefined) {', 'if (true) {'],
  ['the app is asked even when known', I, 'if (kind === "compilation") {\n    if (k.have_app === undefined) {', 'if (kind === "compilation") {\n    if (true) {'],
  ['the folders are asked even when known', I, 'if (k.folders_named === undefined) {\n      return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos should it look in?', 'if (true) {\n      return mk({ step: "folders", asking: "folders_named", ask: "Which folders of your videos should it look in?'],
  ['the phrase is asked even when known', I, 'if (k.chose === undefined) {', 'if (true) {'],
  ['the old song answer is accepted as the phrase', I, '    if (k.chose !== "phrase") {', '    if (false) {'],
  ['the question offers a song again', I, 'options: ["a phrase: every time it is said"], say: null,', 'options: ["a phrase: every time it is said", "a song"], say: null,'],
  ['the last step tells the AI to send song', I, 'with the phrase and the folder names. Tell them', 'with the phrase, the folder names, and song if they chose it. Tell them'],
  ['the song is accepted into the choices', I, 'export const CHOSE = ["phrase"] as const;', 'export const CHOSE = ["phrase", "song"] as const;'],
  ['the tool schema describes a song again', C + 'tools.ts', 'Compilation: pass phrase once the person has given you the phrase to look for (every time it is said in their videos).', 'Compilation: phrase (every time it is said) or song.'],
  ['the old song answer is refused with a schema error instead of being said plainly', C + 'tools.ts', 'chose: { type: "string", maxLength: 20,', 'chose: { type: "string", enum: ["phrase"],'],
  ['the kind is asked even when it can be read from the opening', I, '  if (k.scale !== undefined || k.place !== undefined || k.dataset !== undefined || k.years !== undefined || k.picture !== undefined || k.state !== undefined || k.dot_value !== undefined || k.level !== undefined) return "data_film";', ''],
  ['the globe is accepted as a picture', I, '  if (k.picture === "globe") {', '  if (false) {'],
  ['the globe is offered for a county film', I, 'county: ["county_map", "prism_map", "line", "bars"],', 'county: ["county_map", "prism_map", "line", "bars", "globe"],'],
  ['a city or world picture is accepted', I, '  if (k.scale !== "county" && k.scale !== "state") {', '  if (false) {'],
  ['a picture that does not fit the scale is accepted', I, '  if (!allowed.includes(k.picture)) {', '  if (false) {'],
  ['the final step tells the AI to ask again', I, 'Do NOT ask the person anything else they already told you. Call get_story_schema', 'Ask the person to confirm each detail again. Call get_story_schema'],
  ['a department that is not built is started', I, 'say: "That part of Ryagram is coming soon. It is not available yet, and nothing can be started in it today."', 'say: "That part of Ryagram is ready."'],
  ['the compilation is not pointed at the desktop app', I, 'A compilation is made on your own computer, from your own videos, by the Ryagram desktop app, on a Windows PC or a Mac. Do you have the app, on Windows or on a Mac?', 'A compilation is made on your own computer, from your own videos, by Ryagram. Do you have it?'],
  ['free text from the AI is echoed back', C + 'tools.ts', 'chosen: step.chosen ?? null, clip: step.clip ?? null', 'chosen: step.chosen ?? null, echo: (a as { place?: string }).place, clip: step.clip ?? null'],
  ['the tool is not read-only', C + 'tools.ts', 'title: "What to ask the person next", scope: "read", readOnly: true,', 'title: "What to ask the person next", scope: "read", readOnly: false,'],
  ['the instructions lose the never-ask-again rule', C + 'mcp.ts', 'never ask for something they already told you, even in their first message: pass what they said to suggest_next_step and put only the one question it returns. ', ''],
  ['the instructions lose the coming-soon rule', C + 'mcp.ts', 'Offer only what Ryagram draws today and say plainly what is coming soon (the 3D interactive globe is). ', ''],
  ['the offline machine is not recognised', C + 'tools.ts', 'const offline = !local && state === "queued" && rendering === "delayed";', 'const offline = false;', JOBS],
  ['a sleeping computer of the person is not told to stop checking', C + 'tools.ts', '  if (local && state === "queued") return', '  if (false) return', JOBS],
  ['a finished job is given waiting advice', C + 'tools.ts', '  if (!IN_PROGRESS.has(state)) return null;', '', JOBS],
  ['job_status leaves the advice out', C + 'tools.ts', '    if (adv) text += adv.text;', '', JOBS],
  ['the answer to the start leaves the advice out', C + 'tools.ts', '`${label} queued (job ${job.id}). It is free.` + w.text +', '`${label} queued (job ${job.id}). It is free.` +', JOBS],
  ['the film link leaves the advice out for a house job', C + 'tools.ts', '      if (jb && jb.run_on !== "owner_local" && IN_PROGRESS.has(jb.state)) {', '      if (false) {', JOBS],
  ['no time is given for the next check', C + 'tools.ts', 'data: { rendering, do_not_poll: false, poll_after_s: 60 } };', 'data: { rendering, do_not_poll: false, poll_after_s: null } };', JOBS],
  ['the offline words lose what is wrong', C + 'tools.ts', 'The Ryagram render machine is not responding right now (it may be offline or very busy).', 'The Ryagram render machine is fine.', JOBS],
  ['the stop-checking plea is dropped', C + 'tools.ts', 'const STOP_CHECKING = " Do not keep checking: every check uses the person' + "'" + 's own AI allowance.', 'const STOP_CHECKING = " Checking is free.', JOBS],
  ['the database call names another function', 'supabase/functions/connect/db.ts', '"connect_rendering_state"', '"connect_rendering_states"', ['connect-oauth.test.mjs'], 'every SQL function the server names'],
];

// How many copies of each fault's "from" text its target file has today (11-20 audit, CC1 MEDIUM 2). The planted fault replaces the FIRST copy, so a later copy could move it to another tool; a fault whose count is not what is written here (default 1) is refused as BROKEN, in words, and must be looked at.
const COPIES = {};
const wantCopies = (name, i) => { const w = COPIES[name]; return Array.isArray(w) ? w[i] : (w ?? 1); };
const copiesProblem = (src, from, name, i) => { const have = src.split(from).length - 1, want = wantCopies(name, i); return have === want ? null : (have ? `BROKEN MUTANT (${have} copies of the text, expected ${want}): ${name}` : `BROKEN MUTANT (text not found): ${name}`); };
function run(cwd, suites, pattern) {
  return noHang(spawnSync(process.execPath, ['--test', '--test-timeout=120000', ...(pattern ? ['--test-name-pattern', pattern] : []), ...suites.map((s) => path.join('tests', s))], { encoding: 'utf8', cwd, timeout: 300000, killSignal: 'SIGKILL' }));
}
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(path.join(scratch, 'supabase'), { recursive: true });
  fs.cpSync(path.join(root, 'supabase/functions'), path.join(scratch, 'supabase/functions'), { recursive: true });
  fs.cpSync(path.join(root, 'supabase/migrations'), path.join(scratch, 'supabase/migrations'), { recursive: true });
  fs.cpSync(path.join(root, 'tests'), path.join(scratch, 'tests'), { recursive: true });
  fs.cpSync(path.join(root, 'assets'), path.join(scratch, 'assets'), { recursive: true });
  if (fs.existsSync(path.join(root, 'package.json'))) fs.copyFileSync(path.join(root, 'package.json'), path.join(scratch, 'package.json'));
}
fresh();
const base = [run(scratch, TOOLS), run(scratch, JOBS)].find((r) => r.status !== 0);
if (base) { console.log('BASELINE FAILS (nothing proved):\n' + base.stdout.slice(-800)); fs.rmSync(scratch, { recursive: true, force: true }); process.exit(2); }
console.log('baseline passes');
let missed = 0;
for (const [name, file, from, to, suites, pattern] of mutants) {
  fresh();
  const target = path.join(scratch, file);
  const src = fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n');
  const problem = copiesProblem(src, from, name, 0);
  if (problem) { console.log(problem); missed++; continue; }
  fs.writeFileSync(target, src.replace(from, () => to));
  const caught = run(scratch, Array.isArray(suites) ? suites : TOOLS, pattern).status !== 0;
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}`);
  if (!caught) missed++;
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) not caught` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
