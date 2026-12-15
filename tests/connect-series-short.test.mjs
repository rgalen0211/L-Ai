// set_series_short_request (CONNECT 12-13, rebased on AUTOPILOT's autopilot-shorts-creator-1212 at cbfa249b): the connected AI can ASK for a series Short (cooking, history, history counter, word counter) or an AMV,
// as DATA, with the same limits as every other connector tool: names and switches only, never a path, a link, a file name or the contents of a file. The field names are AUTOPILOT's own (title_card, title_look,
// hook, hook_caption; the word counter's politician, from, to, phrase, signature, add narration) and the looks are the six it has. Plus: the status of a word counter (hit count and "every hit confirmed", no
// words from the person's videos), the choices suggest_next_step now asks one at a time, and "Windows or Mac". Against the connector's own code and its in-memory stand-in world.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import Ajv2020 from 'ajv/dist/2020.js';
import { makeCompile } from '../supabase/functions/connect-core/ajv_adapter.ts';
import { callTool } from '../supabase/functions/connect-core/dispatch.ts';
import { CONTAINER_EVENT_SETS, CONTAINER_MAX_DAYS, SERIES_TEMPLATES, TITLE_LOOKS, TOOLS, containerMust, dateBounds, fmtDate, genericPhrase, notWords } from '../supabase/functions/connect-core/tools.ts';
import { CONTAINER_KINDS, SERIES, TITLE_LOOKS as INTAKE_LOOKS, nextStep } from '../supabase/functions/connect-core/intake.ts';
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
  assert.deepEqual(Object.keys(t.inputSchema.properties.word_counter.properties), ['politician', 'container', 'date_from', 'date_to', 'phrase', 'signature', 'context_tail', 'add_narration']);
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
    series: { template: 'word-counter', title_card: false, hook_caption: false, word_counter: { politician: ['Biden'], phrase: "here's the deal", signature: false } } });   // no container yet: the app lists what the library supports
  const u = w.users.get(A.userId);
  assert.deepEqual([u.jobs.length, u.credits, u.held], [0, 100, 0]);
  const many = await call(A, 'set_series_short_request', WC(id, { politician: ['Biden', 'Trump', 'Sanders'], container: 'year:2021' }, { hook: 'Every time they say it in 2021', hook_caption: true }));
  assert.equal(many.isError, undefined, many.text);
  assert.deepEqual(stored(w, id).request.series, { template: 'word-counter', hook: 'Every time they say it in 2021', title_card: false, hook_caption: true,
    word_counter: { politician: ['Biden', 'Trump', 'Sanders'], container: 'year:2021', phrase: "here's the deal", signature: false } });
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

test('a word counter\'s dates are the app\'s: a year, a month or a day; a real date between 1900 and 2099 (the engine stops at 2099); not backwards; politicians named once, at most six', async () => {
  const { w, call } = world(); const id = await project(call);
  // with no container the dates ARE the container: both ends, at most a year (366 days) long
  for (const [date_from, date_to] of [['2021', '2021'], ['2021-03', '2021-03'], ['2021-03-06', '2021-03-06'], ['2016-02-29', '2016-02-29'], ['2020', '2021-01-01'], ['2021-03', '2021-03-31'], ['2021-03-20', '2021-03'], ['2021-06-15', '2021'], ['2099', '2099'], ['2099-12-31', '2099-12-31'], ['1900', '1900-06']]) {
    const r = await call(A, 'set_series_short_request', WC(id, { date_from, date_to }));
    assert.equal(r.isError, undefined, JSON.stringify([date_from, date_to]) + ' ' + r.text);
    const wc = stored(w, id).request.series.word_counter;
    assert.deepEqual([wc.date_from, wc.date_to, 'container' in wc], [date_from, date_to, false]);
  }
  for (const bad of ['2021-3', '03/06/2021', 'last year', '2021-13', '2021-00', '2021-02-30', '2015-02-29', '1800', '2100', '2101', '2100-01-01', '2100-12', '2021-03-06T10:00', '']) {
    refused(await call(A, 'set_series_short_request', WC(id, { date_from: bad, date_to: '2021' })), /A date is a year/);
    refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2021', date_to: bad })), /A date is a year/);
  }
  assert.equal(dateBounds('2099-12-31').hi, '2099-12-31'); assert.equal(dateBounds('2100'), null); assert.equal(dateBounds('2100-01-01'), null); assert.equal(dateBounds('1899'), null);
  assert.match((await call(A, 'set_series_short_request', WC(id, { date_from: '2100', date_to: '2100' }))).text, /between 1900 and 2099\./);
  refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2022', date_to: '2021' })), /ends before it starts/);
  refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2021-04', date_to: '2021-03' })), /ends before it starts/);
  refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2021-03-07', date_to: '2021-03-06' })), /ends before it starts/);
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Jane Doe', 'jane doe'] })), /named once/);
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['  '] })), /politician/i);
  const seven = ['A', 'B', 'C', 'D', 'E', 'F', 'G'].map((c) => 'Person ' + c);
  argsError(await call(A, 'set_series_short_request', WC(id, { politician: seven })), 'seven');
  assert.equal((await call(A, 'set_series_short_request', WC(id, { politician: seven.slice(0, 6) }))).isError, undefined);
});

test('a date range is a container only when it is at most a year; one end alone is not a range; with a container the dates are refused, except to choose the footage read for signature phrases', async () => {
  assert.equal(CONTAINER_MAX_DAYS, 366);
  const { w, call } = world(); const id = await project(call);
  assert.equal((await call(A, 'set_series_short_request', WC(id, { date_from: '2020-01-01', date_to: '2021-01-01' }))).isError, undefined, '366 days');
  const long = await call(A, 'set_series_short_request', WC(id, { date_from: '2020-01-01', date_to: '2021-01-02' }));
  refused(long, /only when it is at most a year/); assert.match(long.text, /term or a campaign/);
  refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2015', date_to: '2021' })), /only when it is at most a year/);
  refused(await call(A, 'set_series_short_request', WC(id, { date_from: '2021' })), /needs both date_from and date_to/);
  refused(await call(A, 'set_series_short_request', WC(id, { date_to: '2021' })), /needs both date_from and date_to/);
  for (const dates of [{ date_from: '2021' }, { date_to: '2021' }, { date_from: '2021', date_to: '2021' }]) refused(await call(A, 'set_series_short_request', WC(id, { container: 'year:2021', ...dates })), /A container sets the dates itself/);
  const sig = (wc) => WC(id, { phrase: undefined, signature: true, ...wc });
  for (const dates of [{ date_from: '2015' }, { date_to: '2019-03' }, { date_from: '2015', date_to: '2021' }]) {      // the footage read for the phrases: any span, either end
    const r = await call(A, 'set_series_short_request', sig({ container: 'year:2021', ...dates }));
    assert.equal(r.isError, undefined, JSON.stringify(dates) + r.text);
    assert.deepEqual(stored(w, id).request.series.word_counter, { politician: ['Biden'], container: 'year:2021', signature: true, ...dates });
  }
  const noCont = await call(A, 'set_series_short_request', sig({ date_from: '2015', date_to: '2021' }));
  assert.equal(noCont.isError, undefined, 'signature phrases read these dates; the container is still open'); assert.equal(noCont.data.container_open, true);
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

// ------------------------------------------------------------------------------------------------------------------------ the container (AUTOPILOT 4b16d850)

test('the container is one of AUTOPILOT\'s shapes and ids exactly: year, term, campaign, event set, event set within a year; each is saved as sent', async () => {
  const { w, call } = world(); const id = await project(call);
  const ok = [['Trump', 'year:2017'], ['Trump', 'year:1900'], ['Trump', 'year:2099'], ['Trump', 'term:trump-1'], ['Trump', 'term:trump-2'], ['Barack Obama', 'term:obama-1'], ['Obama', 'term:obama-2'], ['Biden', 'term:biden-1'],
    ['Trump', 'campaign:trump-2016'], ['Trump', 'campaign:trump-2020'], ['Trump', 'campaign:trump-2024'], ['Obama', 'campaign:obama-2008'], ['Obama', 'campaign:obama-2012'], ['Biden', 'campaign:biden-2020'],
    ...Object.keys(CONTAINER_EVENT_SETS).flatMap((set) => [['Trump', 'events:' + set], ['Trump', `events:${set}/2020`]])];
  assert.deepEqual(Object.keys(CONTAINER_EVENT_SETS), ['state-of-the-union', 'weekly-address', 'rallies', 'troops', 'press-conferences', 'debates', 'inaugural']);
  assert.equal(ok.length, 28);
  for (const group of [ok.slice(0, 14), ok.slice(14)]) {
    const { w: w2, call: call2 } = world(); const id2 = await project(call2);
    for (const [who, container] of group) {
      const r = await call2(A, 'set_series_short_request', WC(id2, { politician: [who], container }));
      assert.equal(r.isError, undefined, container + ' ' + r.text);
      assert.deepEqual([stored(w2, id2).request.series.word_counter.container, r.data.container, r.data.container_open], [container, container, false]);
      assert.match(r.text, new RegExp('one container \\(' + container.replace(/[/.]/g, '\\$&') + '\\)'));
    }
  }
  void w;
});

test('a container that is not one of AUTOPILOT\'s is refused in words, never mapped: bad years, bad ids, another politician\'s term, a term for several, bad event sets, extra text, links and paths', async () => {
  const groups = [
    ['Trump', ['year:1899', 'year:2100', 'year:20177', 'year:201', 'year:abcd', 'Year:2017', 'year: 2017', 'year:2017 ', ' year:2017', 'year:2017/2018', 'year', 'year:', '2017', 'decade:2010', 'dates:2020-01-01..2020-12-31']],
    ['Trump', ['term:trump-3', 'term:obama-1', 'term:biden-1', 'term:trump', 'term:trump-10', 'term:Trump-1', 'campaign:trump-2021', 'campaign:trump-20', 'campaign:biden-2020', 'campaign:obama-2008', 'campaign:trump-2020/2020']],
    ['Trump', ['events:parades', 'events:', 'events:rallies/20', 'events:rallies/2020/x', 'events:rallies/abcd', 'events:Rallies', 'events:rallies/1899', 'events:rallies/2100', 'events:rallies2020', 'x'.repeat(41), '']],
    ['Trump', ['C:' + BS + 'Users' + BS + 'a', '/home/me/clips', 'https://example.org/a', 'year:2017\nyear:2018', 'year:2017;drop', "term:trump-1'--"]],
  ];
  for (const [who, list] of groups) {
    const { w, call } = world(); const id = await project(call);
    for (const container of list) {
      const r = await call(A, 'set_series_short_request', WC(id, { politician: [who], container }));
      assert.equal(r.isError, true, JSON.stringify(container) + ' was saved'); assert.equal(r.code, 'args', JSON.stringify(container));
    }
    assert.equal(stored(w, id), undefined, 'nothing was saved');
  }
  const { call } = world(); const id = await project(call);
  refused(await call(A, 'set_series_short_request', WC(id, { container: 'term:obama-1' })), /is not one of this politician's terms \(term:biden-1\)/);
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Jane Doe'], container: 'term:trump-1' })), /none known for them/);
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Trump', 'Biden'], container: 'term:trump-1' })), /belongs to one politician/);
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Trump', 'Biden'], container: 'campaign:trump-2020' })), /belongs to one politician/);
  refused(await call(A, 'set_series_short_request', WC(id, { container: 'events:parades' })), /not an event set: choose one of state-of-the-union/);
  argsError(await call(A, 'set_series_short_request', WC(id, { container: 'year:2100' })), 'the schema already refuses a shape that is not AUTOPILOT\'s');
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Trump'], container: 'term:trump-3' })), /is not one of this politician's terms \(term:trump-1, term:trump-2\)/);
  for (const container of ['year:2017', 'events:rallies/2020', 'events:debates']) assert.equal((await call(A, 'set_series_short_request', WC(id, { politician: ['Trump', 'Biden'], container }))).isError, undefined, 'a year or an event set suits several politicians: ' + container);
  argsError(await call(A, 'set_series_short_request', SHORT(id, { container: 'year:2017' })), 'container belongs inside word_counter');
  refused(await call(A, 'set_series_short_request', SHORT(id, { word_counter: { politician: ['Trump'], phrase: 'x', container: 'year:2017' } })), /only goes with the word-counter template/);
});

test('with no container the request is saved OPEN: the answer says the app lists what the library supports and nothing is made until the person picks one, and never picks one itself', async () => {
  const { w, call } = world(); const id = await project(call);
  const r = await call(A, 'set_series_short_request', WC(id));
  assert.equal(r.isError, undefined, r.text);
  assert.match(r.text, /No container is chosen yet: the Ryagram app lists the containers the person's library supports, with hit counts, and makes nothing until the person picks one\. Do not choose one for them\./);
  assert.deepEqual([r.data.container, r.data.container_open], [null, true]);
  assert.equal('container' in stored(w, id).request.series.word_counter, false, 'none is invented');
  const sig = await call(A, 'set_series_short_request', WC(id, { phrase: undefined, signature: true }));
  assert.equal(sig.data.container_open, true);
  const day = await call(A, 'set_series_short_request', WC(id, { date_from: '2020', date_to: '2020' }));
  assert.deepEqual([day.data.container, day.data.container_open], [null, false]); assert.match(day.text, /date range, one container of at most a year/);
  const dstat = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(dstat.text, /1 politician, a date range, one phrase/); assert.deepEqual([dstat.data.request.series.container, dstat.data.request.series.container_open], [null, false]);
  const named = await call(A, 'set_series_short_request', WC(id, { container: 'events:rallies/2020' }));
  assert.deepEqual([named.data.container, named.data.container_open], ['events:rallies/2020', false]);
  assert.doesNotMatch(named.text, /No container is chosen yet/);
  const sd = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(sd.text, /container events:rallies\/2020/); assert.deepEqual([sd.data.request.series.container, sd.data.request.series.container_open], ['events:rallies/2020', false]);
  await call(A, 'set_series_short_request', WC(id));
  const open = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(open.text, /2 politicians|1 politician, no container yet \(the app lists what the library supports\), one phrase/); assert.equal(open.data.request.series.container_open, true);
  // a stored container that is not in AUTOPILOT's shape is never shown to the AI
  w.users.get(A.userId).requests.get(id).request.series.word_counter.container = 'C:' + BS + 'x';
  const junk = await call(A, 'get_compilation_status', { project_id: id });
  assert.equal(junk.data.request.series.container, null); assert.doesNotMatch(JSON.stringify(junk), /Users|C:/);
});

test('a custom title must contain the container\'s words (the same words as the app): year, term, campaign, event set, a date range; case does not matter; no container means no custom title', async () => {
  assert.equal(fmtDate('2021-03-06'), 'Mar 6, 2021'); assert.equal(fmtDate('2021-12-01'), 'Dec 1, 2021');
  const cases = [
    [{ politician: ['Trump'], container: 'year:2017' }, '2017', 'Every time Trump said it in 2017'],
    [{ politician: ['Trump'], container: 'term:trump-1' }, 'first term', 'The FIRST TERM count'],
    [{ politician: ['Trump'], container: 'term:trump-2' }, 'second term', 'Every one in the second term'],
    [{ politician: ['Biden'], container: 'term:biden-1' }, 'term', 'Biden\'s term in words'],
    [{ politician: ['Trump'], container: 'campaign:trump-2020' }, '2020 campaign', 'The 2020 campaign, counted'],
    [{ politician: ['Obama'], container: 'campaign:obama-2008' }, '2008 campaign', 'Obama on the 2008 campaign trail'],
    [{ politician: ['Trump'], container: 'events:rallies' }, 'rallies', 'Every one at his rallies'],
    [{ politician: ['Trump'], container: 'events:rallies/2020' }, 'rallies', 'rallies of 2020, counted'],
    [{ politician: ['Trump'], container: 'events:state-of-the-union' }, 'State of the Union addresses', 'In the State of the Union addresses'],
    [{ politician: ['Trump'], container: 'events:troops' }, 'speeches to the troops', 'Speeches to the troops, counted'],
    [{ politician: ['Trump'], date_from: '2020', date_to: '2020' }, '2020', 'The whole of 2020'],
    [{ politician: ['Trump'], date_from: '2020-01', date_to: '2020-12' }, '2020', 'Every time in 2020'],
    [{ politician: ['Trump'], date_from: '2021-03-06', date_to: '2021-04-30' }, 'Mar 6, 2021', 'Since Mar 6, 2021'],
    [{ politician: ['Trump'], date_from: '2021-03', date_to: '2021-03-31' }, 'Mar 1, 2021', 'From Mar 1, 2021, the count'],
    [{ politician: ['Trump'], date_from: '2020', date_to: '2021-01-01' }, 'Jan 1, 2020', 'Every time since Jan 1, 2020'],
  ];
  for (let g = 0; g < cases.length; g += 6) {
    const { w, call } = world(); const id = await project(call);
    for (const [wc, must, hook] of cases.slice(g, g + 6)) {
      const good = await call(A, 'set_series_short_request', WC(id, wc, { hook }));
      assert.equal(good.isError, undefined, JSON.stringify(wc) + ' ' + good.text); assert.equal(stored(w, id).request.series.hook, hook);
      const without = await call(A, 'set_series_short_request', WC(id, wc, { hook: 'Every time they said it' }));
      refused(without, new RegExp(`The title must name the container the clips come from: put '${must.replace(/[.,]/g, '\\$&')}' in it`));
    }
  }
  const { w, call } = world(); const id = await project(call);
  await call(A, 'set_series_short_request', WC(id, { container: 'year:2017' }, { hook: 'In 2017, counted' }));
  const none = await call(A, 'set_series_short_request', WC(id, {}, { hook: 'Every time Biden said the deal' }));
  refused(none, /A custom title must contain the container's words, so choose the container first/);
  assert.equal(stored(w, id).request.series.hook, 'In 2017, counted', 'a refused call changes nothing');
  refused(await call(A, 'set_series_short_request', WC(id, { phrase: undefined, signature: true, date_from: '2015', date_to: '2021' }, { hook: 'In 2017' })), /choose the container first/);
  const sigOk = await call(A, 'set_series_short_request', WC(id, { phrase: undefined, signature: true, container: 'year:2017', date_from: '2015' }, { hook: 'Their words of 2017' }));
  assert.equal(sigOk.isError, undefined, sigOk.text);
  const noHook = await call(A, 'set_series_short_request', WC(id, {}));
  assert.equal(noHook.isError, undefined, 'no custom title: the app makes its own with the container\'s words');
  assert.equal('hook' in stored(w, id).request.series, false);
});

test('containerMust: the words each container needs, and the politician\'s last name picks the term', () => {
  assert.deepEqual(containerMust('year:2017', ['Trump']), { ok: true, must: '2017' });
  assert.deepEqual(containerMust('term:trump-2', ['Donald J. Trump']), { ok: true, must: 'second term' });
  assert.deepEqual(containerMust('term:biden-1', ['  Joe Biden  ']), { ok: true, must: 'term' });
  assert.deepEqual(containerMust('campaign:biden-2020', ['biden']), { ok: true, must: '2020 campaign' });
  assert.deepEqual(containerMust('events:inaugural/1999', ['x']), { ok: true, must: 'inaugural addresses' });
  for (const [spec, people] of [['term:obama-1', ['Trump']], ['term:trump-1', ['Trump', 'Biden']], ['term:trump-1', []], ['campaign:trump-2019', ['Trump']], ['events:x', ['Trump']], ['toString:1', ['x']], ['__proto__:x', ['x']]]) assert.equal(containerMust(spec, people).ok, false, spec);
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
  await call(A, 'set_series_short_request', WC(id, { politician: ['Biden', 'Trump'], container: 'year:2021' }));
  const say = async (run) => { w.setCompilationRun(A.userId, id, run); return call(A, 'get_compilation_status', { project_id: id }); };
  const none = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(none.text, /Series Short request: word-counter; 2 politicians, container year:2021, one phrase, narration off; no title card/); assert.match(none.text, /uses the person's library/);
  assert.match(none.text, /Hits found so far: not reported yet/);
  assert.equal(none.data.request.series.politicians, 2); assert.equal(none.data.request.series.looks_for, 'phrase'); assert.deepEqual([none.data.request.series.container, none.data.request.series.container_open], ['year:2021', false]);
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
  assert.match(sig.text, /1 politician, no container yet \(the app lists what the library supports\), signature phrases, narration on; title card on/); assert.equal(sig.data.request.series.container_open, true); assert.equal(sig.data.request.series.container, null); assert.equal(sig.data.request.series.looks_for, 'signature'); assert.equal(sig.data.request.series.narration, true);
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
  const steps = walk({ kind: 'series_short', template: 'word-counter', have_app: true, speakers_named: true, look_for: 'phrase', container_kind: 'year', context_tail: false, title_card: true, hook_caption: true });
  assert.deepEqual(steps.map((s) => s.asking), ['kind', 'template', 'have_app', 'speakers_named', 'look_for', 'container_kind', 'context_tail', 'title_card', 'hook_caption', null]);
  const last = steps.at(-1);
  assert.equal(last.step, 'write_series_request'); assert.match(last.then, /set_series_short_request/); assert.match(last.then, /add_narration only if they ask/); assert.match(last.then, /checked by a person/); assert.match(last.then, /no topic and no folders/);
  for (const s of steps) { if (s.ask) assert.equal((s.ask.match(/\?/g) ?? []).length <= 2, true, s.ask); assert.doesNotMatch((s.ask ?? '') + (s.options.join(' ')), /Democrat|Republican|opponent|versus|\bvs\b|\bpair/i, s.step); }
  assert.match(steps.find((s) => s.step === 'wc_speakers').say, /Never suggest a pairing or a party/);
  assert.match(steps.find((s) => s.step === 'wc_look_for').say, /one politician at a time/);
  assert.match(last.then, /container if they chose one/); assert.match(last.then, /never guess one/); assert.match(last.then, /custom hook must contain the container's words/);
});

test('a word counter with no container: the intake ASKS for one, offers the kinds and the way to see what the library supports, and never guesses', () => {
  const base = { kind: 'series_short', template: 'word-counter', have_app: true, speakers_named: true, look_for: 'phrase' };
  const ask = nextStep(base);
  assert.equal(ask.step, 'wc_container'); assert.equal(ask.asking, 'container_kind');
  assert.deepEqual(ask.options, ['a year (for example 2017)', "a term of office (for example Trump's first term)", 'a campaign (for example Trump 2020)', 'one kind of event (for example all rallies)',
    'one kind of event in one year (for example rallies in 2020)', 'a date range of at most one year', 'a speed run: as many as fit in under a minute, from all their footage (one politician)', "I'm not sure: show me what my library has"]);
  assert.match(ask.say, /NEVER guess or choose one for the person/); assert.match(ask.say, /only the Ryagram app can see/); assert.match(ask.say, /hit counts and seconds/); assert.match(ask.say, /container_kind open/);
  assert.match(ask.say, /ONE politician/); for (const set of Object.keys(CONTAINER_EVENT_SETS)) assert.ok(ask.say.includes(set), set);
  assert.deepEqual(ask.known.sort(), ['have_app', 'kind', 'look_for', 'speakers_named', 'template']);
  // signature phrases: a date range is not a container there, so it is not offered
  const sig = nextStep({ ...base, look_for: 'signature' });
  assert.equal(sig.step, 'wc_container'); assert.equal(sig.options.some((o) => /date range/.test(o)), false); assert.doesNotMatch(sig.ask, /date range/);
  // each answer moves on, none is guessed: the kind, then (only when needed) the dates, then the card
  for (const kind of ['year', 'term', 'campaign', 'events', 'events_year', 'open']) assert.equal(nextStep({ ...base, container_kind: kind }).asking, 'context_tail', kind);
  assert.equal(nextStep({ ...base, container_kind: 'speedrun' }).asking, 'title_card', 'a speed run is cut tight: no context tail is asked, and no dates');
  const dates = nextStep({ ...base, container_kind: 'dates' });
  assert.equal(dates.step, 'wc_dates'); assert.equal(dates.asking, 'dates_chosen'); assert.match(dates.ask, /at most one year apart/);
  assert.equal(nextStep({ ...base, container_kind: 'dates', dates_chosen: true, context_tail: false }).asking, 'title_card');
  const sigYear = nextStep({ ...base, look_for: 'signature', container_kind: 'year' });
  assert.equal(sigYear.step, 'wc_dates'); assert.match(sigYear.ask, /read for the phrases/);
  assert.equal(nextStep({ ...base, look_for: 'signature', container_kind: 'open', context_tail: false }).asking, 'title_card');
  assert.equal(nextStep({ ...base, look_for: 'signature', container_kind: 'year', dates_chosen: true, context_tail: false }).asking, 'title_card');
  // a container choice alone shows the Short is a series Short, and a bad kind is refused by the tool
  assert.equal(nextStep({ container_kind: 'year' }).kind, 'series_short');
  assert.deepEqual([...CONTAINER_KINDS], ['year', 'term', 'campaign', 'events', 'events_year', 'dates', 'speedrun', 'open']);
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
  for (const bad of [{ template: 'sitcom' }, { title_look: 'western' }, { title_look: 'show' }, { card_look: 'sunny' }, { look_for: 'signature_phrases' }, { look_for: 'party' }, { container_kind: 'decade' }, { container_kind: 'year:2017' }, { container: 'year' }, { topic_named: 'Wright brothers' }, { template: 'history', topic: 'C:' + BS + 'x' }]) {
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

// ------------------------------------------------------------------------------------------------------------------------ a speed run and the context tail (AUTOPILOT 9013ac48, Ryan 12-14)

test('speedrun:60 is a container that is a time limit: one politician, no dates, its words are "under a minute"', async () => {
  assert.deepEqual(containerMust('speedrun:60', ['Mike Pence']), { ok: true, must: 'under a minute' });
  for (const bad of ['speedrun:30', 'speedrun:', 'speedrun', 'speedrun:600', 'speedrun:060', 'Speedrun:60', 'speedrun:60 ', 'speedrun:60/2020']) assert.equal(containerMust(bad, ['Mike Pence']).ok, false, bad);
  assert.equal(containerMust('speedrun:60', ['A', 'B']).why, 'A speed run is one politician.');
  assert.equal(containerMust('speedrun:60', []).why, 'A speed run is one politician.');
  assert.match(containerMust('speedrun:30', ['A']).why, /not a container\. Write one of: .*speedrun:60/);
  const { w, call } = world(); const id = await project(call);
  const r = await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60' }));
  assert.equal(r.isError, undefined, r.text);
  assert.deepEqual([r.data.container, r.data.container_open, r.data.context_tail, r.data.context_tail_suggested], ['speedrun:60', false, false, false]);
  assert.deepEqual(stored(w, id).request.series.word_counter, { politician: ['Mike Pence'], container: 'speedrun:60', phrase: "here's the deal", signature: false });
  assert.match(r.text, /one container \(speedrun:60\)/);
  // signature phrases work for one politician; the AI may not choose footage dates for a speed run, which reads all of it
  assert.equal((await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60', phrase: undefined, signature: true }))).isError, undefined);
  for (const dates of [{ date_from: '2018' }, { date_to: '2018' }, { date_from: '2018', date_to: '2018' }]) {
    refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60', phrase: undefined, signature: true, ...dates })), /A speed run reads all their footage: leave date_from and date_to out\./);
    refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60', ...dates })), /A speed run reads all their footage/);
  }
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence', 'Barack Obama'], container: 'speedrun:60' })), /A speed run is one politician\./);
  argsError(await call(A, 'set_series_short_request', WC(id, { container: 'speedrun:30' })), 'only 60 is a speed run');
  // a custom hook must hold the words under a minute (case ignored); the default title is the engine's
  assert.equal((await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60' }, { hook: "How many 'men and women' in Under A Minute?!" }))).isError, undefined);
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60' }, { hook: 'Every men and women in 2018' })), /put 'under a minute' in it/);
});

test('context_tail is a plain yes or no, off unless the person ticks it, never with a speed run; a generic phrase only SUGGESTS it', async () => {
  const { w, call } = world(); const id = await project(call);
  const off = await call(A, 'set_series_short_request', WC(id, { politician: ['Obama'], container: 'term:obama-2', phrase: 'middle class' }));
  assert.equal(off.isError, undefined, off.text); assert.equal('context_tail' in stored(w, id).request.series.word_counter, false, 'not given: not stored, so the app uses its default (off)');
  assert.deepEqual([off.data.context_tail, off.data.context_tail_suggested], [false, false]); assert.doesNotMatch(off.text, /generic/);
  const sug = await call(A, 'set_series_short_request', WC(id, { politician: ['Obama'], container: 'term:obama-2', phrase: 'make sure' }));
  assert.equal(sug.isError, undefined, sug.text);
  assert.deepEqual([sug.data.context_tail, sug.data.context_tail_suggested], [false, true]);
  assert.match(sug.text, /generic one, so suggest the context tail/); assert.match(sug.text, /stays off until they say yes/); assert.match(sug.text, /do not turn it on for them/);
  assert.equal('context_tail' in stored(w, id).request.series.word_counter, false, 'a suggestion is never saved as a yes');
  const on = await call(A, 'set_series_short_request', WC(id, { politician: ['Obama'], container: 'term:obama-2', phrase: 'make sure', context_tail: true }));
  assert.deepEqual([on.data.context_tail, on.data.context_tail_suggested], [true, false]); assert.match(on.text, /Context tail is on/);
  assert.equal(stored(w, id).request.series.word_counter.context_tail, true);
  const no = await call(A, 'set_series_short_request', WC(id, { politician: ['Obama'], container: 'term:obama-2', phrase: 'make sure', context_tail: false }));
  assert.deepEqual([no.data.context_tail, no.data.context_tail_suggested], [false, true]); assert.equal(stored(w, id).request.series.word_counter.context_tail, false);
  // signature phrases are not known here: nothing is suggested (the app's plan says it)
  assert.equal((await call(A, 'set_series_short_request', WC(id, { phrase: undefined, signature: true, container: 'year:2017' }))).data.context_tail_suggested, false);
  // not with a speed run, in the engine's words
  refused(await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60', context_tail: true })), /A speed run is cut tight: leave the context tail off\./);
  assert.equal((await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60', context_tail: false }))).isError, undefined, 'false is the default');
  assert.equal((await call(A, 'set_series_short_request', WC(id, { politician: ['Mike Pence'], container: 'speedrun:60', phrase: 'make sure' }))).data.context_tail_suggested, false, 'a speed run is cut tight: nothing is suggested');
  for (const bad of ['yes', 1, 0, null, 'true']) argsError(await call(A, 'set_series_short_request', WC(id, { context_tail: bad })), JSON.stringify(bad));
  argsError(await call(A, 'set_series_short_request', SHORT(id, { context_tail: true })), 'context_tail belongs inside word_counter');
  // the status line says it
  await call(A, 'set_series_short_request', WC(id, { politician: ['Obama'], container: 'term:obama-2', phrase: 'make sure', context_tail: true }));
  const st = await call(A, 'get_compilation_status', { project_id: id });
  assert.match(st.text, /context tail on/); assert.equal(st.data.request.series.context_tail, true);
});

test('generic phrases are the engine\'s: only small words and the generic list; one other word and it is not generic', () => {
  for (const p of ['make sure', 'I promise', 'we will', 'going to', 'Make   SURE!', 'I\u2019ll', 'we have to', 'let me tell you', 'never ever', 'we are going to get it done']) assert.equal(genericPhrase(p), p !== 'I\u2019ll', p);
  for (const p of ['middle class', 'men and women', 'law enforcement', 'other countries', 'make sure jobs', 'thank you', '', '   ', '!!!']) assert.equal(genericPhrase(p), false, p);
});

test('suggest_next_step: a speed run skips dates and the context tail; the context tail is asked once, never guessed, and refused with a speed run', async () => {
  const base = { kind: 'series_short', template: 'word-counter', have_app: true, speakers_named: true, look_for: 'phrase' };
  const ask = nextStep(base);
  assert.ok(ask.options.includes('a speed run: as many as fit in under a minute, from all their footage (one politician)'));
  assert.match(ask.say, /speedrun:60/); assert.match(ask.say, /one politician, no dates, no context tail/); assert.match(ask.then, /speedrun \(a speed run/);
  const speed = nextStep({ ...base, container_kind: 'speedrun' });
  assert.equal(speed.asking, 'title_card', 'no dates and no context tail are asked for a speed run');
  const sigSpeed = nextStep({ ...base, look_for: 'signature', container_kind: 'speedrun' });
  assert.equal(sigSpeed.asking, 'title_card', 'a speed run reads all footage: the footage dates are not asked');
  const tail = nextStep({ ...base, container_kind: 'year' });
  assert.equal(tail.step, 'wc_context_tail'); assert.equal(tail.asking, 'context_tail'); assert.deepEqual(tail.options, ['no, just the phrase', 'yes, run on to the end of the sentence']);
  assert.match(tail.say, /make, sure, promise/); assert.match(tail.say, /never turn it on for them/); assert.match(tail.say, /another voice's turn/); assert.match(tail.ask, /off unless you say yes/);
  assert.equal(nextStep({ ...base, container_kind: 'year', context_tail: false }).asking, 'title_card');
  assert.equal(nextStep({ ...base, container_kind: 'year', context_tail: true }).asking, 'title_card');
  assert.equal(nextStep({ ...base, container_kind: 'open' }).asking, 'context_tail');
  const refuse = nextStep({ ...base, container_kind: 'speedrun', context_tail: true });
  assert.equal(refuse.step, 'wc_context_tail_refused'); assert.equal(refuse.asking, 'context_tail'); assert.equal(refuse.reask, true); assert.equal(refuse.say, 'A speed run is cut tight: leave the context tail off.');
  assert.deepEqual(refuse.known.sort(), ['container_kind', 'context_tail', 'have_app', 'kind', 'look_for', 'speakers_named', 'template']);
  assert.equal(nextStep({ ...base, container_kind: 'speedrun', context_tail: false }).asking, 'title_card');
  assert.equal(nextStep({ context_tail: true }).kind, 'series_short');
  const dates = nextStep({ ...base, look_for: 'signature', container_kind: 'year' }); assert.equal(dates.step, 'wc_dates');
  assert.equal(nextStep({ ...base, look_for: 'signature', container_kind: 'year', dates_chosen: true }).step, 'wc_context_tail');
  const last = nextStep({ ...base, container_kind: 'speedrun', title_card: false, hook_caption: false });
  assert.equal(last.step, 'write_series_request'); assert.match(last.then, /under a minute/); assert.match(last.then, /context_tail true only if they said yes, never with speedrun:60/); assert.match(last.then, /never with a speed run, which reads all their footage/);
  // through the tool: the input is closed and takes a yes or no
  const { call } = world();
  const r = await call(A, 'suggest_next_step', { ...base, container_kind: 'speedrun', context_tail: true });
  assert.equal(r.isError, undefined, r.text); assert.equal(r.data.step, 'wc_context_tail_refused'); assert.match(r.text, /A speed run is cut tight/);
  argsError(await call(A, 'suggest_next_step', { ...base, context_tail: 'yes' }), 'a yes or no');
  assert.equal((await call(A, 'suggest_next_step', { ...base, container_kind: 'speedrun' })).data.asking, 'title_card');
  argsError(await call(A, 'suggest_next_step', { ...base, container_kind: 'speedrun:60' }), 'the kind is speedrun, not the container text');
});

test('2099 is the last year everywhere the connector reads a date: the schema words, the checks and the saved answer agree with the engine', () => {
  assert.deepEqual([dateBounds('2099'), dateBounds('2100')].map((x) => x !== null), [true, false]);
  assert.match(TOOLS.find((t) => t.name === 'set_series_short_request').inputSchema.properties.word_counter.properties.container.pattern, /\(19\|20\)\[0-9\]\{2\}/);
  assert.equal(containerMust('year:2099', ['Trump']).ok, true);
});
