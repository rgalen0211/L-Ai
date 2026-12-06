// Must-fail proof for tests/connect-server-icon-1203.test.mjs (the connector's icon): each mutant breaks ONE thing in a scratch copy and the suite must then FAIL.
// A baseline run on the unbroken copy must PASS first, and every mutant's text must occur EXACTLY once. Run:  node tests/connect_server_icon_mutants.mjs   (one runner at a time, alone)
// A mutant whose `to` is null truncates that (binary) file to its first 100 bytes.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const noHang = (r) => { if (r.error || /test timed out after/.test(String(r.stdout) + String(r.stderr))) throw new Error('HUNG: the suite did not end in 5 minutes'); return r; };

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = path.join(root, '.mut-servericon');
const SUITE = 'connect-server-icon-1203.test.mjs';
const MCP = 'supabase/functions/connect-core/mcp.ts', LOGO = 'assets/ryagram-logo-256.png', ICON = 'assets/ryagram-connector-icon-128.png';
const mutants = [
  ['the icon is removed from serverInfo', MCP, ', icons: [{ src: SERVER_ICON_DATA, mimeType: "image/png", sizes: ["128x128"] }]', ''],
  ['a web address instead of the data: address', MCP, 'src: SERVER_ICON_DATA,', 'src: "https://uselai.com/favicon.ico",'],
  ['the wrong mime type', MCP, 'mimeType: "image/png"', 'mimeType: "image/gif"'],
  ['a size that is not the real size', MCP, 'sizes: ["128x128"]', 'sizes: ["16x16"]'],
  ['a different image (one changed picture byte)', MCP, '3MTU9IbNm4NGXW2iqkQGMVVpiIT5Kx', '3MTU9IbNm4NGXW2iqkQGMVVpiIT5Ky'],
  ['the title is changed', MCP, 'name: "ryagram", title: "Ryagram"', 'name: "ryagram", title: "L\'Ai"'],
  ['the standalone logo is cut short', LOGO, null, null],
  ['the 128 px icon file is cut short', ICON, null, null],
  ['the old icon address is put back (a web address)', MCP, 'export const SERVER_ICON_DATA = "data:image/png;base64,', 'export const SERVER_ICON_DATA = "https://uselai.com/favicon.ico#data:image/png;base64,'],
];

function run(cwd) { return noHang(spawnSync(process.execPath, ['--test', '--test-timeout=120000', path.join('tests', SUITE)], { encoding: 'utf8', cwd, timeout: 300000, killSignal: 'SIGKILL' })); }
function fresh() {
  fs.rmSync(scratch, { recursive: true, force: true });
  fs.mkdirSync(path.join(scratch, 'supabase'), { recursive: true });
  fs.cpSync(path.join(root, 'supabase', 'functions'), path.join(scratch, 'supabase', 'functions'), { recursive: true });
  for (const f of [ICON, LOGO]) { fs.mkdirSync(path.dirname(path.join(scratch, f)), { recursive: true }); fs.copyFileSync(path.join(root, f), path.join(scratch, f)); }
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
  if (to === null) {
    fs.writeFileSync(target, fs.readFileSync(target).subarray(0, 100));
  } else {
    const src = fs.readFileSync(target, 'utf8').replace(/\r\n/g, '\n');
    const n = src.split(from).length - 1;
    if (n !== 1) { console.log(`BROKEN MUTANT (text found ${n} times, need 1): ${name}`); missed++; continue; }
    fs.writeFileSync(target, src.replace(from, () => to));
  }
  const caught = run(scratch).status !== 0;
  console.log(`${caught ? 'caught ' : 'MISSED '} ${name}`);
  if (!caught) missed++;
}
fs.rmSync(scratch, { recursive: true, force: true });
console.log(missed ? `${missed} MISSED OR BROKEN` : `all ${mutants.length} faults caught`);
process.exit(missed ? 1 : 0);
