// Visual Director Coming soon page (WEB 12-02, Ryan's order): the words match docs/visual-director-coming-soon-words-1202.md, the page is page-owned (shown in the Coming soon menu, never a top-bar tab, no sign-up button
// until the server announces the id: the behaviour is also run in tests/departments.test.mjs), the teaser is small, honest, invented-people-and-places-only, accessible and leak-free.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const size = p => fs.statSync(new URL(`../${p}`, import.meta.url)).size;
const dep = read('assets/app-departments.js'), js = read('assets/soon-director.js'), css = read('assets/soon-director.css'), doc = read('docs/visual-director-coming-soon-words-1202.md'), html = read('app/index.html');
const win = {}; vm.runInNewContext(dep, { window: win, document: {}, setTimeout, clearTimeout });
const Dp = win.ryagramDepartments, V = Dp.KNOWN.visual_director, J = x => JSON.parse(JSON.stringify(x));
const tw = {}; vm.runInNewContext(js, { window: tw }); const W = tw.DirectorTeaser.words;
const items = new Map([...doc.matchAll(/^(\d+)\. (.+?)(?:   \(.*\))?$/gm)].map(m => [Number(m[1]), m[2]]));
const pageWords = () => [V.label, V.line, ...V.pitch, V.price, V.button, Dp.WORDS.tag];
const sceneWords = () => [W.label, W.region, ...W.prompts, ...W.chips];
const code = () => js.split('\n').filter(l => !l.startsWith('//')).join(' ');

test('the page words are exactly the numbered words list', () => {
  assert.equal(V.line, items.get(1)); assert.equal(V.pitch.length, 3); V.pitch.forEach((t, i) => assert.equal(t, items.get(2 + i)));
  assert.equal(V.price, items.get(5)); assert.equal(V.button, items.get(6)); assert.equal(Dp.WORDS.tag, items.get(7)); assert.equal(V.label, items.get(8));
  assert.match(doc, /FOR RYAN'S YES/);
  assert.equal(V.line, 'Your AI draws every scene. Ryagram makes the film.');
  assert.deepEqual(J(V.pitch), ['Tell your own AI the story and it draws each scene.', 'Ryagram keeps your characters and places looking the same from scene to scene.', 'Then it cuts the scenes into a finished film: a DIY remodel, a recipe, a how-to, an illustrated book.']);
  assert.equal(V.price, 'Included with a Ryagram subscription.'); assert.equal(V.button, 'Be first to try it'); assert.equal(V.label, 'Visual Director');
});

test('the picture words are exactly the numbered words list; the label is exact', () => {
  assert.equal(W.label, items.get(9)); assert.equal(W.label, 'Illustration: Visual Director is coming soon.'); assert.ok(js.includes("'Illustration: Visual Director is coming soon.'"));
  W.prompts.forEach((t, i) => assert.equal(t, items.get(10 + i))); assert.deepEqual(J(W.prompts), ['Scene 1: the room before', 'Scene 2: painting the wall', 'Scene 3: the finished room']);
  W.chips.forEach((t, i) => assert.equal(t, items.get(13 + i))); assert.deepEqual(J(W.chips), ['Cooking', 'How-tos', 'Illustrated books']);
  assert.equal(W.region, items.get(16));
  const hidden = items.get(17); assert.ok(hidden.startsWith('A small box shows what a person might tell their own AI'));
  const body = js.match(/function describe\(\) \{([\s\S]*?)\n  \}/)[1]; assert.ok(body.includes('WORDS.prompts[0]') && body.includes('WORDS.prompts[2]') && body.includes('WORDS.chips[2]'));
  for (const t of [...W.prompts, ...W.chips]) assert.ok(hidden.includes(t), t);
});

test('every scene word the script draws is in the words list (no other literal text is put on the picture)', () => {
  for (const t of sceneWords()) assert.ok(doc.includes(t), t);
  const texts = [...js.matchAll(/el\('[a-z]+', '[^']*'(?: \+ \([^)]*\))?, ([^)]*)\)/g)].map(m => m[1]);                  // el(tag, class, text): every text argument is a WORDS value or a variable
  assert.ok(texts.length >= 2 && texts.includes('t'));
  for (const t of texts) assert.doesNotMatch(t, /^'/, `a literal text on the picture: ${t}`);
  assert.doesNotMatch(js, /createElementNS?\([^)]*\)\.textContent|<text|textContent\s*=\s*'/);                 // no text inside the svg either
});

test('no em dash; no digit except Scene 1, 2 and 3; no percent or price; no date; no number, speed or quality claim; no brand marks', () => {
  for (const t of [...pageWords(), ...sceneWords(), doc, js, css, items.get(17)]) assert.ok(!/\u2014/.test(t));
  const strip = t => t.replace(/Scene [123]:/g, 'Scene:');
  for (const t of [...pageWords(), ...sceneWords(), items.get(17)]) assert.doesNotMatch(strip(t), /[0-9%$]/, t);
  assert.ok(sceneWords().filter(t => /[0-9]/.test(t)).every(t => /^Scene [123]: /.test(t)), 'digits only in the three Scene lines');
  assert.ok(!/\b(today|tomorrow|next (week|month|year)|by (spring|summer|autumn|fall|winter)|january|february|march|april|june|july|august|september|october|november|december)\b/i.test([V.line, ...V.pitch, V.price, V.button].join(' ')));
  assert.ok(!/\b(accura\w*|guarantee\w*|perfect\w*|always|never|best|fast\w*|instant\w*|minutes|seconds|proven|official|flawless\w*|cheap\w*|free)\b/i.test([V.line, ...V.pitch, V.price, V.button, ...sceneWords(), items.get(17)].join(' ')), 'no claim about quality or speed');
  assert.ok(!/\b(tiktok|instagram|youtube|netflix|disney|google|apple|meta|midjourney|dall|openai|chatgpt|sora|runway|pixar|ikea|home depot)\b/i.test(pageWords().join(' ') + sceneWords().join(' ') + js + css), 'no brand marks');
});

test('invented people and places only: no real name, photo, face file or real place in the words, hidden text, script or CSS', () => {
  const src = code();
  assert.doesNotMatch(src, /\.json|\.csv|\bphoto\b|\.jpg|\.jpeg|\.png|\.gif|\.mp4|\.webm|<image|<img|url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)/i);
  assert.ok(items.get(17).includes('made-up room') && /Illustration: .* is coming soon\./.test(W.label));
  assert.doesNotMatch(sceneWords().join(' ') + ' ' + items.get(17), /\b(Mr|Mrs|Ms|Dr)\b\.?|\b(Alabama|Alaska|California|Texas|Florida|New York|London|Paris|Chicago|Boston|America|Lincoln|Washington)\b/);       // no title, no name, no real place
});

test('one recurring person and one recurring room: the same person drawing and the same window and doorway are drawn in every scene, and the three frames and the player share one room function', () => {
  const room = js.match(/function room\(sv, n\) \{[\s\S]*?\n  \}\n/)[0];
  assert.match(room, /person\(sv, g, n\)/);                                         // the same person function in every scene
  const win_ = room.indexOf("'rm-sky'"), door = room.indexOf("'rm-hall'"), n3 = room.indexOf('if (n === 3) {');
  assert.ok(win_ > 0 && door > 0 && win_ < n3 && door < n3 && !/if \(n === [123]\)[^{]*\{?[^;]*rm-(sky|hall)/.test(room.split("A('rect', { x: '9'")[0]), 'the window and doorway are outside every per-scene branch');
  const person = js.match(/function person\(sv, g, n\) \{[\s\S]*?\n  \}\n/)[0];
  for (const c of ['ch-cap', 'ch-ov', 'ch-skin', 'ch-shirt']) assert.ok(person.includes(c), c);       // red cap, teal overalls, skin, shirt
  assert.match(css, /\.ch-cap\{fill:#e03a3a\}/); assert.match(css, /\.ch-ov\{fill:#1fa39f\}/);
  assert.match(js, /var CX = 54;/); assert.doesNotMatch(person, /CX = /);                         // one fixed place
  assert.match(js, /for \(var n = 1; n <= 3; n\+\+\)[\s\S]*?room\(sv, n\)/); assert.match(js, /for \(var c = 1; c <= 3; c\+\+\)[\s\S]*?room\(sv, c\)/);
  assert.ok((js.match(/lk-room/g) || []).length >= 2 && js.includes('lk-ch') && js.includes('lk-b1') && js.includes('lk-b2'), 'outlines for the room and for the person, and two brackets');
});

test('page-owned like Moments and Geo Zoom: known, in the order after them, in the fallback and PAGE_ONLY, id visual_director, and NOT a top-bar entry by the page code', () => {
  assert.ok(V && V.label === 'Visual Director');
  assert.deepEqual(J(Dp.ORDER.slice(Dp.ORDER.indexOf('forecasts'), Dp.ORDER.indexOf('visual_director') + 1)), ['forecasts', 'moments', 'geo_zoom', 'visual_director']);
  assert.ok(Dp.FALLBACK.some(r => r.id === 'visual_director' && r.status === 'soon') && !Dp.FALLBACK.some(r => r.id === 'visual_director' && r.status === 'working'));
  assert.deepEqual(J(Dp.PAGE_ONLY.slice(0, 4)), ['forecasts', 'moments', 'geo_zoom', 'visual_director']);
  assert.equal(Dp.idFromHash('#/d/visual_director'), 'visual_director');
  assert.deepEqual(J(Dp.normalize([{ id: 'visual_director', status: 'soon' }, { id: 'games', status: 'soon' }])), { working: [], soon: ['games', 'visual_director'] });
  assert.equal(V.placeholder, undefined);
  for (const id of Object.keys(Dp.KNOWN)) if (!['studio', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match'].includes(id)) assert.equal(Dp.KNOWN[id].button, undefined, id);
});

test('the page draws the shared teaser for its id through the kit, and the sign-up button only through the existing offered rule', () => {
  assert.match(dep, /id !== 'studio' && window\.ryagramSoonKit \? window\.ryagramSoonKit\.teaser\(id\) : null/);
  assert.match(dep, /const offered = invited && \(!PAGE_ONLY\.includes\(id\) \|\| !!\(model && model\.announced && model\.announced\.has\(id\)\)\)/);
  assert.match(js, /ryagramSoonKit\.register\('visual_director', make\)/); assert.match(js, /hashId: 'visual_director'/);
});

test('the files are loaded with ?v= stamps, the kit first, after the page script; the new stamp is recorded', () => {
  for (const f of ['soon-teaser-kit.css', 'soon-director.css', 'soon-teaser-kit.js', 'soon-director.js']) assert.match(html, new RegExp(`/assets/${f.replace('.', '\\.')}\\?v=[0-9a-z]+"`), f);
  assert.ok(html.indexOf('soon-teaser-kit.js') > html.indexOf('/assets/app-departments.js') && html.indexOf('soon-director.js') > html.indexOf('soon-teaser-kit.js'));
  assert.match(html, /app-departments\.js\?v=2026120[23][a-z0-9]+/); assert.match(html, /soon-director\.js\?v=20261202dr1/); assert.match(html, /soon-director\.css\?v=20261202dr1/);
  assert.ok(JSON.parse(read('tests/asset-versions.json'))['app-departments.js']['20261202dr1']);        // (the page script's current stamp moved on with Community, WEB 12-02; this row is kept)
});

test('files are small, no network call, no inline script or style, no image or video file', () => {
  const files = ['assets/soon-director.js', 'assets/soon-director.css', 'assets/soon-teaser-kit.js', 'assets/soon-teaser-kit.css'];
  let total = 0; for (const f of files) { const n = size(f); total += n; assert.ok(n < 20000, `${f} ${n}`); }
  assert.ok(total < 100000, `total ${total}`);
  assert.doesNotMatch(js, /fetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|import\(|eval\(|new Function|innerHTML|\.style\.|setAttribute\('style'/);
  assert.doesNotMatch(js + css, /url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)|<video|<img|\.mp4|\.webm|\.png|\.jpg/);
});

test('reduced motion: the CSS switches motion off, and the script draws one finished still of the filmstrip with all three frames and the chips (the kit runs no timers for it)', () => {
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{[\s\S]*animation:none[\s\S]*transition:none/);
  assert.match(js, /function still\(\)/); assert.match(js, /return \{ root: scene, steps: steps, still: still, reset: reset \}/);
  const still = js.match(/function still\(\) \{[\s\S]*?\n    \}/)[0]; assert.match(still, /'f1', 'f2', 'f3', 'link', 'chips'/); assert.match(still, /set\('s', '3'\)/); assert.doesNotMatch(still, /'play'/);
});

test('the scene is 10 to 15 seconds and its steps are in order, inside the total', () => {
  const total = Number(js.match(/var TOTAL = (\d+);/)[1]); assert.ok(total >= 10000 && total <= 15000, String(total));
  const ms = [...js.matchAll(/\{ ms: (\d+), run:/g)].map(m => Number(m[1])); assert.ok(ms.length >= 10);
  assert.deepEqual(ms, [...ms].sort((a, b) => a - b)); assert.ok(ms[ms.length - 1] < total);
});

test('timers: the scene has none of its own (the kit owns the loop: no interval, no frame loop)', () => {
  assert.doesNotMatch(js, /setInterval|requestAnimationFrame|setTimeout|addEventListener/);
});

test('accessibility: the kit draws the aria-hidden scene, the region label, a hidden description of the same story; the scene is not interactive', () => {
  const k = read('assets/soon-teaser-kit.js');
  assert.match(k, /b\.root\.setAttribute\('aria-hidden', 'true'\)/); assert.match(k, /root\.setAttribute\('aria-label', c\.regionLabel\)/); assert.match(k, /el\('p', 'sk-sr', c\.description\)/); assert.match(k, /el\('p', 'sk-label', c\.label\)/);
  assert.match(js, /description: describe\(\)/);
  assert.doesNotMatch(js, /el\('(button|a|input|select)'|tabindex|onclick|addEventListener/);          // the prompt chip and the sibling chips are drawn spans
});

test('the typed prompt line is drawn by CSS only: one span per line, shown for its scene, clipped open in steps', () => {
  assert.match(css, /\.sdr\[data-s="1"\] \.sdr-ty1[\s\S]*?animation:sdr-type [\d.]+s steps\(\d+,end\)/); assert.match(css, /@keyframes sdr-type\{from\{clip-path:inset\(0 100% 0 0\)\}to\{clip-path:inset\(0 0 0 0\)\}\}/);
  assert.match(js, /'sdr-ty sdr-ty' \+ \(m \+ 1\)/);
});
