// Games v2 (GAMES 11-29): assets/game-room-server.js, the page side of BUILDER's server rooms. A fake client.rpc plays the server's answers; and, when this repo
// holds BUILDER's branch (commit 8352af01, migration 20261127001000_game_rooms.sql), the code alphabet, the code shape and every refusal word are compared with
// the server's own source, so the page cannot drift from the server. Invented names only.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { execFileSync } from 'node:child_process';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const SRC_FILE = process.env.GAME_ROOM_SERVER_JS || 'assets/game-room-server.js';          // a scratch copy, for must-fail runs
const SRC = process.env.GAME_ROOM_SERVER_JS ? fs.readFileSync(SRC_FILE, 'utf8') : read(SRC_FILE);
const w = {};
vm.runInNewContext(SRC, { window: w });
const S = w.ryagramGameRoomServer;
const J = x => JSON.parse(JSON.stringify(x));

function fakeClient(answers) {
  const calls = [];
  return { calls, rpc: async (name, params) => { calls.push([name, J(params)]); const a = answers[name]; if (a instanceof Error) throw a; return typeof a === 'function' ? a(params) : a; } };
}
const MIGRATION = (() => {
  try { return execFileSync('git', ['show', '8352af01:supabase/migrations/20261127001000_game_rooms.sql'], { cwd: new URL('..', import.meta.url), encoding: 'utf8' }); } catch { return null; }
})();

test('the code: 12 of the server\'s 31 letters and digits, typed in any case with spaces or dashes; shown XXXX-XXXX-XXXX', () => {
  assert.equal(S.normCode(' abcd-efgh jkmn '), 'ABCDEFGHJKMN'); assert.equal(S.showCode('abcdefghjkmn'), 'ABCD-EFGH-JKMN');
  assert.ok(S.isCode('2345-6789-ABCD')); assert.ok(S.isCode('zzzz yyyy xxxx'));
  for (const bad of ['ABCD-EFGH-JKM', 'ABCD-EFGH-JKMNP', 'ABCD-EFGH-JKMI', 'ABCD-EFGH-JKML', 'ABCD-EFGH-JKMO', 'ABCD-EFGH-JKM0', 'ABCD-EFGH-JKM1', '']) assert.equal(S.isCode(bad), false, bad);
  assert.equal(S.LETTERS.length, 31); assert.ok(Object.isFrozen(S));
});

test('host calls: the right rpc name and arguments; the server\'s answer as it came; a refusal or a dropped connection in words, never a throw', async () => {
  const c = fakeClient({
    game_room_open: { data: { room_id: 'r-1', code: 'ABCD-EFGH-JKMN', channel: 'ryagram-game-' + 'a'.repeat(64), seats: 12, locked: false, beat_seconds: 60, idle_minutes: 15 }, error: null },
    game_room_beat: { data: { players: [{ player_id: 'pidAna0001', name: 'Ana' }], removed: [] }, error: null },
    game_room_lock: { data: null, error: { message: 'Only the host of this room can do that.' } },
    game_room_kick: new Error('offline'),
    game_room_seats: { data: { seats: 6 }, error: null }, game_room_allow: { data: {}, error: null }, game_room_close: { data: null, error: null },
  });
  const o = await S.open(c, 'HOSTPUBKEY0123456789');
  assert.deepEqual(J(o), { ok: true, room_id: 'r-1', code: 'ABCD-EFGH-JKMN', channel: 'ryagram-game-' + 'a'.repeat(64), seats: 12, locked: false, beat_seconds: 60, idle_minutes: 15 });
  assert.deepEqual(c.calls[0], ['game_room_open', { p_host_key: 'HOSTPUBKEY0123456789' }]);
  assert.equal((await S.beat(c, 'r-1')).players[0].name, 'Ana');
  assert.deepEqual(J(await S.lock(c, 'r-1', true)), { ok: false, words: 'Only the host of this room can do that.' });
  let kicked;
  await assert.doesNotReject(async () => { kicked = await S.kick(c, 'r-1', 'pidAna0001'); }, 'MUST-FAIL: a dropped connection never throws');
  assert.deepEqual(J(kicked), { ok: false, words: 'The game room did not answer. Check your connection and try again.' });
  await S.seats(c, 'r-1', 6); await S.allow(c, 'r-1', 'pidAna0001'); await S.close(c, 'r-1');
  assert.deepEqual(c.calls.slice(1).map(x => x[0]), ['game_room_beat', 'game_room_lock', 'game_room_kick', 'game_room_seats', 'game_room_allow', 'game_room_close']);
  assert.deepEqual(c.calls[2][1], { p_room: 'r-1', p_locked: true }); assert.deepEqual(c.calls[4][1], { p_room: 'r-1', p_seats: 6 });
});

test('a phone\'s join: the code sent as the server normalises it; the seat token ONLY on a rejoin; the server\'s refusal words as they came', async () => {
  let answer = { data: { ok: true, channel: 'ryagram-game-' + 'b'.repeat(64), host_key: 'HOSTPUBKEY0123456789', seats: 12, name: 'Ana', rejoined: false, seat_token: 'T'.repeat(60) }, error: null };
  const c = fakeClient({ game_room_join: () => answer });
  const ok = await S.join(c, { code: 'abcd efgh-jkmn', pid: 'pidAna0001', name: 'Ana' });
  assert.equal(ok.ok, true); assert.equal(ok.seat_token, 'T'.repeat(60));
  assert.deepEqual(c.calls[0], ['game_room_join', { p_code: 'ABCDEFGHJKMN', p_player_id: 'pidAna0001', p_name: 'Ana' }], 'MUST-FAIL: a first join sends no seat token');
  await S.join(c, { code: 'ABCD-EFGH-JKMN', pid: 'pidAna0001', name: 'Ana', seatToken: 'T'.repeat(60) });
  assert.equal(c.calls[1][1].p_seat_token, 'T'.repeat(60), 'a rejoin sends its token');
  for (const [problem, words] of [['wrong_code', "No open room has that code. Check the letters on the host's screen."], ['locked', 'The room is locked. Ask the host to unlock it.'],
    ['slow_down', 'Too many tries. Wait a minute and try again.'], ['removed', 'The host removed you from this game.']]) {
    answer = { data: { ok: false, problem, words }, error: null };
    assert.deepEqual(J(await S.join(c, { code: 'ABCD-EFGH-JKMN', pid: 'p', name: 'Ana' })), { ok: false, problem, words });
  }
  answer = { data: { ok: true, channel: 3 }, error: null };
  assert.equal((await S.join(c, { code: 'ABCD-EFGH-JKMN', pid: 'p', name: 'Ana' })).ok, false, 'MUST-FAIL: a good-looking answer without a channel and a host key is never a join');
  let dropped;
  await assert.doesNotReject(async () => { dropped = await S.join(fakeClient({ game_room_join: new Error('offline') }), { code: 'ABCD-EFGH-JKMN', pid: 'p', name: 'Ana' }); }, 'MUST-FAIL: a dropped join never throws');
  assert.deepEqual(J(dropped), { ok: false, problem: 'network', words: 'The game room did not answer. Check your connection and try again.' });
});

test('MUST-FAIL: the file makes no request of its own besides client.rpc, touches no storage and never logs (the seat token cannot leak through it)', () => {
  for (const bad of [/fetch\(/, /XMLHttpRequest/, /sendBeacon/, /localStorage/, /sessionStorage/, /document\.cookie/, /console\./, /indexedDB/]) assert.ok(!bad.test(SRC), String(bad));
  assert.ok(!/[^\x00-\x7f]/.test(SRC), 'plain ASCII');
});

test('the same rules as BUILDER\'s server source (8352af01): the alphabet, the code shape and every refusal word', { skip: MIGRATION ? false : 'BUILDER\'s branch 8352af01 is not in this repo: NOT RUN (never a pass)' }, () => {
  assert.ok(MIGRATION.includes(`a constant text := '${S.LETTERS}'`), 'the alphabet');
  assert.ok(MIGRATION.includes("if c !~ '^[2-9A-HJKMNP-Z]{12}$' then"), 'the code shape');
  assert.ok(MIGRATION.includes("regexp_replace(coalesce(p_code, ''), '[[:space:]-]', '', 'g')"), 'the normalising');
  const problems = [...MIGRATION.matchAll(/'problem', '([a-z_]+)'/g)].map(m => m[1]);
  for (const p of new Set(problems)) assert.ok(S.PROBLEMS.includes(p), `the page knows the server's problem ${p}`);
  for (const p of S.PROBLEMS) assert.ok(problems.includes(p), `the server answers the page's problem ${p}`);
});
