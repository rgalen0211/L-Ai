// Planted faults for Games v2 on the server rooms (GAMES 11-29): the host (assets/app-games.js, the GAMES V2 HOST tests in tests/games-live-1127.test.mjs) and the
// phone (assets/game-phone-live.js, the GAMES V2 PHONE test in tests/game-phone-holds.test.mjs). Each fault is written into its file, the test must FAIL with an
// assertion (a crash does not count), and the file is put back byte for byte. The unbroken code must pass first. Run alone, in a clean tree:
//   node tests/games_v2_mutants.mjs        rc 0 every fault caught, 1 a fault missed or a bad baseline
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const HOST = ['assets/app-games.js', 'tests/games-live-1127.test.mjs'], PHONE = ['assets/game-phone-live.js', 'tests/game-phone-holds.test.mjs'];
// [files, name, [[from, to], ...]]: one fault may need two edits (a check and its backstop)
const M = [
  [HOST, 'a join from a player id the server did not seat is taken', [["      if (RS && m.t === 'join' && !(await serverSeated(m.pid))) return;", '']]],
  [HOST, 'an unknown player id asks the server every time (a flood costs a beat each)', [['      if (!srv.inflight && now() - srv.last < 1500) return false;\n', '']]],
  [HOST, 'a beat the server refuses leaves the room open', [['if (r && !r.ok && !s.closed) idleClose();', '']]],
  [HOST, 'Remove never reaches the server', [[" srvDo('kick', pid);", '']]],
  [HOST, 'the code is made from the key again', [['s.code = RS.normCode(o.code);', 's.code = await Room.codeOf(s.pair.pub);']]],
  [PHONE, 'the phone subscribes before the server says yes', [['        if (RS) {          // Games v2: the server first', '        if (false) {          // Games v2: the server first']]],
  [PHONE, 'a welcome from any key is taken (the first-line pin check AND the server-mode check removed; either alone still holds)', [
    ['            if (!m.pub || (pinned && m.pub !== pinned)) return;', '            if (!m.pub) return;'],
    ['            } else if (m.pub !== pinned || done) return;', '            } else if (done) return;']]],
  [PHONE, 'a first join sends a seat token', [["seatToken: seatFor === s.code + '|' + s.pid ? seatToken : null", "seatToken: seatToken || 'x'.repeat(60)"]]],
];
const run = test => spawnSync(process.execPath, ['--test', '--test-name-pattern', 'GAMES V2', test], { cwd: root, encoding: 'utf8' });
const caught = r => r.status === 1 && /AssertionError/.test(r.stdout + r.stderr) && !/SyntaxError|ReferenceError/.test(r.stdout + r.stderr);
const b1 = run(HOST[1]), b2 = run(PHONE[1]);
console.log(`baseline rc ${b1.status} / ${b2.status}`);
if (b1.status !== 0 || b2.status !== 0) { console.log('BAD BASELINE: the unbroken code does not pass; no fault run'); process.exit(1); }
const missed = [];
for (const [[file, test], name, edits] of M) {
  const p = path.join(root, file), orig = fs.readFileSync(p), crlf = orig.includes('\r\n'), txt = orig.toString('utf8').replace(/\r\n/g, '\n');
  const bad = edits.find(([a]) => txt.split(a).length !== 2);
  if (bad) { console.log(`  RAN BADLY  ${name}: pattern found ${txt.split(bad[0]).length - 1} times`); missed.push(name); continue; }
  let r;
  try { let out = txt; for (const [a, c] of edits) out = out.replace(a, c); fs.writeFileSync(p, crlf ? out.replace(/\n/g, '\r\n') : out); r = run(test); } finally { fs.writeFileSync(p, orig); }
  console.log((caught(r) ? '  caught  ' : `  MISSED (rc ${r.status})  `) + name);
  if (!caught(r)) missed.push(name);
}
const after = run(HOST[1]).status === 0 && run(PHONE[1]).status === 0;
console.log(`restored: ${after}`);
console.log(`\n${M.length - missed.length} of ${M.length} caught`);
process.exit(missed.length || !after ? 1 : 0);
