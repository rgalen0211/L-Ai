// The new builder's "Upload your own data" (Ryan 12-15): the browser's reading of a CSV (assets/app-csv-read.js) and the flow's upload parts
// (assets/app-builder-flow.js parse/href/uploadVf). Every file here is invented. The page walk (upload, refusal, screen 3, downloads, phone) is
// GEO's headless run on the mock, recorded in the paper; the stories it sends are in tests/builder-flow-worker-stories.test.mjs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const win = {};
const load = f => vm.runInNewContext(fs.readFileSync(new URL(`../assets/${f}`, import.meta.url), 'utf8'), { window: win, document: undefined, location: { search: '', hash: '' }, console, URLSearchParams });
load('app-uploads.js');
load('app-csv-read.js');
load('app-builder-flow.js');
const R = win.ryagramCsvRead, U = win.ryagramUploads, F = win.ryagramBuilderFlow;
const same = (a, b, m) => assert.deepEqual(JSON.parse(JSON.stringify(a)), b, m);      // objects made inside the vm are compared by value

const csv = rows => rows.join('\r\n') + '\r\n';
const STATES = csv(['State,Year,Kite clubs,Made-up population',
  'Ohio,2010,"1,200",100', 'Ohio,2011,1300,100', 'IA,2010,40,100', 'IA,2011,,100', '19,2012,n/a?,100', 'Atlantis,2010,5,100', 'Ohio,2011,9,100', 'Ohio,1999-13,9,100']);

test('STATES: finds places, years and numbers, and says every problem with its row', () => {
  const r = R.read(STATES);
  assert.equal(r.ok, true, r.blockers.join(' '));
  assert.equal(r.geography, 'us_states');
  same(r.places, { count: 2, kind: 'states' });
  same(r.periods, { first: '2010', last: '2012', count: 3, cadence: 'annual' });
  assert.match(r.found[0], /^Places: 2 US states, from the column \u201cState\u201d\.$/);
  assert.match(r.found[1], /^Years: 2010 to 2012, 3 years/);
  assert.match(r.found[2], /\u201cKite clubs\u201d, from 40 to 1,300\./);
  assert.ok(r.found.some(f => /Other columns of numbers: \u201cMade-up population\u201d/.test(f)));
  const said = r.problems.join(' | ');
  assert.match(said, /not a US state: Atlantis \(row 7\)/);
  assert.match(said, /repeats a place and year .* \(row 8\)/);
  assert.match(said, /does not read as one: 1999-13 \(row 9\)/);
  assert.match(said, /not a number: n\/a\? \(row 6\)/);
  assert.match(said, /no number in \u201cKite clubs\u201d \(row 5\)/);
  // the table kept: one row per place and year, no number where there was none, states by name
  same(r.table, [['Ohio', '2010', '1200'], ['Ohio', '2011', '1300'], ['Iowa', '2010', '40'], ['Iowa', '2011', ''], ['Iowa', '2012', '']]);
});

test('MAPPING: what the page sends is what the database and the worker accept (app-uploads problem() is the same rule as the database)', () => {
  const r = R.read(STATES);
  same(r.mapping, { place_index: 0, period_index: 1, value_indexes: [2], banded_index: 2, geography: 'us_states', cadence: 'annual', measure_names: { 2: 'Kite clubs' } });
  assert.equal(U.problem(r.mapping, { columns: r.header.map(h => ({ header: h })) }), '');
  const sent = U.clean(r.mapping);
  same(Object.keys(sent).sort(), ['banded_index', 'cadence', 'geography', 'measure_names', 'period_index', 'place_index', 'value_indexes']);
  // the person chooses another number: only that column is sent
  const other = R.read(STATES, { value: 3 });
  same(other.mapping.value_indexes, [3]);
  assert.equal(other.mapping.measure_names['3'], 'Made-up population');
  assert.equal(R.read(STATES, { value: 0 }).chosen, 2, 'a column that is not a number column is never chosen');
});

test('COUNTIES: a state column, one chosen state, or 5-digit codes in one state; codes across states need a state column', () => {
  const withCol = R.read(csv(['County,St,Year,Gardens', 'Franklin County,OH,2020,4', 'Franklin County,IN,2020,5', 'Adams County,OH,2021,6']));
  assert.equal(withCol.geography, 'us_counties');
  assert.equal(withCol.mapping.state_index, 1);
  assert.equal(withCol.places.count, 3, 'the same county name in two states is two places');
  assert.equal(U.problem(withCol.mapping, { columns: withCol.header.map(h => ({ header: h })) }), '');
  const names = csv(['County,Year,Gardens', 'Franklin County,2020,4', 'Adams County,2020,6']);
  const ask = R.read(names);
  assert.equal(ask.ok, false); assert.equal(ask.needState, true);
  assert.match(ask.blockers[0], /County names need their state/);
  const chosen = R.read(names, { state: 'OH' });
  assert.equal(chosen.ok, true); assert.equal(chosen.mapping.state, 'OH'); assert.match(chosen.found[0], /2 US counties in Ohio/);
  assert.equal(R.read(names, { state: 'ZZ' }).ok, false, 'a state that is not one is not taken');
  const codes = R.read(csv(['GEOID,Year,Gardens', '39049,2020,4', '39001,2020,5']));
  assert.equal(codes.ok, true); assert.equal(codes.mapping.state, 'OH');
  const across = R.read(csv(['GEOID,Year,Gardens', '39049,2020,4', '18001,2020,5']));
  assert.equal(across.ok, false); assert.match(across.blockers[0], /more than one state/);
});

test('REFUSED: countries, years across the columns, no years, no numbers, no rows, past the 60th column; each in plain words', () => {
  const one = (rows, re) => { const r = R.read(csv(rows)); assert.equal(r.ok, false); assert.equal(r.mapping, null); assert.match(r.blockers.join(' '), re); };
  one(['Country,Year,Kites', 'France,2020,4', 'Japan,2020,9'], /The places in \u201cCountry\u201d \(France, Japan\) are not US states or US counties/);
  one(['State,2018,2019,2020', 'Ohio,1,2,3', 'Iowa,4,5,6'], /years across the columns \(2018, 2019, 2020\)/);
  one(['State,When,Kites', 'Ohio,spring,4', 'Iowa,fall,9'], /No column of years was found/);
  one(['State,Year,Notes', 'Ohio,2020,windy', 'Iowa,2020,calm'], /No column of numbers was found/);
  one(['State,Year,Kites'], /no rows of data/);
  const head = [...Array.from({ length: 60 }, (_, i) => `Note ${i}`), 'State', 'Year', 'Kites'];
  one([head.join(','), [...Array(60).fill('x'), 'Ohio', '2020', '4'].join(','), [...Array(60).fill('y'), 'Iowa', '2021', '5'].join(',')], /first 60 columns/);
});

test('CSV: quotes, commas and line breaks inside cells, a byte-order mark, tabs and semicolons, monthly periods, accounting negatives', () => {
  same(R.parse('\ufeffa,b\r\n"x, ""y""",2\r\n"line\nbreak",3\n').rows, [['a', 'b'], ['x, "y"', '2'], ['line\nbreak', '3']]);
  assert.equal(R.parse('a\tb\n1\t2').sep, '\t');
  assert.equal(R.parse('a;b\n1;2').sep, ';');
  const m = R.read('State;Month;Kites\nOhio;2020-01;4\nOhio;2020-02;(5)\n');
  assert.equal(m.ok, true); assert.equal(m.mapping.cadence, 'monthly'); assert.equal(m.table[1][2], '-5');
  assert.match(m.found[1], /^Months: 2020-01 to 2020-02, 2 months/);
  for (const [v, n] of [['1,234', 1234], ['$1,234.5', 1234.5], ['12%', 12], ['-3', -3], ['(4)', -4], ['', null], ['n/a', null], ['--', null]]) assert.equal(R.num(v), n, v);
  assert.ok(Number.isNaN(R.num('12 kites')));
  assert.ok(Number.isNaN(R.num('1,2,3')));
});

test('ONE YEAR and GAPS: a single year is one still picture; a place missing years is named', () => {
  const r = R.read(csv(['State,Year,Kites', 'Ohio,2020,4', 'Iowa,2020,5', 'Iowa,2021,6']));
  assert.ok(r.problems.some(p => /1 place does not have every year: Ohio/.test(p)));
  const s = R.read(csv(['State,Year,Kites', 'Ohio,2020,4', 'Iowa,2020,5']));
  assert.ok(s.problems.some(p => /only one year, so the film is a single picture/.test(p)));
});

test('DOWNLOAD: what the page read comes back as a CSV, quoted where needed', () => {
  const r = { table: [['Harris County, TX', '2020', '4'], ['Say "hi"', '2021', '']] };
  assert.equal(R.tableCsv(r, ['Place', 'Year', 'Kites']), 'Place,Year,Kites\r\n"Harris County, TX",2020,4\r\n"Say ""hi""",2021,\r\n');
});

test('FLOW: #/make/upload and #/make/edit?up= are parsed and written back; a bad id or view is dropped', () => {
  const id = '0a0b0c0d-0000-4000-8000-000000000001';
  assert.equal(F.parse('#/make/upload').page, 'upload');
  const m = F.parse(`#/make/edit?up=${id}&view=state`);
  assert.equal(m.page, 'edit'); assert.equal(m.up, id); assert.equal(m.view, 'state');
  assert.equal(F.href('edit', { up: id, view: 'us' }), `#/make/edit?up=${id}&view=us`);
  assert.equal(F.parse('#/make/edit?up=../../x&view=pie').up, '');
  assert.equal(F.parse('#/make/edit?up=../../x&view=pie').view, '');
});

test('UPLOAD OFFER: no upload draws dots (the worker sends one coloured figure); the views and their sentences are ENGINE\'s, untouched', () => {
  const answer = { film_types: ['map', 'line'], view_fields: { views: { us: { ok: true, why: 'E1', clip: { view: 'map' } } }, dots: { ok: true, why: 'engine' }, levels: { why: 'L', choices: {} } } };
  const o = F.uploadVf(answer);
  same(o.film_types, ['map', 'line']);
  same(o.view_fields.dots, { ok: false, why: F.UPLOAD_DOTS, counted: '' });
  assert.equal(o.view_fields.views.us.why, 'E1');
  assert.equal(answer.view_fields.dots.ok, true, 'the answer itself is not changed');
  same(F.uploadVf(null), { film_types: [], view_fields: null });
});
