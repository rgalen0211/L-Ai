// Must-fail proof for tests/film-page-remix.test.mjs (the county block on published films): each mutant breaks ONE thing in a scratch copy and the suite must then FAIL.
// A baseline run on the unbroken copy must PASS first, and every mutant's text must occur EXACTLY once. Run:  node tests/film_page_remix_mutants.mjs   (one runner at a time, alone; TEMP on D:)
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const noHang = (r) => { if (r.error || /test timed out after/.test(String(r.stdout) + String(r.stderr))) throw new Error('HUNG: the suite did not end in 5 minutes'); return r; };

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(root, '.mut-filmpageremix');
const SUITES = ['film-page-remix.test.mjs', 'film-page.test.mjs'];
const R = 'supabase/functions/film-page/remix.ts', P = 'supabase/functions/film-page/page.ts';
const mutants = [
  ['an upload gets the block', R, 'if (uploaded) return null;', 'if (false) return null;'],
  ['one clip with no file does not spoil the film', R, 'if (!file) return null;', 'if (!file) continue;'],
  // the places lookup and the whole source check (its own hasOwn guards) stand in front of a prototype key; the mutant opens both, so it proves the pair, not one of them
  ['a prototype key counts as a dataset', R, ['Object.hasOwn(REMIX_PLACES, id)', 'id in REMIX_PLACES', '    if (!Object.hasOwn(DATASET_SOURCE, id as string) || !Object.hasOwn(PLACES_SOURCE, file) || DATASET_SOURCE[id as string] !== PLACES_SOURCE[file]) return null;   // another source than the places file\'s: never mixed in one comparison\n', ''], null],
  ['a clip that draws nothing counts', R, '(c as { kind?: unknown }).kind !== "render") continue;', 'false) continue;'],
  ['a film with no clips gets the block', R, 'return places.size === 1 ? block([...places][0]) : null;', 'return block("county-population");'],
  ['a county population dataset is not listed', R, '  county_population_2020s: "county-population",\n', ''],
  ['the block is read from a film that says uploaded', R, 'if (!s || s.uploaded_data !== false || !r) return null;', 'if (!s || s.uploaded_data === undefined || !r) return null;'],
  ['a missing uploaded_data passes on read', R, 'if (!s || s.uploaded_data !== false || !r) return null;', 'if (!s || s.uploaded_data === true || !r) return null;'],
  ['the version is not read', R, 'r.version !== 1 || r.public', 'r.public'],
  ['public is not read', R, 'r.public !== true || r.kind', 'r.kind'],
  ['the kind is not read', R, 'r.kind !== "county") return null;', 'false) return null;'],
  ['any file name is accepted on read (the list check and the source table check, both opened)', R, ['!Object.values(REMIX_PLACES).includes(places)', 'false', '!Object.hasOwn(PLACES_SOURCE, places) || s.remix_source !== PLACES_SOURCE[places]', 's.remix_source === undefined'], null],
  ['the stored block is copied, not rebuilt', R, 'return block(places);                                             // rebuilt from the known file name, never copied', 'return r as unknown as Remix;'],
  ['the block says state', R, 'kind: "county", film_ref: places, places })', 'kind: "state", film_ref: places, places })'],
  ['publishing stores no block', P, ', ...(remix ? { remix, remix_source: remixSourceOf(remix) } : {}) };\n', ' };\n'],
  ['publishing ignores the upload flag', P, 'remixOf(ctx.story, ctx.uploaded_data)', 'remixOf(ctx.story, false)'],
  ['the visitor gets no block', P, 'video_url: video, poster_url: poster, ...(remix ? { remix } : {}) }', 'video_url: video, poster_url: poster }'],
  ['the block stays inside the summary the page shows', P, 'return reply(200, { title: film.title, summary, published_at', 'return reply(200, { title: film.title, summary: film.summary, published_at'],
  ['the source rule is dropped (any listed dataset passes)', R, ' || DATASET_SOURCE[id as string] !== PLACES_SOURCE[file]) return null;', ') return null;'],
  ['Census data is labelled BEA', R, '  county_population_2010s: "census",', '  county_population_2010s: "bea",'],
  ['the places file is labelled Census', R, '{ "county-population": "bea" }', '{ "county-population": "census" }'],
  ['the BEA dataset is not listed', R, '  bea_cainc1_county_income_index: "county-population",\n', ''],
  ['publishing stores no source stamp', P, '{ remix, remix_source: remixSourceOf(remix) }', '{ remix }'],
  ['a block with no source stamp is shown', R, 'if (!Object.hasOwn(PLACES_SOURCE, places) || s.remix_source !== PLACES_SOURCE[places]) return null;', 'if (!Object.hasOwn(PLACES_SOURCE, places)) return null;'],
  ['the source stamp is not compared', R, 's.remix_source !== PLACES_SOURCE[places]', 's.remix_source === undefined'],
  ['the source stamp leaks into the summary the page shows', P, 'remix: _stored, remix_source: _src, ...rest', 'remix: _stored, ...rest'],
  ['the stored block is handed over as it is', P, 'const remix = remixFromSummary(film.summary);', 'const remix = (film.summary as { remix?: unknown } | null)?.remix;'],
];

function run(cwd) { return noHang(spawnSync(process.execPath, ['--test', '--test-timeout=120000', ...SUITES.map((s) => path.join('tests', s))], { encoding: 'utf8', cwd, timeout: 300000, killSignal: 'SIGKILL' })); }
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(path.join(scratch, 'supabase'), { recursive: true });
  fs.cpSync(path.join(root, 'supabase', 'functions'), path.join(scratch, 'supabase', 'functions'), { recursive: true });
  fs.mkdirSync(path.join(scratch, 'tests'), { recursive: true });
  fs.cpSync(path.join(root, 'tests', 'fixtures'), path.join(scratch, 'tests', 'fixtures'), { recursive: true });
  for (const s of SUITES) fs.copyFileSync(path.join(root, 'tests', s), path.join(scratch, 'tests', s));
  fs.cpSync(path.join(root, 'film'), path.join(scratch, 'film'), { recursive: true });
  fs.copyFileSync(path.join(root, 'supabase', 'catalog_sources_seed.sql'), path.join(scratch, 'supabase', 'catalog_sources_seed.sql'));
  if (fs.existsSync(path.join(root, 'package.json'))) fs.copyFileSync(path.join(root, 'package.json'), path.join(scratch, 'package.json'));
}
fresh();
if (run(scratch).status) { console.log('BASELINE FAILS (nothing proved)'); fs.rmSync(scratch, { recursive: true, force: true }); process.exit(2); }
console.log('baseline passes');
let missed = 0;
for (const [name, file, from, to] of mutants) {
  fresh();
  const target = path.join(scratch, file);
  const src = fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n');
  const pairs = Array.isArray(from) ? [[from[0], from[1]], [from[2], from[3]]] : [[from, to]];
  let out = src, bad = false;
  for (const [f, t] of pairs) { const n = out.split(f).length - 1; if (n !== 1) { console.log(`BROKEN MUTANT (text found ${n} times, need 1): ${name}`); bad = true; break; } out = out.replace(f, () => t); }
  if (bad) { missed++; continue; }
  fs.writeFileSync(target, out);
  const caught = run(scratch).status !== 0;
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}`);
  if (!caught) missed++;
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) not caught` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
