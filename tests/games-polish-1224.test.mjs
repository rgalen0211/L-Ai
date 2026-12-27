// GAMES 12-24 (the phone-width and desktop walk of the games pages): each fix the walk led to, checked in the page's own files. GAMES_POLISH_ROOT points the test at a copy (the fault runner uses it).
//   node --test tests/games-polish-1224.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = process.env.GAMES_POLISH_ROOT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8').replace(/\r\n/g, '\n');
const K = 'tools/maker-karaoke/';
const rule = (css, sel) => { const i = css.indexOf(`${sel} {`); assert.ok(i >= 0, `no rule for ${sel}`); return css.slice(i, css.indexOf('}', i)); };

test('host page: on a phone a game choice puts its name over its hint, and beats the site-wide radio label rule', () => {
  const css = read('assets/app-games.css');
  assert.match(css, /@media \(max-width:600px\)\{\.games-host \.gh-modes \.gh-mode:not\(\.gh-mode-soon\)\{display:grid;grid-template-columns:22px minmax\(0,1fr\)/);
  assert.match(css, /\.gh-mode:not\(\.gh-mode-soon\) \.meta\{grid-column:2\}/);
  assert.match(read('assets/app-site.css'), /label:has\(>input\[type=radio\]\)/, 'the rule it has to beat is still there');
});

test('host page: New room code keeps clear of the help line; a missing guess is said once', () => {
  assert.match(read('assets/app-games.css'), /\.games-host #gh-newcode\{margin-top:12px\}/);
  const js = read('assets/app-games.js');
  assert.ok(js.includes('points (${r.verdict})`'), 'the verdict is still shown');
  assert.ok(!js.includes("' no guess'"), 'and is not said a second time');
});

test('phone page: Leave the room keeps clear of the line above it', () => {
  assert.match(read('assets/game-phone.css'), /\.ph-stage>\.ph-meta\+\.ph-ghost\{margin-top:18px\}/);
});

test('Voice Match game page wears the house look, not the old blue one', () => {
  const css = read(`${K}line.css`);
  assert.ok(css.startsWith('@import url("/maker.css");'), 'the house style comes first');
  assert.ok(!/#1a5fd0|#7aa7ff|prefers-color-scheme|--accent:/.test(css), 'no blue, no light scheme, no accent of its own');
  assert.ok(!/(^|\n)\.button[ .:{]/.test(css), 'the buttons are the house ones');
});

test('desktop pages: links and ticks are at least 44 px to tap', () => {
  const sing = read(`${K}sing.css`), line = read(`${K}line.css`), kar = read(`${K}karaoke.css`);
  for (const [css, sel] of [[sing, 'button.link'], [sing, 'label:has(> #use-mic)'], [sing, 'fieldset.tone label'], [sing, '.fx-own label'], [line, 'button.link'], [line, 'fieldset.tone label'], [kar, '.kar-fx-own label']]) {
    assert.match(rule(css, sel), /min-height: 44px/, sel);
  }
  assert.match(read(`${K}sing.html`), /<a id="back" class="button secondary" href="#">Back<\/a>/, 'Back is a button here too');
});

test('phone microphone page: good news is green, a fault stays red', () => {
  const css = read(`${K}phone.css`), js = read(`${K}phone.js`);
  assert.match(rule(css, '#msg'), /color: var\(--bad\)/); assert.match(rule(css, '#msg.good'), /color: var\(--ok\)/);
  assert.ok(js.includes("$('msg').className = r.ok ? 'good' : '';"), 'sent is good, refused is not');
  assert.ok(js.includes("$('msg').className = '';\n      $('msg').textContent = 'It did not send: the phone"), 'no connection is a fault');
  assert.ok(js.includes("$('msg').textContent = ''; $('msg').className = ''; blob = null;"), 'a new recording starts clean');
});

test('Game night card: its report wraps, and its buttons do not touch', () => {
  const py = read('tools/desktop_maker.py');
  assert.ok(py.includes('#gn-lines{white-space:pre-wrap;overflow-wrap:anywhere}')); assert.ok(py.includes("el('pre', { id: 'gn-lines' }"), 'the same box');
  assert.ok(py.includes('#gn-body>.button{margin:var(--s1) var(--s2) var(--s1) 0}')); assert.ok(py.includes('#gn-body summary{padding:10px 0;cursor:pointer}'));
});

// Ryan 12-24, his yes to the open questions
test('phone page: the room code is in two halves, as on the host\'s screen, everywhere it is shown', () => {
  const js = read('assets/game-phone-live.js');
  assert.ok(js.includes("(typeof Room.showCode === 'function' ? Room.showCode(c) : c)"), 'the host page\'s own split');
  for (const s of ['You joined room ${shown(s.code)} as', 'You were in room ${shown(seat.code)} as', 'You are in room ${shown(s.code)}`']) assert.ok(js.includes(s), s);
  assert.ok(!/room \$\{(s|seat)\.code\}/.test(js), 'never run together');
});

test('not-available pages: no link is offered twice', () => {
  for (const f of ['404.html', 'game-tv/index.html', 'game-phone/index.html']) {
    const list = (read(f).match(/<ul class="not-found-links">([\s\S]*?)<\/ul>/) || [])[1] || '', to = [...list.matchAll(/href="([^"]+)"/g)].map(m => m[1]);
    assert.deepEqual(to, ['/ryagram/', '/app/', '/help/'], f);
  }
});
