// site_origins (supabase/functions/_shared/site_origins.ts; CONNECT 2026-11-27 step 0, switched 2026-12-04): with no settings every function trusts BOTH ryagram.com and uselai.com (and their www twins) and builds links on ryagram.com; two optional secrets can ADD a domain or point the links back; the four base origins can never be dropped by a bad secret.
// Planted faults: tests/site_origins_mutants.mjs.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { resolveSiteOrigins, resolveSiteUrl } from '../supabase/functions/_shared/site_origins.ts';

const env = (o) => (k) => o[k];
const OLD = ['https://ryagram.com', 'https://www.ryagram.com', 'https://uselai.com', 'https://www.uselai.com'];   // the base: both domains, ryagram.com first
const quiet = () => {};

test('with no settings: exactly the four base origins (both domains) and ryagram.com as the link address', () => {
  assert.deepEqual(resolveSiteOrigins(env({})), OLD);
  assert.equal(resolveSiteUrl(env({})), 'https://ryagram.com');
  assert.deepEqual(resolveSiteOrigins(env({ SITE_URL: '', EXTRA_SITE_ORIGINS: '' })), OLD);
});

test('EXTRA_SITE_ORIGINS adds a domain; the link address stays ryagram.com until SITE_URL is set', () => {
  const e = env({ EXTRA_SITE_ORIGINS: 'https://newbrand.example, https://www.newbrand.example' });
  assert.deepEqual(resolveSiteOrigins(e), [...OLD, 'https://newbrand.example', 'https://www.newbrand.example']);
  assert.equal(resolveSiteUrl(e), 'https://ryagram.com');
});

test('SITE_URL=https://uselai.com points every emailed link back at the old domain (the undo), and ryagram.com stays accepted', () => {
  const e = env({ SITE_URL: 'https://uselai.com' });
  assert.equal(resolveSiteUrl(e), 'https://uselai.com');
  assert.deepEqual(resolveSiteOrigins(e), OLD);
});

test('SITE_URL switches the link address and is allowed as an origin with its www twin; the old two stay allowed', () => {
  const e = env({ SITE_URL: 'https://newbrand.example' });
  assert.equal(resolveSiteUrl(e), 'https://newbrand.example');
  assert.deepEqual(resolveSiteOrigins(e), [...OLD, 'https://newbrand.example', 'https://www.newbrand.example']);
  const w = env({ SITE_URL: 'https://www.newbrand.example' });
  assert.deepEqual(resolveSiteOrigins(w), [...OLD, 'https://www.newbrand.example', 'https://newbrand.example']);
});

test('case and spaces are tidied; duplicates are not repeated', () => {
  const e = env({ SITE_URL: '  HTTPS://NewBrand.Example ', EXTRA_SITE_ORIGINS: 'https://newbrand.example,https://uselai.com' });
  assert.equal(resolveSiteUrl(e), 'https://newbrand.example');
  assert.deepEqual(resolveSiteOrigins(e), [...OLD, 'https://newbrand.example', 'https://www.newbrand.example']);
});

test('anything that is not exactly https://host is ignored: paths, ports, http, wildcards, spaces, scripts, userinfo, one-label hosts', () => {
  const bad = ['http://newbrand.example', 'https://newbrand.example//', 'https://newbrand.example/app/', 'https://newbrand.example:8443', 'https://*.newbrand.example',
    'https://new brand.example', 'javascript:alert(1)', 'https://user@newbrand.example', 'https://localhost', 'newbrand.example', '*', 'https://-bad.example', 'https://bad-.example', 'https://a..b.example'];
  for (const b of bad) {
    assert.deepEqual(resolveSiteOrigins(env({ SITE_URL: b, EXTRA_SITE_ORIGINS: b }), quiet), OLD, b);
    assert.equal(resolveSiteUrl(env({ SITE_URL: b }), quiet), 'https://ryagram.com', b);
  }
  assert.deepEqual(resolveSiteOrigins(env({ EXTRA_SITE_ORIGINS: 'https://ok.example,*,https://evil.example/x,https://ok2.example' }), quiet), [...OLD, 'https://ok.example', 'https://ok2.example']);
});

test('the four base origins are never dropped, whatever the secrets say', () => {
  for (const e of [{ SITE_URL: 'https://newbrand.example' }, { EXTRA_SITE_ORIGINS: 'https://newbrand.example' }, { SITE_URL: 'x', EXTRA_SITE_ORIGINS: 'y' }]) {
    for (const o of OLD) assert.ok(resolveSiteOrigins(env(e)).includes(o), JSON.stringify(e));
  }
});

test('every edge function reads its origins and site address from the one module; none still writes the old address in a settings object', () => {
  const dir = 'supabase/functions';
  let withOrigins = 0, withSite = 0;
  for (const d of fs.readdirSync(dir)) {
    const f = `${dir}/${d}/index.ts`;
    if (!fs.existsSync(f)) continue;
    const t = fs.readFileSync(f, 'utf8');
    assert.doesNotMatch(t, /allowedOrigins:\s*\["https:\/\/uselai\.com/, f);
    assert.doesNotMatch(t, /siteUrl:\s*"https:\/\/uselai\.com"/, f);
    if (/allowedOrigins:\s*resolveSiteOrigins\(\)/.test(t)) { withOrigins++; assert.match(t, /import \{[^}]*resolveSiteOrigins[^}]*\} from "\.\.\/_shared\/site_origins\.ts";/, f); }
    if (/siteUrl:\s*resolveSiteUrl\(\)/.test(t)) { withSite++; assert.match(t, /import \{[^}]*resolveSiteUrl[^}]*\} from "\.\.\/_shared\/site_origins\.ts";/, f); }
  }
  assert.equal(withOrigins, 15);
  assert.equal(withSite, 6);
});

test('one trailing slash is tolerated (the paste a dashboard shows), still nothing with a path, port or http', () => {
  assert.equal(resolveSiteUrl(env({ SITE_URL: 'https://newbrand.example/' })), 'https://newbrand.example');
  assert.deepEqual(resolveSiteOrigins(env({ EXTRA_SITE_ORIGINS: 'https://newbrand.example/, https://www.newbrand.example' })), [...OLD, 'https://newbrand.example', 'https://www.newbrand.example']);
  assert.deepEqual(resolveSiteOrigins(env({ SITE_URL: 'https://newbrand.example/app/' }), quiet), OLD);
});

test('a SET secret with a refused entry logs ONE line naming the key only, never the value; nothing is logged when unset, empty or good', () => {
  const lines = [];
  const log = (l) => lines.push(l);
  resolveSiteOrigins(env({}), log); resolveSiteUrl(env({}), log);
  resolveSiteOrigins(env({ SITE_URL: '', EXTRA_SITE_ORIGINS: ' , ' }), log);
  resolveSiteOrigins(env({ SITE_URL: 'https://newbrand.example', EXTRA_SITE_ORIGINS: 'https://a.example,https://www.a.example' }), log);
  assert.deepEqual(lines, [], 'nothing to say');
  resolveSiteUrl(env({ SITE_URL: 'newbrand-secret.example' }), log);
  assert.equal(lines.length, 1); assert.match(lines[0], /^SITE_URL ignored/);
  lines.length = 0;
  resolveSiteOrigins(env({ SITE_URL: 'ryagram-secret.example/app/', EXTRA_SITE_ORIGINS: 'https://ok.example, ryagram-secret.example, https://x.example/p' }), log);
  assert.equal(lines.length, 2);
  assert.match(lines[0], /^SITE_URL ignored/); assert.match(lines[1], /^EXTRA_SITE_ORIGINS: an entry was ignored/);
  assert.doesNotMatch(lines.join(' | '), /secret\.example|ok\.example|x\.example|\/app\//, 'the value is never echoed');
});
