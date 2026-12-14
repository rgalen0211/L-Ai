// The new builder's Free column (Ryan 12-14): real source lookups for the person's topic, on the server (guided-builder's "sources" action, supabase/functions/_shared/topic_match.ts).
// PARITY: the server's matcher is a copy of the page's (assets/app-describe.js), because an edge function cannot import a page file. This runs both on the REAL catalog and many
// invented asks and fails on any difference, so the two can never drift. Then the action itself: who may ask, what a bad ask gets, and that every source carries its source and licence.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { matchTopic, SYNONYMS, STOP, LEVELS, levelOf } from '../supabase/functions/_shared/topic_match.ts';
import { handle, catalogFor, sourcesFor, readAsk } from '../supabase/functions/guided-builder/builder.ts';
import { CATALOG } from '../supabase/functions/_shared/catalog_data.ts';
import { listableEntries } from '../supabase/functions/_shared/catalog_rules.ts';

const src = fs.readFileSync(new URL('../assets/app-describe.js', import.meta.url), 'utf8');
const w = {};
vm.runInNewContext(src, { window: w, URLSearchParams, location: { hash: '' }, setTimeout });
const page = w.ryagramDescribe;
const plain = x => JSON.parse(JSON.stringify(x));

// Invented asks: every place, years in the boxes and in the words, words that match many, one, none; synonyms; plurals; a backwards range.
const TEXTS = ['new homes built in each county since 2000', 'unemployment', 'jobs between 1990 and 2010', 'obesity and fast food', 'population growth', 'wages after 2005',
  'murders per county', 'income before 2015', 'housing permits 1995-2005', 'weather on the moon', 'how many people', 'deaths', 'energy prices', 'farms', 'schools',
  'trade', 'crime', 'cars', 'rain', 'emissions', 'tax', 'health insurance', 'broadband', 'from 2030', '2010 to 1990 rent', 'a', 'counties'];
const PLACES = ['country', 'state', 'county', 'city', ''];
const YEARS = [['', ''], ['2000', ''], ['', '2010'], ['1990', '2020'], ['2100', '']];

test('PARITY: the word lists are the same lists (every synonym, every stop word, the place levels)', () => {
  assert.deepEqual(plain(SYNONYMS), plain(page.SYNONYMS));
  assert.deepEqual([...STOP].sort(), [...page.STOP].sort());
  assert.deepEqual(plain(LEVELS), plain(page.LEVELS));
});

test('PARITY: the server matcher answers exactly as the page matcher, on the real catalog, for every invented ask', () => {
  const cat = catalogFor(CATALOG);
  for (const key of Object.keys(page.SYNONYMS)) for (const place of PLACES) {        // every synonym on its own, so no other word hides a difference
    const ask = { text: key, place, from: '', to: '' };
    assert.deepEqual(plain(matchTopic(cat, ask)), plain(page.match(cat, ask)), JSON.stringify(ask));
  }
  assert.ok(cat.length > 10, `the real catalog is listed (${cat.length})`);
  let n = 0, hits = 0, closest = 0;
  for (const text of TEXTS) for (const place of PLACES) for (const [from, to] of YEARS) {
    const ask = { text, place, from, to };
    const a = plain(matchTopic(cat, ask)), b = plain(page.match(cat, ask));
    assert.deepEqual(a, b, JSON.stringify(ask));
    n++; if (a.matches.length) hits++; if (a.closest.length) closest++;
  }
  assert.equal(n, TEXTS.length * PLACES.length * YEARS.length);
  assert.ok(hits > 50 && closest > 20, `both kinds of answer were compared (${hits} with matches, ${closest} with closest only)`);
  for (const g of ['US county', 'US state (plus DC)', 'Country', 'world', 'US city', 'places', 'Nation', '']) assert.equal(levelOf(g), page.levelOf(g), g);
  for (const d of cat) assert.equal(levelOf(d.geography), page.levelOf(d.geography), d.id);
});

const ORIGIN = 'https://uselai.com';
const deps = { allowedOrigins: [ORIGIN], verifyUser: async jwt => (jwt === 'good' ? { id: 'u1' } : null) };
const post = (body, auth = 'Bearer good') => handle(new Request('https://x.supabase.co/functions/v1/guided-builder', { method: 'POST',
  headers: { origin: ORIGIN, ...(auth ? { authorization: auth } : {}), 'content-type': 'application/json' }, body: JSON.stringify(body) }), deps);

test('SOURCES: signed-in only; a bad ask is refused in words, never guessed', async () => {
  assert.equal((await post({ action: 'sources', ask: { text: 'housing' } }, null)).status, 401);
  for (const ask of [undefined, null, [], 'housing', {}, { text: '' }, { text: '   ' }, { text: 'x'.repeat(301) }, { text: 'housing', place: 'mars' }, { text: 'housing', place: 3 },
    { text: 'housing', from: '19' }, { text: 'housing', to: 1990 }, { text: 'housing', from: '1990a' }, { text: 7 }]) {
    const r = await post({ action: 'sources', ask });
    assert.equal(r.status, 400, JSON.stringify(ask));
    assert.match((await r.json()).error, /Say what your film is about/);
  }
  assert.deepEqual(readAsk({ text: ' housing ', place: 'world', from: '2000', to: '' }), { text: 'housing', place: 'world', from: '2000', to: '' });
});

test('SOURCES: real lookups on the real catalog; every source has its source and licence; only listable datasets; no paid source, no price', async () => {
  const listable = new Set(listableEntries({ usableOnly: true }, CATALOG).map(e => e.id));
  const r = await post({ action: 'sources', ask: { text: 'new homes built in each county', place: 'county', from: '2000', to: '' } });
  assert.equal(r.status, 200);
  const j = await r.json();
  assert.ok(j.free.length >= 1, 'housing finds at least one source');
  for (const s of [...j.free, ...j.closest]) {
    assert.ok(listable.has(s.id), `${s.id} is listable`);
    for (const k of ['publisher', 'licence', 'licence_short', 'source_line', 'title', 'geography']) assert.ok(typeof s[k] === 'string' && s[k].trim(), `${s.id} has ${k}`);
    assert.ok(/^https:\/\//.test(s.url || ''), `${s.id} has a link`);
  }
  for (const s of j.free) { assert.ok(Array.isArray(s.matched) && s.matched.length); assert.equal(typeof s.fits, 'boolean'); assert.ok(Array.isArray(s.not_covered)); }
  assert.deepEqual(j.paid, { listed: 0, note: 'Paid sources are coming soon.' });
  assert.doesNotMatch(JSON.stringify(j), /price|\$\d/i);
  // the answer is the matcher's, in its order
  const want = matchTopic(catalogFor(CATALOG), { text: 'new homes built in each county', place: 'county', from: '2000', to: '' }).matches.map(m => m.dataset.id);
  assert.deepEqual(j.free.map(s => s.id), want.slice(0, 12));
  assert.equal(j.more, Math.max(0, want.length - 12));
  // a long list is cut at 12, and the rest is counted, never dropped in silence
  const all = matchTopic(catalogFor(CATALOG), { text: 'jobs', place: 'country', from: '', to: '' }).matches.length;
  assert.ok(all > 12, `"jobs" matches more than 12 (${all})`);
  const jobs = sourcesFor({ text: 'jobs', place: 'country', from: '', to: '' });
  assert.equal(jobs.free.length, 12); assert.equal(jobs.more, all - 12);
  // nothing matches: the closest, each labelled as not the same thing
  const none = sourcesFor({ text: 'weather on the moon', place: 'country', from: '', to: '' });
  assert.equal(none.free.length, 0);
  assert.ok(none.closest.length >= 1 && none.closest.every(c => c.note === 'It is not the same thing.'));
  // 'world' is read as the whole-country level, the way the page's matcher reads it
  assert.deepEqual(sourcesFor({ text: 'population', place: 'world', from: '', to: '' }), sourcesFor({ text: 'population', place: 'country', from: '', to: '' }));
});
