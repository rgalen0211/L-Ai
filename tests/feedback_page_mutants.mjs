// Must-fail faults for the Beta feedback page (tests/feedback-page.test.mjs). Run ALONE, on a clean committed tree: node tests/feedback_page_mutants.mjs
// Each fault is planted in one file (matched with CRLF read as LF, written back in the file's own line ending), the test file is run, and the file is put back byte for byte.
// A fault counts as CAUGHT only when the run fails AND the named test is among the failures (a crash or an unrelated failure is "ran badly", not a catch).
// The baseline (no fault) must pass first. Nothing here touches the network: the test runs the guided-builder function in-process.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const root = path.resolve(new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const P = f => path.join(root, f);
const FP = 'assets/app-feedback-page.js', LIB = 'assets/app-library.js', HTML = 'app/index.html';

const MUTANTS = [
  ['a label that is not the server\'s', FP, "data_films: 'Data films'", "data_films: 'Data movies'", 'THE PARTS'],
  ['an extra part the server does not know', FP, "zoom_map: 'The zoom map' };", "zoom_map: 'The zoom map', karaoke: 'Karaoke' };", 'THE PARTS'],
  ['parts shown while the switch is off', FP, 'const parts = () => (on() ? window.ryagramBetaFeedback.PARTS', 'const parts = () => (true ? window.ryagramBetaFeedback.PARTS', 'THE SWITCH'],
  ['the account link shown while off', FP, '    if (!on()) return null;\n    return h(\'section\'', '    return h(\'section\'', 'THE SWITCH'],
  ['the route not behind the switch', LIB, 'window.ryagramFeedbackPage && window.ryagramFeedbackPage.on() && hash === window.ryagramFeedbackPage.HASH', 'window.ryagramFeedbackPage && hash === window.ryagramFeedbackPage.HASH', 'THE SWITCH'],
  ['the control mounted before init', LIB, '{ window.ryagramBetaFeedback.init({ h, data }); view = window.ryagramFeedbackPage.view({ h }); }', '{ view = window.ryagramFeedbackPage.view({ h }); }', 'THE SWITCH'],
  ['a typed part not on the list mounts', FP, "const part = parts().includes(pick.value) ? pick.value : '';", 'const part = pick.value;', 'THE PAGE'],
  ['the old control kept beside the new', FP, 'holder.replaceChildren(control ||', 'holder.append(control ||', 'THE PAGE'],
  ['a subject sent with general feedback', FP, "F.mount({ part, subject_kind: 'none', subject_id: null })", "F.mount({ part, subject_kind: 'project', subject_id: 'page' })", 'SENDING'],
  ['the page loads after the library', HTML, '<script src="/assets/app-feedback-page.js?v=20261206fb1"></script>\n', '', 'LOADING'],
  ['an exclamation mark in the words', FP, "heading: 'Beta feedback',", "heading: 'Beta feedback!',", 'WORDS'],
];

const readKeep = f => { const b = fs.readFileSync(P(f)); return { b, crlf: b.includes('\r\n'), t: b.toString('utf8').replace(/\r\n/g, '\n') }; };
const run = () => {
  const r = spawnSync(process.execPath, ['--test', 'tests/feedback-page.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, HTTP_PROXY: 'http://127.0.0.1:9', HTTPS_PROXY: 'http://127.0.0.1:9', NO_PROXY: '127.0.0.1,localhost' }, timeout: 120000 });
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
