// Must-fail proof for tests/connect-help.test.mjs (CONNECT 2026-12-05, the get_help tool): each mutant breaks ONE thing in a scratch copy of the connector and the suite must then FAIL.
// A baseline run on the unbroken copy must PASS first. Run ALONE:  node tests/connect_help_mutants.mjs   (exit 0 only when every mutant is caught; 2 = the baseline failed, nothing was proved).
// It deletes nothing: the scratch copy (.mut-help, untracked) is copied once, each fault is written over one file, and the original text is written back before the next.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-help');
const C = 'supabase/functions/connect-core/';
const SUITE = 'connect-help.test.mjs';
const H = C + 'help_tools.ts', S = C + 'help_source.ts', T = C + 'tools.ts', M = C + 'mcp.ts', L = 'supabase/directory/tools.json';
const mutants = [
  // the person's pasted message
  ['the unknown-message answer echoes the pasted message', H, 'Nothing in Ryagram\'s help matches that. Do not guess a step.', 'Nothing in Ryagram\'s help matches "${String(a.message)}". Do not guess a step.'],
  ['the message is written to the call log', H, 'async run(a) {', 'async run(a, ctx) { if (typeof a.message === "string") await ctx.policy.log(ctx.principal, { tool: "get_help", credits: 0, result: "ok", code: a.message, failedChecks: 0 });'],
  ['the answer carries the message back in its data', H, 'source_version: HELP_SOURCE.version });\n      }\n      const stuck', 'source_version: HELP_SOURCE.version, you_said: a.message });\n      }\n      const stuck'],
  ['the tool reads the person\'s projects', H, 'async run(a) {', 'async run(a, ctx) { void ctx.data.listProjects;'],
  // no invented steps, the one source
  ['an unknown message gets an invented step', H, '${render(stuck, 1)}\\n\\n${GUIDE_ONLY}', '${render(stuck, 1)}\\n   9. Try turning off your antivirus.\\n\\n${GUIDE_ONLY}'],
  ['every message matches something', H, 'let best = 0;', 'let best = 1;'],
  ['the copy of the source has drifted by one character', S, 'You never type your password into the app.', 'You never type your password into the app!'],
  ['the tool is not registered', T, 'TOOLS.push(...makeHelpTools());', ''],
  ['more than three entries come back', H, 'const MAX_ENTRIES = 3;', 'const MAX_ENTRIES = 30;'],
  ['the Help address is left out', H, 'const page = `The Help page: ${HELP_SOURCE.help_url}`;', 'const page = "";'],
  // matching
  ['the platform filter is ignored', H, 'const forPlatform = (e: HelpEntry, platform?: string) => !platform || e.platform === "both" || e.platform === platform;', 'const forPlatform = (e: HelpEntry, platform?: string) => true;'],
  ['a wrong topic guess hides a message the help knows', H, 'if (!scored.length && args.topic) scored = rank(all);', ''],
  ['the topic fallback ignores the platform', H, 'if (!scored.length && args.topic) scored = rank(all);', 'if (!scored.length && args.topic) scored = rank(HELP_SOURCE.entries.filter((e) => e.id !== STILL_STUCK_ID));'],
  ['matching is case-sensitive', H, 's.toLowerCase().replace(', 's.replace('],
  // guide only, stops
  ['the answers stop saying the steps are for the person', H, 'const GUIDE_ONLY = "These steps are for the person to do themselves on their own computer, one at a time. Read them out in your own words and let them tell you what they see; do not run anything for them.";', 'const GUIDE_ONLY = "Follow these steps.";'],
  ['the description no longer says guide only', H, 'THIS IS A GUIDE ONLY: read the steps', 'Read the steps'],
  ['the description drops "never run a command for them"', H, 'Never run a command for them, ', ''],
  ['a stop entry is no longer marked as a stop', H, 'if (e.stop) lines.push("   This is a safety stop.', 'if (false) lines.push("   This is a safety stop.'],
  ['the help picture capture notes are handed on', H, 'stop: e.stop, see: e.see, steps: e.steps });', 'stop: e.stop, see: e.see, steps: e.steps, image: e.image });'],
  ['the internal build notes are handed on', H, 'stop: e.stop, see: e.see, steps: e.steps });', 'stop: e.stop, see: e.see, steps: e.steps, last_checked: e.last_checked });'],
  // permissions and honesty hints
  ['get_help needs write permission', H, 'scope: "read", readOnly: true, idempotent: true,', 'scope: "write", readOnly: true, idempotent: true,'],
  ['get_help is not marked read-only', H, 'scope: "read", readOnly: true, idempotent: true,', 'scope: "read", readOnly: false, idempotent: true,'],
  ['the message may be any length', H, 'maxLength: HELP_MESSAGE_MAX, ', ''],
  // the listing and the instructions
  ['the listing says get_help is not read-only', L, '"title": "Help with setting up Ryagram",\n      "readOnlyHint": true,', '"title": "Help with setting up Ryagram",\n      "readOnlyHint": false,'],
  ['the AI instructions no longer name get_help', M, 'call get_help with what they see', 'call help with what they see'],
];

const run = () => spawnSync(process.execPath, ['--test', '--test-timeout=120000', path.join('tests', SUITE)], { encoding: 'utf8', cwd: scratch, timeout: 300000, killSignal: 'SIGKILL' });
const hung = (r) => { if (r.error || /test timed out after/.test(String(r.stdout) + String(r.stderr))) throw new Error('HUNG: the suite did not end in 5 minutes'); return r; };

fs.mkdirSync(path.join(scratch, 'supabase'), { recursive: true });
fs.mkdirSync(path.join(scratch, 'tests'), { recursive: true });
fs.mkdirSync(path.join(scratch, 'tools'), { recursive: true });
fs.cpSync(path.join(root, 'supabase/functions'), path.join(scratch, 'supabase/functions'), { recursive: true });
fs.cpSync(path.join(root, 'supabase/directory'), path.join(scratch, 'supabase/directory'), { recursive: true });
fs.cpSync(path.join(root, 'help-source'), path.join(scratch, 'help-source'), { recursive: true });
fs.copyFileSync(path.join(root, 'tools/sync-help-source.mjs'), path.join(scratch, 'tools/sync-help-source.mjs'));
fs.copyFileSync(path.join(root, 'tests', SUITE), path.join(scratch, 'tests', SUITE));
if (fs.existsSync(path.join(root, 'package.json'))) fs.copyFileSync(path.join(root, 'package.json'), path.join(scratch, 'package.json'));

const base = hung(run());
if (base.status !== 0) { console.log('BASELINE FAILS (nothing proved):\n' + String(base.stdout).slice(-1200)); process.exit(2); }
console.log('baseline passes');
let missed = 0;
for (const [name, file, from, to] of mutants) {
  const target = path.join(scratch, file);
  const original = fs.readFileSync(path.join(root, file), 'utf8');              // always the real file's text, so a faulted copy can never carry over
  const src = original.replace(/\r\n/g, '\n');
  const copies = src.split(from).length - 1;
  if (copies !== 1) { console.log(`BROKEN MUTANT (${copies} copies of the text, expected 1): ${name}`); missed++; fs.writeFileSync(target, original); continue; }
  fs.writeFileSync(target, src.replace(from, () => to));
  const caught = hung(run()).status !== 0;
  fs.writeFileSync(target, original);                                           // put it back before the next one
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}`);
  if (!caught) missed++;
}
const after = hung(run());
if (after.status !== 0) { console.log('RESTORE CHECK FAILS: the scratch copy no longer passes after the last fault was put back'); process.exit(2); }
console.log(missed ? `${missed} of ${mutants.length} not caught` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
