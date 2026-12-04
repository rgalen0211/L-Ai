// WEB 12-04 (Ryan's answer on the root page): ryagram.com/ is a plain forward to /ryagram/ and must never show L'Ai.
// The consulting home moved, untouched in words, to /consulting/ (the other consulting pages stay on their own paths).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');
test('the root names no L\'Ai and no consulting words, and is a forward to /ryagram/ with a canonical to ryagram.com', () => {
  const html = read('index.html');
  assert.doesNotMatch(html, /L['’&]|Workflow|consult|uselai/i);
  assert.match(html, /<link rel="canonical" href="https:\/\/ryagram\.com\/ryagram\/">/);
  assert.match(html, /<noscript><meta http-equiv="refresh" content="0;url=\/ryagram\/"><\/noscript>/);
  assert.match(html, /location\.replace\('\/ryagram\/'/);
  assert.match(html, /<title>Ryagram<\/title>/);
});
test('an auth link that lands on the root is still handed to the app first, and the forward never overrides it', () => {
  const html = read('index.html');
  assert.ok(html.indexOf('/assets/auth-forward.js') < html.indexOf('location.replace'));
  assert.match(html, /error\|error_code\|access_token/);
});
test('the consulting home lives at /consulting/ with its own canonical on ryagram.com and absolute asset paths', () => {
  const html = read('consulting/index.html');
  assert.match(html, /<title>L'Ai \| AI Workflow Automation<\/title>/);
  assert.match(html, /rel="canonical" href="https:\/\/ryagram\.com\/consulting\/"/);
  assert.doesNotMatch(html, /(?:src|poster|data-src)="assets\//);
});
