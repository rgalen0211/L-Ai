// Planted faults for the watch-along's own switch (GAMES 12-03, Ryan 15:4x: gameWatch: 'account', ON only for an account whose list names it; everyone else sees
// the choice as Coming soon). Each fault is written into its file, the WATCH-ALONG tests in tests/games-live-1127.test.mjs must FAIL with an assertion (a crash
// does not count), and the file is put back byte for byte. The unbroken code must pass first. Run alone, in a clean tree:
//   node tests/games_watch_switch_mutants.mjs        rc 0 every fault caught, 1 a fault missed or a bad baseline
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const HOST = 'assets/app-games.js', CFG = 'assets/ryagram-config.js', TEST = 'tests/games-live-1127.test.mjs';
const M = [
  [HOST, 'the watch-along is on for every account that has the Games page', [["const watchOn = !!(watchLoaded && Sw && typeof Sw.featureOn === 'function' && Sw.featureOn('gameWatch', cfg));", 'const watchOn = !!watchLoaded;']]],
  [HOST, 'the watch-along reads the Games switch instead of its own', [["Sw.featureOn('gameWatch', cfg)", "Sw.featureOn('games', cfg)"]]],
  [HOST, 'an account without the switch sees nothing at all (no Coming soon line)', [["watchSoon ? h('p', { class: 'gh-mode gh-mode-soon'", "false ? h('p', { class: 'gh-mode gh-mode-soon'"]]],
  [CFG, 'the config turns the watch-along on for everyone', [["  gameWatch: 'account',\n", '  gameWatch: true,\n']]],
];
const run = () => spawnSync(process.execPath, ['--test', '--test-name-pattern', 'WATCH-ALONG', TEST], { cwd: root, encoding: 'utf8' });
const caught = r => r.status === 1 && /AssertionError/.test(r.stdout + r.stderr) && !/SyntaxError|ReferenceError/.test(r.stdout + r.stderr);
const b = run();
console.log(`baseline rc ${b.status}`);
if (b.status !== 0) { console.log('BAD BASELINE: the unbroken code does not pass; no fault run'); process.exit(1); }
const missed = [];
for (const [file, name, edits] of M) {
  const p = path.join(root, file), orig = fs.readFileSync(p), crlf = orig.includes('\r\n'), txt = orig.toString('utf8').replace(/\r\n/g, '\n');
  const bad = edits.find(([a]) => txt.split(a).length !== 2);
  if (bad) { console.log(`  RAN BADLY  ${name}: pattern found ${txt.split(bad[0]).length - 1} times`); missed.push(name); continue; }
  let r;
  try { let out = txt; for (const [a, c] of edits) out = out.replace(a, c); fs.writeFileSync(p, crlf ? out.replace(/\n/g, '\r\n') : out); r = run(); } finally { fs.writeFileSync(p, orig); }
  console.log((caught(r) ? '  caught  ' : `  MISSED (rc ${r.status})  `) + name);
  if (!caught(r)) missed.push(name);
}
const after = run().status === 0;
console.log(`restored: ${after}`);
console.log(`\n${M.length - missed.length} of ${M.length} caught`);
process.exit(missed.length || !after ? 1 : 0);
