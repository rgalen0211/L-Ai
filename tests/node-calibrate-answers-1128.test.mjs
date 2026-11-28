// POST /node/calibrate-answers (BUILDER 11-28, migrations/20261128000400_compilation_match_labels.sql, NOT APPLIED): FACES v11's ONE closed report of the person's checked matches for a
// request (ryagram.calibrate-report/0), sent by their own computer only after their opt-in and Send. COUNTS ONLY: never a file, a path, a phrase, a time or a clip. Against the in-memory
// stand-in for the database; supabase/tests/test_match_labels_1128.py holds the database half. The last tests read files only: the route, db.ts, the SQL and FACES' app must agree.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { handleNode } from '../supabase/functions/node-core/router.ts';
import { FakeNodeWorld } from '../supabase/functions/node-core/fake.ts';

const ALICE = '00000000-0000-4000-8000-00000000a11c';
const BOB = '00000000-0000-4000-8000-0000000000b0';
const P = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
const SHA = (c = 'a') => c.repeat(64);
const REQ = { schema: 'ryagram.compilation-request/0', phrase: 'here we go' };
const BAD = 'That report of checked matches was not valid. Nothing was saved.';
const KEYS = ['ok', 'already', 'credits_held', 'credits_added', 'release_at', 'not_earned'];
// exactly the body FACES' app builds (tools/ryagram_calibrate.py payload(): REPORT_KEYS in this order)
const body = (more = {}) => ({ schema: 'ryagram.calibrate-report/0', project_id: P(1), request_sha256: SHA(), confirmed: 12, rejected: 4, total: 18, repeat_total: 2, repeat_agree: 2, gold: [], opt_in: true, ...more });

function setup() {
  const world = new FakeNodeWorld();
  world.addUser(ALICE, 'alice@example.test', false);
  world.addUser(BOB, 'bob@example.test', false);
  world.compilationsOn.add(ALICE);
  world.compilationsOn.add(BOB);
  world.calibrateOn = true;
  const deps = { db: world, storage: { signUpload: async () => { throw new Error('a report must never sign an upload'); } }, approvalBase: 'https://uselai.com/app', salt: 'salt', maxFileBytes: 1e9 };
  let n = 0;
  const call = async (method, route, { bearer, body: b } = {}) => {
    const h = { 'x-forwarded-for': `10.0.3.${++n % 250}` };
    if (bearer) h.authorization = `Bearer ${bearer}`;
    if (b !== undefined) h['content-type'] = 'application/json';
    const res = await handleNode(new Request('https://x.test/functions/v1/node' + route, { method, headers: h, body: b !== undefined ? JSON.stringify(b) : undefined }), route, deps);
    let j = null; try { j = await res.clone().json(); } catch { /* not json */ }
    return { status: res.status, json: j };
  };
  const signIn = async (who) => {
    const c = await call('POST', '/device/code', { body: { computer_name: 'Sam-PC', app: 'ryagram-desktop' } });
    world.approve(c.json.user_code, who);
    const t = await call('POST', '/device/token', { body: { device_code: c.json.device_code } });
    assert.equal(t.status, 200);
    return t.json.node_token;
  };
  const build = async (bearer, who, p, sha = SHA(), matches = 25) => {      // a build through the real report route
    world.requests.push({ owner: who, project_id: P(p), title: 'film', request: REQ, sha256: sha, updated_at: new Date().toISOString() });   // the fake's addRequest has one fixed fingerprint
    const r = await call('POST', '/node/compilation-report', { bearer, body: { project_id: P(p), request_sha256: sha, state: 'planning' } });
    assert.equal(r.status, 200, JSON.stringify(r.json));
    await call('POST', '/node/compilation-report', { bearer, body: { project_id: P(p), request_sha256: sha, state: 'done', matches } });
  };
  const send = (bearer, b) => call('POST', '/node/calibrate-answers', { bearer, body: b });
  return { world, call, signIn, build, send };
}

test("happy path: FACES' exact body is taken, the answer has ok true and exactly the six keys; one database call, no upload; the same request again is ok with nothing new", async () => {
  const { world, signIn, build, send } = setup();
  const a = await signIn(ALICE);
  await build(a, ALICE, 1);
  world.calls.length = 0;
  const r = await send(a, body());
  assert.equal(r.status, 200, JSON.stringify(r.json));
  assert.deepEqual(Object.keys(r.json), KEYS);
  assert.deepEqual({ ...r.json, release_at: typeof r.json.release_at }, { ok: true, already: false, credits_held: 1, credits_added: 0, release_at: 'string', not_earned: null });
  assert.deepEqual(world.calls.filter((c) => c !== 'hit'), ['node_calibrate_answers']);
  assert.deepEqual(world.calibrated.get(ALICE + '|' + SHA()), { projectId: P(1), requestSha256: SHA(), confirmed: 12, rejected: 4, total: 18, repeatTotal: 2, repeatAgree: 2, gold: [] });
  const again = await send(a, body({ confirmed: 18, rejected: 0 }));
  assert.deepEqual([again.status, again.json.ok, again.json.already, again.json.credits_held, again.json.not_earned], [200, true, true, 0, 'already_sent'], 'a resend: ok, so the app says Sent');
  await build(a, ALICE, 2, SHA('c'));
  const few = await send(a, body({ project_id: P(2), request_sha256: SHA('c'), confirmed: 9, rejected: 9 }));
  assert.deepEqual([few.json.ok, few.json.credits_held, few.json.not_earned], [true, 0, 'too_few']);
});

test('refused by the route before the database: no opt-in, another schema, a file key, a missing or extra key, counts out of range or not adding up, a bad known-answer list', async () => {
  const { world, signIn, build, send } = setup();
  const a = await signIn(ALICE);
  await build(a, ALICE, 1);
  world.calls.length = 0;
  for (const k of ['path', 'file', 'url', 'video', 'Files']) {
    const r = await send(a, { ...body(), [k]: 'C:/x.mp4' });
    assert.deepEqual([r.status, r.json.error, r.json.message], [400, 'invalid_request', 'A report of checked matches holds counts only, never a file, a path or a link.'], k);
  }
  const { opt_in: _o, ...noOpt } = body();
  const bad = [body({ opt_in: false }), body({ opt_in: 'true' }), noOpt, body({ schema: 'ryagram.calibrate-report/1' }), { ...body(), phrase: 'x' },
               body({ project_id: 'x' }), body({ request_sha256: 'A'.repeat(64) }), body({ confirmed: -1 }), body({ total: 201 }), body({ confirmed: 1.5 }), body({ rejected: '4' }),
               body({ confirmed: 15, rejected: 4 }), body({ repeat_agree: 3 }), body({ gold: {} }), body({ gold: Array(7).fill(0).map((_, i) => ({ gold_id: `pd-00${i}`, answer: 'confirm' })) }),
               body({ gold: [{ gold_id: 'pd-001', answer: 'yes' }] }), body({ gold: [{ gold_id: 'x-001', answer: 'confirm' }] }), body({ gold: [{ gold_id: 'pd-001', answer: 'confirm', clip: 'a' }] }),
               body({ gold: [{ gold_id: 'pd-001', answer: 'confirm' }, { gold_id: 'pd-001', answer: 'reject' }] }), body({ gold: ['pd-001'] })];
  for (const b of bad) {
    const r = await send(a, b);
    assert.deepEqual([r.status, r.json.error, r.json.message], [400, 'invalid_request', BAD], JSON.stringify(b).slice(0, 120));
  }
  assert.deepEqual(world.calls.filter((c) => c !== 'hit'), [], 'none of them reached the database');
  assert.equal(world.calibrated.size, 0);
  assert.equal((await send(undefined, body())).status, 401);
  assert.equal((await send('not-a-token', body())).status, 401);
  const ok = await send(a, body({ gold: [{ gold_id: 'pd-001', answer: 'confirm' }, { gold_id: 'pd-002', answer: 'reject' }] }));
  assert.equal(ok.status, 200, 'a well-formed known-answer list passes');
});

test("the database's refusals come back as FIXED sentences, and its own text is never sent", async () => {
  const { world, signIn, build, send } = setup();
  const a = await signIn(ALICE), b = await signIn(BOB);
  await build(a, ALICE, 1);
  const check = async (r, status, error, message) => assert.deepEqual([r.status, r.json.error, r.json.message], [status, error, message]);
  world.calibrateOn = false;
  await check(await send(a, body()), 403, 'calibrate_not_open', 'Checking matches for free renders is not open yet. Nothing was saved.');
  world.calibrateOn = true;
  await check(await send(b, body()), 404, 'not_built_here', 'This computer has not reported a build of that request, so its answers cannot be taken.');
  await check(await send(a, body({ total: 26, confirmed: 20, rejected: 6 })), 400, 'too_many_answers', 'There are more answers than the matches this request found. Nothing was saved.');
  const real = world.calibrateAnswers.bind(world);
  const raise = (code, message) => { world.calibrateAnswers = async () => { throw Object.assign(new Error(message), { code }); }; };
  raise('22023', 'That request was built more than 7 days ago, so its answers can no longer be taken.');
  await check(await send(a, body()), 409, 'too_old', 'That request was built too long ago for its answers to be taken.');
  raise('22023', 'Those answers came faster than a person can play the clips. Nothing was saved.');
  assert.equal((await send(a, body())).json.error, 'too_fast');
  raise('22023', 'secret: relation public.compilation_match_labels said no');
  const r = await send(a, body());
  assert.deepEqual([r.status, r.json.message], [400, BAD]);
  assert.ok(!JSON.stringify(r.json).includes('secret'));
  world.calibrateAnswers = async () => ({ ok: true, already: 'no', credits_held: -1, credits_added: 2.5, release_at: 7, not_earned: 'because the pack said so', extra: 'x' });
  assert.deepEqual((await send(a, body())).json, { ok: true, already: false, credits_held: 0, credits_added: 0, release_at: null, not_earned: null }, 'only the closed keys, whole numbers, closed reasons');
  world.calibrateAnswers = real;
  world.compilationsOn.delete(ALICE);
  await check(await send(a, body()), 403, 'not_open', 'Compilations are not open for this account yet.');
});

// ------------------------------------------------------------------ the contract, by reading files only
const read = (p) => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const SQL = read('supabase/migrations/20261128000400_compilation_match_labels.sql');
const ROUTER = read('supabase/functions/node-core/router.ts');
const DB = read('supabase/functions/node/db.ts');
const fnBody = SQL.slice(SQL.indexOf('create function public.node_calibrate_answers('), SQL.indexOf('create function public.my_match_labels_get('));
const set = (a) => [...new Set(a)].sort();

test('contract: db.ts calls the SQL function with its exact argument types, and only node_runner may run it', () => {
  assert.match(SQL, /create function public\.node_calibrate_answers\(p_access_hash text, p_project uuid, p_request_sha256 text, p_confirmed int, p_rejected int, p_total int,\s+p_repeat_total int, p_repeat_agree int, p_gold jsonb\) returns jsonb/);
  assert.match(DB, /"node_calibrate_answers", \["text", "uuid", "text", "int", "int", "int", "int", "int", "jsonb"\],\s+\[accessHash, r\.projectId, r\.requestSha256, r\.confirmed, r\.rejected, r\.total, r\.repeatTotal, r\.repeatAgree, JSON\.stringify\(r\.gold\)\]/);
  assert.match(SQL, /grant execute on function public\.node_calibrate_answers\(text, uuid, text, int, int, int, int, int, jsonb\) to node_runner;/);
  assert.doesNotMatch(SQL, /grant execute on function public\.node_calibrate_answers\([^)]*\) to [^;]*authenticated/);
});

test('contract: every router pattern matches a real SQL refusal with the same errcode, every SQL refusal has a fixed sentence, and the closed reasons agree', () => {
  const raises = [...fnBody.matchAll(/raise exception '((?:[^']|'')*)'(?:, [^;]*?)? using errcode = '([0-9A-Z]{5})'/g)].map((m) => [m[1].replace(/''/g, "'"), m[2]]);
  assert.ok(raises.length >= 8, `found ${raises.length} refusals`);
  const table = ROUTER.slice(ROUTER.indexOf('const CALIBRATE_REFUSALS'), ROUTER.indexOf('function calibrateRefusal'));
  const rows = [...table.matchAll(/\["([0-9A-Z]{5})", \/((?:[^/\\]|\\.)+)\/i?, \d{3}, "([a-z_]+)"/g)].map((m) => [m[1], new RegExp(m[2], 'i'), m[3]]);
  assert.ok(rows.length >= 8);
  for (const [code, re, error] of rows) {
    if (re.source === '.') continue;
    assert.ok(raises.some(([w, c]) => c === code && re.test(w)), `${error}: no SQL refusal with ${code} matches ${re}`);
  }
  for (const [w, c] of raises) assert.ok(rows.find(([code, re]) => code === c && re.test(w)), `the SQL refusal "${w}" (${c}) has no fixed sentence in the route`);
  const sqlWhy = set([...fnBody.matchAll(/why := '([a-z_]+)'/g)].map((m) => m[1]).concat([...fnBody.matchAll(/'not_earned', '([a-z_]+)'/g)].map((m) => m[1])));
  assert.deepEqual(set(JSON.parse(ROUTER.match(/const NOT_EARNED = (\[[^\]]*\]);/)[1])), sqlWhy);
});

test("contract: the route takes exactly FACES' report keys and schema (tools/ryagram_calibrate.py), and the route name the app calls", () => {
  const keys = JSON.parse(ROUTER.match(/const CALIBRATE_KEYS = (\[[^\]]*\]);/)[1]);
  assert.deepEqual(keys, ['schema', 'project_id', 'request_sha256', 'confirmed', 'rejected', 'total', 'repeat_total', 'repeat_agree', 'gold', 'opt_in']);
  assert.match(ROUTER, /const CALIBRATE_SCHEMA = "ryagram\.calibrate-report\/0";/);
  assert.match(ROUTER, /const CALIBRATE_ROUTE = "\/node\/calibrate-answers";/);
  const app = 'tools/ryagram_calibrate.py';
  if (fs.existsSync(new URL(`../${app}`, import.meta.url))) {                                 // on a branch that carries FACES' v11 app: the two sides are compared directly
    const py = read(app);
    assert.match(py, /CALIBRATE_ROUTE = "\/node\/calibrate-answers"/);
    assert.match(py, /REPORT_SCHEMA = "ryagram\.calibrate-report\/0"/);
    assert.deepEqual(JSON.parse(py.match(/REPORT_KEYS = (\([^)]*\))/)[1].replace(/^\(/, '[').replace(/\)$/, ']')), keys);
  }
});
