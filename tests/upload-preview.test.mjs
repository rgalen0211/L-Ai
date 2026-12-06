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

// POPULATION FOR RATES (WORKER's interface 13:34): population_index + per (100000, 1000, 1; absent = 100000); no population_index = the count, as today.
const RATE = { ...MAP, population_index: 5, per: 100000 };

test('rates: the value column becomes "<name> per 100,000 people", value / population x per; a row with no usable population says it is left out', () => {
  const P = load();
  const r = P.rows(REPORT, RATE);
  assert.deepEqual(plain(r.head), ['Place', 'Year', 'Homicides per 100,000 people']);
  assert.deepEqual(plain(r.body.map(row => row[2])), ['9.3', '4.1', '0', '14.6', '8.3']);
  assert.equal(P.rows(REPORT, { ...RATE, per: 1000 }).body[0][2], '0.1');
  assert.equal(P.rows(REPORT, { ...RATE, per: 1000 }).head[2], 'Homicides per 1,000 people');
  assert.equal(P.rows(REPORT, { ...RATE, per: 1 }).body[0][2], '0.0001');
  assert.equal(P.rows(REPORT, { ...RATE, per: undefined }).head[2], 'Homicides per 100,000 people', 'absent per = per 100,000');
  for (const pop of ['', '0', '-5', 'unknown', null]) assert.equal(P.rateCell('14', pop, 100000), 'left out: no usable population', `population ${pop}`);
  assert.equal(P.rateCell('1,000', '2,000,000', 100000), '50', 'thousands commas are read');
  assert.equal(P.rateCell('n/a', '1000', 100000), 'n/a', 'a value that is not a number is shown as it is');
  assert.deepEqual(plain(P.rows(REPORT, MAP).body[0]), ['99001', '2019', '14'], 'no population column: the count, unchanged');
});

test('the rate rules before saving, and the keys sent only when a population column is chosen', () => {
  const P = load();
  assert.equal(P.rateProblem(MAP, REPORT), '');
  assert.equal(P.rateProblem(RATE, REPORT), '');
  assert.equal(P.rateProblem({ ...RATE, value_indexes: [4, 5] }, REPORT), 'Population is also ticked as a value. Untick it under Columns of values.');
  assert.equal(P.rateProblem({ ...RATE, population_index: 2 }, REPORT), 'Population needs its own choice, not the place, the period or the state.', 'the place column');
  assert.equal(P.rateProblem({ ...RATE, population_index: 0, state_index: 0 }, REPORT), 'Population needs its own choice, not the place, the period or the state.', 'the state column');
  assert.equal(P.rateProblem({ ...RATE, population_index: 6 }, REPORT), 'Population needs its own choice, not the place, the period or the state.', 'outside the table');
  assert.equal(P.rateProblem({ ...RATE, per: 7 }, REPORT), 'Choose how to show the rate.');
  const cleaned = { place_index: 2, period_index: 3, value_indexes: [4] };
  assert.deepEqual(plain(P.withRate(cleaned, MAP)), cleaned, 'no population: exactly the mapping as today');
  assert.deepEqual(plain(P.withRate(cleaned, RATE)), { ...cleaned, population_index: 5, per: 100000 });
  assert.deepEqual(plain(P.withRate(cleaned, { ...RATE, per: undefined })), { ...cleaned, population_index: 5, per: 100000 });
});

test('the population choice: None shows the count; picking a column sets the two keys and shows "Show as"; None again removes them', () => {
  const P = load();
  const mapping = { ...MAP };
  const b = P.box({ h, report: REPORT, mapping });
  const sel = label => b.el.all(e => e.tag === 'select' && e.attrs['aria-label'] === label)[0];
  const pop = sel('Population, for rates (optional)');
  assert.equal(pop.kids[0].text(), 'None: show the count');
  const perField = b.el.all(e => e.attrs.class === 'field upload-rate-per')[0];
  assert.equal(perField.hidden, true);
  assert.deepEqual(plain(sel('Show as').kids.map(k => k.text())), ['per 100,000 people', 'per 1,000 people', 'per person']);
  pop.value = '5'; pop.attrs.onchange();
  assert.equal(mapping.population_index, 5);
  assert.equal(mapping.per, 100000);
  assert.equal(perField.hidden, false);
  b.redraw();
  assert.equal(b.el.all(e => e.tag === 'th')[2].text(), 'Homicides per 100,000 people');
  const per = sel('Show as'); per.value = '1000'; per.attrs.onchange();
  assert.equal(mapping.per, 1000);
  pop.value = ''; pop.attrs.onchange();
  assert.ok(!('population_index' in mapping) && !('per' in mapping));
  assert.equal(perField.hidden, true);
});

test('wiring: the rate problem is asked after the trust box and before saving; the keys go through sent(), only when the preview is on', () => {
  const lib = fs.readFileSync(new URL('../assets/app-library.js', import.meta.url), 'utf8');
  const trust = lib.indexOf('if (tp) return showError(note, new Error(tp));');
  const rate = lib.indexOf('if (pv) { const rp = window.ryagramUploadPreview.rateProblem(mapping, report); if (rp) return showError(note, new Error(rp)); }');
  const save = lib.indexOf('await data.confirmMapping(ds.id, sent(), trust.acked === true);');
  assert.ok(trust > 0 && rate > trust && save > rate);
  assert.match(lib, /function sent\(\) \{ return pv \? window\.ryagramUploadPreview\.withRate\(U\.clean\(mapping\), mapping\) : U\.clean\(mapping\); \}/);
});

test('every rate sentence reaches the person as written (the page hides refusals that look like database words, such as "column")', () => {
  const P = load();
  const jobs = fs.readFileSync(new URL('../assets/app-jobs.js', import.meta.url), 'utf8');
  const w = { ryagramConfig: {} };
  vm.runInNewContext(jobs, { window: w, location: { search: '' }, URLSearchParams });
  const said = [P.rateProblem({ ...RATE, value_indexes: [4, 5] }, REPORT), P.rateProblem({ ...RATE, population_index: 2 }, REPORT), P.rateProblem({ ...RATE, per: 7 }, REPORT)];
  assert.equal(said.filter(Boolean).length, 3);
  for (const t of said) assert.equal(w.ryagramJobs.plainRefusal(t), t);
});
