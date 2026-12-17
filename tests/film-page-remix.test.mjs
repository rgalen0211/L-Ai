// "See this for your county?" on a PUBLISHED film (GEO 12-15 asked; CONNECT 12-15): the film-page function hands the page a `remix` block when, and only when, the film is made from
// public county population data. The sample films carry the block by hand; before this a published film had none, so the button never showed beyond the sample.
// Tested here: the rule (remixOf), what publishing stores, what a visitor's GET returns (the block beside the summary, re-checked on every read), and that the block is the sample's.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { handle } from '../supabase/functions/film-page/page.ts';
import { DATASET_SOURCE, PLACES_SOURCE, REMIX_PLACES, remixFromSummary, remixOf } from '../supabase/functions/film-page/remix.ts';

const RECEIPT = JSON.parse(fs.readFileSync(new URL('./fixtures/film/receipt-obesity.json', import.meta.url), 'utf8'));
const story = (...datasets) => ({ schema: 1, engine: 'sequence', name: 't', sequence: { clips: [
  { kind: 'title', id: 'open', headline: 'x', subhead: 'y' }, ...datasets.map((d, i) => ({ kind: 'render', id: `c${i}`, dataset: d, view: 'map', start: '2010', end: '2020' }))] } });
const BLOCK = { version: 1, public: true, kind: 'county', film_ref: 'county-population', places: 'county-population' };

test('the rule: only a film whose data comes from the places file\'s own source gets the block (BEA with BEA), and it is the sample film\'s block', () => {
  assert.deepEqual(Object.keys(REMIX_PLACES).sort(), ['bea_cainc1_county_income_index', 'county_population_1990s', 'county_population_2000s', 'county_population_2010s', 'county_population_2020s'], 'the datasets that share the county places file');
  assert.deepEqual(remixOf(story('bea_cainc1_county_income_index'), false), BLOCK, 'BEA data with the BEA places file');
  for (const id of ['county_population_1990s', 'county_population_2000s', 'county_population_2010s', 'county_population_2020s']) assert.equal(remixOf(story(id), false), null, `${id}: Census data is never compared with the BEA places file`);
  assert.equal(remixOf(story('bea_cainc1_county_income_index', 'county_population_2010s'), false), null, 'BEA and Census in one film: no block');
  assert.equal(remixOf(story('county_population_2010s', 'county_population_2020s'), false), null, 'two Census datasets: still none');
  assert.equal(remixOf(story('bea_cainc1_county_income_index'), true), null, 'a film from an upload never gets it, whatever the story says');
  assert.equal(remixOf(story('state_obesity_fastfood'), false), null, 'a film with no county file gets none');
  assert.equal(remixOf(story('bea_cainc1_county_income_index', 'state_obesity_fastfood'), false), null, 'one clip from a dataset with no file: the whole film gets none');
  for (const bad of ['constructor', '__proto__', 'toString', '', undefined, 7, null]) assert.equal(remixOf(story(bad), false), null, String(bad));
  for (const junk of [null, undefined, 'x', 3, [], {}, { sequence: null }, { sequence: { clips: 'no' } }, { sequence: { clips: [] } }, { sequence: { clips: [null, 4, 'x'] } }, story()]) assert.equal(remixOf(junk, false), null);
  assert.equal(remixOf({ sequence: { clips: [{ kind: 'title', dataset: 'county_population_2010s' }] } }, false), null, 'a clip that draws nothing does not count');
  const sample = new URL('../film/samples/county-population.json', import.meta.url);
  if (fs.existsSync(sample)) assert.deepEqual(JSON.parse(fs.readFileSync(sample, 'utf8')).remix, BLOCK, 'the sample film\'s own block, field for field');
  for (const f of new Set(Object.values(REMIX_PLACES))) {
    assert.match(f, /^[a-z0-9-]{1,40}$/, 'the page only accepts a file name of this shape');
    const places = new URL(`../film/remix/${f}.json`, import.meta.url);
    if (fs.existsSync(places)) assert.ok(JSON.parse(fs.readFileSync(places, 'utf8')).states.length > 0, `${f}.json lists states`);
  }
});

test('what is read back from a stored summary is rebuilt from the known file name, never copied', () => {
  const ok = { uploaded_data: false, remix_source: 'bea', remix: BLOCK };
  assert.deepEqual(remixFromSummary(ok), BLOCK);
  assert.deepEqual(remixFromSummary({ uploaded_data: false, remix_source: 'bea', remix: { ...BLOCK, film_ref: 'anything-else', junk: '<script>' } }), BLOCK, 'film_ref and extra keys are not copied');
  for (const bad of [
    { uploaded_data: false, remix: BLOCK }, { uploaded_data: false, remix_source: 'census', remix: BLOCK }, { uploaded_data: false, remix_source: 'BEA', remix: BLOCK }, { uploaded_data: false, remix_source: ['bea'], remix: BLOCK },
    { remix_source: 'bea', remix: BLOCK }, { remix_source: 'bea', uploaded_data: true, remix: BLOCK }, { remix_source: 'bea', uploaded_data: 'false', remix: BLOCK }, { uploaded_data: false },
    { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, version: 2 } }, { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, public: false } }, { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, public: 'true' } },
    { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, kind: 'state' } }, { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, places: '../county-population' } },
    { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, places: 'interstate-practice' } }, { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, places: undefined } },
    { remix_source: 'bea', uploaded_data: false, remix: 'yes' }, null, undefined, 'x', 4, []]) assert.equal(remixFromSummary(bad), null, JSON.stringify(bad));
});

// ---- through the function ------------------------------------------------------------------
const OWNER = '00000000-0000-4000-8000-000000000001';
const V = '11111111-1111-4111-8111-111111111111';
const SLUG = 'AbCdEfGhIjKlMnOpQrStUv';
function world({ st = story('bea_cainc1_county_income_index'), uploaded = false, stored } = {}) {
  const published = [];
  return {
    published,
    deps: {
      allowedOrigins: ['https://uselai.com'], siteUrl: 'https://uselai.com',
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

test('publishing a county population film stores the block with its summary, and the visitor gets it beside the summary (the page\'s own contract)', async () => {
  const w = world();
  assert.equal((await post(w.deps)).status, 200);
  assert.deepEqual(w.published[0].summary.remix, BLOCK);
  assert.equal(w.published[0].summary.remix_source, 'bea', 'the source of the places file is stored beside the block');
  assert.equal(w.published[0].summary.uploaded_data, false);
  const page = await (await get(w.deps)).json();
  assert.deepEqual(page.remix, BLOCK, 'page.remix is what assets/film-remix.js reads');
  assert.ok(!('remix' in page.summary), 'the summary the page shows has no block inside it');
  assert.ok(!('remix_source' in page.summary), 'and no source stamp');
  assert.equal(page.summary.uploaded_data, false, 'and its uploaded_data is the explicit false the page requires');
  assert.equal(page.title, 'Population');
});

test('every other film is as it was: no block stored, none returned', async () => {
  for (const [what, opts] of [['a film with no county file', { st: story('state_obesity_fastfood') }], ['a film of mixed data', { st: story('bea_cainc1_county_income_index', 'state_obesity_fastfood') }], ['a Census county population film', { st: story('county_population_2010s') }]]) {
    const w = world(opts);
    assert.equal((await post(w.deps)).status, 200, what);
    assert.ok(!('remix' in w.published[0].summary), what);
    assert.ok(!('remix' in (await (await get(w.deps)).json())), what);
  }
  const up = world({ uploaded: true });
  assert.equal((await post(up.deps, { version_id: V, confirm_uploaded: true })).status, 200);
  assert.ok(!('remix' in up.published[0].summary), 'an uploaded film');
  assert.ok(!('remix' in (await (await get(up.deps)).json())));
});

test('a stored summary is not trusted on read: a block on a film that says its data was uploaded, or with another file, is dropped', async () => {
  for (const [what, stored] of [['uploaded', { remix_source: 'bea', uploaded_data: true, remix: BLOCK }], ['no explicit false', { remix_source: 'bea', remix: BLOCK }], ['another file', { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, places: 'interstate-practice' } }],
                                ['a path', { remix_source: 'bea', uploaded_data: false, remix: { ...BLOCK, places: '../../x' } }]]) {
    const page = await (await get(world({ stored }).deps)).json();
    assert.ok(!('remix' in page), what);
    assert.ok(!('remix' in page.summary), `${what}: and the stray key is not passed on in the summary`);
  }
  const page = await (await get(world({ stored: { uploaded_data: false, remix_source: 'bea', remix: { ...BLOCK, film_ref: 'x'.repeat(200) } } }).deps)).json();
  assert.deepEqual(page.remix, BLOCK, 'film_ref is rebuilt, never copied');
});

test('the source tables match the catalog and the places file, so the BEA with BEA rule cannot drift from what the data really is', () => {
  const seed = fs.readFileSync(new URL('../supabase/catalog_sources_seed.sql', import.meta.url), 'utf8');
  assert.deepEqual(Object.keys(DATASET_SOURCE).sort(), Object.keys(REMIX_PLACES).sort(), 'every listed dataset has a source');
  for (const [id, src] of Object.entries(DATASET_SOURCE)) {
    const row = seed.split('\n').find(l => l.includes(`('${id}',`));
    assert.ok(row, `${id} is in the catalog seed`);
    assert.ok(src === 'bea' ? /Bureau of Economic Analysis/.test(row) : /Census Bureau/.test(row), `${id}: the catalog publisher is ${src}`);
    assert.ok(!(src === 'bea' && /Census Bureau/.test(row.split("'")[5] || '')), `${id}: one publisher only`);
  }
  for (const [file, src] of Object.entries(PLACES_SOURCE)) {
    const f = new URL(`../film/remix/${file}.json`, import.meta.url);
    if (fs.existsSync(f)) { const line = JSON.parse(fs.readFileSync(f, 'utf8')).source_line; assert.ok(src === 'bea' ? /^Source: U\.S\. Bureau of Economic Analysis \(/.test(line) : /Census/.test(line), `${file}.json source_line says ${src}: ${line}`); }
  }
});
