// set_series_short_request (CONNECT 12-13, rebased on AUTOPILOT's autopilot-shorts-creator-1212 at cbfa249b): the connected AI can ASK for a series Short (cooking, history, history counter, word counter) or an AMV,
// as DATA, with the same limits as every other connector tool: names and switches only, never a path, a link, a file name or the contents of a file. The field names are AUTOPILOT's own (title_card, title_look,
// hook, hook_caption; the word counter's politician, from, to, phrase, signature, add narration) and the looks are the six it has. Plus: the status of a word counter (hit count and "every hit confirmed", no
// words from the person's videos), the choices suggest_next_step now asks one at a time, and "Windows or Mac". Against the connector's own code and its in-memory stand-in world.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { SERIES_TEMPLATES, TITLE_LOOKS, TOOLS, dateBounds, notWords } from '../supabase/functions/connect-core/tools.ts';
import { SERIES, TITLE_LOOKS as INTAKE_LOOKS, nextStep } from '../supabase/functions/connect-core/intake.ts';
import { FakeWorld } from '../supabase/functions/connect-core/fake.ts';
import { HELP_SOURCE } from '../supabase/functions/connect-core/help_source.ts';
import { LIMITS } from '../supabase/functions/connect-core/types.ts';

const compile = makeCompile(Ajv2020);
const A = { tokenHash: 'h-alice', userId: 'u-alice', clientId: 'client-claude' };
const B = { tokenHash: 'h-bob', userId: 'u-bob', clientId: 'client-claude' };
const BS = String.fromCharCode(92);                // a backslash, written so no editor can halve it
const REAL_LOOKS = ['sunny', 'history', 'cooking', 'counter', 'science', 'plain'];      // AUTOPILOT's title_cards.THEMES at cbfa249b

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
const WC = (id, wc = {}, extra = {}) => ({ project_id: id, template: 'word-counter', word_counter: { politician: ['Biden'], phrase: "here's the deal", ...wc }, ...extra });
const AMV = (id, amv = {}, extra = {}) => ({ project_id: id, template: 'amv', folders: ['Episode clips'], amv: { music_folder: 'My songs', ...amv }, ...extra });
const refused = (r, why) => { assert.equal(r.isError, true, r.text); assert.equal(r.code, 'args', r.text); if (why) assert.match(r.text, why); assert.match(r.text, /Nothing was saved/); };
const argsError = (r, label) => { assert.equal(r.isError, true, label); assert.equal(r.code, 'args', label); };

// ------------------------------------------------------------------------------------------------------------------------ the tool

test('the tool exists: a write tool, not read-only, a closed schema, no argument can name a place, and its lists are AUTOPILOT\'s: six real looks, no western, no stand-ins', () => {
  const t = TOOLS.find((x) => x.name === 'set_series_short_request');
  assert.ok(t);
  assert.equal(t.scope, 'write'); assert.equal(t.readOnly, false);
  assert.equal(t.inputSchema.additionalProperties, false);
  assert.deepEqual(t.inputSchema.required, ['project_id', 'template']);
  for (const k of ['path', 'file', 'url', 'video', 'audio', 'party', 'opponent', 'versus', 'card_theme', 'extra_speakers']) assert.ok(!(k in t.inputSchema.properties) && !(k in t.inputSchema.properties.word_counter.properties) && !(k in t.inputSchema.properties.amv.properties), k);
  assert.deepEqual([...SERIES_TEMPLATES], [...SERIES]);
  assert.deepEqual([...TITLE_LOOKS], [...INTAKE_LOOKS]);
  assert.deepEqual([...TITLE_LOOKS], REAL_LOOKS);
  assert.deepEqual(t.inputSchema.properties.title_look.enum, REAL_LOOKS);
  assert.deepEqual([...SERIES_TEMPLATES], ['cooking', 'history', 'history-counter', 'word-counter', 'amv']);
  assert.deepEqual(Object.keys(t.inputSchema.properties.word_counter.properties), ['politician', 'date_from', 'date_to', 'phrase', 'signature', 'add_narration']);
  assert.doesNotMatch(JSON.stringify(t.inputSchema) + t.description, /western|ticker|blueprint|show-style|extra speaker/i, 'no look or field that AUTOPILOT does not have');
});

test('each Short template is saved as data: the stored copy is exactly the request, the title card and hook caption are OFF by default, nothing is built, no credit is used', async () => {
  for (const template of ['cooking', 'history', 'history-counter']) {
    const { w, call } = world(); const id = await project(call);
    const r = await call(A, 'set_series_short_request', SHORT(id, { template, note: 'For Friday.' }));
    assert.equal(r.isError, undefined, r.text);
    assert.equal(r.data.saved, true); assert.equal(r.data.template, template); assert.equal(r.data.title_card, false); assert.equal(r.data.hook_caption, false);
    assert.match(r.text, /Nothing has been built and no credit was used/);
    assert.deepEqual(stored(w, id).request, { schema: 'ryagram.compilation-request/0', phrase: "The Wright brothers' first flight", search: 'every', folders: ['History clips'], song: false, clean_cuts: false,
      rules: [], texts: [], note: 'For Friday.', series: { template, topic: "The Wright brothers' first flight", title_card: false, hook_caption: false } });
    const u = w.users.get(A.userId);
    assert.deepEqual([u.jobs.length, u.credits, u.held], [0, 100, 0]);
    assert.equal(stored(w, id).sha256, r.data.request_sha256);
  }
});

test('the title look is one of AUTOPILOT\'s six (with or without a card); anything else is refused, never remapped; a Short with no look keeps the template\'s own', async () => {
  const { w, call } = world(); const id = await project(call);
  for (const title_look of REAL_LOOKS) for (const title_card of [true, false]) {
    const r = await call(A, 'set_series_short_request', SHORT(id, { title_card, title_look }));
    assert.equal(r.isError, undefined, title_look + ' ' + r.text);
    assert.deepEqual([stored(w, id).request.series.title_card, stored(w, id).request.series.title_look], [title_card, title_look]);
  }
  for (const bad of ['western', 'ticker', 'blueprint', 'show', 'show-style', 'neon', 'Sunny', '']) argsError(await call(A, 'set_series_short_request', SHORT(id, { title_card: true, title_look: bad })), bad);
  const none = await call(A, 'set_series_short_request', SHORT(id, { title_card: true }));
  assert.equal(none.isError, undefined); assert.equal('title_look' in stored(w, id).request.series, false, 'no look picked: none is invented');
  assert.equal('title_look' in none.data, false);
});

test('the hook is a title line and hook_caption shows it over the first 2 seconds (off by default; a caption needs a hook)', async () => {
  const { w, call } = world(); const id = await project(call);
  const on = await call(A, 'set_series_short_request', SHORT(id, { hook: 'Twelve seconds that changed travel', hook_caption: true }));
  assert.equal(on.isError, undefined, on.text); assert.equal(on.data.hook_caption, true);
  assert.deepEqual([stored(w, id).request.series.hook, stored(w, id).request.series.hook_caption], ['Twelve seconds that changed travel', true]);
  const noCap = await call(A, 'set_series_short_request', SHORT(id, { hook: 'Twelve seconds that changed travel' }));
  assert.equal(stored(w, id).request.series.hook_caption, false); assert.equal(noCap.isError, undefined);
  const none = await call(A, 'set_series_short_request', SHORT(id));
  assert.equal('hook' in stored(w, id).request.series, false); assert.equal(none.isError, undefined);
  refused(await call(A, 'set_series_short_request', SHORT(id, { hook_caption: true })), /give the hook line too/);
  assert.equal(stored(w, id).request.series.hook_caption, false, 'a refused call changes nothing');
  const bad = await call(A, 'set_series_short_request', SHORT(id, { hook_caption: 'yes' }));
  argsError(bad, 'a caption is a switch, not a line');
});

test('a hook is a short line of words: at most 90 letters, not "part 2", not a file name, never a path, a link or new lines', async () => {
  const { w, call } = world(); const id = await project(call);
  const ok90 = 'a'.repeat(30) + ' ' + 'b'.repeat(30) + ' ' + 'c'.repeat(28);
  assert.equal(ok90.length, 90);
  assert.equal((await call(A, 'set_series_short_request', SHORT(id, { hook: ok90 }))).isError, undefined);
  for (const hook of [ok90 + 'd', 'Part 2', 'the big one (part 3)', 'Clip 4.mp4', 'Notes.txt', 'C:' + BS + 'Users' + BS + 'x', 'see https://example.org/a', 'look at www.example.org', 'line one\nline two', 'tab\there']) {
    const r = await call(A, 'set_series_short_request', SHORT(id, { hook }));
    assert.equal(r.isError, true, hook); assert.equal(r.code, 'args', hook);
  }
  assert.equal(stored(w, id).request.series.hook, ok90, 'a refused call changes nothing');
});

// ------------------------------------------------------------------------------------------------------------------------ word counter

test('a word counter: one politician by default, more if asked (any party, no party kept), optional dates, a phrase; no topic, no folders; title card, caption and narration OFF', async () => {
  const { w, call } = world(); const id = await project(call);
  const r = await call(A, 'set_series_short_request', WC(id));
  assert.equal(r.isError, undefined, r.text);
  assert.deepEqual(stored(w, id).request, { schema: 'ryagram.compilation-request/0', phrase: "here's the deal", search: 'every', folders: [], song: false, clean_cuts: false, rules: [], texts: [], note: '',
    series: { template: 'word-counter', title_card: false, hook_caption: false, word_counter: { politician: ['Biden'], phrase: "here's the deal", signature: false } } });
  const u = w.users.get(A.userId);
  assert.deepEqual([u.jobs.length, u.credits, u.held], [0, 100, 0]);
  const many = await call(A, 'set_series_short_request', WC(id, { politician: ['Biden', 'Trump', 'Sanders'], date_from: '2021', date_to: '2022-03-06' }, { hook: 'Every time they say it', hook_caption: true }));
  assert.equal(many.isError, undefined, many.text);
  assert.deepEqual(stored(w, id).request.series, { template: 'word-counter', hook: 'Every time they say it', title_card: false, hook_caption: true,
    word_counter: { politician: ['Biden', 'Trump', 'Sanders'], date_from: '2021', date_to: '2022-03-06', phrase: "here's the deal", signature: false } });
  assert.equal(stored(w, id).request.phrase, "here's the deal");
  for (const key of ['party', 'parties', 'opponent', 'versus', 'pair', 'extra_speakers', 'narration']) argsError(await call(A, 'set_series_short_request', WC(id, { [key]: 'anything' })), key);
  for (const key of ['party', 'opponent']) argsError(await call(A, 'set_series_short_request', WC(id, {}, { [key]: 'anything' })), key);
});

test('a word counter takes a phrase OR signature, never both and never neither; signature is for one politician', async () => {
  const { w, call } = world(); const id = await project(call);
  const sig = await call(A, 'set_series_short_request', WC(id, { phrase: undefined, signature: true }));
  assert.equal(sig.isError, undefined, sig.text);
  assert.deepEqual(stored(w, id).request.series.word_counter, { politician: ['Biden'], signature: true });
  assert.equal(stored(w, id).request.phrase, 'Signature phrases', 'the phrase slot every request has says what is asked');
  refused(await call(A, 'set_series_short_request', WC(id, { signature: true })), /either a phrase to count or signature true/);
  refused(await call(A, 'set_series_short_request', WC(id, { phrase: undefined })), /either a phrase to count or signature true/);
  refused(await call(A, 'set_series_short_request', WC(id, { phrase: undefined, signature: false })), /either a phrase to count or signature true/);
  refused(await call(A, 'set_series_short_request', WC(id, { phrase: '   ' })), /phrase/i);
  refused(await call(A, 'set_series_short_request', WC(id, { phrase: undefined, signature: true, politician: ['Biden', 'Trump'] })), /one politician at a time/);
  assert.equal((await call(A, 'set_series_short_request', WC(id, { politician: ['Biden', 'Trump'] }))).isError, undefined, 'a phrase may be counted for several');
  argsError(await call(A, 'set_series_short_request', WC(id, { signature_phrases: true })), 'the old field name is gone');
  argsError(await call(A, 'set_series_short_request', WC(id, { politician: [] })), 'a word counter needs a politician');
});

test('a word counter\'s dates are the app\'s: a year, a month or a day, each end on its own; a real date between 1900 and 2100; not backwards; politicians named once, at most six', async () => {
  const { w, call } = world(); const id = await project(call);
  for (const [date_from, date_to] of [['2021', undefined], [undefined, '2021'], ['2021-03', '2021-03'], ['2021-03-06', '2021-03-06'], ['2016-02-29', '2016-02-29'], ['2020', '2021-06'], ['2021-03', '2021-03-31'], ['2021-03-20', '2021-03'], ['2021-06-15', '2021']]) {
    const r = await call(A, 'set_series_short_request', WC(id, { date_from, date_to }));
    assert.equal(r.isError, undefined, JSON.stringify([date_from, date_to]) + ' ' + r.text);
    const wc = stored(w, id).request.series.word_counter;
    assert.deepEqual([wc.date_from, wc.date_to], [date_from, date_to]);
  }
  for (const bad of ['2021-3', '03/06/2021', 'last year', '2021-13', '2021-00', '2021-02-30', '2015-02-29', '1800', '2101', '2021-03-06T10:00', '']) {
    refused(await call(A, 'set_series_short_request', WC(id, { date_from: bad })), /A date is a year/);
    refused(await call(A, 'set_series_short_request', WC(id, { date_to: bad })), /A date is a year/);
  }
  refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2022', date_to: '2021' })), /ends before it starts/);
  refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2021-04', date_to: '2021-03' })), /ends before it starts/);
  refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2021-03-07', date_to: '2021-03-06' })), /ends before it starts/);
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Jane Doe', 'jane doe'] })), /named once/);
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['  '] })), /politician/i);
  const seven = ['A', 'B', 'C', 'D', 'E', 'F', 'G'].map((c) => 'Person ' + c);
  argsError(await call(A, 'set_series_short_request', WC(id, { politician: seven })), 'seven');
  assert.equal((await call(A, 'set_series_short_request', WC(id, { politician: seven.slice(0, 6) }))).isError, undefined);
});

test('dateBounds reads a year, a month and a day the way the app does, and nothing else', () => {
  assert.deepEqual(dateBounds('2021'), { lo: '2021-01-01', hi: '2021-12-31' });
  assert.deepEqual(dateBounds('2021-03'), { lo: '2021-03-01', hi: '2021-03-31' });
  assert.deepEqual(dateBounds('2020-02'), { lo: '2020-02-01', hi: '2020-02-29' });
  assert.deepEqual(dateBounds('2021-02'), { lo: '2021-02-01', hi: '2021-02-28' });
  assert.deepEqual(dateBounds('2021-03-06'), { lo: '2021-03-06', hi: '2021-03-06' });
  for (const bad of ['2021-02-29', '2021-04-31', '2021-3-6', '21', '', null, 2021, '2021-03-06 ']) assert.equal(dateBounds(bad), null, String(bad));
});

test('narration is off; a spoken line (add_narration) is the person\'s ask, goes over the title card and so turns the card on (and says so)', async () => {
  const { w, call } = world(); const id = await project(call);
  const off = await call(A, 'set_series_short_request', WC(id));
  assert.equal('add_narration' in stored(w, id).request.series.word_counter, false); assert.equal(off.data.title_card, false);
  const on = await call(A, 'set_series_short_request', WC(id, { add_narration: 'How often does Biden say it?' }));
  assert.equal(on.isError, undefined, on.text);
  assert.equal(on.data.title_card, true); assert.match(on.text, /spoken over the title card, so the title card is on/);
  assert.deepEqual([stored(w, id).request.series.title_card, stored(w, id).request.series.word_counter.add_narration], [true, 'How often does Biden say it?']);
  const cardAlready = await call(A, 'set_series_short_request', WC(id, { add_narration: 'Count it.' }, { title_card: true }));
  assert.doesNotMatch(cardAlready.text, /so the title card is on/);
  for (const add_narration of ['C:' + BS + 'Users' + BS + 'a.wav', 'https://example.org/voice', 'line one\nline two', '   ']) {
    const r = await call(A, 'set_series_short_request', WC(id, { add_narration }));
    assert.equal(r.isError, true, JSON.stringify(add_narration)); assert.equal(r.code, 'args');
  }
  argsError(await call(A, 'set_series_short_request', WC(id, { add_narration: 'x'.repeat(301) })), 'over 300');
});

test('a word counter has no topic, no folders and no look (it uses the person\'s library and the counter look); word_counter goes with that template only', async () => {
  const { call } = world(); const id = await project(call);
  refused(await call(A, 'set_series_short_request', WC(id, {}, { topic: 'x' })), /no topic and no folders/);
  refused(await call(A, 'set_series_short_request', WC(id, {}, { folders: ['Speeches'] })), /no topic and no folders/);
  refused(await call(A, 'set_series_short_request', WC(id, {}, { title_look: 'counter' })), /always uses the counter look/);
  refused(await call(A, 'set_series_short_request', SHORT(id, { word_counter: { politician: ['Biden'], phrase: 'x' } })), /only goes with the word-counter template/);
  refused(await call(A, 'set_series_short_request', { project_id: id, template: 'word-counter' }), /needs word_counter/);
  refused(await call(A, 'set_series_short_request', { project_id: id, template: 'history', folders: ['Speeches'] }), /Give the topic/);
  refused(await call(A, 'set_series_short_request', { project_id: id, template: 'history', topic: 'x' }), /Name at least one/);
  refused(await call(A, 'set_series_short_request', SHORT(id, { folders: ['   '] })), /Name at least one/);
});

// ------------------------------------------------------------------------------------------------------------------------ AMV

test('an AMV: the music folder NAME, the clip folder NAMES, cut to the beat (default true); no topic, card, look or hook; the song stays the person\'s to confirm in the app', async () => {
  const { w, call } = world(); const id = await project(call);
  const r = await call(A, 'set_series_short_request', AMV(id));
  assert.equal(r.isError, undefined, r.text);
  assert.match(r.text, /confirms in the app that the song is theirs to use/);
  assert.deepEqual(stored(w, id).request, { schema: 'ryagram.compilation-request/0', phrase: 'A music video from my own clips', search: 'every', folders: ['Episode clips'], song: false, clean_cuts: false,
    rules: [], texts: [], note: '', series: { template: 'amv', title_card: false, hook_caption: false, amv: { music_folder: 'My songs', cut_to_beat: true } } });
  await call(A, 'set_series_short_request', AMV(id, { cut_to_beat: false }));
  assert.equal(stored(w, id).request.series.amv.cut_to_beat, false);
  refused(await call(A, 'set_series_short_request', { project_id: id, template: 'amv', folders: ['Episode clips'] }), /needs amv/);
  refused(await call(A, 'set_series_short_request', AMV(id, {}, { template: 'cooking', topic: 'Soup' })), /only goes with the amv template/);
  for (const extra of [{ topic: 'x' }, { title_card: true }, { title_look: 'plain' }, { hook: 'x' }, { hook_caption: true }]) refused(await call(A, 'set_series_short_request', AMV(id, {}, extra)), /no topic, title card/);
  refused(await call(A, 'set_series_short_request', AMV(id, { music_folder: 'Episode clips' })), /different folders/);
  refused(await call(A, 'set_series_short_request', AMV(id, { music_folder: 'theme song.mp3' })), /never a song file/);
  argsError(await call(A, 'set_series_short_request', AMV(id, { music_folder: '..' })), 'dots');
  refused(await call(A, 'set_series_short_request', { project_id: id, template: 'amv', amv: { music_folder: 'My songs' } }), /Name at least one/);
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
    hook: (v) => SHORT(id, { hook: v }),
    note: (v) => SHORT(id, { note: v }),
    folders: (v) => SHORT(id, { folders: [v] }),
    politician: (v) => WC(id, { politician: [v] }),
    second_politician: (v) => WC(id, { politician: ['Biden', v] }),
    phrase: (v) => WC(id, { phrase: v }),
    add_narration: (v) => WC(id, { add_narration: v }),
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

test('a folder, a politician or a music folder is never named like a file', async () => {
  const { call } = world(); const id = await project(call);
  for (const name of ['clip.mp4', 'Song.MP3', 'recipe.pdf', 'notes.txt', 'frame.png', 'data.json', 'my videos.zip', 'a.srt']) {
    refused(await call(A, 'set_series_short_request', SHORT(id, { folders: [name] })), /never a file name/);
    refused(await call(A, 'set_series_short_request', WC(id, { politician: [name] })), /never a file name/);
    refused(await call(A, 'set_series_short_request', AMV(id, { music_folder: name })), /never a song file/);
  }
  const dot = await call(A, 'set_series_short_request', SHORT(id, { folders: ['.'] }));
  argsError(dot, 'dot');
  for (const f of [' ..', ' . ', '.. ']) {         // the schema sees the name before it is trimmed: the trimmed name is looked at again
    refused(await call(A, 'set_series_short_request', SHORT(id, { folders: [f] })), /never '[.]' or '[.][.]'/);
    refused(await call(A, 'set_series_short_request', AMV(id, { music_folder: f })), /music folder/i);
  }
  for (const bad of [[], Array.from({ length: 9 }, (_, i) => 'F' + i), ['a' + BS + 'b'], ['a/b'], ['a:b']]) argsError(await call(A, 'set_series_short_request', SHORT(id, { folders: bad })), JSON.stringify(bad));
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
  await call(A, 'set_series_short_request', WC(id, { politician: ['Biden', 'Trump'], date_from: '2021' }));
  const say = async (run) => { w.setCompilationRun(A.userId, id, run); return call(A, 'get_compilation_status', { project_id: id }); };
  const none = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(none.text, /Series Short request: word-counter; 2 politicians, a date range, one phrase, narration off; no title card/); assert.match(none.text, /uses the person's library/);
  assert.match(none.text, /Hits found so far: not reported yet/);
  assert.equal(none.data.request.series.politicians, 2); assert.equal(none.data.request.series.looks_for, 'phrase');
  assert.doesNotMatch(JSON.stringify(none.data) + none.text, /Biden|Trump/, 'the politicians\' names are the AI\'s own words and are not repeated (the phrase slot shows as it does for every request)');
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

test('the status of the other series requests: the template and the switches, no hits line; a signature word counter says so; an AMV says what it is; the old compilation status is unchanged', async () => {
  const { w, call } = world(); const id = await project(call);
  await call(A, 'set_series_short_request', SHORT(id, { template: 'cooking', title_card: true, title_look: 'cooking', hook: 'Dinner in twenty minutes', hook_caption: true }));
  const cook = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(cook.text, /Series Short request: cooking about/); assert.match(cook.text, /title card on, cooking look/); assert.match(cook.text, /with the hook as a caption/); assert.doesNotMatch(cook.text, /Hits found/);
  assert.equal(cook.data.request.series.template, 'cooking'); assert.equal(cook.data.request.series.hook_caption, true); assert.equal(cook.data.request.series.title_look, 'cooking');
  assert.doesNotMatch(JSON.stringify(cook.data), /Dinner in twenty minutes/, 'the hook itself is not repeated');
  await call(A, 'set_series_short_request', WC(id, { phrase: undefined, signature: true, add_narration: 'Count it.' }));
  const sig = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(sig.text, /1 politician, signature phrases, narration on; title card on/); assert.equal(sig.data.request.series.looks_for, 'signature'); assert.equal(sig.data.request.series.narration, true);
  await call(A, 'set_series_short_request', AMV(id));
  const amv = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(amv.text, /AMV request \(a music video cut to the beat\)/); assert.doesNotMatch(amv.text, /Hits found/);
  assert.equal(amv.data.request.series.cut_to_beat, true);
  await call(A, 'set_compilation_request', { project_id: id, phrase: 'great news', folders: ['My Videos'] });
  const plain = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(plain.text, /Compilation request: /); assert.equal('series' in plain.data.request, false); assert.doesNotMatch(plain.text, /Hits found/);
});

// ------------------------------------------------------------------------------------------------------------------------ suggest_next_step

const walk = (answers) => { const k = {}; const seen = []; for (let i = 0; i < 20; i++) { const s = nextStep(k); seen.push(s); if (!s.asking) break; assert.ok(s.asking in answers, `unexpected question ${s.asking}`); Object.assign(k, { [s.asking]: answers[s.asking] }); } return seen; };

test('a word counter is asked one question at a time, never twice, never for folders, a topic or a look, never a party, and ends by writing the request', () => {
  const steps = walk({ kind: 'series_short', template: 'word-counter', have_app: true, speakers_named: true, dates_chosen: true, look_for: 'signature', title_card: true, hook_caption: true });
  assert.deepEqual(steps.map((s) => s.asking), ['kind', 'template', 'have_app', 'speakers_named', 'dates_chosen', 'look_for', 'title_card', 'hook_caption', null]);
  const last = steps.at(-1);
  assert.equal(last.step, 'write_series_request'); assert.match(last.then, /set_series_short_request/); assert.match(last.then, /add_narration only if they ask/); assert.match(last.then, /checked by a person/); assert.match(last.then, /no topic and no folders/);
  for (const s of steps) { if (s.ask) assert.equal((s.ask.match(/\?/g) ?? []).length <= 2, true, s.ask); assert.doesNotMatch((s.ask ?? '') + (s.options.join(' ')), /Democrat|Republican|opponent|versus|\bvs\b|\bpair/i, s.step); }
  assert.match(steps.find((s) => s.step === 'wc_speakers').say, /Never suggest a pairing or a party/);
  assert.match(steps.find((s) => s.step === 'wc_look_for').say, /one politician at a time/);
});

test('a look is asked only when the person wants a title card, and only the six real ones are offered; a hook line only when a caption is wanted', () => {
  const noCard = walk({ kind: 'series_short', template: 'history', have_app: true, folders_named: true, topic_named: true, title_card: false, hook_caption: false });
  assert.deepEqual(noCard.map((s) => s.asking), ['kind', 'template', 'have_app', 'folders_named', 'topic_named', 'title_card', 'hook_caption', null]);
  const card = walk({ kind: 'series_short', template: 'cooking', have_app: true, folders_named: true, topic_named: true, title_card: true, title_look: 'cooking', hook_caption: true, hook_named: true });
  assert.deepEqual(card.map((s) => s.asking), ['kind', 'template', 'have_app', 'folders_named', 'topic_named', 'title_card', 'title_look', 'hook_caption', 'hook_named', null]);
  assert.deepEqual(nextStep({ template: 'history', have_app: true, folders_named: true, topic_named: true, title_card: true }).options, REAL_LOOKS);
  assert.doesNotMatch(JSON.stringify(nextStep({ template: 'history', have_app: true, folders_named: true, topic_named: true, title_card: true })), /western|ticker|blueprint|show-style/i);
  assert.deepEqual(nextStep({ template: 'history', have_app: true, folders_named: true, topic_named: true, title_card: false }).options, ['no hook caption', 'yes, a hook caption']);
});

test('an AMV is asked for its music folder, its clip folders and the beat; no card, look, hook or topic is asked', () => {
  const steps = walk({ kind: 'series_short', template: 'amv', have_app: true, music_named: true, folders_named: true, cut_to_beat: true });
  assert.deepEqual(steps.map((s) => s.asking), ['kind', 'template', 'have_app', 'music_named', 'folders_named', 'cut_to_beat', null]);
  assert.match(steps.at(-1).then, /template amv/); assert.match(steps.at(-1).then, /song is theirs to use/);
  assert.match(nextStep({ template: 'amv', have_app: true }).ask, /song is yours to use/);
});

test('what is already known is never asked again, and the kind is worked out from any series field', () => {
  assert.equal(nextStep({ template: 'cooking' }).asking, 'have_app');
  assert.equal(nextStep({ template: 'cooking' }).kind, 'series_short');
  for (const f of [{ topic_named: true }, { hook_caption: true }, { hook_named: true }, { title_look: 'plain' }, { look_for: 'phrase' }]) assert.equal(nextStep(f).kind, 'series_short', JSON.stringify(f));
  assert.equal(nextStep({ kind: 'series_short', template: 'cooking', have_app: true, folders_named: true, topic_named: true, title_card: false, hook_caption: false }).step, 'write_series_request');
  assert.deepEqual(nextStep({ kind: 'series_short', template: 'history', have_app: true }).known.sort(), ['have_app', 'kind', 'template']);
  assert.equal(nextStep({ kind: 'series_short', template: 'history', have_app: true, folders_named: true }).asking, 'topic_named');
  assert.equal(nextStep({ kind: 'series_short', template: 'word-counter', have_app: true }).asking, 'speakers_named');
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

test('suggest_next_step as a tool: a series Short with no desktop app is told plainly; free text is never echoed; a bad template, look or phrase choice is refused', async () => {
  const { w, call } = world();
  const ok = await call(A, 'suggest_next_step', { kind: 'series_short', template: 'word-counter' });
  assert.equal(ok.isError, undefined); assert.equal(ok.data.asking, 'have_app'); assert.equal(ok.data.kind, 'series_short');
  w.setDesktopApp(B.userId, false);
  const closed = await call(B, 'suggest_next_step', { kind: 'series_short', template: 'history', have_app: true });
  assert.equal(closed.data.step, 'not_available'); assert.match(closed.text, /not available to them yet/);
  for (const bad of [{ template: 'sitcom' }, { title_look: 'western' }, { title_look: 'show' }, { card_look: 'sunny' }, { look_for: 'signature_phrases' }, { look_for: 'party' }, { topic_named: 'Wright brothers' }, { template: 'history', topic: 'C:' + BS + 'x' }]) {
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
