// Must-fail faults for the Describe-your-film matcher (tests/describe-film.test.mjs). Run ALONE, on a clean committed tree: node tests/describe_film_mutants.mjs
// Each fault is planted in one file (matched with CRLF read as LF, written back in the file's own line ending), the test file is run, and the file is put back byte for byte.
// A fault counts as CAUGHT only when the run fails AND the named test is among the failures (a crash or an unrelated failure is "ran badly", not a catch).
// The baseline (no fault) must pass first. Nothing here touches the network.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const P = f => path.join(root, f);
const D = 'assets/app-describe.js';

const MUTANTS = [
  ['switch always on', D, "featureOn('describeFilm') === true", "featureOn('describeFilm') !== undefined", 'OFF unless'],
  ['no synonym for murder', D, "    murder: ['homicide', 'death'], murders", "    murders", 'murder is matched'],
  ['a match that misses the place is hidden', D, "      scored.push({", "      if (!place.ok) continue;\n      scored.push({", 'a match that does not fit the place'],
  ['silent swap: closest becomes a match', D, "    let closest = [];", "    if (!scored.length && list.length) scored.push({ dataset: list[0], matched: [], fits: true, notCovered: [], score: 0 });\n    let closest = [];", "Ryan's test case"],
  ['closest loses its label', D, "note: 'It is not the same thing.'", "note: ''", "Ryan's test case"],
  ['closest ignores the place', D, "closest = list.filter(d => placeFit(d, ask.place).ok && yearFit", "closest = list.filter(d => yearFit", "Ryan's test case"],
  ['years quietly clipped (no start note)', D, "    if (ok && f && a && f < a) notes.push(`Starts in ${a}, after your first year.`);\n", "", 'years outside the data'],
  ['years outside the data still fit', D, "if (f && b && f > b) { ok = false;", "if (f && b && f > b) {", 'years outside the data'],
  ['fitting matches not first', D, "(y.fits - x.fits) || ", "", 'fitting matches come before'],
  ['per-dot pace said to be built', D, "'Seconds per dot is not built yet. We offer seconds per year.'", "'Done.'", "what Ryan's sentence asks"],
  ['dot value not read', D, "if (dot) out.dotValue", "if (false) out.dotValue", "what Ryan's sentence asks"],
  ['numbers count as topic words', D, " && !/^\\d+$/.test(w)", "", "Ryan's test case"],  // '1 dot = 20' would match 'per 1,000' in a title
  ['state data passes a county pick', D, "if (LEVELS.indexOf(lv) < LEVELS.indexOf(place))", "if (LEVELS.indexOf(lv) < LEVELS.indexOf(place) - 1)", 'a match that does not fit the place'],
  ['county read as state', D, "if (/county|counties/.test(g)) return 'county';\n", "", 'place levels'],
  ['why-it-matched dropped', D, "matched: hits.map(t => t.word)", "matched: []", 'a plain description'],
];

const readKeep = f => { const b = fs.readFileSync(P(f)); return { b, crlf: b.includes('\r\n'), t: b.toString('utf8').replace(/\r\n/g, '\n') }; };
const run = () => {
  const r = spawnSync(process.execPath, ['--test', 'tests/describe-film.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, HTTP_PROXY: 'http://127.0.0.1:9', HTTPS_PROXY: 'http://127.0.0.1:9', NO_PROXY: '127.0.0.1,localhost' }, timeout: 120000 });
  const out = (r.stdout || '') + (r.stderr || '');
  const failed = [...out.matchAll(/^✖ (.+?) \(\d/gm)].map(m => m[1]);
  return { code: r.status, failed, pass: /^ℹ pass (\d+)/m.exec(out)?.[1], fail: /^ℹ fail (\d+)/m.exec(out)?.[1] };
};

const base = run();
if (base.code !== 0) { console.log(`REFUSING: the baseline does not pass (rc ${base.code}, fail ${base.fail}): ${base.failed.join(' | ')}`); process.exit(2); }
console.log(`baseline: pass ${base.pass}, fail ${base.fail}`);

let caught = 0, ranBadly = 0;
for (const [name, file, from, to, want] of MUTANTS) {
  const keep = readKeep(file);
  const n = keep.t.split(from).length - 1;
  if (n !== 1) { console.log(`RAN BADLY  ${name}: the pattern is found ${n} times in ${file}`); ranBadly++; continue; }
  const t = keep.t.replace(from, to);
  try {
    fs.writeFileSync(P(file), keep.crlf ? t.replace(/\n/g, '\r\n') : t);
    const r = run();
    const hit = r.code !== 0 && r.failed.some(x => x.startsWith(want));
    if (hit) { caught++; console.log(`CAUGHT     ${name} (by ${want})`); }
    else if (r.code !== 0) { ranBadly++; console.log(`RAN BADLY  ${name}: failed, but not ${want}: ${r.failed.join(' | ')}`); }
    else console.log(`MISSED     ${name}`);
  } finally { fs.writeFileSync(P(file), keep.b); }
  if (!fs.readFileSync(P(file)).equals(keep.b)) { console.log(`STOP: ${file} was not put back`); process.exit(3); }
}
console.log(`${caught} of ${MUTANTS.length} caught${ranBadly ? `, ${ranBadly} ran badly` : ''}`);
process.exit(caught === MUTANTS.length ? 0 : 1);
