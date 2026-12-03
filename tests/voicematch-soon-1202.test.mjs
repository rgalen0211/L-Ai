// Voice Match Coming soon page (WEB 12-02, Ryan's order): the words match docs/voice-match-coming-soon-words-1202.md, the page is page-owned (shown in the Coming soon menu, never a top-bar tab, no sign-up button
// until the server announces the id: the behaviour is also run in tests/departments.test.mjs), the teaser is small, honest, invented-characters-only, silent (no sound, no microphone), accessible and leak-free.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const size = p => fs.statSync(new URL(`../${p}`, import.meta.url)).size;
const dep = read('assets/app-departments.js'), js = read('assets/soon-voicematch.js'), css = read('assets/soon-voicematch.css'), doc = read('docs/voice-match-coming-soon-words-1202.md'), html = read('app/index.html');
const win = {}; vm.runInNewContext(dep, { window: win, document: {}, setTimeout, clearTimeout });
const Dp = win.ryagramDepartments, V = Dp.KNOWN.voice_match, J = x => JSON.parse(JSON.stringify(x));
const tw = {}; vm.runInNewContext(js, { window: tw }); const W = tw.VoiceMatchTeaser.words;
const items = new Map([...doc.matchAll(/^(\d+)\. (.+?)(?:   \(.*\))?$/gm)].map(m => [Number(m[1]), m[2]]));
const pageWords = () => [V.label, V.line, ...V.pitch, V.price, V.button, Dp.WORDS.tag];
const sceneWords = () => [W.label, W.region, W.line, W.pitch, W.tone, W.timing, W.accent, W.score];
const code = () => js.split('\n').filter(l => !l.startsWith('//')).join(' ');

test('the page words are exactly the numbered words list', () => {
  assert.equal(V.line, items.get(1)); assert.equal(V.pitch.length, 3); V.pitch.forEach((t, i) => assert.equal(t, items.get(2 + i)));
  assert.equal(V.price, items.get(5)); assert.equal(V.button, items.get(6)); assert.equal(Dp.WORDS.tag, items.get(7)); assert.equal(V.label, items.get(8));
  assert.match(doc, /FOR RYAN'S YES/);
  assert.equal(V.line, 'Do your best impression. See how close you got.');
  assert.deepEqual(J(V.pitch), ['Pick a voice and say a line your way.', 'Ryagram scores your impression out of 100.', 'Tips on pitch, tone, timing and pronunciation tell you what to tweak.']);
  assert.equal(V.price, 'Included with a Ryagram subscription.'); assert.equal(V.button, 'Be first to try it'); assert.equal(V.label, 'Voice Match');
});

test('the picture words are exactly the numbered words list; the label is exact', () => {
  assert.equal(W.label, items.get(9)); assert.equal(W.label, 'Illustration: Voice Match is coming soon.'); assert.ok(js.includes("'Illustration: Voice Match is coming soon.'"));
  assert.equal(W.pitch, items.get(10)); assert.equal(W.tone, items.get(11)); assert.equal(W.timing, items.get(12)); assert.equal(W.accent, items.get(13));
  assert.equal(W.line, items.get(14)); assert.equal(W.score, items.get(15)); assert.equal(W.region, items.get(16));
  assert.deepEqual([W.pitch, W.tone, W.timing, W.accent], ['Pitch', 'Tone', 'Timing', 'Pronunciation']);
  const hidden = items.get(17); assert.ok(hidden.startsWith('A made-up robot butler with a round head'));
  const body = js.match(/function describe\(\) \{([\s\S]*?)\n  \}/)[1]; for (const k of ['line', 'score', 'pitch', 'tone', 'timing', 'accent']) assert.ok(body.includes(`WORDS.${k}`), k);
  for (const t of [W.line, W.score, W.pitch, W.tone, W.timing, W.accent]) assert.ok(hidden.includes(t), t);
  // the hidden text built by the script is the numbered one, word for word
  const sandbox = { window: { ryagramSoonKit: { make: c => c, register() {} } } }; vm.runInNewContext(js, sandbox);
  assert.equal(sandbox.window.VoiceMatchTeaser.make().description, hidden);
  assert.match(doc, /ILLUSTRATIVE number only, not a real result/);          // the score is marked in the doc
});

test('every scene word the script draws is in the words list (no other literal text is put on the picture)', () => {
  for (const t of sceneWords()) assert.ok(doc.includes(t), t);
  const texts = [...js.matchAll(/el\('[a-z]+', '[^']*'(?: \+ [^,)]*(?:\([^)]*\))?[^,)]*)?, ([^;]*?)\)(?:[;,)]| \{)/g)].map(m => m[1]);
  assert.ok(texts.length >= 3, String(texts.length)); assert.ok(texts.some(t => t.includes('WORDS.line')) && texts.some(t => t.includes('WORDS.score')) && texts.some(t => t.includes('WORDS[x[0]]')));
  for (const t of texts) assert.doesNotMatch(t, /^'/, `a literal text on the picture: ${t}`);
  assert.doesNotMatch(js, /createElementNS?\([^)]*\)\.textContent|<text|textContent\s*=\s*'/);                 // no text inside the svg either
  assert.deepEqual([...js.matchAll(/TIPS = (\[.*\]);/g)].map(m => m[1]), ["[['pitch', 'up'], ['tone', 'down'], ['timing', 'up'], ['accent', 'down']]"]);        // four chips, each with an arrow
});

test('no em dash; digits only where the allow list says (the 100 in Ryan\'s line and the illustrative 87); no date; no claim of accuracy; no brand marks', () => {
  for (const t of [...pageWords(), ...sceneWords(), doc, js, css, items.get(17)]) assert.ok(!/—/.test(t));
  assert.deepEqual([...[...pageWords(), ...sceneWords(), items.get(17)].join(' ').matchAll(/[0-9]+/g)].map(m => m[0]).sort(), ['100', '87', '87']);        // the explicit allow list: 100 once (Ryan's page copy), 87 in the picture's score and in the hidden text; nowhere else
  assert.ok(!/\b(today|tomorrow|next (week|month|year)|by (spring|summer|autumn|fall|winter)|january|february|march|april|may|june|july|august|september|october|november|december)\b/i.test([V.line, ...V.pitch, V.price, V.button].join(' ')));
  assert.ok(!/\b(accura\w*|exact\w*|guarantee\w*|perfect\w*|always|never|best match|proven|official|flawless\w*|instant\w*|fair|certif\w*|legal\w*|licen[cs]\w*|copyright\w*|royalt\w*|free|cheap\w*|price\w*|earn\w*)\b/i.test([V.line, ...V.pitch, V.price, V.button, ...sceneWords().filter(t => t !== W.region), items.get(17)].join(' ')), 'no claim about accuracy, law or money');
  assert.ok(!/\b(tiktok|instagram|youtube|netflix|disney|google|apple|meta|spotify|shazam|siri|alexa|karaoke|singstar|openai|chatgpt|elevenlabs|midjourney|sora|runway|pixar)\b/i.test(pageWords().join(' ') + sceneWords().join(' ') + js + css), 'no brand marks');
  assert.match(doc, /ILLUSTRATIVE/); assert.match(doc, /No accuracy claim/);
});

test('invented characters only: no real name, voice, celebrity, photo or face file in the words, hidden text, script or CSS; the characters are plain shapes', () => {
  const src = code();
  assert.doesNotMatch(src, /\.json|\.csv|\bphoto\b|\.jpg|\.jpeg|\.png|\.gif|\.mp4|\.webm|\.mp3|\.wav|\.ogg|<image|<img|url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)/i);
  assert.ok(items.get(17).includes('made-up robot butler') && items.get(17).includes('made-up player') && /Illustration: .* is coming soon\./.test(W.label));
  assert.doesNotMatch(sceneWords().join(' ') + ' ' + items.get(17), /\b(Mr|Mrs|Ms|Dr|Sir|Lady|Lord|Captain)\b\.?|\b(Alabama|Alaska|California|Texas|Florida|New York|London|Paris|Chicago|Boston|America|Lincoln|Washington)\b/);       // no title, no name, no real place
  assert.equal(W.line, 'Tea is served. Splendid day!');
  for (const fn of ['robot', 'player']) { const f = js.match(new RegExp(`function ${fn}\\(\\) \\{[\\s\\S]*?\\n    \\}`))[0]; assert.doesNotMatch(f, /el\(|textContent|<text/); }          // shapes only: no text, no name
  assert.match(js, /bt-head/); assert.match(js, /pl-head/);
});

test('silent and private: nothing is played, recorded or asked for; the mic and the waves are only drawn', () => {
  const all = js + '\n' + css;
  assert.doesNotMatch(all, /audio|sound\s*:|getUserMedia|microphone|mediaDevices|MediaRecorder|MediaStream|AudioContext|webkitAudio|SpeechRecognition|SpeechSynthesis|speechSynthesis|\.play\(|<video|permissions/i);
  assert.match(js, /nothing is played or recorded/);          // the file says so for the next reader
  assert.match(items.get(17), /The sound is only drawn; nothing is played\./);
  assert.match(doc, /Nothing is played, recorded or asked of the visitor/);
});

test('the scene tells the story: a robot butler and its wave, a player with a drawn mic and a second wave that lines up in two steps, a dial landing on a score, four tips with arrows', () => {
  assert.match(js, /var TOTAL = \d+, BARS = 32;/);
  assert.ok(js.includes("scene.setAttribute('data-' + k, v)"));
  for (const k of ["set('bot', '1')", "set('tw', '1')", "set('pl', '1')", "set('pw', '1')", "set('al', '1')", "set('al', '2')", "set('dial', '1')", "set('num', '1')", "set('c1', '1')", "set('c4', '1')"]) assert.ok(js.includes(k), k);
  assert.match(js, /function arrow\(dir\)/); assert.match(js, /ar-' \+ dir/); assert.match(css, /\.ar-up \.ar-s\{stroke:/); assert.match(css, /\.ar-down \.ar-s\{stroke:/);
  assert.match(css, /\.svm\[data-pw="1"\]\[data-al="1"\] \.svm-pb \.svm-b\{transform:scaleY\(var\(--s1\)\)/); assert.match(css, /\.svm\[data-pw="1"\]\[data-al="2"\] \.svm-pb \.svm-b\{transform:scaleY\(var\(--s2\)\)/);
  assert.match(css, /\.svm\[data-dial="1"\] \.dl-fg\{stroke-dashoffset:13;/);            // the dial lands at the illustrative 87 per cent of the arc
  // the second wave really does end up closer to the first than it started: run the bar maths
  const bars = []; const set = {}; const mk = () => ({ style: { setProperty(k, v) { this[k] = v; } }, appendChild() {}, setAttribute() {}, classList: { add() {}, remove() {} } });
  const kit = { make: c => c, register() {} };
  const els = []; const doc2 = { createElement: () => { const e = mk(); els.push(e); return e; }, createElementNS: () => mk() };
  const g = { ryagramSoonKit: kit }; const ctx = { window: g, document: doc2 }; vm.runInNewContext(js, ctx);
  const cfg = g.VoiceMatchTeaser.make(); const sc = cfg.build({ el: (t, c, x) => { const e = mk(); els.push(e); return e; }, sv: () => mk() });
  const pb = els.map(e => e.style).filter(e => e['--s0'] !== undefined); assert.equal(pb.length, 32);
  const gap = k => pb.reduce((a, e, i) => a + Math.abs(Number(e[k]) - Number(els.map(e => e.style).filter(x => x['--t'] !== undefined)[i]['--t'])), 0);
  assert.ok(gap('--s1') < gap('--s0') * 0.5 && gap('--s2') < gap('--s1') * 0.5, `${gap('--s0')} ${gap('--s1')} ${gap('--s2')}`);
  assert.ok(sc.steps.length >= 10);
});

test('page-owned like Community: known, after it in the order, in the fallback and PAGE_ONLY, id voice_match, and NOT a top-bar entry by the page code', () => {
  assert.ok(V && V.label === 'Voice Match');
  assert.deepEqual(J(Dp.ORDER.slice(Dp.ORDER.indexOf('forecasts'))), ['forecasts', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match']);
  assert.ok(Dp.FALLBACK.some(r => r.id === 'voice_match' && r.status === 'soon') && !Dp.FALLBACK.some(r => r.id === 'voice_match' && r.status === 'working'));
  assert.ok(Dp.PAGE_ONLY.includes('voice_match') && Dp.PAGE_ONLY.indexOf('voice_match') > Dp.PAGE_ONLY.indexOf('community'));
  assert.equal(Dp.idFromHash('#/d/voice_match'), 'voice_match');
  assert.deepEqual(J(Dp.normalize([{ id: 'voice_match', status: 'soon' }, { id: 'games', status: 'soon' }])), { working: [], soon: ['games', 'voice_match'] });
  assert.equal(V.placeholder, undefined);
  for (const id of Object.keys(Dp.KNOWN)) if (!['studio', 'moments', 'geo_zoom', 'visual_director', 'community', 'voice_match'].includes(id)) assert.equal(Dp.KNOWN[id].button, undefined, id);
});

test('the page draws the shared teaser for its id through the kit, and the sign-up button only through the existing offered rule', () => {
  assert.match(dep, /id !== 'studio' && window\.ryagramSoonKit \? window\.ryagramSoonKit\.teaser\(id\) : null/);
  assert.match(dep, /const offered = invited && \(!PAGE_ONLY\.includes\(id\) \|\| !!\(model && model\.announced && model\.announced\.has\(id\)\)\)/);
  assert.match(js, /ryagramSoonKit\.register\('voice_match', make\)/); assert.match(js, /hashId: 'voice_match'/);
});

test('the files are loaded with ?v= stamps, the kit first, after the page script; the new stamp is recorded and the old rows are kept', () => {
  for (const f of ['soon-teaser-kit.css', 'soon-voicematch.css', 'soon-teaser-kit.js', 'soon-voicematch.js']) assert.match(html, new RegExp(`/assets/${f.replace('.', '\\.')}\\?v=[0-9a-z]+"`), f);
  assert.ok(html.indexOf('soon-teaser-kit.js') > html.indexOf('/assets/app-departments.js') && html.indexOf('soon-voicematch.js') > html.indexOf('soon-teaser-kit.js'));
  assert.match(html, /app-departments\.js\?v=20261203hn2/); assert.match(html, /soon-voicematch\.js\?v=20261203hn2/); assert.match(html, /soon-voicematch\.css\?v=20261202vm1/);
  const rec = JSON.parse(read('tests/asset-versions.json'))['app-departments.js'];
  assert.ok(rec['20261202vm1']); assert.ok(rec['20261202cm1'] && rec['20261202dr1'] && rec['20261202gz1'], 'old rows are kept');
});

test('files are small, no network call, no inline script or style attribute, no image, video or sound file', () => {
  const files = ['assets/soon-voicematch.js', 'assets/soon-voicematch.css', 'assets/soon-teaser-kit.js', 'assets/soon-teaser-kit.css'];
  let total = 0; for (const f of files) { const n = size(f); total += n; assert.ok(n < 20000, `${f} ${n}`); }
  assert.ok(total < 100000, `total ${total}`);
  assert.doesNotMatch(js, /fetch\s*\(|XMLHttpRequest|WebSocket|sendBeacon|import\(|eval\(|new Function|innerHTML|\.style\.(?!setProperty)|setAttribute\('style'|localStorage|sessionStorage|document\.cookie/);
  assert.doesNotMatch(js + css, /url\(|https?:\/\/(?!www\.w3\.org\/2000\/svg)|<video|<img|\.mp4|\.webm|\.png|\.jpg|\.mp3|\.wav/);
});

test('reduced motion: the CSS switches motion off, and the script draws one finished still with both waves lined up, the score and the four tips (the kit runs no timers for it)', () => {
  assert.match(css, /@media \(prefers-reduced-motion:reduce\)\{[\s\S]*animation:none[\s\S]*transition:none/);
  assert.match(js, /function still\(\)/); assert.match(js, /return \{ root: scene, steps: steps, still: still, reset: reset \}/);
  const still = js.match(/function still\(\) \{[\s\S]*?\n    \}/)[0]; assert.match(still, /'dial', 'num', 'c1', 'c2', 'c3', 'c4'/); assert.match(still, /set\('al', '2'\)/); assert.match(still, /'pw'/);
});

test('the scene is 10 to 15 seconds and its steps are in order, inside the total', () => {
  const total = Number(js.match(/var TOTAL = (\d+),/)[1]); assert.ok(total >= 10000 && total <= 15000, String(total));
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
  assert.doesNotMatch(js, /el\('(button|a|input|select)'|tabindex|onclick|addEventListener/);          // the chips and the mic are drawn shapes, not controls
});
