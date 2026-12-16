// Must-fail proof for tests/block-list-generator.test.mjs (CONNECT 12-15): each mutant breaks ONE thing in tools/gen-block-list.py in a scratch copy of the repo and the suite must then FAIL. A baseline run on the unbroken copy
// must PASS first, and every text must occur exactly once (all of them are checked before the first run). A nonzero exit that is not a test failure is "ran badly", not "caught". The original files are never touched.
// With RYAGRAM_ENGINE_REPO set (an engine git checkout with the catalog's commit) the suite also runs its engine tests, and the engine mutants are included; without it they are SKIPPED and said so.
// Run: node tests/block_list_generator_mutants.mjs   (exit 0 only when every mutant is caught). One runner at a time per tree; TEMP on D:.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-block-list-${process.pid}`);
const G = 'tools/gen-block-list.py';
const SUITES = ['tests/block-list-generator.test.mjs'];
const ENGINE = !!process.env.RYAGRAM_ENGINE_REPO;
const mutants = [
  ['RULE: a view ENGINE does not name is accepted', G, 'if v not in VIEWS:', 'if False:'],
  ['RULE: an empty list is accepted', G, 'if not isinstance(data, dict) or not data:', 'if not isinstance(data, dict):'],
  ['RULE: a dataset with no views is accepted', G, ' or not vs or ', ' or '],
  ['RULE: the same view twice is accepted', G, ' or len(set(vs)) != len(vs)', ''],
  ['RULE: a view that is not text is accepted', G, ' or not all(isinstance(v, str) for v in vs)', ''],
  ['RULE: any word is a dataset id', G, 'if not re.fullmatch(r"[a-z0-9_]{1,80}", k):', 'if False:'],
  ['WORDS: a refusal does not say REFUSED', G, 'print("REFUSED: " + str(e), file=sys.stderr)', 'print("NOPE: " + str(e), file=sys.stderr)'],
  ['RULE: the connector list is in the list\'s order, not sorted', G, 'for k in sorted(data):', 'for k in data:'],
  ['RULE: the migration never deletes a pair ENGINE cleared', G, 'where not exists (select 1 from l where l.dataset = b.dataset and l.view = b.view)', 'where false'],
  ['RULE: the migration inserts over what is there', G, 'on conflict (dataset, view) do nothing;', 'on conflict (dataset, view) do update set reason = excluded.reason;'],
  ['RULE: map_state is not a view ENGINE may name', G, '"shares", "map_state")', '"shares")'],
  ['RULE: a review class that is none of the three is accepted', G, 'if m.group(2) not in CLASS_WORDS or m.group(3) not in CLASS_WORDS:', 'if False:'],
  ['RULE: a dataset in the review table twice is accepted', G, 'if m.group(1) in out:', 'if False:'],
  ['RULE: a review with no table is accepted', G, 'if not out:\n        raise Refused(f"{where}: no rows', 'if False:\n        raise Refused(f"{where}: no rows'],
  ['RULE: a county map that passed in one window only is offered', G, '        if c["map"] != "clean":\n            if "map" not in out.setdefault(d, []):', '        if c["map"] == "blocked":\n            if "map" not in out.setdefault(d, []):'],
  ['RULE: one state is offered where it did not pass cleanly', G, 'elif c["state"] != "clean" and "map_state" not in', 'elif False and "map_state" not in'],
  ['RULE: the county switch is ignored', G, 'for d in sorted(classes if mode == "clean" else {}):', 'for d in sorted(classes):'],
  ['RULE: the offers file is not written', G, '        OFFERS: json.dumps(offers, indent=1) + "\\n",\n', ''],
  ['RULE: the classes file is not written', G, '        CLASSES: json.dumps(crec, indent=1) + "\\n",\n', ''],
  ['RULE: the connector list is the engine list, not the offers', G, 'BLOCKED_TS: render_blocked_views(offers, rec, crec),', 'BLOCKED_TS: render_blocked_views(data, rec, crec),'],
  ['RULE: the database function does not read map_state', G, "or (b.view = 'map_state' and", "or (b.view = 'map_stat' and"],
  ['RULE: the database function is not replaced', G, 'create or replace function ryagram_private.blocked_view_in(p_story jsonb)', 'create or replace function ryagram_private.blocked_view_in_x(p_story jsonb)'],
  ['WORDS: the window reason is the generic one', G, 'the engine\\u2019s checks pass it only for some time spans, so it is not offered yet', 'the engine\\u2019s own checks do not pass it yet, so it is not offered'],
  ['WORDS: no note when the review blocks a map the list does not', G, 'the review blocks the map but the block list does not name it', 'x'],
  ['RULE: the list blocks a map the review passes: no note', G, 'if c["map"] != "blocked" and "map" in have:', 'if False:'],
  ['RULE: the review blocks one state, the list lacks map_state: no note', G, 'if c["map"] != "blocked" and c["state"] == "blocked" and "map_state" not in have:', 'if False:'],
  ['RULE: the list names map_state where one state is clean: no note', G, 'if c["state"] != "blocked" and "map_state" in have:', 'if False:'],
  ['RULE: map_state for a dataset the review lacks: no note', G, 'if "map_state" in vs and d not in classes:', 'if False:'],
  ['RULE: the migration does not end with the gate', G, 'select ryagram_private.gate_apply();', 'select 1;'],
  ['RULE: the app catalog is told about paired, panel and shares', G, 'if v in SITE_VIEWS:', 'if True:'],
  ['RULE: the earlier blocks that are not on ENGINE\'s list are dropped', G, 'for p in earlier:', 'for p in []:'],
  ['RULE: a pair with no reason crashes the script', G, 'if why is None:', 'if False:'],
  ['WORDS: the generic reason is another sentence', G, 'do not pass it yet, so it is not offered', 'fail, so it is not offered'],
  ['RULE: the last line of the app block keeps its comma', G, 'out[-1] = out[-1].rstrip(",")', 'pass'],
  ['RULE: the reasons come in the views\' own order', G, 'first = [v for v in reasons.get(d, {}) if v in mine]', 'first = []'],
  ['RULE: the datasets come in the reasons file\'s order', G, 'order = list(reasons) + [d for d in sorted(want) if d not in reasons]', 'order = sorted(want)'],
  ['RULE: the record hashes the file as it is, CRLF and all', G, 'return {"file": file_name, "sha256": hashlib.sha256(lf_text(text).encode("utf-8")).hexdigest(),', 'return {"file": file_name, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),'],
  ['RULE: the review record hashes the review as it is, CRLF and all', G, 'return {"source": {"file": file_name, "sha256": hashlib.sha256(lf_text(text).encode("utf-8")).hexdigest(),', 'return {"source": {"file": file_name, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),'],
  ['RULE: the copy keeps ENGINE\'s trailing newline and CRLF', G, 'return raw.replace("\\r\\n", "\\n").rstrip("\\n")', 'return raw'],
  ['RULE: the record counts datasets as pairs', G, '"pairs": len(pairs_of(data))', '"pairs": len(data)'],
  ['RULE: a file loses the line endings it had', G, 'if path.exists() and b"\\r\\n" in path.read_bytes():', 'if False:'],
  ['RULE: a difference is never found', G, 'differ = [p for p, t in everything.items() if not same(p, t)]', 'differ = []'],
  ['RULE: --check writes', G, 'if a.check:', 'if False:'],
  ...(ENGINE ? [
    ['RULE: the catalog is rebuilt from the old list', G, '"--block-list", str(list_file)', '"--block-list", str(COPY)'],
    ['RULE: the catalog is not proved to regenerate from the current list first', G, 'if not a.no_baseline:', 'if False:'],
  ] : []),
];

const copy = (rel) => { fs.mkdirSync(path.dirname(path.join(scratch, rel)), { recursive: true }); fs.cpSync(path.join(root, rel), path.join(scratch, rel), { recursive: true }); };
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const rel of ['tools/gen-block-list.py', 'tools/gen-catalog.py', 'tools/data', 'supabase/functions/_shared', 'supabase/pipe1/story.schema.json', 'supabase/migrations/20261215000100_blocked_story_views_sync.sql',
    'supabase/catalog_sources_seed.sql', 'assets/app-catalog.js', 'assets/app-catalog-data.js', 'assets/app-templates.js', 'package.json', ...SUITES]) if (fs.existsSync(path.join(root, rel))) copy(rel);
}
function run() {
  const r = spawnSync(process.execPath, ['--test', '--test-timeout=240000', ...SUITES], { cwd: scratch, encoding: 'utf8', timeout: 900000, killSignal: 'SIGKILL' });
  const out = String(r.stdout) + String(r.stderr);
  return { pass: r.status === 0, ranBadly: !!r.error || !new RegExp(String.fromCharCode(0x2139) + ' tests [0-9]+').test(out), out };
}

// every text must occur exactly once, checked before anything runs
let bad = 0;
for (const [name, rel, from] of mutants) {
  const n = fs.readFileSync(path.join(root, rel), 'utf8').replace(/\r\n/g, '\n').split(from).length - 1;
  if (n !== 1) { bad++; console.log(`BAD MUTANT (text occurs ${n} times): ${name}`); }
}
if (bad) { console.log(`${bad} BAD MUTANT(S): nothing ran`); process.exit(2); }
if (!ENGINE) console.log('RYAGRAM_ENGINE_REPO is not set: the engine mutants are NOT included and the suite\'s engine tests are skipped');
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
