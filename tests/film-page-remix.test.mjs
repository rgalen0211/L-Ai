// "See this for your county?" on a PUBLISHED film (GEO 12-15 asked; CONNECT 12-15, same-source rule Ryan 12-15): the film-page function hands the page a `remix` block when, and only when, the film is
// made from public data AND its dataset and the places file come from the same source (BEA with BEA, never Census with BEA). The sample films carry the block by hand; before this a published film had none.
// Tested here: the rule (remixOf), the live table against the catalog's own records, what publishing stores, what a visitor's GET returns (the block beside the summary, re-checked on every read).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { handle } from '../supabase/functions/film-page/page.ts';
import { REMIX_DATA, remixFromSummary, remixOf } from '../supabase/functions/film-page/remix.ts';

const RECEIPT = JSON.parse(fs.readFileSync(new URL('./fixtures/film/receipt-obesity.json', import.meta.url), 'utf8'));
const story = (...datasets) => ({ schema: 1, engine: 'sequence', name: 't', sequence: { clips: [
  { kind: 'title', id: 'open', headline: 'x', subhead: 'y' }, ...datasets.map((d, i) => ({ kind: 'render', id: `c${i}`, dataset: d, view: 'map', start: '2010', end: '2020' }))] } });
const BLOCK = { version: 1, public: true, kind: 'county', film_ref: 'county-population', places: 'county-population' };
// the rule's own table for the tests: one places file made by BEA, and datasets made by BEA and by the Census Bureau
const DATA = {
  places: { 'county-population': 'bea', 'county-other': 'census' },
  datasets: {
    bea_pop: { places: 'county-population', source: 'bea' }, bea_pop_two: { places: 'county-population', source: 'bea' },
    census_pop: { places: 'county-population', source: 'census' }, census_other: { places: 'county-other', source: 'census' },
    bea_other: { places: 'county-other', source: 'bea' }, bea_nofile: { places: 'county-nowhere', source: 'bea' },
  },
};

test('the rule: a dataset and its places file must come from the same source, and the block is the sample film\'s block', () => {
  const stored = remixOf(story('bea_pop'), false, DATA);
  assert.deepEqual(stored, { ...BLOCK, from: ['bea_pop'] });
  assert.deepEqual(remixOf(story('bea_pop_two', 'bea_pop'), false, DATA), { ...BLOCK, from: ['bea_pop', 'bea_pop_two'] }, 'two BEA datasets share the one BEA file');
  assert.equal(remixOf(story('census_pop'), false, DATA), null, 'Census with a BEA places file: no');
  assert.equal(remixOf(story('bea_pop', 'census_pop'), false, DATA), null, 'one Census clip spoils the film');
  assert.deepEqual(remixOf(story('census_other'), false, DATA), { ...BLOCK, film_ref: 'county-other', places: 'county-other', from: ['census_other'] }, 'Census with a Census file: yes (the rule is sameness, not BEA)');
  assert.equal(remixOf(story('bea_other'), false, DATA), null, 'BEA with a Census file: no');
  assert.equal(remixOf(story('bea_nofile'), false, DATA), null, 'a places file the table does not know: no');
  assert.equal(remixOf(story('bea_pop', 'census_other'), false, DATA), null, 'two different places files: no');
  assert.equal(remixOf(story('bea_pop'), true, DATA), null, 'a film from an upload never gets it, whatever the story says');
  for (const bad of ['constructor', '__proto__', 'toString', '', undefined, 7, null]) assert.equal(remixOf(story(bad), false, DATA), null, String(bad));
  for (const junk of [null, undefined, 'x', 3, [], {}, { sequence: null }, { sequence: { clips: 'no' } }, { sequence: { clips: [] } }, { sequence: { clips: [null, 4, 'x'] } }, story()]) assert.equal(remixOf(junk, false, DATA), null);
  assert.equal(remixOf({ sequence: { clips: [{ kind: 'title', dataset: 'bea_pop' }] } }, false, DATA), null, 'a clip that draws nothing does not count');
});

test('the live table: each dataset\'s source tag is what the catalog says, the places file\'s tag is what its provenance says, and no Census film gets a BEA file', () => {
  const info = JSON.parse(fs.readFileSync(new URL('../supabase/functions/_shared/dataset-info.json', import.meta.url), 'utf8'));
  const recs = Object.fromEntries(info.datasets.map((r) => [r.id, r]));
  for (const [id, d] of Object.entries(REMIX_DATA.datasets)) {
    const src = String((recs[id] || {}).source || '');
    assert.ok(src, `${id} is a catalog dataset`);
    assert.equal(d.source, /Bureau of Economic Analysis/.test(src) ? 'bea' : /Census Bureau/.test(src) ? 'census' : '?', `${id}: the tag is the catalog's source (${src})`);
    assert.match(d.places, /^[a-z0-9-]{1,40}$/, 'the page only accepts a file name of this shape');
    assert.ok(Object.hasOwn(REMIX_DATA.places, d.places), `${id}: its places file is one the table knows`);
  }
  // who qualifies is exactly: its source equals its places file's source
  for (const [id, d] of Object.entries(REMIX_DATA.datasets)) {
    const ok = REMIX_DATA.places[d.places] === d.source;
    const r = remixOf(story(id), false);
    assert.equal(r !== null, ok, `${id}: ${d.source} dataset with the ${REMIX_DATA.places[d.places]} file`);
    if (ok) assert.deepEqual(r, { ...BLOCK, film_ref: d.places, places: d.places, from: [id] });
  }
  for (const id of ['county_population_1990s', 'county_population_2000s', 'county_population_2010s', 'county_population_2020s']) {
    assert.equal(REMIX_DATA.datasets[id].source, 'census', `${id} is Census intercensal`);
    assert.equal(remixOf(story(id), false), null, `${id}: a Census film does not get the BEA county file`);
  }
  const prov = new URL('../film/remix/county-population.PROVENANCE.txt', import.meta.url);
  if (fs.existsSync(prov)) assert.equal(REMIX_DATA.places['county-population'], /BEA CAINC1/.test(fs.readFileSync(prov, 'utf8')) ? 'bea' : '?', 'the file\'s source is what its provenance says');
  const sample = new URL('../film/samples/county-population.json', import.meta.url);
  if (fs.existsSync(sample)) assert.deepEqual(JSON.parse(fs.readFileSync(sample, 'utf8')).remix, BLOCK, 'the sample film\'s own block, field for field');
  for (const f of Object.keys(REMIX_DATA.places)) {
    const places = new URL(`../film/remix/${f}.json`, import.meta.url);
    if (fs.existsSync(places)) assert.ok(JSON.parse(fs.readFileSync(places, 'utf8')).states.length > 0, `${f}.json lists states`);
  }
});

test('what is read back from a stored summary is checked again with today\'s rule and rebuilt from the known file name, never copied', () => {
  const ok = { uploaded_data: false, remix: { ...BLOCK, from: ['bea_pop'] } };
  assert.deepEqual(remixFromSummary(ok, DATA), BLOCK);
  assert.deepEqual(remixFromSummary({ uploaded_data: false, remix: { ...BLOCK, from: ['bea_pop'], film_ref: 'anything-else', junk: '<script>' } }, DATA), BLOCK, 'film_ref and extra keys are not copied');
  const r = (over) => ({ uploaded_data: false, remix: { ...BLOCK, from: ['bea_pop'], ...over } });
  for (const bad of [
    { remix: { ...BLOCK, from: ['bea_pop'] } }, { uploaded_data: true, remix: { ...BLOCK, from: ['bea_pop'] } }, { uploaded_data: 'false', remix: { ...BLOCK, from: ['bea_pop'] } }, { uploaded_data: false },
    r({ version: 2 }), r({ public: false }), r({ public: 'true' }), r({ kind: 'state' }), r({ places: '../county-population' }), r({ places: 'county-other' }), r({ places: undefined }),
    r({ from: undefined }), r({ from: [] }), r({ from: 'bea_pop' }), r({ from: ['census_pop'] }), r({ from: ['bea_pop', 'census_pop'] }), r({ from: ['bea_other'] }), r({ from: ['nobody'] }), r({ from: ['constructor'] }),
    { uploaded_data: false, remix: 'yes' }, null, undefined, 'x', 4, []]) assert.equal(remixFromSummary(bad, DATA), null, JSON.stringify(bad));
});

// ---- through the function ------------------------------------------------------------------
const OWNER = '00000000-0000-4000-8000-000000000001';
const V = '11111111-1111-4111-8111-111111111111';
const SLUG = 'AbCdEfGhIjKlMnOpQrStUv';
function world({ st = story('bea_pop'), uploaded = false, stored } = {}) {
  const published = [];
  return {
    published,
    deps: {
      allowedOrigins: ['https://uselai.com'], siteUrl: 'https://uselai.com', remixData: DATA,
      verifyUser: async (jwt) => (jwt === 'good' ? { id: OWNER } : null),
      publishContext: async () => ({ project_title: 'Population', story: st, uploaded_data: uploaded, receipt_path: 'r.json', slug: null }),
      readFile: async () => JSON.stringify(RECEIPT),
      publish: async (owner, versionId, title, summary, confirmed) => { published.push({ summary, confirmed }); return SLUG; },
      publicFilm: async (slug) => (slug === SLUG ? { title: 'Population', summary: stored ?? published.at(-1)?.summary ?? {}, published_at: '2026-12-15T00:00:00Z', video_path: 'v.mp4', thumb_path: 't.jpg' } : null),
      signedUrl: async (path) => `https://x.supabase.co/sign/${path}`,
    },
  };
}
const get = (deps) => handle(new Request(`https://x.supabase.co/functions/v1/film-page?s=${SLUG}`, { headers: { origin: 'https://uselai.com' } }), deps);
const post = (deps, body = { version_id: V }) => handle(new Request('https://x.supabase.co/functions/v1/film-page', { method: 'POST', body: JSON.stringify(body),
  headers: { origin: 'https://uselai.com', authorization: 'Bearer good', 'content-type': 'application/json' } }), deps);

test('publishing a film whose data and places file are both BEA stores the block with its summary, and the visitor gets it beside the summary (the page\'s own contract)', async () => {
  const w = world();
  assert.equal((await post(w.deps)).status, 200);
  assert.deepEqual(w.published[0].summary.remix, { ...BLOCK, from: ['bea_pop'] });
  assert.equal(w.published[0].summary.uploaded_data, false);
  const page = await (await get(w.deps)).json();
  assert.deepEqual(page.remix, BLOCK, 'page.remix is what assets/film-remix.js reads, and carries no "from"');
  assert.ok(!('remix' in page.summary), 'the summary the page shows has no block inside it');
  assert.equal(page.summary.uploaded_data, false, 'and its uploaded_data is the explicit false the page requires');
  assert.equal(page.title, 'Population');
});

test('every other film is as it was: no block stored, none returned (a Census film, a mixed film, an upload, a film with no file)', async () => {
  for (const [what, opts] of [['a Census film with the BEA file', { st: story('census_pop') }], ['a film with no places file', { st: story('state_obesity_fastfood') }], ['a mixed film', { st: story('bea_pop', 'census_pop') }]]) {
    const w = world(opts);
    assert.equal((await post(w.deps)).status, 200, what);
    assert.ok(!('remix' in w.published[0].summary), what);
    assert.ok(!('remix' in (await (await get(w.deps)).json())), what);
  }
  const up = world({ uploaded: true });
  assert.equal((await post(up.deps, { version_id: V, confirm_uploaded: true })).status, 200);
  assert.ok(!('remix' in up.published[0].summary), 'an uploaded film');
  assert.ok(!('remix' in (await (await get(up.deps)).json())));
  // and with the real table nothing published today qualifies: the catalog has no BEA county population dataset yet
  const real = world({ st: story('county_population_2010s') }); delete real.deps.remixData;
  assert.equal((await post(real.deps)).status, 200);
  assert.ok(!('remix' in real.published[0].summary), 'a Census county population film gets no block today');
});

test('a stored summary is not trusted on read: a block on a film that says its data was uploaded, with a Census dataset, or with another file, is dropped', async () => {
  for (const [what, stored] of [['uploaded', { uploaded_data: true, remix: { ...BLOCK, from: ['bea_pop'] } }], ['no explicit false', { remix: { ...BLOCK, from: ['bea_pop'] } }],
                                ['another file', { uploaded_data: false, remix: { ...BLOCK, from: ['bea_pop'], places: 'county-other' } }], ['a path', { uploaded_data: false, remix: { ...BLOCK, from: ['bea_pop'], places: '../../x' } }],
                                ['a Census dataset behind it', { uploaded_data: false, remix: { ...BLOCK, from: ['census_pop'] } }], ['no datasets named', { uploaded_data: false, remix: BLOCK }]]) {
    const page = await (await get(world({ stored }).deps)).json();
    assert.ok(!('remix' in page), what);
    assert.ok(!('remix' in page.summary), `${what}: and the stray key is not passed on in the summary`);
  }
  const page = await (await get(world({ stored: { uploaded_data: false, remix: { ...BLOCK, from: ['bea_pop'], film_ref: 'x'.repeat(200) } } }).deps)).json();
  assert.deepEqual(page.remix, BLOCK, 'film_ref is rebuilt, never copied');
});
