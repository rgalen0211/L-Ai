// WEB 12-06 (Ryan's 11:50 line, Community beta 1): the read-only Recipes page. A recipe is data from a stranger: it holds slots, Ryagram's own operations and the words to say, and NOTHING else
// (ENGINE-RECIPE-FORMAT-V0 section 2 and 3). This test holds every recipe file on the page to those rules (a light mirror of ENGINE's closed schema; BUILDER's community checks are added when they land)
// and holds the page to: generated from the source, unlisted draft (noindex, linked from nowhere), no script, a download link per recipe and nothing else. Page words are FOR RYAN'S YES.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync, execFileSync } from 'node:child_process';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const rd = f => fs.readFileSync(path.join(root, f), 'utf8').replace(/\r\n/g, '\n');
const source = JSON.parse(rd('recipes-source/recipes.json'));
const FILES = 'landing-drafts/recipes/files';
const page = rd('landing-drafts/recipes/index.html');

const KEYS = {
  top: ['schema', 'name', 'slots', 'find', 'select', 'arrange', 'effects', 'render'],
  slot: ['id', 'label', 'accepts', 'multiple'],
  find: ['op', 'text', 'unit', 'slots'],
  select: ['min_length', 'max_length', 'min_seconds', 'max_seconds', 'speakers'],
  speakers: ['include', 'exclude'],
  arrange: ['order', 'join', 'crossfade_ms'],
  effects: ['padding'],
  padding: ['lead_ms', 'trail_ms'],
  render: ['preset', 'crf'],
};
const FORBIDDEN_NAMES = /^(path|url|uri|href|src|file|filename|command|cmd|script|exec|shell|download|plugin|media|video|audio|transcript|timestamp|library_id|source_label)$/i;
const BAD_TEXT = /[\\/:<>|"]/;                       // slash, backslash, colon, angle brackets, pipe, double quote
const MEDIA = /\.(mp4|mkv|mov|avi|m4a|mp3|wav|webm|rmvb|srt|vtt|lrc|exe|bat|cmd|ps1|sh|js|zip)\b|https?:|www\./i;
const COPYRIGHTED = /\b(Disney|Spotify|Netflix|Marvel|Beatles|Taylor Swift|Star Wars|Harry Potter)\b/i;

function recipeProblems(r, bytes = 0) {
  const bad = [];
  if (bytes > 64 * 1024) bad.push('over 64 KB');
  const closed = (o, keys, where) => { if (!o || typeof o !== 'object' || Array.isArray(o)) { bad.push(`${where}: not an object`); return; }
    for (const k of Object.keys(o)) { if (!keys.includes(k)) bad.push(`${where}: unknown key ${k}`); if (FORBIDDEN_NAMES.test(k)) bad.push(`${where}: forbidden key name ${k}`); } for (const k of keys) if (!(k in o)) bad.push(`${where}: missing ${k}`); };
  closed(r, KEYS.top, 'recipe');
  if (r.schema !== 'ryagram.recipe/0') bad.push('schema');
  for (const s of r.slots || []) { closed(s, KEYS.slot, 'slot'); if (!/^[a-z][a-z0-9-]{0,23}$/.test(s.id || '') || /\.\./.test(s.id || '')) bad.push(`slot id ${s.id}`); if (!['video', 'audio-video'].includes(s.accepts)) bad.push('accepts'); }
  if (!Array.isArray(r.slots) || r.slots.length < 1 || r.slots.length > 8) bad.push('1 to 8 slots');
  closed(r.find, KEYS.find, 'find'); closed(r.select, KEYS.select, 'select'); closed(r.select && r.select.speakers, KEYS.speakers, 'speakers');
  closed(r.arrange, KEYS.arrange, 'arrange'); closed(r.effects, KEYS.effects, 'effects'); closed(r.effects && r.effects.padding, KEYS.padding, 'padding'); closed(r.render, KEYS.render, 'render');
  if (r.find && r.find.op !== 'words') bad.push('find.op');
  const declared = new Set((r.slots || []).map(s => s.id)), used = new Set(r.find && r.find.slots || []);
  for (const u of used) if (!declared.has(u)) bad.push(`slot ${u} used but not declared`);
  for (const d of declared) if (!used.has(d)) bad.push(`slot ${d} declared but not used`);
  const texts = [r.name, r.find && r.find.text, ...(r.slots || []).map(s => s.label), ...(r.select && r.select.speakers ? [...r.select.speakers.include, ...r.select.speakers.exclude] : [])];
  for (const t of texts) { if (typeof t !== 'string' || !t.trim()) bad.push('empty text'); else { if (BAD_TEXT.test(t)) bad.push(`text has a path or markup character: ${t}`); if (MEDIA.test(t)) bad.push(`text names a file or address: ${t}`); if (COPYRIGHTED.test(t)) bad.push(`text names a copyrighted work: ${t}`); } }
  const s = r.select || {};
  if (!(s.min_length >= 1 && s.max_length >= s.min_length)) bad.push('length range');
  if (!(s.min_seconds >= 0 && s.max_seconds >= s.min_seconds)) bad.push('seconds range');
  const a = r.arrange || {};
  if (!['cut', 'crossfade'].includes(a.join)) bad.push('join'); if (a.order !== 'text') bad.push('order');
  if ((a.join === 'crossfade') !== (a.crossfade_ms > 0) || a.crossfade_ms < 0 || a.crossfade_ms > 500) bad.push('crossfade_ms must be above 0 exactly when the join is crossfade, at most 500');
  const p = (r.effects || {}).padding || {};
  if (!(p.lead_ms >= 0 && p.lead_ms <= 1000 && p.trail_ms >= 0 && p.trail_ms <= 1000)) bad.push('padding');
  if (!['720p30', '1080p30'].includes((r.render || {}).preset) || !((r.render || {}).crf >= 16 && r.render.crf <= 30)) bad.push('render');
  return bad;
}

const good = () => JSON.parse(fs.readFileSync(path.join(root, FILES, 'sample-phrase-strung.json'), 'utf8'));

test('every recipe on the page is a closed recipe: only the allowed keys, a clean phrase, no path, address, media or copyrighted name', () => {
  assert.ok(source.recipes.length >= 1);
  for (const x of source.recipes) {
    const f = path.join(root, FILES, `${x.id}.json`);
    const buf = fs.readFileSync(f);
    assert.deepEqual(recipeProblems(JSON.parse(buf.toString('utf8')), buf.length), [], x.id);
  }
});

test('MUST-FAIL: an extra command key, a path in the phrase, an address, an unused slot, a crossfade that does not fit the join and a media file name are each caught', () => {
  const m = fn => { const r = good(); fn(r); return recipeProblems(r); };
  assert.ok(m(r => { r.command = 'del'; }).some(p => /unknown key command/.test(p)));
  assert.ok(m(r => { r.render.script = 'x'; }).some(p => /forbidden key name script/.test(p)));
  assert.ok(m(r => { r.find.text = 'C:\\Users\\x\\a'; }).some(p => /path or markup/.test(p)));
  assert.ok(m(r => { r.find.text = 'see https://example.org'; }).some(p => /file or address|path or markup/.test(p)));
  assert.ok(m(r => { r.find.text = 'clip one.mp4'; }).some(p => /file or address/.test(p)));
  assert.ok(m(r => { r.slots.push({ id: 'source-2', label: 'More', accepts: 'video', multiple: false }); }).some(p => /declared but not used/.test(p)));
  assert.ok(m(r => { r.arrange.join = 'cut'; }).some(p => /crossfade_ms must be/.test(p)));
  assert.ok(m(r => { r.name = 'A Star Wars cut'; }).some(p => /copyrighted/.test(p)));
  assert.ok(recipeProblems(good(), 70 * 1024).some(p => /64 KB/.test(p)));
  assert.deepEqual(recipeProblems(good()), []);
});

test('the page equals what the generator makes from the source, has a download link per recipe and no other file link', () => {
  assert.equal(spawnSync('python', [path.join(root, 'tools', 'build-recipes.py'), '--check'], { encoding: 'utf8' }).status, 0);
  const links = [...page.matchAll(/href="(\/landing-drafts\/recipes\/files\/[^"]+)"/g)].map(m => m[1]).sort();
  assert.deepEqual(links, source.recipes.map(x => `/landing-drafts/recipes/files/${x.id}.json`).sort());
  const onDisk = fs.readdirSync(path.join(root, FILES)).sort();
  assert.deepEqual(onDisk, source.recipes.map(x => `${x.id}.json`).sort(), 'every recipe file on disk is on the page and the other way round');
  for (const x of source.recipes) assert.ok(page.includes(`id="${x.id}"`));
});

test('the page is an unlisted draft: noindex, no script, no outside link, no picture, linked from no other page, and sample cards say so', () => {
  assert.match(page, /<meta name="robots" content="noindex, nofollow">/);
  assert.ok(!/<script|<img|<video|<iframe|\son[a-z]+="/.test(page));
  assert.ok(!/<a [^>]*href="https?:/.test(page));
  assert.ok(!/—|–/.test(page));
  assert.ok(!/L['’]Ai[^,]|Ryan|uselai/.test(page.replace("Operated by L'Ai, LLC.", '')));
  assert.ok(page.includes('coming soon') && !/<form|<input|type="file"|upload/i.test(page), 'uploads are off and marked coming soon (Ryan 12-06 11:53)');
  for (const x of source.recipes) if (x.sample) assert.ok(page.includes('Sample recipe'));
  const others = execFileSync('git', ['ls-files', '*.html', '*.js'], { cwd: root, encoding: 'utf8' }).split('\n').filter(f => f && !/^(tests|tools|supabase|node_modules|landing-drafts\/recipes)\//.test(f));
  for (const f of others) assert.ok(!rd(f).includes('landing-drafts/recipes'), `${f} links to the recipes draft`);
});

const win = {};
vm.runInNewContext(rd('assets/community-rules.js'), { window: win, TextEncoder });
const CR = win.ryagramCommunityRules;
const LISTS = { sources: JSON.parse(rd('community-rules/preview-sources.json')).sources, blocked: JSON.parse(rd('community-rules/blocked-names.json')).blocked };
const listingOf = x => ({ schema: CR.SCHEMA, ...structuredClone(x.listing), recipe: JSON.parse(rd(`${FILES}/${x.id}.json`)) });

test("BUILDER's community rules: every card on the page, with its recipe file, comes back ready_for_review (a person still looks before it is shown)", () => {
  for (const x of source.recipes) {
    const r = CR.checkListing(listingOf(x), LISTS);
    assert.equal(r.status, 'ready_for_review', `${x.id}: ${CR.sentences(r).join(' | ')}`);
    assert.ok(x.listing.preview === null || (x.listing.preview.source_id && x.listing.preview.credit), `${x.id}: a preview names its checked source`);
    assert.ok(typeof x.needs === 'string' && x.needs.length > 10 && x.needs.length <= 120 && !MEDIA.test(JSON.stringify(x)) && !COPYRIGHTED.test(JSON.stringify(x)));
  }
});

test('MUST-FAIL: the page-side check refuses a card with a media file name, a web address, a bad licence, an unticked declaration or a made-up preview source', () => {
  const x = source.recipes[0];
  const bad = fn => { const l = listingOf(x); fn(l); return CR.checkListing(l, LISTS).status; };
  assert.equal(bad(l => { l.summary = 'Uses scene.mp4 from the film.'; }), 'refused');
  assert.equal(bad(l => { l.summary = 'More at https://example.org/clips for you.'; }), 'refused');
  assert.equal(bad(l => { l.licence.id = 'All-rights-reserved'; }), 'refused');
  assert.equal(bad(l => { l.licence.declared = false; }), 'refused');
  assert.equal(bad(l => { l.preview = { kind: 'public_domain', source_id: 'nope', credit: 'x' }; }), 'refused');
  assert.equal(bad(() => {}), 'ready_for_review');
});
