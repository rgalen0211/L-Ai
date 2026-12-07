// Must-fail faults for the Beta feedback control's closed parts list (assets/beta-feedback.js PARTS, changed by 07e938d3 to add karaoke and community for BUILDER b690ab9a),
// checked by tests/beta-feedback-1129.test.mjs. BUILDER 12-07, closes the assets/beta-feedback.js row of CC2's 05:59 gaps table. Run ALONE, on a clean committed tree: node tests/beta_feedback_parts_mutants.mjs
// Each fault is planted in one file (matched with CRLF read as LF, written back in the file's own line ending), the test file is run, and the file is put back byte for byte.
// A fault counts as CAUGHT only when the run fails AND the named test is among the failures (a crash or an unrelated failure is "ran badly", not a catch).
// The baseline (no fault) must pass first. Nothing here touches the network.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const P = f => path.join(root, f);
const FB = 'assets/beta-feedback.js';

const MUTANTS = [
  ["karaoke dropped from the parts", FB, "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke', 'community'];", "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'community'];", "CHOICES"],
  ["community dropped from the parts", FB, "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke', 'community'];", "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke'];", "CHOICES"],
  ["karaoke and community swapped", FB, "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke', 'community'];", "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'community', 'karaoke'];", "CHOICES"],
  ["an extra part the server does not know", FB, "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke', 'community'];", "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke', 'community', 'bowling'];", "CHOICES"],
  ["karaoke spelt as its label", FB, "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke', 'community'];", "'compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'Karaoke', 'community'];", "CHOICES"],
  ["a part not on the list is accepted", FB, "!PARTS.includes(s.part) || ", "", "SUBJECT"],
];

const readKeep = f => { const b = fs.readFileSync(P(f)); return { b, crlf: b.includes('\r\n'), t: b.toString('utf8').replace(/\r\n/g, '\n') }; };
const run = () => {
  const r = spawnSync(process.execPath, ['--test', 'tests/beta-feedback-1129.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, HTTP_PROXY: 'http://127.0.0.1:9', HTTPS_PROXY: 'http://127.0.0.1:9', NO_PROXY: '127.0.0.1,localhost' }, timeout: 120000 });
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
