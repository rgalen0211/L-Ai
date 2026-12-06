// WORKER 12-05 (Ryan's 21:00 help idea: one help source for the Help pages and the get_help connector tool).
// help-source/setup-help.json is the words. This test keeps them in shape:
// - every entry has the agreed fields;
// - the file is plain ASCII with no house names or folders;
// - safety refusals stay STOP entries whose steps never get around them;
// - every sentence an entry says the APP shows is really in the app's code. When the app's wording changes, this goes red,
//   so the help cannot quote a message the app no longer shows. A must-fail proves the check catches a changed message.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
const RAW = read('help-source/setup-help.json');
const SRC = JSON.parse(RAW);
const APP_FILES = ['tools/ryagram_signin.py', 'tools/verify_bundle.py', 'tools/mac_launcher.py', 'tools/desktop_maker.py'];
const KINDS = new Set(['steps', 'if-you-see']);
const PLATFORMS = new Set(['windows', 'mac', 'both']);
const SEE_SOURCES = new Set(['app', 'computer', 'site']);
const flat = s => s.replace(/\s+/g, ' ');

/** The 'see' sentences of app entries that are NOT in the given app code text. */
export function missingAppWords(src, codeText) {
  const code = flat(codeText);
  const out = [];
  for (const e of src.entries) if (e.see_source === 'app') for (const s of e.see) if (!code.includes(flat(s))) out.push(`${e.id}: ${s}`);
  return out;
}

/** The optional picture of an entry (GEO's screenshot plan 12-06). Absent is fine; when present it must be exactly
 * {file, alt, captured, on, by}: a bare PNG name equal to the entry id (it lives in help/img/, WEB's folder, as WEB's generator reads it), plain alt text, the capture date, what it was
 * captured on (a picture goes stale with every OS or installer change, like last_checked), and who captured it. Returns the problems. */
export const IMAGE_KEYS = ['alt', 'by', 'captured', 'file', 'on'];
export function imageProblems(e) {
  if (e.image === undefined) return [];
  const im = e.image, out = [];
  if (im === null || typeof im !== 'object' || Array.isArray(im)) return [`${e.id}: image is not an object`];
  const keys = Object.keys(im).sort();
  if (keys.join(',') !== IMAGE_KEYS.join(',')) out.push(`${e.id}: image keys ${keys.join(',')}`);
  if (im.file !== `${e.id}.png`) out.push(`${e.id}: image file must be ${e.id}.png (a bare name; the Help page serves it from help/img/, WEB's folder)`);
  if (typeof im.alt !== 'string' || im.alt.trim().length < 8 || im.alt.length > 200) out.push(`${e.id}: image alt (8 to 200 characters)`);
  if (typeof im.captured !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(im.captured)) out.push(`${e.id}: image captured date`);
  if (typeof im.on !== 'string' || im.on.trim().length < 3) out.push(`${e.id}: image on (what it was captured on)`);
  if (!['person', 'script'].includes(im.by)) out.push(`${e.id}: image by (person or script)`);
  return out;
}

test('an entry picture, when there is one, has exactly the agreed fields (GEO 12-06 plan)', () => {
  assert.deepEqual(SRC.entries.flatMap(imageProblems), []);
});

/** Pictures named by the source that are not in this tree (BUILDER 12-06 note: the file must land with its entry). */
export const missingImageFiles = (src, exists) => src.entries.filter(e => e.image && typeof e.image.file === 'string' && !exists(e.image.file)).map(e => `${e.id}: ${e.image.file}`);
export const IMAGE_DIR = 'help/img/';          // WEB's folder (tools/build-help-setup.py serves /help/img/<file>); BUILDER 00:34 caught the two sides disagreeing
const inTree = name => fs.existsSync(new URL(`../${IMAGE_DIR}${name}`, import.meta.url));

test('every picture the source names is in the tree', () => {
  assert.deepEqual(missingImageFiles(SRC, inTree), []);
});

test('MUST-FAIL: a picture named but not in the tree is caught', () => {
  const src = { entries: [{ id: 'mac-open-anyway', image: { file: 'mac-open-anyway.png' } }, { id: 'remove' }] };
  assert.deepEqual(missingImageFiles(src, () => false), ['mac-open-anyway: mac-open-anyway.png']);
  assert.deepEqual(missingImageFiles(src, () => true), []);
});

test('MUST-FAIL: a wrong picture field is caught', () => {
  const good = { id: 'mac-open-anyway', image: { file: 'mac-open-anyway.png', alt: 'The Mac says the developer cannot be verified', captured: '2026-12-08', on: 'macOS 12.7, Mac test build', by: 'person' } };
  assert.deepEqual(imageProblems(good), []);
  const bad = (patch) => imageProblems({ ...good, image: { ...good.image, ...patch } });
  assert.equal(bad({ file: 'other-entry.png' }).length, 1);
  assert.equal(bad({ file: 'help/setup/img/mac-open-anyway.png' }).length, 1);   // a path, not WEB's bare name
  assert.ok(/^[a-z0-9][a-z0-9-]*[.]png$/.test(good.image.file), "the good example also passes WEB's generator rule (build-help-setup.py figure())");
  assert.equal(bad({ file: 'https://example.com/x.png' }).length, 1);
  assert.equal(bad({ alt: '' }).length, 1);
  assert.equal(bad({ captured: 'today' }).length, 1);
  assert.equal(bad({ by: 'ai' }).length, 1);
  assert.equal(bad({ extra: 1 }).length, 1);
  assert.equal(imageProblems({ id: 'x', image: 'pic.png' }).length, 1);
});

test('the top of the file: version, date, help address, topics', () => {
  assert.equal(typeof SRC.version, 'number');
  assert.match(SRC.date, /^\d{4}-\d{2}-\d{2}$/);
  assert.equal(SRC.help_url, 'https://ryagram.com/help/');
  assert.ok(Array.isArray(SRC.topics) && SRC.topics.length > 0);
});

test('every entry has the agreed fields, and ids are unique anchors', () => {
  const ids = new Set();
  for (const e of SRC.entries) {
    assert.match(e.id, /^[a-z0-9]+(-[a-z0-9]+)*$/, `id ${e.id}`);
    assert.ok(!ids.has(e.id), `duplicate id ${e.id}`);
    ids.add(e.id);
    assert.ok(SRC.topics.includes(e.topic), `${e.id}: topic ${e.topic}`);
    assert.ok(PLATFORMS.has(e.platform), `${e.id}: platform`);
    assert.ok(KINDS.has(e.kind), `${e.id}: kind`);
    assert.ok(typeof e.title === 'string' && e.title.length > 0, `${e.id}: title`);
    assert.ok(Array.isArray(e.steps) && e.steps.length > 0 && e.steps.every(s => typeof s === 'string' && s.length > 0), `${e.id}: steps`);
    assert.ok(Array.isArray(e.see) && Array.isArray(e.match), `${e.id}: see and match`);
    assert.equal(typeof e.stop, 'boolean', `${e.id}: stop`);
    assert.ok(typeof e.last_checked === 'string' && e.last_checked.length > 0, `${e.id}: last_checked`);
    if (e.kind === 'if-you-see') {
      assert.ok(e.see.length > 0 && e.match.length > 0, `${e.id}: an if-you-see entry needs see and match`);
      assert.ok(SEE_SOURCES.has(e.see_source), `${e.id}: see_source`);
    }
  }
  assert.ok(ids.has('still-stuck'), 'the still-stuck entry answers a message nothing matches');
});

test('plain ASCII words, no house names, addresses or folders of this PC', () => {
  assert.ok(![...RAW].some(c => c.charCodeAt(0) > 127), 'ASCII only (no curly quotes or long dashes)');
  for (const bad of [/L'?Ai/, /uselai/i, /\bRyan\b/, /@/, /Ryagram-(scratch|logs|tools|output)/i, /[A-Za-z]:\\/, /\/Users\/[a-z]/i]) {
    assert.doesNotMatch(RAW, bad, String(bad));
  }
});

test('safety refusals are STOP entries whose steps never get around them', () => {
  const byId = Object.fromEntries(SRC.entries.map(e => [e.id, e]));
  for (const id of ['approval-address', 'tamper', 'mac-damaged']) assert.equal(byId[id]?.stop, true, `${id} must be stop`);
  const around = /(turn off|disable|chmod|xattr|sudo|--approval-host|edit the start|spctl|gatekeeper)/i;
  for (const e of SRC.entries) for (const s of e.steps) assert.doesNotMatch(s, around, `${e.id}: ${s}`);
  assert.ok(byId['approval-address'].steps.some(s => /Download the current Ryagram from ryagram\.com/.test(s)), 'approval-address: the step is the current download');
});

test('every sentence an entry says the APP shows is in the app code', () => {
  const code = APP_FILES.map(read).join('\n');
  assert.deepEqual(missingAppWords(SRC, code), []);
});

test('MUST-FAIL: a changed app message is caught', () => {
  const code = APP_FILES.map(read).join('\n').replace('I do not recognise, so I stopped', 'I do not trust, so I stopped');
  assert.deepEqual(missingAppWords(SRC, code), ['approval-address: The site sent an approval address I do not recognise, so I stopped. Nothing was stored.']);
});
