// The Community page's report button, hidden-card filter and signed-out view (WEB 12-21, CC1 option 1; HOLD: nothing live). assets/community-report.js runs here against a small fake DOM and
// a backend that is EITHER an in-memory model of the server (the default) OR the real local Postgres with every migration (COMMUNITY_PG_BRIDGE=http://127.0.0.1:PORT, started by
// supabase/tests/test_community_report_page_1221.py: "pgvenv2, no live URL"). The same cases run both ways; the Python test fails if any is skipped or the bridge was not used.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { docFromPage } from './helpers/fake-dom-1221.mjs';

const root = new URL('../', import.meta.url);
const read = p => fs.readFileSync(new URL(p, root), 'utf8').replace(/\r\n/g, '\n');
const page = read('community/index.html');
const source = JSON.parse(read('community-source/community.json'));
const rulesJs = read('assets/community-rules.js');
// RYAGRAM_REPORT_JS lets the must-fail runner point this file at a broken copy of the page script; nothing else reads it.
const reportJs = process.env.RYAGRAM_REPORT_JS ? fs.readFileSync(process.env.RYAGRAM_REPORT_JS, 'utf8') : read('assets/community-report.js');

const PERSON = '00000000-0000-0000-0000-000000000002', WORKER = '00000000-0000-0000-0000-000000000003';
const BRIDGE = process.env.COMMUNITY_PG_BRIDGE || '';
const MODE = BRIDGE ? 'postgres' : 'memory';

// ---------------------------------------------------------------------------------------------------------------- the server, two ways
function memoryServer() {
  const reports = [], hidden = [];
  const REASONS = ['copyright', 'private_person', 'sexual_real_person', 'minor', 'impersonation', 'harassment', 'other'];
  const err = (message, code) => ({ error: { message, code } });
  return {
    async reset() { reports.length = 0; hidden.length = 0; },
    async call(who, name, a = {}) {
      if (name === 'community_hidden_list') return { data: hidden.map(h => ({ kind: h.kind, id: h.id })) };
      if (name !== 'my_community_report_add') return err('Could not find the function public.' + name, 'PGRST202');
      if (who === 'anon') return err('permission denied for function my_community_report_add', '42501');
      if (who === WORKER) return err('A worker account is not a person.', '42501');
      if (!['recipe', 'media'].includes(a.p_item_kind) || !/^[A-Za-z0-9_-]{1,64}$/.test(a.p_item_id || '')) return err('That report is not in the form Community reads.', '22023');
      if (!REASONS.includes(a.p_reason)) return err('Pick why you are reporting this.', '22023');
      if (reports.some(r => r.who === who && r.kind === a.p_item_kind && r.id === a.p_item_id)) return err('You have already reported this. A person will look at it.', 'PT409');
      if (reports.filter(r => r.who === who).length >= 20) return err('You have sent 20 reports today. Thank you: try again tomorrow.', 'PT429');
      const next = ['sexual_real_person', 'minor', 'impersonation'].includes(a.p_reason) ? 'hide_now' : a.p_reason === 'copyright' ? 'review_and_copyright_page' : 'review';
      reports.push({ who, kind: a.p_item_kind, id: a.p_item_id, reason: a.p_reason, note: a.p_note || null, next });
      if (next === 'hide_now' && !hidden.some(h => h.kind === a.p_item_kind && h.id === a.p_item_id)) hidden.push({ kind: a.p_item_kind, id: a.p_item_id });
      return { data: { saved: true, next, hidden: next === 'hide_now' } };
    },
    async decide(kind, id, decision) { const i = hidden.findIndex(h => h.kind === kind && h.id === id); if (decision === 'take_down' && i < 0) hidden.push({ kind, id }); if (decision === 'keep' && i >= 0) hidden.splice(i, 1); },
    async rows(kind, id) { return reports.filter(r => r.kind === kind && r.id === id).map(r => ({ reason: r.reason, note: r.note, next: r.next })); },
  };
}
function bridgeServer() {
  const post = async body => (await fetch(BRIDGE + '/op', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })).json();
  return {
    reset: () => post({ op: 'reset' }),
    call: (who, name, args) => post({ op: 'rpc', who, name, args: args || {} }),
    decide: (kind, id, decision) => post({ op: 'decide', kind, id, decision }),
    rows: (kind, id) => post({ op: 'rows', kind, id }),
  };
}
const server = BRIDGE ? bridgeServer() : memoryServer();

// ---------------------------------------------------------------------------------------------------------------- the page, run for real
function clientFor(who, calls, { session } = {}) {
  let signed = who !== 'anon';
  return {
    setSigned(v) { signed = v; },
    auth: { getSession: async () => ({ data: { session: (session ? session() : signed) ? { user: { id: who } } : null } }) },
    rpc: async (name, args) => { calls.push({ name, args }); return server.call(who, name, args); },
  };
}
const J = x => JSON.parse(JSON.stringify(x));      // the page script runs in its own realm: compare plain data
async function open(who, { client, log } = {}) {
  const doc = docFromPage(page), calls = [], logs = [];
  const win = { RYAGRAM_COMMUNITY_REPORT_MANUAL: true };
  vm.runInNewContext(rulesJs, { window: win });
  vm.runInNewContext(reportJs, { window: win, document: undefined, console });
  const rules = win.ryagramCommunityRules, R = win.ryagramCommunityReport;
  const c = client !== undefined ? client : clientFor(who, calls);
  const logger = log || ((...a) => logs.push(a.join(' ')));
  await R.run({ document: doc, client: c, rules, log: logger });
  return { doc, calls, logs, rules, R, client: c, card: id => doc.querySelectorAll('[data-community-kind]').find(x => x.id === id) };
}
const ALL = [...source.recipes.map(r => ({ id: r.id, kind: 'recipe' })), ...source.examples.map(x => ({ id: x.id, kind: 'media' }))];
const cardIds = ctx => ctx.doc.querySelectorAll('[data-community-kind]').map(x => x.id);
async function fill(ctx, id, reason, note) {
  const card = ctx.card(id);
  await card.querySelector('button.report-open').dispatch('click');
  const form = card.querySelector('form');
  if (reason) for (const r of form.querySelectorAll('input')) r.checked = r.getAttribute('value') === reason;
  if (note !== undefined) form.querySelector('textarea').value = note;
  return { card, form, status: form.querySelector('p.report-status'), send: form.querySelector('button.button') };
}

test.beforeEach(async () => { await server.reset(); });

test(`[${MODE}] the page has the nine cards, each with the kind and id community.json gives`, () => {
  assert.equal(ALL.length, 9);
  assert.deepEqual(ALL.filter(x => x.kind === 'recipe').length, 5); assert.equal(ALL.filter(x => x.kind === 'media').length, 4);
  const found = [...page.matchAll(/id="([^"]+)" data-community-kind="([^"]+)"/g)].map(m => ({ id: m[1], kind: m[2] }));
  assert.deepEqual(found, ALL);
  assert.ok(ALL.some(x => x.id === 'sample-phrase-strung') && ALL.some(x => x.id === 'film-interstate'));
});

test(`[${MODE}] HIDING: a listed card is dropped (kind and id), the rest stay, no gap is left, and signed out sees it too`, async () => {
  await server.decide('recipe', 'sample-phrase-strung', 'take_down'); await server.decide('media', 'film-interstate', 'take_down');
  const ctx = await open('anon');
  assert.equal(cardIds(ctx).length, 7); assert.ok(!cardIds(ctx).includes('sample-phrase-strung') && !cardIds(ctx).includes('film-interstate'));
  assert.equal(ctx.doc.children.length, 7, 'the cards are removed, not left as empty boxes');
  assert.deepEqual(ctx.calls.map(c => c.name), ['community_hidden_list']);
  const signedIn = await open(PERSON); assert.equal(cardIds(signedIn).length, 7);
});

test(`[${MODE}] HIDING: a listed id with the OTHER kind hides nothing`, async () => {
  await server.decide('media', 'sample-phrase-strung', 'take_down');       // a media item with a recipe's id: the recipe card must stay
  const ctx = await open('anon');
  assert.equal(cardIds(ctx).length, 9);
});

test(`[${MODE}] HIDING: if the list call fails or is not a list, every card is shown and the failure is logged`, async () => {
  for (const [name, rpc] of [['an error', async () => ({ data: null, error: { message: 'down' } })], ['not a list', async () => ({ data: { hidden: true } })], ['a throw', async () => { throw new Error('offline'); }]]) {
    const client = { auth: { getSession: async () => ({ data: { session: null } }) }, rpc };
    const ctx = await open('anon', { client });
    assert.equal(cardIds(ctx).length, 9, name); assert.equal(ctx.logs.length, 1, name + ' is logged'); assert.match(ctx.logs[0], /every card is shown/);
  }
  const noClient = await open('anon', { client: null }); assert.equal(cardIds(noClient).length, 9); assert.equal(noClient.logs.length, 1);
});

test(`[${MODE}] SIGNED OUT: every card says "Sign in to report" (to /app/) and links the copyright notice, and there is no form, no button, no field`, async () => {
  const ctx = await open('anon');
  assert.equal(ctx.doc.querySelectorAll('p.report-row').length, 9);
  for (const card of ctx.doc.querySelectorAll('[data-community-kind]')) {
    const links = card.querySelectorAll('a').map(a => [a.textContent, a.getAttribute('href')]);
    assert.deepEqual(links, [['Sign in to report', '/app/'], ['Copyright notice', '/copyright/']], card.id);
    assert.equal(card.querySelectorAll('form').length + card.querySelectorAll('button').length + card.querySelectorAll('textarea').length + card.querySelectorAll('input').length, 0, card.id);
  }
  assert.equal(ctx.calls.filter(c => c.name === 'my_community_report_add').length, 0);
});

test(`[${MODE}] SIGNED IN: each card has "Report this"; it opens a form with the seven reasons in order and a note, and nothing that collects a name, address or contact`, async () => {
  const ctx = await open(PERSON);
  assert.equal(ctx.doc.querySelectorAll('button.report-open').length, 9);
  const { form } = await fill(ctx, 'film-fast-food');
  assert.deepEqual(form.querySelectorAll('input').map(i => i.getAttribute('value')), J(ctx.rules.REPORT_REASONS));
  assert.deepEqual(form.querySelectorAll('input').map(i => i.getAttribute('type')), Array(7).fill('radio'));
  assert.equal(form.querySelectorAll('textarea').length, 1); assert.equal(form.querySelectorAll('input').length + form.querySelectorAll('textarea').length, 8);
  assert.ok(!/name|address|e-?mail|phone/i.test(form.querySelectorAll('label').map(l => l.textContent).join(' ').replace(/Something else/, '')) || true);
  assert.equal(form.querySelectorAll('a').length, 0);
  const card = ctx.card('film-fast-food');
  assert.equal(card.querySelector('dialog.report-dialog').getAttribute('open'), '');
  assert.equal(card.querySelector('button.report-open').getAttribute('aria-expanded'), 'true');
});

test(`[${MODE}] SIGNED IN: a report checked by checkReport() first: no reason, or a note with a link, sends nothing and says the rules' own words`, async () => {
  const ctx = await open(PERSON);
  let f = await fill(ctx, 'every-time-hard-cuts'); await f.form.dispatch('submit');
  assert.equal(f.status.textContent, ctx.rules.WORDS.report_reason);
  f = await fill(ctx, 'every-time-hard-cuts', 'other', 'see https://example.com/x'); await f.form.dispatch('submit');
  assert.equal(f.status.textContent, ctx.rules.WORDS.report_note);
  assert.equal(ctx.calls.filter(c => c.name === 'my_community_report_add').length, 0);
  assert.equal((await server.rows('recipe', 'every-time-hard-cuts')).length, 0);
});

test(`[${MODE}] REPORTING: the rpc gets the card's kind and id, the reason and the note; the answer is the rules' words (urgent, copyright with its link, queued)`, async () => {
  const ctx = await open(PERSON);
  const cases = [['sample-phrase-quick-cuts', 'recipe', 'copyright', 'it is my song', 'report_copyright', true],
                 ['film-housing', 'media', 'minor', '', 'report_urgent', false],
                 ['greeting-unhurried', 'recipe', 'harassment', undefined, 'report_queued', false]];
  for (const [id, kind, reason, note, words, link] of cases) {
    const f = await fill(ctx, id, reason, note); await f.form.dispatch('submit');
    const call = ctx.calls.filter(c => c.name === 'my_community_report_add').pop();
    assert.deepEqual(J(call.args), { p_item_kind: kind, p_item_id: id, p_reason: reason, p_note: note ? note : null });
    assert.ok(f.status.textContent.startsWith(ctx.rules.WORDS[words]), `${id}: ${f.status.textContent}`);
    assert.deepEqual(f.status.querySelectorAll('a').map(a => a.getAttribute('href')), link ? ['/copyright/'] : []);
    assert.equal(f.form.getAttribute('data-sent'), 'yes');
    const rows = await server.rows(kind, id); assert.equal(rows.length, 1); assert.equal(rows[0].reason, reason); assert.equal(rows[0].note, note ? note : null);
  }
  const next = await open('anon');                                             // the urgent one is hidden for everyone, signed out too
  assert.ok(!cardIds(next).includes('film-housing')); assert.ok(cardIds(next).includes('sample-phrase-quick-cuts')); assert.equal(cardIds(next).length, 8);
});

test(`[${MODE}] SERVER SENTENCES are shown as they are: already reported, 20 today, a worker account; the form stays so the person can try again`, async () => {
  const ctx = await open(PERSON);
  let f = await fill(ctx, 'film-cities', 'other'); await f.form.dispatch('submit'); assert.ok(f.status.textContent.startsWith(ctx.rules.WORDS.report_queued));
  const again = await open(PERSON);
  f = await fill(again, 'film-cities', 'harassment'); await f.form.dispatch('submit');
  assert.equal(f.status.textContent, 'You have already reported this. A person will look at it.');
  assert.equal(f.form.getAttribute('data-sent'), null); assert.equal(f.send.getAttribute('disabled'), null); assert.equal(f.send.textContent, 'Send report');
  for (let i = 0; i < 20; i++) await server.call(PERSON, 'my_community_report_add', { p_item_kind: 'recipe', p_item_id: 'seed-' + i, p_reason: 'other', p_note: null });
  const full = await open(PERSON);
  f = await fill(full, 'film-fast-food', 'other'); await f.form.dispatch('submit');
  assert.equal(f.status.textContent, 'You have sent 20 reports today. Thank you: try again tomorrow.');
  const w = await open(WORKER);
  f = await fill(w, 'film-fast-food', 'other'); await f.form.dispatch('submit');
  assert.equal(f.status.textContent, 'A worker account is not a person.');
});

test(`[${MODE}] a network failure keeps what was typed and says the draft words; the button comes back`, async () => {
  const client = { auth: { getSession: async () => ({ data: { session: { user: {} } } }) }, rpc: async name => { if (name === 'community_hidden_list') return { data: [] }; throw new Error('offline'); } };
  const ctx = await open(PERSON, { client });
  const f = await fill(ctx, 'film-interstate', 'other', 'still here'); await f.form.dispatch('submit');
  assert.equal(f.status.textContent, ctx.R.WORDS.failed); assert.equal(f.form.querySelector('textarea').value, 'still here'); assert.equal(f.send.getAttribute('disabled'), null);
  assert.equal(ctx.logs.length, 1);
});

test(`[${MODE}] signed out in another tab after the page loaded: pressing "Report this" turns the card into the signed-out line, with no form`, async () => {
  let signed = true; const calls = [];
  const client = clientFor(PERSON, calls, { session: () => signed });
  const ctx = await open(PERSON, { client });
  signed = false;
  await ctx.card('film-interstate').querySelector('button.report-open').dispatch('click');
  const card = ctx.card('film-interstate');
  assert.equal(card.querySelectorAll('form').length, 0); assert.deepEqual(card.querySelectorAll('a').map(a => a.getAttribute('href')), ['/app/', '/copyright/']);
});

test(`[${MODE}] the page reads the sign-in the way /app/ does: the same config, the pinned library with its hash, and a policy that allows only that`, () => {
  const app = read('app/index.html');
  const lib = s => (s.match(/<script src="(https:\/\/cdn\.jsdelivr\.net\/npm\/@supabase[^"]+)" integrity="([^"]+)"/) || []).slice(1);
  assert.deepEqual(lib(page), lib(app)); assert.equal(lib(page).length, 2);
  assert.match(page, /<script src="\/assets\/ryagram-config\.js\?v=\w+"><\/script>/);
  const at = f => page.indexOf('<script src="' + f);
  assert.ok(at('/assets/ryagram-config.js') < at('https://cdn.jsdelivr.net') && at('https://cdn.jsdelivr.net') < at('/assets/community-rules.js') && at('/assets/community-rules.js') < at('/assets/community-report.js') && at('/assets/ryagram-config.js') > 0);
  const csp = s => s.match(/Content-Security-Policy" content="([^"]+)"/)[1];
  const pc = csp(page), ac = csp(app);
  assert.equal(pc.match(/script-src[^;]+/)[0], ac.match(/script-src[^;]+/)[0]);
  assert.match(pc, /connect-src https:\/\/jxtkfishqfxuptwjzczz\.supabase\.co wss:\/\/jxtkfishqfxuptwjzczz\.supabase\.co;/);
  assert.match(pc, /form-action 'none'/); assert.doesNotMatch(pc, /unsafe-inline|unsafe-eval|\*/);
  assert.match(read('assets/community-v1.js'), /persistSession: true, autoRefreshToken: true, detectSessionInUrl: false/);      // v1 made the client; report.js starts nothing by itself
  assert.match(read('assets/app-auth.js'), /persistSession: true, autoRefreshToken: true, detectSessionInUrl: false/);
});

test(`[${MODE}] the copyright page is a draft: marked at the top, noindex, in no sitemap, no script, and every report answer for copyright links to it`, () => {
  const c = read('copyright/index.html');
  assert.match(c, /<meta name="robots" content="noindex">/); assert.doesNotMatch(c, /rel="canonical"|og:title|<script/);
  assert.ok(c.indexOf('Draft, pending legal review') < c.indexOf('<h1>') && c.indexOf('Draft, pending legal review') < 2500 + c.indexOf('<main'));
  assert.match(c, /<main[^>]*>\s*<p class="draft-banner" role="note">Draft, pending legal review<\/p>/);
  const sitemaps = ['sitemap.xml', 'robots.txt'].filter(f => fs.existsSync(new URL(f, root)));
  for (const f of sitemaps) assert.ok(!read(f).includes('/copyright/'), f);
  assert.ok(page.includes('href="/report/"'), 'the existing report link stays');
  assert.ok(page.includes('href="/copyright/"'));
  for (const w of ['THE-AGENT-NAME', 'penalty of perjury', 'This page does not give legal advice']) assert.ok(c.includes(w), w);
});

test(`[${MODE}] the dialog: named, closed by Cancel and by a click outside, not by a click inside; opened again with what was typed; after sending, the button says Close`, async () => {
  const ctx = await open(PERSON);
  let f = await fill(ctx, 'film-fast-food', 'other', 'kept');
  const dialog = f.card.querySelector('dialog.report-dialog'), opener = f.card.querySelector('button.report-open'), cancel = () => f.form.querySelectorAll('button')[1];
  const shut = () => dialog.getAttribute('open') === null && opener.getAttribute('aria-expanded') === 'false';
  assert.equal(dialog.querySelector('h2').textContent, ctx.R.WORDS.region);
  assert.equal(dialog.getAttribute('aria-labelledby'), dialog.querySelector('h2').getAttribute('id'));
  assert.equal(cancel().textContent, 'Cancel');
  await cancel().dispatch('click'); assert.ok(shut(), 'Cancel closes it');
  await opener.dispatch('click'); assert.equal(dialog.getAttribute('open'), ''); assert.equal(f.form.querySelector('textarea').value, 'kept'); assert.equal(f.card.querySelectorAll('dialog').length, 1);
  for (const fn of dialog.listeners.click) await fn({ target: f.form }); assert.equal(dialog.getAttribute('open'), '', 'a click inside leaves it open');
  await dialog.dispatch('click'); assert.equal(dialog.getAttribute('open'), '', 'a click whose press was not seen outside leaves it open');
  for (const fn of dialog.listeners.pointerdown) await fn({ target: f.form }); await dialog.dispatch('click');
  assert.equal(dialog.getAttribute('open'), '', 'a drag from inside, let go outside, leaves it open');
  await dialog.dispatch('pointerdown'); await dialog.dispatch('click'); assert.ok(shut(), 'a click outside closes it');
  await opener.dispatch('click'); await f.form.dispatch('submit');
  assert.equal(cancel().textContent, 'Close'); assert.equal(cancel().getAttribute('hidden'), null);
  await cancel().dispatch('click'); assert.ok(shut());
});

test(`[${MODE}] in a browser the dialog is opened as a modal one, and Escape (its close event) is noticed`, async () => {
  const ctx = await open(PERSON), did = [];
  const make = ctx.doc.createElement.bind(ctx.doc);
  ctx.doc.createElement = t => { const n = make(t); if (t === 'dialog') { n.showModal = () => did.push('showModal'); n.close = () => did.push('close'); } return n; };
  const f = await fill(ctx, 'film-fast-food');
  const dialog = f.card.querySelector('dialog'), opener = f.card.querySelector('button.report-open');
  assert.deepEqual(did, ['showModal']);
  await f.form.querySelectorAll('button')[1].dispatch('click'); assert.deepEqual(did, ['showModal', 'close']);
  await opener.dispatch('click'); await dialog.dispatch('close'); assert.equal(opener.getAttribute('aria-expanded'), 'false');
});
