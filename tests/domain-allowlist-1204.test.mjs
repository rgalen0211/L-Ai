// WEB 12-04 (Ryan's GO on the ryagram.com move): the site's own address is ryagram.com. uselai.com stays written ONLY where decided.
// A page or asset that starts printing uselai.com as the site's own address fails here until its reason is added.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const tracked = execFileSync('git', ['-C', root, 'ls-files'], { encoding: 'utf8' }).split('\n').filter(Boolean);
const scanned = tracked.filter(f => /\.(html|js|css|txt|yml)$|^CNAME$/.test(f) && !/^(directory-drafts|landing-drafts|legal-drafts|tests|proposals|docs|supabase\/(functions|migrations|tests|pipe1|directory)|tools)\//.test(f));
const ALLOWED = {
  'consulting/index.html': 'the consulting page (L\'Ai) stays on its own domain', 'workflow-audit/index.html': 'consulting', 'workflow-audit-thanks.html': 'consulting', 'thank-you.html': 'consulting', 'assets/workflow-audit.js': 'consulting contact',
  'assets/app-device.js': 'the app approval host is baked into installed apps: "approve the code on uselai.com" stays (GEO 5a)',
  'assets/ryagram.js': 'the stored signup-source value and the legal contact address',
  'assets/app-library.js': 'the cost note example and the stored visit source label',
  'privacy-policy.html': 'legal text (counsel)', 'terms/index.html': 'legal contact address (counsel)',
  'help/index.html': 'contact address and a quoted line from the shipped installer', 'connect-ai/index.html': 'contact address and the note that the connector is not on our domain',
  'app/index.html': 'contact address', 'report/index.html': 'contact address', 'get-app/index.html': 'contact address', 'ryagram/index.html': 'contact address',
  'ai-content/index.html': 'contact address', 'game-phone/index.html': 'contact address', 'game-tv/index.html': 'contact address', 'geo-demo/index.html': 'contact address',
  'assets/analytics-config.js': 'comment', 'assets/analytics.js': 'comment', 'assets/app-games.js': 'comment', 'assets/game-phone-live.js': 'comment',
  'assets/app-connect.js': 'contact address', 'assets/app-data.js': 'contact address', 'assets/app-tester-wizard.js': 'contact address', 'assets/creator-beta.js': 'contact address',
  '.github/workflows/ops-ping.yml': 'CC1: switch after the flip is checked',
};
const own = /https?:\/\/(www\.)?uselai\.com|(sign in at|Sign in at) uselai\.com/;
test('no page, asset or email template prints https://uselai.com as the site\'s own address (the canonical tags, the email links and the app words are ryagram.com)', () => {
  const bad = scanned.filter(f => !ALLOWED[f] && /uselai\.com/.test(fs.readFileSync(path.join(root, f), 'utf8').replace(/ryagram@uselai\.com|ryan\.galen@uselai\.com/g, '')));
  assert.deepEqual(bad, [], 'uselai.com appears in a file that is not on the allow-list');
});
test('canonical tags and email links are ryagram.com; the CNAME is ryagram.com', () => {
  assert.equal(fs.readFileSync(path.join(root, 'CNAME'), 'utf8').trim(), 'ryagram.com');
  for (const f of scanned.filter(f => f.endsWith('.html') && !/^(index|thank-you|workflow-audit)/.test(f))) {
    const m = /rel="canonical" href="([^"]+)"/.exec(fs.readFileSync(path.join(root, f), 'utf8'));
    if (m && !m[1].startsWith('/')) assert.ok(m[1].startsWith('https://ryagram.com/'), f + ' ' + m[1]);
  }
  for (const f of tracked.filter(f => f.startsWith('supabase/email-templates/') && !f.includes('subject'))) assert.ok(!own.test(fs.readFileSync(path.join(root, f), 'utf8')), f);
});
test('the pages that sign people in print the new domain', () => {
  const read = p => fs.readFileSync(path.join(root, p), 'utf8');
  assert.match(read('assets/get-app.js'), /https:\/\/ryagram\.com\/get-app\//);
  assert.ok(!/sign in at uselai\.com/i.test(read('assets/get-app.js')));
  assert.match(read('assets/app-auth.js'), /https:\/\/ryagram\.com\/app\/#\/auth/);
});
