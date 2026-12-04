// Ryan 12-03: L'Ai, LLC stays the legal entity but is NOT advertised. No L'Ai logo, wordmark or name on a public page, in the tab titles
// or in the sign-in emails; the plain text "L'Ai, LLC" is allowed (terms, privacy, the small-print operator line, the email small print).
// Left out ON PURPOSE (Ryan's brand decision, still open): the L'Ai consulting pages.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const root = new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');
const CONSULTING = new Set(['consulting/index.html', 'privacy-policy.html', 'thank-you.html', 'workflow-audit-thanks.html', 'workflow-audit/index.html', 'legal-drafts/privacy-policy.html']);
const pages = [];
const walk = d => { for (const e of fs.readdirSync(path.join(root, d), { withFileTypes: true })) {
  if (['node_modules', '.git', 'supabase', 'tests', 'tools', 'assets', 'proposals', 'docs'].includes(e.name)) continue;
  const rel = path.posix.join(d, e.name);
  if (e.isDirectory()) walk(rel); else if (e.name.endsWith('.html') && !CONSULTING.has(rel)) pages.push(rel);
} };
walk('.');
const NAME = /L['\u2019]Ai\b(?!, LLC)|\bLAi\b|L&#8217;Ai|L&rsquo;Ai/;
const hits = (text) => text.split(/\r?\n/).map((l, i) => [i + 1, l]).filter(([, l]) => NAME.test(l)).map(([n, l]) => `${n}: ${l.slice(0, 120)}`);

test('no public page shows the L\'Ai name or wordmark (only the plain legal name "L\'Ai, LLC")', () => {
  assert.ok(pages.length >= 15, pages.join());
  for (const p of pages) assert.deepEqual(hits(read(p)), [], p);
});

test('no tab title ends with the old brand, and the Ryagram header is the word Ryagram', () => {
  for (const p of pages) {
    const t = /<title>([^<]*)<\/title>/.exec(read(p));
    if (t) assert.doesNotMatch(t[1], /L['\u2019]Ai/, p);
    for (const m of read(p).matchAll(/<span class="(?:rg-)?wordmark"[^>]*>([^<]*)<\/span>/g)) assert.equal(m[1], 'Ryagram', p);
  }
});

test('the page scripts that set the tab title name Ryagram, never L\'Ai (comments aside)', () => {
  for (const f of ['assets/app-library.js', 'assets/game-phone.js', 'assets/game-tv.js']) {
    const code = read(f).split(/\r?\n/).map(l => l.replace(/\s\/\/.*$/, '')).join('\n');
    assert.deepEqual(hits(code), [], f);
  }
});

test('the sign-in email templates carry no L\'Ai logo or name (the small print "operated by L\'Ai, LLC" stays)', () => {
  const dir = path.join(root, 'supabase/email-templates');
  const files = fs.readdirSync(dir).filter(f => /\.(html|txt)$/.test(f));
  assert.ok(files.length >= 12, files.join());
  for (const f of files) {
    const t = fs.readFileSync(path.join(dir, f), 'utf8');
    assert.deepEqual(hits(t), [], f);
    if (!/subject/.test(f)) assert.match(t, /Ryagram is operated by L'Ai, LLC\./, f);
  }
});

// Ryan 12-03 (privacy order): the privacy page carries today's branding in its title, header, eyebrow and footer. The old L'Ai website sections
// further down (Workflow Audit, Meta Pixel, Formspree) are trimmed in a LATER pass, so only the top and the footer are checked here.
test('privacy-policy.html: title, description, header, eyebrow and footer say Ryagram; only the plain legal name stays', () => {
  const html = read('privacy-policy.html');
  const top = html.slice(0, html.indexOf('<section id="ryagram-preview">'));
  assert.deepEqual(hits(top), []);
  assert.match(top, /<title>Privacy Policy \| Ryagram<\/title>/);
  assert.match(top, /<span class="wordmark" aria-hidden="true">Ryagram<\/span>/);
  const foot = html.slice(html.indexOf('<footer'));
  assert.deepEqual(hits(foot), []);
  assert.match(foot, /Ryagram\. Operated by L'Ai, LLC\./);
  assert.match(html, /L'Ai, LLC runs Ryagram\./);
});
