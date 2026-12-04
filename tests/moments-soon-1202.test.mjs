// Moments Coming soon page (WEB 12-02, Ryan's order): the words match docs/moments-coming-soon-words-1202.md, the page is page-owned (shown in the Coming soon menu, never a top-bar tab, no sign-up button
// until the server announces the id: the behaviour is also run in tests/departments.test.mjs), the teaser is small, honest, accessible and leak-free.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const size = p => fs.statSync(new URL(`../${p}`, import.meta.url)).size;
const dep = read('assets/app-departments.js'), js = read('assets/soon-moments.js'), css = read('assets/soon-moments.css'), doc = read('docs/moments-coming-soon-words-1202.md'), html = read('app/index.html');
const win = {}; vm.runInNewContext(dep, { window: win, document: {}, setTimeout, clearTimeout });
const Dp = win.ryagramDepartments, M = Dp.KNOWN.moments, J = x => JSON.parse(JSON.stringify(x));
const tw = {}; vm.runInNewContext(js, { window: tw }); const W = tw.MomentsTeaser.words;
const items = new Map([...doc.matchAll(/^(\d+)\. (.+?)(?:   \(.*\))?$/gm)].map(m => [Number(m[1]), m[2]]));
const pageWords = () => [M.label, M.line, ...M.pitch, M.price, M.button, Dp.WORDS.tag];
const sceneWords = () => [W.label, W.region, ...W.prompts, ...W.marks, W.title];

test('the page words are exactly the numbered words list', () => {
  assert.equal(M.line, items.get(1)); assert.equal(M.pitch.length, 3); M.pitch.forEach((t, i) => assert.equal(t, items.get(2 + i)));
  assert.equal(M.price, items.get(5)); assert.equal(M.button, items.get(6)); assert.equal(Dp.WORDS.tag, items.get(7)); assert.equal(M.label, items.get(8));
  assert.match(doc, /FOR RYAN'S YES/);
  assert.equal(M.line, 'Tell it how you want to feel. It cuts a short film from your own videos.');
  assert.equal(M.price, 'Included with a Ryagram subscription.'); assert.equal(M.button, 'Be first to try it');
});

test('the picture words are exactly the numbered words list; the label is exact', () => {
  assert.equal(W.label, items.get(9)); assert.equal(W.label, 'Illustration: Moments is coming soon.'); assert.ok(js.includes("'Illustration: Moments is coming soon.'"));
  assert.equal(W.prompts[0], items.get(10)); assert.equal(W.prompts[1], items.get(11));
  W.marks.forEach((t, i) => assert.equal(t, items.get(12 + i))); assert.deepEqual(J(W.marks), ['Start', 'Build', 'Payoff']);
  assert.equal(W.title, items.get(15)); assert.equal(W.region, items.get(16));
  assert.ok(items.get(17).startsWith('A made-up chat prompt reads "make me laugh"'));
});

test('every scene word the script draws is in the words list (no other literal text is put on the picture)', () => {
  const doclower = doc;
  for (const t of sceneWords()) assert.ok(doclower.includes(t), t);
  const texts = [...js.matchAll(/el\('[a-z]+', '[^']*', ([^)]*)\)/g)].map(m => m[1]);                  // el(tag, class, text): every text argument is a WORDS value or a variable
  for (const t of texts) assert.doesNotMatch(t, /^'/, `a literal text on the picture: ${t}`);
});

test('no em dash; no digit, percent or price in any word; no date or accuracy claim; no competitor or real names', () => {
  for (const t of [...pageWords(), ...sceneWords(), doc, js, css, items.get(17)]) assert.ok(!/—/.test(t));
  for (const t of [...pageWords(), ...sceneWords(), items.get(17)]) assert.doesNotMatch(t, /[0-9%$]/);
  assert.ok(!/\b(today|tomorrow|next (week|month|year)|by (spring|summer|autumn|fall|winter)|january|february|march|april|june|july|august|september|october|november|december)\b/i.test([M.line, ...M.pitch, M.price, M.button].join(' ')));
  assert.ok(!/\b(accura\w*|guarantee\w*|perfect\w*|always|never|best|scientific\w*|proven)\b/i.test([M.line, ...M.pitch, M.price, M.button, ...sceneWords()].join(' ')), 'no claim about accuracy');
  assert.ok(!/\b(tiktok|instagram|youtube|netflix|disney|google|apple|meta|zoom|capcut|premiere|imovie)\b/i.test(pageWords().join(' ') + sceneWords().join(' ') + js + css), 'no brand marks');
  const real = ['Rogan', 'Joe ', 'Lex ', 'Oprah', 'Spielberg', 'Kardashian', 'Swift', 'Trump', 'Obama'];
  for (const n of real) assert.ok(!(sceneWords().join(' ') + js + css + doc).includes(n), n);
  assert.doesNotMatch(js.split(String.fromCharCode(10)).filter(l => !l.startsWith('//')).join(' '), /\bphoto\b|\.jpg|\.png|\.mp4|\.webm/i);
});

test('page-owned like Forecasts: known, in the order after the others, in the fallback and PAGE_ONLY, and NOT a top-bar entry by the page code', () => {
  assert.ok(M && M.label === 'Moments');
  assert.deepEqual(J(Dp.ORDER.slice(Dp.ORDER.indexOf('forecasts'), Dp.ORDER.indexOf('moments') + 1)), ['forecasts', 'moments']);        // (Geo Zoom and Visual Director, WEB 12-02, come after)
  assert.ok(Dp.FALLBACK.some(r => r.id === 'moments' && r.status === 'soon') && !Dp.FALLBACK.some(r => r.id === 'moments' && r.status === 'working'));
  assert.deepEqual(J(Dp.PAGE_ONLY.slice(0, 2)), ['forecasts', 'moments']);
  assert.equal(Dp.idFromHash('#/d/moments'), 'moments');
  assert.deepEqual(J(Dp.normalize([{ id: 'moments', status: 'soon' }, { id: 'games', status: 'soon' }])), { working: [], soon: ['games', 'moments'] });
  assert.equal(Dp.KNOWN.moments.placeholder, undefined);
  for (const id of Object.keys(Dp.KNOWN)) if (!['studio', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match'].includes(id)) assert.equal(Dp.KNOWN[id].button, undefined, id);
});

test('the page draws the shared teaser for its id through the kit, and the sign-up button only through the existing offered rule', () => {
  assert.match(dep, /id !== 'studio' && window\.ryagramSoonKit \? window\.ryagramSoonKit\.teaser\(id\) : null/);
  assert.match(dep, /const offered = invited && \(!PAGE_ONLY\.includes\(id\) \|\| !!\(model && model\.announced && model\.announced\.has\(id\)\)\)/);
  assert.match(js, /ryagramSoonKit\.register\('moments', make\)/);
});

test('the files are loaded with ?v= stamps, the kit first, after the page script', () => {
  for (const f of ['soon-teaser-kit.css', 'soon-moments.css', 'soon-teaser-kit.js', 'soon-moments.js']) assert.match(html, new RegExp(`/assets/${f.replace('.', '\\.')}\\?v=[0-9a-z]+"`), f);
  assert.ok(html.indexOf('soon-teaser-kit.js') > html.indexOf('/assets/app-departments.js') && html.indexOf('soon-moments.js') > html.indexOf('soon-teaser-kit.js'));
  assert.match(html, /app-departments\.js\?v=2026120[23][a-z0-9]+/);
});

test('files are small, no network call, no inline script or style, no image or video file', () => {
  const files = ['assets/soon-moments.js', 'assets/soon-moments.css', 'assets/soon-teaser-kit.js', 'assets/soon-teaser-kit.css'];
  let total = 0; for (const f of files) { const n = size(f); total += n; assert.ok(n < 20000, `${f} ${n}`); }
  assert.ok(total < 100000, `total ${total}`);
  assert.doesNotMatch(js, /fetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|import\(|eval\(|new Function|innerHTML|\.style\.|setAttribute\('style'/);
  assert.doesNotMatch(js + css, /url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)|<video|<img|\.mp4|\.webm|\.png|\.jpg/);
});

test('reduced motion: the CSS switches motion off, and the script draws one finished still (the kit runs no timers for it)', () => {
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{[\s\S]*animation:none[\s\S]*transition:none/);
  assert.match(js, /function still\(\)/); assert.match(js, /return \{ root: scene, steps: steps, still: still, reset: reset \}/);
});

test('timers: the scene has none of its own (the kit owns the loop: no interval, no frame loop)', () => {
  assert.doesNotMatch(js, /setInterval|requestAnimationFrame|setTimeout|addEventListener/);
});

test('accessibility: the kit draws the aria-hidden scene, the region label, a hidden description of the same story; the description names the words of the picture', () => {
  const k = read('assets/soon-teaser-kit.js');
  assert.match(k, /b\.root\.setAttribute\('aria-hidden', 'true'\)/); assert.match(k, /root\.setAttribute\('aria-label', c\.regionLabel\)/); assert.match(k, /el\('p', 'sk-sr', c\.description\)/); assert.match(k, /el\('p', 'sk-label', c\.label\)/);
  assert.match(read('assets/soon-teaser-kit.css'), /\.sk-sr\{position:absolute;width:1px/);
  assert.match(js, /description: describe\(\)/);
});
