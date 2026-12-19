// Every story the new builder's screen 3 sends passes the worker's own story check (Ryan 12-14; ENGINE's worker story fix 64498080 on
// engine-views14-1214-story: view "globe" and settings.state_insets accepted, story.schema.json regenerated). The stories are built by
// tools/builder-flow-stories.mjs from the real guided-builder describe and compile answers and the page's own clipFields and viewChoices.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import vm from 'node:vm';
import { allStories, pageFlow } from '../tools/builder-flow-stories.mjs';
import { CATALOG } from '../supabase/functions/_shared/catalog_data.ts';
import { catalogFor } from '../supabase/functions/guided-builder/builder.ts';

const built = allStories();
const clipOf = st => st.sequence.clips.find(c => c.kind === 'render');

test('OFFERED: every choice screen 3 offers compiles (no view the catalog does not offer), and every story names only its own dataset', async () => {
  const { out, refused } = await built;
  assert.deepEqual(refused, [], 'a choice the page offers is refused by the compile');
  assert.ok(out.filter(x => x.offered).length > 1000, 'the cross product is really built');
  for (const x of out) assert.equal(clipOf(x.story).dataset, x.ds);
});

test('UPLOADS: an uploaded spreadsheet\'s stories (Ryan 12-15) are the BYOD starter on its own ref, for every view offered for US states and US counties; never dots', async () => {
  const { out } = await built;
  const up = out.filter(x => x.upload);
  for (const geo of ['us_states', 'us_counties']) assert.ok(up.some(x => x.upload === geo), `no ${geo} upload stories`);
  for (const x of up) {
    const c = clipOf(x.story);
    assert.match(c.dataset, /^u_[0-9a-f]{24}$/);
    assert.ok(!('dot_value' in (c.settings || {})), 'no upload draws dots');
  }
  const views = geo => new Set(up.filter(x => x.upload === geo).map(x => x.choice.view));
  assert.deepEqual([...views('us_states')].sort(), ['globe', 'line', 'us']);
  assert.deepEqual([...views('us_counties')].sort(), ['globe', 'line', 'state', 'us']);
  assert.ok(up.some(x => x.upload === 'us_counties' && (clipOf(x.story).settings || {}).extent), 'a county upload can be one state');
});

test('SHAPES: each view, one state, 1 dot = N and place level reach the story exactly as ENGINE names them', async () => {
  const { out } = await built;
  const shapes = new Set(out.map(x => `${clipOf(x.story).view} ${Object.keys(clipOf(x.story).settings || {}).filter(k => k !== 'line_top_n').sort().join('+')}`));
  for (const want of ['globe ', 'line ', 'map state_insets', 'map level+state_insets', 'map dot_value+state_insets', 'map dot_value+level+state_insets', 'map extent', 'map extent+level'])
    assert.ok(shapes.has(want), `no story of the shape "${want}"`);
  for (const x of out) {
    const c = clipOf(x.story), st = c.settings || {};
    if (st.extent) assert.match(st.extent.state, /^[A-Z]{2}$/);
    if ('dot_value' in st) assert.ok(Number.isInteger(st.dot_value) && st.dot_value >= 1 && st.dot_value <= 1000000);
    if (c.view !== 'map') assert.ok(!('level' in st) && !('dot_value' in st) && !('extent' in st), 'level, dots and a state go on a map only');
  }
  const states = new Set(out.filter(x => clipOf(x.story).settings && clipOf(x.story).settings.extent).map(x => clipOf(x.story).settings.extent.state));
  assert.equal(states.size, 51, 'every state and DC is sent once');
});

test('CATALOG GREY-OUT: a view ENGINE allows but the catalog does not offer is greyed out with the catalog\'s words; the mock\'s describe film types are the real catalog\'s', () => {
  const { viewChoices: inPage } = pageFlow();
  const viewChoices = (...a) => JSON.parse(JSON.stringify(inPage(...a)));       // the page's objects come from its own sandbox: compare them as plain data
  const vfOk = { views: Object.fromEntries(['globe', 'world', 'us', 'state', 'lines'].map(v => [v, { ok: true, why: 'x', clip: null }])) };
  const lines = viewChoices({ film_types: ['line'] }, vfOk);
  assert.deepEqual(lines.can, { globe: false, world: false, us: false, state: false, line: true });
  assert.equal(lines.whyNot.us, 'Ryagram offers this data as lines for now, not on a map.');
  assert.equal(lines.mapOffered, false);
  assert.equal(viewChoices({ film_types: ['bars', 'line'] }, vfOk, {}, true).whyNot.globe, 'Ryagram offers this data as bars and lines for now, not on a map.');
  const engineNo = viewChoices({ film_types: ['map', 'line'] }, { views: { ...vfOk.views, world: { ok: false, why: 'The engine says no.', clip: null } } });
  assert.equal(engineNo.whyNot.world, 'The engine says no.', 'the engine\'s own sentence wins');
  assert.equal(engineNo.can.us, true);
  const src = fs.readFileSync(new URL('./fake-supabase.js', import.meta.url), 'utf8');
  const mock = JSON.parse(/const MOCK_FILM_TYPES = (\{.*?\});\r?\n/.exec(src)[1]);
  for (const [id, types] of Object.entries(mock)) assert.deepEqual(types, JSON.parse(JSON.stringify(CATALOG.find(e => e.id === id).film_types)), id);
  assert.ok(Object.keys(mock).every(id => catalogFor(CATALOG).some(d => d.id === id)));
});

test('GLOBE SWITCH: while viewFieldsOnWorker is off the globe is never offered and keeps its coming-soon words; on, it is offered on ENGINE\'s answer and the catalog', () => {
  const flow = pageFlow();
  const viewChoices = (...a) => JSON.parse(JSON.stringify(flow.viewChoices(...a)));
  const vfOk = { views: Object.fromEntries(['globe', 'world', 'us', 'state', 'lines'].map(v => [v, { ok: true, why: 'x', clip: null }])) };
  const off = viewChoices({ film_types: ['map', 'line'] }, vfOk);
  assert.equal(off.can.globe, false);
  assert.equal(off.whyNot.globe, 'The 3D globe is coming soon. It is not available yet.');
  assert.equal(off.whyNot.globe, flow.GLOBE_SOON);
  assert.equal(off.can.us, true, 'only the globe waits for the switch');
  const on = viewChoices({ film_types: ['map', 'line'] }, vfOk, {}, true);
  assert.equal(on.can.globe, true);
  assert.equal(viewChoices({ film_types: ['line'] }, vfOk, {}, true).can.globe, false, 'the catalog rule still holds when the switch is on');
  assert.equal(viewChoices({ film_types: ['map'] }, { views: { ...vfOk.views, globe: { ok: false, why: 'Engine no.', clip: null } } }, {}, true).whyNot.globe, 'Engine no.');
  // the switch itself: off with the config key missing, 'true' or 1; on only through the page switches (true, or 'account' for a named person) or ?viewfields in mock mode
  const at = (config, search = '', mock = false, listed = [], reader = null) => {
    const win = { ryagramConfig: config, ryagramMock: mock || undefined };
    win.ryagramSwitches = { featureOn: reader || (n => config[n] === true || (config[n] === 'account' && listed.includes(n))) };
    vm.runInNewContext(fs.readFileSync(new URL('../assets/app-builder-flow.js', import.meta.url), 'utf8'), { window: win, document: undefined, location: { search, hash: '' }, console });
    return win.ryagramBuilderFlow.viewFieldsOnWorker();
  };
  assert.equal(at({}), false, 'missing = off');
  assert.equal(at({ viewFieldsOnWorker: 'true' }), false);
  assert.equal(at({ viewFieldsOnWorker: true }), true);
  assert.equal(at({ viewFieldsOnWorker: 'account' }, '', false, ['viewFieldsOnWorker']), true);
  assert.equal(at({}, '?mock&viewfields', true), true);
  assert.equal(at({}, '', false, [], () => 'yes'), false, 'only exactly true from the switch reader counts');
  assert.equal(at({}, '?viewfields', false), false, '?viewfields counts only in mock mode');
  assert.doesNotMatch(fs.readFileSync(new URL('../assets/ryagram-config.js', import.meta.url), 'utf8'), /viewFieldsOnWorker/, 'the switch stays out of the config until the worker takes the fields');
});

test('INTAKE: "The whole globe" is Coming soon until the switch and the new builder are both on; then it opens the new builder on the world', () => {
  const win = {};
  vm.runInNewContext(fs.readFileSync(new URL('../assets/app-intake.js', import.meta.url), 'utf8'), { window: win });
  const I = win.ryagramIntake;
  assert.equal(I.next({ kind: 'data', about: 'globe' }).screen, 'soon');
  assert.equal(I.next({ kind: 'data', about: 'globe' }, { globeOn: false }).screen, 'soon');
  assert.equal(I.next({ kind: 'data', about: 'globe' }, { globeOn: 'true' }).screen, 'soon');
  assert.deepEqual(JSON.parse(JSON.stringify(I.next({ kind: 'data', about: 'globe' }, { globeOn: true }))), { screen: 'build', href: '#/make?place=world' });
  const flow = pageFlow();
  assert.deepEqual(JSON.parse(JSON.stringify(flow.parse(I.GLOBE_HREF))), { page: 'start', text: '', place: 'world', from: '', to: '', ds: '', up: '', view: '', film: '' }, 'the builder reads that address');
  assert.equal(I.next({ kind: 'data', about: 'map' }, { globeOn: true }).screen, 'build', 'the other answers are unchanged');
  const src = fs.readFileSync(new URL('../assets/app-intake.js', import.meta.url), 'utf8');
  assert.match(src, /globeOn = \(\) => !!\(window\.ryagramBuilderFlow && window\.ryagramBuilderFlow\.viewFieldsOnWorker\(\) && window\.ryagramBuilderFlow\.flagOn\(\)\)/);
});

test('WORKER: the worker\'s own validate_story passes every story (needs ENGINE\'s tree at 64498080 or later: RYAGRAM_ENGINE_STORY)', async (t) => {
  const engine = process.env.RYAGRAM_ENGINE_STORY;
  if (!engine || !fs.existsSync(`${engine}/ryagram/worker/schema.py`)) { t.skip('RYAGRAM_ENGINE_STORY is not set to a Ryagram tree with ryagram/worker/schema.py: NOT RUN'); return; }
  const { out } = await built;
  const file = path.join(process.env.TEMP || os.tmpdir(), 'builder-flow-worker-stories.jsonl');
  fs.writeFileSync(file, out.map(x => JSON.stringify(x)).join('\n') + '\n');
  const r = spawnSync('py', ['-I', '-B', 'tools/check-builder-stories.py', '--engine', engine, file], { cwd: new URL('..', import.meta.url), encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  assert.equal(r.status, 0, r.stdout.slice(-2000) + r.stderr.slice(-1000));
  assert.equal(JSON.parse(r.stdout.slice(0, r.stdout.lastIndexOf('}') + 1)).stories, out.length);
});
