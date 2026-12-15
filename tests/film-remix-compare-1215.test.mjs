// Geo Zoom mode 1, COMPARE (GEO 12-15, Ryan's line): on a film page's "See this for your county?", the chosen county beside its state and the nation, from the
// film's OWN state files, in the browser, behind the switch zoomCompare (OFF). The section runs here on a tiny fake page with a fake fetch, like
// tests/film-remix-behaviour-1207.test.mjs. ALL DATA IN THIS FILE IS INVENTED for the test (made-up places and numbers); it is not the real public data.
// The page in a real browser: screenshots in proposals/GEO-ZOOM-COMPARE-1215 (Montgomery OH and Harris TX on the real files).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const env = { reduce: true, timers: [] };
const sandbox = { window: {}, matchMedia: q => ({ matches: env.reduce && /prefers-reduced-motion: reduce/.test(q) }), setTimeout: fn => { env.timers.push(fn); return env.timers.length; } };
vm.runInNewContext(read('assets/film-remix.js'), sandbox);
const R = sandbox.window.ryagramFilmRemix;
const copy = x => JSON.parse(JSON.stringify(x));

function recorder() {
  const log = [];
  const ctx = new Proxy({}, {
    get(t, k) { if (k === 'measureText') return s => ({ width: String(s).length * 10 }); if (k in t) return t[k]; return (...a) => { log.push([k, ...a]); }; },
    set(t, k, v) { t[k] = v; log.push(['set', k, v]); return true; },
  });
  return { ctx, log, texts: () => log.filter(c => c[0] === 'fillText').map(c => String(c[1])) };
}
class El {
  constructor(tag, attrs) { this.tag = tag; this.attrs = { ...attrs }; this.children = []; this.listeners = {}; this.hidden = !!attrs.hidden; this.disabled = !!attrs.disabled; this.value = attrs.value ?? ''; this.width = Number(attrs.width) || 0; this.height = Number(attrs.height) || 0; this._text = null; this.html = undefined; this.ctx = null; }
  append(...c) { this.children.push(...c); }
  replaceChildren(...c) { this.children = []; this._text = null; this.append(...c); }
  addEventListener(type, fn) { this.listeners[type] = fn; }
  setAttribute(k, v) { this.attrs[k] = v; }
  get textContent() { return this._text ?? this.children.map(c => (typeof c === 'string' ? c : c.textContent)).join(''); }
  set textContent(v) { this._text = String(v); this.children = []; }
  get innerHTML() { return this.html; }
  set innerHTML(v) { this.html = String(v); }
  getContext() { return this.ctx; }
  all(tag) { const out = []; const walk = e => { for (const c of e.children) if (c instanceof El) { if (c.tag === tag) out.push(c); walk(c); } }; walk(this); return out; }
}

// ---- invented data: two made-up states, so "the nation" here is the 2 states (no DC)
const YEARS = [2009, 2010, 2011, 2012, 2013];
const INDEX = { per_state: true, years: YEARS, measure: { label: 'Population', unit: 'people' }, label: 'Observed', source_line: 'Invented source line for the test.',
  states: [{ state: '48', file: 'tx.json', name: 'Texas' }, { state: '39', file: 'oh.json', name: 'Ohio' }] };
const sq = (x, y) => [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]];
const PACK = {
  '48': { state: '48', usps: 'TX', name: 'Texas', state_pop: [30, 40, 50, 60, 70], shapes: { '48001': sq(0, 0), '48003': sq(1, 0) },
    areas: [{ id: '48001', name: '<b>Alphaville</b> County, TX', pop: [10, 20, null, 40, 50], members: ['48001'] },
            { id: '48003', name: 'Betaburg County, TX', pop: [20, 20, 25, 25, 30], members: ['48003'] }] },
  '39': { state: '39', usps: 'OH', name: 'Ohio', state_pop: [5, 6, 7, 8, 9], shapes: { '39005': sq(0, 0) },
    areas: [{ id: '39005', name: 'Deltaford County, OH', pop: [5, 6, 7, 8, 9], members: ['39005'] }] },
};
const PAGE = { summary: { uploaded_data: false }, remix: { version: 1, public: true, kind: 'county', film_ref: 'test-film', places: 'test-places' } };
function fakeFetch(auto) {
  const waiting = new Map(), asked = [];
  const fetchJson = url => new Promise((res, rej) => { asked.push(url); const a = auto(url); if (a === 'FAIL') rej(new Error('status 404')); else if (a !== undefined) res(copy(a)); else waiting.set(url, { res, rej }); });
  return { fetchJson, asked, release: (url, v) => { waiting.get(url).res(copy(v)); waiting.delete(url); } };
}
const autoAll = (packs = PACK, index = INDEX) => url => {
  if (url === '/film/remix/test-places.json') return index;
  const m = url.match(/^\/film\/remix\/test-places\/([a-z]{2})\.json$/);
  return m ? packs[m[1] === 'tx' ? '48' : '39'] : undefined;
};
const tick = () => new Promise(r => setImmediate(r));
async function opened(fetch, compare = true) {
  env.timers = [];
  const byId = {};
  const h = (tag, attrs, ...kids) => { const e = new El(tag, attrs || {}); if (attrs && attrs.id) byId[attrs.id] = e; if (attrs && attrs.role === 'alert') byId.alert = e; e.append(...kids.flat(Infinity).filter(k => k != null && k !== false && k !== '')); return e; };
  R.section(PAGE, { h, compare, cta: '/make', funnel: null, fetchJson: fetch.fetchJson });
  const rec = recorder();
  byId['remix-canvas'].ctx = rec.ctx;
  await byId['remix-open'].listeners.click();
  return { el: byId, rec };
}
async function show(el, st, county) {
  el['remix-state'].value = st; await el['remix-state'].listeners.change(); await tick();
  el['remix-county'].value = county; el['remix-county'].listeners.change(); el['remix-go'].listeners.click();
}
const rowsOf = el => el['remix-compare-box'].all('tr').map(r => r.children.map(c => c.textContent).join(' | '));

test('SWITCH: compare is its own switch, exactly true only, and it is OFF (not in ryagram-config.js); ?zoomcompare works on localhost only', () => {
  for (const c of [null, {}, { zoomCompare: 'true' }, { zoomCompare: 1 }, { zoomCompare: 'account' }, { seeYourCounty: true }]) assert.equal(R.compareOn(c), false, JSON.stringify(c));
  assert.equal(R.compareOn({ zoomCompare: true }), true);
  assert.doesNotMatch(read('assets/ryagram-config.js'), /zoomCompare/, 'the switch stays OFF: the key is not in the shipped config');
  const film = read('assets/film.js');
  assert.match(film, /const compare = R\.compareOn\(window\.ryagramConfig\) \|\| \(local && params\.has\('zoomcompare'\)\);/);
  assert.match(film, /const local = \['localhost', '127\.0\.0\.1'\]\.includes\(location\.hostname\);/);
  assert.match(film, /R\.section\(page, \{ h, compare, funnel/);
  const html = read('film/index.html');
  for (const f of ['film-remix.js', 'film.js', 'film.css']) assert.match(html, new RegExp(`/assets/${f.replace('.', '\\.')}\\?v=20261215zc1`), f);
});

test('THE BUTTON: "See this for your county?" (the Geo Zoom words); with the switch off there is no compare, and nothing more is fetched', async () => {
  const f = fakeFetch(autoAll());
  const { el } = await opened(f, false);
  assert.equal(el['remix-open'].textContent, 'See this for your county?');
  await show(el, '48', '001');
  assert.equal(el['remix-compare'].hidden, true, 'MUST-FAIL: switch off, no Compare button');
  await el['remix-compare'].listeners.click(); await tick();
  assert.equal(el['remix-compare-box'].hidden, true);
  assert.deepEqual(f.asked, ['/film/remix/test-places.json', '/film/remix/test-places/tx.json'], 'only the index and the picked state');
});

test('COMPARE: the county, its state and the nation from the film\'s own files; shares, the change over common years, labels, nothing as HTML', async () => {
  const f = fakeFetch(autoAll());
  const { el, rec } = await opened(f);
  await show(el, '48', '001');
  assert.equal(el['remix-compare'].hidden, false);
  assert.equal(el['remix-compare'].textContent, 'Compare with the state and the nation');
  await el['remix-compare'].listeners.click(); await tick();
  assert.deepEqual(f.asked.filter(u => /\/[a-z]{2}\.json$/.test(u)).sort(), ['/film/remix/test-places/oh.json', '/film/remix/test-places/tx.json'], 'every listed state file, from this site, the picked one once');
  assert.equal(el['remix-compare-box'].hidden, false);
  assert.deepEqual(rowsOf(el), [
    'Year | <b>Alphaville</b> County | Texas | The 2 states | Share of the state',
    '2009 | 10 | 30 | 35 | 33.3%',
    '2010 | 20 | 40 | 46 | 50.0%',
    '2013 | 50 | 70 | 79 | 71.4%',
    'Change, 2009 to 2013 | +400.0% | +133.3% | +125.7% | ',
  ]);
  assert.equal(el['remix-compare'].textContent, 'Stop comparing');
  assert.equal(el['remix-live'].textContent, 'Comparing <b>Alphaville</b> County, Texas with the state and the 2 states.');
  assert.match(el['remix-compare-method'].textContent, /source's own \(Observed\)\. The nation is the state figures added up.*\(Calculated\)\.$/);
  assert.match(el['remix-compare-notin'].textContent, /Puerto Rico and the other territories are not in this film's files/);
  const box = [el['remix-compare-box'], ...el['remix-compare-box'].all('td'), ...el['remix-compare-box'].all('th')];
  assert.ok(box.every(e => e.html === undefined), 'MUST-FAIL: innerHTML is never set');
  const said = rec.texts();
  assert.ok(said.includes('Compare: <b>Alphaville</b> County, Texas'), said.join(' | '));
  for (const k of ['Change since 2009, percent', '<b>Alphaville</b> County', 'Texas', 'The 2 states', '0%', '+400%']) assert.ok(said.includes(k), `the picture says ${k}: ${said.join(' | ')}`);
  assert.ok(!said.concat(rowsOf(el)).some(t => /United States/.test(t)), 'MUST-FAIL: the total is named by what it covers, never United States');
});

test('COMPARE: a year any state leaves out has NO nation figure (never a partial sum), and the change uses only years all three publish', async () => {
  const packs = copy(PACK); packs['39'].state_pop = [5, null, 7, 8, null];
  const f = fakeFetch(autoAll(packs));
  const { el } = await opened(f);
  await show(el, '48', '003');
  await el['remix-compare'].listeners.click(); await tick();
  const rows = rowsOf(el);
  assert.equal(rows[2], '2010 | 20 | 40 | no figure | 50.0%', 'MUST-FAIL: Texas alone is not the nation');
  assert.equal(rows[3], '2013 | 30 | 70 | no figure | 42.9%');
  assert.equal(rows[4], 'Change, 2009 to 2012 | +25.0% | +100.0% | +94.3% | ', 'the change ends at the last year all three have');
  assert.deepEqual(copy(R.nationSeries([packs['48'], packs['39']], 5)), [35, null, 57, 68, null]);
  assert.deepEqual(copy(R.nationSeries([], 2)), [null, null], 'no states, no total');
});

test('COMPARE: DC is named, the table keeps the first year, every year ending in 0 and the last', () => {
  assert.equal(R.nationName([{ state: '01' }, { state: '11' }, { state: '56' }]), 'The 2 states and DC');
  assert.equal(R.nationName([{ state: '01' }]), 'The 1 states');
  assert.deepEqual(copy(R.tableYears([1969, 1970, 1975, 1980, 1999, 2000, 2024])), [0, 1, 3, 5, 6]);
});

test('COMPARE: a state file that fails or names another state means no comparison and a plain error; the county view stays', async () => {
  for (const bad of ['FAIL', PACK['48']]) {
    const f = fakeFetch(url => (url.endsWith('/oh.json') ? bad : autoAll()(url)));
    const { el } = await opened(f);
    await show(el, '48', '001');
    await el['remix-compare'].listeners.click(); await tick();
    assert.equal(el['remix-compare-box'].hidden, true, 'MUST-FAIL: no table without every state');
    assert.equal(el.alert.hidden, false);
    assert.match(el.alert.textContent, /could not all be loaded/);
    assert.equal(el['remix-compare'].textContent, 'Compare with the state and the nation');
    assert.match(el['remix-live'].textContent, /^<b>Alphaville<\/b> County, TX: population/);
  }
});

test('COMPARE: the whole state has nothing under it to compare; a new state, a new place or Stop ends the comparison', async () => {
  const f = fakeFetch(autoAll());
  const { el } = await opened(f);
  await show(el, '48', '000');
  assert.equal(el['remix-compare'].hidden, true, 'MUST-FAIL: no compare for the whole state');
  await show(el, '48', '001');
  await el['remix-compare'].listeners.click(); await tick();
  assert.equal(el['remix-compare-box'].hidden, false);
  await el['remix-compare'].listeners.click(); await tick();                        // Stop comparing
  assert.equal(el['remix-compare-box'].hidden, true);
  assert.match(el['remix-live'].textContent, /^<b>Alphaville<\/b> County, TX: population 50 people in 2013/);
  await el['remix-compare'].listeners.click(); await tick();
  el['remix-state'].value = '39'; await el['remix-state'].listeners.change(); await tick();
  assert.equal(el['remix-compare-box'].hidden, true, 'a new state ends it');
  assert.equal(el['remix-compare'].hidden, true);
});

test('COMPARE: states that arrive after the viewer picked another place are dropped, never drawn as the new place\'s comparison', async () => {
  const f = fakeFetch(url => (url.endsWith('/oh.json') ? undefined : autoAll()(url)));
  const { el } = await opened(f);
  await show(el, '48', '001');
  const slow = el['remix-compare'].listeners.click();                               // Ohio's file is still on its way
  el['remix-county'].value = '003'; el['remix-go'].listeners.click();              // the viewer picks Betaburg meanwhile
  f.release('/film/remix/test-places/oh.json', PACK['39']);
  await slow; await tick();
  assert.equal(el['remix-compare-box'].hidden, true, 'MUST-FAIL: the old comparison must not appear under the new place');
  assert.match(el['remix-live'].textContent, /^Betaburg County, TX: population/);
});

test('THE PICTURE: re-centred on the county (the map is clipped to its box), one percent scale for all three, no chart when there are no common years', () => {
  const rec = recorder();
  const place = PACK['48'].areas[1], lines = [place.pop, PACK['48'].state_pop, [35, 46, 57, 68, 79]];
  R.compareFrame(rec.ctx, 960, 440, PACK['48'], place, YEARS, lines, ['Betaburg County', 'Texas', 'The 2 states'], [0, 4], 4);
  assert.ok(rec.log.some(c => c[0] === 'clip'), 'the zoomed map stays in its box');
  assert.ok(rec.texts().includes('+133%') && rec.texts().includes('0%'));
  const none = recorder();
  R.compareFrame(none.ctx, 960, 440, PACK['48'], place, YEARS, lines, ['Betaburg County', 'Texas', 'The 2 states'], null, 4);
  assert.deepEqual(none.texts(), ['Compare: Betaburg County, Texas'], 'without common years: the heading only, no made-up line');
  assert.equal(R.compareRows({ pop: [null, 5] }, [1, 2], [3, 4], [2000, 2001]).change, null, 'one common year is not a change');
});
