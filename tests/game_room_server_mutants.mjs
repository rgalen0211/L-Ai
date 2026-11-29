// Planted faults for assets/game-room-server.js (tests/game-room-server.test.mjs, Games v2, GAMES 11-29), each on a SCRATCH COPY through GAME_ROOM_SERVER_JS, so the
// real file is never written. Each fault must make the test FAIL with an assertion (a crash does not count). The unbroken code must pass first.
//   node tests/game_room_server_mutants.mjs        rc 0 every fault caught, 1 a fault missed or a bad baseline
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const FILE = path.join(root, 'assets', 'game-room-server.js');
const TEST = path.join('tests', 'game-room-server.test.mjs');
const M = [
  ['a first join sends a seat token', '    if (o && o.seatToken) params.p_seat_token = String(o.seatToken);', "    params.p_seat_token = String((o && o.seatToken) || '');"],
  ['the code takes letters the server never makes (I, L, O)', 'const CODE_RE = /^[2-9A-HJKMNP-Z]{12}$/;', 'const CODE_RE = /^[2-9A-Z]{12}$/;'],
  ['the code keeps its dashes (the server would refuse it)', ".replace(/[\\s-]/g, '')", ".replace(/\\s/g, '')"],
  ['an answer without a channel and a host key counts as a join', "if (d.ok === true && typeof d.channel === 'string' && typeof d.host_key === 'string') return d;", 'if (d.ok === true) return d;'],
  ['a dropped connection throws instead of saying so', '    try { r = await client.rpc(name, params); } catch (e) { return { ok: false, words: CANNOT }; }', '    r = await client.rpc(name, params);'],
  ['the file logs what it is given', "  async function join(client, o) {\n", "  async function join(client, o) {\n    console.log(o);\n"],
];
const run = env => spawnSync(process.execPath, ['--test', TEST], { cwd: root, encoding: 'utf8', env: { ...process.env, ...env } });
const base = run({});
console.log(`baseline rc ${base.status}`);
if (base.status !== 0) { console.log('BAD BASELINE: the unbroken code does not pass; no fault run'); process.exit(1); }
const txt = fs.readFileSync(FILE, 'utf8').replace(/\r\n/g, '\n');
const tmp = fs.mkdtempSync(path.join(process.env.TEMP || os.tmpdir(), 'game-room-server-mutants-'));
const missed = [];
for (const [name, from, to] of M) {
  if (txt.split(from).length !== 2) { console.log(`  RAN BADLY  ${name}: pattern found ${txt.split(from).length - 1} times`); missed.push(name); continue; }
  const copy = path.join(tmp, 'game-room-server.js');
  fs.writeFileSync(copy, txt.replace(from, to));
  const r = run({ GAME_ROOM_SERVER_JS: copy });
  const ok = r.status === 1 && /AssertionError/.test(r.stdout + r.stderr) && !/SyntaxError|ReferenceError/.test(r.stdout + r.stderr);
  console.log((ok ? '  caught  ' : `  MISSED (rc ${r.status})  `) + name);
  if (!ok) missed.push(name);
}
fs.rmSync(tmp, { recursive: true, force: true });
console.log(`\n${M.length - missed.length} of ${M.length} caught`);
process.exit(missed.length ? 1 : 0);
