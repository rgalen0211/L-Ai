// "Describe your film" matcher (assets/app-describe.js, GAMES 12-06; Ryan's 12:41 redesign, paper proposals/GAMES-DESCRIBE-YOUR-FILM-1206.md).
// Pure rules: match free text to the catalog with WHY and what it does NOT cover, never a silent pick, and an honest no-match.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const src = fs.readFileSync(new URL('../assets/app-describe.js', import.meta.url), 'utf8');
function load(switches) {
  const w = {};
  if (switches) w.ryagramSwitches = switches;
  vm.runInNewContext(src, { window: w });
  return w.ryagramDescribe;
}
const plain = x => JSON.parse(JSON.stringify(x));

// The catalog shape the guided-builder function's 'catalog' action returns (tests/fake-supabase.js).
const CATALOG = [
  { id: 'state_obesity_fastfood', title: 'Obesity and fast food by state', topic: 'Health', publisher: 'CDC (BRFSS) and U.S. Census Bureau (County Business Patterns)', licence_short: 'Both are U.S. Government works in the public domain', geography: 'US state (plus DC)', period: { from: '2011', to: '2023', cadence: 'annual' }, film_types: ['map', 'bars', 'line', 'paired'] },
  { id: 'bps_county_permits', title: 'Residential building permits per 1,000 residents, by county', topic: 'Housing', publisher: 'U.S. Census Bureau, Building Permits Survey', licence_short: 'U.S. Government work in the public domain', geography: 'US county', period: { from: '1990', to: '2024', cadence: 'annual' }, film_types: ['map', 'bars', 'line'] },
  { id: 'bls_state_unemployment', title: 'State unemployment rate', topic: 'Work', publisher: 'U.S. Bureau of Labor Statistics', licence_short: 'U.S. Government work in the public domain', geography: 'US state (plus DC)', period: { from: '1976-01', to: '', cadence: 'monthly' }, film_types: ['map', 'bars', 'line'] },
];
const RYAN = 'every murder, per county, 1 dot = 20 murders, all recorded U.S. history, 0.25 s per dot, by time of death';

test('OFF unless the describeFilm switch is on', () => {
  assert.equal(load().enabled(), false);
  assert.equal(load({ featureOn: () => false }).enabled(), false);
  assert.equal(load({ featureOn: k => k === 'somethingElse' }).enabled(), false);
  assert.equal(load({ featureOn: k => k === 'describeFilm' }).enabled(), true);
});

test('a plain description finds the dataset and says WHY (homes built -> building permits)', () => {
  const D = load();
  const r = D.match(CATALOG, { text: 'new homes built in my county since 2000', place: 'county', from: '2000', to: '2024' });
  assert.equal(r.matches.length, 1);
  const m = r.matches[0];
  assert.equal(m.dataset.id, 'bps_county_permits');
  assert.deepEqual(plain(m.matched), ['homes', 'built'], "'new' carries no topic and matches nothing");
  assert.equal(m.fits, true);
  assert.deepEqual(plain(m.notCovered), []);
  assert.deepEqual(plain(r.closest), [], 'no closest list when something matched');
  assert.ok(m.dataset.publisher && m.dataset.licence_short, 'source and licence travel with the match');
});

test('a match that does not fit the place is SHOWN with the reason, never hidden or swapped', () => {
  const D = load();
  const r = D.match(CATALOG, { text: 'unemployment', place: 'county' });
  assert.equal(r.matches.length, 1);
  assert.equal(r.matches[0].dataset.id, 'bls_state_unemployment');
  assert.equal(r.matches[0].fits, false);
  assert.deepEqual(plain(r.matches[0].notCovered), ['This data is by state, not by county.']);
});

test('years outside the data are said, never quietly clipped', () => {
  const D = load();
  const early = D.match(CATALOG, { text: 'housing', place: 'country', from: '1980', to: '2030' }).matches[0];
  assert.equal(early.fits, true);
  assert.deepEqual(plain(early.notCovered), ['Starts in 1990, after your first year.', 'Ends in 2024, before your last year.']);
  const none = D.match(CATALOG, { text: 'housing', from: '1950', to: '1960' }).matches[0];
  assert.equal(none.fits, false);
  assert.deepEqual(plain(none.notCovered), ['This data starts in 1990, after your last year.']);
  const late = D.match(CATALOG, { text: 'obesity', from: '2030' }).matches[0];
  assert.deepEqual(plain(late.notCovered), ['This data ends in 2023, before your first year.']);
  assert.equal(late.fits, false, 'data that ends before the first year does not fit');
});

test('fitting matches come before ones that do not fit', () => {
  const D = load();
  const r = D.match(CATALOG, { text: 'state unemployment and fast food by state', place: 'county' });
  // nothing at county level here: both are listed, neither fits, and neither is dropped
  assert.equal(r.matches.length, 2);
  assert.ok(r.matches.every(m => m.fits === false));
  // the unemployment set shares MORE words with this text, but it is by state; the county set that fits still comes first
  const r2 = D.match(CATALOG, { text: 'state unemployment rate and housing', place: 'county' });
  assert.deepEqual(plain(r2.matches.map(m => [m.dataset.id, m.fits])), [['bps_county_permits', true], ['bls_state_unemployment', false]]);
});

test("Ryan's test case: no match, the closest are labelled NOT the same thing, nothing is swapped in", () => {
  const D = load();
  const r = D.match(CATALOG, { text: RYAN, place: 'county' });
  assert.deepEqual(plain(r.matches), [], 'no deaths or crime data in the catalog: no match');
  assert.ok(r.terms.includes('murder') && r.terms.includes('death'));
  assert.deepEqual(plain(r.closest.map(c => c.dataset.id)), ['bps_county_permits'], 'only datasets that fit the place are offered as closest');
  assert.ok(r.closest.every(c => c.note === 'It is not the same thing.'));
});

test('murder is matched to a homicide dataset when one exists (the synonym line)', () => {
  const D = load();
  const withDeaths = [...CATALOG, { id: 'x_homicide', title: 'Homicide deaths by county', topic: 'Health', publisher: 'Invented publisher', licence_short: 'Invented', geography: 'US county', period: { from: '1968', to: '2020', cadence: 'annual' }, film_types: ['map'] }];
  const r = D.match(withDeaths, { text: RYAN, place: 'county' });
  assert.deepEqual(plain(r.matches.map(m => m.dataset.id)), ['x_homicide']);
  assert.ok(r.matches[0].matched.includes('murder'));
});

test("what Ryan's sentence asks of the film is read out, and the honest answers are given", () => {
  const D = load();
  const a = D.asks(RYAN);
  assert.deepEqual(plain(a), { dotValue: 20, secondsPerDot: 0.25, allHistory: true, timeOfDay: true });
  const notes = D.askNotes(a, null);
  assert.deepEqual(plain(notes.map(n => n.answer)), ['Seconds per dot is not built yet. We offer seconds per year.',
    'We start at the first year the data has, and say so.', 'Public data like this is by year or month, not by time of day.']);
  const withData = D.askNotes(a, CATALOG[1]);
  assert.equal(withData[1].answer, 'This data starts in 1990.');
  assert.equal(withData[2].answer, 'This data is annual, not by time of day.');
  assert.deepEqual(plain(D.asks('2 seconds per year, 1 dot = 1,000')), { dotValue: 1000, secondsPerYear: 2 });
  assert.deepEqual(plain(D.asks('homes built')), {});
});

test('empty or odd input never throws and never matches', () => {
  const D = load();
  for (const ask of [undefined, {}, { text: '' }, { text: '   ' }, { text: '2000 2010' }, { text: 'the of and' }]) {
    const r = D.match(CATALOG, ask);
    assert.deepEqual(plain(r.matches), []);
  }
  assert.deepEqual(plain(D.match(null, { text: 'housing' }).matches), []);
});

test('place levels are read from the geography label', () => {
  const D = load();
  assert.equal(D.levelOf('US county'), 'county');
  assert.equal(D.levelOf('US state (plus DC)'), 'state');
  assert.equal(D.levelOf('World countries'), 'country');
  assert.equal(D.levelOf('US city'), 'city');
  assert.equal(D.levelOf(''), '');
  assert.deepEqual(plain(D.placeFit({ geography: 'US county' }, 'state')), { ok: true, notes: [] });
  assert.deepEqual(plain(D.placeFit({ geography: 'US county' }, 'city')), { ok: false, notes: ['This data is by county, not by city.'] });
  assert.deepEqual(plain(D.placeFit({ geography: '' }, 'state')), { ok: false, notes: ['We cannot tell which places this data covers.'] });
});
