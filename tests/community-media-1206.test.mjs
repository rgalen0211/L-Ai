// BUILDER 12-06 (Ryan 11:53): Community shares recipes AND media that does not violate copyright. assets/community-rules.js checkMedia and checkReport.
// USER UPLOADS ARE CLOSED until counsel's items are done; only Ryagram's own posts pass the gate. Every rule has a case that FAILS if the rule is removed.
// Every name and file here is invented; no real media is read.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const win = {};
vm.runInNewContext(fs.readFileSync(path.join(root, 'assets/community-rules.js'), 'utf8'), { window: win, TextEncoder });
const CR = win.ryagramCommunityRules;
const HASH = 'a'.repeat(64);
const LISTS = { blocked: [{ name: 'Zorblax Chronicles' }], takendown: ['b'.repeat(64)] };
const plain = x => JSON.parse(JSON.stringify(x));

function good() {
  return {
    schema: CR.MEDIA_SCHEMA,
    title: 'The Gettysburg Address, read aloud',
    summary: 'A public-domain reading cut to the words of the speech.',
    kind: 'sound',
    file: { name: 'gettysburg-reading.mp3', type: 'audio/mpeg', bytes: 2_000_000, sha256: HASH },
    source: 'public_domain',
    licence: 'PDM-1.0',
    credit: 'Source: LibriVox, public domain in the U.S.',
    people: { real_people: 'none', minors: false, realistic_other: false },
    declaration: { declared: true, words: CR.MEDIA_DECLARATION },
    never: { declared: true, words: CR.NEVER_DECLARATION },
  };
}
const ours = edit => { const m = good(); if (edit) edit(m); return plain(CR.checkMedia(m, LISTS, 'ryagram')); };
const rules = r => [...new Set(r.problems.map(p => p.rule))].sort();

test('uploads are CLOSED: the switch is off, and a user upload is refused with the coming-soon sentence even when everything else is right', () => {
  assert.equal(CR.UPLOADS_OPEN, false);
  const r = plain(CR.checkMedia(good(), LISTS, 'user'));
  assert.deepEqual([r.status, rules(r)], ['refused', ['uploads_closed']]);
  assert.equal(r.problems[0].words, CR.WORDS.uploads_closed);
  assert.deepEqual(rules(plain(CR.checkMedia(good(), LISTS))), ['uploads_closed'], 'no "by" at all is a user upload');
});

test('a good Ryagram post is ready for a person to review, never published by the rules', () => {
  assert.deepEqual(ours(), { status: 'ready_for_review', problems: [], review: [] });
});

test('each source passes with a licence that fits it', () => {
  const cases = [
    ['my_own', 'CC-BY-4.0', m => { delete m.credit; m.kind = 'picture'; m.file = { name: 'my-garden.jpg', type: 'image/jpeg', bytes: 900_000, sha256: HASH }; m.title = 'My garden in May'; m.summary = 'A photo I took.'; }],
    ['open_licence', 'CC-BY-SA-4.0', m => { m.credit = 'Photo by an invented maker, CC BY-SA 4.0'; m.source_page = 'https://commons.example.test/file/x'; }],
    ['ryagram_data_film', 'CC-BY-4.0', m => { m.kind = 'video'; m.file = { name: 'county-growth.mp4', type: 'video/mp4', bytes: 9_000_000, sha256: HASH }; m.credit = 'Data: U.S. Census Bureau. Film: Ryagram.'; m.title = 'County growth 1969 to 2024'; }],
  ];
  for (const [src, lic, edit] of cases) {
    const r = ours(m => { m.source = src; m.licence = lic; edit(m); });
    assert.equal(r.status, 'ready_for_review', `${src}: ${JSON.stringify(r)}`);
  }
});

const FAULTS = [
  ['not an upload', m => { m.schema = 'x'; }, ['media_shape']],
  ['an unknown key', m => { m.url = 'x'; }, ['unknown_key']],
  ['a title too short', m => { m.title = 'ab'; }, ['media_title']],
  ['a summary too long', m => { m.summary = 'word '.repeat(101); }, ['media_summary']],
  ['no kind', m => { m.kind = 'document'; }, ['media_kind']],
  ['a file name with a folder', m => { m.file.name = 'clips/a.mp3'; }, ['file_name']],
  ['a file name with a parent step', m => { m.file.name = 'a..b.mp3'; }, ['file_name']],
  ['a file type that does not match the kind', m => { m.file.name = 'a.mp4'; m.file.type = 'video/mp4'; }, ['file_type']],
  ['a type that does not match the name', m => { m.file.type = 'text/html'; }, ['file_type']],
  ['a file too big', m => { m.file.bytes = 60 * 1024 * 1024; }, ['file_big']],
  ['no fingerprint', m => { m.file.sha256 = 'abc'; }, ['file_hash']],
  ['a file taken down before', m => { m.file.sha256 = 'b'.repeat(64); }, ['taken_down']],
  ['no source', m => { m.source = 'found_online'; }, ['source']],
  ['a licence that does not fit the source', m => { m.licence = 'CC-BY-4.0'; }, ['media_licence']],
  ['a NoDerivatives licence', m => { m.source = 'open_licence'; m.licence = 'CC-BY-ND-4.0'; m.source_page = 'https://x.example.test/p'; }, ['media_licence']],
  ['no credit for public domain', m => { delete m.credit; }, ['credit_needed']],
  ['an open licence with no licence page', m => { m.source = 'open_licence'; m.licence = 'CC-BY-4.0'; }, ['source_page_needed']],
  ['an open licence page that is not https', m => { m.source = 'open_licence'; m.licence = 'CC-BY-4.0'; m.source_page = 'http://x.example.test/p'; }, ['source_page_needed']],
  ['the declaration not ticked', m => { m.declaration.declared = false; }, ['declaration_media']],
  ['the declaration ticked against old words', m => { m.declaration.words = '1101m'; }, ['declaration_old']],
  ['the never-list not ticked', m => { delete m.never; }, ['never_ticked']],
  ['the never-list ticked against old words', m => { m.never.words = '1101n'; }, ['declaration_old']],
  ['people not said', m => { m.people = { real_people: 'some' }; }, ['people']],
  ['a realistic face or voice of someone else with no consent', m => { m.people.realistic_other = true; }, ['consent']],
  ['a web address in the title', m => { m.title = 'see www.example.test now'; }, ['web']],
  ['a blocked name in the summary', m => { m.summary = 'My Zorblax Chronicles fan cut.'; }, ['blocked']],
  ['a hidden character in the credit', m => { m.credit = 'Source: Libri' + String.fromCharCode(0x200b) + 'Vox'; }, ['invisible']],
];
for (const [what, edit, want] of FAULTS) {
  test(`MUST-FAIL: ${what} is refused for exactly the right reason`, () => {
    const r = ours(edit);
    assert.deepEqual([r.status, rules(r)], ['refused', want], JSON.stringify(r.problems));
  });
}

test('MUST-FAIL: a Ryagram data film offered by a user is refused (only Ryagram posts its own data films), on top of uploads being closed', () => {
  const m = good(); m.source = 'ryagram_data_film'; m.licence = 'CC-BY-4.0'; m.kind = 'video'; m.file = { name: 'x.mp4', type: 'video/mp4', bytes: 10, sha256: HASH };
  assert.deepEqual(rules(plain(CR.checkMedia(m, LISTS, 'user'))), ['data_film_ours', 'uploads_closed']);
});

test('MUST-FAIL: other people, and children, always go to a person (needs_review), with consent or without being refused', () => {
  const others = ours(m => { m.people.real_people = 'others'; });
  assert.deepEqual([others.status, others.review.map(x => x.rule)], ['needs_review', ['review_people']]);
  const face = ours(m => { m.people.realistic_other = true; m.people.consent = true; });
  assert.deepEqual([face.status, face.review.map(x => x.rule)], ['needs_review', ['review_people']]);
  const child = ours(m => { m.people.real_people = 'only_me'; m.people.minors = true; });
  assert.deepEqual([child.status, child.review.map(x => x.rule)], ['needs_review', ['review_minor']]);
});

// The report button.
const report = (reason, note) => plain(CR.checkReport({ schema: CR.REPORT_SCHEMA, item_id: 'card_12', reason, ...(note === undefined ? {} : { note }) }));
test('a report says what happens next: urgent reasons hide the item at once, copyright goes to the copyright notice page too, the rest wait for a person', () => {
  for (const r of CR.URGENT) assert.deepEqual([report(r).ok, report(r).next, report(r).words], [true, 'hide_now', CR.WORDS.report_urgent], r);
  assert.deepEqual([report('copyright').next, report('copyright').words], ['review_and_copyright_page', CR.WORDS.report_copyright]);
  for (const r of ['private_person', 'harassment', 'other']) assert.equal(report(r, 'It shows my house.').next, 'review', r);
  assert.deepEqual([...CR.URGENT].sort(), ['impersonation', 'minor', 'sexual_real_person']);
});
const BAD_REPORTS = [
  ['no reason on the list', { reason: 'dislike' }, 'report_reason'],
  ['an unknown key (a contact field)', { reason: 'other', email: 'x' }, 'unknown_key'],
  ['an item id that is a path', { reason: 'other', item_id: '../x' }, 'report_shape'],
  ['a note too long', { reason: 'other', note: 'z '.repeat(251) }, 'report_note'],
  ['a note with a link', { reason: 'other', note: 'see https' + '://x.test' }, 'report_note'],
  ['a note with an address', { reason: 'other', note: 'mail me at z' + String.fromCharCode(64) + 'x.test' }, 'report_note'],
  ['a note with a hidden character', { reason: 'other', note: 'a' + String.fromCharCode(0x202e) + 'b' }, 'report_note'],
];
for (const [what, extra, want] of BAD_REPORTS) {
  test(`MUST-FAIL: a report with ${what} is refused`, () => {
    const r = plain(CR.checkReport({ schema: CR.REPORT_SCHEMA, item_id: 'card_12', ...extra }));
    assert.equal(r.ok, false);
    assert.ok(r.problems.some(p => p.rule === want), JSON.stringify(r.problems));
  });
}

test('the declarations are short plain sentences a person can read in one go, and every media word is plain', () => {
  for (const k of ['media_declaration', 'never_declaration']) assert.ok(CR.WORDS[k].length <= 260, k);
  for (const [k, w] of Object.entries(CR.WORDS)) assert.doesNotMatch(w, /@|https?:|[A-Za-z]:\\|Ryagram-scratch/, k);
});
