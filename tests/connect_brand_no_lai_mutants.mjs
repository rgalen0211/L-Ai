// Must-fail proof for tests/connect-brand-no-lai-1203.test.mjs (nothing the connector shows carries the L'Ai name or wordmark): each mutant puts ONE L'Ai back in a scratch copy and the suite must then FAIL.
// A baseline run on the unbroken copy must PASS first, and every mutant's text must occur EXACTLY once. Run:  node tests/connect_brand_no_lai_mutants.mjs   (one runner at a time, alone)
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const noHang = (r) => { if (r.error || /test timed out after/.test(String(r.stdout) + String(r.stderr))) throw new Error('HUNG: the suite did not end in 5 minutes'); return r; };

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-brandnolai');
const SUITE = 'connect-brand-no-lai-1203.test.mjs';
const HP = 'supabase/functions/connect-core/home_panel.ts', MA = 'supabase/functions/connect-core/mcp_app.ts', MCP = 'supabase/functions/connect-core/mcp.ts';
const mutants = [
  ['the home panel script draws the badge again', HP, String.raw`top.appendChild(el('h1','','Ryagram'));`, String.raw`top.appendChild(el('span','mark',\"L'Ai\"));top.appendChild(el('h1','','Ryagram'));`],
  ['the home panel static page has the badge again', HP, String.raw`<div class=\"top\"><h1>Ryagram</h1></div>`, String.raw`<div class=\"top\"><span class=\"mark\" aria-hidden=\"true\">L'Ai</span><h1>Ryagram</h1></div>`],
  ['the account card script draws the badge again', MA, String.raw`t.appendChild(el('h1','','Ryagramming'));`, String.raw`t.appendChild(el('span','mark',\"L'Ai\"));t.appendChild(el('h1','','Ryagramming'));`],
  ['the account card static page has the badge again', MA, String.raw`<div class=\"top\"><h1>Ryagramming</h1></div>`, String.raw`<div class=\"top\"><span class=\"mark\" aria-hidden=\"true\">L'Ai</span><h1>Ryagramming</h1></div>`],
  ['a badge with a curly apostrophe (L’Ai) on the card', MA, String.raw`t.appendChild(el('h1','','Ryagramming'));`, 't.appendChild(el(\'span\',\'x\',\\"L’Ai\\"));t.appendChild(el(\'h1\',\'\',\'Ryagramming\'));'],
  ['the server title names L\'Ai', MCP, 'title: "Ryagram", version', 'title: "L\'Ai Ryagram", version'],
  ['the instructions say Made by L’Ai', MCP, 'Ryagram makes data-driven films. Call whoami_and_credits first', 'Ryagram makes data-driven films. Made by L’Ai. Call whoami_and_credits first'],
];

function run(cwd) { return noHang(spawnSync(process.execPath, ['--test', '--test-timeout=120000', path.join('tests', SUITE)], { encoding: 'utf8', cwd, timeout: 300000, killSignal: 'SIGKILL' })); }
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(path.join(scratch, 'supabase'), { recursive: true });
  fs.cpSync(path.join(root, 'supabase', 'functions'), path.join(scratch, 'supabase', 'functions'), { recursive: true });
  fs.mkdirSync(path.join(scratch, 'tests'), { recursive: true });
  fs.copyFileSync(path.join(root, 'tests', SUITE), path.join(scratch, 'tests', SUITE));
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
console.log(missed ? `${missed} MISSED OR BROKEN` : `all ${mutants.length} faults caught`);
process.exit(missed ? 1 : 0);
