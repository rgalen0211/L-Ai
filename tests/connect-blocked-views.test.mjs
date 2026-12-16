// dataset_info tells an AI which views it may use in a story, MINUS ENGINE's v2 list of dataset+view pairs the engine fails (CONNECT 2026-11-23, GAMES 13:19 MEDIUM 1; tools/data/engine-catalog-block-list-1123.json).
// Customer step: a stranger's AI never offers a map or bars for a dataset where they fail (county permits, state unemployment, most industry shares): it offers the line. Runs the real tool; talks to nothing. Must-fails: tests/connect_blocked_views_mutants.mjs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';
import { BLOCKED_VIEWS } from '../supabase/functions/_shared/blocked_views.ts';

const compile = makeCompile(Ajv2020);
const A = { tokenHash: 'h-alice', userId: 'u-alice', clientId: 'client-claude' };
const w = new FakeWorld(); w.addUser(A.userId, 'alice@example.test', 0); w.invite(A.userId, A.clientId);
const info = (id) => callTool('dataset_info', { dataset_id: id }, A, { data: w.data(A.userId), policy: w.policy(), deps: { compile } });
const viewsLine = (text) => /Views to use in a story for it: ([^.]*)\./.exec(text)[1].split(', ');

test('the generated TypeScript list is exactly the committed JSON list (no drift)', () => {
  // blocked_views.ts is the OFFERS list (tools/data/engine-catalog-offers.json): ENGINE's list plus the county maps and one states that did not pass in both windows; every pair of ENGINE's own list is in it
  const json = JSON.parse(fs.readFileSync(new URL('../tools/data/engine-catalog-offers.json', import.meta.url), 'utf8'));
  assert.deepEqual(Object.keys(BLOCKED_VIEWS).sort(), Object.keys(json).sort());
  for (const k of Object.keys(json)) assert.deepEqual([...BLOCKED_VIEWS[k]].sort(), [...json[k]].sort(), k);
  const engine = JSON.parse(fs.readFileSync(new URL('../tools/data/engine-catalog-block-list-1123.json', import.meta.url), 'utf8'));
  for (const [k, vs] of Object.entries(engine)) for (const v of vs) assert.ok(BLOCKED_VIEWS[k].includes(v), `${k}/${v} is on ENGINE's list and must be blocked here`);
});

test('a dataset where map and bars fail is offered as a line only, and says the others fail', async () => {
  // chosen from the list (ENGINE's v3 cleared the permits map; a later list may clear others), never named: the first dataset the connector serves where both fail
  let r;
  for (const id of Object.keys(BLOCKED_VIEWS).filter((i) => ['map', 'bars'].every((v) => BLOCKED_VIEWS[i].includes(v)))) { r = await info(id); if (!r.isError) break; }
  assert.ok(r && !r.isError, 'no dataset on the list fails both map and bars: this test needs one (' + (r && r.text) + ')');
  assert.deepEqual(viewsLine(r.text), ['line']);
  assert.match(r.text, /A map or bars view is known to FAIL for this dataset: do not offer it\./);
});

test('a dataset where only bars fail keeps the map and the line', async () => {
  const r = await info('bls_state_unemployment');
  assert.ok(BLOCKED_VIEWS.bls_state_unemployment.includes('bars') && !BLOCKED_VIEWS.bls_state_unemployment.includes('map'), 'the list changed: pick another dataset where only bars fail');
  assert.deepEqual(viewsLine(r.text), ['line', 'map']);
  assert.match(r.text, /A bars view is known to FAIL for this dataset: do not offer it\./);
});

test('a dataset that is not on the list offers every view the engine draws, and says nothing fails', async () => {
  // ENGINE passed the map of these in both windows (v4 review: clean), so nothing on the list or among the offers blocks them
  for (const id of ['cbp_wholesale_establishments', 'cbp_retail_share']) {
    assert.equal(BLOCKED_VIEWS[id], undefined, id);
    const r = await info(id);
    assert.ok(viewsLine(r.text).includes('map'), id);
    assert.doesNotMatch(r.text, /known to FAIL/, id);
  }
});

test('every catalog dataset the connector serves always has at least the line, and never a blocked view', async () => {
  const ids = Object.keys(BLOCKED_VIEWS);
  for (const id of ids) {
    const r = await info(id);
    if (r.isError) continue;                                   // a dataset the connector does not serve is not described at all
    const shown = viewsLine(r.text);
    assert.ok(shown.includes('line'), id);
    for (const bad of BLOCKED_VIEWS[id]) assert.ok(!shown.includes(bad), `${id} must not offer ${bad}`);
  }
});

test('v4 map_state: a dataset whose U.S. map passes but one state does not keeps its map and is told that one state fails; a dataset without the token says nothing about one state', async () => {
  const ids = Object.keys(BLOCKED_VIEWS).filter((i) => BLOCKED_VIEWS[i].includes('map_state') && !BLOCKED_VIEWS[i].includes('map'));
  assert.ok(ids.length > 0, 'no dataset has map_state without map: this test needs one');
  const B = { tokenHash: 'h-bob', userId: 'u-bob', clientId: 'client-claude' };                  // its own connection: the one above has used its calls for this minute
  w.addUser(B.userId, 'bob' + String.fromCharCode(64) + 'example.test', 0); w.invite(B.userId, B.clientId);
  const infoB = (id) => callTool('dataset_info', { dataset_id: id }, B, { data: w.data(B.userId), policy: w.policy(), deps: { compile } });
  const r = await infoB(ids[0]);
  assert.ok(!r.isError, r.text);
  assert.ok(viewsLine(r.text).includes('map'), 'the U.S. map is still on offer');
  assert.match(r.text, /One state of the map \(settings\.extent\) is known to FAIL for this dataset: draw the whole U\.S\. map, never one state\./);
  const plain = await infoB('cbp_wholesale_establishments');
  assert.doesNotMatch(plain.text, /One state of the map/);
});
