// Geo Zoom Coming soon page (WEB 12-02, Ryan's order): the words match docs/geo-zoom-coming-soon-words-1202.md, the page is page-owned (shown in the Coming soon menu, never a top-bar tab, no sign-up button
// until the server announces the id: the behaviour is also run in tests/departments.test.mjs), the teaser is small, honest, invented-places-only, accessible and leak-free.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const size = p => fs.statSync(new URL(`../${p}`, import.meta.url)).size;
const dep = read('assets/app-departments.js'), js = read('assets/soon-geozoom.js'), css = read('assets/soon-geozoom.css'), doc = read('docs/geo-zoom-coming-soon-words-1202.md'), html = read('app/index.html');
const win = {}; vm.runInNewContext(dep, { window: win, document: {}, setTimeout, clearTimeout });
const Dp = win.ryagramDepartments, G = Dp.KNOWN.geo_zoom, J = x => JSON.parse(JSON.stringify(x));
const tw = {}; vm.runInNewContext(js, { window: tw }); const W = tw.GeoZoomTeaser.words;
const items = new Map([...doc.matchAll(/^(\d+)\. (.+?)(?:   \(.*\))?$/gm)].map(m => [Number(m[1]), m[2]]));
const pageWords = () => [G.label, G.line, ...G.pitch, G.price, G.button, Dp.WORDS.tag];
const sceneWords = () => [W.label, W.region, W.button, ...W.counties, W.tag];
const REAL = ['Alabama', 'Alaska', 'Arizona', 'Arkansas', 'California', 'Colorado', 'Connecticut', 'Delaware', 'Florida', 'Georgia', 'Hawaii', 'Idaho', 'Illinois', 'Indiana', 'Iowa', 'Kansas', 'Kentucky', 'Louisiana', 'Maine', 'Maryland',
  'Massachusetts', 'Michigan', 'Minnesota', 'Mississippi', 'Missouri', 'Montana', 'Nebraska', 'Nevada', 'New Hampshire', 'New Jersey', 'New Mexico', 'New York', 'North Carolina', 'North Dakota', 'Ohio', 'Oklahoma', 'Oregon',
  'Pennsylvania', 'Rhode Island', 'South Carolina', 'South Dakota', 'Tennessee', 'Texas', 'Utah', 'Vermont', 'Virginia', 'Washington', 'West Virginia', 'Wisconsin', 'Wyoming', 'America', 'United States', 'USA',
  'Los Angeles', 'Cook County', 'Harris County', 'Maricopa', 'King County', 'Orange County', 'Miami', 'Dallas', 'Kings County', 'Wayne County', 'Washington County', 'Jefferson County', 'Franklin County', 'Lincoln County'];

test('the page words are exactly the numbered words list', () => {
  assert.equal(G.line, items.get(1)); assert.equal(G.pitch.length, 3); G.pitch.forEach((t, i) => assert.equal(t, items.get(2 + i)));
  assert.equal(G.price, items.get(5)); assert.equal(G.button, items.get(6)); assert.equal(Dp.WORDS.tag, items.get(7)); assert.equal(G.label, items.get(8));
  assert.match(doc, /FOR RYAN'S YES/);
  assert.equal(G.line, 'Watch the nation. Then see your own county.');
  assert.deepEqual(J(G.pitch), ['National data films with county data get a \u201cSee this for your county?\u201d button.', 'Pick your county and the film rebuilds around it.', 'Same story, same data, drawn for where you live.']);
  assert.equal(G.price, 'Included with a Ryagram subscription.'); assert.equal(G.button, 'Be first to try it'); assert.equal(G.label, 'Geo Zoom');
});

test('the picture words are exactly the numbered words list; the label is exact', () => {
  assert.equal(W.label, items.get(9)); assert.equal(W.label, 'Illustration: Geo Zoom is coming soon.'); assert.ok(js.includes("'Illustration: Geo Zoom is coming soon.'"));
  assert.equal(W.button, items.get(10)); assert.equal(W.button, 'See this for your county?');
  W.counties.forEach((t, i) => assert.equal(t, items.get(11 + i))); assert.deepEqual(J(W.counties), ['Eastbrook County', 'Marlow County', 'Tillery County']);
  assert.equal(W.tag, items.get(14)); assert.equal(W.tag, 'Your county'); assert.equal(W.region, items.get(15));
  assert.ok(items.get(16).startsWith('A made-up film about an invented country plays'));
  const code = js.match(/function describe\(\) \{([\s\S]*?)\n  \}/)[1]; assert.ok(code.includes('WORDS.button') && code.includes('WORDS.counties') && code.includes('WORDS.tag'));
});

test('every scene word the script draws is in the words list (no other literal text is put on the picture)', () => {
  for (const t of sceneWords()) assert.ok(doc.includes(t), t);
  const texts = [...js.matchAll(/el\('[a-z]+', '[^']*', ([^)]*)\)/g)].map(m => m[1]);                  // el(tag, class, text): every text argument is a WORDS value or a variable
  assert.ok(texts.length >= 2);
  for (const t of texts) assert.doesNotMatch(t, /^'/, `a literal text on the picture: ${t}`);
  assert.doesNotMatch(js, /createElementNS?\([^)]*\)\.textContent|<text|textContent\s*=\s*'/);                 // no text inside the svg either
});

test('no em dash; no digit, percent or price in any word; no date or accuracy claim; no competitor or real names', () => {
  for (const t of [...pageWords(), ...sceneWords(), doc, js, css, items.get(16)]) assert.ok(!/\u2014/.test(t));
  for (const t of [...pageWords(), ...sceneWords(), items.get(16)]) assert.doesNotMatch(t, /[0-9%$]/);
  assert.ok(!/\b(today|tomorrow|next (week|month|year)|by (spring|summer|autumn|fall|winter)|january|february|march|april|june|july|august|september|october|november|december)\b/i.test([G.line, ...G.pitch, G.price, G.button].join(' ')));
  assert.ok(!/\b(accura\w*|guarantee\w*|perfect\w*|always|never|best|scientific\w*|proven|official|census)\b/i.test([G.line, ...G.pitch, G.price, G.button, ...sceneWords(), items.get(16)].join(' ')), 'no claim about accuracy');
  assert.ok(!/\b(tiktok|instagram|youtube|netflix|disney|google|apple|meta|zoom\.us|esri|tableau)\b/i.test(pageWords().join(' ') + sceneWords().join(' ') + js + css), 'no brand marks');
});

test('invented places only: no real US state or county name anywhere in the scene words, hidden text, script or CSS; no real data figure or outline file', () => {
  const hay = sceneWords().join(' ') + ' ' + items.get(16) + ' ' + js.split('\n').filter(l => !l.startsWith('//')).join(' ') + ' ' + css;
  for (const n of REAL) assert.ok(!hay.includes(n), `a real place name: ${n}`);
  assert.doesNotMatch(js.split('\n').filter(l => !l.startsWith('//')).join(' '), /\bgeojson|topojson|FeatureCollection|\.json|\.csv|fips|census|latitude|longitude|\bphoto\b|\.jpg|\.png|\.mp4|\.webm/i);
  assert.ok(W.counties.every(n => /^[A-Z][a-z]+ County$/.test(n)) && new Set(W.counties).size === 3);
  assert.ok(items.get(16).includes('invented country'));
});

test('page-owned like Moments: known, last in the order, in the fallback and PAGE_ONLY, id geo_zoom (NOT Perfect City), and NOT a top-bar entry by the page code', () => {
  assert.ok(G && G.label === 'Geo Zoom'); assert.equal(Dp.KNOWN.geo_intelligence.label, 'Perfect City'); assert.equal(Dp.KNOWN.geo_intelligence.page, undefined);
  assert.deepEqual(J(Dp.ORDER.slice(Dp.ORDER.indexOf('forecasts'), Dp.ORDER.indexOf('geo_zoom') + 1)), ['forecasts', 'moments', 'geo_zoom']);
  assert.ok(Dp.FALLBACK.some(r => r.id === 'geo_zoom' && r.status === 'soon') && !Dp.FALLBACK.some(r => r.id === 'geo_zoom' && r.status === 'working'));
  assert.deepEqual(J(Dp.PAGE_ONLY.slice(0, 3)), ['forecasts', 'moments', 'geo_zoom']);
  assert.equal(Dp.idFromHash('#/d/geo_zoom'), 'geo_zoom'); assert.equal(Dp.idFromHash('#/d/geo_intelligence'), 'geo_intelligence');
  assert.deepEqual(J(Dp.normalize([{ id: 'geo_zoom', status: 'soon' }, { id: 'games', status: 'soon' }])), { working: [], soon: ['games', 'geo_zoom'] });
  assert.equal(G.placeholder, undefined);
  for (const id of Object.keys(Dp.KNOWN)) if (!['studio', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match'].includes(id)) assert.equal(Dp.KNOWN[id].button, undefined, id);
});

test('the page draws the shared teaser for its id through the kit, and the sign-up button only through the existing offered rule', () => {
  assert.match(dep, /id !== 'studio' && window\.ryagramSoonKit \? window\.ryagramSoonKit\.teaser\(id\) : null/);
  assert.match(dep, /const offered = invited && \(!PAGE_ONLY\.includes\(id\) \|\| !!\(model && model\.announced && model\.announced\.has\(id\)\)\)/);
  assert.match(js, /ryagramSoonKit\.register\('geo_zoom', make\)/); assert.match(js, /hashId: 'geo_zoom'/);
});

test('the files are loaded with ?v= stamps, the kit first, after the page script', () => {
  for (const f of ['soon-teaser-kit.css', 'soon-geozoom.css', 'soon-teaser-kit.js', 'soon-geozoom.js']) assert.match(html, new RegExp(`/assets/${f.replace('.', '\\.')}\\?v=[0-9a-z]+"`), f);
  assert.ok(html.indexOf('soon-teaser-kit.js') > html.indexOf('/assets/app-departments.js') && html.indexOf('soon-geozoom.js') > html.indexOf('soon-teaser-kit.js'));
  assert.match(html, /app-departments\.js\?v=2026120[23][a-z0-9]+/); assert.match(html, /soon-geozoom\.js\?v=20261202gz1/); assert.match(html, /soon-geozoom\.css\?v=20261202gz1/);
});

test('files are small, no network call, no inline script or style, no image or video file', () => {
  const files = ['assets/soon-geozoom.js', 'assets/soon-geozoom.css', 'assets/soon-teaser-kit.js', 'assets/soon-teaser-kit.css'];
  let total = 0; for (const f of files) { const n = size(f); total += n; assert.ok(n < 20000, `${f} ${n}`); }
  assert.ok(total < 100000, `total ${total}`);
  assert.doesNotMatch(js, /fetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|import\(|eval\(|new Function|innerHTML|\.style\.|setAttribute\('style'/);
  assert.doesNotMatch(js + css, /url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)|<video|<img|\.mp4|\.webm|\.png|\.jpg/);
});

test('reduced motion: the CSS switches motion off, and the script draws one finished still of the zoomed county (the kit runs no timers for it)', () => {
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{[\s\S]*animation:none[\s\S]*transition:none/);
  assert.match(js, /function still\(\)/); assert.match(js, /return \{ root: scene, steps: steps, still: still, reset: reset \}/);
  const still = js.match(/function still\(\) \{[\s\S]*?\n    \}/)[0]; assert.match(still, /'zoom', 'county', 'line'/);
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
  assert.doesNotMatch(js, /el\('(button|a|input|select)'|tabindex|onclick|addEventListener/);          // the "button" in the picture is a drawn div
});

test('the geometry makes a closed set of polygons (the zoom numbers in the CSS match the picked county)', () => {
  const g = tw.GeoZoomTeaser.geometry(), [i, j] = g.marlow, q = [g.W[j][i], g.W[j][i + 1], g.W[j + 1][i + 1], g.W[j + 1][i]];
  const xs = q.map(p => p[0]), ys = q.map(p => p[1]), cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
  const m = css.match(/data-zoom="1"\] \.sgz-world\{transform:translate\((-?[\d.]+)px,(-?[\d.]+)px\) scale\(([\d.]+)\)/); assert.ok(m);
  const [tx, ty, s] = [Number(m[1]), Number(m[2]), Number(m[3])];
  assert.ok(Math.abs(87 - (tx + s * cx)) < 1.5 && Math.abs(62 - (ty + s * cy)) < 1.5, `county centre lands at ${tx + s * cx}, ${ty + s * cy}`);
  assert.ok(s * (Math.max(...xs) - Math.min(...xs)) <= 160 && s * (Math.max(...ys) - Math.min(...ys)) <= 112, 'the county fits the map window');
});
