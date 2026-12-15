// The connector's copy of ENGINE's view-field rules (supabase/functions/connect-core/view_fields.ts) against the engine itself.
// ENGINE's own sentences are the product here (Ryan 12-14: "ENGINE's plain refusal sentences passed through"), so the proof is that the TypeScript answers EVERY question the way the engine's Python does:
// tools/gen-connect-view-fields.py asked the engine a fixed grid of 12 thousand questions and wrote a digest of its answers in the data file's header; this test asks the TypeScript the same questions in the same
// order and must get the same digest. One changed word, one wrong ok, one missing refusal anywhere in the grid, and the digest differs.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';
import { spawnSync } from 'node:child_process';
import * as vf from '../supabase/functions/connect-core/view_fields.ts';
import { VIEW_FIELDS } from '../supabase/functions/connect-core/view_fields_data.ts';
import { DATASETS } from '../supabase/functions/_shared/templates.ts';

const DATA_PATH = 'supabase/functions/connect-core/view_fields_data.ts';
const head = fs.readFileSync(DATA_PATH, 'utf8').split('\n').slice(0, 3).join('\n');
const WANT_DIGEST = /Grid digest ([0-9a-f]{64}) over (\d+) answers/.exec(head);
const INFO = JSON.parse(fs.readFileSync('supabase/functions/_shared/dataset-info.json', 'utf8')).datasets.map((d) => d.id).sort();

// the same grid as the generator's (tools/gen-connect-view-fields.py): keep the two in step
const VIEWS = ['globe', 'world', 'us', 'state', 'lines'];
const GRID_LEVELS = [null, 'state', 'county', 'city'];
const GRID_STATES = [null, 'FL', 'TX', 'ZZ', 'fl'];
const GRID_DOTS = [null, 1, 20000, 1000000, 1000001, 0, -3, 2.5, '5', true];
const GRID_EXTENTS = [{ state: 'FL' }, { state: 'fl' }, { state: 'Florida' }, { state: 'ZZ' }, { state: 5 }, { state: null }, 'FL', { state: 'FL', x: 1 }, {}, ['FL']];
const GRID_LEVEL_RAWS = ['state', 'County', ' city ', 'town', 5, null, true];

function canon(x) {                                                           // Python's json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False)
  if (x === null || x === undefined) return 'null';
  if (Array.isArray(x)) return '[' + x.map(canon).join(',') + ']';
  if (typeof x === 'object') return '{' + Object.keys(x).sort().map((k) => JSON.stringify(k) + ':' + canon(x[k])).join(',') + '}';
  return JSON.stringify(x);
}
function gridDigest(ids) {
  const h = crypto.createHash('sha256');
  let n = 0;
  const put = (v) => { h.update(Buffer.from(canon(v), 'utf8')); n++; };
  for (const id of ids) {
    for (const view of VIEWS) for (const level of GRID_LEVELS) for (const state of GRID_STATES) {
      const a = vf.viewSupport(id, view, level, state);
      put([id, 'view', view, level, state, !!a.ok, a.why, a.clip]);
    }
    for (const dot of GRID_DOTS) { const a = vf.dotSupport(id, dot); put([id, 'dots', dot, !!a.ok, a.why, a.dot_value ?? null, a.counted ?? '']); }
    for (const lvl of GRID_LEVEL_RAWS) { const a = vf.levelSupport(id, lvl); put([id, 'level', lvl, !!a.ok, a.why, a.dataset]); }
    const p = vf.placeLevels(id);
    put([id, 'places', p.levels, p.drawn_levels, p.state_version, p.why, p.refusals]);
  }
  for (const raw of GRID_EXTENTS) { const r = vf.checkExtent(raw); put(['extent', raw, r.ok ? ['ok', r.value] : ['no', r.why]]); }
  for (const raw of GRID_LEVEL_RAWS) { const r = vf.checkLevel(raw); put(['check_level', raw, r.ok ? ['ok', r.value] : ['no', r.why]]); }
  for (const raw of GRID_DOTS) { const r = vf.checkDotValue(raw); put(['check_dot', raw, r.ok ? ['ok', r.value] : ['no', r.why]]); }
  return { digest: h.digest('hex'), n };
}

test('THE TYPESCRIPT ANSWERS EVERY QUESTION OF THE GRID AS ENGINE DOES (the digest in the data file header)', () => {
  assert.ok(WANT_DIGEST, 'the data file header carries the grid digest');
  const got = gridDigest(vf.FIELD_DATASETS);
  assert.equal(got.n, Number(WANT_DIGEST[2]), 'the same number of questions');
  assert.equal(got.digest, WANT_DIGEST[1], 'every answer equal to the engine\'s, word for word');
});

test('the table covers every dataset the connector\'s records name, and every dataset set_story accepts', () => {
  assert.deepEqual([...vf.FIELD_DATASETS].sort(), INFO.filter((i) => !vf.FIELD_DATASETS_UNKNOWN.includes(i)));
  assert.equal(vf.FIELD_DATASETS_UNKNOWN.length, 0, 'the engine knows every dataset in the connector\'s records');
  for (const id of Object.keys(DATASETS)) assert.ok(vf.datasetFields(id), `${id} is in the table`);
  assert.equal(vf.datasetFields('constructor'), null, 'own keys only');
  assert.equal(vf.datasetFields('u_0123456789abcdef01234567'), null, 'a person\'s own upload is not in the engine\'s table');
});

test('ENGINE\'s sentences, word for word (ENGINE-VIEW-FIELDS-1214.md section 3)', () => {
  assert.equal(vf.viewSupport('bps_county_permits', 'world').why, 'This data is published for places in the United States only (counties), so a world map would show nothing for the rest of the world. Use the US map.');
  assert.equal(vf.levelSupport('bea_sainc1_state_income_index', 'county').why, 'This data is published by state only, so a county map would invent numbers. Choose state.');
  assert.equal(vf.levelSupport('bea_sainc1_state_income_index', 'city').why, 'This data is published by state only, so a city map would invent numbers. Choose state.');
  assert.equal(vf.dotSupport('bps_county_permits', 100).why, 'Dots show counted things, and this data is a rate or an index (Permits per 1,000 residents), not a count, so a dot would mean nothing. Choose data that counts people or things.');
  assert.equal(vf.checkDotValue(0).why, 'One dot must stand for at least one thing, so 1 dot = 0 cannot be drawn. Use a whole number above zero.');
  assert.equal(vf.checkDotValue(2.5).why, 'One dot must stand for a whole number of things, like 1 dot = 1000, not 2.5.');
  assert.equal(vf.checkDotValue(1000001).why, '1 dot = 1,000,001 is more than the 1,000,000 a dot may stand for. Use a smaller number.');
  assert.equal(vf.checkDotValue(Infinity).why, 'One dot must stand for a whole number of things, like 1 dot = 1000, not inf.');
  assert.equal(vf.checkDotValue(NaN).why, 'One dot must stand for a whole number of things, like 1 dot = 1000, not nan.');
  assert.equal(vf.checkDotValue(true).why, 'One dot must stand for a whole number of things, like 1 dot = 1000, not True.');
  assert.equal(vf.checkLevel('town').why, "The place level must be state, county or city, not 'town'.");
  assert.equal(vf.checkExtent({ state: 'Florida' }).why, "'Florida' is not a state or DC. Use the two-letter postal code, like FL.");
  assert.equal(vf.checkExtent('FL').why, 'The extent must name one state, like {"state": "FL"}.');
  assert.equal(vf.checkExtent({ state: 'FL', zip: 1, a: 2 }).why, 'The extent takes only a state, not a, zip.');
  assert.equal(vf.viewSupport('nope_not_a_dataset', 'us').why, 'Ryagram has no data under that name, so nothing can be drawn from it.', 'a name the table does not have: the engine\'s sentence');
  assert.equal(vf.viewSupport('bps_county_permits', 'state').why, 'Choose the state to show, with its two-letter postal code, like FL.');
  assert.equal(vf.viewSupport('bea_sainc1_state_income_index', 'state', null, 'FL').why, 'This data is published by state only, so a map of one state would be a single shape with nothing beside it. Use the US map, or choose data published by county.');
  const fl = vf.viewSupport('bps_county_permits', 'state', null, 'fl');
  assert.deepEqual([fl.ok, fl.why, fl.clip], [true, 'The counties of Florida, filling the picture.', { kind: 'render', view: 'map', settings: { extent: { state: 'FL' } } }]);
  const dots = vf.dotSupport('bls_state_unemployment', 20000);
  assert.deepEqual([dots.ok, dots.dot_value, dots.why], [true, 20000, '1 dot = 20,000 unemployed.']);
});

test('the answers a story may use: the story file takes the engine\'s own clips, the globe view and state_insets included (ENGINE 64498080)', () => {
  const us = vf.viewSupport('bps_county_permits', 'us');
  assert.deepEqual(us.clip, { kind: 'render', view: 'map', settings: { state_insets: true } }, 'the engine\'s own clip');
  const s = vf.storyClipOf(us);
  assert.deepEqual(s.clip, { view: 'map', settings: { state_insets: true } });
  assert.equal(s.note, undefined);
  const g = vf.storyClipOf(vf.viewSupport('bps_county_permits', 'globe'));
  assert.deepEqual(g.clip, { view: 'globe' });
  assert.equal(vf.storyClipOf(vf.viewSupport('bps_us_unit_mix', 'globe')).clip, null, 'a refused globe has no clip');
  assert.equal(vf.clipViewProblem('bps_us_unit_mix', 'globe'), vf.viewSupport('bps_us_unit_mix', 'globe').why);
  assert.equal(vf.clipViewProblem('bps_county_permits', 'globe'), '');
  assert.equal(vf.clipViewProblem('bps_us_unit_mix', 'map'), '', 'only the globe is asked here');
  assert.equal(vf.clipViewProblem('bps_us_unit_mix', 'globe', true), '', 'own data is not in the table');
  assert.equal(vf.clipViewProblem('nope', 'globe'), '', 'not in the table: nothing invented');
  assert.deepEqual(vf.storyClipOf(vf.viewSupport('bps_county_permits', 'state', null, 'OH')).clip, { view: 'map', settings: { extent: { state: 'OH' } } });
  assert.deepEqual(vf.storyClipOf(vf.viewSupport('bps_county_permits', 'lines')).clip, { view: 'line' });
  assert.equal(vf.storyClipOf(vf.viewSupport('bps_county_permits', 'world')).clip, null, 'a refused view has no clip');
});

test('pyRepr prints a value as Python does (the engine\'s sentences print values that way)', () => {
  const cases = [[null, 'None'], [true, 'True'], [false, 'False'], [5, '5'], [2.5, '2.5'], ['a', "'a'"], ["it's", '"it\'s"'], ['a"b', "'a\"b'"], ["a'b\"c", "'a\\'b\"c'"], ['x\ny', "'x\\ny'"], ['\\', "'\\\\'"], [['FL', 1], "['FL', 1]"], [{ a: null }, "{'a': None}"], ['\u0001', "'\\x01'"]];
  for (const [v, want] of cases) assert.equal(vf.pyRepr(v), want, JSON.stringify(v));
  assert.equal(vf.commas(1000000), '1,000,000');
  assert.equal(vf.commas(-3), '-3');
  assert.equal(vf.commas(999), '999');
});

test('the data file is the engine\'s answers: rerun the generator against the engine commit and compare (when RYAGRAM_ENGINE_VIEWS and RYAGRAM_ENGINE_COMMIT are set)', { skip: !(process.env.RYAGRAM_ENGINE_VIEWS && process.env.RYAGRAM_ENGINE_COMMIT) && 'RYAGRAM_ENGINE_VIEWS (an engine worktree) and RYAGRAM_ENGINE_COMMIT are not set' }, () => {
  const scratch = process.env.RYAGRAM_ENGINE_SCRATCH || (process.env.TEMP ?? '.');
  const r = spawnSync('python', ['-B', 'tools/gen-connect-view-fields.py', '--engine', process.env.RYAGRAM_ENGINE_VIEWS, '--commit', process.env.RYAGRAM_ENGINE_COMMIT, '--scratch', scratch, '--check'], { encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  assert.equal(r.status, 0, r.stderr);
});

test('the data file is plain ASCII and the module is too (source-hygiene)', () => {
  for (const p of [DATA_PATH, 'supabase/functions/connect-core/view_fields.ts', 'tools/gen-connect-view-fields.py']) {
    const b = fs.readFileSync(p);
    assert.ok(![...b].some((c) => c > 126 || (c < 32 && c !== 10 && c !== 13 && c !== 9)), p);
    assert.ok(!b.includes(0x40), p + ' has no at-sign');
  }
  assert.ok(VIEW_FIELDS.datasets);
});
