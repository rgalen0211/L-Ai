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
const OFFERS = JSON.parse(read('tools/data/engine-catalog-offers.json'));                                   // ENGINE's list plus the county maps that did not pass in both windows
const CLASSES = JSON.parse(read('tools/data/engine-county-offer-classes.json')).datasets;                  // ENGINE's county-map review: clean / window / blocked per dataset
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
  for (const f of ['supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261213000300_blocked_story_views_sync.sql']) {
    const text = read(f);
    assert.ok(text.includes(REC.file) && text.includes(REC.sha256.slice(0, 12)), `${f} does not name ${REC.file}`);
  }
  assert.ok(read('assets/app-catalog.js').includes(REC.sha256.slice(0, 12)), 'the app catalog block does not name the list');
});

test('v4 (Ryan 12-15): every county map ENGINE does not block is offered, window-dependent ones too (the render preflight stops a bad window); one state only where ENGINE passes it: the connector, the server and public catalogs, the app and the database agree', () => {
  const pub = {}; vm.runInNewContext(read('assets/app-catalog-data.js'), { window: pub });
  const app = {}; vm.runInNewContext(read('assets/app-catalog.js'), { window: app, document: undefined });
  const P = pub.ryagramCatalogData.entries;
  const norm = (o) => Object.fromEntries(Object.keys(o).sort().map((k) => [k, [...o[k]].sort()]));
  assert.deepEqual(norm(OFFERS), norm(block), 'the offers are ENGINE\'s list as it is');
  assert.deepEqual(norm(BLOCKED_VIEWS), norm(block), 'blocked_views.ts is ENGINE\'s list');
  const kinds = { clean: 0, window: 0, blocked: 0, stateNot: 0 };
  for (const [d, c] of Object.entries(CLASSES)) {
    const blocked = BLOCKED_VIEWS[d] || [];
    kinds[c.map]++;
    const server = CATALOG.find((e) => e.id === d), site = P.find((e) => e.id === d);
    if (c.map === 'blocked') assert.ok(blocked.includes('map'), `${d}: ENGINE blocks this map`);
    if (blocked.includes('map_state')) kinds.stateNot++;
    if (!blocked.includes('map')) {
      if (server) assert.ok(server.film_types.includes('map'), `${d}: the server catalog offers its map (${c.map})`);
      if (site) assert.ok(site.views.includes('map'), `${d}: the public catalog offers its map (${c.map})`);
      assert.ok(!((app.ryagramCatalog.MEASURED.blocked[d] || {}).map), `${d}: the app has no reason against its map`);
    } else {
      if (server) assert.ok(!server.film_types.includes('map'), `${d}: the server catalog must not offer its map`);
      if (site) assert.ok(!site.views.includes('map'), `${d}: the public catalog must not offer its map`);
      assert.match((app.ryagramCatalog.MEASURED.blocked[d] || {}).map || '', /^[a-z]/, `${d}: the app says why the map is not offered`);
    }
  }
  assert.ok(kinds.clean > 0 && kinds.window > 0 && kinds.blocked > 0 && kinds.stateNot > 0, 'the review has all four kinds: ' + JSON.stringify(kinds));
  // the permits map: ENGINE's list does not block it, so it is offered (BUILDER's Map template draws it 2002 to 2024), here and in the database
  assert.ok(!block.bps_county_permits.includes('map') && !BLOCKED_VIEWS.bps_county_permits.includes('map'));
  assert.ok(CATALOG.find((e) => e.id === 'bps_county_permits').film_types.includes('map'));
  assert.ok(!(app.ryagramCatalog.MEASURED.blocked.bps_county_permits || {}).map);
  // ENGINE's own blocked maps carry a plain reason from the reasons file, not the generic one
  assert.match(app.ryagramCatalog.MEASURED.blocked.county_population_2010s.map, /too slowly/);
  assert.doesNotMatch(app.ryagramCatalog.MEASURED.blocked.cbp_utilities_share.map, /do not pass it yet/);
  // a one-state block is not a film the app offers: map_state never reaches the app's blocked films
  for (const o of Object.values(app.ryagramCatalog.MEASURED.blocked)) assert.ok(!('map_state' in o));
  const sql = read('supabase/migrations/20261213000300_blocked_story_views_sync.sql');
  assert.ok(!sql.includes("('bps_county_permits', 'map')"), 'the database refuses only what ENGINE\'s list says fails in every window');
  assert.ok(sql.includes("('cbp_utilities_share', 'map')") && sql.includes("('cbp_county_establishments', 'map_state')"));
});

test('the database sync migration is the list, once each, in one idempotent statement that inserts what is new and deletes what ENGINE cleared', () => {
  const sql = read('supabase/migrations/20261213000300_blocked_story_views_sync.sql');
  const rows = [...sql.matchAll(/^    \('([a-z0-9_]+)', '([a-z_]+)'\)/gm)].map((m) => `${m[1]}|${m[2]}`);
  const want = Object.entries(block).flatMap(([d, vs]) => vs.map((v) => `${d}|${v}`));
  assert.deepEqual(rows, want, 'the rows are the list, in the list\'s order');
  assert.equal(new Set(rows).size, rows.length);
  assert.match(sql, /^begin;$/m); assert.match(sql, /^commit;$/m);
  assert.match(sql.trimEnd(), /select ryagram_private\.gate_apply\(\);[^\n]*\n\ncommit;$/, 'ends with the gate like every migration after the waiting list');
  assert.match(sql, /delete from ryagram_private\.blocked_story_views b\s+where not exists/);
  assert.match(sql, /create or replace function ryagram_private\.blocked_view_in\(p_story jsonb\) returns text/);
  assert.match(sql, /b\.view = 'map_state' and c ->> 'view' = 'map' and coalesce\(c #>> '\{settings,extent,state\}', ''\) <> ''/, 'map_state blocks a map clip that names a state');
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
  const rows = (...r) => '| dataset | map | state | us3 | usfull | fl3 | flfull |\n|---|---|---|---|---|---|---|\n' + r.join('\n');
  const badReview = {
    'a review with no table': 'nothing here',
    'a class ENGINE does not use': rows('| bps_county_permits | maybe | clean | ok | ok | ok | ok |'),
    'a dataset in the table twice': rows('| bps_county_permits | clean | clean | ok | ok | ok | ok |', '| bps_county_permits | window | window | ok | ok | ok | ok |'),
  };
  for (const [what, text] of Object.entries(badReview)) {
    const f = path.join(tmp, `review-${n++}.md`); fs.writeFileSync(f, text);
    const r = run(['--check', '--review', f]);
    assert.equal(r.status, 2, `${what}: ${r.stdout}${r.stderr}`);
    assert.match(r.stderr, /^REFUSED: /m, what);
  }
});

test('a changed list shows up as exactly the files built from it: add a map block ENGINE did not have and every engine-free file says so', () => {
  const back = { ...block, cbp_wholesale_share: ['map'] };           // a county map the review calls clean
  const r = run(['--check', '--list', listFile('v4-with-more.json', back)]);
  assert.equal(r.status, 1, r.stdout + r.stderr);
  assert.match(r.stderr, /note: cbp_wholesale_share: the block list blocks the map but the review says it is clean/);
  assert.deepEqual(differs(r), ['assets/app-catalog.js', 'supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261213000300_blocked_story_views_sync.sql', 'tools/data/engine-catalog-block-list-1123.json', 'tools/data/engine-catalog-block-list.source.json', 'tools/data/engine-catalog-offers.json']);
  // ENGINE's own file again (the same text with CRLF or a trailing newline) changes nothing: the committed copy keeps LF and no trailing newline, and the record's hash is of that text
  const text = fs.readFileSync(path.join(root, 'tools', 'data', 'engine-catalog-block-list-1123.json'), 'utf8').replace(/\r\n/g, '\n').replace(/\n+$/, '');
  fs.mkdirSync(path.join(tmp, 'again'), { recursive: true });
  const f = path.join(tmp, 'again', REC.file); fs.writeFileSync(f, text.replace(/\n/g, '\r\n') + '\r\n');
  const same = run(['--check', '--list', f]);
  assert.equal(same.status, 0, same.stdout + same.stderr);
});

test('the county switch: the default offers every county map ENGINE\'s list does not block (Ryan 12-15); --county-offer clean offers only what passed in both windows', () => {
  assert.equal(run(['--check']).status, 0, 'the committed files are the default');
  const r = run(['--check', '--county-offer', 'clean']);
  assert.equal(r.status, 1, r.stdout + r.stderr);
  assert.deepEqual(differs(r), ['assets/app-catalog.js', 'supabase/functions/_shared/blocked_views.ts', 'tools/data/engine-catalog-offers.json']);
  const w = Object.entries(CLASSES).filter(([d, c]) => c.map === 'window' && !(block[d] || []).includes('map')).map(([d]) => d);
  assert.ok(w.length > 10 && w.every((d) => !OFFERS[d] || !OFFERS[d].includes('map')), 'the default does not block a window-dependent map');
});

test('the review table is read as ENGINE wrote it: the classes file holds one row per dataset and the record names the review file and its hash', () => {
  const doc = JSON.parse(read('tools/data/engine-county-offer-classes.json'));
  assert.match(doc.source.file, /^ENGINE-COUNTY-MAP-REVIEW-.+\.md$/);
  assert.match(doc.source.sha256, /^[0-9a-f]{64}$/);
  for (const [d, c] of Object.entries(doc.datasets)) { assert.match(d, /^[a-z0-9_]+$/); for (const k of ['map', 'state']) assert.ok(['clean', 'window', 'blocked'].includes(c[k]), `${d}.${k}`); }
  const review = path.join(os.homedir(), 'Ryagram-logs', 'proposals', doc.source.file);
  if (fs.existsSync(review)) {
    const r = run(['--check', '--review', review]);
    assert.equal(r.status, 0, 'ENGINE\'s review is not what the committed classes were read from: ' + r.stdout + r.stderr);
  }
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
  const keep = ['tools/gen-block-list.py', 'tools/data/engine-catalog-block-list-1123.json', 'tools/data/engine-catalog-block-list.source.json', 'tools/data/engine-catalog-block-reasons.json', 'tools/data/engine-catalog-offers.json', 'tools/data/engine-county-offer-classes.json',
    'supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261213000300_blocked_story_views_sync.sql', 'assets/app-catalog.js'];
  for (const f of keep) { fs.mkdirSync(path.dirname(path.join(dir, f)), { recursive: true }); fs.copyFileSync(path.join(root, f), path.join(dir, f)); }
  const crlf = (f) => fs.readFileSync(path.join(dir, f)).includes('\r\n');
  const was = { app: crlf('assets/app-catalog.js'), ts: crlf('supabase/functions/_shared/blocked_views.ts') };
  const v4 = { ...block, cbp_retail_share_state: [...block.cbp_retail_share_state, 'map'] };
  const f = path.join(tmp, 'ENGINE-CATALOG-BLOCK-LIST-1215-v4.json'); fs.writeFileSync(f, JSON.stringify(v4, null, 1) + '\n');
  const go = (args) => spawnSync(python, ['-B', path.join(dir, 'tools', 'gen-block-list.py'), ...args], { encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1', RYAGRAM_ENGINE_REPO: '' } });
  const one = go(['--list', f]);
  assert.equal(one.status, 0, one.stdout + one.stderr);
  assert.deepEqual([...one.stdout.matchAll(/^wrote (.+)$/gm)].map((m) => m[1]).sort(), ['assets/app-catalog.js', 'supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261213000300_blocked_story_views_sync.sql', 'tools/data/engine-catalog-block-list-1123.json', 'tools/data/engine-catalog-block-list.source.json', 'tools/data/engine-catalog-offers.json']);
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir, 'tools/data/engine-catalog-block-list-1123.json'), 'utf8')), v4);
  assert.equal(JSON.parse(fs.readFileSync(path.join(dir, 'tools/data/engine-catalog-block-list.source.json'), 'utf8')).file, 'ENGINE-CATALOG-BLOCK-LIST-1215-v4.json');
  assert.equal(crlf('assets/app-catalog.js'), was.app, 'the app catalog keeps its line endings');
  assert.equal(crlf('supabase/functions/_shared/blocked_views.ts'), was.ts);
  const ts = fs.readFileSync(path.join(dir, 'supabase/functions/_shared/blocked_views.ts'), 'utf8');
  assert.match(ts, /"bps_county_permits": \["bars", "paired", "panel", "shares"\]/);      // ENGINE's list as it is: the permits map is not on it
  assert.match(ts, /"cbp_retail_share_state": \["bars", "map", "paired", "panel"\]/);
  assert.match(fs.readFileSync(path.join(dir, 'assets/app-catalog.js'), 'utf8'), /cbp_retail_share_state: \{ bars: '[^']+', map: 'the engine\\u2019s own checks do not pass it yet/);
  assert.match(fs.readFileSync(path.join(dir, 'supabase/migrations/20261213000300_blocked_story_views_sync.sql'), 'utf8'), /\('cbp_retail_share_state', 'map'\)/);
  const two = go(['--list', f]);
  assert.equal(two.status, 0, two.stdout + two.stderr);
  assert.doesNotMatch(two.stdout, /^wrote /m, 'the second run changes nothing');
  assert.equal(go(['--check']).status, 0, 'and the files are what the committed list makes');
});

test('with an engine checkout: a new list changes the catalog files, and a catalog that does not regenerate from the CURRENT list is refused before anything is written', { skip: !process.env.RYAGRAM_ENGINE_REPO && 'RYAGRAM_ENGINE_REPO is not set: SKIPPED, not passed' }, () => {
  const scratch = process.env.RYAGRAM_BLOCK_SCRATCH || tmp;
  const back = { ...block, cbp_wholesale_share: ['map'], cbp_retail_share_state: [...block.cbp_retail_share_state, 'line'] };
  const r = run(['--check', '--list', listFile('v4-engine.json', back), '--engine-repo', process.env.RYAGRAM_ENGINE_REPO, '--scratch', scratch]);
  assert.equal(r.status, 1, r.stdout + r.stderr);
  assert.ok(differs(r).includes('assets/app-catalog-data.js') && differs(r).includes('supabase/functions/_shared/catalog_data.ts'), r.stdout);
  assert.ok(!differs(r).includes('supabase/catalog_sources_seed.sql'), 'a block list does not change the sources seed');
  const empty = path.join(tmp, 'empty-setup.ps1'); fs.writeFileSync(empty, "$UpdateCandidates = [ordered]" + String.fromCharCode(64) + "{\n}\n");
  const refused = run(['--check', '--engine-repo', process.env.RYAGRAM_ENGINE_REPO, '--scratch', scratch, '--setup', empty]);
  assert.equal(refused.status, 2, refused.stdout + refused.stderr);
  assert.match(refused.stderr, /does not regenerate byte for byte from the CURRENT list, so nothing was written/);
});

test('the two ENGINE statements about the same films (the block list and the county-map review) may differ: every difference is a note, the stricter one wins, and nothing is refused', () => {
  const noUtil = { ...block }; delete noUtil.cbp_utilities_share;
  const r1 = run(['--check', '--list', listFile('no-utilities.json', noUtil)]);
  assert.match(r1.stderr, /note: cbp_utilities_share: the review blocks the map but the block list does not name it/);
  const r2 = run(['--check', '--list', listFile('state-clean.json', { ...block, cbp_wholesale_share: ['map_state'] })]);
  assert.match(r2.stderr, /note: cbp_wholesale_share: the block list names map_state but the review says one state is clean/);
  const r3 = run(['--check', '--list', listFile('state-unknown.json', { ...block, fdic_branches: ['map_state'] })]);
  assert.match(r3.stderr, /note: fdic_branches: map_state is on the block list but the review does not list the dataset/);
  const noState = { ...block }; noState.cbp_finance_employment = block.cbp_finance_employment.filter((v) => v !== 'map_state'); if (!noState.cbp_finance_employment.length) delete noState.cbp_finance_employment;
  const r4 = run(['--check', '--list', listFile('no-map-state.json', noState)]);
  assert.match(r4.stderr, /note: cbp_finance_employment: the review blocks one state but the block list does not name map_state/);
  for (const r of [r1, r2, r3, r4]) assert.equal(r.status, 1, 'a changed list is a drift, not a refusal: ' + r.stderr);
  // the committed pair (list and review) has exactly the one difference ENGINE left in v4: the grocery map is on the list and the review calls it window-dependent
  const own = run(['--check']);
  assert.equal([...own.stderr.matchAll(/^note: /gm)].length, 1, own.stderr);
  assert.match(own.stderr, /note: cbp_county_grocery: the block list blocks the map but the review says it is window/);
});

test('a changed review shows up as exactly the files built from it: one county map moved from clean to window-dependent', () => {
  const rows = Object.entries(CLASSES).map(([d, c]) => `| ${d} | ${d === 'cbp_wholesale_share' ? 'window' : c.map} | ${c.state} | ok | ok | ok | ok |`);
  const f = path.join(tmp, 'ENGINE-COUNTY-MAP-REVIEW-test.md');
  fs.writeFileSync(f, '| dataset | map | state | us3 | usfull | fl3 | flfull |\n|---|---|---|---|---|---|---|\n' + rows.join('\n') + '\n');
  const r = run(['--check', '--review', f]);
  assert.equal(r.status, 1, r.stdout + r.stderr);
  // in the default (list) mode a review that only moves a class changes the classes record and the header line of blocked_views.ts (which names the review's hash), not what is offered
  assert.deepEqual(differs(r), ['supabase/functions/_shared/blocked_views.ts', 'tools/data/engine-county-offer-classes.json']);
});

test('--county-offer clean (Ryan\'s earlier reading) writes what it says: a window-dependent map is not offered and says why, one state is not offered where it did not pass cleanly', () => {
  const dir = fs.mkdtempSync(path.join(tmp, 'repo-clean-'));
  const keep = ['tools/gen-block-list.py', 'tools/data/engine-catalog-block-list-1123.json', 'tools/data/engine-catalog-block-list.source.json', 'tools/data/engine-catalog-block-reasons.json', 'tools/data/engine-catalog-offers.json', 'tools/data/engine-county-offer-classes.json',
    'supabase/functions/_shared/blocked_views.ts', 'supabase/migrations/20261213000300_blocked_story_views_sync.sql', 'assets/app-catalog.js'];
  for (const f of keep) { fs.mkdirSync(path.dirname(path.join(dir, f)), { recursive: true }); fs.copyFileSync(path.join(root, f), path.join(dir, f)); }
  const r = spawnSync(python, ['-B', path.join(dir, 'tools', 'gen-block-list.py'), '--county-offer', 'clean'], { encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1', RYAGRAM_ENGINE_REPO: '' } });
  assert.equal(r.status, 0, r.stdout + r.stderr);
  const ts = fs.readFileSync(path.join(dir, 'supabase/functions/_shared/blocked_views.ts'), 'utf8');
  const app = fs.readFileSync(path.join(dir, 'assets/app-catalog.js'), 'utf8');
  const win = Object.entries(CLASSES).filter(([d, c]) => c.map === 'window' && !(block[d] || []).includes('map')).map(([d]) => d);
  assert.ok(win.length > 10);
  for (const d of win) assert.match(ts, new RegExp(`"${d}": \\[[^\\]]*"map"`), `${d}: a window-dependent map is not offered`);
  assert.match(app, /bea_cainc1_county_income_index: \{[^}]*map: 'the engine\\u2019s checks pass it only for some time spans/, 'and the app says why');
  const state = Object.entries(CLASSES).filter(([d, c]) => c.map === 'clean' && c.state !== 'clean' && !(block[d] || []).includes('map_state')).map(([d]) => d);
  assert.ok(state.length > 0, 'the review has a county map that is clean while its one state is not');
  for (const d of state) assert.match(ts, new RegExp(`"${d}": \\[[^\\]]*"map_state"`), `${d}: one state is not offered where it did not pass cleanly`);
  assert.doesNotMatch(app, /map_state/, 'map_state never reaches the app');
});
