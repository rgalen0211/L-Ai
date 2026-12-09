// WEB 12-08: the What's new page (/whats-new/) and the download page's "What is new" section. Guarantees: both are hidden unless the site switch whatsNew is exactly true (it is false); the strings in
// assets/whats-new-words.js are exactly the lines of docs/whats-new-words-1208.md (same ids, same text); the static pages hold no sentence of their own except the house "not available yet" line; [VERSION] and [DATE]
// stay visible gaps (no version or date is invented); no price, legal wording, number, mail address or outside link; ASCII only.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const page = read('whats-new/index.html'), dl = read('download/index.html'), doc = read('docs/whats-new-words-1208.md');
const wordsJs = read('assets/whats-new-words.js'), logic = read('assets/whats-new.js'), css = read('assets/whats-new.css'), cfgJs = read('assets/ryagram-config.js');
const lines = doc.split('\n').filter(l => /^W[ND]\d+ \| /.test(l)).map(l => { const [id, what, ...rest] = l.split(' | '); return { id, what, text: rest.join(' | ').trim() }; });

function words() { const w = {}; vm.runInNewContext(wordsJs, { window: w }); return w.ryagramWhatsNewWords; }
function el(attrs) { return { attrs, hidden: undefined, textContent: '', getAttribute(k) { return this.attrs[k]; } }; }
function run(cfg, w = words()) {
  const texts = [...(page + dl).matchAll(/data-wn="(\w+)"/g)].map(m => el({ 'data-wn': m[1] }));
  const on = [el({}), el({})], off = [el({})];
  const doc_ = { querySelectorAll: s => (s === '[data-wn]' ? texts : s === '[data-wn-on]' ? on : s === '[data-wn-off]' ? off : []) };
  vm.runInNewContext(logic, { window: { ryagramConfig: cfg, ryagramWhatsNewWords: w }, document: doc_ });
  return { texts, on: on.map(e => e.hidden), off: off.map(e => e.hidden) };
}

test('the switch is false and the pages stay hidden unless it is exactly true', () => {
  assert.match(cfgJs, /\n  whatsNew: false,/);
  for (const cfg of [undefined, {}, { whatsNew: false }, { whatsNew: 'true' }, { whatsNew: 1 }, { whatsNew: 'account' }]) {
    const r = run(cfg); assert.deepEqual(r.on, [true, true], JSON.stringify(cfg)); assert.deepEqual(r.off, [false], JSON.stringify(cfg));
  }
  const r = run({ whatsNew: true }); assert.deepEqual(r.on, [false, false]); assert.deepEqual(r.off, [true]);
  assert.match(page, /<div id="wn-page" data-wn-on hidden>/); assert.match(dl, /<section id="wn-dl" data-wn-on hidden /);
  assert.match(page, /<p id="wn-off" data-wn-off data-wn="WN11">This page is not available yet\.<\/p>/);
});

test('the strings are exactly the lines of the words doc', () => {
  const w = words(); assert.equal(lines.length, 15, `${lines.length} lines`);
  assert.equal(new Set(lines.map(l => l.id)).size, lines.length, 'unique ids');
  assert.deepEqual(Object.keys(w).sort(), lines.map(l => l.id).sort(), 'same ids');
  for (const l of lines) assert.equal(w[l.id], l.text, l.id);
  assert.ok(/FOR RYAN'S YES/.test(doc) && /DRAFT/.test(doc));
});

test('every data-wn id on the pages has a string, and the static pages carry no other sentence', () => {
  const w = words();
  for (const m of (page + dl).matchAll(/data-wn="(\w+)"/g)) assert.ok(Object.prototype.hasOwnProperty.call(w, m[1]), m[1]);
  const dlSec = dl.slice(dl.indexOf('<section id="wn-dl"'), dl.indexOf('</section>', dl.indexOf('<section id="wn-dl"')));
  assert.equal(dlSec.replace(/<[^>]+>/g, '').trim(), '', 'download section has no static text');
  const wn = page.slice(page.indexOf('<main'), page.indexOf('</main>'));
  const nodes = wn.replace(/<[^>]+>/g, '\n').split('\n').map(s => s.trim()).filter(Boolean);
  assert.deepEqual(nodes, ['This page is not available yet.']);
  const r = run({ whatsNew: true }, w);
  assert.equal(r.texts.length, [...(page + dl).matchAll(/data-wn="/g)].length);
  assert.ok(r.texts.every(t => t.textContent === w[t.attrs['data-wn']]));
  const bare = run({ whatsNew: true }, { WN1: 'x' }); assert.ok(bare.texts.filter(t => t.attrs['data-wn'] !== 'WN1').every(t => t.textContent === ''), 'an id with no string leaves the element empty');
});

test('the gaps are visible: [VERSION] and [DATE] stay in the words, and no version, date, number, price, legal or boasting word is written', () => {
  const w = words();
  assert.ok(w.WN2.includes('[VERSION]') && w.WN2.includes('[DATE]') && w.WD2.includes('[VERSION]') && w.WD2.includes('[DATE]'));
  const rest = Object.entries(w).map(([k, t]) => t.replace(/\[VERSION\]|\[DATE\]/g, '')).join('\n');
  assert.ok(!/\d/.test(rest), 'no digit: no version, date or number');
  assert.ok(!/[$]|\bprice\b|credits?\b|\bfree\b|liab|warrant|legal|licen|copyright|\bAI\b|best|fast|perfect|guarantee|always|never/i.test(rest), 'no price, legal, AI or boasting word');
  assert.ok(!/\b(we|our|us)\b/i.test(rest), 'no first person');
  assert.ok(!/\x40|https?:|www\./.test(rest), 'no mail address or link');
});

test('Beta is labelled with the site\'s own sentence: WN4 is the download page sentence unchanged, WN3 is the tag word', () => {
  const w = words();
  assert.ok(dl.includes('What Beta means: Ryagram is still being tested, so things may change or not work as they should.'));
  assert.equal(w.WN4, 'What Beta means: Ryagram is still being tested, so things may change or not work as they should.');
  assert.equal(w.WN3, 'Beta');
  const dm = read('tools/desktop_maker.py');
  assert.ok(dm.includes('MODE_BETA_WORD = "Beta"'));
  assert.match(page, /id="wn-song">[\s\S]*data-wn="WN3"/); assert.match(page, /id="wn-amv">[\s\S]*data-wn="WN3"/);
  assert.ok(w.WD3.includes('Make a song (Beta)') && w.WD3.includes('Make an AMV (Beta)'));
});

test('the pages are noindex, self-only, no inline script, config before the scripts, and linked from no other page', () => {
  for (const [n, h] of [['whats-new', page]]) {
    assert.match(h, /<meta name="robots" content="noindex, nofollow">/, n);
    const csp = h.match(/Content-Security-Policy" content="([^"]+)"/)[1];
    assert.ok(/script-src 'self';/.test(csp) && /connect-src 'none'/.test(csp) && !/unsafe-/.test(csp), n);
    assert.ok(!/<script(?![^>]*\bsrc=)/.test(h) && !/\son[a-z]+=/.test(h) && !/\sstyle="/.test(h) && !/<style/.test(h), `${n}: no inline code or style`);
  }
  for (const h of [page, dl]) {
    const c = h.indexOf('/assets/ryagram-config.js'), w = h.indexOf('/assets/whats-new-words.js'), l = h.indexOf('/assets/whats-new.js');
    assert.ok(c > 0 && c < w && w < l, 'config, then words, then logic');
    for (const m of h.matchAll(/(?:src|href)="(\/assets\/[^"?]+)(\?v=[0-9a-z]+)?"/g)) { assert.ok(fs.existsSync(new URL(`..${m[1]}`, import.meta.url)), m[1]); assert.ok(m[2], `${m[1]} has a ?v=`); }
  }
  const others = fs.readdirSync(new URL('..', import.meta.url), { recursive: true }).filter(f => !/node_modules|\.git[\\/]|^tests[\\/]|^docs[\\/]|^whats-new[\\/]|whats-new/.test(f) && /\.(html|js)$/.test(f));
  for (const f of others) { const t = read(f.replace(/\\/g, '/')); if (f.replace(/\\/g, '/') === 'download/index.html') continue; assert.ok(!/href="\/whats-new\/?"/.test(t), `${f} links to /whats-new/`); }
  assert.match(dl, /<a class="wn-link" href="\/whats-new\/" data-wn="WD4"><\/a>/, 'only the hidden download section links to it');
});

test('ASCII only, no em dash, no mail address in the new files', () => {
  for (const [n, t] of [['page', page], ['words js', wordsJs], ['logic', logic], ['css', css], ['doc', doc]]) {
    assert.ok(!/[^\x00-\x7f]/.test(t), `${n}: non-ASCII`); assert.ok(!/\x40/.test(t), `${n}: at sign`);
  }
  assert.ok(!/[^\x00-\x7f]/.test(dl.slice(dl.indexOf('<section id="wn-dl"'), dl.indexOf('</section>', dl.indexOf('<section id="wn-dl"')))));
});
