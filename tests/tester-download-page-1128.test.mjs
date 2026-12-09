// The tester download page /download/ (WEB 11-28, branch only). Guarantees: the page exists, is noindex, has a valid CSP, links to no exe while the door constant is false, uses exactly the words listed in
// docs/tester-download-page-words-1128.md (every text on the page is one of those lines, every line is on the page), has no em dashes and none of the banned words, and fills the file record only from a setup-exe record.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const html = read('download/index.html');
const doc = read('docs/tester-download-page-words-1128.md');
const js = read('assets/tester-download.js');
const css = read('assets/tester-download.css');
const decode = s => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');
const lines = doc.split('\n').filter(l => /^T\d+[a-z]? \| /.test(l)).map(l => { const [id, what, ...rest] = l.split(' | '); return { id, what, text: rest.join(' | ').trim() }; });
const main = html.slice(html.indexOf('<main'), html.indexOf('</main>'));
const nodes = decode(main.replace(/<svg[\s\S]*?<\/svg>/g, '\n').replace(/<[^>]+>/g, '\n')).split('\n').map(s => s.trim()).filter(Boolean);
const svgNodes = [...html.matchAll(/<(?:text|title)[^>]*>([^<]+)</g)].map(m => decode(m[1]).trim()).filter(t => !t.startsWith('Download the Ryagram app for Windows |'));

test('the page exists, is noindex, is linked from nowhere', () => {
  assert.match(html, /<meta name="robots" content="noindex, nofollow">/);
  assert.match(html, /<title>Download the Ryagram app for Windows \| Ryagram<\/title>/);
  assert.match(html, /class="rg-top"/); assert.match(html, /class="rg-foot"/); assert.match(html, /assets\/ryagram\.css\?v=/);
  for (const f of fs.readdirSync(new URL('..', import.meta.url), { recursive: true })) {
    if (/node_modules|\.git[\\/]/.test(f) || !/\.(html|js|xml|txt)$/.test(f) || /^download[\\/]|tester-download|^tests[\\/]/.test(f)) continue;
    assert.ok(!/href="\/download\/?"/.test(read(f.replace(/\\/g, '/'))), `${f} links to /download/`);
  }
});

test('the CSP is valid: self only, no inline script or style, no network', () => {
  const csp = html.match(/Content-Security-Policy" content="([^"]+)"/)[1];
  const d = Object.fromEntries(csp.split(';').map(s => s.trim().split(/\s+/)).filter(a => a[0]).map(([k, ...v]) => [k, v]));
  assert.deepEqual(d['script-src'], ["'self'"]); assert.deepEqual(d['connect-src'], ["'none'"]);
  assert.deepEqual(d['object-src'], ["'none'"]); assert.deepEqual(d['form-action'], ["'none'"]);
  assert.ok(!/unsafe-inline|unsafe-eval/.test(csp));
  assert.ok(!/<script(?![^>]*\bsrc=)/.test(html), 'no inline script'); assert.ok(!/\sstyle="/.test(html), 'no style attribute'); assert.ok(!/<style/.test(html), 'no style element');
  assert.ok(!/\son[a-z]+=/.test(html), 'no inline handlers');
  for (const m of html.matchAll(/(?:src|href)="(\/assets\/[^"?]+)(\?v=[0-9a-z]+)?"/g)) { assert.ok(fs.existsSync(new URL(`..${m[1]}`, import.meta.url)), m[1]); assert.ok(m[2], `${m[1]} has a ?v=`); }
});

test('closed door: no link to an exe, a disabled button, the closed sentence', () => {
  assert.match(js, /const TESTER_PAGE_DOOR = true;/);
  assert.ok(!/\.exe"/.test(html), 'no exe in an attribute');
  assert.ok(![...html.matchAll(/<a\b[^>]*href="([^"]*)"/g)].some(m => /\.exe|download|supabase|r2\./i.test(m[1])), 'no link to a file');
  assert.ok(!/<a\b[^>]*\bdownload\b/.test(html));
  assert.match(html, /<button class="rg-btn td-btn" type="button" disabled/);
  assert.ok(nodes.includes('The Ryagram app is not ready to download yet.'));
  assert.ok(nodes.includes('Not ready yet'));
});

test('the page uses exactly the words in the words doc', () => {
  assert.ok(lines.length >= 40, `${lines.length} lines`);
  assert.equal(new Set(lines.map(l => l.id)).size, lines.length, 'unique ids');
  const all = lines.map(l => l.text);
  for (const l of lines) {
    const where = /drawing|alternative/.test(l.what) ? svgNodes.join('\n') : nodes.join('\n');
    assert.ok(where.includes(l.text), `${l.id} is not on the page: ${l.text}`);
  }
  const wordsOnly = nodes.filter(n => !all.some(t => t.includes(n)));
  assert.deepEqual(wordsOnly, [], 'text on the page that the words doc does not list');
  const svgOnly = svgNodes.filter(n => !all.some(t => t.includes(n)));
  assert.deepEqual(svgOnly, [], 'drawing text not listed');
  assert.ok(/FOR RYAN'S YES/.test(doc) && /DRAFT/.test(doc));
  assert.ok(lines.find(l => l.id === 'T2').what.includes('DRAFT') && lines.find(l => l.id === 'T3').what.includes('DRAFT'));
});

test('the card words are the card words (reused lines match app-device.js)', () => {
  const dev = read('assets/app-device.js');
  for (const k of ['NOT_OPEN', 'WARN_INTRO', 'SHA_NOTE', 'UPDATE_NOTE']) {
    const m = dev.match(new RegExp(`const ${k} = '((?:[^'\\\\]|\\\\.)*)'`)); assert.ok(m, k);
    assert.ok(lines.some(l => l.text === m[1].replace(/\\'/g, "'")), `${k} is in the words doc unchanged`);
  }
});

test('no em dashes, no banned words, no price or legal wording', () => {
  for (const [n, t] of [['page', html], ['words', doc], ['script', js], ['css', css]]) {
    assert.ok(!/—|–/.test(t), `${n}: dash`);
    assert.ok(!/we know of|signature/i.test(t), `${n}: banned word`);
  }
  const visible = (nodes.join('\n') + '\n' + svgNodes.join('\n')).replace(/Why an app\?/g, '').replace(/Ryagram's app does the heavy lifting[^\n]*/g, '');      // T46/T47 are Ryan's own words (12-04) and say free to run
  assert.ok(!/\$\d|\bfree\b(?! memory)(?<!GB free)|\bprice\b|credits?\b|\bsafe\b|\bsecure\b|virus|malware|liab|warrant|\bsigned by\b|trusted|certified/i.test(visible), 'no price, safety or legal words');
  assert.ok(/unsigned/.test(visible));
});

test('the file record is filled only from a setup exe record, from the same record the card uses', () => {
  const run = rel => {
    const cells = {};
    const mk = k => (cells[k] = { textContent: '', attrs: {}, replaceChildren(c) { this.child = c; }, setAttribute(a, v) { this.attrs[a] = v; } });
    const fake = {
      querySelector: s => { const m = s.match(/data-record="(\w+)"/); return m ? (cells[m[1]] || mk(m[1])) : { setAttribute() {} }; },
      querySelectorAll: () => [mk('a'), mk('b')],
      getElementById: () => null,
      createElement: () => ({ set textContent(v) { this.t = v; }, get textContent() { return this.t; } })
    };
    vm.runInNewContext(js, { window: { ryagramWindowsApp: rel }, document: fake });
    return cells;
  };
  const zip = run({ url: 'https://x.test/a.zip', fileName: 'app-1030e.zip', sizeMb: 274, sha256: 'a'.repeat(64) });
  assert.equal(zip.file, undefined, 'a zip record fills nothing'); assert.equal(zip.hashline, undefined);
  const none = run(undefined); assert.equal(none.file, undefined);
  const bad = run({ fileName: 'Ryagram-Setup-1.exe', sha256: 'zz', sizeMb: 5 }); assert.equal(bad.file, undefined, 'a bad SHA fills nothing');
  const ok = run({ url: 'https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/app-download', fileName: 'Ryagram-Setup-9.exe', sizeMb: 185, sha256: 'c'.repeat(64) });
  assert.equal(ok.file.child.textContent, 'Ryagram-Setup-9.exe'); assert.equal(ok.size.textContent, 'about 185 MB.'); assert.equal(ok.sha256.child.textContent, 'c'.repeat(64));
  assert.equal(ok.hashline.textContent, 'Get-FileHash Ryagram-Setup-9.exe -Algorithm SHA256');
  // the committed record (WEB 12-03): the real file's facts, with the exact byte count
  const win = {}; vm.runInNewContext(read('assets/windows-release.js'), { window: win });
  const real = run(win.ryagramWindowsApp);
  assert.equal(real.file.child.textContent, 'Ryagram-Setup-0.2-beta.exe'); assert.equal(real.size.textContent, '185.8 MB (194,827,134 bytes)');
  assert.equal(real.sha256.child.textContent, '0c779586caa0e9661da40c609a30541945c848e36954e9f8cc1c0f50c9829189');
  assert.equal(real.hashline.textContent, 'Get-FileHash Ryagram-Setup-0.2-beta.exe -Algorithm SHA256');
});

test("Ryan's 11-29 changes: the SHA check is optional and the last step, no D: drive, no Chrome/5 GB line, no email or domain written, go-back sentence present", () => {
  const lis = [...html.matchAll(/<li>([\s\S]*?)<\/li>/g)].map(m => m[1].replace(/<[^>]+>/g, ''));
  assert.ok(/^Optional: to check the file was not damaged/.test(lis[lis.length - 1]), 'the SHA check is the last step, marked optional');
  assert.ok(!lis.slice(0, -1).some(t => /Get-FileHash/.test(t)), 'no earlier step asks for the check');
  assert.ok(!/D: drive|Chrome|(?<![.\d])5 GB/.test(html) && !lines.some(l => /D: drive|Chrome|(?<![.\d])5 GB/.test(l.text)), 'no D: drive, Chrome or 5 GB line');
  assert.ok(!/[\w.]+@[\w-]+\.|mailto:|uselai\.com/.test(html), 'no email address or domain written on the page');
  assert.ok(html.includes('After you approve, go back to the Ryagram tab (it says Desktop maker).'));
  assert.ok(html.includes('Needs about 1.5 GB free.'));
});

test("WEB 12-03: the page is for everyone, carries no L'Ai brand, says Game night (Beta) is in the app, and says the unsigned fact near the button", () => {
  assert.ok(nodes.includes('This page is for everyone who wants the Ryagram app on Windows.'));
  assert.ok(!/people testing|for testers/i.test(nodes.join('\n')), 'no tester-only wording');
  assert.match(html, /<span class="rg-wordmark" aria-hidden="true">Ryagram<\/span>/);
  assert.match(html, /<span>Ryagram\. Operated by L'Ai, LLC\.<\/span>/);
  assert.ok(!/L['\u2019]Ai\b(?!, LLC)/.test(html), "no L'Ai name except the plain legal name");
  assert.match(html, /<meta name="robots" content="noindex, nofollow">/);
  assert.ok(nodes.includes('Game night (Beta) is in the app.'));
  const at = n => nodes.indexOf(n);
  const unk = 'Windows will say "Unknown publisher" because the installer is not code-signed.';
  const lis = [...html.matchAll(/<li>([\s\S]*?)<\/li>/g)].map(m => m[1].replace(/<[^>]+>/g, ''));
  const grey = 'When Windows first shows a grey box titled "Open File - Security Warning" with "The publisher could not be verified", check that the file name is the one on this page, then press Run.';
  assert.ok(at(unk) > 0, 'the unsigned line is on the page');
  assert.ok(!/not yet been run on a PC other than/.test(html), 'T44 is gone (Ryan 12-03 23:19)');
  assert.ok(lis.includes(grey) && lis.indexOf(grey) === 1, 'the grey Open File - Security Warning step is step 2 of the steps');
  assert.ok(Math.abs(at(unk) - at('Not ready yet')) <= 4, 'the unsigned line is near the button');
  assert.ok(lines.some(l => l.text === 'Game night (Beta) is in the app.') && lines.some(l => l.text === unk) && lines.some(l => l.text === grey), 'listed in the words doc');
});
