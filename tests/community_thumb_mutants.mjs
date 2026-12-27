// Must-fail proof for supabase/functions/community-thumb/core.ts and tests/community-thumb.test.mjs (WEB 12-24). Each fault breaks ONE thing in a scratch copy (never in this tree); the test
// file, pointed at the copy through RYAGRAM_THUMB_CORE, must then FAIL with at least one failing case. The unbroken copy must PASS first, and every text must occur exactly once.
// Run: node tests/community_thumb_mutants.mjs   (exit 0 only when every fault is caught). Scratch: MUT_SCRATCH, else TEMP.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const scratch = process.env.MUT_SCRATCH || path.join(os.tmpdir(), `ryagram-mut-community-thumb-${process.pid}`);
const text = fs.readFileSync(path.join(root, 'supabase', 'functions', 'community-thumb', 'core.ts'), 'utf8').replace(/\r\n/g, '\n');
const mutants = [
  ['no limit at all', 'if (wait) return new Response', 'if (false) return new Response'],
  ['the minute limit is not asked', 'if (!(await deps.hit(who, "thumb_minute", PER_MINUTE, 60))) return 60;', ''],
  ['the daily limit is not asked', 'if (!(await deps.hit(who, "thumb_day", PER_DAY, 86400))) return 3600;', ''],
  ['one more a minute', 'PER_MINUTE = 120,', 'PER_MINUTE = 121,'],
  ['one more a day', 'PER_DAY = 1000;', 'PER_DAY = 1001;'],
  ['the daily window is a minute', 'PER_DAY, 86400))', 'PER_DAY, 60))'],
  ['everyone shares one count', '`community-thumb:${ip}`', '`community-thumb`'],
  ["the client's own forwarded address is trusted", 'hops[hops.length - 1] || "unknown"', 'hops[0] || "unknown"'],
  ['the forwarded address beats the platform one', '(req.headers.get("cf-connecting-ip") ?? "").trim() || hops[hops.length - 1]', 'hops[hops.length - 1] || (req.headers.get("cf-connecting-ip") ?? "").trim()'],
  ['a counter that is down refuses everyone', 'console.error(`community-thumb limit: ${(err as Error).message}`); }', 'return 60; }'],
  ['no Retry-After', ', "Retry-After": String(wait)', ''],
  ['kept a day again', 'KEEP_SECONDS = 3600;', 'KEEP_SECONDS = 86400;'],
  ['shared caches keep it a day', 's-maxage=${KEEP_SECONDS}', 's-maxage=86400'],
  ['no 304', 'return new Response(null, { status: 304, headers });', 'void 0;'],
  ['a weak tag is not matched', '.replace(/^W\\//, "")', ''],
  ['any tag is a match', '=== etag)) return', '!== "")) return'],
  ['a hidden picture is served', 'if (!visible) return no(404);', ''],
  ['an unreadable feed counts as visible', 'return no(503); }', 'visible = true; }'],
  ['a bad id reaches the feed', 'if (!YT.test(id)) return no(404);\n  const wait', 'const wait'],
  ['the look back never stops at its last page', 'page < MAX_PAGES;', 'page < MAX_PAGES + 1;'],
  ['a failed store loses the picture', '.catch((err) => console.error(`community-thumb store: ${(err as Error).message}`));\n  }', ';\n  }'],
  ['the bucket is not locked first', 'await deps.lock().catch((err) => console.error(`community-thumb lock: ${(err as Error).message}`));', ''],
  ['anyone signed in may add a picture', 'if (!(await deps.isAdmin(jwt).catch(() => false))) return', 'if (false) return'],
];
const runTest = file => {
  const r = spawnSync(process.execPath, ['--test', 'tests/community-thumb.test.mjs'], { cwd: root, encoding: 'utf8', env: { ...process.env, RYAGRAM_THUMB_CORE: file }, timeout: 180000 });
  const out = r.stdout + r.stderr;
  const n = k => Number((out.match(new RegExp(`^ℹ ${k} (\\d+)`, 'm')) || [0, NaN])[1]);
  return { code: r.status, pass: n('pass'), fail: n('fail'), tests: n('tests') };
};
fs.mkdirSync(scratch, { recursive: true });
const base = path.join(scratch, 'baseline.ts'); fs.writeFileSync(base, text);
const b = runTest(base);
if (b.code !== 0 || b.fail !== 0 || !(b.pass > 0)) { console.log('BASELINE DID NOT PASS', b); process.exit(2); }
console.log(`baseline: ${b.pass} pass, ${b.fail} fail`);
let bad = 0;
mutants.forEach(([name, from, to], i) => {
  if (text.split(from).length !== 2) { console.log(`STALE  ${name}: the text occurs ${text.split(from).length - 1} times`); bad++; return; }
  const file = path.join(scratch, `m${i}.ts`); fs.writeFileSync(file, text.replace(from, () => to));
  const r = runTest(file);
  const caught = r.code !== 0 && r.fail > 0 && r.tests === b.tests;
  if (!caught) bad++;
  console.log(`${caught ? 'caught' : r.fail > 0 || r.code === 0 ? 'MISSED' : 'RAN BADLY'}  ${name}`);
});
fs.rmSync(scratch, { recursive: true, force: true });
console.log(`${mutants.length - bad} of ${mutants.length} caught`);
process.exit(bad ? 1 : 0);
