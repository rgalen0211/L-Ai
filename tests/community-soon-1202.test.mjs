// Community Coming soon page (WEB 12-02, Ryan's order): the words match docs/community-coming-soon-words-1202.md, the page is page-owned (shown in the Coming soon menu, never a top-bar tab, no sign-up button
// until the server announces the id: the behaviour is also run in tests/departments.test.mjs), the teaser is small, honest, invented-people-only, money-term-free, accessible and leak-free.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const size = p => fs.statSync(new URL(`../${p}`, import.meta.url)).size;
const dep = read('assets/app-departments.js'), js = read('assets/soon-community.js'), css = read('assets/soon-community.css'), doc = read('docs/community-coming-soon-words-1202.md'), html = read('app/index.html');
const win = {}; vm.runInNewContext(dep, { window: win, document: {}, setTimeout, clearTimeout });
const Dp = win.ryagramDepartments, V = Dp.KNOWN.community, J = x => JSON.parse(JSON.stringify(x));
const tw = {}; vm.runInNewContext(js, { window: tw }); const W = tw.CommunityTeaser.words;
const items = new Map([...doc.matchAll(/^(\d+)\. (.+?)(?:   \(.*\))?$/gm)].map(m => [Number(m[1]), m[2]]));
const pageWords = () => [V.label, V.line, ...V.pitch, V.price, V.button, Dp.WORDS.tag];
const sceneWords = () => [W.label, W.region, W.recipe, W.frames, W.pub, W.priv, W.use];
const code = () => js.split('\n').filter(l => !l.startsWith('//')).join(' ');
const MONEY = /[$%€£¥]|\b(earn\w*|income|revenue|payout\w*|commission\w*|profit\w*|fee|fees|price\w*|cost\w*|pay|paid|paying|payment\w*|royalt\w*|dollar\w*|cash|rich|money|monetis\w*|monetiz\w*)\b/i;

test('the page words are exactly the numbered words list', () => {
  assert.equal(V.line, items.get(1)); assert.equal(V.pitch.length, 3); V.pitch.forEach((t, i) => assert.equal(t, items.get(2 + i)));
  assert.equal(V.price, items.get(5)); assert.equal(V.button, items.get(6)); assert.equal(Dp.WORDS.tag, items.get(7)); assert.equal(V.label, items.get(8));
  assert.match(doc, /FOR RYAN'S YES/);
  assert.equal(V.line, 'Share how you make your films. Or sell it.');
  assert.deepEqual(J(V.pitch), ['Save how you made a film as a recipe: the steps, the look and the frames.', 'Share it in a public channel, or keep it in a private one for your team or your fans.', 'Sell your recipes and frame templates, or use other people’s. Only films you made yourself can be shared.']);
  assert.equal(V.price, 'Included with a Ryagram subscription.'); assert.equal(V.button, 'Be first to try it'); assert.equal(V.label, 'Community');
});

test('the picture words are exactly the numbered words list; the label is exact', () => {
  assert.equal(W.label, items.get(9)); assert.equal(W.label, 'Illustration: Community is coming soon.'); assert.ok(js.includes("'Illustration: Community is coming soon.'"));
  assert.equal(W.recipe, items.get(10)); assert.equal(W.frames, items.get(11)); assert.equal(W.pub, items.get(12)); assert.equal(W.priv, items.get(13)); assert.equal(W.use, items.get(14));
  assert.deepEqual([W.recipe, W.frames, W.pub, W.priv, W.use], ['Recipe', 'Frames', 'Public', 'Private', 'Use this recipe']);
  assert.equal(W.region, items.get(15));
  const hidden = items.get(16); assert.ok(hidden.startsWith('A small card shows how a made-up creator made a film'));
  const body = js.match(/function describe\(\) \{([\s\S]*?)\n  \}/)[1]; for (const k of ['recipe', 'frames', 'pub', 'priv', 'use']) assert.ok(body.includes(`WORDS.${k}`), k);
  for (const t of [W.recipe, W.frames, W.pub, W.priv, W.use]) assert.ok(hidden.includes(t), t);
  // the hidden text built by the script is the numbered one, word for word
  const sandbox = { window: { ryagramSoonKit: { make: c => c, register() {} } } }; vm.runInNewContext(js, sandbox);
  assert.equal(sandbox.window.CommunityTeaser.make().description, hidden);
});

test('every scene word the script draws is in the words list (no other literal text is put on the picture)', () => {
  for (const t of sceneWords()) assert.ok(doc.includes(t), t);
  const texts = [...js.matchAll(/el\('[a-z]+', '[^']*'(?: \+ [^,)]*(?:\([^)]*\))?[^,)]*)?, ([^;]*?)\)(?:[;,)]| \{)/g)].map(m => m[1]);
  assert.ok(texts.length >= 4, String(texts.length)); assert.ok(texts.some(t => t.includes('WORDS.use')) && texts.some(t => t.includes('WORDS.priv')) && texts.some(t => t.includes('WORDS.pub')));
  for (const t of texts) assert.doesNotMatch(t, /^'/, `a literal text on the picture: ${t}`);
  assert.doesNotMatch(js, /createElementNS?\([^)]*\)\.textContent|<text|textContent\s*=\s*'/);                 // no text inside the svg either
});

test('no em dash; no digit at all in any visible or hidden word; no money, price or earnings words; no date; no claim; no brand marks', () => {
  for (const t of [...pageWords(), ...sceneWords(), doc, js, css, items.get(16)]) assert.ok(!/\u2014/.test(t));
  for (const t of [...pageWords(), ...sceneWords(), items.get(16)]) { assert.doesNotMatch(t, /[0-9]/, t); assert.doesNotMatch(t, MONEY, t); }
  assert.doesNotMatch(js.replace(/\/\/.*$/gm, ''), /\$|€|£|¥/);                                           // not even a symbol in the script
  assert.ok(!/\b(today|tomorrow|next (week|month|year)|by (spring|summer|autumn|fall|winter)|january|february|march|april|may|june|july|august|september|october|november|december)\b/i.test([V.line, ...V.pitch, V.price, V.button].join(' ')));
  assert.ok(!/\b(accura\w*|guarantee\w*|perfect\w*|always|never|best|fast\w*|instant\w*|minutes|seconds|proven|official|flawless\w*|cheap\w*|free|legal\w*|licen[cs]\w*|copyright\w*|royalt\w*|tax\w*)\b/i.test([V.line, ...V.pitch, V.price, V.button, ...sceneWords(), items.get(16)].join(' ')), 'no claim about quality, speed, law or money');
  assert.ok(!/\b(tiktok|instagram|youtube|netflix|disney|google|apple|meta|etsy|patreon|shopify|paypal|stripe|venmo|bitcoin|midjourney|openai|chatgpt|sora|runway|pixar)\b/i.test(pageWords().join(' ') + sceneWords().join(' ') + js + css), 'no brand marks');
  assert.match(doc, /no payment, fee, payout or commission terms are written anywhere/);       // the note is honest about what is not said
});

test('invented creators only: no real name, photo, face file or real place in the words, hidden text, script or CSS; avatars are plain shapes', () => {
  const src = code();
  assert.doesNotMatch(src, /\.json|\.csv|\bphoto\b|\.jpg|\.jpeg|\.png|\.gif|\.mp4|\.webm|<image|<img|url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)/i);
  assert.ok(items.get(16).includes('made-up creator') && /Illustration: .* is coming soon\./.test(W.label));
  assert.doesNotMatch(sceneWords().join(' ') + ' ' + items.get(16), /\b(Mr|Mrs|Ms|Dr)\b\.?|\b(Alabama|Alaska|California|Texas|Florida|New York|London|Paris|Chicago|Boston|America|Lincoln|Washington)\b/);       // no title, no name, no real place
  const av = js.match(/function avatar\(cls\) \{[\s\S]*?\n    \}/)[0];
  assert.match(av, /av-h/); assert.match(av, /av-b/); assert.doesNotMatch(av, /el\(|textContent|<text/);          // a head and shoulders only: no text, no face
  assert.ok((js.match(/'av\d'/g) || []).length >= 5, 'several different made-up people');
});

test('the scene tells the story: a recipe card with a film picture, four step icons and a Recipe tag, a Private to Public switch, a feed with one recipe and two frame templates, a coin tag, Use this recipe and a restyled film', () => {
  assert.match(js, /var STEPS = \['data', 'frames', 'look', 'voice'\];/);
  assert.ok(js.includes("scene.setAttribute('data-' + k, v)") || js.includes("scene.setAttribute('data-' + k, v);"));
  for (const k of ["card('cA', 'recipe'", "card('cB', 'recipe'", "card('cC', 'frames'", "card('cD', 'frames'"]) assert.ok(js.includes(k), k);
  assert.match(js, /set\('ch', 'pub'\)/); assert.match(js, /set\('ch', 'priv'\)/);
  assert.match(js, /icon\('globe'\)/); assert.match(js, /icon\('lock'\)/); assert.match(js, /icon\('coin'\)/);
  const coin = js.match(/coin: \[([\s\S]*?)\]\n      \}\[kind\]/)[1]; assert.doesNotMatch(coin, /text|[0-9]+ ?%/);              // a plain coin: no figure on it
  assert.match(css, /\.scm\[data-applied="1"\] \.scm-vthumb\{--sky:/);                                    // the viewer's film takes the recipe's palette
  assert.match(css, /\.pal-cool\{--sky:#8fd3d1;--sun:#f4fbe8;--h1:#2f9d9a;--h2:#1c6f78\}/);               // the same palette as the recipe card's film picture
  assert.match(css, /\.scm\[data-ch="pub"\] \.scm-hi\{transform:translateX\(100%\)\}/);
});

test('page-owned like Visual Director: known, last in the order, in the fallback and PAGE_ONLY, id community, and NOT a top-bar entry by the page code', () => {
  assert.ok(V && V.label === 'Community');
  assert.deepEqual(J(Dp.ORDER.slice(Dp.ORDER.indexOf('forecasts'), Dp.ORDER.indexOf('community') + 1)), ['forecasts', 'moments', 'geo_zoom', 'visual_director', 'community']);        // (Voice Match follows, WEB 12-02)
  assert.ok(Dp.FALLBACK.some(r => r.id === 'community' && r.status === 'soon') && !Dp.FALLBACK.some(r => r.id === 'community' && r.status === 'working'));
  assert.deepEqual(J(Dp.PAGE_ONLY.slice(0, 5)), ['forecasts', 'moments', 'geo_zoom', 'visual_director', 'community']);
  assert.equal(Dp.idFromHash('#/d/community'), 'community');
  assert.deepEqual(J(Dp.normalize([{ id: 'community', status: 'soon' }, { id: 'games', status: 'soon' }])), { working: [], soon: ['games', 'community'] });
  assert.equal(V.placeholder, undefined);
  for (const id of Object.keys(Dp.KNOWN)) if (!['studio', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match'].includes(id)) assert.equal(Dp.KNOWN[id].button, undefined, id);
});

test('the page draws the shared teaser for its id through the kit, and the sign-up button only through the existing offered rule', () => {
  assert.match(dep, /id !== 'studio' && window\.ryagramSoonKit \? window\.ryagramSoonKit\.teaser\(id\) : null/);
  assert.match(dep, /const offered = invited && \(!PAGE_ONLY\.includes\(id\) \|\| !!\(model && model\.announced && model\.announced\.has\(id\)\)\)/);
  assert.match(js, /ryagramSoonKit\.register\('community', make\)/); assert.match(js, /hashId: 'community'/);
});

test('the files are loaded with ?v= stamps, the kit first, after the page script; the new stamp is recorded', () => {
  for (const f of ['soon-teaser-kit.css', 'soon-community.css', 'soon-teaser-kit.js', 'soon-community.js']) assert.match(html, new RegExp(`/assets/${f.replace('.', '\\.')}\\?v=[0-9a-z]+"`), f);
  assert.ok(html.indexOf('soon-teaser-kit.js') > html.indexOf('/assets/app-departments.js') && html.indexOf('soon-community.js') > html.indexOf('soon-teaser-kit.js'));
  assert.match(html, /app-departments\.js\?v=2026120[23][a-z0-9]+/); assert.match(html, /soon-community\.js\?v=20261202cm1/); assert.match(html, /soon-community\.css\?v=20261202cm1/);
  const rec = JSON.parse(read('tests/asset-versions.json'))['app-departments.js'];
  assert.ok(rec['20261202cm1']); assert.ok(rec['20261202dr1'] && rec['20261202gz1'], 'old rows are kept');
});

test('files are small, no network call, no inline script or style, no image or video file', () => {
  const files = ['assets/soon-community.js', 'assets/soon-community.css', 'assets/soon-teaser-kit.js', 'assets/soon-teaser-kit.css'];
  let total = 0; for (const f of files) { const n = size(f); total += n; assert.ok(n < 20000, `${f} ${n}`); }
  assert.ok(total < 100000, `total ${total}`);
  assert.doesNotMatch(js, /fetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|import\(|eval\(|new Function|innerHTML|\.style\.|setAttribute\('style'/);
  assert.doesNotMatch(js + css, /url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)|<video|<img|\.mp4|\.webm|\.png|\.jpg/);
});

test('reduced motion: the CSS switches motion off, and the script draws one finished still of the feed with the coin tag and the restyled film (the kit runs no timers for it)', () => {
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{[\s\S]*animation:none[\s\S]*transition:none/);
  assert.match(js, /function still\(\)/); assert.match(js, /return \{ root: scene, steps: steps, still: still, reset: reset \}/);
  const still = js.match(/function still\(\) \{[\s\S]*?\n    \}/)[0]; assert.match(still, /'feed', 'coin', 'viewer', 'applied'/); assert.match(still, /set\('ch', 'pub'\)/); assert.doesNotMatch(still, /'tap'/);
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
  assert.doesNotMatch(js, /el\('(button|a|input|select)'|tabindex|onclick|addEventListener/);          // the switch and the Use this recipe button are drawn spans
});
