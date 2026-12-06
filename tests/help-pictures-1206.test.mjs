// WEB 12-06 (GEO-HELP-SCREENSHOTS-PLAN-1206.md, item 4): the PLUMBING for an optional picture on a help entry, proved on two made-up placeholder PNGs built here.
// The plumbing is proved here on made-up placeholders built in the test; the real pictures (help/img/, named by entries in the source) are held to the same rules at the end of this file. Whether pictures go on the setup page at all was Ryan's question (Q1 in GEO's plan).
// The rules a shipped picture must meet are checked by pictureProblems(), and each rule has a MUST-FAIL: a text chunk naming a path, a file over 150 KB, a picture wider than 900 px, an empty alt.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.join(here, '..');
const MAX_BYTES = 150 * 1024, MAX_WIDTH = 900;
const ALLOWED_CHUNKS = new Set(['IHDR', 'PLTE', 'IDAT', 'IEND', 'tRNS', 'sRGB', 'gAMA', 'pHYs']);   // no text, no exif, no time: they can carry a path or a user name

const crcTable = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
const crc = buf => { let c = 0xffffffff; for (const b of buf) c = crcTable[(c ^ b) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
const chunk = (type, data) => { const t = Buffer.from(type, 'ascii'); const len = Buffer.alloc(4); len.writeUInt32BE(data.length); const c = Buffer.alloc(4); c.writeUInt32BE(crc(Buffer.concat([t, data]))); return Buffer.concat([len, t, data, c]); };
function makePng(w, h, { extra = [], pad = 0 } = {}) {
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 2;
  const row = Buffer.alloc(1 + w * 3, 0x55); const raw = Buffer.concat(Array.from({ length: h }, () => row));
  const idat = Buffer.concat([zlib.deflateSync(raw), Buffer.alloc(pad, 7)]);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr), ...extra, chunk('IDAT', idat), chunk('IEND', Buffer.alloc(0))]);
}
const text = (kw, val) => chunk('tEXt', Buffer.from(`${kw}\0${val}`, 'latin1'));

// The rules (also run on every real picture that ever lands in help/img/).
function pictureProblems(buf, alt) {
  const bad = [];
  if (buf.length > MAX_BYTES) bad.push(`${buf.length} bytes is over ${MAX_BYTES}`);
  if (!buf.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))) { bad.push('not a PNG'); return bad; }
  let at = 8;
  while (at + 8 <= buf.length) {
    const len = buf.readUInt32BE(at), type = buf.toString('ascii', at + 4, at + 8);
    if (type === 'IHDR' && buf.readUInt32BE(at + 8) > MAX_WIDTH) bad.push(`${buf.readUInt32BE(at + 8)} px wide is over ${MAX_WIDTH}`);
    if (!ALLOWED_CHUNKS.has(type)) bad.push(`chunk ${type} is not allowed (metadata can carry a path or a name)`);
    at += 12 + len;
  }
  const s = buf.toString('latin1');
  if (/[A-Za-z]:[/\\]|\/Users\/|\/home\/|Ryagram-scratch|Ryan/.test(s)) bad.push('the bytes name a path or a person');
  if (!String(alt || '').trim()) bad.push('the alt text is empty');
  else if (String(alt).length > 240) bad.push('the alt text is over 240 characters');
  return bad;
}

// GEO rule 5: where an entry has a see list the picture's alt is its first see phrase (so the picture, the page and the AI's answer say the same words).
const altProblem = (entry) => entry.image && Array.isArray(entry.see) && entry.see.length && entry.image.alt !== entry.see[0] ? `${entry.id}: alt must equal see[0]` : null;

test('a good placeholder passes every rule', () => assert.deepEqual(pictureProblems(makePng(320, 200), 'The security box asks you to confirm.'), []));

test('MUST-FAIL: a text chunk that names a path is caught', () => {
  const p = pictureProblems(makePng(320, 200, { extra: [text('Comment', 'C:\\Users\\someone\\Desktop\\shot.png')] }), 'x');
  assert.ok(p.some(m => /chunk tEXt/.test(m)) && p.some(m => /name a path/.test(m)), p.join('; '));
});
test('MUST-FAIL: a forward-slash drive path inside a metadata-free file is still named', () => {
  const buf = Buffer.concat([makePng(10, 10), Buffer.from('E:/builds/shot.png')]);
  assert.ok(pictureProblems(buf, 'x').some(m => /name a path/.test(m)));
});
test('MUST-FAIL: an entry with a see list and a different alt is caught; the same alt passes; no see list means any alt', () => {
  assert.equal(altProblem({ id: 'a', see: ['One.'], image: { alt: 'Two.' } }), 'a: alt must equal see[0]');
  assert.equal(altProblem({ id: 'a', see: ['One.', 'Three.'], image: { alt: 'One.' } }), null);
  assert.equal(altProblem({ id: 'a', see: [], image: { alt: 'Anything.' } }), null);
});
test('MUST-FAIL: a file over 150 KB is caught', () => assert.ok(pictureProblems(makePng(320, 200, { pad: 160 * 1024 }), 'x').some(m => /over 153600/.test(m))));
test('MUST-FAIL: a picture wider than 900 px is caught', () => assert.ok(pictureProblems(makePng(901, 4), 'x').some(m => /901 px wide/.test(m))));
test('MUST-FAIL: an empty alt is caught', () => { assert.ok(pictureProblems(makePng(10, 10), '').some(m => /alt text is empty/.test(m))); assert.ok(pictureProblems(makePng(10, 10), '   ').length > 0); });

test('PLUMBING: an entry with a picture gets one img with its alt and the size read from the file; an entry without one gets none', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'help-pic-'));
  try {
    fs.writeFileSync(path.join(dir, 'placeholder-one.png'), makePng(320, 200));
    fs.writeFileSync(path.join(dir, 'placeholder-two.png'), makePng(600, 340));
    const real = JSON.parse(fs.readFileSync(path.join(root, 'help-source', 'setup-help.json'), 'utf8'));
    const [a, b, c] = real.entries;
    const src = { ...real, entries: [
      { ...a, image: { file: 'placeholder-one.png', alt: 'A made-up first picture.', captured: '2026-12-06', on: 'windows', by: 'test' } },
      { ...b, image: { file: 'placeholder-two.png', alt: 'A made-up second picture, with "quotes" & an ampersand.', captured: '2026-12-06', on: 'mac', by: 'test' } },
      c] };
    const sp = path.join(dir, 'src.json'), out = path.join(dir, 'out.html');
    fs.writeFileSync(sp, JSON.stringify(src));
    const run = args => spawnSync('python', [path.join(root, 'tools', 'build-help-setup.py'), '--source', sp, '--out', out, '--img-dir', dir, ...args], { encoding: 'utf8' });
    assert.equal(run([]).status, 0);
    const html = fs.readFileSync(out, 'utf8');
    assert.equal((html.match(/<img /g) || []).length, 2);
    assert.match(html, /<img src="\/help\/img\/placeholder-one\.png" alt="A made-up first picture\." width="320" height="200" loading="lazy">/);
    assert.match(html, /width="600" height="340"/);
    assert.match(html, /alt="A made-up second picture, with &quot;quotes&quot; &amp; an ampersand\."/);
    assert.equal(run(['--check']).status, 0, 'the page equals what the generator makes');
    // metadata fields never reach the page
    assert.ok(!/2026-12-06|made-up first picture[^"]*test/.test(html.replace(/alt="[^"]*"/g, '')), 'captured/on/by are not shown');
    // a bad file name is refused
    fs.writeFileSync(sp, JSON.stringify({ ...src, entries: [{ ...a, image: { file: '../x.png', alt: 'x' } }] }));
    assert.notEqual(run([]).status, 0);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});

test('every picture on the real page, in help/img and named in the source, meets the rules (none yet is also fine)', () => {
  const page = fs.readFileSync(path.join(root, 'help', 'setup', 'index.html'), 'utf8');
  const src = JSON.parse(fs.readFileSync(path.join(root, 'help-source', 'setup-help.json'), 'utf8'));
  const named = src.entries.filter(e => e.image);
  assert.equal((page.match(/<img /g) || []).length, named.length);
  for (const e of named) {
    const f = path.join(root, 'help', 'img', e.image.file);
    assert.ok(fs.existsSync(f), `${e.id}: ${e.image.file} is missing`);
    assert.deepEqual(pictureProblems(fs.readFileSync(f), e.image.alt), [], e.id);
    assert.equal(altProblem(e), null);
    assert.match(String(e.image.captured), /^\d{4}-\d{2}-\d{2}$/, `${e.id}: captured needs a date`);
  }
  const dir = path.join(root, 'help', 'img');
  if (fs.existsSync(dir)) for (const f of fs.readdirSync(dir)) assert.ok(named.some(e => e.image.file === f), `${f} is in help/img but no entry uses it`);
});

test('no public page links to a picture before it has been reviewed (only /help/setup/ itself shows them)', () => {
  const walk = d => fs.readdirSync(path.join(root, d), { withFileTypes: true }).flatMap(e => {
    if (['node_modules', '.git', 'tests', 'tools', 'supabase', 'help-source'].includes(e.name)) return [];
    const rel = path.posix.join(d, e.name);
    return e.isDirectory() ? walk(rel) : rel.endsWith('.html') ? [rel] : [];
  });
  const hits = walk('.').filter(p => p !== 'help/setup/index.html' && fs.readFileSync(path.join(root, p), 'utf8').includes('/help/img/'));
  assert.deepEqual(hits, []);
});

test('the setup page has its own small stylesheet, stamped, and the rules GEO asked for are in it', () => {
  const page = fs.readFileSync(path.join(root, 'help', 'setup', 'index.html'), 'utf8');
  assert.match(page, /href="\/assets\/help-setup\.css\?v=20261206hs1"/);
  const css = fs.readFileSync(path.join(root, 'assets', 'help-setup.css'), 'utf8');
  assert.match(css, /\.help-entry\{[^}]*margin-top:1\.75rem/);       // entries do not run together
  assert.match(css, /\.help-stop\{[^}]*border-left:4px solid/);       // the safety stop stands out
  assert.match(css, /\.help-tap\{[^}]*min-height:44px/);              // small links get a phone-sized target
  assert.match(css, /\.help-shot img\{[^}]*max-width:100%/);          // a picture never runs off the screen
  assert.equal((page.match(/class="help-tap"/g) || []).length, 3);
  assert.ok(!/<style|style="/.test(page));
});
