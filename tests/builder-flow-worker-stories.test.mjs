// Every story the new builder's screen 3 sends passes the worker's own story check (Ryan 12-14; ENGINE's worker story fix 64498080 on
// engine-views14-1214-story: view "globe" and settings.state_insets accepted, story.schema.json regenerated). The stories are built by
// tools/builder-flow-stories.mjs from the real guided-builder describe and compile answers and the page's own clipFields and viewChoices.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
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
  assert.equal(viewChoices({ film_types: ['bars', 'line'] }, vfOk).whyNot.globe, 'Ryagram offers this data as bars and lines for now, not on a map.');
  const engineNo = viewChoices({ film_types: ['map', 'line'] }, { views: { ...vfOk.views, world: { ok: false, why: 'The engine says no.', clip: null } } });
  assert.equal(engineNo.whyNot.world, 'The engine says no.', 'the engine\'s own sentence wins');
  assert.equal(engineNo.can.us, true);
  const src = fs.readFileSync(new URL('./fake-supabase.js', import.meta.url), 'utf8');
  const mock = JSON.parse(/const MOCK_FILM_TYPES = (\{.*?\});\r?\n/.exec(src)[1]);
  for (const [id, types] of Object.entries(mock)) assert.deepEqual(types, JSON.parse(JSON.stringify(CATALOG.find(e => e.id === id).film_types)), id);
  assert.ok(Object.keys(mock).every(id => catalogFor(CATALOG).some(d => d.id === id)));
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
