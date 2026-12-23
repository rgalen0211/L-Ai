// Must-fail proof for tests/connect-compilation-request.test.mjs (NEXT-CONNECT 118): each mutant breaks ONE thing in a scratch copy of the connector code and the suite must then FAIL.
// A baseline run on the unbroken copy must PASS first (so a "caught" means the suite really noticed). Run:  node tests/connect_request_mutants.mjs   (exit 0 only when every mutant is caught)
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
// a planted fault that makes a suite HANG must end the run loudly, never stall it (node:test has no time limit of its own); a timeout is neither "caught" nor "missed" (11-20 audit)
const noHang = (r) => { if (r.error || /test timed out after/.test(String(r.stdout) + String(r.stderr))) throw new Error('HUNG: the suites did not end in 5 minutes (' + (r.error ? r.error.code : 'a test timed out') + '; a test that hangs for 2 minutes fails by itself, so this means a synchronous loop, and its node child may still be running: end it by its own PID): write the fault so a test fails, not hangs'); return r; };

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-req');
const D = 'supabase/functions/connect-core/';
const SUITES = ['connect-compilation-request.test.mjs', 'cloud-site-connect-mustfail.test.mjs', 'connect-cards.test.mjs', 'connect-clip-labels.test.mjs'];   // the second holds the trimmed-folder bug test (CLOUD-SITE 11-02)
const mutants = [
  ['no ownership check on the project', D + 'tools.ts', 'if (!saved) return NOT_YOURS("project");', 'if (false) return NOT_YOURS("project");', 'compilation'],
  ['no daily limit', D + 'tools.ts', 'if (!(await ctx.policy.hit(ctx.principal, "compilation_requests"', 'if (false && !(await ctx.policy.hit(ctx.principal, "compilation_requests"', 'compilation'],
  ['a place hidden in the words is accepted', D + 'tools.ts', 'if (words.some((w) => w && looksLikePlace(w)))', 'if (false)'],
  ['a folder may be a path', D + 'tools.ts', 'const NAME_PATTERN = String.raw`^[^\\\\/:*?"<>|\\u0000-\\u001f]{1,80}$`;', 'const NAME_PATTERN = String.raw`^.{0,300}$`;'],
  ['a folder may be . or ..', D + 'tools.ts', ', not: { enum: [".", ".."] } }', ' }', 'compilation'],
  ['a trimmed folder may be . or .. (CLOUD-SITE 11-02)', D + 'tools.ts', 'if (folders.some((f) => f === "." || f === ".."))', 'if (false)', 'compilation'],
  ['a picture may be any file', D + 'tools.ts', 'const PICTURE_PATTERN = String.raw`^[^\\\\/:*?"<>|\\u0000-\\u001f]{1,100}\\.(png|jpg|jpeg|webp|PNG|JPG|JPEG|WEBP)$`;', 'const PICTURE_PATTERN = String.raw`^.{1,300}$`;'],
  ['the tool is a read tool', D + 'tools.ts', 'title: "Ask for a compilation", scope: "write", readOnly: false,', 'title: "Ask for a compilation", scope: "read", readOnly: false,'],
  ['the tool says it is read-only', D + 'tools.ts', 'title: "Ask for a compilation", scope: "write", readOnly: false,', 'title: "Ask for a compilation", scope: "write", readOnly: true,'],
  ['folders are not required', D + 'tools.ts', '}, ["project_id", "phrase", "folders"]),', '}, ["project_id", "phrase"]),'],
  ['any number of rules', D + 'tools.ts', 'rules: { type: "array", maxItems: 20, items', 'rules: { type: "array", maxItems: 2000, items'],
  ['the phrase is echoed without the untrusted wrapper', D + 'tools.ts', 'Saved the request for ${untrusted("phrase", phrase)}', 'Saved the request for ${phrase}'],
  ['song is saved as on although the AI did not ask for it (12-06: a song is only what the AI asked)', D + 'tools.ts', 'song: a.song === true, clean_cuts: a.clean_cuts === true,', 'song: true, clean_cuts: a.clean_cuts === true,'],
  ['a song request is answered as a plain compilation (no word about the app, the plan or the press of Build)', D + 'tools.ts', '    if (request.song) {', '    if (false) {'],
  ['the AI is not told, in the pinned words, to open the app to see the plan and build it', D + 'tools.ts', 'export const SONG_SAVED = "Saved. Open the Ryagram app to see the plan and build it.";', 'export const SONG_SAVED = "Saved.";'],
  ['a song request says a song film may be said to exist', D + 'tools.ts', 'Do not say the song film is made until they have pressed Build', 'The song film is made'],
  ['a repeated folder name is kept twice', D + 'tools.ts', 'const folders = [...new Set((a.folders as string[]).map((f) => f.trim()).filter(Boolean))];', 'const folders = (a.folders as string[]);'],
  ['the real database call names another function', 'supabase/functions/connect/db.ts', '"connect_set_compilation_request"', '"connect_set_compilation_requests"'],
  ['cards: any number', D + 'tools.ts', 'cards: { type: "array", maxItems: MAX_CARDS, items', 'cards: { type: "array", maxItems: 2000, items'],
  ['cards: a place hidden in a card is accepted', D + 'tools.ts', '...texts.map((t) => t.text), ...cards.map((c) => c.text)];', '...texts.map((t) => t.text)];'],
  ['cards: empty words accepted', D + 'tools.ts', 'texts.some((t) => !t.text) || cards.some((c) => !c.text))', 'texts.some((t) => !t.text))'],
  ['cards: dropped from the saved request', D + 'tools.ts', '...(cards.length ? { cards } : {}), ', ''],
  ['cards: an empty list still saves a cards key', D + 'tools.ts', '...(cards.length ? { cards } : {}), ', '...({ cards }), '],
  ['cards: any length of time', D + 'tools.ts', 'seconds: { type: "number", minimum: 0.5, maximum: 10, description: "How long the card stays." }', 'seconds: { type: "number", description: "How long the card stays." }'],
  ['cards: any position', D + 'tools.ts', 'where: { type: "string", enum: ["start", "end"], description: "start = before', 'where: { type: "string", description: "start = before'],
  ['clip_labels: any word', D + 'tools.ts', 'clip_labels: { type: "string", enum: ["file", "file_and_time"], description', 'clip_labels: { type: "string", description'],
  ['clip_labels: dropped from the saved request', D + 'tools.ts', '...(a.clip_labels ? { clip_labels: a.clip_labels as "file" | "file_and_time" } : {}), ', ''],
  ['clip_labels: always saved, even when absent', D + 'tools.ts', '...(a.clip_labels ? { clip_labels: a.clip_labels as "file" | "file_and_time" } : {}), ', '...({ clip_labels: (a.clip_labels ?? "file") as "file" | "file_and_time" }), '],
  ['clip_labels: not told to the AI in the answer', D + 'tools.ts', '...(request.clip_labels ? { clip_labels: request.clip_labels } : {}), ', ''],
  ['the answer claims a build was started', D + 'tools.ts', 'Nothing has been built and no credit was used. If the person has', 'The film is being built. If the person has', 'compilation'],
  ['a song with pictures, texts or cards is not told they are not drawn', D + 'tools.ts', '(rules.length || texts.length || cards.length ? " Pictures, texts', '(false ? " Pictures, texts'],
  ['a song with clean cuts is not told they are not made', D + 'tools.ts', '(a.clean_cuts === true ? " Clean cuts are not made yet', '(false ? " Clean cuts are not made yet'],
  ['the SONG answer claims a build was started', D + 'tools.ts', 'Nothing has been built and no credit was used. The person picks', 'The song film is being built. The person picks'],
];

function run(cwd) {
  return noHang(spawnSync(process.execPath, ['--test', '--test-timeout=120000', ...SUITES.map((f) => path.join('tests', f))], { encoding: 'utf8', cwd, timeout: 300000, killSignal: 'SIGKILL' }));
}
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(path.join(scratch, 'tests'), { recursive: true });
  fs.cpSync(path.join(root, 'supabase/functions'), path.join(scratch, 'supabase/functions'), { recursive: true });
  for (const f of SUITES) fs.copyFileSync(path.join(root, 'tests', f), path.join(scratch, 'tests', f));
}
fresh();
const base = run(scratch);
if (base.status !== 0) { console.log('BASELINE FAILS (nothing proved):\n' + base.stdout.slice(-800)); fs.rmSync(scratch, { recursive: true, force: true }); process.exit(2); }
console.log('baseline passes');
let missed = 0;
// scope 'compilation': the series Short tool repeats some of these lines (it has its own runner), so the fault is planted inside set_compilation_request only
const compilationPart = (src) => [src.indexOf('const setCompilationRequest: ToolDef'), src.indexOf('const setSeriesShortRequest: ToolDef')];
for (const [name, file, from, to, scope] of mutants) {
  fresh();
  const target = path.join(scratch, file);
  const src = fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n');
  const [a, b] = scope === 'compilation' ? compilationPart(src) : [0, src.length];
  if (a < 0 || b <= a) { console.log(`BROKEN MUTANT (the compilation tool was not found): ${name}`); missed++; continue; }
  const part = src.slice(a, b);
  const n = part.split(from).length - 1;
  if (n !== 1 || from === to) { console.log(`BROKEN MUTANT (text found ${n} times, need 1, or no change): ${name}`); missed++; continue; }
  fs.writeFileSync(target, src.slice(0, a) + part.replace(from, () => to) + src.slice(b));          // a FUNCTION: a plain string would expand $` and $' in the fault (two faults below end in $` and were "caught" only because the file stopped parsing, 11-20 audit)
  const caught = run(scratch).status !== 0;
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}`);
  if (!caught) missed++;
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) not caught` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
