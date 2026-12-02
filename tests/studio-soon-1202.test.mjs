// Studio Coming soon page (WEB 12-02, Ryan's order): the words match docs/studio-coming-soon-words-1202.md, the old "Not built yet" words are gone, Studio's button is its own, the teaser is small, honest, accessible and leak-free.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const dep = read('assets/app-departments.js'), js = read('assets/studio-teaser.js'), css = read('assets/studio-teaser.css'), doc = read('docs/studio-coming-soon-words-1202.md');
const win = {}; vm.runInNewContext(dep, { window: win, document: {}, setTimeout, clearTimeout });
const Dp = win.ryagramDepartments, S = Dp.KNOWN.studio;
const tw = {}; vm.runInNewContext(js, { window: tw }); const W = tw.StudioTeaser.words;
const items = new Map([...doc.matchAll(/^(\d+)\. (.+?)(?:   \(.*\))?$/gm)].map(m => [Number(m[1]), m[2]]));
const pageWords = () => [S.lead, ...S.pitch, S.price, S.button, Dp.WORDS.tag, S.label];
const sceneWords = () => [W.label, ...W.lines, ...W.cams, W.live, W.best, W.shortTag, W.region];

test('the page words are exactly the numbered words list', () => {
  assert.equal(S.lead, items.get(1)); S.pitch.forEach((t, i) => assert.equal(t, items.get(2 + i))); assert.equal(S.pitch.length, 3);
  assert.equal(S.price, items.get(5)); assert.equal(S.button, items.get(6)); assert.equal(Dp.WORDS.tag, items.get(7)); assert.equal(S.label, items.get(8));
  assert.match(doc, /FOR RYAN'S YES/);
});

test('the picture words are exactly the numbered words list', () => {
  assert.equal(W.label, items.get(9)); W.lines.forEach((t, i) => assert.equal(t, items.get(10 + i)));
  W.cams.forEach((t, i) => assert.equal(t, items.get(13 + i))); assert.equal(W.live, items.get(16)); assert.equal(W.best, items.get(17)); assert.equal(W.shortTag, items.get(18)); assert.equal(W.region, items.get(19));
  assert.ok(items.get(20).startsWith('A made-up podcast with two hosts and three cameras.'));
});

test('the label is exact; the old apology and the old sections are gone from the page words and the file', () => {
  assert.equal(W.label, 'Illustration: Studio is coming soon.'); assert.ok(js.includes("'Illustration: Studio is coming soon.'"));
  for (const t of [dep.split('\n').filter(l => /^\s*(studio:|lead:|pitch:|price:)|soon-pitch|\bstudioEls\b/.test(l)).join('\n'), ...pageWords(), ...sceneWords()]) {
    assert.doesNotMatch(t, /None of this works/i); assert.doesNotMatch(t, /no price/i); assert.doesNotMatch(t, /no date/i); assert.doesNotMatch(t, /Not built yet/i);
  }
  assert.equal(S.sections, undefined);
  assert.ok(!/None of this works today|There is no price and no date|Not built yet/.test(dep.slice(dep.indexOf('studio: {'), dep.indexOf('price:'))));
});

test('no em dash anywhere in the new words or files; no number, percent, price or promise of a date in the words', () => {
  for (const t of [...pageWords(), ...sceneWords(), doc, js, css]) assert.ok(!/—/.test(t));
  for (const t of [...S.pitch, S.lead, S.price, S.button, W.label, ...W.lines, W.live, W.best, W.shortTag, W.region]) assert.doesNotMatch(t, /[0-9%$]/);        // (only the three camera tags carry a digit)
  W.cams.forEach((c, i) => assert.equal(c, `Cam ${i + 1}`));
  assert.ok(!/\b(today|tomorrow|soon|next (week|month|year)|by (spring|summer|autumn|fall|winter)|january|february|march|april|june|july|august|september|october|november|december)\b/i.test([S.lead, ...S.pitch, S.price, S.button].join(' ')));
  assert.ok(!/\b(zoom|riverside|descript|restream|streamyard|obs|vmix|atem|blackmagic)\b/i.test(pageWords().join(' ') + sceneWords().join(' ')), 'no competitor names');
});

test('the price line is present and the page draws it', () => {
  assert.equal(S.price, 'Included with a Ryagram subscription.');
  assert.match(dep, /k\.price \? h\('p', \{ class: 'soon-price' \}, k\.price\) : null/);
});

test('Studio’s button reads "Be first to try it" and every other department keeps the shared words', () => {
  assert.equal(S.button, 'Be first to try it');
  assert.match(dep, /\}, k\.button \|\| WORDS\.button\)\);/);
  assert.equal(Dp.WORDS.button, 'Tell me when it’s ready');
  assert.equal(Dp.WORDS.noted, 'Noted. We’ll let you know here when it is ready.'); assert.equal(Dp.WORDS.takeBack, 'Take it back');
  for (const id of Object.keys(Dp.KNOWN)) if (id !== 'studio' && id !== 'moments' && id !== 'geo_zoom' && id !== 'visual_director' && id !== 'community' && id !== 'voice_match') assert.equal(Dp.KNOWN[id].button, undefined, id);        // (Moments has the same words, WEB 12-02: tests/moments-soon-1202.test.mjs)
});

test('the home panel’s Studio line is untouched by the site page change (CONNECT’s Q639 words stay word for word)', () => {
  assert.equal(S.line, 'Your podcast’s camera crew and editor in one: Ryagram works with your cameras, cuts to the right camera as people talk, and finds the moments worth sharing.');
});

test('the teaser is hooked into the Studio page only, and the files are loaded with ?v= stamps after the page script', () => {
  assert.match(dep, /id === 'studio' && window\.StudioTeaser \? window\.StudioTeaser\.make\(\) : null/);
  assert.equal(dep.split('StudioTeaser').length - 1, 2);
  const html = read('app/index.html');
  assert.match(html, /studio-teaser\.css\?v=[0-9a-z]+"/); assert.match(html, /studio-teaser\.js\?v=[0-9a-z]+"/);
  assert.ok(html.indexOf('studio-teaser.js') > html.indexOf('/assets/app-departments.js'));
});

test('files are small, no network call, no inline script or style, no image or video file', () => {
  let total = 0;
  for (const f of ['assets/studio-teaser.js', 'assets/studio-teaser.css']) { const n = fs.statSync(new URL(`../${f}`, import.meta.url)).size; total += n; assert.ok(n < 20000, `${f} ${n}`); }
  assert.ok(total < 100000);
  assert.doesNotMatch(js, /fetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|import\(|eval\(|new Function|innerHTML|\.style\.|setAttribute\('style'/);
  assert.doesNotMatch(js + css, /url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)|<video|<img|\.mp4|\.webm|\.png|\.jpg/);
});

test('reduced motion: CSS switches motion off and the script draws one finished still without timers', () => {
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{[\s\S]*animation:none[\s\S]*transition:none/);
  assert.match(js, /matchMedia\('\(prefers-reduced-motion: reduce\)'\)/);
  assert.match(js, /if \(reduce\.matches\) \{\s*set\('cam', '2'\);[^\n]*set\('short', '1'\);[^\n]*data-still[^\n]*return;/);
});

test('timers and listeners are cleared: a stop path on hidden tab, removal and leaving the page', () => {
  assert.doesNotMatch(js, /setInterval|requestAnimationFrame/);
  assert.match(js, /clearTimeout\(timer\)/); assert.match(js, /root\.isConnected/); assert.match(js, /location\.hash !== PAGE/);
  assert.match(js, /document\.hidden\) halt\(\)/);
  for (const ev of ['visibilitychange', 'hashchange']) { assert.match(js, new RegExp(`addEventListener\\('${ev}'`)); assert.match(js, new RegExp(`removeEventListener\\('${ev}'`)); }
});

test('accessibility: aria-hidden scene, a region label, a hidden description of the same story', () => {
  assert.match(js, /scene\.setAttribute\('aria-hidden', 'true'\)/); assert.match(js, /root\.setAttribute\('aria-label', WORDS\.region\)/); assert.match(js, /el\('p', 'stz-sr', describe\(\)\)/);
  assert.match(css, /\.stz-sr\{position:absolute;width:1px/);
});

test('the hosts are invented: no real person or podcast host names anywhere in the picture or the words', () => {
  const real = ['Rogan', 'Joe ', 'Lex ', 'Fridman', 'Theo Von', 'Shapiro', 'Kelce', 'Conan', 'Marc Maron', 'Dax', 'Armchair', 'Call Her Daddy', 'Serial', 'Alex Cooper', 'Huberman', 'Rubin', 'Carlson', 'Colbert', 'Fallon', 'Kimmel', 'Oprah', 'Ferriss', 'Bartlett', 'Kyle ', 'Trevor'];
  const text = sceneWords().join(' ') + js + css + doc;
  for (const n of real) assert.ok(!text.includes(n), n);
  assert.doesNotMatch(js, /\bphoto\b|\.jpg|\.png/i);
});
