// tools/gen-block-list.py: the ONE script that turns ENGINE's catalog block list into everything built from it (the committed copy and its source record, the connector's
// supabase/functions/_shared/blocked_views.ts, the app catalog's MEASURED.blocked, the database sync migration and, with an engine checkout, the three catalog files). When ENGINE sends a new list the
// change is one run of that script; this test proves the committed files are what the script makes of the committed list, that it refuses a list it cannot trust before writing anything, and that a changed
// list shows up as exactly the files it should. Must-fails: tests/block_list_generator_mutants.mjs.
// Customer step: a stranger's AI and the guided builder offer the film types the engine passes (ENGINE's v3 cleared the county permits map), and never one on the list.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import vm from 'node:vm';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { BLOCKED_VIEWS } from '../supabase/functions/_shared/blocked_views.ts';
import { CATALOG } from '../supabase/functions/_shared/catalog_data.ts';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8').replace(/\r\n/g, '\n');
const python = process.env.PYTHON || 'python';
const run = (args) => spawnSync(python, ['-B', path.join(root, 'tools', 'gen-block-list.py'), ...args], { encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1', RYAGRAM_ENGINE_REPO: '' } });   // the engine checkout only where a test passes --engine-repo itself
const block = JSON.parse(read('tools/data/engine-catalog-block-list-1123.json'));
const REC = JSON.parse(read('tools/data/engine-catalog-block-list.source.json'));
const tmp = fs.mkdtempSync(path.join(process.env.TEMP || os.tmpdir(), 'block-list-gen-'));
const listFile = (name, data) => { const f = path.join(tmp, name); fs.writeFileSync(f, typeof data === 'string' ? data : JSON.stringify(data, null, 1)); return f; };
const differs = (r) => (r.stdout.match(/^DIFFERS: (.+)$/gm) || []).map((l) => l.slice(9)).sort();

test('every file built from the list is what the script makes of the committed list (no drift, no engine needed)', () => {
  const r = run(['--check']);
  assert.equal(r.status, 0, r.stdout + r.stderr);
  assert.match(r.stdout, /check: clean/);
});

test('with an engine checkout (RYAGRAM_ENGINE_REPO) the three catalog files are checked too: regenerated from the engine commit the catalog pins, byte for byte', { skip: !process.env.RYAGRAM_ENGINE_REPO && 'RYAGRAM_ENGINE_REPO (an engine git checkout with the catalog\'s commit) is not set: the catalog files are NOT regenerated here' }, () => {
  const r = run(['--check', '--engine-repo', process.env.RYAGRAM_ENGINE_REPO, '--scratch', process.env.RYAGRAM_BLOCK_SCRATCH || tmp]);
  assert.equal(r.status, 0, r.stdout + r.stderr);
});

test('the source record is the ENGINE file it names (when that file is here) and the generated files say which file they came from', () => {
  const engine = process.env.ENGINE_BLOCK_LIST || path.join(os.homedir(), 'Ryagram-logs', 'proposals', REC.file);
  if (fs.existsSync(engine)) assert.deepEqual(JSON.parse(fs.readFileSync(engine, 'utf8')), block, 'ENGINE\'s file is not the committed list: run tools/gen-block-list.py --list <its file>');
  assert.equal(REC.datasets, Object.keys(block).length);
  assert.equal(REC.pairs, Object.values(block).reduce((n, v) => n + v.length, 0));
  for (const f of ['supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261215000100_blocked_story_views_sync.sql']) {
    const text = read(f);
    assert.ok(text.includes(REC.file) && text.includes(REC.sha256.slice(0, 12)), `${f} does not name ${REC.file}`);
  }
  assert.ok(read('assets/app-catalog.js').includes(REC.sha256.slice(0, 12)), 'the app catalog block does not name the list');
});

test('ENGINE\'s v3 cleared the county permits map: the connector, the server catalog, the public catalog and the app all offer it, and still refuse the rest of that dataset\'s blocked views', () => {
  assert.ok(!BLOCKED_VIEWS.bps_county_permits.includes('map'));
  for (const v of ['bars', 'paired', 'panel', 'shares']) assert.ok(BLOCKED_VIEWS.bps_county_permits.includes(v), v);
  assert.deepEqual(BLOCKED_VIEWS, Object.fromEntries(Object.keys(block).sort().map((k) => [k, [...block[k]].sort()])), 'blocked_views.ts is the list');
  assert.ok(CATALOG.find((e) => e.id === 'bps_county_permits').film_types.includes('map'));
  const pub = {}; vm.runInNewContext(read('assets/app-catalog-data.js'), { window: pub });
  assert.ok(pub.ryagramCatalogData.entries.find((e) => e.id === 'bps_county_permits').views.includes('map'));
  const app = {}; vm.runInNewContext(read('assets/app-catalog.js'), { window: app, document: undefined });
  const blocked = app.ryagramCatalog.MEASURED.blocked.bps_county_permits;
  assert.deepEqual(Object.keys(blocked), ['bars'], 'the app still blocks the permits bars, with its plain reason');
  assert.match(blocked.bars, /^[a-z]/);
  const sql = read('supabase/migrations/20261215000100_blocked_story_views_sync.sql');
  assert.ok(!sql.includes("('bps_county_permits', 'map')") && sql.includes("('bps_county_permits', 'bars')"));
});

test('the database sync migration is the list, once each, in one idempotent statement that inserts what is new and deletes what ENGINE cleared', () => {
  const sql = read('supabase/migrations/20261215000100_blocked_story_views_sync.sql');
  const rows = [...sql.matchAll(/^    \('([a-z0-9_]+)', '([a-z_]+)'\)/gm)].map((m) => `${m[1]}|${m[2]}`);
  const want = Object.entries(block).flatMap(([d, vs]) => vs.map((v) => `${d}|${v}`));
  assert.deepEqual(rows, want, 'the rows are the list, in the list\'s order');
  assert.equal(new Set(rows).size, rows.length);
  assert.match(sql, /^begin;$/m); assert.match(sql, /^commit;$/m);
  assert.match(sql.trimEnd(), /select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;$/, 'ends with the gate like every migration after the waiting list');
  assert.match(sql, /delete from ryagram_private\.blocked_story_views b\s+where not exists/);
  assert.match(sql, /on conflict \(dataset, view\) do nothing/);
  assert.doesNotMatch(sql, /\x40/, 'no at-signs');
});

test('a list it cannot trust is refused before anything is written', () => {
  const bad = {
    'not JSON': '{ nope',
    'an empty list': '{}',
    'a list of datasets': '["bps_county_permits"]',
    'a view it does not know': { bps_county_permits: ['map', 'cube'] },
    'a dataset id with capitals': { Bps_County: ['map'] },
    'no views for a dataset': { bps_county_permits: [] },
    'the same view twice': { bps_county_permits: ['map', 'map'] },
    'a view that is not text': { bps_county_permits: [1] },
    'a view that is a list (cannot even be compared)': { bps_county_permits: [['map']] },
  };
  let n = 0;
  for (const [what, data] of Object.entries(bad)) {
    const r = run(['--check', '--list', listFile(`bad-${n++}.json`, data)]);
    assert.equal(r.status, 2, `${what}: ${r.stdout}${r.stderr}`);
    assert.match(r.stderr, /^REFUSED: /m, what);
    assert.doesNotMatch(r.stdout, /wrote /, what);
  }
});

test('a changed list shows up as exactly the files built from it: put the permits map back and every engine-free file says so', () => {
  const back = { ...block, bps_county_permits: ['map', ...block.bps_county_permits] };
  const r = run(['--check', '--list', listFile('v3-with-map.json', back)]);
  assert.equal(r.status, 1, r.stdout + r.stderr);
  assert.deepEqual(differs(r), ['assets/app-catalog.js', 'supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261215000100_blocked_story_views_sync.sql', 'tools/data/engine-catalog-block-list-1123.json', 'tools/data/engine-catalog-block-list.source.json']);
  // ENGINE's own file again (the same text with CRLF or a trailing newline) changes nothing: the committed copy keeps LF and no trailing newline, and the record's hash is of that text
  const text = fs.readFileSync(path.join(root, 'tools', 'data', 'engine-catalog-block-list-1123.json'), 'utf8').replace(/\r\n/g, '\n').replace(/\n+$/, '');
  fs.mkdirSync(path.join(tmp, 'again'), { recursive: true });
  const f = path.join(tmp, 'again', REC.file); fs.writeFileSync(f, text.replace(/\n/g, '\r\n') + '\r\n');
  const same = run(['--check', '--list', f]);
  assert.equal(same.status, 0, same.stdout + same.stderr);
});

test('a pair with no plain reason yet is written with a generic one and said, and a dataset the list adds gets a line of its own', () => {
  const more = { ...block, cbp_retail_share_state: [...block.cbp_retail_share_state, 'map'], fdic_branches: ['bars', 'paired', 'panel'] };
  const r = run(['--check', '--list', listFile('v4-more.json', more)]);
  assert.equal(r.status, 1);
  assert.match(r.stderr, /no plain reason yet for .*cbp_retail_share_state\/map/);
  assert.match(r.stderr, /fdic_branches\/bars/);
  assert.ok(differs(r).includes('assets/app-catalog.js'));
});

test('the single re-run: in a scratch copy of the repo, a new list is written once (every file built from it, line endings kept) and a second run changes nothing', () => {
  const dir = fs.mkdtempSync(path.join(tmp, 'repo-'));
  const keep = ['tools/gen-block-list.py', 'tools/data/engine-catalog-block-list-1123.json', 'tools/data/engine-catalog-block-list.source.json', 'tools/data/engine-catalog-block-reasons.json',
    'supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261215000100_blocked_story_views_sync.sql', 'assets/app-catalog.js'];
  for (const f of keep) { fs.mkdirSync(path.dirname(path.join(dir, f)), { recursive: true }); fs.copyFileSync(path.join(root, f), path.join(dir, f)); }
  const crlf = (f) => fs.readFileSync(path.join(dir, f)).includes('\r\n');
  const was = { app: crlf('assets/app-catalog.js'), ts: crlf('supabase/functions/_shared/blocked_views.ts') };
  const v4 = { ...block, cbp_retail_share_state: [...block.cbp_retail_share_state, 'map'], bps_county_permits: ['map', ...block.bps_county_permits] };
  const f = path.join(tmp, 'ENGINE-CATALOG-BLOCK-LIST-1215-v4.json'); fs.writeFileSync(f, JSON.stringify(v4, null, 1) + '\n');
  const go = (args) => spawnSync(python, ['-B', path.join(dir, 'tools', 'gen-block-list.py'), ...args], { encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1', RYAGRAM_ENGINE_REPO: '' } });
  const one = go(['--list', f]);
  assert.equal(one.status, 0, one.stdout + one.stderr);
  assert.deepEqual([...one.stdout.matchAll(/^wrote (.+)$/gm)].map((m) => m[1]).sort(), ['assets/app-catalog.js', 'supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261215000100_blocked_story_views_sync.sql', 'tools/data/engine-catalog-block-list-1123.json', 'tools/data/engine-catalog-block-list.source.json']);
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, 'tools/data/engine-catalog-block-list-1123.json'), 'utf8')), v4);
  assert.equal(JSON.parse(fs.readFileSync(path.join(dir, 'tools/data/engine-catalog-block-list.source.json'), 'utf8')).file, 'ENGINE-CATALOG-BLOCK-LIST-1215-v4.json');
  assert.equal(crlf('assets/app-catalog.js'), was.app, 'the app catalog keeps its line endings');
  assert.equal(crlf('supabase/functions/_shared/blocked_views.ts'), was.ts);
  const ts = fs.readFileSync(path.join(dir, 'supabase/functions/_shared/blocked_views.ts'), 'utf8');
  assert.match(ts, /"bps_county_permits": \["bars", "map", "paired", "panel", "shares"\]/);
  assert.match(fs.readFileSync(path.join(dir, 'assets/app-catalog.js'), 'utf8'), /cbp_retail_share_state: \{ bars: '[^']+', map: 'the engine\\u2019s own checks do not pass it yet/);
  assert.match(fs.readFileSync(path.join(dir, 'supabase/migrations/20261215000100_blocked_story_views_sync.sql'), 'utf8'), /\('bps_county_permits', 'map'\)/);
  const two = go(['--list', f]);
  assert.equal(two.status, 0, two.stdout + two.stderr);
  assert.doesNotMatch(two.stdout, /^wrote /m, 'the second run changes nothing');
  assert.equal(go(['--check']).status, 0, 'and the files are what the committed list makes');
});

test('with an engine checkout: a new list changes the catalog files, and a catalog that does not regenerate from the CURRENT list is refused before anything is written', { skip: !process.env.RYAGRAM_ENGINE_REPO && 'RYAGRAM_ENGINE_REPO is not set: SKIPPED, not passed' }, () => {
  const scratch = process.env.RYAGRAM_BLOCK_SCRATCH || tmp;
  const back = { ...block, bps_county_permits: ['map', ...block.bps_county_permits], cbp_retail_share_state: [...block.cbp_retail_share_state, 'line'] };
  const r = run(['--check', '--list', listFile('v4-engine.json', back), '--engine-repo', process.env.RYAGRAM_ENGINE_REPO, '--scratch', scratch]);
  assert.equal(r.status, 1, r.stdout + r.stderr);
  assert.ok(differs(r).includes('assets/app-catalog-data.js') && differs(r).includes('supabase/functions/_shared/catalog_data.ts'), r.stdout);
  assert.ok(!differs(r).includes('supabase/catalog_sources_seed.sql'), 'a block list does not change the sources seed');
  const empty = path.join(tmp, 'empty-setup.ps1'); fs.writeFileSync(empty, "$UpdateCandidates = [ordered]" + String.fromCharCode(64) + "{\n}\n");
  const refused = run(['--check', '--engine-repo', process.env.RYAGRAM_ENGINE_REPO, '--scratch', scratch, '--setup', empty]);
  assert.equal(refused.status, 2, refused.stdout + refused.stderr);
  assert.match(refused.stderr, /does not regenerate byte for byte from the CURRENT list, so nothing was written/);
});
