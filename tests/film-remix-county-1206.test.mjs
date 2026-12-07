// "See your county" on REAL PUBLIC DATA (GEO 12-06, Ryan's 11:50 line; NEXT-WEB 131's page). The data files, the one-state-at-a-time loading, the words, and the
// must-fails. The page itself in real Chrome: tools/check-county-remix.py. The data is built by Ryagram tools/county_pack.py (film/remix/county-population.PROVENANCE.txt).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const bytes = p => fs.readFileSync(new URL(`../${p}`, import.meta.url));
const win = {};
vm.runInNewContext(read('assets/film-remix.js'), { window: win, matchMedia: undefined, setTimeout });
const R = win.ryagramFilmRemix;
const ON = { seeYourCounty: true };
const index = JSON.parse(read('film/remix/county-population.json'));
const stateFile = f => JSON.parse(read(`film/remix/county-population/${f}`));
const copy = x => JSON.parse(JSON.stringify(x));

test('THE SAMPLE PAGE: made from public data, opens to remix with the real places file; the switch decides; uploaded data never', () => {
  const page = JSON.parse(read('film/samples/county-population.json'));
  assert.equal(page.summary.uploaded_data, false);
  assert.deepEqual(copy(page.remix), { version: 1, public: true, kind: 'county', film_ref: 'county-population', places: 'county-population' });
  assert.equal(R.eligible(page, ON), true);
  assert.equal(R.eligible(page, {}), false, 'switch off: no button');
  const priv = copy(page); priv.summary.uploaded_data = true;
  assert.equal(R.eligible(priv, ON), false, 'MUST-FAIL: uploaded data never gets the button');
  for (const s of page.summary.datasets[0].sources) assert.match(s.license, /^U\.S\. Government work, public domain/);
  assert.match(read('assets/ryagram-config.js'), /seeYourCounty:\s*true/, 'the shipped switch is ON (Ryan\'s yes, G3)');
});

test('THE DATA: every file is the one the provenance names (sha256), the index lists exactly the state files, and each passes the page\'s own check', () => {
  const prov = read('film/remix/county-population.PROVENANCE.txt');
  const sums = [...prov.matchAll(/^\s+([0-9a-f]{64}) \*(\S+)$/gm)].map(m => [m[2], m[1]]);
  const onDisk = ['county-population.json', ...fs.readdirSync(new URL('../film/remix/county-population/', import.meta.url)).map(f => `county-population/${f}`)].sort();
  assert.deepEqual(sums.map(s => s[0]).sort(), onDisk, 'the provenance lists every file, and only those');
  for (const [f, sum] of sums) assert.equal(crypto.createHash('sha256').update(bytes(`film/remix/${f}`)).digest('hex'), sum, f);
  assert.equal(index.per_state, true);
  assert.equal(index.label, 'Observed');
  assert.deepEqual(copy(index.measure), { label: 'Population', unit: 'people' });
  assert.equal(index.years.length, 56);
  assert.deepEqual(index.states.map(s => `county-population/${s.file}`).sort(), onDisk.filter(f => f !== 'county-population.json'));
  assert.equal(index.states.length, 51, '50 states and DC');
  let areas = 0;
  for (const s of index.states) {
    const p = stateFile(s.file);
    assert.equal(R.packOk(p, index.years), true, s.file);
    assert.equal(p.state, s.state); assert.equal(p.areas.length, s.areas);
    areas += p.areas.length;
  }
  assert.equal(areas, 3117);
});

test('THE NUMBERS: two counties and a whole state equal BEA\'s own rows; a year BEA does not publish stays a gap', () => {
  const oh = stateFile('oh.json'), tx = stateFile('tx.json');
  const mont = R.placeOf(oh, '113'), harris = R.placeOf(tx, '201'), ohio = R.placeOf(oh, '000');
  assert.deepEqual([mont.pop[0], mont.pop[55]], [601509, 537443]);
  assert.deepEqual([harris.pop[0], harris.pop[55]], [1709436, 5009302]);
  assert.deepEqual([ohio.pop[0], ohio.pop[55]], [10563000, 11883304]);
  assert.equal(ohio.members.length, Object.keys(oh.shapes).length, 'the whole state lights every county');
  assert.equal(R.lineFor(mont, index.years, index.measure, index.label), 'Montgomery, OH: population 537,443 people in 2024, 601,509 in 1969 (Observed).');
  const az = stateFile('az.json'), lapaz = R.placeOf(az, '012');
  assert.equal(lapaz.pop[0], null, 'La Paz, AZ: BEA publishes no 1969 figure, so it is a gap, never 0');
  assert.match(R.lineFor(lapaz, index.years, index.measure, index.label), /in 1983 \(Observed\)\.$/, 'the words start at the first published year');
});

test('A SHARED FIGURE IS SAID: a BEA combination area lights every member and the words say one figure covers them all', () => {
  const va = stateFile('va.json'), alb = R.placeOf(va, '901');
  assert.deepEqual(copy(alb.members), ['51003', '51540']);
  assert.match(R.lineFor(alb, index.years, index.measure, index.label), /one figure for this whole area, so all of it is lit\.$/);
});

test('WHAT IS LEFT OUT IS SAID: Connecticut\'s 2024-only planning regions are not listed, with the reason', () => {
  const ct = stateFile('ct.json');
  assert.equal(ct.areas.length, 8);
  assert.equal(ct.left_out.length, 9);
  for (const x of ct.left_out) assert.match(x.why, /fewer than 10/);
});

test('MUST-FAIL: a state file is only ever fetched by a plain two-letter name from this site', () => {
  assert.equal(R.stateUrl('county-population', 'oh.json'), '/film/remix/county-population/oh.json');
  for (const f of ['../oh.json', 'OH.json', 'oh.js', 'ohio.json', 'o.json', 'oh.json?x=1', 'https://evil.example/oh.json', '', null]) assert.equal(R.stateUrl('county-population', f), null, String(f));
  for (const p of ['../x', 'a/b', 'https://x', '']) assert.equal(R.stateUrl(p, 'oh.json'), null, p);
});

test('MUST-FAIL: the page refuses a state file it should not draw', () => {
  const good = stateFile('ri.json');
  assert.equal(R.packOk(good, index.years), true);
  const cases = {
    'a series one year short': p => { p.areas[0].pop.pop(); },
    'a negative count': p => { p.areas[0].pop[3] = -1; },
    'a count as text': p => { p.areas[0].pop[3] = '1000'; },
    'a member with no outline': p => { p.areas[0].members.push('44999'); },
    'a bad area id': p => { p.areas[0].id = '44x01'; },
    'the state series wrong length': p => { p.state_pop = p.state_pop.slice(1); },
    'no outlines': p => { delete p.shapes; },
  };
  for (const [what, f] of Object.entries(cases)) { const p = copy(good); f(p); assert.equal(R.packOk(p, index.years), false, what); }
});

test('MUST-FAIL: the remix request still carries only the film and the place, for the whole state too', () => {
  const page = JSON.parse(read('film/samples/county-population.json'));
  assert.deepEqual(copy(R.buildSpec(page, { state_fips: '39', county_fips: '113' })), { v: 1, film_ref: 'county-population', state_fips: '39', county_fips: '113' });
  assert.deepEqual(copy(R.buildSpec(page, { state_fips: '39', county_fips: '000' })), { v: 1, film_ref: 'county-population', state_fips: '39', county_fips: '000' });
});

test('THE CODE: no address off this site, and the practice path is still WEB\'s', () => {
  const code = read('assets/film-remix.js').replace(/\/\/.*$/gm, '');
  assert.ok(!/https?:\/\//.test(code), 'no full address in the remix code');
  assert.match(code, /function frame\(ctx, w, h, data, years, i\)/);
  const practice = JSON.parse(read('film/remix/interstate-practice.json'));
  assert.equal(practice.practice, true);
  assert.equal(practice.per_state, undefined, 'the practice file keeps the old one-file shape');
});
