// BUILDER 12-06: the database's own words name only today's contact address. tests/contact-address-1204.test.mjs checks every shipped page and
// email template but skips supabase/, so the AI editor's cap message (public.ai_reserve_turn, 20261010000100_ops_readiness.sql) kept telling customers
// to write to the OLD mailbox on uselai.com. migrations/20261206000100_ai_turn_contact.sql fixes that one sentence. This test reads every migration in
// apply order, keeps the LATEST definition of every function (what the live database runs once all are applied), and checks that no house address
// other than the constant in tests/contact-address.json appears in any of them. A must-fail inside the test runs the same scan without the newest
// migration and must find ai_reserve_turn, so the scan is proved to see the real case.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const MIG_DIR = path.join(root, 'supabase', 'migrations');
const CONTACT = JSON.parse(fs.readFileSync(path.join(root, 'tests', 'contact-address.json'), 'utf8')).address;
const HOUSE = /[A-Za-z0-9._%+-]+@(?:uselai\.com|ryagram\.com)\b/g;
const FIX = '20261206000100_ai_turn_contact.sql';

const files = fs.readdirSync(MIG_DIR).filter(f => f.endsWith('.sql')).sort();
const read = f => fs.readFileSync(path.join(MIG_DIR, f), 'utf8').replace(/\r\n/g, '\n');

// name -> { file, body } for the last definition of each function in the given files, in order. A drop removes it.
export function latestFunctions(names) {
  const out = new Map();
  for (const f of names) {
    const sql = read(f);
    const re = /\b(create(?:\s+or\s+replace)?\s+function\s+([\w."]+)\s*\(|drop\s+function\s+(?:if\s+exists\s+)?([\w."]+))/gi;
    let m;
    while ((m = re.exec(sql))) {
      if (m[3]) { out.delete(m[3].replace(/"/g, '').toLowerCase()); continue; }
      const name = m[2].replace(/"/g, '').toLowerCase();
      const open = sql.indexOf('$$', m.index);
      const close = open < 0 ? -1 : sql.indexOf('$$', open + 2);
      if (open < 0 || close < 0) continue;
      out.set(name, { file: f, body: sql.slice(m.index, close + 2) });
      re.lastIndex = close + 2;
    }
  }
  return out;
}

export function wrongAddresses(fns) {
  const bad = [];
  for (const [name, { file, body }] of fns) for (const a of body.match(HOUSE) || []) if (a !== CONTACT) bad.push(`${name} (${file}): ${a}`);
  return bad;
}

test('the constant is one address on ryagram.com', () => assert.match(CONTACT, /^[A-Za-z0-9._%+-]+@ryagram\.com$/));

test('the fix is in the migrations and is the newest definition of ai_reserve_turn', () => {
  assert.ok(files.includes(FIX), FIX);
  const fns = latestFunctions(files);
  assert.equal(fns.get('public.ai_reserve_turn')?.file, FIX);
  assert.ok(fns.get('public.ai_reserve_turn').body.includes(`or write to ${CONTACT}.'`));
});

test('the LATEST definition of every function names no house address but the contact constant', () => {
  const fns = latestFunctions(files);
  assert.ok(fns.size > 300, `the scan is not blind: ${fns.size} functions`);
  assert.deepEqual(wrongAddresses(fns), []);
});

test('MUST-FAIL: without the fix the same scan finds the old mailbox in ai_reserve_turn (the scan sees the real case)', () => {
  const bad = wrongAddresses(latestFunctions(files.filter(f => f !== FIX)));
  assert.equal(bad.length, 1, bad.join('; '));
  assert.match(bad[0], /^public\.ai_reserve_turn \(20261010000100_ops_readiness\.sql\): ryagram@uselai\.com$/);
});

test('MUST-FAIL: a later function that names another house mailbox is caught', () => {
  const fns = latestFunctions(files);
  fns.set('public.planted', { file: 'planted.sql', body: "create function public.planted() returns text language sql as $$ select 'write to help@uselai.com' $$" });
  assert.deepEqual(wrongAddresses(fns), ['public.planted (planted.sql): help@uselai.com']);
});

// CONNECT 08:09: the edge functions' own sources (supabase/functions/**) are the other place the database side speaks to people. Every house
// address there must be the constant too (the connector's messages were swapped in 45320da1 and 45494a27; this keeps them so).
const FN_DIR = path.join(root, 'supabase', 'functions');
const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(d, e.name)) : /\.(ts|js|json|sql|html|txt)$/.test(e.name) ? [path.join(d, e.name)] : []);
export function wrongInSources(entries) {
  const bad = [];
  for (const [file, txt] of entries) for (const a of txt.match(HOUSE) || []) if (a !== CONTACT) bad.push(`${file}: ${a}`);
  return bad;
}
const fnSources = () => walk(FN_DIR).map(f => [path.relative(root, f).split(path.sep).join('/'), fs.readFileSync(f, 'utf8')]);

test('every edge function source names no house address but the contact constant', () => {
  const src = fnSources();
  assert.ok(src.length > 50, `the walk is not blind: ${src.length} files`);
  assert.deepEqual(wrongInSources(src), []);
});

test('MUST-FAIL: the old mailbox planted in a function source is caught', () => {
  const src = fnSources();
  src.push(['supabase/functions/planted/index.ts', "const HELP = 'Write to ryagram@uselai.com for help.';"]);
  assert.deepEqual(wrongInSources(src), ['supabase/functions/planted/index.ts: ryagram@uselai.com']);
});
