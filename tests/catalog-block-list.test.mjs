// ENGINE's catalog block list (CC1 ruling 2026-11-23 09:24, part b): the (dataset, view) films the machine's own checks fail are never offered
// by the guided builder. The generator (tools/gen-catalog.py --block-list) drops them from film_types in supabase/functions/_shared/catalog_data.ts
// and from views in assets/app-catalog-data.js. The generated-file drift test is in tests/film-compile.test.mjs (it passes the committed copy).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';
import os from 'node:os';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';
import { CATALOG } from '../supabase/functions/_shared/catalog_data.ts';
import { handle } from '../supabase/functions/guided-builder/builder.ts';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');
const plain = x => JSON.parse(JSON.stringify(x));
const COPY = path.join(root, 'tools', 'data', 'engine-catalog-block-list-1123.json');
const REC = JSON.parse(read('tools/data/engine-catalog-block-list.source.json'));       // which ENGINE file the copy is: written by tools/gen-block-list.py, which also builds the generated files below
const ENGINE_FILE = process.env.ENGINE_BLOCK_LIST || path.join(os.homedir(), 'Ryagram-logs', 'proposals', REC.file);
const engine = JSON.parse(read('tools/data/engine-catalog-block-list-1123.json'));      // ENGINE's own list (v4: also the token map_state, one state of the U.S. map)
const enginePairs = Object.entries(engine).flatMap(([id, vs]) => vs.map(v => [id, v]));
const CLASSES = JSON.parse(read('tools/data/engine-county-offer-classes.json')).datasets;      // ENGINE's county-map review: clean, window or blocked per dataset
// what the catalog applies: ENGINE's list plus (Ryan 12-15) the county maps and one states that did not pass in BOTH windows (tools/gen-block-list.py --county-offer clean)
const block = JSON.parse(read('tools/data/engine-catalog-offers.json'));
const pairs = Object.entries(block).flatMap(([id, vs]) => vs.map(v => [id, v]));

const win = {};
vm.runInNewContext(read('assets/app-catalog-data.js'), { window: win });
const PUB = win.ryagramCatalogData;

// The sha256 of the copy is of the text with plain LF and no trailing newline (ENGINE's 09:55 correction); the record holds the one of ENGINE's file.
// The parsed list in canonical form (keys sorted, each view list sorted, python json.dumps spacing), exactly what tools/gen-catalog.py hashes; its first 12 hex digits are in both generated headers.
const canonical = o => '{' + Object.keys(o).sort().map(k => `${JSON.stringify(k)}: [${[...o[k]].sort().map(v => JSON.stringify(v)).join(', ')}]`).join(', ') + '}';
const sha = x => crypto.createHash('sha256').update(x).digest('hex');
const CANON_SHA256 = sha(canonical(block));
const SITE = pairs.filter(([, v]) => ['map', 'bars', 'line'].includes(v));

test('BLOCK LIST: the committed copy is the file its source record names (dataset and pair counts, sha256 of the LF text with no trailing newline) and names real catalog datasets', () => {
  assert.equal(Object.keys(engine).length, REC.datasets);
  assert.equal(enginePairs.length, REC.pairs);
  assert.equal(sha(read('tools/data/engine-catalog-block-list-1123.json').replace(/\r\n/g, '\n').replace(/\n+$/, '')), REC.sha256, 'the committed list is not the ENGINE file the record names (CRLF is read as LF)');
  // a dataset on the list with a bars block carries paired and panel too (the engine refuses both for every catalog dataset); v4's county entries name map or map_state only
  for (const [id, vs] of Object.entries(engine)) if (vs.includes('bars') || vs.includes('line')) for (const v of ['paired', 'panel']) assert.ok(vs.includes(v), `${id} must block ${v}`);
  for (const [id, v] of enginePairs) {
    assert.ok(CATALOG.some(e => e.id === id) || CLASSES[id], `${id} is neither in the server catalog nor in ENGINE's county-map review`);
    assert.ok(['map', 'bars', 'line', 'paired', 'panel', 'shares', 'map_state'].includes(v), `${id}: ${v}`);
  }
});

test('BLOCK LIST: the committed copy equals the ENGINE file its record names when that file is present (parsed JSON, not bytes)', t => {
  if (!fs.existsSync(ENGINE_FILE)) { t.skip(`ENGINE's file is not here (${ENGINE_FILE}): the committed copy is not compared`); return; }
  assert.deepEqual(plain(JSON.parse(fs.readFileSync(ENGINE_FILE, 'utf8'))), plain(engine), 'ENGINE changed its block list: run tools/gen-block-list.py --list <its file> --engine-repo <engine checkout>');
});

test('NO BLOCKED PAIR is offered, in either generated file; every unblocked film type of those datasets still is', () => {
  const blocked = new Set(pairs.map(([id, v]) => `${id}|${v}`));
  // the site only ever offers map, bars and line: the v2 pairs paired, panel and shares are in the list for the worker and the seed, never in film_types
  for (const e of CATALOG) for (const v of e.film_types) assert.ok(['map', 'bars', 'line'].includes(v), `${e.id} offers ${v}`);
  for (const [id, v] of pairs.filter(([, v]) => ['map', 'bars', 'line'].includes(v))) {
    if (!CATALOG.some(e => e.id === id)) continue;                                  // a dataset the pinned engine does not register (v4 names some): nothing to drop
    assert.ok(!CATALOG.find(e => e.id === id).film_types.includes(v), `server catalog still offers ${id} ${v}`);
    assert.ok(!PUB.entries.find(e => e.id === id)?.views.includes(v), `public catalog still offers ${id} ${v}`);
  }
  for (const e of CATALOG) for (const v of e.film_types) assert.ok(!blocked.has(`${e.id}|${v}`), `${e.id} ${v}`);
  for (const e of PUB.entries) for (const v of e.views) assert.ok(!blocked.has(`${e.id}|${v}`), `${e.id} ${v}`);
  // unblocked pairs stay: bps_county_permits keeps line; cbp_mining_share_state keeps bars and line; a dataset not on the list keeps all it had
  // (these datasets have all of map, bars and line in the engine's registry, so what is left is exactly what the list does not name)
  const left = id => ['map', 'bars', 'line'].filter(v => !(block[id] || []).includes(v));
  assert.deepEqual(plain(CATALOG.find(e => e.id === 'bps_county_permits').film_types), left('bps_county_permits'));
  assert.deepEqual(plain(CATALOG.find(e => e.id === 'cbp_mining_share_state').film_types), left('cbp_mining_share_state'));
  assert.deepEqual(plain(PUB.entries.find(e => e.id === 'bps_county_permits').views.filter(v => ['map', 'bars', 'line'].includes(v))), left('bps_county_permits'));
  const untouched = CATALOG.filter(e => !block[e.id] && e.status === 'usable');
  assert.ok(untouched.length >= 5);
  for (const e of untouched) assert.ok(e.film_types.length >= 1, e.id);
  assert.deepEqual(plain(CATALOG.find(e => e.id === 'state_obesity_fastfood').film_types), ['map', 'bars', 'line']);
  // a blocked dataset is never left with nothing to offer while it is usable
  for (const e of CATALOG) if (e.status === 'usable') assert.ok(e.film_types.length >= 1, `${e.id} is usable with no film type`);
});

test('THE GENERATED FILES name the block list (header: its parsed-canonical hash and the map/bars/line pairs it removes) and the counts agree', () => {
  const head = new RegExp(`block list \\(tools/data/engine-catalog-offers\\.json, sha ${CANON_SHA256.slice(0, 12)}\\): (\\d+) \\(dataset, view\\) pairs\\.`);
  const a = read('supabase/functions/_shared/catalog_data.ts').match(head), b = read('assets/app-catalog-data.js').match(head);
  assert.ok(a && b, 'both generated files name the offers list and its hash');
  assert.equal(a[1], b[1], 'the same number of pairs in both');
  assert.ok(Number(a[1]) > 0 && Number(a[1]) <= SITE.length, `the pairs it removes (${a[1]}) are some of the ${SITE.length} map/bars/line pairs of the offers (a pair the engine commit does not have is not removed)`);
  const films = list => list.filter(e => e.status === 'usable').reduce((n, e) => n + (e.film_types || e.views.filter(v => ['map', 'bars', 'line'].includes(v))).length, 0);
  assert.ok(films(CATALOG) > 0);
  assert.equal(films(CATALOG), films(PUB.entries), 'the server and the public catalog offer the same films');
});

// ---- the guided builder itself, in a vm, over the real function and the real catalog: the type step shows only what the catalog offers.
class El {
  constructor(tag, attrs, kids) { this.tag = tag; this.attrs = attrs || {}; this.kids = []; this.hidden = false; this.value = this.attrs.value ?? ''; this.append(...(kids || [])); }
  append(...xs) { for (const x of xs.flat(Infinity)) if (x != null && x !== false) this.kids.push(x); }
  replaceChildren(...xs) { this.kids = []; this.append(...xs); }
  addEventListener(n, f) { (this.on ||= {})[n] = f; }
  focus() {}
  set textContent(t) { this.kids = [String(t)]; }
  walk(f) { f(this); for (const k of this.kids) if (k instanceof El) k.walk(f); }
  all(f) { const out = []; this.walk(e => { if (f(e)) out.push(e); }); return out; }
  querySelector(sel) { return this.all(e => e.tag === sel)[0] || null; }
  text() { return this.kids.map(k => (k instanceof El ? k.text() : String(k))).join(''); }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, kids);

const ORIGIN = 'https://uselai.com';
const call = async body => (await handle(new Request('https://x.supabase.co/functions/v1/guided-builder', { method: 'POST',
  headers: { origin: ORIGIN, authorization: 'Bearer good', 'content-type': 'application/json' }, body: JSON.stringify(body) }),
  { allowedOrigins: [ORIGIN], verifyUser: async jwt => (jwt === 'good' ? { id: 'u1' } : null) })).json();
const data = { builderCatalog: () => call({ action: 'catalog' }), builderDescribe: id => call({ action: 'describe', dataset: id }), listLooks: async () => [] };

async function typeStepFor(datasetId, preset = {}) {
  const w = { ryagramBuilder: null };
  vm.runInNewContext(read('assets/app-builder.js'), { window: w, setTimeout, clearTimeout, location: {} });
  const { builderView } = w.ryagramBuilder.create({ h, data, busy: async f => f(), showError: () => {}, errorLine: () => h('p', {}) });
  const out = await builderView(() => {}, preset);
  const builder = out.flat(Infinity).find(e => e instanceof El && e.attrs.class === 'builder');
  const radio = () => builder.all(e => e.tag === 'input' && e.attrs.type === 'radio');
  const nextButton = () => builder.all(e => e.tag === 'button' && e.text() === 'Next')[0];
  const pick = radio().find(r => r.attrs.name === 'bd-dataset' && r.attrs.value === datasetId);
  assert.ok(pick, `${datasetId} is offered as a dataset`);
  pick.attrs.onchange();
  await new Promise(r => setTimeout(r, 20));
  for (let i = 0; i < 3; i++) nextButton().attrs.onclick();                   // dataset -> measure -> years -> film type
  assert.match(builder.all(e => e.tag === 'h2').map(e => e.text()).join('|'), /What kind of film\?/);
  return radio().filter(r => r.attrs.name === 'bd-type').map(r => r.attrs.value);
}

test('THE GUIDED BUILDER (assets/app-builder.js:256, the real function and the real catalog): a blocked type is not offered for a blocked dataset; an unblocked one still is', async () => {
  const left = id => ['map', 'bars', 'line'].filter(v => !(block[id] || []).includes(v));            // these datasets have all three in the registry: the step shows what the list leaves
  assert.deepEqual(await typeStepFor('bps_county_permits'), left('bps_county_permits'), 'Housing: what the list leaves');
  assert.deepEqual(await typeStepFor('cbp_mining_share_state'), left('cbp_mining_share_state'));
  assert.deepEqual(await typeStepFor('cbp_retail_share_state'), left('cbp_retail_share_state'));
  // the start page's Housing preset (a map) is not on offer either: the step opens with nothing chosen rather than a blocked film
  const types = await typeStepFor('cbp_county_grocery', { type: 'map' });
  assert.ok(!types.includes('map'));                                                        // blocked on ENGINE's list and window-dependent in the review
  // Ryan 12-15 evening: every county map ENGINE's list does not block is offered (the render preflight stops a bad window), so the Housing permits map is on offer again (BUILDER's Map template draws it 2002 to 2024)
  assert.ok((await typeStepFor('bps_county_permits')).includes('map'));
  // the builder lists only datasets that are usable today (on the worker's allowlist): the permits set is the one county dataset that is usable and offers a map
  const usableCounty = CATALOG.filter((e) => e.status === 'usable' && e.geography && /counties/.test(e.geography.id) && e.film_types.includes('map'));
  assert.deepEqual(usableCounty.map((e) => e.id), ['bps_county_permits'], 'a usable county dataset now offers a map: add it to this test');
  assert.deepEqual(await typeStepFor('state_obesity_fastfood'), ['map', 'bars', 'line'], 'CONTROL: a dataset not on the list keeps all three');
});
