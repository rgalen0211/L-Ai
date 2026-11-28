// POST /node/compilation-labels (BUILDER 11-28, migrations/20261128000400_compilation_match_labels.sql, NOT APPLIED): the person's yes / no / can't-tell for each match of a FINISHED build,
// sent by their own computer as one line of c, r, u letters. LABELS AND COUNTS ONLY: never a file, a path, a phrase, a time or a clip. Against the in-memory stand-in for the database;
// supabase/tests/test_match_labels_1128.py holds the database half. The last tests read files only: the route, db.ts and the SQL must agree on names, types and refusal sentences.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { handleNode } from '../supabase/functions/node-core/router.ts';
import { FakeNodeWorld } from '../supabase/functions/node-core/fake.ts';

const ALICE = '00000000-0000-4000-8000-00000000a11c';
const BOB = '00000000-0000-4000-8000-0000000000b0';
const P = (n) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
const SHA = 'a'.repeat(64);
const REQ = { schema: 'ryagram.compilation-request/0', phrase: 'here we go' };
const MIX = 'c'.repeat(14) + 'r'.repeat(6) + 'u'.repeat(5);
const BAD = "The labels are one letter per match: c (yes), r (no) or u (can't tell), at most 1000. Nothing was saved.";
const KEYS = ['saved', 'confirmed', 'rejected', 'unsure', 'credits_held', 'credits_added', 'release_at', 'not_earned'];

function setup() {
  const world = new FakeNodeWorld();
  world.addUser(ALICE, 'alice@example.test', false);
  world.addUser(BOB, 'bob@example.test', false);
  world.compilationsOn.add(ALICE);
  world.compilationsOn.add(BOB);
  world.labelsOn = true;
  const deps = { db: world, storage: { signUpload: async () => { throw new Error('labels must never sign an upload'); } }, approvalBase: 'https://uselai.com/app', salt: 'salt', maxFileBytes: 1e9 };
  let n = 0;
  const call = async (method, route, { bearer, body } = {}) => {
    const h = { 'x-forwarded-for': `10.0.2.${++n % 250}` };
    if (bearer) h.authorization = `Bearer ${bearer}`;
    if (body !== undefined) h['content-type'] = 'application/json';
    const res = await handleNode(new Request('https://x.test/functions/v1/node' + route, { method, headers: h, body: body !== undefined ? JSON.stringify(body) : undefined }), route, deps);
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
  const build = async (bearer, who, p, matches = 25, end = 'done') => {     // a build through the real report route
    world.addRequest(who, P(p), 'film', REQ);
    const r = await call('POST', '/node/compilation-report', { bearer, body: { project_id: P(p), request_sha256: SHA, state: 'planning' } });
    assert.equal(r.status, 200, JSON.stringify(r.json));
    if (end) await call('POST', '/node/compilation-report', { bearer, body: { project_id: P(p), request_sha256: SHA, state: end, matches } });
    return r.json.run_id;
  };
  const labels = (bearer, body) => call('POST', '/node/compilation-labels', { bearer, body });
  return { world, call, signIn, build, labels };
}

test('happy path: the counts and the held free render come back, exactly the eight keys; one database call, no upload', async () => {
  const { world, signIn, build, labels } = setup();
  const a = await signIn(ALICE);
  const run = await build(a, ALICE, 1);
  world.calls.length = 0;
  const r = await labels(a, { run_id: run, words_id: 'match-labels-1', labels: MIX });
  assert.equal(r.status, 200, JSON.stringify(r.json));
  assert.deepEqual(Object.keys(r.json), KEYS);
  assert.deepEqual({ ...r.json, release_at: typeof r.json.release_at }, { saved: true, confirmed: 14, rejected: 6, unsure: 5, credits_held: 1, credits_added: 0, release_at: 'string', not_earned: null });
  assert.deepEqual(world.calls.filter((c) => c !== 'hit'), ['node_compilation_labels']);
  assert.equal(world.labelled.get(run), MIX);
  const few = await labels(a, { run_id: await build(a, ALICE, 2), words_id: 'match-labels-1', labels: 'u'.repeat(25) });
  assert.deepEqual([few.json.credits_held, few.json.not_earned], [0, 'too_few']);
});

test('refused by the route before the database: a file key, any other key, a bad run id, words id or letters', async () => {
  const { world, signIn, build, labels } = setup();
  const a = await signIn(ALICE);
  const run = await build(a, ALICE, 1);
  const ok = { run_id: run, words_id: 'match-labels-1', labels: MIX };
  world.calls.length = 0;
  for (const k of ['path', 'file', 'url', 'video', 'Paths']) {
    const r = await labels(a, { ...ok, [k]: 'C:/x.mp4' });
    assert.deepEqual([r.status, r.json.error, r.json.message], [400, 'invalid_request', 'Labels hold letters only, never a file, a path or a link.'], k);
  }
  const bad = [{ ...ok, phrase: 'x' }, { ...ok, run_id: String(run) }, { ...ok, run_id: 0 }, { ...ok, run_id: 1.5 }, { ...ok, run_id: null }, { words_id: ok.words_id, labels: MIX },
               { ...ok, words_id: 'match-labels-x' }, { ...ok, words_id: 7 }, { ...ok, labels: '' }, { ...ok, labels: 'cx' }, { ...ok, labels: 'C' }, { ...ok, labels: 'c'.repeat(1001) },
               { ...ok, labels: ['c'] }, { ...ok, labels: 'c r' }];
  for (const body of bad) {
    const r = await labels(a, body);
    assert.deepEqual([r.status, r.json.error, r.json.message], [400, 'invalid_request', BAD], JSON.stringify(body).slice(0, 80));
  }
  assert.deepEqual(world.calls.filter((c) => c !== 'hit'), [], 'none of them reached the database');
  assert.equal(world.labelled.size, 0);
  assert.equal((await labels(undefined, ok)).status, 401);
  assert.equal((await labels('not-a-token', ok)).status, 401);
});

test("the database's refusals come back as FIXED sentences", async () => {
  const { world, signIn, build, labels } = setup();
  const a = await signIn(ALICE), b = await signIn(BOB);
  const run = await build(a, ALICE, 1);
  const body = (more = {}) => ({ run_id: run, words_id: 'match-labels-1', labels: MIX, ...more });
  const check = async (r, status, error, message) => assert.deepEqual([r.status, r.json.error, r.json.message], [status, error, message]);
  world.labelsOn = false;
  await check(await labels(a, body()), 403, 'labels_not_open', 'Labelling matches for free renders is not open yet. Nothing was saved.');
  world.labelsOn = true;
  await check(await labels(a, body({ words_id: 'match-labels-2' })), 400, 'words_old', 'The app showed words that are not the current ones about how labels are used. Update the app; nothing was saved.');
  await check(await labels(b, body()), 404, 'not_yours', 'That build is not one of yours.');
  await check(await labels(a, body({ labels: MIX + 'c' })), 400, 'wrong_count', 'There must be one label for each match this build reported. Nothing was saved.');
  const live = await build(a, ALICE, 2, 25, null);
  await check(await labels(a, body({ run_id: live })), 409, 'not_finished', 'Only a finished build can be labelled.');
  assert.equal((await labels(a, body())).status, 200);
  await check(await labels(a, body()), 409, 'already_labelled', 'That build was already labelled.');
  world.compilationsOn.delete(ALICE);
  await check(await labels(a, body()), 403, 'not_open', 'Compilations are not open for this account yet.');
});

test("the database's own text is never sent, and odd numbers or words from it are cleaned", async () => {
  const { world, signIn, build, labels } = setup();
  const a = await signIn(ALICE);
  const run = await build(a, ALICE, 1);
  const body = { run_id: run, words_id: 'match-labels-1', labels: MIX };
  const real = world.compilationLabels.bind(world);
  const raise = (code, message) => { world.compilationLabels = async () => { throw Object.assign(new Error(message), { code }); }; };
  raise('22023', 'secret table public.compilation_match_labels said no');
  let r = await labels(a, body);
  assert.deepEqual([r.status, r.json.message], [400, BAD]);
  assert.ok(!JSON.stringify(r.json).includes('secret'));
  raise('22023', 'That build ended more than 7 days ago, so it can no longer be labelled.');
  r = await labels(a, body);
  assert.deepEqual([r.status, r.json.error, r.json.message], [409, 'too_old', 'That build ended too long ago to be labelled.']);
  raise('22023', 'Those labels came faster than a person can watch the matches. Watch each one, then send them again; nothing was saved.');
  r = await labels(a, body);
  assert.deepEqual([r.status, r.json.error], [429, 'too_fast']);
  raise('PT429', 'Too many tries. Wait a few minutes and try again.');
  assert.deepEqual((await labels(a, body)).json.error, 'too_many_tries');
  world.compilationLabels = async () => ({ saved: true, confirmed: -3, rejected: 2.5, unsure: '9', credits_held: 1, credits_added: 0, release_at: 42, not_earned: 'because the gold check failed', extra: 'x' });
  r = await labels(a, body);
  assert.deepEqual(r.json, { saved: true, confirmed: 0, rejected: 0, unsure: 0, credits_held: 1, credits_added: 0, release_at: null, not_earned: null }, 'only the closed keys, only whole numbers, only the closed reasons');
  world.compilationLabels = real;
});

// ------------------------------------------------------------------ the contract, by reading files only
const read = (p) => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const SQL = read('supabase/migrations/20261128000400_compilation_match_labels.sql');
const ROUTER = read('supabase/functions/node-core/router.ts');
const DB = read('supabase/functions/node/db.ts');
const fnBody = SQL.slice(SQL.indexOf('create function public.node_compilation_labels('), SQL.indexOf('create function public.my_match_labels_get('));

test('contract: db.ts calls the SQL function with its exact argument types, and only node_runner may run it', () => {
  assert.match(SQL, /create function public\.node_compilation_labels\(p_access_hash text, p_run bigint, p_words_id text, p_labels text\) returns jsonb/);
  assert.match(DB, /this\.scalar<CompilationLabelsResult>\("node_compilation_labels", \["text", "bigint", "text", "text"\], \[accessHash, runId, wordsId, labels\]\)/);
  assert.match(SQL, /grant execute on function public\.node_compilation_labels\(text, bigint, text, text\) to node_runner;/);
  assert.doesNotMatch(SQL, /grant execute on function public\.node_compilation_labels\([^)]*\) to [^;]*authenticated/);
});

test('contract: every router pattern matches a real SQL refusal with the same errcode, and the closed reasons agree', () => {
  const raises = [...fnBody.matchAll(/raise exception '((?:[^']|'')*)'(?:, [^;]*?)? using errcode = '([0-9A-Z]{5})'/g)].map((m) => [m[1].replace(/''/g, "'"), m[2]]);
  assert.ok(raises.length >= 10, `found ${raises.length} refusals`);
  const table = ROUTER.slice(ROUTER.indexOf('const LABELS_REFUSALS'), ROUTER.indexOf('function labelsRefusal'));
  const rows = [...table.matchAll(/\["([0-9A-Z]{5})", \/((?:[^/\\]|\\.)+)\/i?, \d{3}, "([a-z_]+)"/g)].map((m) => [m[1], new RegExp(m[2], 'i'), m[3]]);
  for (const [code, re, error] of rows) {
    if (re.source === '.') continue;                                                         // the catch-all of its code
    const hits = raises.filter(([w, c]) => c === code && re.test(w));
    assert.ok(hits.length >= 1, `${error}: no SQL refusal with ${code} matches ${re}`);
  }
  for (const [w, c] of raises) {
    const first = rows.find(([code, re]) => code === c && re.test(w));
    assert.ok(first, `the SQL refusal "${w}" (${c}) has no fixed sentence in the route`);
  }
  const sqlWhy = set([...fnBody.matchAll(/why := '([a-z_]+)'/g)].map((m) => m[1]));
  const routeWhy = set(JSON.parse(ROUTER.match(/const NOT_EARNED = (\[[^\]]*\]);/)[1]));
  assert.deepEqual(routeWhy, sqlWhy);
});
const set = (a) => [...new Set(a)].sort();
