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
  vm.runInNewContext(src, { window: w, URLSearchParams, location: { hash: "" }, setTimeout });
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

// ---------------------------------------------------------------- the addresses and the screens
class El {
  constructor(tag, attrs, kids) { this.tag = tag; this.attrs = { ...(attrs || {}) }; this.kids = []; this.hidden = false; this.value = this.attrs.value ?? ''; this.checked = !!this.attrs.checked; this.disabled = !!this.attrs.disabled; this.append(...(kids || [])); }
  append(...xs) { for (const x of xs.flat(Infinity)) if (x != null && x !== false) this.kids.push(x); }
  replaceChildren(...xs) { this.kids = []; this.append(...xs); }
  walk(f) { f(this); for (const k of this.kids) if (k instanceof El) k.walk(f); }
  all(f) { const out = []; this.walk(e => { if (f(e)) out.push(e); }); return out; }
  text() { return this.kids.map(k => (k instanceof El ? k.text() : String(k))).join(''); }
}
const h = (tag, attrs, ...kids) => new El(tag, attrs, kids);
const flat = out => [out].flat(Infinity).filter(e => e instanceof El);
const allOf = (out, f) => flat(out).flatMap(e => e.all(f));
const textOf = out => flat(out).map(e => e.text()).join(' | ');
const fakeData = (list = CATALOG) => ({ builderCatalog: async () => ({ datasets: structuredClone(list) }) });

test('the address: every part is checked, the text is only text, city and unknown places fall back', () => {
  const D = load();
  assert.equal(D.parse('#/build'), null);
  assert.deepEqual(plain(D.parse('#/describe')), { page: 'form', text: '', place: 'country', state: '', from: '', to: '', ds: '' });
  const a = { text: 'homes <b>built</b> & more', place: 'county', state: 'Texas', from: '2000', to: '2024' };
  const back = D.parse(D.href('results', a));
  assert.deepEqual(plain(back), { page: 'results', ...a, ds: '' });
  assert.equal(D.parse('#/describe/results?place=city').place, 'country', 'a city is not built: never accepted from the address');
  assert.equal(D.parse('#/describe/results?place=mars').place, 'country');
  assert.equal(D.parse('#/describe/results?place=state&state=Atlantis').state, '');
  assert.equal(D.parse('#/describe/results?state=Texas').state, '', 'no state without a state or county pick');
  assert.equal(D.parse('#/describe/results?from=99999&to=19x0').from, '');
  assert.equal(D.parse('#/describe/results?q=' + 'x'.repeat(500)).text.length, 300);
  assert.equal(D.parse('#/describe/use?ds=../etc').page, 'form', 'a bad dataset id never reaches the builder');
  assert.equal(D.parse('#/describe/use?ds=bps_county_permits').page, 'use');
});

test('Use this data: the years are kept inside the data and every clip is said; a state pick says the map is still the whole country', () => {
  const D = load();
  const s = D.startFor(CATALOG[1], { text: 'homes', place: 'county', state: 'Texas', from: '1980', to: '2030' });
  assert.deepEqual(plain(s.start), { dataset: 'bps_county_permits', film_type: '', start: '1990', end: '2024', title: CATALOG[1].title });
  assert.match(s.note, /^From your description: "homes"\. Starts in 1990, after your first year\. Ends in 2024, before your last year\./);
  assert.match(s.note, /You picked Counties in Texas: the map still shows the whole country \(a map of one place is not built yet\)\./);
  assert.equal(s.back, D.href('results', { text: 'homes', place: 'county', state: 'Texas', from: '1980', to: '2030' }));
  const plainYears = D.startFor(CATALOG[1], { text: 'homes', place: 'country', from: '', to: '' });
  assert.deepEqual([plainYears.start.start, plainYears.start.end], ['', ''], 'no years asked: the builder uses the data\'s own window');
  assert.equal(plainYears.note, 'From your description: "homes".');
});

test('WHERE has The world (3D globe), greyed with coming soon, first beside Whole country, never chosen (Ryan 12-06 20:27)', () => {
  const D = load();
  assert.deepEqual([...D.PLACES[0]], ['world', 'The world (3D globe), coming soon']);
  assert.equal(D.PLACES[1][0], 'country');
  assert.equal(D.parse('#/describe/results?place=world').place, 'country', 'the globe is not built: never accepted from the address');
  for (const out of [D.create({ h, data: fakeData() }).formView(D.parse('#/describe')), loadWithStore().D.startScreen({ h, catalog: CATALOG, onUse: async () => {} }).el]) {
    assert.ok(textOf(out).includes('The world (3D globe), coming soon'));
    const globe = allOf(out, e => e.tag === 'input' && e.attrs.value === 'world')[0];
    assert.equal(globe.disabled, true, 'greyed: it cannot be picked');
    assert.equal(globe.checked, false);
    assert.ok(allOf(out, e => e.tag === 'label' && String(e.attrs.class).includes('is-off')).length === 2, 'the globe and the city are the two greyed places');
    assert.equal(allOf(out, e => e.tag === 'input' && e.attrs.value === 'country')[0].checked, true, 'Whole country stays the default');
  }
});

test('years written in the description count when the year boxes are empty (mockup 2: since 2000 reads 2000 to 2024)', async () => {
  const D = load();
  const ty = t => ({ ...D.textYears(t) });
  assert.deepEqual(ty('new homes built in my county since 2000'), { from: '2000', to: '' });
  assert.deepEqual(ty('unemployment 1990 to 2010'), { from: '1990', to: '2010' });
  assert.deepEqual(ty('jobs 1998-2005 by state'), { from: '1998', to: '2005' });
  assert.deepEqual(ty('between 1995 and 2001'), { from: '1995', to: '2001' });
  assert.deepEqual(ty('obesity up to 2015'), { from: '', to: '2015' });
  assert.deepEqual(ty('homes built after 2000'), { from: '2001', to: '' }, 'after is strict (CC2 21:0x)');
  assert.deepEqual(ty('jobs before 2015'), { from: '', to: '2014' }, 'before is strict');
  assert.deepEqual(ty('after 2010, the data before 2011'), { from: '2011', to: '' }, 'an end before the start is dropped, after the strict step');
  assert.deepEqual(ty('from 2005 until 2010'), { from: '2005', to: '2010' });
  assert.deepEqual(ty('2010 to 1990'), { from: '', to: '' }, 'a backwards range is not guessed');
  assert.deepEqual(ty('since 2010 until 2001'), { from: '', to: '' }, 'a contradiction is not guessed');
  assert.deepEqual(ty('since 2010, the data up to 2001'), { from: '2010', to: '' }, 'an end before the start is dropped');
  assert.deepEqual(ty('1 dot = 2000 homes, 3000 people'), { from: '', to: '' }, 'numbers that are not years after a year word are left alone');
  assert.deepEqual(ty('since 1500'), { from: '', to: '' }, 'outside 1600 to 2100');
  assert.deepEqual(ty(RYAN), { from: '', to: '' });
  const a = { text: 'new homes built in my county since 2000', place: 'county', state: 'Texas', from: '', to: '' };
  assert.deepEqual({ ...D.withTextYears({ ...a, from: '2010' }) }.from, '2010', 'a box the person filled wins');
  const s = D.startFor(CATALOG.find(d => d.id === 'bps_county_permits'), a);
  assert.equal(s.start.start, '2000', 'the film starts where the sentence says');
  const r = D.match(CATALOG, a);
  const hit = r.matches.find(m => m.dataset.id === 'bps_county_permits');
  assert.ok(hit, 'the housing data still matches');
  const page = await D.create({ h, data: fakeData() }).resultsView(D.parse(D.href('results', a)));
  assert.ok(textOf(page).includes('2000 to the last year'), 'the You asked for line says the years it read');

  const scr = loadWithStore().D.startScreen({ h, catalog: CATALOG, onUse: async () => {} });
  typeInto(allOf(scr.el, e => e.attrs.id === 'dsc-text')[0], 'new homes built 2030 to 2040');
  assert.ok(textOf(scr.el).includes('This data ends in'), 'on the start screen the cards say when the written years are past the data');
});

test('the form: the three questions, the city greyed, the tutorial a small link, no AI button unless invited', async () => {
  const D = load();
  const out = D.create({ h, data: fakeData() }).formView(D.parse('#/describe?q=homes&place=state&state=Ohio&from=2001'));
  const t = textOf(out);
  for (const w of ['Describe your film', 'What is your film about?', 'Where?', 'When?', 'Whole country', 'One state', 'Counties in a state', 'A city (not yet)', 'Find data', 'Learn how (tutorial)', 'Leave blank for every year the data has.'])
    assert.ok(t.includes(w), w);
  const city = allOf(out, e => e.tag === 'input' && e.attrs.value === 'city')[0];
  assert.equal(city.disabled, true);
  assert.equal(allOf(out, e => e.tag === 'textarea')[0].value, 'homes');
  assert.equal(allOf(out, e => e.tag === 'input' && e.attrs.value === 'state')[0].checked, true);
  assert.equal(allOf(out, e => e.tag === 'select')[0].hidden, false);
  assert.equal(allOf(out, e => e.tag === 'a' && e.attrs.href === '#/build')[0].text(), 'Learn how (tutorial)');
  await new Promise(r => setTimeout(r, 0));
  assert.equal(allOf(out, e => e.tag === 'a' && e.attrs.href === '#/start').length, 0);
  const inv = D.create({ h, data: fakeData(), aiInvited: async () => true }).formView(D.parse('#/describe'));
  await new Promise(r => setTimeout(r, 0));
  assert.equal(allOf(inv, e => e.tag === 'a' && e.attrs.href === '#/start')[0].text(), 'Ask your AI');
});

test('the results: why, what is not covered, source and licence, and a Use link per match', async () => {
  const D = load();
  const out = await D.create({ h, data: fakeData() }).resultsView(D.parse('#/describe/results?q=state+unemployment+rate+and+housing&place=county'));
  const t = textOf(out);
  assert.ok(t.includes('Data that fits'));
  const cards = allOf(out, e => e.attrs['data-ds']);
  assert.deepEqual(cards.map(c => c.attrs['data-ds']), ['bps_county_permits', 'bls_state_unemployment']);
  assert.ok(cards[1].text().includes('This data is by state, not by county.'));
  assert.ok(cards[0].text().includes('Source: U.S. Census Bureau, Building Permits Survey'));
  assert.ok(cards[0].text().includes('Licence: U.S. Government work in the public domain'));
  assert.ok(cards[0].text().includes('Matched on: housing.'));
  const uses = allOf(out, e => e.attrs['data-use']);
  assert.deepEqual(uses.map(u => D.parse(u.attrs.href).ds), ['bps_county_permits', 'bls_state_unemployment']);
  assert.deepEqual(uses.map(u => u.attrs.class), ['button primary', 'button secondary'], 'only a match that fits is the main button');
  assert.ok(!t.includes("doesn't have this data"));
});

test("the results for Ryan's sentence: the plain no, the asks answered, the closest labelled, nothing chosen", async () => {
  const D = load();
  const a = { text: RYAN, place: 'county', state: '', from: '', to: '' };
  const out = await D.create({ h, data: fakeData(), aiInvited: async () => true }).resultsView(D.parse(D.href('results', a)));
  const t = textOf(out);
  assert.equal(allOf(out, e => e.tag === 'h1')[0].text(), "Ryagram doesn't have this data yet.");
  assert.ok(t.includes('Seconds per dot is not built yet. We offer seconds per year.'));
  assert.ok(t.includes('Public data like this is by year or month, not by time of day.'));
  assert.ok(t.includes('Closest we have'));
  const closest = allOf(out, e => e.attrs['data-ds']);
  assert.deepEqual(closest.map(c => c.attrs['data-ds']), ['bps_county_permits']);
  assert.ok(closest[0].text().includes('It is not the same thing.'));
  assert.equal(allOf(out, e => e.attrs['data-use'])[0].attrs.class, 'button secondary', 'the closest is never the main button');
  assert.ok(allOf(out, e => e.tag === 'a' && e.attrs.href === '#/start').some(e => e.text() === 'Ask your AI to find this data'));
  const notInvited = await D.create({ h, data: fakeData() }).resultsView(D.parse(D.href('results', a)));
  assert.equal(allOf(notInvited, e => e.tag === 'a' && e.attrs.href === '#/start').length, 0, 'no AI path for an account the connector does not count as invited');
});

test('Use this data: the builder gets the chosen dataset, and a dataset gone from the list is said, never swapped', async () => {
  const D = load();
  const ui = D.create({ h, data: fakeData() });
  const o = await ui.useOpts(D.parse('#/describe/use?q=homes&ds=bps_county_permits&from=2000'));
  assert.equal(o.from.start.dataset, 'bps_county_permits');
  assert.equal(o.from.start.start, '2000');
  await assert.rejects(ui.useOpts(D.parse('#/describe/use?q=homes&ds=gone_dataset')), /not in the list any more/);
});

test('wiring: the route, the front door, the builder hook, the script before the library page', () => {
  const lib = fs.readFileSync(new URL('../assets/app-library.js', import.meta.url), 'utf8');
  const bld = fs.readFileSync(new URL('../assets/app-builder.js', import.meta.url), 'utf8');
  const html = fs.readFileSync(new URL('../app/index.html', import.meta.url), 'utf8');
  assert.match(lib, /builderOn\(\) && describeOn\(\) && \(m = window\.ryagramDescribe\.parse\(hash\)\)/);
  assert.match(lib, /describeOn\(\) \? h\('a', \{ class: 'button primary', id: 'first-film', href: '#\/build' \}, 'Describe your film'\)/);      // the ONE start screen (Ryan 13:00), not the standalone form
  assert.match(bld, /let from = !sample && opts\.from && opts\.from\.start \? opts\.from : null;/);
  assert.match(bld, /if \(from\) \{ try \{ await applyStart\(from\.start\); s\.step = STEPS\.length - 1;/);
  assert.ok(html.indexOf('/assets/app-describe.js?v=') > 0 && html.indexOf('/assets/app-describe.js?v=') < html.indexOf('/assets/app-library.js?v='));
});

test('under real matches the AI path is a quiet link; it is the main button only when nothing matches', async () => {
  const D = load();
  const ui = D.create({ h, data: fakeData(), aiInvited: async () => true });
  const hit = await ui.resultsView(D.parse('#/describe/results?q=housing'));
  assert.deepEqual(allOf(hit, e => e.tag === 'a' && e.attrs.href === '#/start').map(e => e.attrs.class), ['describe-ai']);
  const none = await ui.resultsView(D.parse('#/describe/results?q=volcanoes'));
  assert.deepEqual(allOf(none, e => e.tag === 'a' && e.attrs.href === '#/start').map(e => e.attrs.class), ['describe-ai button primary']);
});

test('a failed catalog read never puts the server message on the page', async () => {
  const D = load();
  const bad = { builderCatalog: async () => { throw new Error('relation "public.builder_catalog" does not exist'); } };
  const out = await D.create({ h, data: bad }).resultsView(D.parse('#/describe/results?q=housing'));
  assert.ok(!textOf(out).includes('relation'));
  assert.ok(textOf(out).includes('The list of data could not be loaded. Try again in a moment.'));
  let shown = null;
  const viaPage = await D.create({ h, data: bad, errorLine: () => h('p', { class: 'app-error' }), showError: (el, err) => { shown = err; el.replaceChildren('plain words'); } }).resultsView(D.parse('#/describe/results?q=housing'));
  assert.ok(shown && textOf(viaPage).includes('plain words') && !textOf(viaPage).includes('relation'));
});

// ---------------------------------------------------------------- the ONE start screen (Ryan 12-06 13:00)
function loadWithStore(initial, userId = 'u-1') {      // signed in as u-1 unless said otherwise (app-auth.js sets window.ryagramApp.userId)
  const mem = new Map(Object.entries(initial || {}));
  const w = { ryagramApp: { userId }, localStorage: { getItem: k => (mem.has(k) ? mem.get(k) : null), setItem: (k, v) => mem.set(k, String(v)) } };
  vm.runInNewContext(src, { window: w, URLSearchParams, location: { hash: '' }, setTimeout });
  return { D: w.ryagramDescribe, card: w.ryagramTutorialCard, mem };
}
const typeInto = (el, value) => { el.value = value; el.on.input(); };
El.prototype.addEventListener = function (n, f) { (this.on ||= {})[n] = f; };

test('start screen, nothing typed: every dataset, none the main button, each with what it does not cover', () => {
  const { D } = loadWithStore();
  const scr = D.startScreen({ h, catalog: CATALOG, onUse: async () => {}, initial: { place: 'county' } });
  const cards = allOf(scr.el, e => e.attrs['data-ds']);
  assert.deepEqual(cards.map(c => c.attrs['data-ds']), CATALOG.map(d => d.id));
  assert.ok(allOf(scr.el, e => e.attrs['data-use']).every(b => b.attrs.class === 'button secondary'));
  assert.ok(cards[0].text().includes('This data is by state, not by county.'));
  assert.ok(!cards[1].text().includes('not by county'));
});

test('start screen: typing filters live; a no-match says the plain no and labels the closest; AI only when invited', () => {
  const { D } = loadWithStore();
  const scr = D.startScreen({ h, catalog: CATALOG, onUse: async () => {} });
  const text = allOf(scr.el, e => e.attrs.id === 'dsc-text')[0];
  typeInto(text, 'homes built');
  assert.deepEqual(allOf(scr.el, e => e.attrs['data-ds']).map(c => c.attrs['data-ds']), ['bps_county_permits']);
  assert.equal(allOf(scr.el, e => e.attrs['data-use'])[0].attrs.class, 'button primary');
  typeInto(text, RYAN);
  assert.equal(allOf(scr.el, e => e.attrs.class === 'describe-none')[0].text(), "Ryagram doesn't have this data yet.");
  assert.ok(allOf(scr.el, e => e.attrs['data-ds']).every(c => c.text().includes('It is not the same thing.')));
  assert.equal(allOf(scr.el, e => e.attrs.href === '#/start').length, 0);
  const inv = D.startScreen({ h, catalog: CATALOG, onUse: async () => {}, aiInvited: true, initial: { text: RYAN } });
  assert.equal(allOf(inv.el, e => e.attrs.href === '#/start')[0].text(), 'Ask your AI to find this data');
});

test('start screen: Use this data hands the dataset and the ask to the builder', async () => {
  const { D } = loadWithStore();
  const got = [];
  const scr = D.startScreen({ h, catalog: CATALOG, onUse: async (d, a) => { got.push([d.id, a.text, a.from]); }, initial: { text: 'housing', from: '2000' } });
  await allOf(scr.el, e => e.attrs['data-use'] === 'bps_county_permits')[0].on.click();
  assert.deepEqual(got, [['bps_county_permits', 'housing', '2000']]);
});

test('start screen: Use my own data is a clear button when there is somewhere to go, and says so when there is not', () => {
  const { D } = loadWithStore();
  const off = D.startScreen({ h, catalog: CATALOG, onUse: async () => {} });
  const o = allOf(off.el, e => e.attrs['data-own-data'])[0];
  assert.equal(o.attrs['data-own-data'], 'off');
  assert.ok(o.text().includes('Use my own data') && o.text().includes('Not open yet on this site.'));
  const on = D.startScreen({ h, catalog: CATALOG, onUse: async () => {}, ownDataHref: '#/own' });
  const b = allOf(on.el, e => e.attrs['data-own-data'] === '')[0];
  assert.equal(b.attrs.href, '#/own');
  assert.ok(b.text().includes('choose a file: CSV or Excel'));
});

test('Use my own data opens only where uploads are: name the film, then its page on Advanced, where the upload is', () => {
  const lib = fs.readFileSync(new URL('../assets/app-library.js', import.meta.url), 'utf8');
  assert.match(lib, /const OWN_DATA = '#\/own-data';/);
  assert.match(lib, /ownDataHref: describeOn\(\) && uploadsOn\(\) \? OWN_DATA : null/);      // uploads off (live today): the button says it is not open yet
  assert.match(lib, /builderOn\(\) && describeOn\(\) && uploadsOn\(\) && hash === OWN_DATA\) view = ownDataView\(\)/);
  const fn = lib.slice(lib.indexOf('function ownDataView()'), lib.indexOf('// --- #/  all projects'));
  assert.ok(fn.length > 100, 'ownDataView is there');
  assert.match(fn, /data\.createProject\(input\.value\)/);
  assert.match(fn, /location\.hash = `#\/v\/\$\{version\.id\}\?section=advanced&from=own`/);      // the rights tick and the keep choice stay in the upload panel there
  assert.match(fn, /h\('h1', \{ tabindex: '-1' \}, 'Use my own data'\)/);
  assert.match(fn, /required: true, maxlength: '200'/);
});

test('the own-data landing: the router takes the marker once, the Advanced lead says what it is for, and the marker leaves the address', () => {
  const lib = fs.readFileSync(new URL('../assets/app-library.js', import.meta.url), 'utf8');
  assert.ok(lib.includes('`^#/v/${UUID}(?:\\\\?section=[a-z0-9_-]+(?:&from=own)?)?$`'), 'the version route accepts ?section=<id>&from=own and nothing else new');
  assert.match(lib, /const OWN_DATA_LEAD = 'Add your spreadsheet here to make a film from your own data\.';/);
  const at = lib.indexOf("if (uploads && /[?&]from=own(?:&|$)/.test(location.hash)) {");
  assert.ok(at > 0, 'the lead changes only when uploads are on and the marker is there');
  const block = lib.slice(at, lib.indexOf('advanced = advancedEl;', at));
  assert.match(block, /advancedEl\.dataset\.fromOwn = '';/);
  assert.match(block, /advancedEl\.querySelector\('\.form-note'\)\.textContent = OWN_DATA_LEAD;/);
  assert.match(block, /history\.replaceState\(null, '', location\.hash\.replace\(\/&from=own\(\?=&\|\$\)\/, ''\)\)/);      // a flip rewrites ?section=, so a kept marker would make the address unreadable on reload
  assert.ok(lib.indexOf("'Most films start from a ready-made film. Use these if you want to bring your own spreadsheet or edit the story file directly.'") > 0, 'opening Advanced by yourself keeps today’s lead');
});

test('the welcome card: shown to a new person, gone after Not now or a finished tutorial, then only the small Tutorial link', () => {
  const fresh = loadWithStore();
  const s1 = fresh.D.startScreen({ h, catalog: CATALOG, onUse: async () => {} });
  const card = allOf(s1.el, e => 'data-welcome' in e.attrs)[0];
  const link = allOf(s1.el, e => 'data-tutorial-link' in e.attrs)[0];
  assert.ok(card && !card.hidden && link.hidden);
  assert.equal(allOf(card, e => 'data-welcome-start' in e.attrs)[0].attrs.href, '#/build/sample');
  allOf(card, e => 'data-welcome-dismiss' in e.attrs)[0].attrs.onclick();
  assert.ok(card.hidden && !link.hidden);
  assert.equal(fresh.mem.get('ryagram.tutorialCard:u-1'), 'dismissed');
  for (const v of ['dismissed', 'done']) {
    const back = loadWithStore({ 'ryagram.tutorialCard:u-1': v });
    const s = back.D.startScreen({ h, catalog: CATALOG, onUse: async () => {} });
    assert.equal(allOf(s.el, e => 'data-welcome' in e.attrs).length, 0, v);
    assert.equal(allOf(s.el, e => 'data-tutorial-link' in e.attrs)[0].hidden, false, v);
  }
  const odd = loadWithStore({ 'ryagram.tutorialCard:u-1': 'banana' });
  assert.equal(odd.card.state(), '', 'an unknown value counts as not seen');
  const fresh2 = loadWithStore();
  fresh2.card.set('banana');
  assert.equal(fresh2.mem.size, 0, 'only done or dismissed are ever written');
  fresh2.card.set('done');
  assert.equal(fresh2.mem.get('ryagram.tutorialCard:u-1'), 'done');
  const broken = { ryagramApp: { userId: 'u-1' }, localStorage: { getItem: () => { throw new Error('blocked'); }, setItem: () => { throw new Error('blocked'); } } };
  vm.runInNewContext(src, { window: broken, URLSearchParams, location: { hash: '' }, setTimeout });
  assert.equal(broken.ryagramTutorialCard.state(), '');
  assert.doesNotThrow(() => broken.ryagramTutorialCard.set('done'));
  const locked = { ryagramApp: { userId: 'u-1' } };      // a browser that refuses storage altogether: reading window.localStorage itself throws
  Object.defineProperty(locked, 'localStorage', { get() { throw new Error('SecurityError'); } });
  vm.runInNewContext(src, { window: locked, URLSearchParams, location: { hash: '' }, setTimeout });
  assert.equal(locked.ryagramTutorialCard.state(), '');
  assert.doesNotThrow(() => locked.ryagramTutorialCard.set('dismissed'));
  assert.doesNotThrow(() => locked.ryagramDescribe.startScreen({ h, catalog: CATALOG, onUse: async () => {} }));
});

test('the welcome card is kept PER ACCOUNT: a second account on the same computer is new here; nobody signed in keeps nothing', () => {
  const shows = l => allOf(l.D.startScreen({ h, catalog: CATALOG, onUse: async () => {} }).el, e => 'data-welcome' in e.attrs).length === 1;
  const a = loadWithStore();
  a.card.set('dismissed');
  assert.deepEqual([...a.mem.keys()], ['ryagram.tutorialCard:u-1']);
  assert.equal(shows(loadWithStore(Object.fromEntries(a.mem))), false, 'the same account: no card');
  const b = loadWithStore(Object.fromEntries(a.mem), 'u-2');
  assert.equal(shows(b), true, 'another account on the same computer still sees the card');
  b.card.set('done');
  assert.equal(b.mem.get('ryagram.tutorialCard:u-2'), 'done');
  assert.equal(b.mem.get('ryagram.tutorialCard:u-1'), 'dismissed', 'one account never changes another');
  assert.equal(shows(loadWithStore({ 'ryagram.tutorialCard': 'done' })), true, 'the old browser-wide key counts for nobody');
  for (const id of ['', null, 42, 'a b', 'x'.repeat(65), '../u-1']) {      // (no account object at all: below)
    const n = loadWithStore({ 'ryagram.tutorialCard:': 'done' }, id);
    assert.equal(n.card.state(), '', String(id));
    n.card.set('done');
    assert.equal(n.mem.size, 1, `nothing kept without a plain account id (${String(id).slice(0, 12)})`);
  }
  const none = { localStorage: { getItem: () => 'done', setItem: () => { throw new Error('must not write'); } } };      // no ryagramApp at all (signed-out page)
  vm.runInNewContext(src, { window: none, URLSearchParams, location: { hash: '' }, setTimeout });
  assert.equal(none.ryagramTutorialCard.state(), '');
  assert.doesNotThrow(() => none.ryagramTutorialCard.set('done'));
});

test('app-auth sets who is signed in on every render, and clears it when nobody is', () => {
  const auth = fs.readFileSync(new URL('../assets/app-auth.js', import.meta.url), 'utf8');
  assert.match(auth, /function render\(session\) \{\r?\n\s+lastSession = session;\r?\n\s+window\.ryagramApp\.userId = session\?\.user && typeof session\.user\.id === 'string' \? session\.user\.id : '';/);
});

test('builder wiring: the start screen replaces the first step when on; ready-made films only from the tutorial; the sample finishes the tutorial', () => {
  const bld = fs.readFileSync(new URL('../assets/app-builder.js', import.meta.url), 'utf8');
  const lib = fs.readFileSync(new URL('../assets/app-library.js', import.meta.url), 'utf8');
  assert.match(bld, /const describeStart = !sample && !opts\.ready && !from && describeOn\(\);/);
  assert.match(bld, /function stepDataset\(\) \{\r?\n\s+if \(describeStart\) return describeStep\(\);/);
  assert.match(bld, /if \(sample && window\.ryagramTutorialCard\) window\.ryagramTutorialCard\.set\('done'\);/);
  assert.match(bld, /describeOn\(\) \? \[' · ', h\('a', \{ href: '#\/build\/ready', 'data-ready-link': '' \}, 'Ready-made films'\)\] : null/);
  assert.match(lib, /builderOn\(\) && describeOn\(\) && hash === '#\/build\/ready'\) view = await builderUi\(\)\.builderView\(onStop, \{ ready: true \}\)/);
});

test('the start screen and Describe your film never throw on a failed invited check: no answer means no Ask your AI (CC2 sweep 12-07)', () => {
  const lib = fs.readFileSync(new URL('../assets/app-library.js', import.meta.url), 'utf8');
  assert.match(lib, /aiInvited: describeOn\(\) && startOn\(\) \? await connectAllowed\(data\)\.catch\(\(\) => false\) : false,/, 'the start screen');
  assert.match(lib, /aiInvited: async \(\) => \(startOn\(\) \? connectAllowed\(data\)\.catch\(\(\) => false\) : false\)/, 'Describe your film');
});
