// Must-fail proof for the new user's path through the connector (CONNECT 12-23): each fault breaks ONE rule of the short path and tests/connect-first-film.test.mjs MUST fail.
// Faults are planted in a scratch copy (.mut-firstfilm/), never in the real files.
// Run:  node tests/connect_first_film_mutants.mjs
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-firstfilm');
const D = 'supabase/functions/connect-core/';
const INTAKE = D + 'intake.ts', TOOLS = D + 'tools.ts';

// a run that was killed for hanging proves nothing: the whole runner stops
const noHang = (r) => { if (r.error || r.signal) { console.log(`A RUN DID NOT FINISH (nothing proved): ${r.error?.message ?? r.signal}`); process.exit(2); } return r; };

const MUTANTS = [
  ['a topic no longer answers the dataset', TOOLS, 'inferKind(rest) === "data_film" ? matchDataset(rest.dataset, rest.scale) : undefined', 'undefined'],
  ['the scale is asked although the data says it', TOOLS, 'if (rest.scale === undefined) rest.scale = scaleOfGeography(', 'if (false) rest.scale = scaleOfGeography('],
  ['the place is asked for a catalog dataset', INTAKE, 'if (cat === undefined && k.place === undefined) {', 'if (k.place === undefined) {'],
  ['the years are asked for a catalog dataset', INTAKE, 'if (cat === undefined && k.years === undefined) {', 'if (k.years === undefined) {'],
  ['a county subject is matched to state data', INTAKE, '|| (level !== undefined && level !== hit.scale)', ''],
  ['a word inside a longer subject is enough', INTAKE, 'TOPICS.find((t) => t.words.includes(bare))', 'TOPICS.find((t) => t.words.some((x) => bare.includes(x)))'],
  ['the permits map starts before its checks pass', INTAKE, 'start = w.floor !== null && from < w.floor ? w.floor : from; end = to;', 'start = from; end = to;'],
  ['the person is not told what will be used', INTAKE, 'lines.push(`Tell the person: ${offers ? `${s.plan} ` : ""}${recommendSentence(', 'lines.push(`Tell the person: ${recommendSentence('],
  ['the story is not handed over', INTAKE, 'if (s.story) lines.push(`Story: ${JSON.stringify(s.story)}`);', ''],
  ['the prism map is offered again', INTAKE, 'const buildable = (p: Picture): boolean => p !== "prism_map" && p !== "paired";', 'const buildable = (p: Picture): boolean => p !== "paired";'],
  ['a view this data cannot be drawn as is offered', INTAKE, 'buildable(p) && (p === rec.view || rec.others.includes(p))', 'buildable(p)'],
  ['a view this data cannot be drawn as is accepted', INTAKE, 'if (datasetViews && k.picture !== "prism_map" &&', 'if (false && k.picture !== "prism_map" &&'],
  ['a new project is warned about old sheets', TOOLS, '${pv.view.jobs.length ? " Earlier sheets and previews no longer match." : ""}', ' Earlier sheets and previews no longer match.'],
  ['the sheet does not lead on to the preview', TOOLS, 'if (j.state === "complete" && j.job_type === "contact_sheet") text +=', 'if (false) text +='],
];

const run = (cwd) => noHang(spawnSync(process.execPath, ['--test', '--test-timeout=60000', path.join('tests', 'connect-first-film.test.mjs')], { encoding: 'utf8', cwd, timeout: 200000, killSignal: 'SIGKILL' }));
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
