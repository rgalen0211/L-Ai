// The web copy of the shared view recommender (assets/app-view-recommend.js) and the builder's "Show it on" picker (Ryan 12-09: the person chooses the view, Ryagram recommends one, never forces).
// CONNECT's table cases (tests/data/view-recommend-cases.json, from connect-view-recommend-1209 7810deec) run through THIS copy, so the page and the connector cannot disagree.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const win = {}; vm.runInNewContext(read('assets/app-view-recommend.js'), { window: win });
const V = win.ryagramViewRecommend;
const plain = x => JSON.parse(JSON.stringify(x));
const CASES = JSON.parse(read('tests/data/view-recommend-cases.json'));

test('TABLE CASES: every shared case gives the same view, reason, wanted view and coming-soon flag as the connector', () => {
  assert.ok(CASES.cases.length >= 18);
  for (const c of CASES.cases) {
    const r = V.recommendFromExtent(plain(c.extent), c.built, c.usable);
    assert.equal(r.view, c.expect.view, c.name);
    assert.equal(r.why, c.expect.why, c.name);
    assert.equal(r.wanted, c.expect.wanted, c.name);
    assert.equal(r.comingSoon, c.expect.comingSoon, c.name);
  }
});

test('WORDS: the picker words are GAMES rows V1, V2 and V4 exactly', () => {
  assert.deepEqual(plain(V.WORDS), { label: 'Show it on', tag: 'Recommended', soon: 'Coming soon' });
});

test('EXTENT: a dataset geography becomes an extent; anything not a known place kind is no place at all', () => {
  assert.deepEqual(plain(V.extentOf({ label: 'US state (plus DC)', noun: 'states', kind: 'geographic' })), { kind: 'states' });
  assert.deepEqual(plain(V.extentOf({ noun: 'counties', kind: 'geographic' })), { kind: 'unspecified', unit: 'county' });
  assert.deepEqual(plain(V.extentOf({ noun: 'countries', kind: 'geographic' })), { kind: 'countries' });
  assert.deepEqual(plain(V.extentOf({ noun: 'things', kind: 'other' })), { kind: 'none' });
  assert.deepEqual(plain(V.extentOf(undefined)), { kind: 'none' });
});

test('BUILDER: state data is recommended the U.S. map with the reason in GAMES words, the world map and globe shown as Coming soon', () => {
  const r = V.forBuilder({ geography: { noun: 'states', kind: 'geographic' }, film_types: ['map', 'bars', 'line', 'paired'] });
  assert.equal(r.type, 'map'); assert.equal(r.view, 'us_map');
  assert.equal(r.line, 'Recommended for your data: the U.S. map, because your data covers more than one state. You can pick any view.');
  assert.deepEqual(plain(r.soon), [{ id: 'world_map', label: 'the world map' }, { id: 'globe', label: 'the globe' }]);
});

test('BUILDER: county data says it is by county; a dataset that cannot draw a map gets a line chart and says so; no place gets a line chart', () => {
  assert.equal(V.forBuilder({ geography: { noun: 'counties', kind: 'geographic' }, film_types: ['map', 'line'] }).line,
    'Recommended for your data: the U.S. map, because your data is by county. You can pick any view.');
  const nomap = V.forBuilder({ geography: { noun: 'states', kind: 'geographic' }, film_types: ['bars', 'line'] });
  assert.equal(nomap.type, 'line');
  assert.equal(nomap.line, 'Recommended for your data: a line chart, because this dataset cannot be drawn as a map here. You can pick any view.');
  const none = V.forBuilder({ geography: { noun: 'things', kind: 'other' }, film_types: ['map', 'line'] });
  assert.equal(none.type, 'line'); assert.match(none.line, /has no places in it, only numbers over time/);
});

test('BUILDER MUST-FAIL: a dataset that can be drawn as neither a map nor lines gets NO recommendation (never a view that cannot draw it)', () => {
  assert.equal(V.forBuilder({ geography: { noun: 'states', kind: 'geographic' }, film_types: ['bars'] }), null);
  assert.equal(V.forBuilder({ geography: { noun: 'states', kind: 'geographic' }, film_types: [] }), null);
  assert.equal(V.forBuilder({}), null);
});

test('BUILDER MUST-FAIL: a countries dataset that can only be a map gets NO recommendation (the world map is not built, and Lines cannot draw it, so the guard must stop the pre-select)', () => {
  assert.equal(V.forBuilder({ geography: { noun: 'countries', kind: 'geographic' }, film_types: ['map'] }), null);
  const ok = V.forBuilder({ geography: { noun: 'countries', kind: 'geographic' }, film_types: ['map', 'line'] });
  assert.equal(ok.type, 'line'); assert.match(ok.line, /the world map is coming soon, and a line chart can show your data now/);
});

test('BUILDER MUST-FAIL: a view that is not built (the globe, the world map) is never the recommendation, whatever the data', () => {
  for (const noun of ['countries', 'states', 'counties', 'cities', 'x']) {
    const r = V.forBuilder({ geography: { noun, kind: 'geographic' }, film_types: ['map', 'line'] });
    assert.ok(r && ['us_map', 'line'].includes(r.view), noun);
  }
});

test('WIRING: the page loads the recommender before the builder; the step pre-selects only when nothing is chosen, tags it, and lists Coming soon views as disabled cards', () => {
  const page = read('app/index.html');
  assert.ok(page.indexOf('/assets/app-view-recommend.js?v=') > 0 && page.indexOf('/assets/app-view-recommend.js?v=') < page.indexOf('/assets/app-builder.js?v='));
  const b = read('assets/app-builder.js');
  assert.match(b, /if \(!s\.type && rec && types\.includes\(rec\.type\)\) s\.type = rec\.type;/);
  assert.match(b, /rec && rec\.type === id \? h\('span', \{ class: 'builder-tag builder-tag-recommended' \}/);
  assert.match(b, /disabled: true/);
  assert.match(b, /VR\.WORDS\.label/);
  assert.ok(b.indexOf('preset.type && types.includes(preset.type)') < b.indexOf('rec && types.includes(rec.type)'), 'a preset (the person\'s own earlier choice) is read BEFORE the recommendation');
});
