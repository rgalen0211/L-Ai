// Must-fail proof for tests/connect-view-fields.test.mjs and tests/connect-view-fields-tools.test.mjs (CONNECT 12-14): each mutant breaks ONE thing in a scratch copy of the connector code (ENGINE's view fields:
// their checks, the engine's answers, the story check, the intake, the tools) and the suites must then FAIL. A baseline run on the unbroken copy must PASS first, and every text must occur exactly once (all of them
// are checked before the first run). A nonzero exit that is not a test failure is "ran badly", not "caught". The original files are never touched: every mutant is planted in the scratch copy only.
// Run: node tests/connect_view_fields_mutants.mjs   (exit 0 only when every mutant is caught). One runner at a time per tree; TEMP on D:.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-view-fields-${process.pid}`);
const C = 'supabase/functions/connect-core/';
const V = C + 'view_fields.ts', S = C + 'story_check.ts', I = C + 'intake.ts', T = C + 'tools.ts';
const SUITES = ['tests/connect-view-fields.test.mjs', 'tests/connect-view-fields-tools.test.mjs'];
const mutants = [
  ['RULE: a fraction is a dot number', V, '|| raw !== Math.trunc(raw)) {', ') {'],
  ['RULE: zero is a dot number', V, 'if (raw <= 0) return', 'if (raw < 0) return'],
  ['RULE: a dot number may be twice the engine\'s limit', V, 'if (raw > DOT_VALUE_MAX) return', 'if (raw > DOT_VALUE_MAX * 2) return'],
  ['RULE: infinity is a dot number', V, '|| !Number.isFinite(raw)', ''],
  ['RULE: a level must be written in lower case', V, 'includes(raw.trim().toLowerCase())) return { ok: false, why: `The place level', 'includes(raw)) return { ok: false, why: `The place level'],
  ['RULE: an extent may carry other keys', V, 'if (stray.length) return', 'if (false) return'],
  ['RULE: any word is a state', V, '!STATE_NAMES.has(code.trim().toUpperCase())', 'false'],
  ['RULE: a level whose figures are another data set\'s is drawn from this one', V, 'if (lv.dataset !== id) return no(', 'if (false) return no('],
  ['RULE: a rate or an index draws dots', V, 'if (!f.dots.ok) return {', 'if (false) return {'],
  ['WORDS: the dot sentence names the counted thing in its own capitals', V, '${f.dots.counted.toLowerCase()}.`', '${f.dots.counted}.`'],
  ['RULE: Texas-only data shows any state', V, 'if (sv.only_state && (state === null', 'if (false && (state === null'],
  ['RULE: one state with no state named is drawn', V, 'if (state === null || state === undefined || state === "") return no(sv.none_why);', 'if (false) return no(sv.none_why);'],
  ['RULE: the story clip keeps state_insets (the story file refuses it)', V, 'if ("state_insets" in settings) { delete settings.state_insets;', 'if (false) { delete settings.state_insets;'],
  ['RULE: the globe is a view a story may ask for', V, 'if (a.clip.view === "globe") return { clip: null, note: GLOBE_NOT_IN_STORY };', 'if (false) return { clip: null, note: GLOBE_NOT_IN_STORY };'],
  ['RULE: the drawing machine takes the new fields already', V, 'export const VIEW_FIELDS_ON_WORKER = false;', 'export const VIEW_FIELDS_ON_WORKER = true;'],
  ['RULE: one state is accepted on a chart', V, 'else if (!isMap) out.push({ field: "extent"', 'else if (false) out.push({ field: "extent"'],
  ['RULE: dots are accepted on a chart', V, 'else if (!isMap) out.push({ field: "dot_value"', 'else if (false) out.push({ field: "dot_value"'],
  ['RULE: a place level is accepted on a chart', V, 'else if (!isMap) out.push({ field: "level"', 'else if (false) out.push({ field: "level"'],
  ['RULE: dots are not checked against the data', V, 'else if (f) {\n      const a = dotSupport(dataset, d.value);', 'else if (false) {\n      const a = dotSupport(dataset, d.value);'],
  ['RULE: a level is not checked against the data', V, 'else if (f) {\n      const lv = levelSupport(dataset, l.value);', 'else if (false) {\n      const lv = levelSupport(dataset, l.value);'],
  ['RULE: one state is not checked against the data', V, 'else if (f) {\n      const lvl = typeof settings.level', 'else if (false) {\n      const lvl = typeof settings.level'],
  ['RULE: the data is never asked', V, 'const f = own ? null : datasetFields(dataset);', 'const f = null;'],
  ['RULE: the story schema sees the new fields (structured check)', S, 'const seen0 = peelViewFields(story);', 'const seen0 = story;'],
  ['RULE: the story schema sees the new fields (plain check)', S, 'schemaCheck(peelViewFields(story))', 'schemaCheck(story)'],
  ['RULE: peeling takes every setting', S, 'for (const k of keys) delete rest[k];', 'for (const k of Object.keys(rest)) delete rest[k];'],
  ['RULE: peeling changes the person\'s story', S, 'const rest: Record<string, unknown> = { ...settings };', 'const rest = settings as Record<string, unknown>;'],
  ['RULE: the engine\'s rules for the three fields are not applied', S, 'for (const p of clipFieldProblems(dataset, c.view, c.settings, own.has(dataset)))', 'for (const p of [] as { field: string; why: string }[])'],
  ['CODE: a refused field is a plain rule', S, 'return mk(`${clip}/settings/${vf[1]}`, "view_field",', 'return mk(`${clip}/settings/${vf[1]}`, "rule",'],
  ['RULE: what the person asked for is not checked before the picture', I, 'if (early) {', 'if (false) {'],
  ['RULE: what the person asked for is not checked against the chosen picture', I, 'if (late) {', 'if (false) {'],
  ['RULE: one state is put in the clip whatever the engine says', I, 'else if (k.state !== undefined && code) settings.extent', 'else if (code) settings.extent'],
  ['RULE: a dot number is guessed', I, 'if (k.dot_value !== undefined) settings.dot_value = k.dot_value;', 'settings.dot_value = k.dot_value ?? 1000;'],
  ['RULE: a place level is guessed', I, 'if (k.level !== undefined) settings.level = k.level;', 'settings.level = k.level ?? "county";'],
  ['RULE: the engine\'s no does not change the recommendation', I, 'usable = (usable ?? (["line", "state_map", "us_map"] as ViewId[])).filter((v) => engineOk.has(v) || v === "line");', 'usable = usable;'],
  ['WORDS: the engine\'s reason is not passed on', I, '...(refused && r.view !== r.wanted ? { engineSays: refused.why } : {}) };', '...({}) };'],
  ['RULE: the state the person asked for does not change the map', I, 'if (asked && asked.ok && (known.scale === "county" || known.scale === "state")) return', 'if (false) return'],
  ['WORDS: the drawing machine is not mentioned', I, 'if (usesFields && !VIEW_FIELDS_ON_WORKER) out.push(NOT_ON_WORKER_YET);', 'if (false) out.push(NOT_ON_WORKER_YET);'],
  ['RULE: dots are offered for data that does not count', I, 'if (d.ok) out.push(', 'if (true) out.push('],
  ['RULE: a line chart is a map picture', I, 'prism_map: "map", line: "line"', 'prism_map: "map", line: "map"'],
  ['WORDS: the saved story does not say about the drawing machine', T, 'const fieldsNote = usesViewFields(a.story) && !VIEW_FIELDS_ON_WORKER ?', 'const fieldsNote = false ?'],
  ['WORDS: one state is not named in the saved story\'s answer', T, 'if (oneState) label = `the ${oneState} map`;', 'if (false) label = `the ${oneState} map`;'],
  ['WORDS: dataset_info carries no engine answers', T, 'problems, view_fields: fieldsSummary(id) });', 'problems });'],
  ['RULE: suggest_next_step does not ask the engine about the dataset', T, 'const step = nextStep(rest, views, typeof datasetId === "string" ? datasetId : undefined);', 'const step = nextStep(rest, views);'],
  ['WORDS: suggest_next_step hands over no view fields', T, 'view_fields: typeof datasetId === "string" ? viewFieldsFor(rest, datasetId) : null });', 'view_fields: null });'],
  ['WORDS: the rule about the globe is not told', T, ' The globe view is not in the story file yet.', ''],
  ['WORDS: dataset_info leaves out the place level', T, 'L.push(`Place level: ${vf.levels.why}`);', ''],
];

const copy = (rel) => { fs.mkdirSync(path.dirname(path.join(scratch, rel)), { recursive: true }); fs.cpSync(path.join(root, rel), path.join(scratch, rel), { recursive: true }); };
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const rel of ['supabase/functions', 'tests/data', 'tools/gen-connect-view-fields.py', 'node_modules', 'package.json', ...SUITES]) if (fs.existsSync(path.join(root, rel))) copy(rel);
}
function run() {
  const r = spawnSync(process.execPath, ['--test', '--test-timeout=120000', ...SUITES], { cwd: scratch, encoding: 'utf8', timeout: 300000, killSignal: 'SIGKILL' });
  const out = String(r.stdout) + String(r.stderr);
  return { pass: r.status === 0, ranBadly: !!r.error || !new RegExp(String.fromCharCode(0x2139) + ' tests [0-9]+').test(out), out };
}

// every text must occur exactly once, checked before anything runs
let bad = 0;
for (const [name, rel, from] of mutants) {
  const n = fs.readFileSync(path.join(root, rel), 'utf8').replace(/\r\n/g, '\n').split(from).length - 1;
  if (n !== 1) { bad++; console.log(`BAD MUTANT (text occurs ${n} times): ${name}`); }
}
if (bad) process.exit(2);

fresh();
const base = run();
if (!base.pass || base.ranBadly) { console.log('BASELINE FAILS (nothing proved)'); console.log(base.out.slice(-1500)); process.exit(2); }
console.log('baseline passes');
let missed = 0;
for (const [name, rel, from, to] of mutants) {
  copy(rel);                                                                         // the target file back from the tree: one fault at a time
  const f = path.join(scratch, rel);
  const s = fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n');
  fs.writeFileSync(f, s.split(from).join(to));                                       // split/join, never String.replace: a dollar sign in the new text stays a dollar sign
  const r = run();
  copy(rel);
  if (r.ranBadly) { console.log(`RAN BADLY: ${name}`); console.log(r.out.slice(-600)); process.exit(2); }
  if (r.pass) { missed++; console.log(`MISSED  ${name}`); } else console.log(`caught  ${name}`);
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) MISSED` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
