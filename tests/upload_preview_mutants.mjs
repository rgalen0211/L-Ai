// Must-fail faults for the upload preview (tests/upload-preview.test.mjs). Run ALONE, on a clean committed tree: node tests/upload_preview_mutants.mjs
// Each fault is planted in one file (matched with CRLF read as LF, written back in the file's own line ending), the test file is run, and the file is put back byte for byte.
// A fault counts as CAUGHT only when the run fails AND the named test is among the failures (a crash or an unrelated failure is "ran badly", not a catch).
// The baseline (no fault) must pass first. Nothing here touches the network.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const P = f => path.join(root, f);
const PV = 'assets/app-upload-preview.js', L = 'assets/app-library.js', HTML = 'app/index.html';

const MUTANTS = [
  ['more than 5 rows', PV, "const MAX_ROWS = 5,", "const MAX_ROWS = 50,", 'the first rows'],
  ['value columns not by their name', PV, "(mapping.measure_names && mapping.measure_names[String(i)]) || ", "", 'the first rows'],
  ['monthly still says Year', PV, "mapping.cadence === 'monthly' ? 'Month' : 'Year'", "'Year'", 'the first rows'],
  ['out-of-range column read', PV, ".filter(i => okIndex(i, width)).slice(0, 8)", ".slice(0, 8)", 'nothing honest to show'],
  ['table with no place chosen', PV, "if (!okIndex(mapping.place_index, width) || !okIndex(mapping.period_index, width)) return null;", "", 'nothing honest to show'],
  ['old report gets an empty box', PV, "if (!report || !Array.isArray(report.preview) || !report.preview.length) return null;", "if (!report) return null;", 'nothing honest to show'],
  ['no redraw', PV, "    function redraw() {\n", "    function redraw() { if (holder.kids && holder.kids.length) return;\n", 'the box redraws'],
  ['unmatched line dropped', PV, "      if (r.unmatched) kids.push(", "      if (false) kids.push(", 'the box redraws'],
  ['unmatched says state for counties', PV, "geography === 'us_counties' ? 'a county' : 'a state'", "'a state'", 'the unmatched line'],
  ['cells not cleaned', PV, ".replace(/\\s+/g, ' ').trim().slice(0, MAX_CELL);", ".slice(0, 999);", 'odd cells'],
  ['preview shown with the switch off', L, "const pv = describeOn() && window.ryagramUploadPreview ?", "const pv = window.ryagramUploadPreview ?", 'wiring'],
  ['no redraw on change', L, "onchange: () => { if (pv) pv.redraw(); }, oninput", "oninput", 'wiring'],
  ["rate not divided by population", PV, "(v / p * per)", "(v * per)", "rates:"],
  ["zero population divided", PV, "if (!(p > 0)) return 'left out: no usable population';", "if (Number.isNaN(p)) return 'left out: no usable population';", "rates:"],
  ["rate label missing", PV, "`${name(i)} ${perWords(rate)}`", "name(i)", "rates:"],
  ["absent per is not 100,000", PV, "PERS.some(p => p[0] === mapping.per) ? mapping.per : 100000", "PERS.some(p => p[0] === mapping.per) ? mapping.per : 1", "rates:"],
  ["population allowed as a ticked value", PV, "if (okIndex(i, width) && Array.isArray(mapping.value_indexes) && mapping.value_indexes.includes(i)) return", "if (false) return", "the rate rules"],
  ["population on the place or state", PV, "if (!okIndex(i, width) || used.includes(i)) return", "if (!okIndex(i, width)) return", "the rate rules"],
  ["any per accepted", PV, "if (!PERS.some(p => p[0] === mapping.per)) return 'Choose how to show the rate.';", "", "the rate rules"],
  ["rate keys sent with no population", PV, "if (!rateOn(mapping)) return cleaned;", "", "the rate rules"],
  ["None keeps the keys", PV, "if (pop.value === '') { delete mapping.population_index; delete mapping.per; }", "if (pop.value === '') { mapping.population_index = null; }", "the population choice"],
  ["Show as always shown", PV, "function showPer() { perField.hidden = !rateOn(mapping); }", "function showPer() { perField.hidden = false; }", "the population choice"],
  ["a rate sentence the page hides", PV, "Untick it under Columns of values.", "Untick that column.", "every rate sentence"],
  ["rate not asked before saving", L, "          if (pv) { const rp = window.ryagramUploadPreview.rateProblem(mapping, report); if (rp) return showError(note, new Error(rp)); }\n", "", "wiring: the rate"],
  ["rate keys sent with the switch off", L, "function sent() { return pv ? window.ryagramUploadPreview.withRate(U.clean(mapping), mapping) : U.clean(mapping); }", "function sent() { return window.ryagramUploadPreview.withRate(U.clean(mapping), mapping); }", "wiring: the rate"],
];

const readKeep = f => { const b = fs.readFileSync(P(f)); return { b, crlf: b.includes('\r\n'), t: b.toString('utf8').replace(/\r\n/g, '\n') }; };
const run = () => {
  const r = spawnSync(process.execPath, ['--test', 'tests/upload-preview.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, HTTP_PROXY: 'http://127.0.0.1:9', HTTPS_PROXY: 'http://127.0.0.1:9', NO_PROXY: '127.0.0.1,localhost' }, timeout: 120000 });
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
