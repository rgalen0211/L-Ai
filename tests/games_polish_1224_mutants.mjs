// Planted faults for tests/games-polish-1224.test.mjs: each puts ONE fault of the 12-24 walk back, in a SCRATCH COPY of the files (the real ones are never written), and the test must fail with an assertion.
//   node tests/games_polish_1224_mutants.mjs        rc 0 every fault caught, 1 a fault missed or a bad baseline
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const K = 'tools/maker-karaoke/', G = 'assets/app-games.css', S = `${K}sing.css`, L = `${K}line.css`, J = `${K}phone.js`, M = 'tools/desktop_maker.py', PL = 'assets/game-phone-live.js';
const FILES = [PL, '404.html', 'game-tv/index.html', 'game-phone/index.html', G, 'assets/app-games.js', 'assets/app-site.css', 'assets/game-phone.css', S, L, J, `${K}karaoke.css`, `${K}phone.css`, `${K}sing.html`, M];
const FAULTS = [
  ['the lobby runs the code together', PL, 'You are in room ${shown(s.code)}', 'You are in room ${s.code}'],
  ['the way back runs the code together', PL, 'You were in room ${shown(seat.code)}', 'You were in room ${seat.code}'],
  ['the code is not split', PL, "? Room.showCode(c) : c)", "? c : c)"],
  ['the TV page offers the same link twice', 'game-tv/index.html', '<li><a href="/app/">', '<li><a href="/ryagram/">The Ryagram home page</a></li><li><a href="/app/">'],
  ['the game choices are too weak for the site rule', G, '.games-host .gh-modes .gh-mode:not(.gh-mode-soon){display:grid', '.games-host .gh-mode:not(.gh-mode-soon){display:grid'],
  ['the hint goes back beside the name', G, '.meta{grid-column:2}', '.meta{}'],
  ['New room code touches the text above', G, '#gh-newcode{margin-top:12px}', '#gh-newcode{}'],
  ['no guess is said twice', 'assets/app-games.js', ' : null,          // GAMES 12-24', " : h('span', { class: 'meta' }, ' no guess'),          // GAMES 12-24"],
  ['Leave the room touches the players', 'assets/game-phone.css', '.ph-ghost{margin-top:18px}', '.ph-ghost{}'],
  ['the house style is not loaded', L, '@import url("/maker.css");', ''],
  ['the old blue is back', L, '.label { font-weight: 600; }', ':root { --accent: #1a5fd0; }\n.label { font-weight: 600; }'],
  ['square buttons of its own', L, '.label { font-weight: 600; }', '.button { border-radius: 8px; }\n.label { font-weight: 600; }'],
  ['the Sing page link shrinks', S, 'padding: 0; min-height: 44px;', 'padding: 0; min-height: 0;'],
  ['the microphone tick shrinks', S, 'label:has(> #use-mic) { display: flex; align-items: center; gap: 0.4rem; min-height: 44px; }', 'label:has(> #use-mic) { display: flex; }'],
  ['the effects tick shrinks', S, '.fx-own label { display: flex; align-items: center; min-height: 44px; }', '.fx-own label { display: flex; }'],
  ['the game page link shrinks', L, 'padding: 0; min-height: 44px;', 'padding: 0; min-height: 0;'],
  ['the Karaoke tick shrinks', `${K}karaoke.css`, '.kar-fx-own label { display: flex; align-items: center; min-height: 44px; }', '.kar-fx-own label { display: flex; }'],
  ['Back is a bare link', `${K}sing.html`, '<a id="back" class="button secondary"', '<a id="back"'],
  ['good news is red', `${K}phone.css`, '#msg.good { color: var(--ok); }', '#msg.good { color: var(--bad); }'],
  ['a refusal is green', J, "r.ok ? 'good' : ''", "'good'"],
  ['no connection stays green', J, "      $('msg').className = '';\n      $('msg').textContent = 'It did not send", "      $('msg').textContent = 'It did not send"],
  ['the report runs off the side', M, '#gn-lines{white-space:pre-wrap;overflow-wrap:anywhere}', ''],
  ['the night buttons touch', M, '#gn-body>.button{margin:var(--s1) var(--s2) var(--s1) 0}', ''],
];
const tmp = fs.mkdtempSync(path.join(process.env.TEMP || os.tmpdir(), 'games-polish-mutants-'));
const text = new Map(FILES.map(f => [f, fs.readFileSync(path.join(root, f), 'utf8').replace(/\r\n/g, '\n')]));
const put = (f, t) => { fs.mkdirSync(path.dirname(path.join(tmp, f)), { recursive: true }); fs.writeFileSync(path.join(tmp, f), t); };
for (const [f, t] of text) put(f, t);
const run = () => spawnSync(process.execPath, ['--test', 'tests/games-polish-1224.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, GAMES_POLISH_ROOT: tmp } });
const base = run();
if (base.status !== 0) { console.log('BAD BASELINE\n' + base.stdout.slice(-1500)); process.exit(1); }
let missed = 0;
for (const [name, f, a, b] of FAULTS) {
  const t = text.get(f);
  if (t.split(a).length !== 2) { console.log(`  BADPATTERN ${name}`); missed++; continue; }
  put(f, t.replace(a, () => b)); const r = run(); put(f, t);
  const ok = r.status === 1 && /AssertionError/.test(r.stdout + r.stderr) && !/ReferenceError|TypeError|SyntaxError/.test(r.stdout + r.stderr);
  console.log(`  ${ok ? 'caught' : 'MISSED'} ${name}`); if (!ok) missed++;
}
fs.rmSync(tmp, { recursive: true, force: true });
console.log(missed ? `${missed} MISSED of ${FAULTS.length}` : `ALL ${FAULTS.length} faults caught`);
process.exit(missed ? 1 : 0);
