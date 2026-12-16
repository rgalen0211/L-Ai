// Must-fail proof for "See your county" (assets/film-remix.js, GEO 12-06) over tests/film-remix.test.mjs + tests/film-remix-county-1206.test.mjs:
// each mutant breaks ONE thing in a scratch copy and the tests must then FAIL. Baseline first. Written by GAMES 12-07 for CC2's sweep (changed code no runner named).
// A fault the node tests miss is then run through the page check tools/check-county-remix.py (a real page in headless Chrome; set RYAGRAM_TEST_CHROME
// to the headless shell, the installed Chrome crashes at start on this PC). --no-browser skips it and says so.
// Run: node tests/film_remix_mutants.mjs [--no-browser]
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-fr');
const SUITES = ['film-remix.test.mjs', 'film-remix-county-1206.test.mjs', 'film-remix-behaviour-1207.test.mjs', 'film-remix-compare-1215.test.mjs'];
const FR = 'assets/film-remix.js';
const mutants = [
  // the privacy gate: a film made from a customer's own data never gets the button
  ['a film with no uploaded_data answer counts as public', FR, 'if (s.uploaded_data !== false) return false;', 'if (s.uploaded_data === true) return false;'],
  ['the switch is ignored', FR, 'if (!cfg || cfg.seeYourCounty !== true) return false;', 'if (!cfg) return false;'],
  ['a remix not marked public passes', FR, "r.public !== true || ", ''],
  ['the request carries more than the reference and the place', FR, 'return { v: 1, film_ref: r.film_ref, state_fips: place.state_fips, county_fips: place.county_fips };', 'return { ...place, v: 1, film_ref: r.film_ref, state_fips: place.state_fips, county_fips: place.county_fips };'],
  ['a county code of any shape is sent', FR, "!FIPS3.test(place.county_fips || '')) return null;", '!place.county_fips) return null;'],
  // the state file: a fixed public file next to the page, checked before anything is drawn
  ['a state file of any name is fetched', FR, "REF.test(places || '') && STATE_FILE.test(file || '') ?", "REF.test(places || '') ?"],
  ['a negative count is accepted', FR, 'isFinite(v) && v >= 0);', 'isFinite(v));'],
  ['a series of the wrong length is accepted', FR, 'a.pop.length === years.length && a.pop.every(isCount)', 'a.pop.every(isCount)'],
  ['a place with no outline is accepted', FR, "\n        && Array.isArray(a.members) && a.members.length > 0 && a.members.every(m => Array.isArray(pack.shapes[m])));", ');'],
  ['the state total is not checked', FR, "if (!Array.isArray(pack.state_pop) || pack.state_pop.length !== years.length || !pack.state_pop.every(isCount)) return false;", ''],
  // the words: gaps stay gaps, nothing invented
  ['the first and last years count unpublished years', FR, '.filter(([, v]) => v !== null);', '.filter(() => true);'],
  ['an area the source publishes as one is not said', FR, " The source publishes one figure for this whole area, so all of it is lit.", ''],
  ['the whole state is not a choice', FR, "if (countyFips === '000') return {", "if (countyFips === 'all') return {"],
  ['the state name keeps its two-letter tail', FR, "String(n).replace(/,\\s*[A-Z]{2}$/, '')", 'String(n)'],
  // the page: a stale pick, the wrong state, text as HTML, the source line
  ['the source line is not shown', FR, 'src.textContent = state.places.source_line; src.hidden = false;', 'src.hidden = false;'],
  // GAMES' 7 NOT_COVERED faults, covered since GEO 12-07 by tests/film-remix-behaviour-1207.test.mjs (fake DOM, fetch, timers and canvas)
  ['a year that is not published is said as 0', FR, "v === null || v === undefined ? 'not published'", "v === null || v === undefined ? '0'"],
  ['a slow state file overwrites the newer pick', FR, 'if (stateSel.value !== want) return;', ''],
  ['a file for another state is drawn', FR, ' || pack.state !== want) throw', ') throw'],
  ['the left-out list goes in as HTML', FR, 'left.textContent = `Not in the list:', 'left.innerHTML = `Not in the list:'],
  ['the old animation keeps drawing after a new pick', FR, 'if (state.run !== run) return; ', ''],
  ['reduced motion is ignored', FR, 'let i = still ? n - 1 : 0;', 'let i = 0;'],
  ['a gap year is drawn through', FR, 'if (v === null) { pen = false; continue; }', 'if (v === null) { continue; }'],
  // Geo Zoom compare (GEO 12-15): tests/film-remix-compare-1215.test.mjs
  ['compare: a truthy switch counts as on', FR, 'cfg.zoomCompare === true', '!!cfg.zoomCompare'],
  ['compare: shown with the switch off', FR, 'cmpBtn.hidden = !(cmpOn && !place.whole);', 'cmpBtn.hidden = place.whole;'],
  ['compare: offered for the whole state', FR, 'cmpBtn.hidden = !(cmpOn && !place.whole);', 'cmpBtn.hidden = !cmpOn;'],
  ['compare: the nation is a partial sum', FR, "packs.every(p => p && Array.isArray(p.state_pop) && typeof p.state_pop[i] === 'number')", 'packs.length'],
  ['compare: the nation is named United States', FR, "nation: (n, dc) => `The ${n} states${dc ? ' and DC' : ''}`,", "nation: () => 'United States',"],
  ['compare: the change spans years one of the three lacks', FR, 'const ok = i => series.every(v => typeof v[i] === \'number\' && v[i] > 0);', 'const ok = i => typeof series[0][i] === \'number\' && series[0][i] > 0;'],
  ['compare: the share is of the nation', FR, 'share: shareOf(place.pop[i], statePop[i])', 'share: shareOf(place.pop[i], nation[i])'],
  ['compare: a state file that names another state is used', FR, " || p.state !== e.state) throw new Error('shape');", ") throw new Error('shape');"],
  ['compare: a late arrival is drawn under the new place', FR, 'if (state.shown !== shown) return;', ''],
  ['compare: a state that fails to load is left out of the total', FR, "const p = url && await fetchJson(url);\n          if (!p || !packOk(p, years) || p.state !== e.state) throw new Error('shape');",
    "const p = url && await fetchJson(url).catch(() => null);\n          if (p && (!packOk(p, years) || p.state !== e.state)) throw new Error('shape');"],
  ['compare: a new state keeps the old comparison', FR, "      endCompare(); cmpBtn.hidden = true; state.shown = null;\n", ''],
];

// NOT COVERED: faults no test catches, kept out of the run so the gap stays visible. Empty since GEO 12-07: GAMES' seven are in `mutants` above.
export const NOT_COVERED = [
];

const noBrowser = process.argv.includes('--no-browser');
function node(cwd) {
  return spawnSync(process.execPath, ['--test', ...SUITES.map((s) => path.join('tests', s))], { encoding: 'utf8', cwd }).status;
}
function page(cwd) {
  const r = spawnSync('py', ['-I', path.join('tools', 'check-county-remix.py')], { encoding: 'utf8', cwd, env: { ...process.env }, timeout: 300000, killSignal: 'SIGKILL' });
  return r.error ? 1 : r.status;
}
// 0 = every check passes; otherwise the lane that failed
function run(cwd) {
  if (node(cwd)) return 'node';
  if (!noBrowser && page(cwd)) return 'page';
  return 0;
}
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(scratch, { recursive: true });
  for (const d of ['tests', 'assets', 'film', 'tools']) fs.cpSync(path.join(root, d), path.join(scratch, d), { recursive: true });
  for (const f of ['.gitattributes', 'package.json']) if (fs.existsSync(path.join(root, f))) fs.copyFileSync(path.join(root, f), path.join(scratch, f));
}
fresh();
const base = run(scratch);
if (base) { console.log('BASELINE FAILS (nothing proved)'); fs.rmSync(scratch, { recursive: true, force: true }); process.exit(2); }
console.log(noBrowser ? 'baseline passes (node only: --no-browser, the page check is NOT run)' : 'baseline passes (node tests and the page check)');
let missed = 0;
for (const [name, file, from, to] of mutants) {
  fresh();
  const target = path.join(scratch, file);
  const src = fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n');
  const n = src.split(from).length - 1;
  if (n !== 1) { console.log(`BROKEN MUTANT (text found ${n} times, needs 1): ${name}`); missed++; continue; }
  fs.writeFileSync(target, src.replace(from, () => to));
  const lane = run(scratch), caught = lane !== 0;
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}${caught ? ` (by ${lane})` : ''}`);
  if (!caught) missed++;
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) not caught` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
