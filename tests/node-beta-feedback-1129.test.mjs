// POST /node/beta-feedback (BUILDER 11-29, migrations/20261129000100_beta_feedback.sql, NOT APPLIED): the desktop app's own "Tell us what broke" button. One closed choice about a Beta part,
// optionally about one of the person's own builds or projects, and an optional short note; never a file, a path or a link. Against the in-memory stand-in; supabase/tests/test_beta_feedback_1129.py
// holds the database half. The last tests read files only: the route, db.ts and the SQL must agree on names, types, the closed lists and the refusal sentences.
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
const BAD = 'That feedback was not valid.';
const fb = (more = {}) => ({ part: 'compilations_app', subject_kind: 'none', subject_id: null, choice: 'broke', note: 'The bar stopped at the last video.', ...more });

function setup() {
  const world = new FakeNodeWorld();
  world.addUser(ALICE, 'alice@example.test', false);
  world.addUser(BOB, 'bob@example.test', false);
  world.compilationsOn.add(ALICE);
  const deps = { db: world, storage: { signUpload: async () => { throw new Error('feedback must never sign an upload'); } }, approvalBase: 'https://uselai.com/app', salt: 'salt', maxFileBytes: 1e9 };
  let n = 0;
  const call = async (method, route, { bearer, body } = {}) => {
    const h = { 'x-forwarded-for': `10.0.4.${++n % 250}` };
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
  const send = (bearer, body) => call('POST', '/node/beta-feedback', { bearer, body });
  return { world, call, signIn, send };
}

test('happy path: the choice and the note go to the database once, the answer is exactly saved, id and left_today; about the person\'s own build too', async () => {
  const { world, call, signIn, send } = setup();
  const a = await signIn(ALICE);
  world.calls.length = 0;
  const r = await send(a, fb());
  assert.equal(r.status, 200, JSON.stringify(r.json));
  assert.deepEqual(r.json, { saved: true, id: 1, left_today: 29 });
  assert.deepEqual(world.calls.filter((c) => c !== 'hit'), ['node_beta_feedback']);
  assert.deepEqual(world.feedback[0], { owner: ALICE, part: 'compilations_app', subjectKind: 'none', subjectId: null, choice: 'broke', note: 'The bar stopped at the last video.' });
  world.addRequest(ALICE, P(1), 'film', REQ);
  const run = (await call('POST', '/node/compilation-report', { bearer: a, body: { project_id: P(1), request_sha256: SHA, state: 'planning' } })).json.run_id;
  const r2 = await send(a, fb({ subject_kind: 'compilation_run', subject_id: String(run), choice: 'wrong_result', note: null }));
  assert.deepEqual([r2.status, r2.json.saved], [200, true]);
  const r3 = await send(a, fb({ part: 'zoom_map', subject_kind: 'map_view', subject_id: '39-39113-2024', note: null }));
  assert.deepEqual([r3.status, r3.json.saved], [200, true], 'GEO 14:34: the zoom map and a map view');
  const { note: _n, ...noNote } = fb({ choice: 'worked' });
  assert.equal((await send(a, noNote)).status, 200, 'the note may be left out');
});

test('refused by the route before the database: a file key, any other key, a part, choice or kind outside the closed lists, a subject that does not fit, a note that is not text', async () => {
  const { world, signIn, send } = setup();
  const a = await signIn(ALICE);
  world.calls.length = 0;
  for (const k of ['path', 'file', 'url', 'video']) {
    const r = await send(a, { ...fb(), [k]: 'C:/x.mp4' });
    assert.deepEqual([r.status, r.json.error, r.json.message], [400, 'invalid_request', 'Feedback holds a choice and a short note only, never a file, a path or a link.'], k);
  }
  const bad = [{ ...fb(), rating: 5 }, fb({ part: 'Compilations' }), fb({ part: '' }), fb({ part: 7 }), fb({ choice: 'great' }), fb({ choice: null }), fb({ subject_kind: 'film' }),
               fb({ subject_kind: 'none', subject_id: '12' }), fb({ subject_kind: 'project', subject_id: null }), fb({ subject_kind: 'project', subject_id: 'a/b' }),
               fb({ subject_kind: 'game_room', subject_id: 'x'.repeat(65) }), fb({ note: 42 }), fb({ note: 'x'.repeat(2001) })];
  for (const b of bad) {
    const r = await send(a, b);
    assert.deepEqual([r.status, r.json.error, r.json.message], [400, 'invalid_request', BAD], JSON.stringify(b).slice(0, 100));
  }
  assert.deepEqual(world.calls.filter((c) => c !== 'hit'), [], 'none of them reached the database');
  assert.equal((await send(undefined, fb())).status, 401);
  assert.equal((await send('not-a-token', fb())).status, 401);
});

test("the database's refusals come back as FIXED sentences, never its own text", async () => {
  const { world, signIn, send } = setup();
  const a = await signIn(ALICE), b = await signIn(BOB);
  const check = async (r, status, error, message) => assert.deepEqual([r.status, r.json.error, r.json.message], [status, error, message]);
  await check(await send(a, fb({ part: 'no_such_part' })), 400, 'part_closed', 'That part of Ryagram is not taking feedback.');
  await check(await send(b, fb({ subject_kind: 'compilation_run', subject_id: '1' })), 404, 'not_yours', 'That build is not one of yours.');
  await check(await send(a, fb({ note: 'x'.repeat(301) })), 400, 'note_too_long', 'The note is at most 300 characters.');
  await check(await send(a, fb({ note: 'it broke on C:\\Clips\\a.mp4' })), 400, 'note_has_path', 'Leave out file names, folders and links: say what happened in your own words.');
  const real = world.betaFeedback.bind(world);
  const raise = (code, message) => { world.betaFeedback = async () => { throw Object.assign(new Error(message), { code }); }; };
  raise('22023', 'Leave out email addresses: we already know which account sent this.');
  await check(await send(a, fb()), 400, 'note_has_address', 'Leave out email addresses: we already know which account sent this.');
  raise('PT404', 'That project is not one of yours.');
  await check(await send(a, fb()), 404, 'not_yours', 'That project is not one of yours.');
  raise('PT429', 'You have sent 30 notes today. Thank you: try again tomorrow.');
  await check(await send(a, fb()), 429, 'too_many', 'You have sent 30 notes today. Thank you: try again tomorrow.');
  raise('22023', 'secret: relation public.beta_feedback said no');
  const r = await send(a, fb());
  assert.deepEqual([r.status, r.json.message], [400, BAD]);
  assert.ok(!JSON.stringify(r.json).includes('secret'));
  world.betaFeedback = async () => ({ saved: true, id: -4, left_today: 2.5, owner: BOB });
  assert.deepEqual((await send(a, fb())).json, { saved: true, id: 0, left_today: 0 }, 'only the three keys, whole numbers');
  world.betaFeedback = real;
});

// ------------------------------------------------------------------ the contract, by reading files only
const read = (p) => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const SQL = read('supabase/migrations/20261129000100_beta_feedback.sql');
const ROUTER = read('supabase/functions/node-core/router.ts');
const DB = read('supabase/functions/node/db.ts');
const core = SQL.slice(SQL.indexOf('create function ryagram_private.beta_feedback_add('), SQL.indexOf('-- ---------------------------------------------------------------------------------------------------- the person\'s calls'));
const set = (a) => [...new Set(a)].sort();

test('contract: db.ts calls the SQL function with its exact argument types, and only node_runner may run it', () => {
  assert.match(SQL, /create function public\.node_beta_feedback\(p_access_hash text, p_part text, p_subject_kind text, p_subject_id text, p_choice text, p_note text\) returns jsonb/);
  assert.match(DB, /"node_beta_feedback", \["text", "text", "text", "text", "text", "text"\],\s+\[accessHash, f\.part, f\.subjectKind, f\.subjectId, f\.choice, f\.note\]/);
  assert.match(SQL, /grant execute on function public\.node_beta_feedback\(text, text, text, text, text, text\) to node_runner;/);
  assert.doesNotMatch(SQL, /grant execute on function public\.node_beta_feedback\([^)]*\) to [^;]*authenticated/);
});

test('contract: the closed lists agree, every router pattern matches a real SQL sentence, and every SQL sentence has a fixed copy', () => {
  const sqlChoices = JSON.parse('[' + SQL.match(/choice in \(([^)]*)\)\),\n/)[1].replace(/'/g, '"') + ']');
  assert.deepEqual(set(JSON.parse(ROUTER.match(/const FEEDBACK_CHOICES = (\[[^\]]*\]);/)[1])), set(sqlChoices));
  const sqlKinds = JSON.parse('[' + SQL.match(/subject_kind in \(([^)]*)\)\),\n/)[1].replace(/'/g, '"') + ']');
  assert.deepEqual(set(JSON.parse(ROUTER.match(/const FEEDBACK_KINDS = (\[[^\]]*\]);/)[1])), set(sqlKinds));
  const checker = SQL.slice(SQL.indexOf('create function ryagram_private.beta_note_problem('), SQL.indexOf('create function ryagram_private.beta_feedback_add('));
  const src = (core + checker).replace(/' \|\| p_max \|\| '/g, '300');                                     // the length sentence is built with the rule's number
  const words = [...src.matchAll(/(?:raise exception|p_problem :=) '((?:[^']|'')*)'/g)].map((m) => m[1].replace(/''/g, "'"));
  assert.ok(words.length >= 8, `found ${words.length}`);
  const table = ROUTER.slice(ROUTER.indexOf('const FEEDBACK_REFUSALS'), ROUTER.indexOf('function feedbackRefusal'));
  const rows = [...table.matchAll(/\["([0-9A-Z]{5})", \/((?:[^/\\]|\\.)+)\/i?, \d{3}, "([a-z_]+)", "((?:[^"\\]|\\.)*)"\]/g)].map((m) => [m[1], new RegExp(m[2], 'i'), m[3], m[4]]);
  for (const [, re, error] of rows) if (re.source !== '.') assert.ok(words.some((w) => re.test(w)), `${error}: no SQL sentence matches ${re}`);
  for (const [, re, , text] of rows) if (re.source !== '.' && !/\d/.test(text)) assert.ok(words.includes(text), `the fixed copy "${text}" is not the SQL's own sentence`);
});
