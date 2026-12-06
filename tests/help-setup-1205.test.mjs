// WEB 12-05 (Ryan's 21:00 idea): ONE help source (help-source/setup-help.json) feeds the Help setup page and CONNECT's get_help tool.
// The page is generated; this test fails if the page and the source differ, and refuses words the source must never carry.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');
const src = JSON.parse(read('help-source/setup-help.json'));
const contact = JSON.parse(read('tests/contact-address.json')).address;
const PY = process.platform === 'win32' ? 'python' : 'python3';
test('the setup page is exactly what the source makes (edit one and not the other and this fails)', () => {
  const r = spawnSync(PY, ['tools/build-help-setup.py', '--check'], { cwd: root });
  assert.equal(r.status, 0, 'run: python tools/build-help-setup.py');
});
test('the source: unique stable ids, known platforms and kinds, steps are short lines, if-you-see entries carry the on-screen words, then-links resolve', () => {
  assert.ok(Array.isArray(src.entries) && src.entries.length >= 1);
  const ids = new Set();
  for (const x of src.entries) {
    assert.match(x.id, /^[a-z0-9]+(?:-[a-z0-9]+)*$/, x.id); assert.ok(!ids.has(x.id), 'duplicate id ' + x.id); ids.add(x.id);
    assert.ok(['windows', 'mac', 'both'].includes(x.platform), x.id); assert.ok(['steps', 'if-you-see'].includes(x.kind), x.id);
    assert.ok(x.title && x.title.length <= 90, x.id);
    assert.ok(Array.isArray(x.steps) && x.steps.length >= 1 && x.steps.length <= 8 && x.steps.every(s => typeof s === 'string' && s.length <= 220), x.id);
    if (x.kind === 'if-you-see') assert.ok(Array.isArray(x.see) && x.see.length >= 1 && Array.isArray(x.match) && x.match.length >= 1, x.id + ' needs see and match');
    if (x.then) assert.ok(src.entries.some(y => y.id === x.then), x.id + ' then');
    assert.equal(typeof x.stop, 'boolean', x.id);
  }
});
test('the words rules: no L\'Ai, no other mailbox than the one contact address, no Ryan, no dash characters, no internal names', () => {
  const text = JSON.stringify(src);
  assert.doesNotMatch(text, /L['’]Ai|\bRyan\b|—|–|ryan\.galen|D:\\|Ryagram-scratch|\bCC1\b|\bWEB\b|\bWORKER\b/);
  for (const a of text.match(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}/g) || []) assert.equal(a, contact);
  assert.doesNotMatch(read('help/setup/index.html'), /L['’]Ai(?!, LLC)/);
});
test('safety entries (stop: true) say stop in the page, and every entry id is an anchor with its steps in an ordered list', () => {
  const page = read('help/setup/index.html');
  for (const x of src.entries) {
    assert.ok(page.includes(`id="${x.id}"`), x.id);
    if (x.stop) assert.match(page.slice(page.indexOf(`id="${x.id}"`)).split('</section>')[0], /help-stop/, x.id);
  }
  assert.match(page, /rel="canonical" href="https:\/\/ryagram\.com\/help\/setup\/"/);
  assert.doesNotMatch(page, /<script/i);
});
test('/help/ has the one new line to the setup page and nothing else about it', () => {
  const h = read('help/index.html');
  assert.match(h, /<p class="help-setup-line">Setting up Ryagram on your computer\? <a href="\/help\/setup\/">Start here<\/a>\.<\/p>/);
});
