// WEB 12-04 (CC1 23:32, Ryan's list): ONE public contact address. tests/contact-address.json holds it; every shipped public page, script and
// account email template names exactly that address (no other house mailbox), except the files listed legal_pending (the attorney's pages) until they change.
// To change it: python tools/swap-contact-address.py NEW [--with-legal], then run the tests.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const cfg = JSON.parse(fs.readFileSync(path.join(root, 'tests/contact-address.json'), 'utf8'));
const tracked = execFileSync('git', ['-C', root, 'ls-files'], { encoding: 'utf8' }).split('\n').filter(Boolean);
const shipped = tracked.filter(f => /\.(html|js|txt)$/.test(f) && !/^(tests|proposals|docs|tools|supabase\/(?!email-templates)|directory-drafts|landing-drafts|legal-drafts|consulting\/|workflow-audit|thank-you|index\.html)/.test(f) && f !== 'workflow-audit-thanks.html');
const OLD = 'ryagram@uselai.com';
// any house address on either of our domains (not the consulting address, not example.com test text)
const houseAddr = /[A-Za-z0-9._%+-]+@(?:uselai\.com|ryagram\.com)\b/g;
test('the constant is one real address', () => assert.match(cfg.address, /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/));
test('every shipped public file that names a house contact names the constant (except legal_pending), and nobody names the old mailbox once the constant moved', () => {
  const bad = [];
  for (const f of shipped) {
    const txt = fs.readFileSync(path.join(root, f), 'utf8');
    for (const a of txt.match(houseAddr) || []) {
      if (a === cfg.address) continue;
      if (cfg.legal_pending.includes(f) && a === OLD) continue;
      if (/^(noreply|ryan\.galen)@/.test(a)) continue;      // the sender address, not a contact (CONNECT/BUILDER's step)
      bad.push(`${f}: ${a}`);
    }
  }
  assert.deepEqual(bad, []);
});
test('the old mailbox is gone from every shipped file the moment the constant is not it (must-fail guard: planting it fails)', () => {
  if (cfg.address === OLD) return;                    // nothing to prove while the old address is still the contact
  for (const f of shipped.filter(f => !cfg.legal_pending.includes(f))) assert.ok(!fs.readFileSync(path.join(root, f), 'utf8').includes(OLD), f);
});
