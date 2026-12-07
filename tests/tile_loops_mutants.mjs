// Must-fail proof for the film tiles' short loops on the Ryagram page (assets/ryagram-tile-loops.js, WEB 12-06) over tests/tile-loops-1206.test.mjs:
// each mutant breaks ONE thing in a scratch copy and the test must then FAIL. Baseline first. Written by GAMES 12-07 for CC2's sweep (changed code no runner named).
// Run: node tests/tile_loops_mutants.mjs
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-tl');
const SUITES = ['tile-loops-1206.test.mjs'];
const TL = 'assets/ryagram-tile-loops.js';
const mutants = [
  ['the autoplay attribute is kept', TL, "v.removeAttribute('autoplay'); ", ''],
  ['the player controls are kept', TL, ' v.controls = false;', ''],
  ['a click on a playing tile does not hold it', TL, 's.held = true; v.pause();', 'v.pause();'],
  ['a click on a paused tile does not let it go', TL, 's.held = false; play(v);', 'play(v);'],
  ['the button says the wrong thing', TL, "(v.paused ? 'Play: ' : 'Pause: ')", "(v.paused ? 'Pause: ' : 'Play: ')"],
  ['the button is not told when the tile starts', TL, "v.addEventListener('play', () => label(btn, v));", ''],
  ['without IntersectionObserver nothing plays', TL, 'if (!reduced) for (const v of tiles) play(v); return;', 'return;'],
  ['reduced motion starts a tile on screen', TL, 'if (!reduced && !s.held) play(e.target);', 'if (!s.held) play(e.target);'],
  ['a tile that leaves the screen keeps playing', TL, '} else e.target.pause();', '}'],
  ['a refused play throws', TL, 'try { const p = v.play(); if (p && p.catch) p.catch(() => {}); } catch { /* stays on its poster */ }', 'const p = v.play(); if (p && p.catch) p.catch(() => {});'],
  ['no tile is watched', TL, 'for (const v of tiles) watcher.observe(v);', ''],
];

function run(cwd) {
  return spawnSync(process.execPath, ['--test', ...SUITES.map((s) => path.join('tests', s))], { encoding: 'utf8', cwd }).status;
}
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(scratch, { recursive: true });
  for (const d of ['tests', 'assets', 'ryagram']) fs.cpSync(path.join(root, d), path.join(scratch, d), { recursive: true });
  for (const f of ['.gitattributes', 'package.json']) if (fs.existsSync(path.join(root, f))) fs.copyFileSync(path.join(root, f), path.join(scratch, f));
}
fresh();
if (run(scratch)) { console.log('BASELINE FAILS (nothing proved)'); fs.rmSync(scratch, { recursive: true, force: true }); process.exit(2); }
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
