// "See your county": the behaviour the other two suites do not prove (GEO 12-07, from GAMES' NOT_COVERED list in tests/film_remix_mutants.mjs).
// The section runs here on a small fake page, a fake fetch the test resolves by hand, a fake timer queue and a canvas context that records every call.
// All data in this file is invented for the test (three made-up counties, made-up numbers); it is not the real public data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

// ---- the world the code sees: matchMedia and setTimeout are switched per test
const env = { reduce: false, timers: [] };
const sandbox = {
  window: {},
  matchMedia: q => ({ matches: env.reduce && /prefers-reduced-motion: reduce/.test(q) }),
  setTimeout: (fn) => { env.timers.push(fn); return env.timers.length; },
};
vm.runInNewContext(read('assets/film-remix.js'), sandbox);
const R = sandbox.window.ryagramFilmRemix;

// a canvas context that records every call and every property set, in order
function recorder() {
  const log = [], store = {};
  const ctx = new Proxy(store, {
    get(t, k) {
      if (k === 'measureText') return s => ({ width: String(s).length * 10 });
      if (k in t) return t[k];
      return (...a) => { log.push([k, ...a]); };
    },
    set(t, k, v) { t[k] = v; log.push(['set', k, v]); return true; },
  });
  return { ctx, log, texts: () => log.filter(c => c[0] === 'fillText').map(c => String(c[1])) };
}

// a tiny DOM: enough for section() (h, events, text, attributes)
class El {
  constructor(tag, attrs) {
    this.tag = tag; this.attrs = { ...attrs }; this.children = []; this.listeners = {};
    this.hidden = !!attrs.hidden; this.disabled = !!attrs.disabled; this.value = attrs.value ?? '';
    this.width = Number(attrs.width) || 0; this.height = Number(attrs.height) || 0;
    this._text = null; this.html = undefined; this.ctx = null;
  }
  append(...c) { this.children.push(...c); }
  replaceChildren(...c) { this.children = []; this.append(...c); }
  addEventListener(type, fn) { this.listeners[type] = fn; }
  setAttribute(k, v) { this.attrs[k] = v; }
  get textContent() { return this._text ?? this.children.map(c => (typeof c === 'string' ? c : c.textContent)).join(''); }
  set textContent(v) { this._text = String(v); this.children = []; }
  get innerHTML() { return this.html; }
  set innerHTML(v) { this.html = String(v); }
  getContext() { return this.ctx; }
  options() { return this.children.filter(c => c instanceof El).map(c => c.textContent); }
}

// ---- invented data: two states, made-up counties and numbers
const YEARS = [2001, 2002, 2003, 2004, 2005];
const INDEX = { per_state: true, years: YEARS, measure: { label: 'Population', unit: 'people' }, label: 'Observed', source_line: 'Invented source line for the test.',
  states: [{ state: '48', file: 'tx.json', name: 'Texas' }, { state: '39', file: 'oh.json', name: 'Ohio' }] };
const sq = (x, y) => [[[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1], [x, y]]];
const PACK = {
  '48': { state: '48', usps: 'TX', name: 'Texas', state_pop: [30, 40, 50, 60, 70], shapes: { '48001': sq(0, 0), '48003': sq(1, 0) },
    areas: [{ id: '48001', name: 'Alphaville County, TX', pop: [10, 20, null, 40, 50], members: ['48001'] },
            { id: '48003', name: 'Betaburg County, TX', pop: [20, 20, 25, 25, 30], members: ['48003'] }],
    left_out: [{ name: '<b>Gammaton</b>, TX', why: 'merged into Betaburg' }] },
  '39': { state: '39', usps: 'OH', name: 'Ohio', state_pop: [5, 6, 7, 8, 9], shapes: { '39005': sq(0, 0) },
    areas: [{ id: '39005', name: 'Deltaford County, OH', pop: [5, 6, 7, 8, 9], members: ['39005'] }] },
};
const PAGE = { summary: { uploaded_data: false }, remix: { version: 1, public: true, kind: 'county', film_ref: 'test-film', places: 'test-places' } };
const copy = x => JSON.parse(JSON.stringify(x));

// a fetch the test answers: each url waits until the test resolves it (or answers at once with `auto`)
function fakeFetch(auto) {
  const waiting = new Map();
  const fetchJson = url => new Promise((res, rej) => {
    const answer = auto(url);
    if (answer !== undefined) res(copy(answer)); else waiting.set(url, { res, rej });
  });
  return { fetchJson, release: (url, value) => { waiting.get(url).res(copy(value)); waiting.delete(url); } };
}
const autoAll = (packs = PACK) => url => {
  if (url === '/film/remix/test-places.json') return INDEX;
  const m = url.match(/^\/film\/remix\/test-places\/([a-z]{2})\.json$/);
  if (m) return packs[m[1] === 'tx' ? '48' : '39'];
  return undefined;
};
const tick = () => new Promise(r => setImmediate(r));

// build the section and open it; returns the elements by id and the canvas recorder
async function opened(fetch) {
  env.timers = [];
  const byId = {};
  const h = (tag, attrs, ...kids) => { const e = new El(tag, attrs || {}); if (attrs && attrs.id) byId[attrs.id] = e; if (attrs && attrs.role === 'alert') byId.alert = e; e.append(...kids); return e; };
  R.section(PAGE, { h, cta: '/make', funnel: null, fetchJson: fetch.fetchJson });
  const rec = recorder();
  byId['remix-canvas'].ctx = rec.ctx;
  await byId['remix-open'].listeners.click();
  return { el: byId, rec };
}
async function pick(el, sel, value) { el[sel].value = value; const p = el[sel].listeners.change(); await tick(); return p; }

test('BEHAVIOUR: a slow state file that arrives after a newer pick is dropped, never drawn into the newer list', async () => {
  const f = fakeFetch(url => (url.endsWith('/tx.json') ? undefined : autoAll()(url)));
  const { el } = await opened(f);
  const slow = pick(el, 'remix-state', '48');                                     // Texas is asked for and stays in flight
  await pick(el, 'remix-state', '39');                                            // the viewer moves on to Ohio, which arrives at once
  assert.ok(el['remix-county'].options().some(t => /Deltaford/.test(t)), 'Ohio is listed');
  f.release('/film/remix/test-places/tx.json', PACK['48']);                       // now the old Texas file arrives
  await slow; await tick();
  const opts = el['remix-county'].options();
  assert.ok(!opts.some(t => /Alphaville|Betaburg|Texas/.test(t)), `MUST-FAIL: the late Texas file must not reach the Ohio list: ${opts.join(' | ')}`);
});

test('BEHAVIOUR: a state file that names another state is refused: an error, and no county list', async () => {
  const f = fakeFetch(autoAll({ '48': PACK['39'], '39': PACK['39'] }));         // asked for Texas, the file says Ohio
  const { el } = await opened(f);
  await pick(el, 'remix-state', '48');
  assert.equal(el['remix-county'].disabled, true, 'MUST-FAIL: another state\'s file must not open the county list');
  assert.equal(el.alert.hidden, false, 'the error is shown');
  assert.match(el.alert.textContent, /could not be loaded/);
  assert.ok(!el['remix-county'].options().some(t => /Deltaford/.test(t)), 'no Ohio county under Texas');
});

test('BEHAVIOUR: the left-out list goes in as text, never as HTML', async () => {
  const f = fakeFetch(autoAll());
  const { el } = await opened(f);
  await pick(el, 'remix-state', '48');
  const left = el['remix-left'];
  assert.equal(left.hidden, false);
  assert.equal(left.html, undefined, 'MUST-FAIL: innerHTML must never be set');
  assert.match(left.textContent, /Not in the list: <b>Gammaton<\/b> \(merged into Betaburg\)\./);
});

test('BEHAVIOUR: a new pick stops the old animation; only the new place is drawn after it', async () => {
  env.reduce = false;
  const f = fakeFetch(autoAll());
  const { el, rec } = await opened(f);
  await pick(el, 'remix-state', '48');
  await pick(el, 'remix-county', '001');
  el['remix-go'].listeners.click();
  assert.ok(env.timers.length > 0, 'the first animation is running');
  await pick(el, 'remix-county', '003');
  const mark = rec.log.length;
  el['remix-go'].listeners.click();
  for (let n = 0; n < 50 && env.timers.length; n++) env.timers.shift()();
  const after = rec.log.slice(mark).filter(c => c[0] === 'fillText').map(c => String(c[1]));
  assert.ok(after.includes('Betaburg County'), 'the new place is drawn');
  assert.ok(!after.includes('Alphaville County'), 'MUST-FAIL: the old place must not be drawn after the new pick');
});

test('BEHAVIOUR: reduced motion shows the last year at once, with no animation', async () => {
  env.reduce = true;
  try {
    const f = fakeFetch(autoAll());
    const { el, rec } = await opened(f);
    await pick(el, 'remix-state', '48');
    await pick(el, 'remix-county', '003');
    el['remix-go'].listeners.click();
    assert.equal(env.timers.length, 0, 'MUST-FAIL: no animation step is queued');
    assert.ok(rec.texts().includes('2005: 30'), `the first and only frame is the last year: ${rec.texts().join(' | ')}`);
    assert.ok(!rec.texts().includes('2001: 20'), 'never the first year');
  } finally { env.reduce = false; }
});

test('BEHAVIOUR: a year the source does not publish is said as not published, never 0', () => {
  const rec = recorder(), pack = PACK['48'], place = R.placeOf(pack, '001');
  R.countyFrame(rec.ctx, 960, 440, pack, place, YEARS, 2, INDEX.measure);
  assert.ok(rec.texts().includes('2003: not published'), `MUST-FAIL: ${rec.texts().join(' | ')}`);
  assert.ok(!rec.texts().some(t => /^2003: 0$/.test(t)));
});

test('BEHAVIOUR: a gap year breaks the line: the pen lifts and starts again after it', () => {
  const rec = recorder(), pack = PACK['48'], place = R.placeOf(pack, '001');   // 10, 20, gap, 40, 50
  R.countyFrame(rec.ctx, 960, 440, pack, place, YEARS, 4, INDEX.measure);
  const start = rec.log.findIndex(c => c[0] === 'set' && c[1] === 'lineWidth' && c[2] === 3);
  assert.ok(start > 0, 'the series line is drawn');
  const end = rec.log.findIndex((c, i) => i > start && c[0] === 'stroke');
  const line = rec.log.slice(start, end);
  assert.equal(line.filter(c => c[0] === 'moveTo').length, 2, 'MUST-FAIL: two pieces, one each side of the gap');
  assert.equal(line.filter(c => c[0] === 'lineTo').length, 2, 'one segment in each piece');
});
