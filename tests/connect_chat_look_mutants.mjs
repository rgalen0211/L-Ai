// Must-fail proof for tests/connect-chat-look.test.mjs (the in-chat look, CONNECT 12-18): each mutant breaks ONE thing in a scratch copy of the connector code and the suite must then FAIL.
// A baseline run on the unbroken copy must PASS first, and every mutant's text must occur EXACTLY once (a text that moved is "broken", not "caught"). Run ALONE:  node tests/connect_chat_look_mutants.mjs
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
// a planted fault that makes a suite HANG must end the run loudly, never stall it (node:test has no time limit of its own); a timeout is neither "caught" nor "missed"
const noHang = (r) => { if (r.error || /test timed out after/.test(String(r.stdout) + String(r.stderr))) throw new Error('HUNG: the suite did not end in 5 minutes (' + (r.error ? r.error.code : 'a test timed out') + '): write the fault so a test fails, not hangs'); return r; };

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-chatlook');
const C = 'supabase/functions/connect-core/';
const T = C + 'chat_theme.ts', H = C + 'home_panel.ts', L = C + 'editor_page.ts', X = 'tools/chat-editor/chat-extra.css';
const SUITES = ['connect-chat-look.test.mjs'];
const mutants = [
  ['a theme colour drifts from the site: paper', T, '--paper:#1b1b23;', '--paper:#1b1b24;'],
  ['a theme colour drifts from the site: accent', T, '--accent:#ff8a3d;', '--accent:#ff8a3e;'],
  ['the primary button loses the site gradient', T, 'linear-gradient(180deg,#ffa05c,#ff7a26)', 'linear-gradient(180deg,#ffa05c,#ff7a27)'],
  ['the chat editor ground drifts from the site', X, '--bg:#14141a;', '--bg:#0b0c11;'],
  ['the chat editor accent drifts from the site', X, '--accent:#ff8a3d;--accent-2', '--accent:#ff8a3e;--accent-2'],
  ['a page button is not a pill', T, 'button{min-height:44px;padding:0 20px;border-radius:999px', 'button{min-height:44px;padding:0 20px;border-radius:10px'],
  ['the panel loses its 20px corner', T, 'padding:20px;border-radius:20px;border:1px solid var(--line)', 'padding:20px;border-radius:12px;border:1px solid var(--line)'],
  ['the heading loses the site weight', T, 'h1{margin:0;font:800 22px/1.15', 'h1{margin:0;font:600 22px/1.15'],
  ['the home page keeps its own old colour', H, '".example{margin:8px 0 0;padding:2px 0 2px 12px;border:0;border-left:3px solid #ff8a3d;', '".example{margin:8px 0 0;padding:2px 0 2px 12px;border:0;border-left:3px solid #6fd1bd;'],
  ['a hover animation is added to the buttons', T, 'button:hover{border-color:rgba(255,255,255,.28)}', 'button:hover{border-color:rgba(255,255,255,.28);transition:transform .3s}'],
  ['the editor look loads an image', X, 'body .meta,body .form-note,body .le-waiting{color:var(--muted)}', 'body .meta,body .form-note,body .le-waiting{color:var(--muted);background:u' + 'rl(x.png)}'],
  ['a picker word differs from the site: Map', H, 'line: "Shades each place by its value, year by year."', 'line: "Colours each place by its value, year by year."'],
  ['the picker loses a film type', H, '  { id: "paired", label: "Paired", line: "Shows two measures of the same places together.", say: "Show two measures of the same places together." },\n', ''],
  ['Recommended adds a sentence', H, '{ id: "auto", label: "Recommended", line: "Ryagram suggests the view that fits your data, and says why.", say: "" }', '{ id: "auto", label: "Recommended", line: "Ryagram suggests the view that fits your data, and says why.", say: "Show it as a map." }'],
  ['the picker is on every department', H, 'views: id === "data_films" ? VIEW_CHOICES.map((c) => ({ ...c })) : []', 'views: VIEW_CHOICES.map((c) => ({ ...c }))'],
  ['the upload entry points at another page', H, 'page: "#/make/upload" });', 'page: "#/make" });'],
  ['the upload entry stops saying the page tells you when uploads are closed', H, 'If uploads are not open for you yet, that page says so.', 'Uploads are open.'],
  ['the upload entry is on every department', H, 'own_data: id === "data_films" ? { ...OWN_DATA } : null', 'own_data: { ...OWN_DATA }'],
  ['the upload label differs from the site', H, 'label: "Upload your own data", line:', 'label: "Upload data", line:'],
  ['the look button is on Data films too', H, 'own_data: id === "data_films" ? { ...OWN_DATA } : null, look: null });', 'own_data: id === "data_films" ? { ...OWN_DATA } : null, look: { ...LOOK_HELP } });'],
  ['the look line no longer asks for the editor', H, 'Open my latest film in the editor so I can change its look.', 'Show me my latest film.'],
  ['the chosen view is not added to the starting line', H, "startLine(box,s?t+' '+s:t);", "startLine(box,t);"],
  ['the picker does not mark the chosen chip', H, "all[k].setAttribute('aria-pressed',all[k]===b?'true':'false');", ''],
  ['the editor page loses its stand-in for the data helpers', L, 'if (!window.ryagramEditorData) window.ryagramEditorData = {};', ''],
  ['the editor page loses the in-chat look', L, 'html body .container{max-width:none', 'html body .containerx{max-width:none'],
];

function run(cwd) {
  return noHang(spawnSync(process.execPath, ['--test', '--test-timeout=120000', ...SUITES.map((s) => path.join('tests', s))], { encoding: 'utf8', cwd, timeout: 300000, killSignal: 'SIGKILL' }));
}
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(path.join(scratch, 'supabase'), { recursive: true });
  fs.cpSync(path.join(root, 'supabase/functions'), path.join(scratch, 'supabase/functions'), { recursive: true });
  fs.cpSync(path.join(root, 'tests'), path.join(scratch, 'tests'), { recursive: true });
  fs.cpSync(path.join(root, 'assets'), path.join(scratch, 'assets'), { recursive: true });
  fs.cpSync(path.join(root, 'tools/chat-editor'), path.join(scratch, 'tools/chat-editor'), { recursive: true });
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
  const n = src.split(from).length - 1;
  if (n !== 1) { console.log(`BROKEN MUTANT (text found ${n} times, need 1): ${name}`); missed++; continue; }
  fs.writeFileSync(target, src.replace(from, () => to));
  const caught = run(scratch).status !== 0;
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}`);
  if (!caught) missed++;
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} mutant(s) not caught` : `all ${mutants.length} mutants caught`);
process.exit(missed ? 1 : 0);
