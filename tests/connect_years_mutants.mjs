// Must-fail proof for the years a person asks for (CONNECT 12-23, CC2's review): each fault breaks ONE rule and tests/connect-years-1223.test.mjs MUST fail. Faults are planted in a scratch
// copy (.mut-years/), never in the real files.
// Run:  node tests/connect_years_mutants.mjs
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-years');
const D = 'supabase/functions/connect-core/';
const INTAKE = D + 'intake.ts', TOOLS = D + 'tools.ts', FIELDS = D + 'view_fields.ts', SHARED = 'supabase/functions/_shared/templates.ts';

// a run that was killed for hanging proves nothing: the whole runner stops
const noHang = (r) => { if (r.error || r.signal) { console.log(`A RUN DID NOT FINISH (nothing proved): ${r.error?.message ?? r.signal}`); process.exit(2); } return r; };

const MUTANTS = [
  ['the catalog window is taken for the data years', INTAKE, 'const from = Number((p?.from ?? d.start).slice(0, 4));', 'const from = Number(d.start.slice(0, 4));'],
  ['a series still going runs into the unfinished year', INTAKE, 'open ? now.getUTCFullYear() - 1', 'open ? now.getUTCFullYear()'],
  ['years before the data are built', INTAKE, 'const lo = Math.max(first, has.from), hi', 'const lo = first, hi'],
  ['years after the data are built', INTAKE, 'hi = Math.min(last, has.to);', 'hi = last;'],
  ['the narrowing is not said', INTAKE, 'if (lo !== first || hi !== last) note =', 'if (false) note ='],
  ['the answer says the years you asked for', INTAKE, '${when.years}; ${code', '${k.years !== undefined ? "the years you asked for" : when.years}; ${code'],
  ['years outside the data still build', INTAKE, 'if (when.outside === "data") return askYears(', 'if (false) return askYears('],
  ['unreadable words are guessed', INTAKE, 'if (k.years !== undefined && parseYears(k.years) === null) {', 'if (false) {'],
  ['the years count as answered while they are asked again', INTAKE, 'known: known.filter((x) => x !== "years"), ask: "Which first', 'ask: "Which first'],
  ['the re-ask lets something be built', INTAKE, 'then: "Build nothing yet. Pass years as', 'then: "Pass years as'],
  ['all years is not understood', INTAKE, 'return { from: null, to: null };', 'return null;'],
  ['since stops at the template end', INTAKE, 'last = p.to ?? has.to;', 'last = p.to ?? Number(end.slice(0, 4));'],
  ['a hand-saved story outside the data is not mentioned', TOOLS, 'Number(c.start.slice(0, 4)) < has.from || Number(c.end.slice(0, 4)) > latest', 'false'],
  ['this year counts as outside a series still going', TOOLS, 'has.open ? new Date().getUTCFullYear() : has.to', 'has.to'],
];

const run = (cwd) => noHang(spawnSync(process.execPath, ['--test', '--test-timeout=60000', path.join('tests', 'connect-years-1223.test.mjs')], { encoding: 'utf8', cwd, timeout: 200000, killSignal: 'SIGKILL' }));
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  for (const d of ['supabase/functions', 'tests']) fs.cpSync(path.join(root, d), path.join(scratch, d), { recursive: true });
  if (fs.existsSync(path.join(root, 'package.json'))) fs.copyFileSync(path.join(root, 'package.json'), path.join(scratch, 'package.json'));
}

fresh();
if (run(scratch).status !== 0) { console.log('BASELINE FAILS (nothing proved)'); process.exit(2); }
console.log('baseline passes');
let missed = 0, total = 0;
for (const [name, file, from, to] of MUTANTS) {
  total++;
  fresh();
  const p = path.join(scratch, file);
  const text = fs.readFileSync(p, 'utf8').replace(/\r\n/g, '\n');
  if (text.split(from).length !== 2) { console.log(`BROKEN MUTANT (text found ${text.split(from).length - 1} times, need 1): ${name}`); missed++; continue; }
  fs.writeFileSync(p, text.replace(from, () => to));
  if (run(scratch).status === 0) { console.log(`NOT CAUGHT: ${name}`); missed++; } else console.log(`caught  ${name}`);
}
fs.rmSync(scratch, { recursive: true, force: true });

console.log(missed ? `${missed} mutant(s) not caught or broken` : `all ${total} mutants caught`);
process.exit(missed ? 1 : 0);
