// "Share your film" for data films (WEB 12-02): the caption, the copy fallback, the words (docs/share-your-film-words-1202.md), the switch, the compilation exclusion, and no new network beyond the public page JSON.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const read = p => fs.readFileSync(path.join(here, '..', p), 'utf8');

// A tiny DOM: enough for h() and the click handlers.
class El {
  constructor(tag) { this.tag = tag; this.attrs = {}; this.children = []; this.listeners = {}; this._text = ''; this.value = ''; this.hidden = false; this.selected = false; this.className = ''; }
  setAttribute(k, v) { this.attrs[k] = v; }
  append(...c) { this.children.push(...c); }
  replaceChildren(...c) { this.children = c; }
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() { return this._text + this.children.map(c => (typeof c === 'string' ? c : c.textContent)).join(''); }
  async click() { for (const f of this.listeners.click || []) await f({}); }
  focus() {} select() { this.selected = true; }
  after() {} remove() {}
  walk(out = []) { out.push(this); for (const c of this.children) if (c instanceof El) c.walk(out); return out; }
}
function h(tag, attrs = {}, ...children) {
  const el = new El(tag);
  for (const [k, v] of Object.entries(attrs)) { if (v == null || v === false) continue; if (k === 'class') el.className = v; else el.setAttribute(k, v === true ? '' : v); }
  for (const c of children.flat(Infinity)) if (c != null && c !== false && c !== '') el.children.push(c);
  return el;
}
const ctx = { Math, Number, String, Object, Array, JSON, Date, Error, Promise, Set, Map, URL, setTimeout, clearTimeout, location: { origin: 'https://example.test' } };
ctx.window = ctx; vm.createContext(ctx);
vm.runInContext(read('assets/film-share.js'), ctx);
vm.runInContext(read('assets/app-films.js'), ctx);
const S = ctx.ryagramFilmShare, F = ctx.ryagramFilms;
const URL1 = 'https://example.test/film/?s=AAAAAAAAAAAAAAAAAAAAAA';
const full = { title: 'Fast food and obesity', video_url: 'https://x.supabase.co/v.mp4', summary: { headline: 'Fast food and obesity', subhead: 'Same states? 48 states and DC, 2012-2023.',
  datasets: [{ sources: [{ name: 'CDC BRFSS' }, { name: 'Census CBP' }] }, { sources: [{ name: 'CDC BRFSS' }] }] } };
const find = (root, fn) => root.walk().filter(fn);
const btn = (root, label) => find(root, e => e.tag === 'button' && e.textContent === label)[0];

test('caption: title, one line on what it shows, Data line, link', () => {
  assert.equal(S.captionFor(full, URL1), `Fast food and obesity\nSame states? 48 states and DC, 2012-2023.\nData: CDC BRFSS, Census CBP\n${URL1}`);
});

test('caption: no sources means no Data line; no subhead falls back to a different headline, else nothing', () => {
  const noSrc = { title: 'T', summary: { headline: 'T', subhead: 'Sub', datasets: [{ sources: [] }] } };
  assert.equal(S.captionFor(noSrc, URL1), `T\nSub\n${URL1}`);
  assert.equal(S.captionFor({ title: 'T', summary: { headline: 'Headline', datasets: [] } }, URL1), `T\nHeadline\n${URL1}`);
  assert.equal(S.captionFor({ title: 'T', summary: { headline: 'T', subhead: 'T' } }, URL1), `T\n${URL1}`);       // nothing repeated, nothing invented
  assert.equal(S.captionFor({ title: 'T' }, URL1), `T\n${URL1}`);
  assert.ok(!/undefined|null/.test(S.captionFor({ title: 'T', summary: { datasets: [{ sources: [{ url: 'x' }, null] }, null] } }, URL1)));
});

test('words: every WORDS value is a numbered line in the words doc and the doc has nothing else, no em dash', () => {
  const doc = read('docs/share-your-film-words-1202.md');
  const lines = [...doc.matchAll(/^(\d+)\. (.*)$/gm)].map(m => m[2].trimEnd());
  const values = Object.values(S.WORDS).map(v => v.trimEnd());
  assert.deepEqual([...lines].sort(), [...values].sort());
  assert.ok(!/\u2014/.test(doc) && !/\u2014/.test(read('assets/film-share.js')));
  assert.match(doc, /FOR RYAN'S YES/);
});

test('block: Copy link, Download (a new-tab anchor with download), caption box and Copy caption; the AI label stays on the film page', () => {
  const el = S.make({ h, page: full, url: URL1, copy: async () => {} });
  assert.deepEqual(find(el, e => e.tag === 'button').map(b => b.textContent), ['Copy link', 'Copy caption']);
  const a = find(el, e => e.tag === 'a')[0];
  assert.equal(a.textContent, 'Download the video'); assert.equal(a.attrs.href, full.video_url); assert.equal(a.attrs.target, '_blank'); assert.equal(a.attrs.rel, 'noopener'); assert.ok('download' in a.attrs);
  assert.equal(find(el, e => e.tag === 'textarea')[0].value, S.captionFor(full, URL1));
  assert.match(read('assets/film.js'), /AI-assisted \(Ryagram\)/);
});

test('block: a film with no stored video says so instead of Download; a non-https or javascript address is never an anchor', () => {
  const none = S.make({ h, page: { ...full, video_url: null }, url: URL1 });
  assert.equal(find(none, e => e.tag === 'a').length, 0); assert.match(none.textContent, /video is no longer stored/);
  for (const bad of ['javascript:alert(1)', 'http://x.test/v.mp4', '/assets/v.webm']) assert.equal(find(S.make({ h, page: { ...full, video_url: bad }, url: URL1 }), e => e.tag === 'a').length, 0);
  assert.equal(find(S.make({ h, page: { ...full, video_url: '/assets/v.webm' }, url: URL1, local: true }), e => e.tag === 'a').length, 1);   // mock only
});

test('copy: Copied for about two seconds; a failing clipboard selects the text and shows the fallback sentence', async () => {
  const timers = []; ctx.setTimeout = (f, ms) => { timers.push([f, ms]); return timers.length; };
  const said = []; const ok = S.make({ h, page: full, url: URL1, copy: async t => { said.push(t); } });
  await btn(ok, 'Copy caption').click();
  assert.deepEqual(said, [S.captionFor(full, URL1)]); assert.equal(btn(ok, 'Copied') !== undefined, true);
  assert.equal(timers.at(-1)[1], 2000); timers.at(-1)[0]();
  assert.ok(btn(ok, 'Copy caption'));
  const bad = S.make({ h, page: full, url: URL1, copy: async () => { throw new Error('no'); } });
  await btn(bad, 'Copy link').click();
  assert.equal(find(bad, e => e.attrs.role === 'status')[0].textContent, 'Select the text and copy it.');
  assert.equal(find(bad, e => e.tag === 'input')[0].selected, true);
  await btn(bad, 'Copy caption').click(); assert.equal(find(bad, e => e.tag === 'textarea')[0].selected, true);
  assert.equal(S.make({ h, page: full, url: URL1, noLink: true }).walk().some(e => e.textContent === 'Copy link' && e.tag === 'button'), false);   // the app panel keeps its own one Copy link
});

test('share row (My films): Copy link needs no network; Download and Copy caption read the public JSON once, lazily', async () => {
  let loads = 0, copied = []; const slug = 'AAAAAAAAAAAAAAAAAAAAAA';
  const row = S.rowShare({ h, slug, copy: async t => { copied.push(t); }, fetchPage: async s => { loads += 1; assert.equal(s, slug); return full; } });
  assert.equal(loads, 0);
  await btn(row, 'Copy link').click(); assert.equal(loads, 0); assert.deepEqual(copied, [URL1]);
  await btn(row, 'Copy caption').click(); assert.equal(loads, 1); assert.equal(copied[1], S.captionFor(full, URL1));
  const fail = S.rowShare({ h, slug, copy: async () => {}, fetchPage: async () => { throw new Error('x'); } });
  await btn(fail, 'Copy caption').click(); assert.match(fail.textContent, /Couldn’t load the film’s page/);
});

test('fetchPage: only the public film-page URL, only for a slug the film page accepts', async () => {
  const urls = [];
  await assert.rejects(() => S.fetchPage('short', { base: 'https://b.test', fetch: async u => { urls.push(u); } }));
  await assert.rejects(() => S.fetchPage('../../etc/passwd/xxxxxxxxxx', { base: 'https://b.test', fetch: async u => { urls.push(u); } }));
  const got = await S.fetchPage('AAAAAAAAAAAAAAAAAAAAAA', { base: 'https://b.test', fetch: async u => { urls.push(u); return { ok: true, json: async () => full }; } });
  assert.deepEqual(urls, ['https://b.test/functions/v1/film-page?s=AAAAAAAAAAAAAAAAAAAAAA']); assert.equal(got.title, full.title);
  const src = read('assets/film-share.js');
  assert.equal((src.match(/fetch\b/g) || []).filter(Boolean).length > 0, true);
  assert.ok(!/XMLHttpRequest|sendBeacon|WebSocket|\.rpc\(|\.from\(/.test(src));
});

test('no innerHTML / insertAdjacentHTML / document.write in the share code or its hooks', () => {
  for (const f of ['assets/film-share.js', 'assets/app-films.js']) assert.ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write/.test(read(f)), f);
  const diffless = read('assets/film.js').split('function shareSection')[1].split('function render')[0];
  assert.ok(!/innerHTML/.test(diffless));
});

test('switch: shareFilm defaults to account (nobody until Ryan flips it); the public page shows the block only for exactly true or local mock', () => {
  const cfg = read('assets/ryagram-config.js');
  assert.match(cfg, /\n\s*shareFilm: 'account',/);
  const film = read('assets/film.js');
  assert.match(film, /mock \|\| window\.ryagramConfig\?\.shareFilm === true/);
  assert.match(film, /page\.sample \|\| sampleName/);                         // a sample page never has it
  assert.match(read('assets/app-library.js'), /featureOn\('shareFilm'\) === true \|\| !!window\.ryagramMock/);
  const sw = { ...ctx }; sw.window = sw; vm.createContext(sw); vm.runInContext(read('assets/app-switches.js'), sw);
  assert.equal(sw.ryagramSwitches.featureOn('shareFilm', { shareFilm: 'account' }), false);               // account switch with no list: off
});

test('hooks: film-share.js loads before film.js and before app-library.js, and the page stamps moved', () => {
  const film = read('film/index.html'), app = read('app/index.html');
  assert.ok(film.indexOf('/assets/film-share.js?v=') > 0 && film.indexOf('/assets/film-share.js?v=') < film.indexOf('/assets/film.js?v='));
  assert.ok(app.indexOf('/assets/film-share.js?v=') > 0 && app.indexOf('/assets/film-share.js?v=') < app.indexOf('/assets/app-library.js?v='));
  assert.match(read('film/index.html'), /Content-Security-Policy/);
});

// ---------------------------------------------------------------- My films: who gets a Share row
const V = (id, state = 'complete') => ({ id, project_id: 'p', number: 1, state });
const film = (pid, vid, state) => ({ project: { id: pid, title: pid, updated_at: '2026-12-01' }, version: V(vid, state), jobs: [] });
const readyRow = { status: 'ready' };
const SLUG = 'AAAAAAAAAAAAAAAAAAAAAA';
const info = { pages: new Map([['v1', { slug: SLUG }], ['vc', { slug: SLUG }]]), compilationIds: new Set(['pc']) };

test('My films: a published ready data film gets the Share row; unpublished gets the publish line; not-finished and compilations get nothing', () => {
  assert.deepEqual({ ...F.shareFor(readyRow, film('p1', 'v1'), info, S) }, { slug: SLUG });
  assert.deepEqual({ ...F.shareFor(readyRow, film('p2', 'v2'), info, S) }, { publish: true });
  assert.equal(F.shareFor({ status: 'making' }, film('p1', 'v1'), info, S), null);
  assert.equal(F.shareFor(readyRow, film('p3', 'v3', 'sampling'), info, S), null);            // a contact sheet is not a finished film
  assert.equal(F.shareFor(readyRow, film('p1', 'v1'), null, S), null);                         // pages unreadable: no guess
});

test('My films: a compilation row never gets the Share row, even if a public page row exists for it, nor the publish line', () => {
  const comp = film('pc', 'vc');
  assert.equal(F.shareFor(readyRow, comp, info, S), null);
  assert.equal(S.shareSlugFor(readyRow, comp, info), null);
  assert.equal(S.isCompilation(comp, info.compilationIds), true);
  assert.equal(S.isCompilation(film('p1', 'v1'), info.compilationIds), false);
});

test('app-data: myFilmPages is two reads (public pages, compilation project ids), both owner-only by RLS, with no other tables', () => {
  const src = read('assets/app-data.js'); const body = src.split('async myFilmPages()')[1].split('// confirmUploaded')[0];
  assert.deepEqual([...body.matchAll(/from\('([a-z_]+)'\)/g)].map(m => m[1]), ['film_pages', 'compilation_requests']);
  assert.match(body, /eq\('published', true\)/);
});
