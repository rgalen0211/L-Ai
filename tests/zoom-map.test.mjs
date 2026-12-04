// Zoom map prototype (GEO 11-27): the data files, the switch gate and the stamps.
//   data: 49 areas (the contiguous states and DC); every area has five integer years (July 1 of 2020 to 2024, POPESTIMATE2020..2024,
//         spot-checked against the cached CSV when it is present); one county file per state, loaded lazily, whose county count equals the
//         2024 boundary file's (read from the .dbf on this machine when the cache is present; always against the index's own counts);
//   gate: #/labs/map is routed only when featureOn('zoomMap') is true; the switch is 'account'; nothing links to the page;
//   stamps: every data file is loaded with the one ?v= the data says it is; the CSS and script carry a ?v= on app/index.html.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import crypto from 'node:crypto';

const root = new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8').replace(/\r\n/g, '\n');
const DIR = 'assets/zoom-map';
const win = {};
vm.runInNewContext(read(`${DIR}/states.js`), { window: win });
const us = win.ryagramZoomMapData.us;
const countyFiles = fs.readdirSync(path.join(root, DIR)).filter((f) => /^st-\d{2}\.js$/.test(f));
for (const f of countyFiles) vm.runInNewContext(read(`${DIR}/${f}`), { window: win });

// Record counts per STATEFP from a dBASE file (the shapefile's attribute table): header, field list, fixed-width records.
function dbfCountsByState(file) {
  const b = fs.readFileSync(file);
  const n = b.readUInt32LE(4), headLen = b.readUInt16LE(8), recLen = b.readUInt16LE(10);
  let off = 1, at = -1;
  for (let p = 32; b[p] !== 0x0d; p += 32) {
    const name = b.toString('latin1', p, p + 11).replace(/\0.*$/, '');
    if (name === 'STATEFP') at = off;
    off += b[p + 16];
  }
  const out = {};
  for (let i = 0; i < n; i++) {
    const r = headLen + i * recLen;
    if (b[r] === 0x2a) continue;                         // a deleted record
    const fp = b.toString('latin1', r + at, r + at + 2);
    out[fp] = (out[fp] || 0) + 1;
  }
  return out;
}

test('the states file: 49 areas (48 contiguous states and DC), no Alaska, Hawaii or Puerto Rico, every one with a shape and a value, under 150 KB', () => {
  assert.equal(us.states.length, 49);
  assert.deepEqual([...us.leftOut], ['02', '15', '72']);
  for (const s of us.states) {
    assert.ok(!us.leftOut.includes(s.id), s.id);
    assert.match(s.d, /^M[\d.,LMZ-]+Z$/, s.name);
    assert.ok(Array.isArray(s.pop) && s.pop.length === 5 && s.pop.every((x) => Number.isInteger(x) && x > 0), `${s.name}: five integer years`);
    assert.ok(s.bbox[0] >= 0 && s.bbox[1] >= 0 && s.bbox[2] <= us.width && s.bbox[3] <= us.height, s.name);
  }
  assert.ok(fs.statSync(path.join(root, DIR, 'states.js')).size < 150 * 1024);
  assert.equal(us.value.kind, 'estimated');
  assert.deepEqual([...us.value.years], [2020, 2021, 2022, 2023, 2024]);
  assert.match(us.value.note, /July 1, 2020 estimate/);
  assert.match(us.sources.values, /July 1 of each year 2020 to 2024/);
  assert.match(us.sources.values, /Census Bureau.*public domain/);
});

test('one county file per state, and each holds exactly the counties the index counts', () => {
  assert.deepEqual(countyFiles.map((f) => f.slice(3, 5)).sort(), [...us.states.map((s) => s.id)].sort());
  let total = 0;
  for (const s of us.states) {
    const c = win.ryagramZoomMapCounties[s.id];
    assert.equal(c.id, s.id);
    assert.equal(c.counties.length, s.counties, s.name);
    assert.equal(new Set(c.counties.map((x) => x.id)).size, c.counties.length, `${s.name}: duplicate county`);
    for (const x of c.counties) { assert.ok(x.id.startsWith(s.id) && x.d.startsWith('M'), x.id); assert.ok(Array.isArray(x.pop) && x.pop.length === 5 && x.pop.every(Number.isInteger), `${x.id}: not five integer years`); }
    total += c.counties.length;
  }
  assert.equal(total, 3109);
});

test('each state\'s county count equals the 2024 boundary file\'s (read from the cache on this machine)', (t) => {
  const dbf = 'C:/Users/Ryan/Ryagram-cache/geo/cb_2024_us_county_20m/cb_2024_us_county_20m.dbf';
  if (!fs.existsSync(dbf)) { t.skip('the boundary file is not on this machine'); return; }
  const want = dbfCountsByState(dbf);
  for (const s of us.states) assert.equal(win.ryagramZoomMapCounties[s.id].counties.length, want[s.id], s.name);
});

test('the page is gated by the per-account switch zoomMap and nothing links to it', () => {
  assert.match(read('assets/ryagram-config.js'), /^\s*zoomMap: 'account',/m);
  const lib = read('assets/app-library.js');
  assert.match(lib, /const zoomMapOn = \(\) => window\.ryagramSwitches\?\.featureOn\('zoomMap'\) === true && !!window\.ryagramZoomMap;/);
  assert.match(lib, /else if \(zoomMapOn\(\) && hash === '#\/labs\/map'\) \{ if \(window\.ryagramBetaFeedback\) window\.ryagramBetaFeedback\.init\(\{ h, data \}\); view = await window\.ryagramZoomMap\.view\(\{ h \}\); \}/);      // CC1 step E: the Beta feedback control is set up first
  assert.match(lib, /else if \(!zoomMapOn\(\) && hash === '#\/labs\/map'\) view = zoomMapOffView\(\);/);     // without the switch: one plain line, never the library
  assert.equal((lib.match(/#\/labs\/map/g) || []).length, 3);         // the comment, the route and the off route, never a link
  for (const f of fs.readdirSync(path.join(root, 'assets')).filter((x) => x.endsWith('.js') && !['app-library.js', 'app-zoom-map.js', 'ryagram-config.js'].includes(x))) {     // the config names it in a comment only
    assert.ok(!read(`assets/${f}`).includes('#/labs/map'), `${f} links to the zoom map`);
  }
  assert.ok(!read('app/index.html').includes('#/labs/map'));
  // featureOn itself: 'account' is off until the person's own list names zoomMap
  const w = {};
  vm.runInNewContext(read('assets/app-switches.js'), { window: w });
  const cfg = { zoomMap: 'account' };
  assert.equal(w.ryagramSwitches.featureOn('zoomMap', cfg), false);
  return w.ryagramSwitches.load({ mySwitches: async () => ['zoomMap'] }, cfg).then(() => assert.equal(w.ryagramSwitches.featureOn('zoomMap', cfg), true));
});

test('stamps: the data files load with the data\'s own version; the page loads the script before app-library.js and the CSS, each with a ?v=', () => {
  const page = read('assets/app-zoom-map.js');
  const v = page.match(/const VERSION = '([0-9a-z]+)'/)[1];
  assert.equal(us.version, v);
  assert.match(page, /\/assets\/zoom-map\/states\.js\?v=\$\{VERSION\}/);
  assert.match(page, /\/assets\/zoom-map\/st-\$\{fp\}\.js\?v=\$\{VERSION\}/);
  assert.match(read('tools/zoom-map/export_zoom_map.py'), new RegExp(`VERSION = '${v}'`));
  const html = read('app/index.html');
  const at = (s) => html.indexOf(s);
  assert.ok(at('/assets/app-zoom-map.js?v=') > 0 && at('/assets/app-zoom-map.js?v=') < at('/assets/app-library.js?v='));
  assert.ok(at('/assets/zoom-map.css?v=') > 0);
  assert.ok(!/style=/.test(page) && !/innerHTML/.test(page), 'no inline style, no innerHTML');
  assert.ok(!/['"]?\bstyle['"]?\s*:/.test(page), 'no style: in an h() or svg() props object');
  assert.ok(!/setAttribute(NS)?\(\s*(null\s*,\s*)?['"`]style['"`]/.test(page), 'no setAttribute(\'style\', ...)');
  assert.ok(!/\.style\s*[.=[]/.test(page) && !/cssText/.test(page), 'no element.style or cssText');
  // the inline-style checks catch each form (must-fail: each planted form trips one of them)
  for (const bad of ["h('p', { style: 'color: red' })", "h('p', { 'style': 'x' })", "el.setAttribute('style', 'x')", 'el.setAttribute("style", "x")', 'el.style.color = 1']) {
    const caught = /style=/.test(bad) || /['"]?\bstyle['"]?\s*:/.test(bad) || /setAttribute(NS)?\(\s*(null\s*,\s*)?['"`]style['"`]/.test(bad) || /\.style\s*[.=[]/.test(bad);
    assert.ok(caught, `the check misses ${bad}`);
  }
});

// The data manifest (tests/zoom-map-data.json, written by tools/zoom-map/hash_zoom_map.py and the exporter): VERSION plus the sha256 of the LF-normalised
// text of every data file. A data file changed under the same VERSION fails here, so a returning visitor never keeps an old cached file.
const manifest = JSON.parse(read('tests/zoom-map-data.json'));
const sha = (text) => crypto.createHash('sha256').update(text.replace(/\r\n/g, '\n')).digest('hex');
function manifestProblems(m, readData, names) {
  const bad = [];
  const v = read('assets/app-zoom-map.js').match(/const VERSION = '([0-9a-z]+)'/)[1];
  if (m.version !== v) bad.push(`the manifest says ${m.version}, the page loads ?v=${v}`);
  const want = Object.keys(m.files).sort(), have = [...names].sort();
  if (JSON.stringify(want) !== JSON.stringify(have)) bad.push(`files differ: manifest ${want.length}, folder ${have.length}`);
  for (const f of have) if (m.files[f] && m.files[f] !== sha(readData(f))) bad.push(`${f} changed under ?v=${m.version}: bump VERSION and rerun tools/zoom-map/hash_zoom_map.py`);
  return bad;
}
const dataNames = ['states.js', ...countyFiles];
const readData = (f) => read(`${DIR}/${f}`);

test('the data manifest: VERSION and the content hash of states.js and every st-NN.js match the files as they are now', () => {
  assert.equal(manifest.version, us.version);
  assert.equal(Object.keys(manifest.files).length, 50);
  assert.deepEqual(manifestProblems(manifest, readData, dataNames), []);
  assert.match(read('tools/zoom-map/export_zoom_map.py'), /hz\.write_manifest\(\)/, 'the exporter writes the manifest after every export');
});

test('the data manifest check fails on a changed file, a new or missing file and a version that disagrees (must-fail)', () => {
  const changed = (f) => (f === 'st-44.js' ? readData(f).replace(/\d/, (d) => String((Number(d) + 1) % 10)) : readData(f));
  assert.match(manifestProblems(manifest, changed, dataNames).join('|'), /st-44\.js changed under/);
  const crlfOnly = (f) => readData(f).replace(/\n/g, '\r\n');             // line endings alone are not a change
  assert.deepEqual(manifestProblems(manifest, crlfOnly, dataNames), []);
  assert.match(manifestProblems(manifest, readData, [...dataNames, 'st-99.js']).join('|'), /files differ/);
  assert.match(manifestProblems(manifest, readData, dataNames.filter((f) => f !== 'st-11.js')).join('|'), /files differ/);
  assert.match(manifestProblems({ ...manifest, version: 'old' }, readData, dataNames).join('|'), /manifest says old/);
});

test('zoom-map.css: its ?v= on app/index.html has a recorded hash in tests/asset-versions.json equal to the file as it is now', () => {
  const v = read('app/index.html').match(/\/assets\/zoom-map\.css\?v=([0-9a-z]+)/)[1];
  const rec = JSON.parse(read('tests/asset-versions.json'))['zoom-map.css'];
  assert.ok(rec && rec[v], `add "${v}": "${sha(read('assets/zoom-map.css'))}" under "zoom-map.css" in tests/asset-versions.json`);
  assert.equal(rec[v], sha(read('assets/zoom-map.css')), 'zoom-map.css changed: bump its ?v= and add the pair');
  assert.ok(!/:hover/.test(read('assets/zoom-map.css').replace(/\/\*[\s\S]*?\*\//g, '')),'the hover outline is a class set by a mouse pointer, never :hover (it sticks after a tap)');
});

test('the colour bands and the zoom box', () => {
  const w = {};
  vm.runInNewContext(read('assets/app-zoom-map.js'), { window: w, document: {} });
  const { breaks, band, fitBox } = w.ryagramZoomMap;
  const br = breaks([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  assert.deepEqual([...br], [3, 5, 7, 9]);
  assert.deepEqual([1, 3, 6, 10, null].map((x) => band(x, br)), [0, 1, 2, 4, -1]);
  assert.deepEqual([...breaks([5, 5, 5])], []);
  assert.deepEqual([...breaks([])], [], 'an empty input: no cut points');
  assert.deepEqual([...breaks([null, NaN, undefined])], [], 'no finite figure: no cut points');
  assert.equal(band(7, []), 0, 'no cut points: everything in the first band');
  const [x, y, bw, bh] = fitBox([100, 100, 200, 150], 960, 600, 0);
  assert.ok(Math.abs(bw / bh - 1.6) < 1e-6 && x <= 100 && y <= 100 && x + bw >= 200 && y + bh >= 150);
});

test('the five years match the Census CSV (POPESTIMATE2020 and 2024, not ESTIMATESBASE2020) for three counties and two states', (t) => {
  const csv = 'C:/Users/Ryan/Ryagram-cache/co-est2024-alldata.csv';
  if (!fs.existsSync(csv)) { t.skip('the estimates file is not on this machine'); return; }
  const lines = fs.readFileSync(csv, 'latin1').split(/\r?\n/);
  const head = lines[0].split(',');
  const col = (n) => head.indexOf(n);
  const rows = new Map(lines.slice(1).filter(Boolean).map((l) => l.split(',')).map((r) => [r[col('SUMLEV')] === '040' ? r[col('STATE')] : r[col('STATE')] + r[col('COUNTY')], r]));
  const county = (id) => win.ryagramZoomMapCounties[id.slice(0, 2)].counties.find((c) => c.id === id);
  for (const [id, place] of [['39049', county('39049')], ['48201', county('48201')], ['06037', county('06037')], ['39', us.states.find((s) => s.id === '39')], ['48', us.states.find((s) => s.id === '48')]]) {
    const r = rows.get(id);
    assert.deepEqual([...place.pop], [2020, 2021, 2022, 2023, 2024].map((y) => Number(r[col(`POPESTIMATE${y}`)])), id);
    assert.notEqual(place.pop[0], Number(r[col('ESTIMATESBASE2020')]), `${id}: 2020 is the July 1 estimate, not the estimates base`);
  }
  assert.deepEqual([county('39049').pop[0], county('39049').pop[4]], [1324505, 1356303]);     // Franklin County, Ohio, read from the CSV by hand
});

test('the colour bands are computed once over all five years of a level, and the change line has its sign', () => {
  const w = {};
  vm.runInNewContext(read('assets/app-zoom-map.js'), { window: w, document: {} });
  const { breaks, levelBreaks, change } = w.ryagramZoomMap;
  const all = us.states.flatMap((s) => s.pop);
  assert.equal(all.length, 49 * 5);
  assert.deepEqual([...levelBreaks(us.states)], [...breaks(all)]);
  assert.notDeepEqual([...levelBreaks(us.states)], [...breaks(us.states.map((s) => s.pop[4]))], 'pooled bands differ from one year\'s own');
  const tx = win.ryagramZoomMapCounties['48'].counties;
  assert.deepEqual([...levelBreaks(tx)], [...breaks(tx.flatMap((c) => c.pop))]);
  const page = read('assets/app-zoom-map.js');
  assert.match(page, /const usBreaks = levelBreaks\(us\.states\);/);
  assert.match(page, /state\.countyBreaks = levelBreaks\(data\.counties\);/);
  assert.equal((page.match(/levelBreaks\(/g) || []).length, 3, 'the map and its legend take their bands from levelBreaks only (states, counties, legend)');
  assert.equal((page.match(/[^A-Za-z]breaks\(/g) || []).length, 2, 'plain breaks() only in its definition and levelBreaks');
  assert.match(page, /const br = levelBreaks\(places\);/);   // the legend: the same bands as the map
  assert.match(page, /const values = allYears\(places\)/);
  assert.equal(change([100, 0, 0, 0, 110], 4), '+10 (+10.0%)');
  assert.equal(change([2000, 0, 0, 1900, 0], 3), '-100 (-5.0%)');
  assert.equal(change([5, 5, 5, 5, 5], 4), '0 (0.0%)');
  assert.equal(change([100000, 0, 99990, 0, 0], 2), '-10 (0.0%)');
  assert.equal(change(null, 4), null);
});

test('the legend reads as plain ranges in every mode: bands, one band per figure ("each"), one place, and one value', () => {
  const w = {};
  vm.runInNewContext(read('assets/app-zoom-map.js'), { window: w, document: {} });
  const { legendKeys, WORDS } = w.ryagramZoomMap;
  const P = (...pops) => pops.map((pop) => ({ pop }));
  const plain = /^(under [\d,]+|[\d,]+ to [\d,]+|[\d,]+|[\d,]+ and over)$/;
  // bands: Ohio's 88 counties over five years
  const oh = legendKeys(win.ryagramZoomMapCounties['39'].counties);
  assert.equal(oh.n, 5);
  assert.equal(oh.each, false);
  assert.match(oh.labels[0], /^under [\d,]+$/);
  assert.match(oh.labels[4], /^[\d,]+ and over$/);
  for (const l of oh.labels.slice(1, 4)) assert.match(l, /^[\d,]+ to [\d,]+$/);
  assert.ok(oh.labels.every((l) => !/to under|or more/.test(l)));
  // ranges meet without a gap: 'under 50,000', '50,000 to 99,999', '100,000 and over'
  const num = (s) => Number(s.replace(/,/g, ''));
  for (let i = 1; i < oh.labels.length - 1; i++) assert.equal(num(oh.labels[i].split(' to ')[0]), num(oh.labels[i - 1].split(' ').pop()) + (i === 1 ? 0 : 1));
  // each: three places, three distinct figures over the five years, so one band per figure, still as ranges
  const few = legendKeys(P([100, 100, 100, 100, 100], [50000, 50000, 50000, 50000, 50000], [100000, 100000, 100000, 100000, 100000]));
  assert.equal(few.each, true);
  assert.deepEqual([...few.labels], ['under 50,000', '50,000 to 99,999', '100,000 and over']);
  // Rhode Island: 5 counties, no bare numbers
  const ri = legendKeys(win.ryagramZoomMapCounties['44'].counties);
  assert.equal(ri.n, 5);
  for (const l of ri.labels) assert.match(l, plain);
  assert.ok(ri.labels.every((l) => /under|to|and over/.test(l)), `Rhode Island: ${ri.labels}`);
  // one place (DC): one colour and one line, never 'all' or five numbers
  const dc = legendKeys(win.ryagramZoomMapCounties['11'].counties);
  assert.equal(dc.single, true);
  assert.equal(dc.n, 1);
  assert.deepEqual([...dc.labels], ['One county equivalent: see its numbers below.']);
  assert.equal(WORDS.onePlace, 'One county equivalent: see its numbers below.');
  // one value for every place: one band that says the figure
  assert.deepEqual([...legendKeys(P([7, 7, 7, 7, 7], [7, 7, 7, 7, 7])).labels], ['7 (every place, every year)']);
  assert.deepEqual([...legendKeys([]).labels], ['no figures']);
  // the words of 5, 6 and 7
  assert.equal(WORDS.smallStates, 'Small states and counties: pick them from the lists.');
  assert.equal(WORDS.connecticut, 'Connecticut\'s nine planning regions (the Census Bureau\'s county equivalents since 2022).');
  const page = read('assets/app-zoom-map.js');
  assert.match(page, /if \(s\.id === '09'\) out\.push\(h\('p', \{ class: 'meta', id: 'zm-ct' \}, WORDS\.connecticut\)\);/);
  assert.match(page, /the \$\{fmt\(YEARS\.length \* places\.length\)\} figures/, 'the figure count goes through fmt()');
  assert.equal(win.ryagramZoomMapCounties['09'].counties.length, 9);
});

const focusLog = [];      // every element the page moved focus to (the compare tests read it)
// A small stand-in DOM, enough for assets/app-library.js's mount() and route() on #/labs/map.
function fakeDom() {
  const made = [], appendedToHead = [];
  const el = (tag) => {
    const e = { tagName: String(tag).toUpperCase(), children: [], attrs: {}, className: '', textContent: '', parentElement: null, listeners: {},
      classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
      setAttribute(k, v) { this.attrs[k] = String(v); if (k === 'id') this.id = String(v); }, getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
      addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }, removeEventListener() {}, focus() { focusLog.push(this); }, before() {}, remove() {},
      fire(type, ev = {}) { for (const fn of this.listeners[type] || []) fn({ target: this, ...ev }); },
      get firstChild() { return this.children[0] || null; },
      append(...kids) { for (const k of kids) { const c = typeof k === 'string' ? { text: k } : k; if (c && typeof c === 'object') c.parentElement = this; this.children.push(c); } },
      replaceChildren(...kids) { this.children = []; this.append(...kids); },
      get childElementCount() { return this.children.filter((c) => c.tagName).length; },
      get innerText() { return this.children.map((c) => c.text ?? c.innerText ?? '').join(''); },
      querySelectorAll(sel) {
        const out = [], walk = (n) => { for (const c of n.children || []) { if (c.tagName && match(c, sel)) out.push(c); walk(c); } };
        walk(this); return out;
      },
      querySelector(sel) { return this.querySelectorAll(sel)[0] || null; } };
    made.push(e);
    return e;
  };
  const match = (e, sel) => sel.split(',').map((s) => s.trim()).some((s) => {
    const m = s.match(/^([a-z0-9]+)?(?:\.([\w-]+))?(?:\[(\w+)="([^"]*)"\])?$/i);
    return !!m && (!m[1] || e.tagName === m[1].toUpperCase()) && (!m[2] || e.className.split(' ').includes(m[2])) && (!m[3] || e.attrs[m[3]] === m[4]);
  });
  const document = { title: '', hidden: false, body: el('body'), head: { append: (s) => appendedToHead.push(s) },
    createElement: el, createElementNS: (ns, t) => el(t), getElementById: () => null, querySelector: () => null, querySelectorAll: () => [],
    addEventListener() {}, removeEventListener() {} };
  return { document, made, appendedToHead, el };
}

async function routeLabsMap(on, payload = null, src = null) {      // src: a planted copy of the map module, for a must-fail
  const { document, made, appendedToHead, el } = fakeDom();
  const window = { addEventListener() {}, removeEventListener() {}, ryagramConfig: {},
    ryagramSwitches: { load: async () => {}, featureOn: (n) => n === 'zoomMap' && on } };
  if (payload) { window.ryagramZoomMapData = { us: payload.us }; window.ryagramZoomMapCounties = payload.counties; }     // already "loaded": the view goes past the script request
  const location = { hash: '#/labs/map', search: '', replace() {} };
  const ctx = { window, document, location, console, setTimeout, clearTimeout, setInterval, clearInterval, MutationObserver: class { observe() {} disconnect() {} }, URLSearchParams };
  vm.runInNewContext(src ?? read('assets/app-zoom-map.js'), ctx);           // the real map module: its view() asks for the data file through document.head
  vm.runInNewContext(read('assets/app-library.js'), ctx);
  const root = el('main');
  const data = { isAppAdmin: async () => false, serviceStatus: async () => null };
  window.ryagramLibrary.mount(root, data);
  const ready = () => (payload ? made.some((e) => e.attrs.id === 'zm-caption' && e.textContent) : on ? appendedToHead.length : root.querySelector('h1'));
  for (let i = 0; i < 50 && !ready(); i++) await new Promise((r) => setTimeout(r, 10));
  return { root, made, appendedToHead, window };
}

test('the router with a stub featureOn: switch off gives one plain line and loads no map data; switch on asks for the states file', async () => {
  const off = await routeLabsMap(false);
  assert.equal(off.root.querySelector('h1').innerText, 'Not switched on');
  const line = off.root.querySelectorAll('p').filter((p) => p.attrs.id === 'zoom-map-off');
  assert.equal(line.length, 1);
  assert.equal(line[0].innerText, 'This page is not switched on for this account.');
  assert.equal(off.root.querySelectorAll('a').filter((a) => a.attrs.id === 'zoom-map-off-home').length, 1);
  assert.equal(off.appendedToHead.length, 0, 'no script tag was added');
  assert.equal(off.made.filter((e) => e.tagName === 'SCRIPT' || e.tagName === 'SVG').length, 0, 'no data script and no map were made');
  // must-fail: the same harness with the switch on does ask for the data (so "nothing asked for" above is not a harness that never asks)
  const on = await routeLabsMap(true);
  assert.equal(on.appendedToHead.length, 1);
  assert.match(on.appendedToHead[0].src, /^\/assets\/zoom-map\/states\.js\?v=20261127zm\d+$/);
});

// A tiny invented payload shaped like states.js and st-NN.js (invented names and figures, not Census data). '09' is Connecticut's code, so its
// areas are planning regions. Bands over all five years of the three states: cut points 400, 500 and 1,000, so Alpha State is band 2 in 2024
// (500) and band 0 in 2020 (100); Beta State is band 2 in every year.
const sq = 'M0,0L10,0L10,10L0,10Z';
const TINY = {
  us: { version: 'test', width: 100, height: 60, projection: 'invented', value: { name: 'Population', kind: 'estimated', years: [2020, 2021, 2022, 2023, 2024] },
    sources: { boundaries: 'invented shapes', values: 'invented figures', calculated: 'Invented.' }, leftOut: [],
    states: [{ id: '01', name: 'Alpha State', d: sq, bbox: [0, 0, 10, 10], counties: 2, pop: [100, 200, 300, 400, 500] },
      { id: '02', name: 'Beta State', d: 'M20,0L30,0L30,10Z', bbox: [20, 0, 30, 10], counties: 1, pop: [500, 500, 500, 500, 500] },
      { id: '09', name: 'Delta State', d: 'M40,0L50,0L50,10Z', bbox: [40, 0, 50, 10], counties: 2, pop: [1000, 1000, 1000, 1000, 1000] }] },
  counties: {
    '01': { id: '01', counties: [{ id: '01001', name: 'North Alpha County', d: sq, pop: [10, 20, 30, 40, 50] }, { id: '01003', name: 'South Alpha County', d: sq, pop: [60, 70, 80, 90, 100] }] },
    '09': { id: '09', counties: [{ id: '09110', name: 'Upper Delta Planning Region', d: sq, pop: [10, 20, 30, 40, 50] }, { id: '09120', name: 'Lower Delta Planning Region', d: sq, pop: [60, 70, 80, 90, 100] }] }
  }
};
const textOf = (e) => (e == null ? '' : e.text != null ? e.text : e.children && e.children.length ? e.children.map(textOf).join('') : e.textContent || '');
const find = (root, id) => { let hit = null; const walk = (n) => { for (const c of n.children || []) { if (c.attrs && c.attrs.id === id) hit = c; walk(c); } }; walk(root); return hit; };
const paths = (root, cls) => { const out = []; const walk = (n) => { for (const c of n.children || []) { if (c.tagName === 'PATH' && c.attrs.class === cls) out.push(c); walk(c); } }; walk(root); return out; };
const tick = async (until) => { for (let i = 0; i < 50 && !until(); i++) await new Promise((r) => setTimeout(r, 5)); };

test('the Year list recolours the whole map and updates the caption, the map label and the live panel (vm harness, invented payload)', async () => {
  const { root, appendedToHead } = await routeLabsMap(true, TINY);
  const w = {};
  vm.runInNewContext(read('assets/app-zoom-map.js'), { window: w, document: {} });
  const { FILL } = w.ryagramZoomMap;
  assert.equal(appendedToHead.length, 0, 'the payload was there already: no script asked for');
  const fill = (id) => paths(root, 'zm-state').find((p) => p.attrs['data-id'] === id).attrs.fill;
  const caption = () => textOf(find(root, 'zm-caption'));
  assert.equal(caption(), 'The contiguous states: population on July 1, 2024 (estimated)');
  assert.deepEqual([fill('01'), fill('02'), fill('09')], [FILL[2], FILL[2], FILL[3]]);
  assert.equal(textOf(find(root, 'zm-us-year')), 'The whole map shows July 1, 2024 (estimated).');
  assert.equal(find(root, 'zm-detail').attrs['aria-live'], 'polite', 'the year line sits in the live panel');
  assert.equal(find(root, 'zm-caption').attrs['aria-live'], undefined, 'one live region is enough: the caption is not a second one');
  find(root, 'zm-year').fire('change', { target: { value: '2020' } });
  assert.equal(caption(), 'The contiguous states: population on July 1, 2020 (estimated)');
  assert.equal(fill('01'), FILL[0], 'Alpha State recoloured: 100 people in 2020');
  assert.equal(fill('02'), FILL[2], 'Beta State kept its colour: the same 500 in every year');
  assert.equal(textOf(find(root, 'zm-us-year')), 'The whole map shows July 1, 2020 (estimated).', 'the live panel says the new year');
  assert.match(find(root, 'zm-svg').attrs['aria-label'], /, 2020: states shaded/);
  assert.equal(textOf(paths(root, 'zm-state').find((p) => p.attrs['data-id'] === '01').children[0]), 'Alpha State, 2020: 100 people (estimated)');
  find(root, 'zm-year').fire('change', { target: { value: '2024' } });
  assert.deepEqual([fill('01'), caption()], [FILL[2], 'The contiguous states: population on July 1, 2024 (estimated)'], 'back to 2024');
});

test('counties shown: the legend says colours compare inside this state only; Connecticut (09) says planning regions in the panel, legend and caption', async () => {
  const { root } = await routeLabsMap(true, TINY);
  assert.equal(find(root, 'zm-compare'), null, 'the whole map has no inside-this-state line');
  paths(root, 'zm-state').find((p) => p.attrs['data-id'] === '01').fire('click');
  await tick(() => paths(root, 'zm-county').length === 2);
  assert.equal(textOf(find(root, 'zm-compare')), 'Colours compare counties inside this state only, not with other states.');
  assert.equal(textOf(find(root, 'zm-caption')), 'Alpha State, counties: population on July 1, 2024 (estimated)');
  assert.match(textOf(find(root, 'zm-area-count')), /^Counties and county equivalents: 2/);
  find(root, 'zm-back').fire('click');
  assert.equal(find(root, 'zm-compare'), null, 'Back: the line goes with the counties');
  paths(root, 'zm-state').find((p) => p.attrs['data-id'] === '09').fire('click');
  await tick(() => paths(root, 'zm-county').length === 2);
  assert.equal(textOf(find(root, 'zm-compare')), 'Colours compare planning regions inside this state only, not with other states.');
  assert.equal(textOf(find(root, 'zm-caption')), 'Delta State, planning regions: population on July 1, 2024 (estimated)');
  assert.match(textOf(find(root, 'zm-area-count')), /^Planning regions: 2/);
  const bands = textOf(find(root, 'zm-bands'));
  assert.match(bands, /the planning regions of Delta State only/);
  assert.match(bands, /every planning region, every year/);
  assert.match(find(root, 'zm-svg').attrs['aria-label'], /2 planning regions shaded/);
  assert.ok(!/count(y|ies)/i.test(`${bands} ${textOf(find(root, 'zm-caption'))} ${textOf(find(root, 'zm-area-count'))}`), 'no "county" left in the legend bands, caption or count');
  find(root, 'zm-year').fire('change', { target: { value: '2021' } });
  assert.equal(textOf(find(root, 'zm-compare')), 'Colours compare planning regions inside this state only, not with other states.', 'a year change keeps the line');
});

test('the hover ring: a mouse draws a halo and a core over the shape; a touch draws nothing; leaving clears it', async () => {
  const { root } = await routeLabsMap(true, TINY);
  const alpha = paths(root, 'zm-state').find((p) => p.attrs['data-id'] === '01');
  const ring = () => find(root, 'zm-ring').children;
  alpha.fire('pointerenter', { pointerType: 'touch' });
  assert.equal(ring().length, 0);
  alpha.fire('pointerenter', { pointerType: 'mouse' });
  assert.deepEqual(ring().map((p) => p.attrs.class), ['zm-ring-halo', 'zm-ring-core']);
  assert.ok(ring().every((p) => p.attrs.d === alpha.attrs.d));
  alpha.fire('pointerleave');
  assert.equal(ring().length, 0);
  alpha.fire('pointerenter', { pointerType: 'mouse' });
  alpha.fire('click');
  assert.equal(ring().length, 0, 'a zoom clears the ring');
});

// WCAG relative luminance and contrast ratio of two #rrggbb colours.
const lum = (hex) => { const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; };
const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

test('the hover ring has at least 3 to 1 against every band colour and the no-figure grey (computed)', () => {
  const w = {};
  vm.runInNewContext(read('assets/app-zoom-map.js'), { window: w, document: {} });
  const { FILL, NO_DATA } = w.ryagramZoomMap;
  const css = read('assets/zoom-map.css').replace(/\/\*[\s\S]*?\*\//g, '');
  const stroke = (cls) => css.match(new RegExp(`path\\.${cls} \\{[^}]*stroke: (#[0-9a-f]{6});`))[1];
  const core = stroke('zm-ring-core'), halo = stroke('zm-ring-halo');
  const ringBest = (bg) => Math.max(contrast(core, bg), contrast(halo, bg));
  for (const bg of [...FILL, NO_DATA]) assert.ok(ringBest(bg) >= 3, `the ring against ${bg}: ${ringBest(bg).toFixed(2)} to 1`);
  assert.ok(contrast(core, halo) >= 3, 'the two strokes stand apart from each other');
  assert.ok(!/zm-hover[^{]*\{[^}]*stroke/.test(css), 'no other hover stroke is drawn');
  assert.ok(/\.zm-ring \{[^}]*pointer-events: none/.test(css), 'the ring takes no pointer (the shape under it keeps its hover and click)');
  // must-fail: the old orange ring fails the same computation against the palest band (about 1.15 to 1)
  assert.ok(contrast('#ffd166', FILL[0]) < 1.2);
  // and no ONE colour passes against all five blues, which is why the ring has two strokes
  assert.ok(!['#000000', '#ffffff', '#ffd166', '#14141a'].some((c) => FILL.every((bg) => contrast(c, bg) >= 3)));
});

test('what the prototype does not do: raw head counts, not per-person rates, and no density', () => {
  const w = {};
  vm.runInNewContext(read('assets/app-zoom-map.js'), { window: w, document: {} });
  assert.ok(w.ryagramZoomMap.WORDS.notDone.includes('Raw head counts, not per-person rates, and no density.'));
});

// zm6: an invented one-county-equivalent place ('11', like DC) and one Alpha county with no figure (so the grey line has a reason to show).
const TINY_DC = {
  us: { ...TINY.us, states: [...TINY.us.states, { id: '11', name: 'Gamma District', d: 'M60,0L70,0L70,10Z', bbox: [60, 0, 70, 10], counties: 1, pop: [700, 710, 720, 730, 740] }] },
  counties: { ...TINY.counties,
    '01': { id: '01', counties: [...TINY.counties['01'].counties, { id: '01005', name: 'East Alpha County', d: sq, pop: [null, null, null, null, null] }] },
    '11': { id: '11', counties: [{ id: '11001', name: 'Gamma District', d: 'M60,0L70,0L70,10Z', pop: [700, 710, 720, 730, 740] }] } }
};
const PICK_HINT = /Click a (county|planning region), or pick it from the list/;
// Everything wrong with a one-county-equivalent view (an empty list = right). Opens Gamma District on a fresh page from module source src.
async function oneEquivalentProblems(src = null) {
  const { root } = await routeLabsMap(true, TINY_DC, src);
  paths(root, 'zm-state').find((p) => p.attrs['data-id'] === '11').fire('click');
  await tick(() => paths(root, 'zm-county').length === 1);
  const bad = [];
  const caption = textOf(find(root, 'zm-caption'));
  if (caption !== 'Gamma District (one county equivalent): population on July 1, 2024 (estimated)') bad.push(`caption: ${caption}`);
  if (/counties/i.test(caption) || /counties/i.test(find(root, 'zm-svg').attrs['aria-label'])) bad.push('says counties');
  if (find(root, 'zm-compare')) bad.push('the compare-inside-this-state line');
  const detail = textOf(find(root, 'zm-detail'));
  if (PICK_HINT.test(detail)) bad.push('the pick hint');
  const options = (find(root, 'zm-county') || { children: [] }).children.map(textOf);
  if (options.some((t) => /^All of/.test(t))) bad.push(`the list: ${options.join(' | ')}`);
  if (find(root, 'zm-grey')) bad.push('the grey line with no grey shape');
  if (!find(root, 'zm-county-facts')) bad.push('its numbers are not shown');
  return bad;
}

test('one county equivalent (DC-like): no "counties", no compare line, no pick hint, no "All of", grey only when a shape is grey; its numbers shown (must-fail)', async () => {
  assert.deepEqual(await oneEquivalentProblems(), []);
  // the grey line does show when a shape has no figure (Alpha's East Alpha County), and the county code is an attribute, never words
  const { root } = await routeLabsMap(true, TINY_DC);
  assert.equal(find(root, 'zm-grey'), null, 'the whole map: every state has a figure, so no grey line');
  paths(root, 'zm-state').find((p) => p.attrs['data-id'] === '01').fire('click');
  await tick(() => paths(root, 'zm-county').length === 3);
  assert.equal(textOf(find(root, 'zm-grey')), 'Grey: no published figure.');
  assert.match(textOf(find(root, 'zm-caption')), /^Alpha State, counties:/, 'a state of many counties keeps its words');
  assert.ok(find(root, 'zm-compare'), 'and its compare line');
  assert.deepEqual(find(root, 'zm-county').children.map(textOf)[0], 'All of Alpha State');
  find(root, 'zm-county').fire('change', { target: { value: '01001' } });
  assert.equal(find(root, 'zm-county-facts').attrs['data-fips'], '01001');
  assert.ok(!/FIPS|01001/.test(textOf(find(root, 'zm-detail'))), 'no county code in the visible words');
  // must-fail: each old behaviour, planted back into the module, is caught
  const real = read('assets/app-zoom-map.js');
  const plant = (from, to) => { assert.equal(real.split(from).length, 2, `the plant site is there once: ${from}`); return real.replace(from, to); };
  const mutants = {
    caption: plant('one ? WORDS.oneEquivalent(s.name) : ', ''),
    compare: plant('one ? null : WORDS.compareInside(w.many)', 'WORDS.compareInside(w.many)'),
    allOf: plant("one ? null : h('option', { value: '' }", "h('option', { value: '' }"),
    grey: plant('places.some((x) => at(x) == null) ? ', 'true ? '),
    hint: plant('if (one) pickCounty(', 'if (false) pickCounty(').replace('else if (state.counties && state.counties.counties.length > 1)', 'else')
  };
  for (const [name, src] of Object.entries(mutants)) assert.notDeepEqual(await oneEquivalentProblems(src), [], `must-fail ${name}: the planted fault is caught`);
  // must-fail: the old visible code line is seen by the no-code check
  const fips = await routeLabsMap(true, TINY_DC, plant("id: 'zm-county-facts', 'data-fips': c.id },", "id: 'zm-county-facts' }, h('li', {}, `County code (FIPS) ${c.id}`),"));
  paths(fips.root, 'zm-state').find((p) => p.attrs['data-id'] === '01').fire('click');
  await tick(() => paths(fips.root, 'zm-county').length === 3);
  find(fips.root, 'zm-county').fire('change', { target: { value: '01001' } });
  assert.ok(/FIPS|01001/.test(textOf(find(fips.root, 'zm-detail'))), 'must-fail fips: the planted code line is seen');
});

test('while a state\'s counties load: the loading line only, no pick hint; the hint comes with the counties (must-fail)', async () => {
  const pending = { us: TINY.us, counties: {} };                 // no county file yet: the view asks for one and waits
  const hintWhileLoading = async (src = null) => {
    const { root, appendedToHead, window } = await routeLabsMap(true, pending, src);
    paths(root, 'zm-state').find((p) => p.attrs['data-id'] === '01').fire('click');
    await tick(() => appendedToHead.length === 1);
    const loading = { status: find(root, 'zm-status').textContent,      // textContent: the fake DOM keeps the first child under a set textContent
      hint: PICK_HINT.test(textOf(find(root, 'zm-detail'))) };
    window.ryagramZoomMapCounties = { '01': TINY.counties['01'] };
    appendedToHead[0].onload();
    await tick(() => paths(root, 'zm-county').length === 2);
    return { ...loading, after: PICK_HINT.test(textOf(find(root, 'zm-detail'))) };
  };
  assert.deepEqual(await hintWhileLoading(), { status: 'Loading the counties...', hint: false, after: true });
  // must-fail: the old rule (a hint whenever no county is picked) shows it mid-load, and this check sees it
  const real = read('assets/app-zoom-map.js');
  const from = 'else if (state.counties && state.counties.counties.length > 1)';
  assert.equal(real.split(from).length, 2);
  assert.equal((await hintWhileLoading(real.replace(from, 'else'))).hint, true, 'must-fail: the planted mid-load hint is caught');
});

// CC1 step E (GEO 11-30): the Beta tag beside the title, the "What Beta means" line, and the shared feedback control under the map (off unless betaFeedback)
test('BETA: the tag and the line come from the shared control\'s words; the feedback subject is built from what is on screen, never typed', () => {
  const src = read('assets/app-zoom-map.js');
  assert.match(src, /h\('span', \{ class: 'bfb-tag zm-beta', id: 'zm-beta' \}, BETA\(\)\.tag\)/);
  assert.match(src, /h\('p', \{ class: 'form-note', id: 'zm-beta-means' \}, BETA\(\)\.means\)/);
  assert.match(src, /window\.ryagramBetaFeedback\.WORDS/, 'one place for the Beta words');
  const w = { ryagramSwitches: { featureOn: () => false } };
  vm.runInNewContext(src, { window: w, document: {}, console });
  const f = w.ryagramZoomMap.feedbackSubject;
  assert.deepEqual(JSON.parse(JSON.stringify(f('39', '39113', 2024))), { part: 'zoom_map', subject_kind: 'map_view', subject_id: '39-39113-2024' });
  for (const [fp, c, y] of [[null, null, 2024], ['39', null, 2024], ['39', '3911', 2024], ['ohio', '39113', 2024], ['39', '39113', 'x']]) {
    assert.deepEqual(JSON.parse(JSON.stringify(f(fp, c, y))), { part: 'zoom_map', subject_kind: 'none', subject_id: null }, JSON.stringify([fp, c, y]));
  }
  // the box is rebuilt only when the subject changes, and stays empty while mount() returns null (the switch off)
  assert.match(src, /if \(key === feedbackKey\) return;/);
  assert.match(src, /WORDS\.usHint\)\); drawFeedback\(\); return; \}/, 'the whole map draws the control too (the early return once skipped it)');
  assert.match(src, /feedbackBox\.replaceChildren\(\.\.\.\(el \? \[el\] : \[\]\)\);/);
});

// GEO 12-04: compare a picked county with its state and the nation (the total of the shipped states). No new data, no network: every figure is one the
// page already has. The states file holds the 48 contiguous states and DC only, so the total is named by what it covers, never "United States".
const cmpWords = () => { const w = {}; vm.runInNewContext(read('assets/app-zoom-map.js'), { window: w, document: {} }); return w.ryagramZoomMap.WORDS; };
const cmpRows = (root) => { const t = find(root, 'zm-cmp-table'); return t ? t.children[1].children.map((tr) => tr.children.map(textOf)) : null; };
const cmpHead = (root) => find(root, 'zm-cmp-table').children[0].children[0].children.map(textOf);
const clickState = (root, id) => paths(root, 'zm-state').find((p) => p.attrs['data-id'] === id).fire('click');
// Open Alpha State, pick a county, press Compare; returns the page (src: a planted module for a must-fail).
async function openCompare(payload = TINY, fp = '01', county = '01001', src = null) {
  const page = await routeLabsMap(true, payload, src);
  clickState(page.root, fp);
  await tick(() => paths(page.root, 'zm-county').length === payload.counties[fp].counties.length);
  if (payload.counties[fp].counties.length > 1) find(page.root, 'zm-county').fire('change', { target: { value: county } });
  find(page.root, 'zm-cmp-open').fire('click');
  return page;
}

test('compare: the button shows only with a county picked, and is a real button', async () => {
  const W = cmpWords();
  const { root } = await routeLabsMap(true, TINY);
  assert.equal(find(root, 'zm-cmp-open'), null, 'whole map: no compare button');
  clickState(root, '01');
  await tick(() => paths(root, 'zm-county').length === 2);
  assert.equal(find(root, 'zm-cmp-open'), null, 'a state with no county picked: no compare button');
  find(root, 'zm-county').fire('change', { target: { value: '01001' } });
  const b = find(root, 'zm-cmp-open');
  assert.ok(b);
  assert.deepEqual([b.tagName, b.attrs.type, textOf(b)], ['BUTTON', 'button', 'Compare with the state and the nation']);
  assert.equal(W.cmpOpen, 'Compare with the state and the nation');
  assert.equal(find(root, 'zm-cmp-table'), null, 'not comparing until it is pressed');
});

test('compare: county, state and the total of the shipped states for 2020 to 2024, the share of the state, the change, and the plain lines (invented payload)', async () => {
  const { root } = await openCompare();
  // North Alpha County 10..50, Alpha State 100..500, the total of the three invented states 1,600 / 1,700 / 1,800 / 1,900 / 2,000
  assert.deepEqual(cmpHead(root), ['Year (July 1)', 'North Alpha County', 'Alpha State', 'The 3 contiguous states', 'Share of the state']);
  assert.deepEqual(cmpRows(root), [
    ['2020', '10', '100', '1,600', '10.0%'], ['2021', '20', '200', '1,700', '10.0%'], ['2022', '30', '300', '1,800', '10.0%'],
    ['2023', '40', '400', '1,900', '10.0%'], ['2024', '50', '500', '2,000', '10.0%'],
    ['Change, 2020 to 2024', '+40 (+400.0%)', '+400 (+400.0%)', '+400 (+25.0%)', '']]);
  assert.equal(textOf(find(root, 'zm-cmp-head')), 'Compare: North Alpha County, Alpha State');
  assert.equal(textOf(find(root, 'zm-cmp-source')), 'All figures are Census Bureau estimates for July 1. The share is calculated from them.');
  assert.equal(textOf(find(root, 'zm-cmp-notinmap')), 'Alaska, Hawaii and Puerto Rico are not in this map, so they are not in this total.');
  assert.equal(find(root, 'zm-status').textContent, 'Comparing North Alpha County, Alpha State with the state and the nation.', 'the live status line announces it');
  assert.equal(find(root, 'zm-cmp-stop').tagName, 'BUTTON');
  assert.equal(focusLog.at(-1), find(root, 'zm-cmp-head'), 'focus moves to the compare heading');
  assert.equal(find(root, 'zm-cmp-head').attrs.tabindex, '-1');
  assert.equal(find(root, 'zm-cmp-wrap').attrs.tabindex, '0', 'the scrolling box takes the keyboard');
  assert.ok(find(root, 'zm-county-facts'), 'the county\'s own numbers stay above the table');
  // another year: the change runs from 2020 to that year; 2020 itself has no change row, one plain line instead
  find(root, 'zm-year').fire('change', { target: { value: '2022' } });
  assert.deepEqual(cmpRows(root).at(-1), ['Change, 2020 to 2022', '+20 (+200.0%)', '+200 (+200.0%)', '+200 (+12.5%)', '']);
  find(root, 'zm-year').fire('change', { target: { value: '2020' } });
  assert.equal(cmpRows(root).length, 5);
  assert.equal(textOf(find(root, 'zm-cmp-later')), 'Pick a later year to see the change since 2020.');
  // another county of the same state: the comparison follows it (South Alpha 60..100: its share falls from 60.0% to 20.0%)
  find(root, 'zm-year').fire('change', { target: { value: '2024' } });
  find(root, 'zm-county').fire('change', { target: { value: '01003' } });
  assert.deepEqual(cmpRows(root).map((r) => r[4]), ['60.0%', '35.0%', '26.7%', '22.5%', '20.0%', '']);
  assert.deepEqual(cmpRows(root).at(-1).slice(1, 4), ['+40 (+66.7%)', '+400 (+400.0%)', '+400 (+25.0%)']);
});

test('compare: Stop comparing, Back, another state and All of the state each leave compare mode cleanly', async () => {
  const { root } = await openCompare();
  find(root, 'zm-cmp-stop').fire('click');
  assert.equal(find(root, 'zm-cmp-table'), null, 'Stop comparing: the table goes');
  assert.ok(find(root, 'zm-cmp-open'), 'and the Compare button is back');
  assert.equal(focusLog.at(-1), find(root, 'zm-cmp-open'), 'focus goes back to the Compare button');
  assert.equal(find(root, 'zm-status').textContent, '');
  find(root, 'zm-county').fire('change', { target: { value: '01003' } });
  assert.equal(find(root, 'zm-cmp-table'), null, 'a new pick after Stop is not a comparison');
  // Back to all states, then the same county again: not comparing
  find(root, 'zm-cmp-open').fire('click');
  assert.ok(find(root, 'zm-cmp-table'));
  find(root, 'zm-back').fire('click');
  assert.equal(find(root, 'zm-cmp-table'), null, 'Back: no table on the whole map');
  assert.equal(find(root, 'zm-status').textContent, '');
  clickState(root, '01');
  await tick(() => paths(root, 'zm-county').length === 2);
  find(root, 'zm-county').fire('change', { target: { value: '01001' } });
  assert.equal(find(root, 'zm-cmp-table'), null, 'after Back, a pick is not a comparison');
  // All of the state
  find(root, 'zm-cmp-open').fire('click');
  find(root, 'zm-county').fire('change', { target: { value: '' } });
  find(root, 'zm-county').fire('change', { target: { value: '01001' } });
  assert.equal(find(root, 'zm-cmp-table'), null, 'All of the state ends the comparison');
  // another state from the list
  find(root, 'zm-cmp-open').fire('click');
  find(root, 'zm-state').fire('change', { target: { value: '09' } });
  await tick(() => paths(root, 'zm-county').length === 2 && find(root, 'zm-county').children.some((o) => o.value === '09110'));
  find(root, 'zm-county').fire('change', { target: { value: '09110' } });
  assert.equal(find(root, 'zm-cmp-table'), null, 'another state ends the comparison');
  // Connecticut naming: a planning region with its state
  find(root, 'zm-cmp-open').fire('click');
  assert.equal(textOf(find(root, 'zm-cmp-head')), 'Compare: Upper Delta Planning Region, Delta State');
  assert.deepEqual(cmpRows(root)[0], ['2020', '10', '1,000', '1,600', '1.0%']);
});

test('compare: a place of one county equivalent (DC-like) has no share column and says why in one line', async () => {
  const { root } = await openCompare(TINY_DC, '11');
  assert.deepEqual(cmpHead(root), ['Year (July 1)', 'Gamma District', 'Gamma District', 'The 3 contiguous states and DC']);
  assert.deepEqual(cmpRows(root)[4], ['2024', '740', '740', '2,740']);
  assert.equal(textOf(find(root, 'zm-cmp-one')), 'Gamma District is one county equivalent, so its share of the whole is always 100%. No share column.');
  find(root, 'zm-cmp-stop').fire('click');
  assert.equal(find(root, 'zm-cmp-table'), null);
});

test('compare on the real data: Franklin County, Ohio, Ohio and the 48 contiguous states and DC, figures exactly as in the data files', async () => {
  // The case that applies: the states file has no United States total, only the 48 contiguous states and DC (Alaska, Hawaii, Puerto Rico left out).
  assert.deepEqual([...us.leftOut], ['02', '15', '72']);
  assert.ok(!('total' in us) && !('nation' in us) && !us.states.some((s) => /United States/.test(s.name)), 'no US total in the shipped data');
  assert.equal(us.states.filter((s) => s.id !== '11').length, 48);
  const real = { us, counties: { '39': win.ryagramZoomMapCounties['39'] } };
  const { root } = await openCompare(real, '39', '39049');
  const c = win.ryagramZoomMapCounties['39'].counties.find((x) => x.id === '39049');
  const s = us.states.find((x) => x.id === '39');
  const total = [0, 1, 2, 3, 4].map((i) => us.states.reduce((a, x) => a + x.pop[i], 0));
  const f = (n) => n.toLocaleString('en-US');
  assert.deepEqual(cmpHead(root), ['Year (July 1)', c.name, 'Ohio', 'The 48 contiguous states and DC', 'Share of the state']);
  assert.ok(!cmpHead(root).some((t) => /United States/.test(t)), 'the sum is never called the United States');
  assert.deepEqual(cmpRows(root).slice(0, 5), [2020, 2021, 2022, 2023, 2024].map((y, i) => [String(y), f(c.pop[i]), f(s.pop[i]), f(total[i]), `${(100 * c.pop[i] / s.pop[i]).toFixed(1)}%`]));
  assert.deepEqual([c.pop[0], c.pop[4]], [1324505, 1356303]);
  const W = cmpWords();
  const ch = (p) => { const w = {}; vm.runInNewContext(read('assets/app-zoom-map.js'), { window: w, document: {} }); return w.ryagramZoomMap.change(p, 4); };
  assert.deepEqual(cmpRows(root)[5], [W.cmpChange(2020, 2024), ch(c.pop), ch(s.pop), ch(total), '']);
  assert.equal(cmpRows(root)[5][1], '+31,798 (+2.4%)', 'Franklin County, 2020 to 2024, worked by hand from the two figures above');
});

test('compare: the words are in WORDS marked DRAFT, the table scrolls in its own box, and nothing new is fetched', () => {
  const src = read('assets/app-zoom-map.js');
  assert.match(src, /DRAFT FOR RYAN'S YES: every word from here to the end of WORDS/);
  const W = cmpWords();
  for (const k of ['cmpOpen', 'cmpStop', 'cmpHeading', 'cmpYear', 'cmpShare', 'cmpChange', 'cmpPickLater', 'nation', 'notInMap', 'cmpSource', 'oneShare', 'cmpOn']) assert.ok(W[k], k);
  assert.equal(W.cmpStop, 'Stop comparing');
  assert.equal(W.cmpSource, 'All figures are Census Bureau estimates for July 1. The share is calculated from them.');
  assert.ok(!/fetch\(|XMLHttpRequest|https?:\/\//.test(src.replace(/'http:\/\/www\.w3\.org\/2000\/svg'/, '')), 'no network call');
  const css = read('assets/zoom-map.css').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.match(css, /\.zm-cmp-wrap \{[^}]*max-width: 100%;[^}]*overflow-x: auto;/);
});
