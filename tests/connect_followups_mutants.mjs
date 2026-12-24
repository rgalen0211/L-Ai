// Must-fail proof for CC1's two follow-ups (CONNECT 12-23): a stopped sheet is reported and left alone, and the permits map is from 2002 with the insets off. Each fault breaks ONE rule and
// tests/connect-followups-1223.test.mjs MUST fail. Faults are planted in a scratch copy (.mut-followups/), never in the real files.
// Run:  node tests/connect_followups_mutants.mjs
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-followups');
const D = 'supabase/functions/connect-core/';
const INTAKE = D + 'intake.ts', TOOLS = D + 'tools.ts', FIELDS = D + 'view_fields.ts', SHARED = 'supabase/functions/_shared/templates.ts';

// a run that was killed for hanging proves nothing: the whole runner stops
const noHang = (r) => { if (r.error || r.signal) { console.log(`A RUN DID NOT FINISH (nothing proved): ${r.error?.message ?? r.signal}`); process.exit(2); } return r; };

const MUTANTS = [
  ['a stopped sheet is reported with nothing about waiting', TOOLS, 'if (j.state === "editorial_action_required") text +=', 'if (false) text +='],
  ['the words tell the AI to change the story itself', TOOLS, 'and change the story or make another sheet only when they ask.', 'then change the story with set_story and make a new contact sheet.'],
  ['the state label asks for a story change', TOOLS, 'editorial_action_required: "stopped by one of Ryagram\'s checks",', 'editorial_action_required: "stopped because a correctness check needs a change to the story",'],
  ['the preview refusal does not wait for the person', TOOLS, 'job_status on that sheet says why. ${WAIT_FOR_PERSON}`', 'job_status on that sheet says why.`'],
  ['a missing reason is passed over', TOOLS, '"Ryagram did not say which check it was. "', '""'],
  ['the listed clips keep their insets', FIELDS, 'if (insetsOffFor(id)) {', 'if (false) {'],
  ['county permits drop off the insets-off list', SHARED, '["bps_county_permits", "easterlin', '["easterlin'],
  ['county business sets drop off the insets-off list', SHARED, 'datasetId.startsWith("cbp_") || ', ''],
  ['the Easterlin income index drops off', SHARED, '"easterlin_state_income_index", ', ''],
  ['the redistricting set drops off', SHARED, '"redistricting_2026", ', ''],
  ['the zero-branch counties drop off', SHARED, '"fdic_zero_branch_counties", ', ''],
  ['the 1990s county population drops off', SHARED, ', "county_population_1990s"]', ']'],
  ['the map view says nothing about its years', FIELDS, 'if (own) c.story_note', 'if (false) c.story_note'],
  ['the dataset record says nothing about its years', FIELDS, '(mapDefaultsWords(id) ? ` For this data:', '(false ? ` For this data:'],
  ['the catalog says nothing about the years', TOOLS, '${mapDefaultsWords(id) ? `. ${mapDefaultsWords(id)}` : ""}', ''],
  ['a saved story outside the defaults is not mentioned', TOOLS, '${fieldsNote}${storyNotes(a.story)}', '${fieldsNote}'],
  ['the note is given for a line chart too', TOOLS, 'if (c.view !== "map") continue;', ''],
  ['years before 2002 still build a map at the last step', INTAKE, 'if (told?.when.outside === "map") return mapYears(told.when);', ''],
  ['years before 2002 still build a map at the picture step', INTAKE, 'if (when.outside === "map") return mapYears(when);', ''],
  ['years before 2002 are not noticed', INTAKE, 'if (w.floor !== null && to < w.floor) {', 'if (false) {'],
  ['an order to fix the story is added to the job report', TOOLS, '"Ryagram did not say which check it was. "}${WAIT_FOR_PERSON}`;', '"Ryagram did not say which check it was. "}${WAIT_FOR_PERSON} Adjust the story and try again.`;'],
  ['an order to fix the story is added to the preview refusal', TOOLS, 'job_status on that sheet says why. ${WAIT_FOR_PERSON}`', 'job_status on that sheet says why. Edit the story and run it again. ${WAIT_FOR_PERSON}`'],
  ['an order to fix the story is added to the third-failure refusal', TOOLS, 'A changed story starts fresh, and the Ryagram app shows the same project.`', 'Correct the story and save it again.`'],
  ['the reason for the stop loses its fence', TOOLS, '${untrusted("job-error", j.error_detail.slice(0, 1500))}', '${j.error_detail.slice(0, 1500)}'],
  ['stopped sheets drop out of the three-failure limit', TOOLS, 'const FAILED_JOB = new Set(["failed", "editorial_action_required"]);', 'const FAILED_JOB = new Set(["failed"]);'],
  ['a map ending in 2002 is refused as outside', INTAKE, 'if (w.floor !== null && to < w.floor) {', 'if (w.floor !== null && to <= w.floor) {'],
  ['the insets note fires for every dataset', TOOLS, 'c.settings?.state_insets === true && insetsOffFor(c.dataset)', 'c.settings?.state_insets === true'],
  ['the record no longer says to leave the insets off', FIELDS, ' Leave state_insets off for it.', ''],
  ['the insets note is for permits only', TOOLS, 'insetsOffFor(c.dataset)) notes.add', 'c.dataset === "bps_county_permits") notes.add'],
  ['the handed-out sentence still promises the insets', FIELDS, 'c.why = "The lower 48 states, without the Alaska and Hawaii insets.";', ''],
  ['taking the insets off takes the one state too', FIELDS, '(Object.keys(rest).length ? { ...bare, settings: rest } : bare)', 'bare'],
  ['naming a state skips the before-2002 guard at the picture step', INTAKE, 'if (when.outside === "map") return mapYears(when);', 'if (when.outside === "map" && k.place === undefined && k.state === undefined) return mapYears(when);'],
  ['naming a state skips the before-2002 guard at the last step', INTAKE, 'if (told?.when.outside === "map") return mapYears(told.when);', 'if (told?.when.outside === "map" && k.place === undefined && k.state === undefined) return mapYears(told.when);'],
  ['the line chart offered names years the data does not have', INTAKE, 'wanted = spanWords(lo, hi);', 'wanted = spanWords(first, last);'],
];

const run = (cwd) => noHang(spawnSync(process.execPath, ['--test', '--test-timeout=60000', path.join('tests', 'connect-followups-1223.test.mjs')], { encoding: 'utf8', cwd, timeout: 200000, killSignal: 'SIGKILL' }));
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const d of ['supabase/functions', 'tests']) fs.cpSync(path.join(root, d), path.join(scratch, d), { recursive: true });
  if (fs.existsSync(path.join(root, 'package.json'))) fs.copyFileSync(path.join(root, 'package.json'), path.join(scratch, 'package.json'));
}

fresh();
if (run(scratch).status !== 0) { console.log('BASELINE FAILS (nothing proved)'); process.exit(2); }
console.log('baseline passes');
let missed = 0, total = 0;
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
