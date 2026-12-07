// Must-fail proof for the Community rules (assets/community-rules.js, its server copy supabase/functions/_shared/community_rules.ts) and their tests
// tests/community-rules-1206.test.mjs + tests/community-media-1206.test.mjs. BUILDER 12-06 (CC2 16:56: "BUILDER's own fault scripts are not in the repo").
// Each mutant breaks ONE thing in a scratch copy (never in this tree) and the two test files must then FAIL. A RULE mutant is planted in the page file and the
// server copy is then re-made from it with tools/sync-community-rules.mjs, so the byte-for-byte copy test cannot be what catches it; the one 'server copy
// alone' mutant changes the copy only, and the copy test must catch it. A baseline run on the unbroken copy must PASS first, and every text must occur
// exactly once. A nonzero exit that is not a test failure is "ran badly", not "caught".
// Run: node tests/community_rules_mutants.mjs   (exit 0 only when every mutant is caught). One runner at a time per tree. Scratch: MUT_SCRATCH, else TEMP.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-community-rules-${process.pid}`);   // MUT_SCRATCH is emptied: give it a NEW folder
const R = 'assets/community-rules.js';
const S = 'supabase/functions/_shared/community_rules.ts';
const COPY = ['assets/community-rules.js', 'community-rules', 'supabase/functions/_shared/community_rules.ts', 'tools/sync-community-rules.mjs',
  'tests/community-rules-1206.test.mjs', 'tests/community-media-1206.test.mjs'];
const TESTS = ['tests/community-rules-1206.test.mjs', 'tests/community-media-1206.test.mjs'];

// [name, file, old text, new text]; a mutant on R is synced into S before the run, a mutant on S is not.
const mutants = [
  ['the phrase cap goes from 10 to 20 words (CC2)', R, 'phraseWords: 10,', 'phraseWords: 20,'],
  ['the server copy drifts alone (CC2)', S, 'phraseWords: 10,', 'phraseWords: 11,'],
  ['a third licence Ryan has not picked is accepted (CC2)', R, "const LICENCES = ['CC0-1.0', 'CC-BY-4.0'];", "const LICENCES = ['CC0-1.0', 'CC-BY-4.0', 'CC-BY-SA-4.0'];"],
  ['the word episodes with no number goes straight through (CC2)', R, 'series|episode|episodes|official', 'series|episode|official'],
  ['the title may be one character longer', R, 'title: [3, 60]', 'title: [3, 61]'],
  ['the recipe size limit is doubled', R, 'recipeBytes: 64 * 1024,', 'recipeBytes: 128 * 1024,'],
  ['a longer base64 run is needed before it is refused', R, 'base64Run: 120 }', 'base64Run: 240 }'],
  ['the declaration version changes without the words', R, "const DECLARATION = '1206a';", "const DECLARATION = '1206b';"],
  ['the s01e02 episode pattern is removed', R, String.raw`    [/\bs\d{1,2}\s?e\d{1,3}\b/i, 'episode'],` + '\n', ''],
  ['a file: address is no longer refused', R, String.raw`    [/\bfile:/i, 'path'],` + '\n', ''],
  ['a preview kind that is not public domain or a Ryagram sample is allowed', R, "const PREVIEW_KINDS = ['public_domain', 'ryagram_sample'];", "const PREVIEW_KINDS = ['public_domain', 'ryagram_sample', 'user_upload'];"],
];

function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const rel of COPY) {
    const from = path.join(root, rel), to = path.join(scratch, rel);
    fs.mkdirSync(path.dirname(to), { recursive: true });
    fs.cpSync(from, to, { recursive: true });
  }
}
function sync() {
  const r = spawnSync(process.execPath, ['tools/sync-community-rules.mjs'], { cwd: scratch, encoding: 'utf8', timeout: 60000 });
  if (r.status !== 0) { console.log('SYNC FAILED in the scratch copy:\n' + r.stdout + r.stderr); process.exit(2); }
}
function run() {
  const env = { ...process.env };
  delete env.RYAGRAM_ENGINE;                                       // the engine cross-check reads another tree; a scratch mutant must not depend on it
  const r = spawnSync(process.execPath, ['--test', ...TESTS], { cwd: scratch, encoding: 'utf8', timeout: 300000, env });
  const out = String(r.stdout) + String(r.stderr);
  return { pass: r.status === 0, ranBadly: r.error || !/ℹ tests \d+/.test(out), out };
}
function clean() {
  const r = spawnSync('git', ['-C', root, 'status', '--porcelain', '--', R, S, 'community-rules', 'tools/sync-community-rules.mjs', ...TESTS], { encoding: 'utf8' });
  return r.status === 0 && r.stdout.trim() === '';
}

if (!clean()) { console.log('REFUSED: the rules files or their tests have changes in this tree; commit or put them back first (nothing run)'); process.exit(2); }
fresh();
const base = run();
if (!base.pass || base.ranBadly) { console.log('BASELINE FAILS (nothing proved)\n' + base.out.slice(-3000)); process.exit(2); }
let missed = 0;
const rows = [];
try {
  for (const [name, rel, from, to] of mutants) {
    fresh();
    const f = path.join(scratch, rel);
    const s = fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n');
    const n = s.split(from).length - 1;
    if (n !== 1) { console.log(`BAD MUTANT (text occurs ${n} times): ${name}`); process.exit(2); }
    fs.writeFileSync(f, s.replace(from, to));
    if (rel === R) sync();
    const r = run();
    if (r.ranBadly) { console.log(`RAN BADLY: ${name}\n` + r.out.slice(-3000)); process.exit(2); }
    const fails = Number((r.out.match(/ℹ fail (\d+)/) || [])[1] || 0);
    if (r.pass || !fails) { missed++; rows.push(`MISSED  ${name}`); } else rows.push(`caught  ${name}  (${fails} failing)`);
    console.log(rows[rows.length - 1]);
  }
} finally {
  fs.rmSync(scratch, { recursive: true, force: true });
}
if (!clean()) { console.log('TREE NOT CLEAN after the run'); process.exit(2); }
console.log(missed ? `${missed} of ${mutants.length} mutant(s) MISSED` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
