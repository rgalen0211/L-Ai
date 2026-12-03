// Planted faults for the S1 watch-along on the web (GAMES 11-29): assets/game-watch.js (tests/game-watch.test.mjs, on a SCRATCH COPY through GAME_WATCH_JS, so the
// real file is never written) and the host's watch-along in assets/app-games.js (tests/games-live-1127.test.mjs, its WATCH-ALONG test; the file is written and put back
// byte for byte). Each fault must make its test FAIL with an assertion (a crash does not count). The unbroken code must pass first. Run alone, in a clean tree:
//   node tests/game_watch_mutants.mjs        rc 0 every fault caught, 1 a fault missed or a bad baseline
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const WATCH = path.join(root, 'assets', 'game-watch.js');
const PORT_TEST = path.join('tests', 'game-watch.test.mjs');
const HOST_TEST = path.join('tests', 'games-live-1127.test.mjs');
const PORT = [
  ['an answer with no quiet before it is used (no pause window)', 'ans.start_ms - heard[heard.length - 1].end_ms >= PAUSE_WINDOW_MS\n      && ', 'true\n      && '],
  ['rounds in the cold open and the credits', '!(ans.start_ms < EDGE_MS || ans.end_ms > endMs - EDGE_MS)', 'true'],
  ['rounds closer than the spacing', ' || picked.some(p => Math.abs(b.ansStart - p.answer_at_ms) < SPACING_MS)', ''],
  ['rounds not in time order', 'return picked.sort((a, b) => a.pause_at_ms - b.pause_at_ms);', 'return picked;'],
  ['a two-speaker subtitle\'s untimed inner break is used as a stop', '      if (!(a.timed_end && b.timed_start)) continue;\n', ''],
  ['inf and 1e2 read as times', "    if (!parts.every((p, i) => i === parts.length - 1 ?", "    if (false && !parts.every((p, i) => i === parts.length - 1 ?"],
  ['the host view carries the answer\'s time', 'Object.assign(out, { pause_at: showTime(p), pause_at_ms: p });', 'Object.assign(out, { pause_at: showTime(p), pause_at_ms: p, answer_at_ms: nxt[1] });'],
  ['the tie order is not the engine\'s', 'h = Math.imul(h ^ b, 0x01000193) >>> 0', 'h = Math.imul(h ^ b, 0x01000194) >>> 0'],
  ['speaker labels are kept as words', "      s = s.replace(/^[A-Z][A-Z0-9 .'\\-]{0,24}:\\s*/, '');\n", ''],
  ['Find guesses a phrase said more than once (no margin)', '    if (score - other < SYNC.MIN_MARGIN) return', '    if (false) return'],
  ['Find puts the TV at the end of the words (no reaction time)', '    const tv = nxt == null ? at + SYNC.REACTION_MS : Math.max(at, Math.min(at + SYNC.REACTION_MS, nxt));', '    const tv = at;'],
  ['the time paused counts as playing', 'if (!this.running) { this._wall = this.now(); this.running = true; }', 'if (!this.running) { this.running = true; }'],
  ['a time typed while playing is ignored (GEO 11-29)', '      this._tv = tvMs; this._wall = this.now(); this.known = true;', '      if (!this.running) { this._tv = tvMs; this._wall = this.now(); } this.known = true;'],
  ['a speed is guessed (the old correction, GEO 11-29)', 'return Math.trunc(this._tv + (this.now() - this._wall) * 1000); }', 'return Math.trunc(this._tv + (this.now() - this._wall) * 1000 * (this.note ? 1.01 : 1)); }'],
  ['a re-sync says nothing about how far off the clock was', 'if (Math.abs(off) >= RESYNC_NOTE_MS) this.note', 'if (false) this.note'],
];
const HOST = [
  ['the watch-along goes to the room as its own mode (the room drops it)', "const wireMode = () => (s.mode === 'watch' ? 'line' : s.mode);", 'const wireMode = () => (s.mode);'],
  ['a Deal long before the pause deals early (GEO 11-29)', '      if (early) { watchNote(early); return undefined; }', '      if (false) { watchNote(early); return undefined; }'],
  ['a round is dealt before the TV\'s time is set', '      if (!w.clock.known) {', '      if (false) {'],
  ['rounds the TV already played are still dealt', '      while (i < rounds.length && w.plan[i].answer_at_ms <= tv) i++;\n', ''],
  ['the clock keeps running after Deal', '      w.clock.paused();                          // the host has paused the TV for this round\n', ''],
  ['a refused Find still moves the clock', '          if (!got.ok) throw new Watch.WatchError(got.why);\n', ''],
  ['Find leaves the clock running', '          c.paused(); c.setTime(got.tv_ms);', '          c.setTime(got.tv_ms);'],
  ['the watch tick outlives the room', ' s.warnT = s.idleT = null; watchTicking(false);', ' s.warnT = s.idleT = null;'],
];
const run = (test, env = {}, pattern) => spawnSync(process.execPath, ['--test', ...(pattern ? ['--test-name-pattern', pattern] : []), test],
  { cwd: root, encoding: 'utf8', env: { ...process.env, ...env } });
const caughtRight = r => r.status === 1 && /AssertionError/.test(r.stdout + r.stderr) && !/SyntaxError|ReferenceError|TypeError/.test(r.stdout + r.stderr);
const b1 = run(PORT_TEST), b2 = run(HOST_TEST, {}, 'WATCH-ALONG');
console.log(`baseline rc ${b1.status} / ${b2.status}`);
if (b1.status !== 0 || b2.status !== 0) { console.log('BAD BASELINE: the unbroken code does not pass; no fault run'); process.exit(1); }
const missed = [];
const tmp = fs.mkdtempSync(path.join(process.env.TEMP || os.tmpdir(), 'game-watch-mutants-'));
const watchTxt = fs.readFileSync(WATCH, 'utf8').replace(/\r\n/g, '\n');
for (const [name, from, to] of PORT) {
  if (watchTxt.split(from).length !== 2) { console.log(`  RAN BADLY  ${name}: pattern found ${watchTxt.split(from).length - 1} times`); missed.push(name); continue; }
  const copy = path.join(tmp, 'game-watch.js');
  fs.writeFileSync(copy, watchTxt.replace(from, to));
  const r = run(PORT_TEST, { GAME_WATCH_JS: copy });
  console.log((caughtRight(r) ? '  caught  ' : `  MISSED (rc ${r.status})  `) + name);
  if (!caughtRight(r)) missed.push(name);
}
const hostP = path.join(root, 'assets', 'app-games.js');
for (const [name, from, to] of HOST) {
  const orig = fs.readFileSync(hostP), crlf = orig.includes('\r\n'), txt = orig.toString('utf8').replace(/\r\n/g, '\n');
  if (txt.split(from).length !== 2) { console.log(`  RAN BADLY  ${name}: pattern found ${txt.split(from).length - 1} times`); missed.push(name); continue; }
  let r;
  try { const out = txt.replace(from, to); fs.writeFileSync(hostP, crlf ? out.replace(/\n/g, '\r\n') : out); r = run(HOST_TEST, {}, 'WATCH-ALONG'); } finally { fs.writeFileSync(hostP, orig); }
  console.log((caughtRight(r) ? '  caught  ' : `  MISSED (rc ${r.status})  `) + name);
  if (!caughtRight(r)) missed.push(name);
}
fs.rmSync(tmp, { recursive: true, force: true });
const after = run(PORT_TEST).status === 0 && run(HOST_TEST, {}, 'WATCH-ALONG').status === 0;
console.log(`restored: ${after}`);
console.log(`\n${PORT.length + HOST.length - missed.length} of ${PORT.length + HOST.length} caught`);
process.exit(missed.length || !after ? 1 : 0);
