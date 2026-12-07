// The connector directory listings (supabase/directory/*-listing.json) name pages on our own site. Each one must be a page
// this repo actually publishes, or a reviewer opens a 404 (terms_url was terms/terms.html, a 404, until GEO 12-03).
// Domain move (DOMAIN-MOVE-PLAN-1127 step 7): when the host changes, only the host changes; the paths stay checked here.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const root = new URL('../', import.meta.url);
const SITE_HOSTS = new Set(['ryagram.com', 'www.ryagram.com']);      // the site is ryagram.com (Ryan 12-06 21:24: uselai.com is not kept); tools/connect-directory.mjs --check refuses any other host
const FIELDS = ['website', 'documentation_url', 'support_url', 'privacy_policy_url', 'terms_url'];

// The file GitHub Pages serves for a path: /x/ -> x/index.html, /x.html -> x.html, / -> index.html.
function servedFile(pathname) {
  let p = decodeURIComponent(pathname).replace(/^\/+/, '');
  if (p === '' || p.endsWith('/')) p += 'index.html';
  return p;
}

test('every own-site page a listing names is a file the site publishes (no 404 for a reviewer)', () => {
  const listings = fs.readdirSync(new URL('supabase/directory/', root)).filter(f => f.endsWith('-listing.json'));
  assert.ok(listings.length >= 2, 'both listings are found');
  let checked = 0;
  for (const f of listings) {
    const j = JSON.parse(fs.readFileSync(new URL(`supabase/directory/${f}`, root), 'utf8'));
    assert.ok(j.terms_url && j.privacy_policy_url, `${f} names its terms and privacy pages`);
    for (const k of FIELDS) {
      if (!j[k]) continue;
      const u = new URL(j[k]);
      if (!SITE_HOSTS.has(u.hostname)) continue;
      assert.equal(u.protocol, 'https:', `${f} ${k} is https`);
      const file = servedFile(u.pathname);
      assert.ok(!file.startsWith('_'), `${f} ${k}: folders starting with _ are never published`);
      assert.ok(fs.existsSync(new URL(file, root)), `${f} ${k} = ${j[k]} -> ${file} must exist`);
      checked++;
    }
  }
  assert.ok(checked >= 4, `at least terms and privacy on both listings are checked (${checked})`);
});

test('servedFile maps paths the way GitHub Pages does', () => {
  assert.equal(servedFile('/terms/'), 'terms/index.html');
  assert.equal(servedFile('/'), 'index.html');
  assert.equal(servedFile('/privacy-policy.html'), 'privacy-policy.html');
  assert.equal(servedFile('/terms/terms.html'), 'terms/terms.html');
});
