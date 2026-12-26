// Must-fail proof for the stopped-film rules (CONNECT 12-24, Ryan): a sheet or preview a check stopped is explained with what the person can choose, and the story is not changed to get
// around it unless they chose. Each fault breaks ONE rule and tests/connect-stop-choices-1224.test.mjs MUST fail. Faults go into a scratch copy (.mut-stop/), never the real files.
// Run:  node tests/connect_stop_choices_mutants.mjs
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-stop');
const D = 'supabase/functions/connect-core/';
const STOPPED = D + 'stopped.ts', WORDS = 'supabase/functions/connect-core/check_sentences.ts', TOOLS = D + 'tools.ts', FAKE = D + 'fake.ts';

// a run that was killed for hanging proves nothing: the whole runner stops
const noHang = (r) => { if (r.error || r.signal) { console.log(`A RUN DID NOT FINISH (nothing proved): ${r.error?.message ?? r.signal}`); process.exit(2); } return r; };

const MUTANTS = [
  ['a changed story is saved after a stop without the person', TOOLS, 'if (changedAfterStop && !(', 'if (false && !('],
  ['a blank choice counts as the person\'s', TOOLS, 'a.person_chose.trim().length >= 2', 'a.person_chose.length >= 0'],
  ['the same story sent again is refused', TOOLS, 'canonical(a.story) !== canonical(pv.view.version.story_spec)', 'true'],
  ['the change after a stop is made quietly', TOOLS, '${changes.length ? ` A check had stopped', '${false ? ` A check had stopped'],
  ['the refused save does not wait for the person', TOOLS, '${WAIT_FOR_PERSON} When they have chosen', 'When they have chosen'],
  ['the same stopped story is queued again on its own', TOOLS, 'if (stop && !tryAgain) {', 'if (false) {'],
  ['try_again is ignored for a sheet', TOOLS, '"The contact sheet", a.try_again === true);', '"The contact sheet");'],
  ['try_again is ignored for a preview', TOOLS, '"The preview", a.try_again === true);', '"The preview");'],
  ['the refused sheet gives no choices', TOOLS, 'running it unchanged is likely to stop again. ${x.words}', 'running it unchanged is likely to stop again.'],
  ['the preview refusal sends the AI to fix the story', TOOLS, 'job_status on that sheet says why. ${WAIT_FOR_PERSON}`', 'change the story with set_story, make a new contact sheet, and then the preview.`'],
  ['job_status says nothing about a stop', TOOLS, 'if (j.state === STOPPED) {', 'if (false) {'],
  ['job_status explains from a story that has since changed', TOOLS, 'explainStop(j.error_detail, same ? v!.version.story_spec : null)', 'explainStop(j.error_detail, v!.version.story_spec)'],
  ['job_status calls a changed story unchanged', TOOLS, 'const same = !!v && v.version.story_sha256 === j.story_sha256;', 'const same = !!v;'],
  ['job_status carries no choices', TOOLS, '...stopped,', ''],
  ['the state label asks for a story change', TOOLS, 'editorial_action_required: "stopped by Ryagram\'s checks",', 'editorial_action_required: "stopped because a correctness check needs a change to the story",'],
  ['the stopped job keeps moving', FAKE, ' || j.state === "editorial_action_required") return;', ') return;'],
  ['checks that did not run are blamed on the story', STOPPED, 'if (DID_NOT_RUN.test(String(detail ?? ""))) {', 'if (false) {'],
  ['checks that did not run guard the story', STOPPED, '&& !DID_NOT_RUN.test(j.error_detail ?? "")', ''],
  ['a passed sheet still guards the story', STOPPED, 'j.state === "complete" || (j.state === STOPPED', 'j.state === "never" || (j.state === STOPPED'],
  ['a stopped preview does not guard', STOPPED, ' || j.job_type === "preview")', ')'],
  ['another story\'s stop guards this one', STOPPED, ' && j.story_sha256 === sha\n', '\n'],
  ['the underscored spelling is not read', STOPPED, '.toLowerCase().replace(/_/g, " ");', '.toLowerCase();'],
  ['the years that can\'t be told apart are not said', STOPPED, '(early && s === legend ? ', '(false ? '],
  ['starting at the template year is not offered', STOPPED, 'if (early) choices.push(', 'if (false) choices.push('],
  ['a line chart is not offered', STOPPED, 'if (map) choices.push(', 'if (false) choices.push('],
  ['a line chart is offered for a line chart', STOPPED, 'if (map) choices.push(', 'choices.push('],
  ['leaving the insets off is not offered', STOPPED, 'choices.push("leave off the Alaska and Hawaii insets");', ';'],
  ['dropping the dots is offered for any check', STOPPED, ' && known.some((id) => DOT_CHECKS.has(id))', ''],
  ['leaving it alone is not offered', STOPPED, 'choices.push("leave it as it is for now");', ''],
  ['the detail\'s own words are repeated', STOPPED, 'if (said.length && unnamed) said.push(', 'if (said.length && unnamed) said.push(String(detail), '],
  ['reordered keys count as a change', STOPPED, 'Object.keys(v as object).sort()', 'Object.keys(v as object)'],
  ['the change is not named', STOPPED, 'if (of(a[i]) !== of(b[i])) out.push(', 'if (false) out.push('],
  // CC2's two findings (12-24)
  ['the worker\'s new sentences are not read', STOPPED, '...sentences.map((s) => ({ name: s.toLowerCase(), id, sentence: s })), ', ''],
  ['one new sentence is wrong', WORDS, '"two entries in the map\'s key look the same colour"', '"two entries in the key look the same colour"'],
  ['the Alaska overlap line is not read', WORDS, ', "Alaska\'s inset box overlaps the key or other words on the picture"', ''],
  ['an older worker\'s check ids are not read', STOPPED, ', { name: spaced(id), id, sentence: sentences[0] }', ''],
  ['a second check with no words is not noticed', STOPPED, '.replace(/[;,\\s]/g, "") !== ""', '.length < 0'],
  ['semicolons count as another check', STOPPED, '.replace(/[;,\\s]/g, "")', '.replace(/[,\\s]/g, "")'],
  ['the count of unnamed checks is dropped', STOPPED, 'more = Number(n); ', ''],
  ['two more reads as one', STOPPED, 'unnamed === 1 ? ', 'unnamed >= 1 ? '],
  ['a line naming nothing is not said to', STOPPED, 'silent ? "Ryagram did not say which check it was" : ', ''],
  ['the pointer is given for a line that names nothing', STOPPED, 'in_job: !known.length && !silent,', 'in_job: !known.length,'],
  ['the pointer is never given', TOOLS, 'job_status on that job shows what Ryagram said about it." : ""} ${WAIT_FOR_PERSON} If they', '" : ""} ${WAIT_FOR_PERSON} If they'],
  ['the setting the web refuses is offered a rerun', STOPPED, 'if (OVERRIDE.test(String(detail ?? ""))) {', 'if (false) {'],
  ['machine faults suggest a changed story', TOOLS, 'if (failures.every((j) => machineFault(j.error_detail))) {', 'if (false) {'],
  ['one machine fault excuses a story that fails', TOOLS, 'failures.every((j) => machineFault', 'failures.some((j) => machineFault'],
  ['a refused setting counts as a machine fault', STOPPED, '/did not run/i.test(', '/did not run|local-only override/i.test('],
  ['the permits years are said over every check', STOPPED, '(early && s === legend ? ', '(early ? '],
  ['a rerun under way lifts the stop', STOPPED, '&& (j.state === "complete" || (j.state === STOPPED && !DID_NOT_RUN.test(j.error_detail ?? ""))));', '&& !["failed", "cancelled"].includes(j.state));'],
  ['a failed rerun lifts the stop', STOPPED, 'j.state === "complete" || (j.state === STOPPED', 'j.state === "complete" || j.state === "failed" || (j.state === STOPPED'],
  ['only the newest job is looked at', STOPPED, '\n    && (j.state === "complete" || (j.state === STOPPED && !DID_NOT_RUN.test(j.error_detail ?? ""))));', ');'],
  ['job_status waits twice', TOOLS, 'if (j.state === "complete") text += " Use get_film_link to open the results.";', 'if (j.state === "editorial_action_required") text += `\\nNothing in the story was changed and nothing new was started. ${WAIT_FOR_PERSON}`;\n    if (j.state === "complete") text += " Use get_film_link to open the results.";'],
];

function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const d of ['supabase', 'tests', 'assets']) fs.cpSync(path.join(root, d), path.join(scratch, d), { recursive: true });
  fs.copyFileSync(path.join(root, 'package.json'), path.join(scratch, 'package.json'));
}
const run = (cwd) => noHang(spawnSync(process.execPath, ['--test', 'tests/connect-stop-choices-1224.test.mjs'], { cwd, encoding: 'utf8', timeout: 180000, env: { ...process.env, RYAGRAM_ENGINE_VIEWS: '' } }));

let missed = 0, total = 0;
fresh();
if (run(scratch).status !== 0) { console.log('BASELINE FAILED: nothing is proved'); process.exit(2); }
for (const [name, file, from, to] of MUTANTS) {
  total++;
  fresh();
  const p = path.join(scratch, file);
  const text = fs.readFileSync(p, 'utf8').replace(/\r\n/g, '\n');
  if (text.split(from).length !== 2) { console.log(`BROKEN MUTANT (text found ${text.split(from).length - 1} times, need 1): ${name}`); missed++; continue; }
  fs.writeFileSync(p, text.replace(from, () => to));
  if (run(scratch).status === 0) { console.log(`NOT CAUGHT: ${name}`); missed++; } else console.log(`caught  ${name}`);
}
fs.rmSync(scratch, { recursive: true, force: true });

console.log(missed ? `${missed} mutant(s) not caught or broken` : `all ${total} mutants caught`);
process.exit(missed ? 1 : 0);
