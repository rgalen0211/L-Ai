// WEB 12-06 (Ryan 13:00 builder walk): the LOOK of the Describe start screen. GAMES owns the flow and the JS; WEB owns assets/describe-film.css.
// The pixel proof (no page-wide scroll at 1920x1080, the list filling the window at 1366x768, phone widths) is run in real Chrome by WEB's describe-look-shots and by GAMES' tools/check-describe-film.py;
// this test keeps the rules that make it true from being edited away, and keeps the stamp pair honest.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const css = fs.readFileSync(path.join(root, 'assets', 'describe-film.css'), 'utf8').replace(/\r\n/g, '\n');
const html = fs.readFileSync(path.join(root, 'app', 'index.html'), 'utf8');

test('on a laptop or big screen the dataset list fills the rest of the window and scrolls inside itself', () => {
  assert.match(css, /@media \(min-width:900px\) and \(min-height:600px\)\{/);
  assert.match(css, /\.describe-results \.describe-list\{max-height:calc\(100dvh - var\(--describe-above,\d+px\)\);min-height:\d+px;overflow-y:auto/);
  assert.match(css, /--describe-above:\d+px/, 'the welcome card has its own taller offset');
  assert.match(css, /@media \(min-width:1200px\) and \(min-height:600px\)\{\s*\.describe-results \.describe-list\{grid-template-columns:repeat\(2/);
});

test('Where and When sit on one row beside "Use my own data", and the Tutorial link rides up beside the tip', () => {
  assert.match(css, /\.describe-fields\{display:contents\}/);
  assert.match(css, /\.describe-when\{grid-column:2;grid-row:2\}/);
  assert.match(css, /\.describe-head\{position:absolute;top:-\d+px;right:0/);
});

test('the phone keeps its 44 px controls: no rule here shrinks a control below 44 px, and the page-level squeeze is desktop only', () => {
  const rules = [...css.matchAll(/([^{}]+)\{([^}]*)\}/g)];
  for (const [, sel, body] of rules) assert.ok(!/min-height:\s*(?:[0-3]?\d|4[0-3])px/.test(body) || /describe-results|describe-list/.test(sel), `a small min-height on ${sel.trim()}`);
  const squeezed = css.indexOf('body:has(.describe-start) .app-main');
  const desktop = css.lastIndexOf('@media (min-width:900px) and (min-height:600px)', squeezed);
  assert.ok(desktop > -1 && !css.slice(desktop, squeezed).includes('}\n}'), 'the squeeze of the page spacing sits inside the desktop media query');
});

test('the page asks for the stylesheet by its stamp, and the stamp maps to the file\'s hash', () => {
  const stamp = (html.match(/\/assets\/describe-film\.css\?v=([0-9a-z]+)/) || [])[1];
  assert.ok(stamp);
  const versions = JSON.parse(fs.readFileSync(path.join(root, 'tests', 'asset-versions.json'), 'utf8'));
  assert.equal(versions['describe-film.css'][stamp], crypto.createHash('sha256').update(css).digest('hex'));
});

test('the population choice on the upload card: the label is plain text above its select, not an input-looking box over it (GAMES 13:51)', () => {
  assert.match(css, /body\.ryagram-ds\.ryagram-look \.upload-rate \.field\{display:grid;gap:6px;min-height:0;padding:0;border:0;background:none/);
  assert.match(css, /\.upload-rate \.field select\{width:100%;min-height:44px\}/);
});
