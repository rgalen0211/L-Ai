// Must-fail proof for the Ryagram page's showcase loops and walkthrough (assets/ryagram-loops.js) over tests/ryagram.test.cjs:
// each mutant breaks ONE thing in a scratch copy and the test must then FAIL. Baseline first. Written by GAMES 12-07 for CC2's sweep (changed code no runner named).
// Run: node tests/ryagram_loops_mutants.mjs
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-rl');
const SUITES = ['ryagram.test.cjs'];
const RL = 'assets/ryagram-loops.js';
const mutants = [
  ['the tile loops are driven twice', RL, "video.rg-loop:not(.rg-tile-loop)", "video.rg-loop"],
  ['reduced motion leaves out the walkthrough', RL, 'const all = walk ? [walk, ...loops] : loops;', 'const all = loops;'],
  ['reduced motion keeps the autoplay attribute', RL, "v.removeAttribute('autoplay'); v.pause();", 'v.pause();'],
  ['reduced motion does not pause', RL, "v.removeAttribute('autoplay'); v.pause(); v.controls = true;", "v.removeAttribute('autoplay'); v.controls = true;"],
  ['reduced motion gives no controls', RL, ' v.controls = true; }', ' }'],
  ['reduced motion goes on to the watcher', RL, 'v.controls = true; }\n    return;\n  }', 'v.controls = true; }\n  }'],
  ['without IntersectionObserver nothing plays', RL, 'for (const v of loops) play(v);\n    return;', 'return;'],
  ['a loop that leaves the screen keeps playing', RL, ' else e.target.pause();', ''],
  ['a refused play throws', RL, 'try { const p = v.play(); if (p && p.catch) p.catch(() => {}); } catch { /* stays on its poster */ }', 'const p = v.play(); if (p && p.catch) p.catch(() => {});'],
  ['no loop is watched', RL, 'for (const v of loops) watcher.observe(v);', ''],
];

function run(cwd) {
  return spawnSync(process.execPath, ['--test', ...SUITES.map((s) => path.join('tests', s))], { encoding: 'utf8', cwd }).status;
}
function fresh() {
  // tests/ryagram.test.cjs reads pages and files across the whole site, so the scratch is the whole tree (about 40 MB) minus git, node_modules and other scratches
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(scratch, { recursive: true });
  for (const f of fs.readdirSync(root)) {
    if (f === '.git' || f === 'node_modules' || f.startsWith('.mut-')) continue;
    fs.cpSync(path.join(root, f), path.join(scratch, f), { recursive: true });
  }
}
fresh();
if (run(scratch)) { const r = spawnSync(process.execPath, ['--test', ...SUITES.map((x) => path.join('tests', x))], { encoding: 'utf8', cwd: scratch }); console.log(String(r.stdout || '').split('\n').filter((l) => /^not ok|failureType|error:|Error/.test(l.trim())).slice(0, 20).join('\n')); console.log('BASELINE FAILS (nothing proved)'); fs.rmSync(scratch, { recursive: true, force: true }); process.exit(2); }
console.log('baseline passes');
let missed = 0;
for (const [name, file, from, to] of mutants) {
  fresh();
  const target = path.join(scratch, file);
  const src = fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n');
  const n = src.split(from).length - 1;
  if (n !== 1) { console.log(`BROKEN MUTANT (text found ${n} times, needs 1): ${name}`); missed++; continue; }
  fs.writeFileSync(target, src.replace(from, () => to));
  const caught = run(scratch) !== 0;
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}`);
  if (!caught) missed++;
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) not caught` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
