// "Ryagram for Windows": the download card on the account page, TESTER ACCOUNTS ONLY (assets/app-device.js windowsAppSection, assets/windows-release.js; NEXT-WEB 118; behind desktopApp, off).
// What it guarantees: hidden for a non-tester, shown for a tester; the button is OFF until a release record carries an https address, a safe file name and a 64-hex SHA-256; the Run-anyway rule (CC1 16:17) and the
// three plain steps are on the card; the personal-use notice has a slot that stays hidden until the lawyer's wording is put in; and the page makes no network call (the download is a plain link).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { createFakeClient } = require('./fake-supabase.js');
const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const win = {};
for (const f of ['app-device.js', 'app-data.js', 'windows-release.js']) vm.runInNewContext(read(`assets/${f}`), { window: win, URL, setTimeout, clearTimeout, setInterval, clearInterval });
const D = win.ryagramDevice;
const SHA = 'a'.repeat(64);
const GOOD = { url: 'https://example.test/files/Ryagram-for-Windows-1.zip', fileName: 'Ryagram-for-Windows-1.zip', sizeMb: 212, sha256: SHA, personalUseNotice: null };

// a tiny element builder: enough to read what the card would show
const h = (tag, attrs, ...kids) => ({ tag, attrs: (attrs && !Array.isArray(attrs) && typeof attrs === 'object' && !attrs.tag) ? attrs : {}, kids: ((attrs && attrs.tag) || typeof attrs === 'string' ? [attrs, ...kids] : kids).flat(Infinity).filter(x => x != null && x !== false) });
const text = n => (typeof n === 'string' ? n : n.kids.map(text).join(''));
const all = (n, pred, out = []) => { if (typeof n !== 'string') { if (pred(n)) out.push(n); n.kids.forEach(k => all(k, pred, out)); } return out; };
const card = async (seed, release) => {
  win.ryagramWindowsApp = release;
  const ui = D.create({ h, data: win.ryagramData(createFakeClient(seed)), busy: async () => {}, showError: () => {}, errorLine: () => h('p'), date: x => x, whoami: async () => 'sam@example.test' });
  return ui.windowsAppSection();
};
const TESTER = { account_settings: [{ owner_id: 'u-ryan', upload_retention: 'keep', local_compute: true }] };

test('WHO SEES IT: a non-tester gets no card; a tester does', async () => {
  assert.equal(await card({}, GOOD), null);
  assert.equal(await card({ account_settings: [{ owner_id: 'u-ryan', local_compute: false }] }, GOOD), null);
  const c = await card(TESTER, GOOD);
  assert.ok(c && text(c).includes('Ryagram for Windows'));
});

test('READY ONLY WITH A SAFE RELEASE: an https address, a plain file name and a 64-hex SHA-256; anything else keeps the button off', () => {
  assert.equal(D.windowsReady(GOOD), true);
  for (const bad of [null, {}, { ...GOOD, url: null }, { ...GOOD, url: 'http://example.test/a.zip' }, { ...GOOD, url: 'javascript:alert(1)' }, { ...GOOD, url: 'https://x.test/a b.zip' }, { ...GOOD, fileName: null },
                     { ...GOOD, fileName: '../x.zip' }, { ...GOOD, fileName: 'a/b.zip' }, { ...GOOD, sha256: null }, { ...GOOD, sha256: 'A'.repeat(64) }, { ...GOOD, sha256: 'a'.repeat(63) }]) assert.equal(D.windowsReady(bad), false, JSON.stringify(bad));
});

test('BEFORE A FILE IS HOSTED (an empty record): the button is off and says Not ready yet; there is no link', async () => {
  const rel = { url: null, fileName: null, sizeMb: null, unpackedMb: null, sha256: null, personalUseNotice: null };
  const c = await card(TESTER, rel);
  assert.equal(all(c, n => n.tag === 'a').length, 0, 'no download link');
  const b = all(c, n => n.tag === 'button')[0];
  assert.equal(text(b), 'Not ready yet');
  assert.equal(b.attrs.disabled, true);
  assert.match(text(c), /The download appears here when it is ready\./);
  assert.match(text(c), /shown here when the file is ready/);
});

test('THE COMMITTED RECORD IS THE BETA SETUP (WEB 12-03): the plain https address on download.ryagram.com, the exact file name, size (185.2 MB = 194,187,072 bytes) and SHA-256 of Ryagram-Setup-0.1-beta.exe; a tester card shows a link to it with the name, size and hash on screen', async () => {
  const w2 = {}; vm.runInNewContext(read('assets/windows-release.js'), { window: w2 });
  const rel = JSON.parse(JSON.stringify(w2.ryagramWindowsApp));
  assert.deepEqual(rel, { url: 'https://download.ryagram.com/Ryagram-Setup-0.1-beta.exe', fileName: 'Ryagram-Setup-0.1-beta.exe', sizeMb: 185, sizeBytes: 194187072, unpackedMb: null, sha256: '114d3d5ba027d4b5f3e61cccdb32bbf16262dbdae03d78e81ab03822682121d7', personalUseNotice: null });
  assert.equal(D.windowsReady(rel), true);
  assert.equal(D.viaDownloadFunction(rel), false, 'a plain https address, not the invite-only function');
  const c = await card(TESTER, rel);
  const links = all(c, n => n.tag === 'a' && n.attrs.href === rel.url);
  assert.equal(links.length, 1, 'one link to the file');
  assert.equal(text(links[0]), 'Download Ryagram for Windows');
  assert.ok(text(c).includes('Ryagram-Setup-0.1-beta.exe') && text(c).includes(rel.sha256), 'the file name and SHA-256 are on screen');
  assert.ok(text(c).includes('185.2 MB (194,187,072 bytes)'), 'the exact size is on screen');
});

test('A READY CARD: one https link with the file name, the name and SHA-256 on screen, and the size in plain words', async () => {
  const c = await card(TESTER, GOOD);
  const links = all(c, n => n.tag === 'a');
  assert.equal(links.length, 1);
  assert.equal(links[0].attrs.href, GOOD.url);
  assert.equal(links[0].attrs.download, GOOD.fileName);
  assert.equal(text(links[0]), 'Download Ryagram for Windows');
  const t = text(c);
  assert.ok(t.includes(GOOD.fileName) && t.includes(SHA));
  assert.match(t, /about 212 MB\. The listening model is downloaded separately, the first time you run it\./);
  assert.equal(all(c, n => n.tag === 'button').length, 0, 'no disabled button once it is ready');
});

test('THE THREE PLAIN STEPS AND THE RUN-ANYWAY RULE (CC1 16:17): the steps match CONNECT\'s and FACES\' words (FACES 18:54: check step before Open it, space needed, Chrome and memory for site films, undo line); Run anyway only if the name and SHA-256 match; anyone else asking, say no', async () => {
  const t = text(await card(TESTER, GOOD));
  for (const s of ['unzip it into a folder', 'double-click Open Ryagram', 'Windows protected your PC', 'More info, then Run anyway', 'but only if the file name is exactly', 'and the SHA-256 matches',
                   'If anyone else ever asks you to press Run anyway, say no.', 'Download the listening model', 'Balanced is already chosen for you, about 464 MB', 'Sign in to Ryagram', 'approve the code on this website',
                   'Get-FileHash ' + GOOD.fileName + ' -Algorithm SHA256', 'the listening model (Balanced is about 464 MB)', 'looks like a small window or gear icon', 'the only file to double-click', 'Check it.', 'must equal the SHA-256 above',
                   'need nothing more', 'Google Chrome installed and about 5 GB of free memory', 'To remove it, delete the folder', 'Remove this computer', 'just below this card']) assert.ok(t.includes(s), s);
  const steps = all(await card(TESTER, GOOD), n => n.tag === 'ol');
  assert.equal(steps[0].kids.length, 4, 'four steps');
});

test('NOT READY: the check line keeps a placeholder, and the check step comes before Open it', async () => {
  const t = text(await card(TESTER, null));
  assert.ok(t.includes('Get-FileHash <the file> -Algorithm SHA256'));
  assert.ok(t.indexOf('Check it.') < t.indexOf('Open it.'));
});

test('THE PERSONAL-USE NOTICE SLOT (wording is the lawyer\'s, never a session\'s): present and hidden until a notice is put in; the card itself writes none', async () => {
  const hidden = all(await card(TESTER, GOOD), n => n.attrs && n.attrs['data-slot'] === 'personal-use-notice')[0];
  assert.ok(hidden, 'the slot exists');
  assert.equal(hidden.attrs.hidden, true);
  assert.equal(text(hidden), '');
  const shown = all(await card(TESTER, { ...GOOD, personalUseNotice: 'LAWYER WORDING GOES HERE' }), n => n.attrs && n.attrs['data-slot'] === 'personal-use-notice')[0];
  assert.equal(shown.attrs.hidden, false);
  assert.equal(text(shown), 'LAWYER WORDING GOES HERE');
  assert.doesNotMatch(read('assets/app-device.js').replace(/\/\/.*$/gm, ''), /personal use only|not for resale|licen[sc]ed to you/i);          // no session wrote notice text
});

test('NO NETWORK UNTIL THE BUTTON, NO HTML: drawing the card makes no call; the only call is the invite-only download button\'s, through the data layer and then one checked navigation (tests/windows-download.test.mjs); it writes only text nodes', () => {
  const src = read('assets/app-device.js');
  const card = src.slice(src.indexOf('async function windowsAppSection'), src.indexOf('// ---- admin: who is a tester'));
  const code = card.replace(/\/\/.*$/gm, '');
  assert.doesNotMatch(code, /fetch\(|XMLHttpRequest|sendBeacon|innerHTML|insertAdjacentHTML|localStorage|location\./);
  assert.equal((code.match(/data\.requestAppDownload\(/g) || []).length, 1, 'one request, inside the button\'s handler');
  assert.equal((code.match(/\bnavigate\(/g) || []).length, 1, 'one navigation, with the checked link');
  assert.ok(code.indexOf('data.requestAppDownload(') > code.indexOf('onclick: async event'), 'the request is inside the click handler, never at draw time');
  assert.doesNotMatch(read('assets/windows-release.js').replace(/\/\/.*$/gm, ''), /fetch\(|XMLHttpRequest|http:/);
});

test('WIRING: the card is added only behind desktopApp (off), before the computers list; the release file loads before the device script', () => {
  const lib = read('assets/app-library.js');
  assert.match(lib, /if \(desktopOn\(\)\) \{ const windows = await deviceUi\(\)\.windowsAppSection\(\); if \(windows\) sections\.push\(windows\); \}/);
  assert.ok(lib.indexOf('windowsAppSection') < lib.indexOf('computersSection'));
  assert.match(read('assets/ryagram-config.js'), /desktopApp: true,/);
  const html = read('app/index.html');
  assert.ok(html.indexOf('windows-release.js') > 0 && html.indexOf('windows-release.js') < html.indexOf('app-device.js'));
});

test('SPACE NEEDED IS DERIVED, NEVER HARD-CODED (CONNECT 20:02 found "582 MB / 1.1 GB" on a 736 MB bundle): the card says what the release record says; with no usable unpackedMb it gives no number', async () => {
  // the figures: the app unzipped + the 464 MB listening model, in tenths of a GB, plus a tenth of headroom
  assert.equal(D.MODEL_MB, 464);
  assert.equal(D.freeGb(736), 1.3);                 // CONNECT's shipped bundle: 736 MB unzipped -> about 1.3 GB free with the listening model
  assert.equal(D.freeGb(582), 1.2);
  assert.equal(D.freeGb(100), 0.7);
  const rel = { ...GOOD, unpackedMb: 736 };
  assert.equal(D.spaceWords(rel), 'It needs about 736 MB unpacked, plus the listening model (Balanced is about 464 MB): about 1.3 GB free in all.');
  const t = text(await card(TESTER, rel));
  assert.ok(t.includes('about 736 MB unpacked') && t.includes('about 1.3 GB free in all'), 'the card shows the record\'s figures');
  assert.ok(!t.includes('582') && !t.includes('1.1 GB'), 'the old hard-coded figures are gone');
  // no usable number: the sentence has no figure to go stale
  for (const bad of [GOOD, { ...GOOD, unpackedMb: null }, { ...GOOD, unpackedMb: 0 }, { ...GOOD, unpackedMb: -5 }, { ...GOOD, unpackedMb: 7.5 }, { ...GOOD, unpackedMb: '736' }, { ...GOOD, unpackedMb: 999999 }, null, undefined]) {
    const s = D.spaceWords(bad);
    assert.equal(s, 'It needs room for the unzipped app and the listening model (Balanced is about 464 MB).', JSON.stringify(bad));
    assert.doesNotMatch(s, /\d+ MB unpacked|GB free/);
  }
  // the source has no hard-coded size left
  assert.doesNotMatch(read('assets/app-device.js').replace(/^\s*\/\/.*$/gm, ''), /about 582|about 1\.1 GB/);
});
