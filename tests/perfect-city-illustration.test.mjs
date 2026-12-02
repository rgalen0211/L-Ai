// Perfect City Coming soon illustration (WEB 11-30): the words match docs/perfect-city-illustration-words-1130.md, no figures or real cities on the cards, label exact, reduced motion, size, no network, timers cleared.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const js = read('assets/perfect-city-illustration.js'), css = read('assets/perfect-city-illustration.css'), doc = read('docs/perfect-city-illustration-words-1130.md');
const win = {}; vm.runInNewContext(js, { window: win });
const W = win.PerfectCityIllustration.words;
const items = new Map([...doc.matchAll(/^(\d+)\. (.+)$/gm)].map(m => [Number(m[1]), m[2]]));

test('questions, cards and the other words are exactly the numbered words list', () => {
  W.examples.forEach((e, i) => assert.equal(e.q, items.get(i + 1)));
  const cards = W.examples.flatMap(e => e.cards);
  assert.equal(cards.length, 9);
  cards.forEach(([place, why], i) => assert.equal(`${place} | ${why}`, items.get(4 + i)));
  assert.equal(W.searching, items.get(13)); assert.equal(W.label, items.get(14));
  W.dotLabel.forEach((l, i) => assert.equal(l, items.get(15 + i)));
  assert.equal(items.get(18).startsWith(W.region), true); assert.equal(items.get(19).startsWith(W.dotsGroup), true);
  assert.match(doc, /FOR RYAN'S YES/);
});

test('the label is exact and the doc and page agree on it', () => {
  assert.equal(W.label, 'Illustration: Perfect City is coming soon.');
  assert.ok(js.includes("'Illustration: Perfect City is coming soon.'"));
});

test('card text has no digit, percent, dollar sign, rank or star, and no real city names', () => {
  const text = W.examples.flatMap(e => e.cards.flat()).join(' ');
  assert.doesNotMatch(text, /[0-9%$★]/); assert.doesNotMatch(text, /\b(1st|2nd|3rd|first|second|third|best|top|rank)/i);
  const real = ['Dayton', 'Columbus', 'Chicago', 'Detroit', 'Cleveland', 'Cincinnati', 'Indianapolis', 'Milwaukee', 'Minneapolis', 'St. Louis', 'Kansas City', 'Omaha', 'Toledo', 'Akron', 'Pittsburgh', 'Madison', 'Louisville', 'Nashville', 'Memphis'];
  for (const n of real) assert.ok(!text.includes(n), n);
  assert.equal(new Set(W.examples.flatMap(e => e.cards.map(c => c[0]))).size, 9);
});

test('files are small, no network call, no inline script or style, no image or video file', () => {
  for (const f of ['assets/perfect-city-illustration.js', 'assets/perfect-city-illustration.css']) assert.ok(fs.statSync(new URL(`../${f}`, import.meta.url)).size < 20000, f);
  assert.doesNotMatch(js, /fetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|import\(|eval\(|new Function|innerHTML|\.style\.|setAttribute\('style'/);
  assert.doesNotMatch(js + css, /url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)|<video|<img|\.mp4|\.webm|\.png|\.jpg/);
});

test('reduced motion: CSS switches motion off and the script draws the finished still without timers', () => {
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{[\s\S]*animation:none[\s\S]*transition:none/);
  assert.match(js, /matchMedia\('\(prefers-reduced-motion: reduce\)'\)/);
  assert.match(js, /if \(reduce\.matches\) \{\s*scene\.setAttribute\('data-phase', 'still'\)/);
});

test('timers and listeners are cleared: a stop path on hidden tab, removal and leaving the page', () => {
  assert.doesNotMatch(js, /setInterval/);
  assert.match(js, /clearTimeout\(timer\)/); assert.match(js, /root\.isConnected/); assert.match(js, /location\.hash !== PAGE/);
  assert.match(js, /document\.hidden\) halt\(\)/);
  for (const ev of ['visibilitychange', 'hashchange']) { assert.match(js, new RegExp(`addEventListener\\('${ev}'`)); assert.match(js, new RegExp(`removeEventListener\\('${ev}'`)); }
});

test('accessibility: aria-hidden scene, hidden description, real buttons with aria-current and a 44px target', () => {
  assert.match(js, /scene\.setAttribute\('aria-hidden', 'true'\)/); assert.match(js, /el\('p', 'pcill-sr', describe\(\)\)/);
  assert.match(js, /el\('button', 'pcill-dot'\)/); assert.match(js, /setAttribute\('aria-current', 'true'\)/);
  assert.match(css, /\.pcill-dot\{width:44px;height:44px/);
});

test('the page loads the files with ?v= stamps and the Perfect City page hooks the picture in, other departments untouched', () => {
  const html = read('app/index.html'), dep = read('assets/app-departments.js');
  assert.match(html, /perfect-city-illustration\.css\?v=[0-9a-z]+"/); assert.match(html, /perfect-city-illustration\.js\?v=[0-9a-z]+"/);
  assert.ok(html.indexOf('perfect-city-illustration.js') > html.indexOf('/assets/app-departments.js'));
  assert.equal(dep.split('PerfectCityIllustration').length - 1, 2);
  assert.match(dep, /id === 'geo_intelligence' && window\.PerfectCityIllustration \? window\.PerfectCityIllustration\.make\(\) : null/);
});
