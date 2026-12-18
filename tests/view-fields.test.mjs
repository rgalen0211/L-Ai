// ENGINE's view fields for the new builder (Ryan 12-14; ENGINE's paper Ryagram-logs/proposals/ENGINE-VIEW-FIELDS-1214.md): the generated answers (tools/gen-view-fields.py ->
// supabase/functions/_shared/view_fields_data.ts) cover exactly the listable datasets, the describe answer carries one dataset's entry, the mock carries the same entries for its
// three datasets, every sentence is a person's sentence, and every clip field is one ENGINE's paper names.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
import { VIEW_FIELDS } from '../supabase/functions/_shared/view_fields_data.ts';
import { handle, catalogFor, viewFieldsFor } from '../supabase/functions/guided-builder/builder.ts';
import { CATALOG } from '../supabase/functions/_shared/catalog_data.ts';

const plain = x => JSON.parse(JSON.stringify(x));
const ORIGIN = 'https://uselai.com';
const deps = { allowedOrigins: [ORIGIN], verifyUser: async jwt => (jwt === 'good' ? { id: 'u1' } : null) };
const post = body => handle(new Request('https://x.supabase.co/functions/v1/guided-builder', { method: 'POST',
  headers: { origin: ORIGIN, authorization: 'Bearer good', 'content-type': 'application/json' }, body: JSON.stringify(body) }), deps);

test('COVERAGE: ENGINE was asked about exactly the datasets a person may be shown, for every view, level and dots', () => {
  assert.deepEqual(Object.keys(VIEW_FIELDS.datasets).sort(), catalogFor(CATALOG).map(d => d.id).sort());
  for (const [id, e] of Object.entries(VIEW_FIELDS.datasets)) {
    assert.deepEqual(Object.keys(e.views).sort(), ['globe', 'lines', 'state', 'us', 'world'], id);
    assert.deepEqual(Object.keys(e.levels.choices).sort(), ['city', 'county', 'state'], id);
    assert.equal(typeof e.dots.ok, 'boolean', id);
  }
  assert.equal(VIEW_FIELDS.states.length, 51, 'the 50 states and DC');
  assert.equal(VIEW_FIELDS.limits.dot_value_max, 1000000);
});

test('WORDS: every answer is a sentence a person may read (no code words), and every NO has its reason', () => {
  const said = [];
  for (const [id, e] of Object.entries(VIEW_FIELDS.datasets)) {
    for (const [v, a] of Object.entries(e.views)) { said.push([`${id} ${v}`, a.why]); if (!a.ok) assert.ok(a.why.length > 20, `${id} ${v} says why`); }
    for (const [l, a] of Object.entries(e.levels.choices)) { said.push([`${id} ${l}`, a.why]); if (!a.ok) assert.ok(a.why.length > 20, `${id} ${l} says why`); }
    said.push([`${id} dots`, e.dots.why], [`${id} levels`, e.levels.why]);
  }
  for (const [where, why] of said) {
    assert.equal(typeof why, 'string', where);
    assert.doesNotMatch(why, /_|\{|\}|settings|extent|dot_value|viewfields|\.py/, where);
  }
});

test('CLIP FIELDS: only what ENGINE\'s paper names (view globe, map or line; settings.state_insets), and a NO carries no clip', () => {
  for (const [id, e] of Object.entries(VIEW_FIELDS.datasets)) for (const [v, a] of Object.entries(e.views)) {
    if (!a.ok) { assert.equal(a.clip, null, `${id} ${v}`); continue; }
    assert.ok(['globe', 'map', 'line'].includes(a.clip.view), `${id} ${v}: ${a.clip.view}`);
    for (const k of Object.keys(a.clip.settings || {})) assert.ok(['state_insets'].includes(k), `${id} ${v}: ${k}`);
  }
  // the rules ENGINE stated, on the datasets they name
  const e = VIEW_FIELDS.datasets;
  assert.equal(e.bps_county_permits.views.world.ok, false, 'county data on a world map is refused');
  assert.match(e.bps_county_permits.views.world.why, /world map would show nothing/);
  assert.equal(e.bls_state_unemployment.views.state.ok, false, 'state-only data cannot fill one state');
  assert.equal(e.bps_county_permits.views.state.ok, true);
  for (const d of Object.values(e)) assert.equal(d.levels.choices.city.ok, false, 'no listed data has city shapes');
  assert.equal(e.bps_county_permits.levels.choices.state.ok, false, 'counties are never added up to states');
  assert.equal(e.bls_state_unemployment.dots.ok, true);
  assert.match(e.bps_county_permits.dots.why, /rate or an index/);
});

test('DESCRIBE: carries ENGINE\'s answers for that dataset, with the states and the dot limit; an unknown dataset is still "not available"', async () => {
  const r = await (await post({ action: 'describe', dataset: 'bps_county_permits' })).json();
  assert.deepEqual(plain(r.view_fields), { ...plain(VIEW_FIELDS.datasets.bps_county_permits), states: VIEW_FIELDS.states, limits: VIEW_FIELDS.limits });
  assert.equal((await post({ action: 'describe', dataset: 'no_such_dataset' })).status, 404);
  assert.equal(viewFieldsFor('constructor'), null, 'no prototype key is an answer');
  assert.equal(viewFieldsFor('no_such_dataset'), null);
});

test('MOCK: the mock\'s answers for its three datasets are the generated ones, word for word', () => {
  const src = fs.readFileSync(new URL('./fake-supabase.js', import.meta.url), 'utf8');
  const m = /const MOCK_VIEW_FIELDS = (\{.*?\});\r?\n/.exec(src);
  assert.ok(m, 'the mock carries its copy');
  const mock = JSON.parse(m[1]);
  assert.deepEqual(Object.keys(mock.datasets).sort(), ['bls_state_unemployment', 'bps_county_permits', 'state_obesity_fastfood']);
  for (const id of Object.keys(mock.datasets)) assert.deepEqual(mock.datasets[id], plain(VIEW_FIELDS.datasets[id]), id);
  assert.deepEqual(mock.states, plain(VIEW_FIELDS.states));
  assert.deepEqual(mock.limits, plain(VIEW_FIELDS.limits));
  assert.deepEqual(mock.uploads, plain(VIEW_FIELDS.uploads), 'the upload shapes too (Ryan 12-15)');
});

test('UPLOADS: the function answers for US states and US counties only, with the film types and ENGINE\'s answers for that shape', async () => {
  for (const g of ['us_states', 'us_counties']) {
    const r = await (await post({ action: 'upload_views', geography: g })).json();
    assert.deepEqual(r.film_types, ['map', 'line']);
    assert.deepEqual(plain(r.view_fields), { ...plain(VIEW_FIELDS.uploads[g]), states: VIEW_FIELDS.states, limits: VIEW_FIELDS.limits }, g);
  }
  for (const g of ['world_countries', 'constructor', '', null, 7]) assert.equal((await post({ action: 'upload_views', geography: g })).status, 400, String(g));
  // ENGINE's own answers: a state upload is never one state or the world map; a county upload may be one state; neither draws dots (no counted figure)
  assert.equal(VIEW_FIELDS.uploads.us_states.views.state.ok, false);
  assert.equal(VIEW_FIELDS.uploads.us_states.views.world.ok, false);
  assert.equal(VIEW_FIELDS.uploads.us_counties.views.state.ok, true);
  assert.equal(VIEW_FIELDS.uploads.us_states.dots.ok, false);
  assert.equal(VIEW_FIELDS.uploads.us_counties.dots.ok, false);
});

test('SERVER ONLY: the generated answers are not copied under assets/', () => {
  for (const f of fs.readdirSync(new URL('../assets/', import.meta.url))) {
    if (!/\.(js|css|html|json)$/.test(f)) continue;
    const t = fs.readFileSync(new URL(`../assets/${f}`, import.meta.url), 'utf8');
    assert.doesNotMatch(t, /This data is published by county only, so a state map would mean adding counties up/, f);
  }
});

test('GENERATOR: the committed file is what tools/gen-view-fields.py writes from ENGINE\'s viewfields.py (needs ENGINE\'s worktree: RYAGRAM_ENGINE_VIEWS)', (t) => {
  const engine = process.env.RYAGRAM_ENGINE_VIEWS;
  if (!engine || !fs.existsSync(`${engine}/ryagram/maprace/viewfields.py`)) { t.skip('RYAGRAM_ENGINE_VIEWS is not set to an ENGINE worktree with viewfields.py: NOT RUN'); return; }
  const r = spawnSync('py', ['-I', '-B', 'tools/gen-view-fields.py', '--engine', engine, '--check'], { cwd: new URL('..', import.meta.url), encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  assert.equal(r.status, 0, r.stderr);
});
