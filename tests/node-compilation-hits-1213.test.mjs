// hits_confirmed on the compilation report route (BUILDER 12-13, migrations/20261213000200_compilation_hits_confirmed.sql, NOT APPLIED).
// A word counter's done report carries one real true or false (AUTOPILOT autopilot-series-app-1213, tools/ryagram_requests.py REPORT_KEYS); CONNECT 3e3c1969 shows it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handleNode } from '../supabase/functions/node-core/router.ts';
import { FakeNodeWorld } from '../supabase/functions/node-core/fake.ts';

const ALICE = '00000000-0000-4000-8000-00000000a11c';
const P = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
const SHA = 'a'.repeat(64);
const REQ = { schema: 'ryagram.compilation-request/0', phrase: 'here we go' };
const R = (state, more = {}) => ({ project_id: P(1), request_sha256: SHA, state, ...more });

function setup() {
  const world = new FakeNodeWorld();
  world.addUser(ALICE, 'alice@example.test', false);
  world.compilationsOn.add(ALICE);
  world.addRequest(ALICE, P(1), 'film', REQ);
  const deps = { db: world, storage: { signUpload: async () => { throw new Error('a report must never sign an upload'); } }, approvalBase: 'https://ryagram.com/app', salt: 'salt', maxFileBytes: 1e9 };
  let n = 0;
  const call = async (method, route, { bearer, body } = {}) => {
    const h = { 'x-forwarded-for': `10.0.2.${++n % 250}` };
    if (bearer) h.authorization = `Bearer ${bearer}`;
    if (body !== undefined) h['content-type'] = 'application/json';
    const res = await handleNode(new Request('https://x.test/functions/v1/node' + route, { method, headers: h, body: body !== undefined ? JSON.stringify(body) : undefined }), route, deps);
    let j = null; try { j = await res.clone().json(); } catch { /* not json */ }
    return { status: res.status, json: j };
  };
  const signIn = async () => {
    const c = await call('POST', '/device/code', { body: { computer_name: 'Sam-PC', app: 'ryagram-desktop' } });
    world.approve(c.json.user_code, ALICE);
    const t = await call('POST', '/device/token', { body: { device_code: c.json.device_code } });
    return t.json.node_token;
  };
  return { world, signIn, report: (b, body) => call('POST', '/node/compilation-report', { bearer: b, body }) };
}

test('done with hits_confirmed true or false reaches the database as that yes or no; a report without it passes none', async () => {
  for (const yes of [true, false]) {
    const { world, signIn, report } = setup();
    const a = await signIn();
    assert.equal((await report(a, R('planning'))).status, 200);
    assert.equal(world.lastHits, null, 'not sent: nothing passed on');
    assert.equal((await report(a, R('done', { matches: 3, clips: 3, film_seconds: 30, hits_confirmed: yes }))).status, 200);
    assert.equal(world.lastHits, yes);
  }
  const { world, signIn, report } = setup();
  const a = await signIn();
  await report(a, R('planning'));
  assert.equal((await report(a, R('done', { clips: 1, hits_confirmed: null }))).status, 200, 'null is the same as not sent');
  assert.equal(world.lastHits, null);
});

test('hits_confirmed that is not a real true or false is refused before the database', async () => {
  for (const v of ['yes', 'true', 1, 0, [], {}, 'C:/x.mp4']) {
    const { world, signIn, report } = setup();
    const a = await signIn();
    await report(a, R('planning'));
    const calls = world.calls.length;
    const r = await report(a, R('done', { hits_confirmed: v }));
    assert.equal(r.status, 400, JSON.stringify(v));
    assert.equal(world.calls.length, calls, 'no database call');
  }
});

test('hits_confirmed with any state but done is refused in words', async () => {
  for (const [state, more] of [['planning', {}], ['matching', {}], ['building', {}], ['failed', { error_code: 'crash' }], ['cancelled', {}]]) {
    const { signIn, report } = setup();
    const a = await signIn();
    if (state !== 'planning') await report(a, R('planning'));
    const r = await report(a, R(state, { ...more, hits_confirmed: true }));
    assert.equal(r.status, 400, state);
    assert.equal(r.json.message, 'Whether every hit is confirmed is only sent with done.');
  }
});

test('the real database layer: hits_confirmed makes the 12-argument call; without it the calls are as before', async () => {
  const { NodeSql } = await import('../supabase/functions/node/db.ts');
  const seen = [];
  const sql = new NodeSql(async (text, params) => { seen.push([text, params]); return [{ r: 7 }]; });
  assert.equal(await sql.compilationReport('h'.repeat(64), P(1), SHA, 'done', 2, 2, 40, null, null, true), 7);
  assert.equal(await sql.compilationReport('h'.repeat(64), P(1), SHA, 'done', 2, 2, 40, null, null, false), 7);
  assert.equal(await sql.compilationReport('h'.repeat(64), P(1), SHA, 'done', 2, 2, 40, null, null, null), 7);
  const twelve = 'select public.node_compilation_report($1::text, $2::uuid, $3::text, $4::text, $5::int, $6::int, $7::numeric, $8::text, $9::int, $10::int, $11::int, $12::boolean) as r';
  assert.deepEqual(seen, [
    [twelve, ['h'.repeat(64), P(1), SHA, 'done', 2, 2, 40, null, null, null, null, true]],
    [twelve, ['h'.repeat(64), P(1), SHA, 'done', 2, 2, 40, null, null, null, null, false]],
    ['select public.node_compilation_report($1::text, $2::uuid, $3::text, $4::text, $5::int, $6::int, $7::numeric, $8::text) as r', ['h'.repeat(64), P(1), SHA, 'done', 2, 2, 40, null]],
  ]);
});
