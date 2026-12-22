// BUILDER 12-06: the Community rules (assets/community-rules.js) that WEB's Recipes page calls before a card can be shown.
// Every rule has a case that FAILS if the rule is removed: one good listing passes clean, and each planted fault gives exactly the rule it is for.
// The path / address / episode patterns are ported from Ryagram ryagram/recipe/portable.py; the shared case list below is checked against BOTH when
// RYAGRAM_ENGINE points at a Ryagram tree (else that one test says SKIPPED, not passed). Every name in this file is invented.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import vm from 'node:vm';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');
const win = {};
vm.runInNewContext(read('assets/community-rules.js'), { window: win, TextEncoder });
const CR = win.ryagramCommunityRules;
const SOURCES = JSON.parse(read('community-rules/preview-sources.json'));
const BLOCKED = JSON.parse(read('community-rules/blocked-names.json'));
const U = n => String.fromCharCode(n);

// Invented names only. The reviewers' real list starts empty (community-rules/blocked-names.json).
const LISTS = { sources: SOURCES.sources, blocked: [{ name: 'Zorblax Chronicles' }, { name: 'Captain Pellwick' }] };

function good() {
  return {
    schema: CR.SCHEMA,
    title: 'Every time a word is said',
    summary: 'Finds every moment a phrase is said in your own footage and cuts them together, one after another.',
    licence: { id: 'CC0-1.0', declared: true, words: CR.DECLARATION },
    preview: { kind: 'public_domain', source_id: 'sp-06', credit: 'Source: LibriVox, public domain in the U.S.' },
    recipe: {
      schema: 'ryagram.recipe/0',
      name: 'Every time a word is said',
      slots: [{ id: 'footage-1', label: 'Your footage', accepts: 'video', multiple: true }],
      find: { op: 'every', text: 'great news', unit: 'words', slots: ['footage-1'] },
      select: { min_length: 1, max_length: 8, min_seconds: 0.1, max_seconds: 4.0 },
      arrange: { order: 'text', join: 'cut', crossfade_ms: 0 },
      effects: { padding: { lead_ms: 100, trail_ms: 120 } },
      render: { preset: '720p30', crf: 23 },
    },
  };
}
const rules = r => r.problems.map(p => p.rule).sort();
const reviews = r => r.review.map(p => p.rule).sort();
// BUILDER 12-21: COMMUNITY_RULES_CAPTURE=<file> writes every listing checked here, one JSON line each, for the JS/SQL parity test
// (supabase/tests/test_community_posts_1221.py runs this file with it and checks the same listings against ryagram_private.community_listing_check).
const CAPTURE = process.env.COMMUNITY_RULES_CAPTURE;
const check = l => { if (CAPTURE) fs.appendFileSync(CAPTURE, JSON.stringify(l) + '\n'); return JSON.parse(JSON.stringify(CR.checkListing(l, LISTS))); };   // plain objects: the rules run in their own vm realm
function withFault(edit) { const l = good(); edit(l); return check(l); }

test('the lists are what the page loads: closed shapes, every source public domain with its credit, the blocked list starts empty', () => {
  assert.equal(SOURCES.schema, 'ryagram.community-preview-sources/0');
  assert.ok(SOURCES.sources.length >= 6);
  for (const s of SOURCES.sources) {
    assert.deepEqual(Object.keys(s).sort(), ['credit', 'id', 'kind', 'title']);
    assert.ok(CR.PREVIEW_KINDS.includes(s.kind));
    assert.match(s.credit, /^Source: .+, public domain in the U\.S\.$/);
  }
  assert.equal(new Set(SOURCES.sources.map(s => s.id)).size, SOURCES.sources.length, 'ids are unique');
  assert.deepEqual([BLOCKED.schema, BLOCKED.blocked], ['ryagram.community-blocked-names/0', []]);
});

test('a good listing is ready for a person to review, with nothing refused and nothing flagged (and never published by this file)', () => {
  const r = check(good());
  assert.deepEqual(r, { status: 'ready_for_review', problems: [], review: [] });
  assert.ok(!('publish' in CR) && !('published' in r), 'no publish path in the rules');
});

test('a preview may name its own plain file (WEB recipes-source), and still passes', () => {
  assert.equal(withFault(l => { l.preview.file = 'every-word-gettysburg.webp'; }).status, 'ready_for_review');
});

test('no preview yet (null, as WEB\'s draft cards have) passes; a missing preview key is still refused', () => {
  assert.equal(withFault(l => { l.preview = null; }).status, 'ready_for_review');
  assert.deepEqual(rules(withFault(l => { delete l.preview; })), ['preview_kind']);
});

test('WEB\'s public-domain sample phrase (9 words, from 1863) fits the phrase cap; one of 11 words does not', () => {
  assert.equal(withFault(l => { l.recipe.find.text = 'of the people, by the people, for the people'; }).status, 'ready_for_review');
  assert.deepEqual(rules(withFault(l => { l.recipe.find.text = 'of the people, by the people, for the people, shall not'; })), ['phrase_long']);
});

test('the shipped recipe shapes pass: v0 and v1 schema names, slots and find', () => {
  const r = check({ ...good(), recipe: { ...good().recipe, schema: 'ryagram.recipe/1' } });
  assert.equal(r.status, 'ready_for_review', JSON.stringify(r));
});

// One planted fault per rule. Each must give exactly the rules named (so a rule that is removed, or that fires on the wrong thing, is noticed).
const FAULTS = [
  ['not a listing', l => { l.schema = 'something-else'; }, ['shape']],
  ['an unknown key on the card', l => { l.video = 'x'; }, ['unknown_key']],
  ['an unknown key in the licence', l => { l.licence.extra = 1; }, ['unknown_key']],
  ['an unknown key in the preview', l => { l.preview.url = 'x'; }, ['unknown_key']],
  ['a title too short', l => { l.title = 'ab'; }, ['title']],
  ['a title too long', l => { l.title = 'a'.repeat(61); }, ['title']],
  ['a summary too short', l => { l.summary = 'short'; }, ['summary']],
  ['a licence not offered', l => { l.licence.id = 'All rights reserved'; }, ['licence']],
  ['an open licence Ryan has not picked (CC BY-SA, CC2 15:31)', l => { l.licence.id = 'CC-BY-SA-4.0'; }, ['licence']],
  ['no licence at all', l => { delete l.licence; }, ['licence']],
  ['the declaration not ticked', l => { l.licence.declared = 'yes'; }, ['declared']],
  ['the declaration ticked against old words', l => { l.licence.words = '1101a'; }, ['declaration_old']],
  ['a preview from somewhere else', l => { l.preview.kind = 'my_upload'; }, ['preview_kind']],
  ['a preview id not on the checked list', l => { l.preview.source_id = 'sp-99'; }, ['preview_source']],
  ['a listed id under the wrong kind', l => { l.preview.kind = 'ryagram_sample'; }, ['preview_source']],
  ['a credit that is not the list\'s', l => { l.preview.credit = 'Source: LibriVox'; }, ['preview_credit']],
  ['a preview file that is a path', l => { l.preview.file = '../img/x.png'; }, ['preview_file']],
  ['a preview file that is an address', l => { l.preview.file = 'https' + '://x.test/a.png'; }, ['preview_file']],
  ['a preview file that is not a picture or a short film', l => { l.preview.file = 'preview.html'; }, ['preview_file']],
  ['not a recipe', l => { l.recipe = { schema: 'ryagram.recipe/9', name: 'x', slots: [] }; }, ['recipe_shape']],
  ['a recipe too big', l => { l.recipe.notes = Array.from({ length: 400 }, () => 'zed '.repeat(45)); }, ['recipe_big']],
  ['a song recipe with lyric lines', l => { l.recipe.song = { lines: [{ t: 1, text: 'la la' }] }; }, ['song']],
  ['a hidden character in the title', l => { l.title = 'Every' + U(0x200b) + ' time'; }, ['invisible']],
  ['a right-to-left override in a slot label', l => { l.recipe.slots[0].label = 'Your ' + U(0x202e) + 'footage'; }, ['invisible']],
  ['a long text in the recipe', l => { l.recipe.slots[0].label = 'your own '.repeat(23); }, ['long_text']],
  ['a media file name', l => { l.recipe.slots[0].label = 'clip.mp4'; }, ['media']],
  ['a lyric file name', l => { l.recipe.name = 'song timing.lrc'; }, ['media']],
  ['embedded data', l => { l.recipe.name = 'data:image/png;base64,AAAA'; }, ['data_uri']],
  ['a long base64 run', l => { l.recipe.slots[0].label = 'A'.repeat(150); }, ['base64']],
  ['a web address in the summary', l => { l.summary = 'See https' + '://example.test/x for the original idea here.'; }, ['web']],
  ['a file address', l => { l.recipe.name = 'file:///c/x'; }, ['path']],
  ['a file address with no slashes (only the file: rule sees it; tests/community_rules_mutants.mjs)', l => { l.recipe.name = 'file:notes'; }, ['path']],
  ['an e-mail address', l => { l.summary = 'Write to zed' + U(64) + 'example.test about this recipe please.'; }, ['email']],
  ['a drive path', l => { l.recipe.slots[0].label = 'D:' + U(92) + 'films'; }, ['path']],
  ['a folder path', l => { l.recipe.slots[0].label = 'from /home/zed/films'; }, ['path']],
  ['an episode number', l => { l.recipe.name = 'Best of S02E05'; }, ['episode']],
  ['a phrase with too many words', l => { l.recipe.find.text = 'one two three four five six seven eight nine ten eleven'; }, ['phrase_long']],
  ['a phrase too long', l => { l.recipe.find.text = 'supercalifragilistic'.repeat(5); }, ['phrase_long']],
  ['a blocked name in the title', l => { l.title = 'Zorblax Chronicles moments'; }, ['blocked']],
  ['a blocked name in the phrase, folded', l => { l.recipe.find.text = 'captain  PELLWICK!'; }, ['blocked']],
  ['a blocked name in a slot label', l => { l.recipe.slots[0].label = 'Your zorblax-chronicles footage'; }, ['blocked']],
];
for (const [what, edit, want] of FAULTS) {
  test(`MUST-FAIL: ${what} is refused for exactly the right reason`, () => {
    const r = withFault(edit);
    assert.equal(r.status, 'refused', JSON.stringify(r));
    assert.deepEqual([...new Set(rules(r))], want, JSON.stringify(r.problems));
    for (const p of r.problems) assert.ok(p.words.startsWith(CR.WORDS[p.rule]), 'every problem is told in its own plain sentence');
  });
}

// The soft signs: not refused, but a person must look.
const REVIEWS = [
  ['a quoted title in the summary', l => { l.summary = 'Cuts every time someone says "the big wave" in your film.'; }, ['review_quote']],
  ['a trademark sign', l => { l.title = 'Wave moments' + U(0x2122); }, ['review_mark']],
  ['a (c) mark', l => { l.summary = 'Every greeting in your footage (c) whoever made it, cut together.'; }, ['review_mark']],
  ['a show word', l => { l.summary = 'Every greeting from the whole season of your footage, cut together.'; }, ['review_word']],
  ['the word episodes with no number (CC2 15:31)', l => { l.summary = 'Every greeting from all the episodes of your footage, cut together.'; }, ['review_word']],
  ['a run of capitalised words in the summary', l => { l.summary = 'Every time the crew of Mount Zelber says hello in your footage.'; }, ['review_names']],
  ['a name-like phrase', l => { l.recipe.find.text = 'Hello Pellbrook'; }, ['review_names']],
];
for (const [what, edit, want] of REVIEWS) {
  test(`MUST-FAIL: ${what} goes to a person (needs_review), not through`, () => {
    const r = withFault(edit);
    assert.deepEqual([r.status, r.problems, reviews(r)], ['needs_review', [], want], JSON.stringify(r));
  });
}

test('capitalisation is not over-read: a sentence start, a one-word name and the title case of a title do not send a card to review', () => {
  for (const s of ['Finds every moment a phrase is said. Then it cuts them together in order.', 'Every hello in your footage, from Monday on, in order.']) {
    const r = withFault(l => { l.summary = s; });
    assert.deepEqual([r.status, r.review], ['ready_for_review', []], s);
  }
  assert.equal(withFault(l => { l.title = 'Every Time A Word Is Said'; }).status, 'ready_for_review');
});

test('a person sees each sentence once, refusals first', () => {
  const r = withFault(l => { l.title = 'ab'; l.recipe.slots[0].label = 'a.mp4'; l.recipe.slots.push({ id: 'b', label: 'b.mp4', accepts: 'video' }); l.summary = 'Every hello from the season, with "big wave" quoted.'; });
  assert.deepEqual([...CR.sentences(r)], [CR.WORDS.title, CR.WORDS.media, CR.WORDS.review_quote, CR.WORDS.review_word]);
});

test('every word a person can see is plain: no address, no path, no house folder, none longer than 160 characters (a declaration 260)', () => {
  for (const [k, w] of Object.entries(CR.WORDS)) {
    assert.ok(w.length <= (/declaration$/.test(k) ? 260 : 160), k);         // the declarations a person ticks may run to two short sentences
    assert.doesNotMatch(w, /@|https?:|[A-Za-z]:\\|Ryagram-scratch|\.(mp4|json)\b/, k);
  }
});

test('the rules file holds no network or storage call (pure functions only)', () => {
  const src = read('assets/community-rules.js');
  assert.doesNotMatch(src, /\bfetch\s*\(|XMLHttpRequest|localStorage|sessionStorage|indexedDB|document\.|navigator\.|import\s*\(|\beval\s*\(|new Function/);
  assert.equal([...src].filter(c => c.charCodeAt(0) > 127).length, 0, 'ASCII only: every special character is written as an escape');
});

// The shared case list with Ryagram's portable.py: the SAME strings must be refused (or not) by both. Only the patterns both files hold are listed.
const SHARED = [
  ['Your footage', false], ['great news', false], ['and/or', false], ['two..three', false],
  ['C:/films', true], ['D:' + U(92) + 'x', true], [U(92) + U(92) + 'server' + U(92) + 'share', true], ['a' + U(92) + 'b', true],
  ['from /home/zed/films', true], ['../up', true], ['S01E02', true], ['s1e2 bits', true], ['season 3', true], ['episode 12', true], ['ep. 4', true],
  ['http' + '://x.test', true], ['www.x.test', true], ['zed' + U(64) + 'x.test', true], ['clip.mp4', true], ['song.MP3 here', true], ['notes.srt', true],
];
test('the shared case list: the ported patterns refuse exactly what portable.py refuses (JS side)', () => {
  for (const [s, bad] of SHARED) {
    const r = withFault(l => { l.recipe.slots[0].label = s; });
    assert.equal(r.status === 'refused', bad, `${JSON.stringify(s)}: ${JSON.stringify(r.problems)}`);
  }
});

const ENGINE = process.env.RYAGRAM_ENGINE;
const PORTABLE = ENGINE && path.join(ENGINE, 'ryagram', 'recipe', 'portable.py');
const SKIP = (!ENGINE && 'RYAGRAM_ENGINE not set: SKIPPED, not passed') || (!fs.existsSync(PORTABLE) && `${PORTABLE} not found: SKIPPED, not passed`);
test('the shared case list: Ryagram portable.py gives the same answers (engine side)', { skip: SKIP }, () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'community-rules-'));
  try {
    const cases = path.join(dir, 'cases.json');
    fs.writeFileSync(cases, JSON.stringify(SHARED.map(([s]) => s)));
    const py = 'import json,sys\nsys.path.insert(0, sys.argv[1])\nfrom ryagram.recipe import portable\n' +
      'print(json.dumps([bool(portable.problems({"slots": [{"label": s}]})) for s in json.load(open(sys.argv[2], encoding="utf-8"))]))\n';
    const r = spawnSync(process.env.PYTHON || 'python', ['-I', '-B', '-c', py, ENGINE, cases], { encoding: 'utf8', timeout: 60000 });
    assert.equal(r.status, 0, r.stderr);
    assert.deepEqual(JSON.parse(r.stdout), SHARED.map(([, bad]) => bad));
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});

// The SERVER copy (supabase/functions/_shared/community_rules.ts, made by tools/sync-community-rules.mjs): the same bytes as the page's file, so a
// function that later accepts an upload or a report runs exactly the page's checks. Nothing imports it yet (uploads are closed).
test('the server copy equals the page file and the lists, byte for byte (run node tools/sync-community-rules.mjs after any change)', async () => {
  const { want } = await import('../tools/sync-community-rules.mjs');
  const have = read('supabase/functions/_shared/community_rules.ts').replace(/\r\n/g, '\n');
  assert.equal(have, want());
  const body = have.split('// ---- BEGIN assets/community-rules.js\n')[1].split('\n// ---- END assets/community-rules.js')[0];
  assert.equal(body, read('assets/community-rules.js').replace(/\r\n/g, '\n').replace(/\n$/, ''));
});

test('MUST-FAIL: a server copy that drifts from the page file (one rule changed by hand) is noticed', async () => {
  const { render } = await import('../tools/sync-community-rules.mjs');
  const js = read('assets/community-rules.js');
  const drifted = render(js.replace('phraseWords: 10', 'phraseWords: 99'), read('community-rules/preview-sources.json'), read('community-rules/blocked-names.json'));
  assert.notEqual(drifted, read('supabase/functions/_shared/community_rules.ts').replace(/\r\n/g, '\n'));
  const lists = render(js, read('community-rules/preview-sources.json'), JSON.stringify({ blocked: [{ name: 'Zorblax Chronicles' }] }));
  assert.notEqual(lists, read('supabase/functions/_shared/community_rules.ts').replace(/\r\n/g, '\n'), 'a list change is noticed too');
});

// CC2 15:31: the licence list is Ryan's legal pick (addendum item 10a), so it is pinned exactly: a third licence added by hand fails here.
test('the recipe licences are exactly the two Ryan is asked about, in order', () => {
  assert.deepEqual([...CR.LICENCES], ['CC0-1.0', 'CC-BY-4.0']);
});

// tests/community_rules_mutants.mjs: the preview kinds and the declaration version are part of Ryan's legal pick too (addendum items 10a and 10c),
// so they are pinned exactly: a third preview kind, or a new declaration version without its new words, fails here.
test('the preview kinds are exactly public domain and a Ryagram sample', () => {
  assert.deepEqual([...CR.PREVIEW_KINDS], ['public_domain', 'ryagram_sample']);
});
test('the declaration a listing ticks is version 1206a (new words need a new version, and a new version needs this line changed)', () => {
  assert.equal(CR.DECLARATION, '1206a');
});
