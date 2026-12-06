// The copyright (DMCA) page DRAFT (BUILDER 12-06, from proposals/BUILDER-DMCA-AGENT-AND-TAKEDOWN-1204.md section 2). It is a draft for Ryan's yes
// and the attorney: unlisted, noindex, linked from NOWHERE, with the agent's details as placeholders. These checks keep it that way until
// it is approved. WHEN APPROVED (a separate change, Ryan's yes): move it to copyright/index.html, fill the THE-AGENT-* placeholders with the
// registered agent, drop the DRAFT banner and the "(draft)" title, take it off the noindex/unlisted lists, add the footer, Terms, Report and
// Help links, and replace this test.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const root = new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
const PAGE = 'copyright-draft/index.html';
const read = p => fs.readFileSync(path.join(root, p), 'utf8').replace(/\r\n/g, '\n');
const page = read(PAGE);
const text = page.replace(/<!--[\s\S]*?-->/g, '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

test('THE DRAFT IS A DRAFT: noindex, a DRAFT banner, "(draft)" in the title, not at the final /copyright/ address', () => {
  assert.match(page, /<meta name="robots" content="noindex, nofollow">/);
  assert.match(page, /<p class="shell-banner" role="note" data-draft-banner><strong>DRAFT for Ryan's approval and the attorney\. Not published\.<\/strong>/);
  assert.match(page, /<title>Copyright \(draft\) \| Ryagram<\/title>/);
  assert.ok(!fs.existsSync(path.join(root, 'copyright')), 'a copyright/ folder would publish the page at its final address before approval');
  assert.ok(!fs.existsSync(path.join(root, 'dmca')), 'a dmca/ folder would publish a copyright page before approval');
});

test('LINKED FROM NOWHERE: no other tracked file names the draft (pages, scripts, sitemaps, redirects)', () => {
  const tracked = execFileSync('git', ['ls-files'], { cwd: root, encoding: 'utf8' }).split('\n').filter(Boolean);
  const allowed = new Set([PAGE, 'tests/copyright-draft-1206.test.mjs', 'tests/public-pages.test.mjs', 'tools/check-public-pages.mjs']);
  const naming = tracked.filter(f => !allowed.has(f) && /\.(html|js|mjs|cjs|json|txt|xml|toml|yml|md|css)$|^_redirects$/.test(f) && !/^(proposals|docs)\//.test(f))
    .filter(f => { try { return /copyright-draft/.test(read(f)); } catch { return false; } });
  assert.deepEqual(naming, []);
});

test('THE AGENT IS A PLACEHOLDER until Ryan registers one: all four THE-AGENT-* marks, no real address, phone or street', () => {
  for (const p of ['THE-AGENT-NAME', 'THE-AGENT-POSTAL-ADDRESS', 'THE-AGENT-PHONE', 'THE-AGENT-ADDRESS']) {
    assert.ok(page.includes(`<mark data-placeholder>${p}</mark>`), p);
  }
  assert.doesNotMatch(page, /mailto:/, 'no mail link until the agent address is registered');
  assert.doesNotMatch(text, /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}/, 'no email address in the draft');
  assert.doesNotMatch(text, /\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}/, 'no phone number in the draft');
});

test('THE NOTICE asks for all six items, and the counter-notice for all four, in plain words', () => {
  const notice = /<section id="notice">([\s\S]*?)<\/section>/.exec(page)[1];
  const counter = /<section id="counter-notice">([\s\S]*?)<\/section>/.exec(page)[1];
  assert.equal((notice.match(/<li>/g) || []).length, 6, 'six notice items');
  assert.equal((counter.match(/<li>/g) || []).length, 4, 'four counter-notice items');
  for (const w of ['signature', 'copyrighted work', 'film page', 'name, address, phone number and email', 'good faith', 'penalty of perjury']) assert.ok(notice.includes(w), w);
  for (const w of ['signature', 'its link', 'penalty of perjury', 'federal district court', 'accept service']) assert.ok(counter.includes(w), w);
  assert.match(text, /10 to 14 business days/);
  assert.match(text, /repeatedly share films that infringe copyright, in appropriate circumstances/);
  assert.match(text, /does not give legal advice/);
});

test('BRAND: Ryagram header and footer; L\'Ai only as the plain legal name "L\'Ai, LLC"', () => {
  assert.match(page, /<span class="wordmark" aria-hidden="true">Ryagram<\/span>/);
  assert.match(page, /<footer><div class="container footer-row"><span>Ryagram\. Operated by L'Ai, LLC\.<\/span>/);
  for (const m of page.matchAll(/L['’]Ai\b(.{0,5})/g)) assert.equal(m[1], ', LLC', `"${m[0]}"`);
});
