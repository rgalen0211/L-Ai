// The preview of a person's own data (assets/app-upload-preview.js, GAMES 12-06; Ryan's 13:00 walk, mockup 6): the first rows AS THE FILM WILL READ
// THEM, by the person's own column choices, redrawn on change; nothing at all for a report without preview rows. Invented table only.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const src = fs.readFileSync(new URL('../assets/app-upload-preview.js', import.meta.url), 'utf8');
const load = () => { const w = {}; vm.runInNewContext(src, { window: w }); return w.ryagramUploadPreview; };
const plain = x => JSON.parse(JSON.stringify(x));

class El {
  constructor(tag, attrs, kids) { this.tag = tag; this.attrs = { ...(attrs || {}) }; this.kids = []; this.append(...(kids || [])); }
  append(...xs) { for (const x of xs.flat(Infinity)) { if (x === null || x === undefined) throw new Error('a null child would print "null"'); if (x !== false) this.kids.push(x); } }
  replaceChildren(...xs) { this.kids = []; this.append(...xs); }
  all(f) { const out = []; const walk = e => { if (f(e)) out.push(e); e.kids.forEach(k => k instanceof El && walk(k)); }; walk(this); return out; }
  text() { return this.kids.map(k => (k instanceof El ? k.text() : String(k))).join(''); }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, kids);

// An invented county table: state, county, fips, year, homicides, population (the shape of Ryan's test file; every name and number made up).
const REPORT = {
  rows: 1240, columns: ['state', 'county', 'fips', 'year', 'homicides', 'population'].map((header, index) => ({ index, header, sample: [] })),
  preview: [
    ['Examplia', 'Alder County', '99001', '2019', '14', '150000'],
    ['Examplia', 'Birch County', '99003', '2019', '3', '73000'],
    ['Examplia', 'Cedar <b>County</b>', '99005', '2019', '0', '9000'],
    ['Examplia', 'Dogwood County', '99007', '2019', '6', '41000'],
    ['Examplia', 'Elm County', '99009', '2019', '1', '12000'],
    ['Examplia', 'Fir County', '99011', '2019', '2', '20000'],
  ],
  unmatched: { count: 2, names: [] },
};
const MAP = { place_index: 2, period_index: 3, value_indexes: [4], measure_names: { 4: 'Homicides' }, geography: 'us_counties', cadence: 'annual' };

test('the first rows, as the film reads them: place, year and each chosen value column by its name; at most 5 rows', () => {
  const P = load();
  const r = P.rows(REPORT, MAP);
  assert.deepEqual(plain(r.head), ['Place', 'Year', 'Homicides']);
  assert.equal(r.body.length, 5);
  assert.deepEqual(plain(r.body[0]), ['99001', '2019', '14']);
  assert.equal(r.unmatched, 2);
  assert.deepEqual(plain(P.rows(REPORT, { ...MAP, cadence: 'monthly' }).head.slice(0, 2)), ['Place', 'Month']);
  assert.deepEqual(plain(P.rows(REPORT, { ...MAP, value_indexes: [4, 5], measure_names: {} }).head), ['Place', 'Year', 'homicides', 'population'], 'no name given: the column header');
});

test('nothing honest to show: no table (old report, no place or period chosen, columns out of range)', () => {
  const P = load();
  assert.equal(P.rows({ ...REPORT, preview: undefined }, MAP), null);
  assert.equal(P.rows(REPORT, { ...MAP, place_index: null }), null);
  assert.equal(P.rows(REPORT, { ...MAP, period_index: 99 }), null);
  assert.deepEqual(plain(P.rows(REPORT, { ...MAP, value_indexes: [4, 42, -1] }).head), ['Place', 'Year', 'Homicides'], 'an index outside the table is dropped, never read');
  assert.equal(P.box({ h, report: { ...REPORT, preview: [] }, mapping: MAP }), null);
  assert.equal(P.box({ h, report: { columns: REPORT.columns }, mapping: MAP }), null);
});

test('the box redraws on a change of choice; cells are text, never markup; the unmatched line counts', () => {
  const P = load();
  const mapping = { ...MAP };
  const b = P.box({ h, report: REPORT, mapping });
  assert.ok(b.el.text().includes('the first rows, as the film will read them'));
  const cells = () => b.el.all(e => e.tag === 'td').map(e => e.text());
  assert.equal(cells()[0], '99001');
  mapping.place_index = 1;
  b.redraw();
  assert.equal(cells()[0], 'Alder County');
  assert.equal(cells()[6], 'Cedar <b>County</b>', 'the person\'s text stays text');
  assert.equal(b.el.all(e => e.tag === 'b').length, 0);
  assert.equal(b.el.all(e => e.attrs.class === 'form-note upload-preview-unmatched')[0].text(), '2 place names did not match a county and are left out.');
  mapping.period_index = null;
  b.redraw();
  assert.ok(b.el.text().includes('Choose the place and the period columns to see the preview.'));
  assert.equal(b.el.all(e => e.tag === 'table').length, 0);
});

test('the unmatched line in words', () => {
  const P = load();
  assert.equal(P.unmatchedLine(1, 'us_states'), '1 place name did not match a state and is left out.');
  assert.equal(P.unmatchedLine(1200, 'us_counties'), '1,200 place names did not match a county and are left out.');
  assert.equal(P.rows({ ...REPORT, unmatched: { count: 0 } }, MAP).unmatched, 0);
});

test('odd cells are cleaned: control and direction characters become spaces, long cells are cut', () => {
  const P = load();
  const odd = { ...REPORT, preview: [['x', 'y', 'A\u202eB\u0007C', '2019', '9'.repeat(200), '1']] };
  const r = P.rows(odd, MAP);
  assert.equal(r.body[0][0], 'A B C');
  assert.equal(r.body[0][2].length, 60);
});

test('wiring: behind describeFilm on the upload card, redrawn on change, the script loaded before the library page', () => {
  const lib = fs.readFileSync(new URL('../assets/app-library.js', import.meta.url), 'utf8');
  const html = fs.readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  assert.match(lib, /const pv = describeOn\(\) && window\.ryagramUploadPreview \? window\.ryagramUploadPreview\.box\(\{ h, report, mapping \}\) : null;/);
  assert.match(lib, /h\('div', \{ class: 'mapping-form', onchange: \(\) => \{ if \(pv\) pv\.redraw\(\); \}, oninput: \(\) => \{ if \(pv\) pv\.redraw\(\); \} \}/);
  assert.match(lib, /cadence, values, pv \? pv\.el : null, provBox, trustBox,/);
  const at = html.indexOf('/assets/app-upload-preview.js?v=');
  assert.ok(at > 0 && at < html.indexOf('/assets/app-library.js?v='));
});
