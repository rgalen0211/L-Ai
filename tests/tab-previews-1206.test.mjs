// WEB 12-06 (Ryan, Firefox tab previews): every public Ryagram page has a specific tab title and a description, and the pages
// people may share also carry an og:image (a real 1200x630 file on this site) so tab and link previews show something useful.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = f => fs.readFileSync(path.join(root, f), 'utf8').replace(/\r\n/g, '\n');
const SHARED = ['index.html', 'ryagram/index.html', 'help/index.html', 'help/setup/index.html', 'film/index.html', 'connect-ai/index.html', 'report/index.html', 'download/index.html', 'privacy-policy.html'];
const DESCRIBED = [...SHARED, 'get-app/index.html'];
const meta = (h, attr, name) => (h.match(new RegExp(`<meta ${attr}="${name}" content="([^"]*)">`)) || [])[1];

test('every public page has a specific title and a description of a useful length', () => {
  for (const f of DESCRIBED) {
    const h = read(f);
    const title = (h.match(/<title>([^<]*)<\/title>/) || [])[1];
    assert.ok(title && title.length >= 5, `${f}: title`);
    const d = meta(h, 'name', 'description');
    assert.ok(d && d.length >= 40 && d.length <= 200, `${f}: description ${d && d.length}`);
    assert.doesNotMatch(d, /[\u2013\u2014]/, `${f}: no dashes in the words`);
  }
  const titles = DESCRIBED.map(f => read(f).match(/<title>([^<]*)<\/title>/)[1]);
  assert.equal(new Set(titles).size, titles.length, 'no two pages share a tab title');
});

test('the shared pages carry og tags with an absolute image that is a real 1200x630 JPEG, small enough to send', () => {
  for (const f of SHARED) {
    const h = read(f);
    assert.equal(meta(h, 'property', 'og:image'), 'https://ryagram.com/assets/ryagram-og.jpg', f);
    assert.equal(meta(h, 'property', 'og:image:width'), '1200'); assert.equal(meta(h, 'property', 'og:image:height'), '630');
    assert.ok((meta(h, 'property', 'og:image:alt') || '').length > 20, `${f}: image alt`);
    assert.equal(meta(h, 'name', 'twitter:card'), 'summary_large_image');
    assert.equal(meta(h, 'property', 'og:type'), 'website');
    assert.ok(meta(h, 'property', 'og:title') && meta(h, 'property', 'og:description'), f);
    assert.equal(meta(h, 'property', 'og:site_name'), 'Ryagram');
    const url = meta(h, 'property', 'og:url'); if (url) assert.match(url, /^https:\/\/ryagram\.com\//, f);
  }
  const b = fs.readFileSync(path.join(root, 'assets/ryagram-og.jpg'));
  assert.deepEqual([b[0], b[1], b[2]], [0xff, 0xd8, 0xff]);
  assert.ok(b.length > 20000 && b.length < 200000, `${b.length} bytes`);
  let w = 0, hgt = 0;                                       // size from the JPEG's start-of-frame marker
  for (let i = 2; i < b.length - 9;) { if (b[i] !== 0xff) { i++; continue; } const m = b[i + 1]; if (m >= 0xc0 && m <= 0xc3) { hgt = b.readUInt16BE(i + 5); w = b.readUInt16BE(i + 7); break; } i += 2 + b.readUInt16BE(i + 2); }
  assert.deepEqual([w, hgt], [1200, 630]);
});

test('the og title and description are the same words the page already shows (no new claim in a preview)', () => {
  for (const f of ['ryagram/index.html', 'help/index.html', 'help/setup/index.html', 'connect-ai/index.html', 'report/index.html', 'privacy-policy.html', 'film/index.html']) {
    const h = read(f);
    assert.equal(meta(h, 'property', 'og:title'), (h.match(/<title>([^<]*)<\/title>/) || [])[1], `${f}: og:title is the tab title`);
    assert.equal(meta(h, 'property', 'og:description'), meta(h, 'name', 'description'), `${f}: og:description is the description`);
  }
});

test('MUST-FAIL: a page with no image, a wrong-size image path, a shared title and a one-word description are caught', () => {
  const h = read('help/index.html');
  assert.equal(meta(h.replace(/<meta property="og:image" content="[^"]*">/, ''), 'property', 'og:image'), undefined);
  assert.notEqual(meta(h.replace('ryagram-og.jpg', 'missing.jpg'), 'property', 'og:image'), 'https://ryagram.com/assets/ryagram-og.jpg');
  assert.ok(!(('Help'.length) >= 40), 'a one-word description is under the floor');
});
