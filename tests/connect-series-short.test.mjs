// set_series_short_request (CONNECT 12-13): the connected AI can ASK for a series Short (cooking, history, history counter, word counter) or an AMV, as DATA, with the same limits as every other
// connector tool: names and switches only, never a path, a link, a file name or the contents of a file. Plus: the status of a word counter (hit count and "every hit confirmed", no words from the
// person's videos), the choices suggest_next_step now asks one at a time, and "Windows or Mac". Against the connector's own code and its in-memory stand-in world.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { CARD_THEMES, SERIES_TEMPLATES, TOOLS, notWords } from '../supabase/functions/connect-core/tools.ts';
import { CARD_LOOKS, SERIES, nextStep } from '../supabase/functions/connect-core/intake.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';
import { HELP_SOURCE } from '../supabase/functions/connect-core/help_source.ts';
import { LIMITS } from '../supabase/functions/connect-core/types.ts';

const compile = makeCompile(Ajv2020);
const A = { tokenHash: 'h-alice', userId: 'u-alice', clientId: 'client-claude' };
const B = { tokenHash: 'h-bob', userId: 'u-bob', clientId: 'client-claude' };
const BS = String.fromCharCode(92);                // a backslash, written so no editor can halve it

function world() {
  const w = new FakeWorld();
  w.addUser(A.userId, 'alice@example.test', 100); w.addUser(B.userId, 'bob@example.test', 100);
  w.invite(A.userId, A.clientId); w.invite(B.userId, B.clientId);
  const env = (p) => ({ data: w.data(p.userId), policy: w.policy(), deps: { compile } });
  const call = (p, name, args) => callTool(name, args, p, env(p));
  return { w, call };
}
const project = async (call, p = A) => (await call(p, 'create_project', { title: 'Series' })).data.project_id;
const stored = (w, id, p = A) => w.users.get(p.userId).requests.get(id);
const SHORT = (id, extra = {}) => ({ project_id: id, template: 'history', topic: "The Wright brothers' first flight", folders: ['History clips'], ...extra });
const WC = (id, wc = {}, extra = {}) => ({ project_id: id, template: 'word-counter', topic: 'Every time they say it', folders: ['Speeches'], word_counter: { politician: 'Jane Doe', phrase: 'my fellow citizens', ...wc }, ...extra });
const AMV = (id, amv = {}, extra = {}) => ({ project_id: id, template: 'amv', folders: ['Episode clips'], amv: { music_folder: 'My songs', ...amv }, ...extra });
const refused = (r, why) => { assert.equal(r.isError, true, r.text); assert.equal(r.code, 'args', r.text); if (why) assert.match(r.text, why); assert.match(r.text, /Nothing was saved/); };

// ------------------------------------------------------------------------------------------------------------------------ the tool

test('the tool exists: a write tool, not read-only, a closed schema, no argument can name a place, and its lists are the intake lists', () => {
  const t = TOOLS.find((x) => x.name === 'set_series_short_request');
  assert.ok(t);
  assert.equal(t.scope, 'write'); assert.equal(t.readOnly, false);
  assert.equal(t.inputSchema.additionalProperties, false);
  assert.deepEqual(t.inputSchema.required, ['project_id', 'template', 'folders']);
  for (const k of ['path', 'file', 'url', 'video', 'audio', 'party', 'opponent', 'versus']) assert.ok(!(k in t.inputSchema.properties) && !(k in t.inputSchema.properties.word_counter.properties) && !(k in t.inputSchema.properties.amv.properties), k);
  assert.deepEqual([...SERIES_TEMPLATES], [...SERIES]);
  assert.deepEqual([...CARD_THEMES], [...CARD_LOOKS]);
  assert.deepEqual([...CARD_THEMES], ['history', 'western', 'cooking', 'ticker', 'blueprint', 'show']);
  assert.deepEqual([...SERIES_TEMPLATES], ['cooking', 'history', 'history-counter', 'word-counter', 'amv']);
});

test('each Short template is saved as data: the stored copy is exactly the request, a title card is OFF by default, nothing is built, no credit is used', async () => {
  for (const template of ['cooking', 'history', 'history-counter']) {
    const { w, call } = world(); const id = await project(call);
    const r = await call(A, 'set_series_short_request', SHORT(id, { template, note: 'For Friday.' }));
    assert.equal(r.isError, undefined, r.text);
    assert.equal(r.data.saved, true); assert.equal(r.data.template, template); assert.equal(r.data.title_card, false);
    assert.match(r.text, /Nothing has been built and no credit was used/);
    assert.deepEqual(stored(w, id).request, { schema: 'ryagram.compilation-request/0', phrase: "The Wright brothers' first flight", search: 'every', folders: ['History clips'], song: false, clean_cuts: false,
      rules: [], texts: [], note: 'For Friday.', series: { template, topic: "The Wright brothers' first flight", title_card: false } });
    const u = w.users.get(A.userId);
    assert.deepEqual([u.jobs.length, u.credits, u.held], [0, 100, 0]);
    assert.equal(stored(w, id).sha256, r.data.request_sha256);
  }
});

test('the title card is a switch (off by default); each of the six looks is accepted with it on; a look with the card off, or a seventh look, is refused; a hook caption is optional', async () => {
  const { w, call } = world(); const id = await project(call);
  for (const card_theme of ['history', 'western', 'cooking', 'ticker', 'blueprint', 'show']) {
    const r = await call(A, 'set_series_short_request', SHORT(id, { title_card: true, card_theme }));
    assert.equal(r.isError, undefined, card_theme + ' ' + r.text);
    assert.deepEqual([stored(w, id).request.series.title_card, stored(w, id).request.series.card_theme], [true, card_theme]);
  }
  const on = await call(A, 'set_series_short_request', SHORT(id, { title_card: true }));
  assert.equal(on.isError, undefined); assert.equal('card_theme' in stored(w, id).request.series, false, 'a card with no look picked carries no look');
  refused(await call(A, 'set_series_short_request', SHORT(id, { card_theme: 'ticker' })), /only applies when title_card is true/);
  refused(await call(A, 'set_series_short_request', SHORT(id, { title_card: false, card_theme: 'ticker' })), /only applies when title_card is true/);
  for (const bad of ['show-style', 'sunny', 'plain', 'neon', '']) {
    const r = await call(A, 'set_series_short_request', SHORT(id, { title_card: true, card_theme: bad }));
    assert.equal(r.isError, true, bad); assert.equal(r.code, 'args', bad);
  }
  const hook = await call(A, 'set_series_short_request', SHORT(id, { hook_caption: 'Twelve seconds that changed travel' }));
  assert.equal(hook.isError, undefined); assert.equal(hook.data.hook_caption, true);
  assert.equal(stored(w, id).request.series.hook_caption, 'Twelve seconds that changed travel');
  const none = await call(A, 'set_series_short_request', SHORT(id));
  assert.equal(none.data.hook_caption, false); assert.equal('hook_caption' in stored(w, id).request.series, false);
});

test('a hook caption is a short line of words: at most 90 letters, not "part 2", not a file name, never a path, a link or new lines', async () => {
  const { w, call } = world(); const id = await project(call);
  const ok90 = 'a'.repeat(30) + ' ' + 'b'.repeat(30) + ' ' + 'c'.repeat(28);
  assert.equal(ok90.length, 90);
  assert.equal((await call(A, 'set_series_short_request', SHORT(id, { hook_caption: ok90 }))).isError, undefined);
  for (const hook_caption of [ok90 + 'd', 'Part 2', 'the big one (part 3)', 'Clip 4.mp4', 'Notes.txt', 'C:' + BS + 'Users' + BS + 'x', 'see https://example.org/a', 'look at www.example.org', 'line one\nline two', 'tab\there']) {
    const r = await call(A, 'set_series_short_request', SHORT(id, { hook_caption }));
    assert.equal(r.isError, true, hook_caption); assert.equal(r.code, 'args', hook_caption);
  }
  assert.equal(stored(w, id).request.series.hook_caption, ok90, 'a refused call changes nothing');
});

// ------------------------------------------------------------------------------------------------------------------------ word counter

test('a word counter: the politician, extra speakers of ANY party (no party is asked or kept), a date range, a phrase, narration OFF by default', async () => {
  const { w, call } = world(); const id = await project(call);
  const r = await call(A, 'set_series_short_request', WC(id, { extra_speakers: ['John Roe', 'Sam Poe'], from_date: '2009-01-20', to_date: '2016-12-31' }));
  assert.equal(r.isError, undefined, r.text);
  assert.deepEqual(stored(w, id).request.series, { template: 'word-counter', topic: 'Every time they say it', title_card: false,
    word_counter: { politician: 'Jane Doe', extra_speakers: ['John Roe', 'Sam Poe'], from_date: '2009-01-20', to_date: '2016-12-31', phrase: 'my fellow citizens', find_signature_phrases: false, narration: false } });
  const alone = await call(A, 'set_series_short_request', WC(id));
  assert.equal(alone.isError, undefined, 'one speaker is enough: no pairing is forced');
  assert.deepEqual(stored(w, id).request.series.word_counter, { politician: 'Jane Doe', extra_speakers: [], phrase: 'my fellow citizens', find_signature_phrases: false, narration: false });
  const talk = await call(A, 'set_series_short_request', WC(id, { narration: true }));
  assert.equal(stored(w, id).request.series.word_counter.narration, true); assert.equal(talk.isError, undefined);
  for (const key of ['party', 'parties', 'opponent', 'versus', 'pair']) {
    const r2 = await call(A, 'set_series_short_request', WC(id, { [key]: 'anything' }));
    assert.equal(r2.isError, true, key); assert.equal(r2.code, 'args', key);
  }
});

test('a word counter takes a phrase OR "find signature phrases", never both and never neither', async () => {
  const { w, call } = world(); const id = await project(call);
  const sig = await call(A, 'set_series_short_request', WC(id, { phrase: undefined, find_signature_phrases: true }));
  assert.equal(sig.isError, undefined, sig.text);
  assert.deepEqual(stored(w, id).request.series.word_counter, { politician: 'Jane Doe', extra_speakers: [], find_signature_phrases: true, narration: false });
  refused(await call(A, 'set_series_short_request', WC(id, { find_signature_phrases: true })), /either a phrase to count or find_signature_phrases/);
  refused(await call(A, 'set_series_short_request', WC(id, { phrase: undefined })), /either a phrase to count or find_signature_phrases/);
  refused(await call(A, 'set_series_short_request', WC(id, { phrase: undefined, find_signature_phrases: false })), /either a phrase to count or find_signature_phrases/);
  refused(await call(A, 'set_series_short_request', WC(id, { phrase: '   ' })), /phrase/i);
});

test('a word counter\'s dates: both or neither, a real day, in order; its speakers are named once each, at most five extra', async () => {
  const { call } = world(); const id = await project(call);
  refused(await call(A, 'set_series_short_request', WC(id, { from_date: '2012-01-01' })), /both dates/);
  refused(await call(A, 'set_series_short_request', WC(id, { to_date: '2012-01-01' })), /both dates/);
  for (const [from_date, to_date] of [['2012-02-30', '2013-01-01'], ['2012-1-1', '2013-01-01'], ['01/02/2012', '2013-01-01'], ['2012-01-01', 'last year'], ['1800-01-01', '2000-01-01'], ['2012-01-01', '2101-01-01']]) {
    refused(await call(A, 'set_series_short_request', WC(id, { from_date, to_date })), /YYYY-MM-DD/);
  }
  refused(await call(A, 'set_series_short_request', WC(id, { from_date: '2014-01-01', to_date: '2013-12-31' })), /starts after it ends/);
  assert.equal((await call(A, 'set_series_short_request', WC(id, { from_date: '2016-02-29', to_date: '2016-02-29' }))).isError, undefined, 'one day, a leap day, is a range');
  refused(await call(A, 'set_series_short_request', WC(id, { extra_speakers: ['jane doe'] })), /named once/);
  refused(await call(A, 'set_series_short_request', WC(id, { extra_speakers: ['A One', 'a one'] })), /named once/);
  refused(await call(A, 'set_series_short_request', WC(id, { extra_speakers: ['  '] })), /name/i);
  const six = ['A', 'B', 'C', 'D', 'E', 'F'].map((c) => 'Person ' + c);
  const r6 = await call(A, 'set_series_short_request', WC(id, { extra_speakers: six }));
  assert.equal(r6.isError, true); assert.equal(r6.code, 'args');
  assert.equal((await call(A, 'set_series_short_request', WC(id, { extra_speakers: six.slice(0, 5) }))).isError, undefined);
});

test('word_counter goes with the word-counter template and only with it', async () => {
  const { call } = world(); const id = await project(call);
  refused(await call(A, 'set_series_short_request', SHORT(id, { word_counter: { politician: 'Jane Doe', phrase: 'x' } })), /only goes with the word-counter template/);
  refused(await call(A, 'set_series_short_request', { project_id: id, template: 'word-counter', topic: 'x', folders: ['Speeches'] }), /needs word_counter/);
  refused(await call(A, 'set_series_short_request', { project_id: id, template: 'history' , folders: ['Speeches'] }), /Give the topic/);
});

// ------------------------------------------------------------------------------------------------------------------------ AMV

test('an AMV: the music folder NAME, the clip folder NAMES, cut to the beat (default true); no topic, card or caption; the song stays the person\'s to confirm in the app', async () => {
  const { w, call } = world(); const id = await project(call);
  const r = await call(A, 'set_series_short_request', AMV(id));
  assert.equal(r.isError, undefined, r.text);
  assert.match(r.text, /confirms in the app that the song is theirs to use/);
  assert.deepEqual(stored(w, id).request, { schema: 'ryagram.compilation-request/0', phrase: 'A music video from my own clips', search: 'every', folders: ['Episode clips'], song: false, clean_cuts: false,
    rules: [], texts: [], note: '', series: { template: 'amv', title_card: false, amv: { music_folder: 'My songs', cut_to_beat: true } } });
  await call(A, 'set_series_short_request', AMV(id, { cut_to_beat: false }));
  assert.equal(stored(w, id).request.series.amv.cut_to_beat, false);
  refused(await call(A, 'set_series_short_request', { project_id: id, template: 'amv', folders: ['Episode clips'] }), /needs amv/);
  refused(await call(A, 'set_series_short_request', AMV(id, {}, { template: 'cooking', topic: 'Soup' })), /only goes with the amv template/);
  for (const extra of [{ topic: 'x' }, { title_card: true }, { card_theme: 'ticker' }, { hook_caption: 'x' }]) refused(await call(A, 'set_series_short_request', AMV(id, {}, extra)), /no topic, title card/);
  refused(await call(A, 'set_series_short_request', AMV(id, { music_folder: 'Episode clips' })), /different folders/);
  refused(await call(A, 'set_series_short_request', AMV(id, { music_folder: 'theme song.mp3' })), /never a song file/);
  const dots = await call(A, 'set_series_short_request', AMV(id, { music_folder: '..' }));
  assert.equal(dots.isError, true); assert.equal(dots.code, 'args');
});

// ------------------------------------------------------------------------------------------------------------------------ refusing paths, links and file contents

test('notWords: words pass; a path, a link, a data blob and new lines do not', () => {
  for (const ok of ['The first flight', "Wright brothers' 1903 flight", 'Cooking clips (2)', 'Jane Q. Doe']) assert.equal(notWords(ok), null, ok);
  for (const bad of ['C:' + BS + 'Users' + BS + 'a', BS + BS + 'server' + BS + 'share', '/home/me/a.mp4', '../up', 'https://example.org', 'ftp://x/y', 'www.example.org', 'example.com/page',
    'a\nb', 'a\rb', 'a\tb', 'data:text/plain;base64,AAAA', 'QUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFBQUFB']) assert.ok(notWords(bad), JSON.stringify(bad));
});

test('every text the request carries refuses a path, a link, a pasted file and new lines; nothing is saved and an earlier request is untouched', async () => {
  let id = 'unset';
  const BAD = ['C:' + BS + 'Users' + BS + 'me' + BS + 'a.mp4', '/home/me/clips', 'https://example.org/a', 'www.example.org/x', 'first line\nsecond line', '[{"a":1},\n{"b":2}]', 'data:text/plain;base64,QUFB', 'Q'.repeat(70)];
  const FILES = {
    topic: (v) => SHORT(id, { topic: v }),
    hook_caption: (v) => SHORT(id, { hook_caption: v }),
    note: (v) => SHORT(id, { note: v }),
    folders: (v) => SHORT(id, { folders: [v] }),
    politician: (v) => WC(id, { politician: v }),
    extra_speaker: (v) => WC(id, { extra_speakers: [v] }),
    phrase: (v) => WC(id, { phrase: v }),
    music_folder: (v) => AMV(id, { music_folder: v }),
    clip_folder: (v) => AMV(id, {}, { folders: [v] }),
  };
  for (const [field, build] of Object.entries(FILES)) {
    const { w, call } = world(); id = await project(call);          // a fresh world per field: the per-minute limit is not what is being looked at
    assert.equal((await call(A, 'set_series_short_request', SHORT(id))).isError, undefined);
    const before = JSON.stringify(stored(w, id));
    for (const v of BAD) {
      const r = await call(A, 'set_series_short_request', build(v));
      assert.equal(r.isError, true, `${field}: ${JSON.stringify(v)} was saved`); assert.equal(r.code, 'args', `${field} ${JSON.stringify(v)}`);
    }
    assert.equal(JSON.stringify(stored(w, id)), before, field + ': nothing changed');
  }
});

test('a folder, a speaker or a music folder is never named like a file', async () => {
  const { call } = world(); const id = await project(call);
  for (const name of ['clip.mp4', 'Song.MP3', 'recipe.pdf', 'notes.txt', 'frame.png', 'data.json', 'my videos.zip', 'a.srt']) {
    refused(await call(A, 'set_series_short_request', SHORT(id, { folders: [name] })), /never a file name/);
    refused(await call(A, 'set_series_short_request', WC(id, { politician: name })), /never a file name/);
    refused(await call(A, 'set_series_short_request', AMV(id, { music_folder: name })), /never a song file/);
  }
  const dot = await call(A, 'set_series_short_request', SHORT(id, { folders: ['.'] }));
  assert.equal(dot.isError, true); assert.equal(dot.code, 'args');
  for (const f of [' ..', ' . ', '.. ']) {         // the schema sees the name before it is trimmed: the trimmed name is looked at again
    refused(await call(A, 'set_series_short_request', SHORT(id, { folders: [f] })), /never '[.]' or '[.][.]'/);
    refused(await call(A, 'set_series_short_request', AMV(id, { music_folder: f })), /music folder/i);
  }
  for (const bad of [[], Array.from({ length: 9 }, (_, i) => 'F' + i), ['a' + BS + 'b'], ['a/b'], ['a:b']]) {
    const r = await call(A, 'set_series_short_request', SHORT(id, { folders: bad }));
    assert.equal(r.isError, true, JSON.stringify(bad)); assert.equal(r.code, 'args', JSON.stringify(bad));
  }
  assert.equal((await call(A, 'set_series_short_request', SHORT(id, { folders: ['Folder 1', 'Folder 1', 'Folder 2'] }))).data.folders, 2, 'a repeated name counts once');
});

test('the request is the person\'s own: a stranger\'s project is "not found", a closed desktop app saves nothing, and the daily limit is shared with compilation requests', async () => {
  const { w, call } = world(); const id = await project(call);
  const r = await call(B, 'set_series_short_request', SHORT(id));
  assert.equal(r.isError, true); assert.equal(r.code, 'not_found'); assert.equal(w.users.get(B.userId).requests.size, 0);
  assert.equal(stored(w, id), undefined);
  w.setDesktopApp(A.userId, false);
  const closed = await call(A, 'set_series_short_request', SHORT(id));
  assert.equal(closed.isError, true); assert.equal(closed.code, 'not_available'); assert.match(closed.text, /NOTHING was saved/); assert.equal(stored(w, id), undefined);
  w.setDesktopApp(A.userId, true);
  for (let i = 0; i < LIMITS.compilationRequestsPerDayPerUser; i++) assert.equal((await call(A, 'set_series_short_request', SHORT(id))).isError, undefined, 'call ' + i);
  const over = await call(A, 'set_series_short_request', SHORT(id));
  assert.equal(over.isError, true); assert.equal(over.code, 'rate');
  const comp = await call(A, 'set_compilation_request', { project_id: id, phrase: 'x', folders: ['My Videos'] });
  assert.equal(comp.code, 'rate', 'the same daily limit');
});

// ------------------------------------------------------------------------------------------------------------------------ status

test('the status of a word counter: the hit count and whether every hit is confirmed, and no word or file name from the person\'s videos', async () => {
  const { w, call } = world(); const id = await project(call);
  await call(A, 'set_series_short_request', WC(id, { extra_speakers: ['John Roe'] }));
  const say = async (run) => { w.setCompilationRun(A.userId, id, run); return call(A, 'get_compilation_status', { project_id: id }); };
  const none = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(none.text, /Series Short request: word-counter about/); assert.match(none.text, /2 speakers/); assert.match(none.text, /one phrase/); assert.match(none.text, /narration off/); assert.match(none.text, /no title card/);
  assert.match(none.text, /Hits found so far: not reported yet/);
  const open = await say({ state: 'matching', matches: 17, current: true });
  assert.match(open.text, /Hits found: 17 hits; whether every hit is confirmed has not been reported yet/);
  const unconfirmed = await say({ state: 'building', matches: 17, hits_confirmed: false, current: true });
  assert.match(unconfirmed.text, /Hits found: 17 hits; not every hit is confirmed yet: a person has to check them in the Ryagram app/);
  assert.deepEqual([unconfirmed.data.run.hits, unconfirmed.data.run.hits_confirmed], [17, false]);
  const done = await say({ state: 'done', matches: 1, clips: 1, film_seconds: 40, hits_confirmed: true, current: true });
  assert.match(done.text, /Hits found: 1 hit; every hit has been confirmed by a person/);
  assert.deepEqual([done.data.run.hits, done.data.run.hits_confirmed], [1, true]);
  const junk = await say({ state: 'done', matches: 3, hits_confirmed: 'yes', current: true });
  assert.match(junk.text, /has not been reported yet/); assert.equal(junk.data.run.hits_confirmed, null, 'only a real yes or no counts');
  // a report that carries the person's words or file names is read for its known fields only: none of it reaches the AI
  const leaky = await say({ state: 'done', matches: 2, hits_confirmed: true, current: true, hit_words: ['SECRETWORD'], transcript: 'SECRETTRANSCRIPT', files: ['C:' + BS + 'Videos' + BS + 'SECRETFILE.mp4'], file_name: 'SECRETFILE2.mp4' });
  assert.doesNotMatch(JSON.stringify(leaky), /SECRET/);
  const old = await say({ state: 'done', matches: 9, hits_confirmed: true, current: false });
  assert.match(old.text, /earlier version of this request/); assert.doesNotMatch(old.text, /Hits found: 9/); assert.equal(old.data.run, null);
});

test('the status of the other series requests: the template and the switches, no hits line; an AMV says what it is; the old compilation status is unchanged', async () => {
  const { w, call } = world(); const id = await project(call);
  await call(A, 'set_series_short_request', SHORT(id, { template: 'cooking', title_card: true, card_theme: 'cooking', hook_caption: 'Dinner in twenty minutes' }));
  const cook = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(cook.text, /Series Short request: cooking about/); assert.match(cook.text, /title card on, cooking look/); assert.match(cook.text, /with a hook caption/); assert.doesNotMatch(cook.text, /Hits found/);
  assert.equal(cook.data.request.series.template, 'cooking'); assert.equal(cook.data.request.series.hook_caption, true);
  assert.doesNotMatch(JSON.stringify(cook.data), /Dinner in twenty minutes/, 'the caption itself is not repeated');
  await call(A, 'set_series_short_request', AMV(id));
  const amv = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(amv.text, /AMV request \(a music video cut to the beat\)/); assert.doesNotMatch(amv.text, /Hits found/);
  assert.equal(amv.data.request.series.cut_to_beat, true);
  await call(A, 'set_compilation_request', { project_id: id, phrase: 'great news', folders: ['My Videos'] });
  const plain = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(plain.text, /Compilation request: /); assert.equal('series' in plain.data.request, false); assert.doesNotMatch(plain.text, /Hits found/);
});

// ------------------------------------------------------------------------------------------------------------------------ suggest_next_step

const ASKING = (k) => nextStep(k).asking;
const walk = (answers) => { const k = {}; const seen = []; for (let i = 0; i < 20; i++) { const s = nextStep(k); seen.push(s); if (!s.asking) break; assert.ok(s.asking in answers, `unexpected question ${s.asking}`); Object.assign(k, { [s.asking]: answers[s.asking] }); } return seen; };

test('a word counter is asked one question at a time, never twice, never a party, and ends by writing the request', () => {
  const steps = walk({ kind: 'series_short', template: 'word-counter', have_app: true, folders_named: true, speakers_named: true, dates_chosen: true, look_for: 'signature_phrases', title_card: true, card_look: 'ticker', hook_chosen: true });
  assert.deepEqual(steps.map((s) => s.asking), ['kind', 'template', 'have_app', 'folders_named', 'speakers_named', 'dates_chosen', 'look_for', 'title_card', 'card_look', 'hook_chosen', null]);
  const last = steps.at(-1);
  assert.equal(last.step, 'write_series_request'); assert.match(last.then, /set_series_short_request/); assert.match(last.then, /narration stays off/); assert.match(last.then, /checked by a person/);
  for (const s of steps) { if (s.ask) assert.equal((s.ask.match(/\?/g) ?? []).length <= 2, true, s.ask); assert.doesNotMatch((s.ask ?? '') + (s.options.join(' ')), /Democrat|Republican|opponent|versus|\bvs\b|\bpair/i, s.step); }
  assert.match(steps.find((s) => s.step === 'wc_speakers').say, /Never suggest a pairing or a party/);
});

test('a card is asked only when the person wants a title card; the look only after yes; the hook always', () => {
  const noCard = walk({ kind: 'series_short', template: 'history', have_app: true, folders_named: true, topic_named: true, title_card: false, hook_chosen: false });
  assert.deepEqual(noCard.map((s) => s.asking), ['kind', 'template', 'have_app', 'folders_named', 'topic_named', 'title_card', 'hook_chosen', null]);
  const card = walk({ kind: 'series_short', template: 'cooking', have_app: true, folders_named: true, topic_named: true, title_card: true, card_look: 'cooking', hook_chosen: true });
  assert.deepEqual(card.map((s) => s.asking), ['kind', 'template', 'have_app', 'folders_named', 'topic_named', 'title_card', 'card_look', 'hook_chosen', null]);
  assert.deepEqual(nextStep({ template: 'history', have_app: true, folders_named: true, topic_named: true, title_card: false }).options, ['no hook line', 'a hook line']);
  assert.deepEqual(nextStep({ template: 'history', have_app: true, folders_named: true, topic_named: true, title_card: true }).options, ['history', 'western', 'cooking', 'ticker', 'blueprint', 'show-style']);
});

test('an AMV is asked for its music folder, its clip folders and the beat; no card or topic is asked', () => {
  const steps = walk({ kind: 'series_short', template: 'amv', have_app: true, music_named: true, folders_named: true, cut_to_beat: true });
  assert.deepEqual(steps.map((s) => s.asking), ['kind', 'template', 'have_app', 'music_named', 'folders_named', 'cut_to_beat', null]);
  assert.match(steps.at(-1).then, /template amv/); assert.match(steps.at(-1).then, /song is theirs to use/);
  assert.match(nextStep({ template: 'amv', have_app: true }).ask, /song is yours to use/);
});

test('what is already known is never asked again, and the kind is worked out from any series field', () => {
  assert.equal(nextStep({ template: 'cooking' }).asking, 'have_app');
  assert.equal(nextStep({ template: 'cooking' }).kind, 'series_short');
  assert.equal(nextStep({ topic_named: true }).kind, 'series_short');
  assert.equal(nextStep({ kind: 'series_short', template: 'cooking', have_app: true, folders_named: true, topic_named: true, title_card: false, hook_chosen: true }).step, 'write_series_request');
  assert.deepEqual(nextStep({ kind: 'series_short', template: 'history', have_app: true }).known.sort(), ['have_app', 'kind', 'template']);
  assert.equal(nextStep({ kind: 'series_short', template: 'history', have_app: true, folders_named: true }).asking, 'topic_named');
  assert.equal(nextStep({ kind: 'series_short', template: 'word-counter', have_app: true, folders_named: true }).asking, 'speakers_named');
  assert.equal(nextStep({ kind: 'compilation' }).asking, 'have_app', 'a plain compilation is unchanged');
  assert.equal(nextStep({ scale: 'state' }).kind, 'data_film');
});

test('the desktop app question says Windows or a Mac, for a compilation and for a series Short', () => {
  for (const k of [{ kind: 'compilation' }, { kind: 'series_short', template: 'history' }]) {
    const s = nextStep(k);
    assert.equal(s.asking, 'have_app'); assert.match(s.ask, /Windows PC or a Mac/); assert.match(s.ask, /on Windows or on a Mac/);
    assert.deepEqual(s.options, ['yes, I have it on Windows', 'yes, I have it on a Mac', "no, I don't have it yet"]);
    assert.doesNotMatch(s.ask, /app for Windows/);
    const no = nextStep({ ...k, have_app: false });
    assert.equal(no.step, 'get_app'); assert.match(no.say, /Windows or Mac/); assert.doesNotMatch(no.say, /app for Windows/);
  }
  const t = TOOLS.find((x) => x.name === 'suggest_next_step');
  assert.match(t.inputSchema.properties.have_app.description, /Windows or Mac/);
  assert.doesNotMatch(TOOLS.map((x) => x.description).join(' '), /desktop app for Windows/);
});

test('suggest_next_step as a tool: a series Short with no desktop app is told plainly; free text is never echoed; a bad template is refused', async () => {
  const { w, call } = world();
  const ok = await call(A, 'suggest_next_step', { kind: 'series_short', template: 'word-counter' });
  assert.equal(ok.isError, undefined); assert.equal(ok.data.asking, 'have_app'); assert.equal(ok.data.kind, 'series_short');
  w.setDesktopApp(B.userId, false);
  const closed = await call(B, 'suggest_next_step', { kind: 'series_short', template: 'history', have_app: true });
  assert.equal(closed.data.step, 'not_available'); assert.match(closed.text, /not available to them yet/);
  for (const bad of [{ template: 'sitcom' }, { card_look: 'neon' }, { look_for: 'party' }, { topic_named: 'Wright brothers' }, { template: 'history', topic: 'C:' + BS + 'x' }]) {
    const r = await call(A, 'suggest_next_step', bad);
    assert.equal(r.isError, true, JSON.stringify(bad)); assert.equal(r.code, 'args', JSON.stringify(bad));
  }
});

// ------------------------------------------------------------------------------------------------------------------------ Mac help

test('the Mac help entries are there and current: the same Mac pack the walk used (My Ryagram.zip, Open Ryagram.command), a test build, every step for the person to do', async () => {
  const mac = HELP_SOURCE.entries.filter((e) => e.platform === 'mac');
  assert.ok(mac.length >= 8, `${mac.length} Mac entries`);
  const all = mac.map((e) => [e.title, ...e.steps, ...e.see].join(' ')).join(' ');
  assert.match(all, /My Ryagram\.zip/); assert.match(all, /Open Ryagram\.command/); assert.match(all, /test build/i);
  for (const e of mac) assert.match(e.last_checked, /Mac test build, 2026-12-0[5-9]|2026-12-1/, e.id);
  const { call } = world();
  const r = await call(A, 'get_help', { topic: 'first-open', platform: 'mac' });
  assert.equal(r.isError, undefined, r.text);
  assert.match(r.text, /Mac/); assert.doesNotMatch(r.text, /Ryagram-Setup-0\.2-beta\.exe/);
  const win = await call(A, 'get_help', { topic: 'install', platform: 'windows' });
  assert.match(win.text, /Ryagram-Setup-0\.2-beta\.exe/);
});
