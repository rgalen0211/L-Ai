// Must-fail proof for tests/connect-view-recommend.test.mjs (CONNECT 12-09, Ryan's view rule: the person chooses the view, Ryagram recommends one): each mutant breaks ONE thing in a scratch copy of the connector
// code (the shared recommender, the intake, the tools or the instructions) and the suites must then FAIL.
// A baseline run on the unbroken copy must PASS first, and every text must occur exactly once. A nonzero exit that is not a test failure is "ran badly", not "caught".
// The original files are never touched: every mutant is planted in the scratch copy only (the one target file is put back from the tree before each mutant).
// Run: node tests/connect_view_recommend_mutants.mjs   (exit 0 only when every mutant is caught). One runner at a time per tree; TEMP on D:.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-view-recommend-${process.pid}`);
const C = 'supabase/functions/connect-core/';
const V = 'supabase/functions/_shared/view_recommend.ts';
const I = C + 'intake.ts', T = C + 'tools.ts', M = C + 'mcp.ts';
const SUITES = ['tests/connect-view-recommend.test.mjs', 'tests/connect-intake.test.mjs'];
const mutants = [
  // ---- the shared recommender: GEO's rules and the reasons
  ['RULE: the state named in the reason is always Ohio', V, 'why: (e) => `your data covers ${e.state} only` },', 'why: () => `your data covers Ohio only` },'],
  ['RULE: one state is given the U.S. map', V, '{ id: "one_state", extent: "one_state", view: "state_map",', '{ id: "one_state", extent: "one_state", view: "us_map",'],
  ['RULE: several states are given a line chart', V, 'view: "us_map", why: () => "your data covers more than one state" },', 'view: "line", why: () => "your data covers more than one state" },'],
  ['RULE: countries are no longer wanted on a world map', V, 'view: "world_map", why: () => "your data covers more than one country" },', 'view: "line", why: () => "your data covers more than one country" },'],
  ['RULE: a view that is not built is not marked coming soon', V, 'const comingSoon = !built.includes(wanted);', 'const comingSoon = false;'],
  ['RULE: the fallback is removed (the wanted view is recommended although it is not built)', V, 'let next: ViewId = FALLBACK_ORDER.slice(FALLBACK_ORDER.indexOf(wanted) + 1).find((v) => can(v) && CAN_DRAW[v](extent)) ?? "line";', 'let next: ViewId = wanted;'],
  ['RULE: the fallback ignores what a view can draw (a U.S. map for world data)', V, '.find((v) => can(v) && CAN_DRAW[v](extent)) ?? "line";', '.find((v) => can(v)) ?? "line";'],
  ['RULE: a U.S. map is said to draw data for countries', V, 'us_map: (e) => e.kind === "one_state" || e.kind === "states" || e.kind === "tracks_inside" || (e.kind === "unspecified" && e.unit !== "country"),', 'us_map: (e) => e.kind !== "none",'],
  ['RULE: routes inside the United States get the globe', V, 'view: (e) => (e.state ? "state_map" : "us_map"), why: (e) => (e.state ? `your data is routes', 'view: "globe", why: (e) => (e.state ? `your data is routes'],
  ['RULE: routes inside one state get the U.S. map, not the state map', V, 'view: (e) => (e.state ? "state_map" : "us_map"), why: (e) => (e.state ? `your data is routes', 'view: "us_map", why: (e) => (e.state ? `your data is routes'],
  ['WORDS: the inside-the-United-States reason is reworded', V, '"your data is routes that stay inside the United States"', '"your data is routes in the United States"'],
  ['WORDS: the inside-one-state reason is reworded', V, '`your data is routes that stay inside ${e.state}`', '`your data is routes in ${e.state}`'],
  ['RULE: the U.S. map cannot draw routes inside the United States', V, 'e.kind === "states" || e.kind === "tracks_inside" ||', 'e.kind === "states" ||'],
  ['RULE: a track dataset without the flag gets the globe (a false claim)', V, '{ id: "tracks_unknown", extent: "tracks_unknown", view: "line",', '{ id: "tracks_unknown", extent: "tracks_unknown", view: "globe",'],
  ['RULE: the globe is said to draw a track dataset without the flag', V, 'globe: (e) => e.kind !== "none" && e.kind !== "tracks_unknown",', 'globe: (e) => e.kind !== "none",'],
  ['WORDS: the walk-up reason goes back to the builder word dataset', V, '`${best} cannot show this data, and ${view} can`', '`this dataset cannot be drawn on ${best}, and ${view} can show your data`'],
  ['WORDS: the no-flag tracks reason says nothing about why no map was picked', V, '"Ryagram could not tell which map fits these routes, and a line chart works for any data"', '"a line chart works for every dataset"'],
  ['RULE: the walk never looks UP (one state, state map blocked, U.S. map usable gives a line chart)', V, 'if (next === "line") {', 'if (false) {'],
  ['RULE: the walk up takes a view that cannot draw the data', V, 'const above = FALLBACK_ORDER.slice(0, FALLBACK_ORDER.indexOf(wanted)).reverse().find((v) => can(v) && CAN_DRAW[v](extent));', 'const above = FALLBACK_ORDER.slice(0, FALLBACK_ORDER.indexOf(wanted)).reverse().find((v) => can(v));'],
  ['RULE: the walk up starts at the top (the farthest view is taken, not the nearest)', V, 'FALLBACK_ORDER.slice(0, FALLBACK_ORDER.indexOf(wanted)).reverse().find', 'FALLBACK_ORDER.slice(0, FALLBACK_ORDER.indexOf(wanted)).find'],
  ['WORDS: the walk-up reason is dropped (the dataset reason is used)', V, ': up ? CANNOT_SHOW_WHY(viewLabel(wanted, extent.state), viewLabel(next, extent.state)) : NO_MAP_WHY;', ': NO_MAP_WHY;'],
  ['RULE: the fallback walks the order from the top (the best view is picked again)', V, 'FALLBACK_ORDER.slice(FALLBACK_ORDER.indexOf(wanted) + 1)', 'FALLBACK_ORDER.slice(0)'],
  ['RULE: the fallback order puts the line chart first', V, 'export const FALLBACK_ORDER: readonly ViewId[] = ["globe", "world_map", "city_map", "us_map", "state_map", "line"];', 'export const FALLBACK_ORDER: readonly ViewId[] = ["line", "globe", "world_map", "city_map", "us_map", "state_map"];'],
  ['RULE: the coming-soon reason is dropped (the extent is the reason)', V, 'why = comingSoon ? COMING_SOON_WHY(viewLabel(wanted, extent.state), viewLabel(next, extent.state)) : up ?', 'why = comingSoon ? wantedWhy : up ?'],
  ['WORDS: the coming-soon reason is reworded', V, '`${best} is coming soon, and ${view} can show your data now`', '`${best} is not built, and ${view} can show your data`'],
  ['RULE: a view the dataset cannot draw (blocked) is recommended', V, 'const can = (v: ViewId): boolean => built.includes(v) && (usable === undefined || usable.includes(v));', 'const can = (v: ViewId): boolean => built.includes(v);'],
  ['RULE: what is built is ignored (an unbuilt view is recommended)', V, 'const can = (v: ViewId): boolean => built.includes(v) && (usable === undefined || usable.includes(v));', 'const can = (v: ViewId): boolean => usable === undefined || usable.includes(v);'],
  ['RULE: the connector counts the globe and the world map as built', V, 'export const BUILT_IN_CONNECTOR: readonly ViewId[] = ["state_map", "us_map", "line"];', 'export const BUILT_IN_CONNECTOR: readonly ViewId[] = ["state_map", "us_map", "line", "globe", "world_map"];'],
  ['RULE: the dataset reason is reworded', V, 'const NO_MAP_WHY = "this dataset cannot be drawn as a map here";', 'const NO_MAP_WHY = "this dataset is not available as a map";'],
  // ---- GAMES' words
  ['WORDS: row C1 loses "tell me if you want one of those instead"', V, 'tell me if you want one of those instead.', 'pick one of those instead.'],
  ['WORDS: row C2 says Chosen instead of Done', V, 'return `Done: ${chosenLabel}.`;', 'return `Chosen: ${chosenLabel}.`;'],
  ['WORDS: row C3 says not available and gives no list', V, '`${upper(label)} is not ready yet. For now you can use ${joinOr(otherViews)}.`', '`${upper(label)} is not available.`'],
  ['WORDS: the list does not end with "or"', V, '`${items.slice(0, -1).join(", ")}, or ${items[items.length - 1]}`', '`${items.slice(0, -1).join(", ")}, ${items[items.length - 1]}`'],
  // ---- reading the place
  ['PLACE: a state name inside a city or river name is read as the state', I, 'if (states.length > 0 && rest.replace(FILLER_WORDS, " ").replace(/[^a-z]/g, "").length > 0) return { kind: "other", states: [] };', ''],
  ['PLACE: the joining words are not filler (the counties of Ohio is other)', I, 'const FILLER_WORDS = /\\b(the|of|in|and|or|plus|all|only|just|for|from|state|states|counties|county|my|data)\\b/g;', 'const FILLER_WORDS = /\\b(zzz)\\b/g;'],
  ['PLACE: one state is read as several', I, 'if (states.length === 1) return { kind: "one", states };', 'if (states.length === 1) return { kind: "several", states };'],
  ['PLACE: West Virginia is read as Virginia (longest name no longer first)', I, '].sort((a, b) => b.length - a.length).map((n) => [n,', '].map((n) => [n,'],
  ['PLACE: the wrong state is named', I, 'if (pl.kind === "one") return { kind: "one_state", state: pl.states[0] };', 'if (pl.kind === "one") return { kind: "one_state", state: "Ohio" };'],
  // ---- the steps
  ['STEP: the recommendation is dropped from the picture step', I, 'only views it can be drawn as are offered.", ...shown });', 'only views it can be drawn as are offered." });'],
  ['STEP: the recommendation is dropped from the picture step of a catalog dataset', I, 'call suggest_next_step again.`, ...shown });', 'call suggest_next_step again.` });'],
  ['STEP: the recommendation is dropped from the globe step', I, 'then: "Pass picture as one of the options, then continue with suggest_next_step.", ...shown });\n  }\n  if (!allowed.includes', 'then: "Pass picture as one of the options, then continue with suggest_next_step." });\n  }\n  if (!allowed.includes'],
  ['STEP: the recommendation is dropped from the not-drawn step', I, 'recommended: recommendedOf(rec), others: optionsOf(rec), soon: rec.soon });', '});'],
  ['STEP: the others are left out of the sentence', I, '(s.others ?? []).map((o) => o.label)', '[]'],
  ['STEP: the recommendation overrides the person\'s choice (any other pick is asked again)', I, '  if (k.picture === undefined) {\n    if (cat !== undefined) {', '  if (k.picture === undefined || k.picture !== rec.view) {\n    if (cat !== undefined) {'],
  ['STEP: the globe is silently replaced by the recommended view', I, '  if (k.picture === "globe") {\n', '  if (k.picture === "globe") {\n    return mk({ step: "confirm_and_build", asking: null, ask: null, options: [], say: doneSentence(rec.label), then: "Build it." });\n  }\n  if (false) {\n'],
  ['STEP: the globe is accepted as a picture', I, '  if (k.picture === "globe") {', '  if (false) {'],
  ['STEP: a dataset without a map view is still given a map (the dataset list is ignored)', I, 'let usable: ViewId[] | undefined = datasetViews ? (', 'let usable: ViewId[] | undefined = undefined ? ('],
  ['STEP: a city is no longer given the closest drawn view', I, 'if (s === "city") return { kind: "unspecified", unit: "city" };', 'if (s === "city") return { kind: "none" };'],
  ['STEP: the world is recommended a U.S. map', I, 'if (s === "world") return { kind: "countries" };', 'if (s === "world") return { kind: "states" };'],
  ['STEP: U.S. maps are listed for world data', I, 'const usMapsDraw = ex.kind !== "countries"', 'const usMapsDraw = true || ex.kind !== "countries"'],
  ['STEP: what is coming soon is no longer carried', I, 'soon: [...SOON], wanted: r.wanted,', 'soon: [], wanted: r.wanted,'],
  ['STEP: the picture step tells the AI it must use one view only', I, 'Whichever view the person picks is the one to build.', 'You must use a map only.'],
  ['STEP: the globe is offered for a county film', I, 'county: ["county_map", "prism_map", "line", "bars"],', 'county: ["county_map", "prism_map", "line", "bars", "globe"],'],
  // ---- the tools and the instructions
  ['TOOL: dataset_id is ignored', T, 'views = allowedViews(rec.views, BLOCKED_VIEWS[rec.id] ?? []);', 'views = undefined;'],
  ['TOOL: dataset_id ignores the engine block list', T, 'views = allowedViews(rec.views, BLOCKED_VIEWS[rec.id] ?? []);', 'views = allowedViews(rec.views, []);'],
  ['TOOL: the recommendation is left out of the structured answer', T, 'recommended: step.recommended ?? null, others: step.others ?? [], soon: step.soon ?? [], chosen: step.chosen ?? null, clip', 'chosen: step.chosen ?? null, clip'],
  ['TOOL: set_story names no view', T, 'return { text: labels.length ? doneSentence(joinOr(labels)) : "", views: out };', 'return { text: "", views: out };'],
  ['TOOL: set_story names the recommended view instead of the person\'s pick', T, 'let label = pick.picture !== null && pick.picture === rec.view ? rec.label : pick.label;', 'let label = rec.label;'],
  ['TOOL: the recommendation text goes through the claim-word check', T, '    return ok(stepText(step), { step: step.step,', '    if (CLAIM_WORDS.test(stepText(step))) return refuse("The words are refused.", "claim");\n    return ok(stepText(step), { step: step.step,'],
  ['TOOL: the unknown dataset_id is accepted', T, 'if (!rec) return refuse(`There is no dataset "${datasetId}"', 'if (false) return refuse(`There is no dataset "${datasetId}"'],
  ['MCP: the recommendation clause is removed', M, 'at the picture step it recommends a view from where their data is, ', ''],
  ['MCP: the chosen-view clause is removed', M, 'and the view the person chooses is the view that is built', ''],
];

const copy = (rel) => { fs.mkdirSync(path.dirname(path.join(scratch, rel)), { recursive: true }); fs.cpSync(path.join(root, rel), path.join(scratch, rel), { recursive: true }); };
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const rel of ['supabase/functions', 'tests/data', 'node_modules', 'package.json', ...SUITES]) if (fs.existsSync(path.join(root, rel))) copy(rel);
}
function run() {
  const r = spawnSync(process.execPath, ['--test', '--test-timeout=120000', ...SUITES], { cwd: scratch, encoding: 'utf8', timeout: 300000, killSignal: 'SIGKILL' });
  const out = String(r.stdout) + String(r.stderr);
  return { pass: r.status === 0, ranBadly: !!r.error || !new RegExp(String.fromCharCode(0x2139) + ' tests [0-9]+').test(out), out };
}

fresh();
const base = run();
if (!base.pass || base.ranBadly) { console.log('BASELINE FAILS (nothing proved)'); console.log(base.out.slice(-1500)); process.exit(2); }
console.log('baseline passes');
let missed = 0;
for (const [name, rel, from, to] of mutants) {
  copy(rel);                                                                         // the target file back from the tree: one fault at a time
  const f = path.join(scratch, rel);
  const s = fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n');
  const n = s.split(from).length - 1;
  if (n !== 1) { console.log(`BAD MUTANT (text occurs ${n} times): ${name}`); process.exit(2); }
  fs.writeFileSync(f, s.split(from).join(to));                                       // split/join, never String.replace: a dollar sign in the new text stays a dollar sign
  const r = run();
  copy(rel);
  if (r.ranBadly) { console.log(`RAN BADLY: ${name}`); console.log(r.out.slice(-600)); process.exit(2); }
  if (r.pass) { missed++; console.log(`MISSED  ${name}`); } else console.log(`caught  ${name}`);
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) MISSED` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
