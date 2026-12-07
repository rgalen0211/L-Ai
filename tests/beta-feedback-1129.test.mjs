// The Beta feedback control (WEB 11-29, branch web-beta-feedback-1129): OFF by default, four closed choices, the note rules, BUILDER's refusal sentences word for word, the words equal the numbered list in
// docs/beta-feedback-words-1129.md, and with the switch off nothing is drawn and no call is made. Mock only: nothing here touches a live function.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const read = p => fs.readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const BS = String.fromCharCode(92);
const EMDASH = String.fromCharCode(0x2014);

// a tiny element stand-in, enough to build and click the control
function el(tag, attrs = {}, kids = []) {
  const e = { tag, attrs: { ...attrs }, kids, listeners: {}, text: '', hidden: false, disabled: false, value: '', classList: { toggle() {} } };
  e.addEventListener = (n, f) => { (e.listeners[n] = e.listeners[n] || []).push(f); };
  e.setAttribute = (k, v) => { e.attrs[k] = v; };
  e.replaceChildren = (...k) => { e.kids = k; };
  e.click = async () => { for (const f of e.listeners.click || []) await f(); };
  Object.defineProperty(e, 'textContent', { get: () => e.text, set: v => { e.text = v; } });
  return e;
}
const h = (tag, attrs = {}, ...kids) => el(tag, attrs, kids.flat().filter(k => k != null && k !== false).map(k => typeof k === 'string' ? { tag: '#text', text: k, kids: [] } : k));
const walk = (e, f) => { f(e); (e.kids || []).forEach(k => walk(k, f)); };
const find = (e, f) => { const out = []; walk(e, x => { if (f(x)) out.push(x); }); return out; };
const textOf = e => { let t = ''; walk(e, x => { if (x.tag === '#text') t += x.text + ' '; }); return t; };

function load(win) { vm.runInNewContext(read('assets/beta-feedback.js'), { window: win }); return win.ryagramBetaFeedback; }
const cfg = v => ({ ryagramConfig: { betaFeedback: v }, ryagramSwitches: { featureOn: n => (n === 'betaFeedback' ? v === true : false) } });
const compWin = {}; vm.runInNewContext(read('assets/app-compilations.js'), { window: compWin });

test('SWITCH: betaFeedback is ON in the config on the Beta-feedback branch (false is the undo), and the control draws nothing and calls nothing while it is off', async () => {
  assert.match(read('assets/ryagram-config.js'), /^\s*betaFeedback: true,/m);
  const calls = [];
  const B = load({ ...cfg(false) });
  assert.equal(B.enabled(), false);
  B.init({ h, data: { addBetaFeedback: async a => { calls.push(a); return {}; } } });
  assert.equal(B.mount({ part: 'compilations', subject_kind: 'project', subject_id: 'p1' }), null);
  assert.deepEqual(calls, []);
  assert.equal(load({ ryagramConfig: {}, ryagramSwitches: { featureOn: () => false } }).enabled(), false);
  assert.equal(load({}).enabled(), false);
  assert.equal(load({ ryagramMock: {} }).enabled(), true, 'mock mode shows it (fake core)');
});

test('SWITCH: the page makes no network call of its own; the only door is data.addBetaFeedback, which sends only the five named arguments to my_beta_feedback_add', () => {
  const page = read('assets/beta-feedback.js');
  assert.ok(!/fetch\(|XMLHttpRequest|FormData|FileReader|sendBeacon|WebSocket|\.rpc\(/.test(page));
  const d = read('assets/app-data.js');
  assert.ok(d.includes("client.rpc('my_beta_feedback_add', { p_part: args.p_part, p_subject_kind: args.p_subject_kind, p_subject_id: args.p_subject_id, p_choice: args.p_choice, p_note: args.p_note })"));
  assert.ok(d.includes("client.rpc('my_beta_feedback_list')"));
  assert.match(read('assets/app-library.js'), /feedback: window\.ryagramBetaFeedback/);
  assert.match(read('assets/app-compilations.js'), /subject_kind: 'project'/);
});

test('CHOICES: exactly worked, wrong_result, broke, too_slow, nothing else; the parts and subject kinds are BUILDER closed lists', () => {
  const B = load(cfg(true));
  assert.deepEqual([...B.CHOICES], ['worked', 'wrong_result', 'broke', 'too_slow']);
  assert.deepEqual([...B.PARTS], ['compilations', 'compilations_app', 'games', 'geo_intelligence', 'editor', 'amv_maker', 'calibrate', 'data_films', 'zoom_map', 'karaoke', 'community']);      // zoom_map: BUILDER 081b734b
  assert.deepEqual([...B.KINDS], ['none', 'compilation_run', 'project', 'game_room', 'geo_spot', 'map_view']);      // BUILDER 081b734b
  // the two map subjects keep the server's own shapes: anything else draws no control (GEO 11-30, CC1 step E)
  assert.deepEqual(JSON.parse(JSON.stringify(B.checkSubject({ part: 'zoom_map', subject_kind: 'map_view', subject_id: '39-39113-2024' }))), { part: 'zoom_map', subject_kind: 'map_view', subject_id: '39-39113-2024' });
  for (const bad of ['39-39113', '39-3911-2024', 'oh-39113-2024', '39-39113-2024-x', '39_39113_2024', '']) assert.equal(B.checkSubject({ part: 'zoom_map', subject_kind: 'map_view', subject_id: bad }), null, bad);
  assert.ok(B.checkSubject({ part: 'geo_intelligence', subject_kind: 'geo_spot', subject_id: 'montgomery_oh-chicken-39759-n84192' }));
  for (const bad of ['Montgomery_OH-chicken-39759-n84192', 'montgomery_oh-chicken-39.759-n84.192', 'montgomery_oh-chicken']) assert.equal(B.checkSubject({ part: 'geo_intelligence', subject_kind: 'geo_spot', subject_id: bad }), null, bad);
  for (const bad of ['', 'ok', 'WORKED', 'great', null, undefined, 'worked ']) assert.equal(B.buildArgs({ part: 'games', subject_kind: 'none', subject_id: null }, bad, '').error, B.SENTENCES.choice, String(bad));
  const ok = B.buildArgs({ part: 'compilations', subject_kind: 'compilation_run', subject_id: 'run-1' }, 'broke', '  ');
  assert.deepEqual(JSON.parse(JSON.stringify(ok.args)), { p_part: 'compilations', p_subject_kind: 'compilation_run', p_subject_id: 'run-1', p_choice: 'broke', p_note: null });
});

test('SUBJECT: what is rated must fit its kind (none has no id; a room is 4 to 8 capitals or digits); a bad one draws nothing', () => {
  const B = load(cfg(true));
  const S = B.checkSubject;
  assert.ok(S({ part: 'games', subject_kind: 'none', subject_id: null }));
  assert.equal(S({ part: 'games', subject_kind: 'none', subject_id: 'x' }), null);
  assert.ok(S({ part: 'games', subject_kind: 'game_room', subject_id: 'ABCD' }));
  for (const bad of ['abcd', 'ABC', 'ABCDEFGHI', 'AB CD', null]) assert.equal(S({ part: 'games', subject_kind: 'game_room', subject_id: bad }), null, String(bad));
  assert.equal(S({ part: 'nope', subject_kind: 'none', subject_id: null }), null);
  assert.equal(S({ part: 'games', subject_kind: 'file', subject_id: 'x' }), null);
  assert.equal(S({ part: 'compilations', subject_kind: 'project', subject_id: 'C:' + BS + 'x' }), null);
  assert.equal(S({ part: 'compilations', subject_kind: 'project', subject_id: '' }), null);
});

test('NOTE: at most 300 characters after hidden characters go; only spaces is no note; file names, folders, links and emails are refused with the server sentences', () => {
  const B = load(cfg(true));
  const S = B.SENTENCES;
  assert.deepEqual({ ...B.checkNote(null) }, { note: null });
  assert.deepEqual({ ...B.checkNote('   \n ') }, { note: null });
  assert.deepEqual({ ...B.checkNote('\u200b\u200b') }, { note: null }, 'only hidden characters is no note');
  assert.equal(B.checkNote('x'.repeat(300)).note.length, 300);
  assert.equal(B.checkNote('x'.repeat(301)).error, S.long);
  assert.equal(B.checkNote('x'.repeat(300) + '\u200b\u200b').error, undefined, 'hidden characters do not count');
  for (const t of ['see C:' + BS + 'Users' + BS + 'me', 'it is in /home/me/x', 'at https://example.com/a', 'go to www.example.com', 'clip1.mp4 stopped', 'the file notes.txt', BS + BS + 'srv' + BS + 'share', '../x', 'ftp://h/x', '%2f etc', '\uff0f'])
    assert.equal(B.checkNote(t).error, S.place, t);
  for (const t of ['me@example.com', 'mail me at a.b+c@d.org please', 'x\uff20y.com']) assert.equal(B.checkNote(t).error, S.email, t);
  for (const t of ['The film stopped at 40 percent', 'It said the words were not found, but they are in the clip.', 'broke at the matching step']) assert.equal(B.checkNote(t).error, undefined, t);
  // everything the Compilations request refuses as a place, this refuses too (the server uses the same rule)
  for (const t of ['a/b', 'C:/x', 'C:' + BS + 'x', 'x ~/y', '%HOME%', '$HOME', '(/home/x', 'file:///x']) if (compWin.ryagramCompilations.isPlace(t)) assert.equal(B.checkNote(t).error, S.place, t);
});

test('SENTENCES: the eleven refusal sentences are BUILDER\'s, word for word (proposals/BUILDER-BETA-FEEDBACK-1129.md); a server refusal shows its own sentence, never raw database text', () => {
  const B = load(cfg(true));
  const paper = [
    'That part of Ryagram is not taking feedback.', 'Pick one: it worked, the result is wrong, it broke, or it was too slow.', 'That is not something feedback can be about.',
    'That build is not one of yours.', 'That project is not one of yours.', 'That is not a game room code.', 'The note is at most 300 characters.',
    'Leave out file names, folders and links: say what happened in your own words.', 'Leave out email addresses: we already know which account sent this.',
    'You have sent 30 notes today. Thank you: try again tomorrow.', 'A worker account is not a person.'];
  assert.deepEqual(Object.values(B.SENTENCES), paper);
  for (const s of paper) assert.equal(B.refusalLine({ message: s }), s);
  assert.equal(B.refusalLine({ message: 'ERROR: 42P01 relation public.beta_feedback does not exist' }), B.WORDS.failed);
  assert.equal(B.refusalLine(null), B.WORDS.failed);
});

test('WORDS: the page uses exactly the numbered list in docs/beta-feedback-words-1129.md (every key, every word), and says nothing about credits, law or dates; no em dashes', () => {
  const B = load(cfg(true));
  const doc = read('docs/beta-feedback-words-1129.md');
  const rows = [...doc.matchAll(/^\| (\d+) \| (\w+) \| (.+) \|\r?$/gm)].map(m => ({ n: Number(m[1]), key: m[2], words: m[3] }));
  assert.equal(rows.length, 28);
  assert.deepEqual(rows.map(r => r.n), Array.from({ length: 28 }, (_, i) => i + 1));
  const page = { ...B.WORDS, ...B.SENTENCES };
  assert.deepEqual(rows.map(r => r.key).sort(), Object.keys(page).sort());
  for (const r of rows) assert.equal(page[r.key], r.words, r.key);
  const all = Object.values(page).join(' ');
  assert.ok(!/credit|refund|reward|legal|liab|warrant|terms|privacy|guarantee|promise/i.test(all), 'no credits, no legal wording');
  for (const f of ['docs/beta-feedback-words-1129.md', 'assets/beta-feedback.js', 'assets/beta-feedback.css']) assert.ok(!read(f).includes(EMDASH), `${f}: no em dash`);
});

test('MOUNT: with the switch on it builds the control (Beta tag, What Beta means, four choices, a note, Send); the call carries the subject, the choice and the note; refusals show the server sentence', async () => {
  const calls = [];
  let reply = async a => { calls.push(a); return { saved: true, id: 'i', left_today: 29 }; };
  const B = load({ ryagramSwitches: { featureOn: n => n === 'betaFeedback' } });
  B.init({ h, data: { addBetaFeedback: a => reply(a) } });
  const c = B.mount({ part: 'compilations', subject_kind: 'compilation_run', subject_id: 'run-abc' });
  assert.ok(c);
  const t = textOf(c);
  for (const w of [B.WORDS.tag, B.WORDS.meansTitle, B.WORDS.means, B.WORDS.heading, B.WORDS.worked, B.WORDS.wrong_result, B.WORDS.broke, B.WORDS.too_slow, B.WORDS.noteLabel, B.WORDS.send]) assert.ok(t.includes(w), w);
  const choices = find(c, x => x.attrs && x.attrs['data-choice']);
  assert.deepEqual(choices.map(x => x.attrs['data-choice']), ['worked', 'wrong_result', 'broke', 'too_slow']);
  const send = find(c, x => x.attrs && x.attrs.class === 'bfb-send')[0];
  const note = find(c, x => x.tag === 'textarea')[0];
  const error = find(c, x => x.attrs && x.attrs.class === 'bfb-error')[0];
  const status = find(c, x => x.attrs && x.attrs.class === 'bfb-status')[0];
  await send.click();
  assert.equal(error.text, B.SENTENCES.choice);
  assert.deepEqual(calls, [], 'no choice: no call');
  await choices[2].click();
  note.value = 'see C:' + BS + 'x';
  await send.click();
  assert.equal(error.text, B.SENTENCES.place); assert.deepEqual(calls, []);
  note.value = 'The matching step stopped';
  await send.click();
  assert.deepEqual(JSON.parse(JSON.stringify(calls)), [{ p_part: 'compilations', p_subject_kind: 'compilation_run', p_subject_id: 'run-abc', p_choice: 'broke', p_note: 'The matching step stopped' }]);
  assert.equal(status.text, 'Sent. Thank you. 29 left today.');
  reply = async () => { throw new Error('That build is not one of yours.'); };
  await choices[0].click(); await send.click();
  assert.equal(error.text, B.SENTENCES.build); assert.equal(error.hidden, false);
  reply = async () => { throw new Error('boom 42P01'); };
  await send.click();
  assert.equal(error.text, B.WORDS.failed);
  assert.equal(B.mount({ part: 'compilations', subject_kind: 'project', subject_id: '../x' }), null, 'a subject that does not fit draws nothing');
});

test('COMPILATIONS: each Requests-tab build gets its own control (subject: its own project, part compilations; the run object has no id yet), none on a song row', async () => {
  const src = read('assets/app-compilations.js');
  const seen = [];
  const fake = { mount: o => { seen.push(o); return { tag: 'section', kids: [] }; } };
  const rows = [{ project_id: 'p1', request: {}, run: { state: 'done' } }, { project_id: 'p2', request: {}, run: null }, { project_id: 'p3', request: { song: true }, run: null }];
  const win = {};
  vm.runInNewContext(src, { window: win });
  win.ryagramFlip = { create: ({ sections }) => ({ el: h('div', {}, sections.map(s => s.el)), go() {} }) };
  const data = { myCompilationRequests: async () => rows, myComputers: async () => [] };
  const ui = win.ryagramCompilations.create({ h, data, busy: () => {}, showError: () => {}, errorLine: () => h('p'), date: () => 'today', feedback: fake });
  const savedDoc = globalThis.document;
  await ui.pageView();
  globalThis.document = savedDoc;
  assert.deepEqual(JSON.parse(JSON.stringify(seen)), [{ part: 'compilations', subject_kind: 'project', subject_id: 'p1' }, { part: 'compilations', subject_kind: 'project', subject_id: 'p2' }]);
  const none = win.ryagramCompilations.create({ h, data, busy: () => {}, showError: () => {}, errorLine: () => h('p'), date: () => 'today', feedback: { mount: () => null } });
  await none.pageView();
});

test('VERSIONS: the changed scripts carry the new ?v= and the record keeps the old rows next to the new ones; the new files are loaded before the page that uses them; the CSP stays self only', () => {
  const idx = read('app/index.html');
  assert.match(idx, /\/assets\/app-data\.js\?v=20261204sh1/);
  for (const f of ['app-compilations.js']) assert.match(idx, new RegExp(`/assets/${f}\\?v=20261203rs1`));
  assert.match(idx, /\/assets\/app-library\.js\?v=20261206do3/);      // GEO 11-30 step E on D: app-library.js carries D's editor route and the zoom map's      // moved in Site Beta D: the one live region for the request rows, and the editor's feedback control
  assert.match(idx, /\/assets\/beta-feedback\.js\?v=20261206kc1/);
  assert.match(idx, /\/assets\/beta-feedback\.css\?v=20261129a/);
  assert.ok(idx.indexOf('beta-feedback.js') < idx.indexOf('app-compilations.js'));
  const rec = JSON.parse(read('tests/asset-versions.json'));
  for (const f of ['app-compilations.js', 'app-library.js', 'app-data.js']) { assert.ok(rec[f]['20261129a'], f); assert.ok(Object.keys(rec[f]).length >= 2, `${f} keeps its old rows`); }
  const csp = /Content-Security-Policy" content="([^"]+)"/.exec(idx)[1];
  assert.match(csp, /script-src 'self' https:\/\/cdn\.jsdelivr\.net\/npm\/@supabase\/supabase-js@2\.117\.2\/dist\/umd\/supabase\.js;/);
  assert.match(csp, /style-src 'self' https:\/\/fonts\.googleapis\.com;/);
  assert.ok(!/unsafe-inline|unsafe-eval/.test(csp));
});

test('MOCK: the fake core takes the closed choices, refuses with the fixed sentences, and stops at 30 a day', () => {
  const src = read('tests/fake-supabase.js');
  assert.ok(src.includes('my_beta_feedback_add') && src.includes('my_beta_feedback_list'));
  for (const s of ['That part of Ryagram is not taking feedback.', 'You have sent 30 notes today. Thank you: try again tomorrow.', 'Leave out email addresses: we already know which account sent this.']) assert.ok(src.includes(s), s);
});
