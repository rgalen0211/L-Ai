// Community version 1, the page half (WEB 12-21; HOLD: nothing live). assets/community-v1.js runs here, on the pages the build wrote, against a small fake DOM and a backend that is EITHER an
// in-memory model of the server (the default) OR the real local Postgres with every migration (COMMUNITY_PG_BRIDGE, started by supabase/tests/test_community_v1_page_1221.py: pgvenv2, no live
// URL). The same cases run both ways; the Python test fails if any case is skipped or the bridge was not used. Cases that hand the page a made-up server answer (a hostile title, a waiting
// post, a film card) run in both too, because they never ask the server.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { docFromHtml } from './helpers/fake-dom-1221.mjs';
import { memoryServer, PERSON, PERSON2, WORKER } from './helpers/community-memory-server-1221.mjs';

const root = new URL('../', import.meta.url);
const read = p => fs.readFileSync(new URL(p, root), 'utf8').replace(/\r\n/g, '\n');
const pages = { feed: read('community/index.html'), profile: read('community/profile/index.html'), post: read('community/post/index.html') };
const rulesJs = read('assets/community-rules.js'), reportJs = read('assets/community-report.js');
// RYAGRAM_V1_JS lets the must-fail runner point this file at a broken copy of the page script; nothing else reads it.
const v1Js = process.env.RYAGRAM_V1_JS ? fs.readFileSync(process.env.RYAGRAM_V1_JS, 'utf8') : read('assets/community-v1.js');
const source = JSON.parse(read('community-source/community.json'));
const LISTS = { '/community-rules/preview-sources.json': JSON.parse(read('community-rules/preview-sources.json')), '/community-rules/blocked-names.json': JSON.parse(read('community-rules/blocked-names.json')) };
const RECIPE_FILE = read('community/files/every-time-hard-cuts.json');
const BRIDGE = process.env.COMMUNITY_PG_BRIDGE || '';
const MODE = BRIDGE ? 'postgres' : 'memory';
const J = x => JSON.parse(JSON.stringify(x));

function bridgeServer() {
  const post = async body => (await fetch(BRIDGE + '/op', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })).json();
  return { reset: () => post({ op: 'reset' }), call: (who, name, args) => post({ op: 'rpc', who, name, args: args || {} }), decide: (kind, id, decision) => post({ op: 'decide', kind, id, decision }),
    rows: (kind, id) => post({ op: 'rows', kind, id }), seed: items => post({ op: 'seed', items }), posting: v => post({ op: 'posting', open: v }), adminSet: (id, status) => post({ op: 'adminset', id, status }),
    spread: () => post({ op: 'spread' }) };
}
const server = BRIDGE ? bridgeServer() : Object.assign(memoryServer(), { spread: async () => {} });

// ---------------------------------------------------------------------------------------------------------------- the page, run for real
function clientFor(who, calls, { session, feed, rpc } = {}) {
  return {
    auth: { getSession: async () => ({ data: { session: (session ? session() : who !== 'anon') ? { user: { id: who } } : null } }) },
    rpc: async (name, args) => {
      calls.push({ name, args });
      if (rpc) { const r = await rpc(name, args); if (r !== undefined) return r; }
      if (feed && name === 'community_feed') return { data: feed };
      return server.call(who, name, args);
    },
  };
}
async function open(kind, who, o = {}) {
  const doc = docFromHtml(pages[kind]), calls = [], logs = [], saved = [];
  const win = { RYAGRAM_COMMUNITY_V1_MANUAL: true };
  vm.runInNewContext(rulesJs, { window: win, TextEncoder });
  vm.runInNewContext(reportJs, { window: win });
  vm.runInNewContext(v1Js, { window: win, URLSearchParams, encodeURIComponent });
  const client = o.client !== undefined ? o.client : clientFor(who, calls, o);
  const pageWin = { document: { title: '' } };
  const run = () => win.ryagramCommunityV1.start({ window: win, document: doc, client, search: o.search || '', hash: o.hash || '', win: pageWin, log: (...a) => logs.push(a.join(' ')), save: (n, t) => saved.push([n, t]),
    fetchJson: async u => { if (o.listsFail) throw new Error('offline'); return J(LISTS[u]); } });
  await run();
  return { doc, calls, logs, saved, win, rules: win.ryagramCommunityRules, V: win.ryagramCommunityV1, pageWin, rerun: run, q: s => doc.querySelector(s), qa: s => doc.querySelectorAll(s) };
}
const cardIds = c => c.qa('[data-community-kind]').map(x => x.id);
const shown = n => n && !n.hasAttribute('hidden');
const names = c => c.calls.map(x => x.name);
const byKind = c => c.qa('[data-community-kind]').map(x => x.getAttribute('data-community-post'));

const recipes = source.recipes.map(x => ({ kind: 'recipe', key: x.id, listing: { schema: 'ryagram.community-listing/0', ...structuredClone(x.listing), recipe: JSON.parse(read(`community/files/${x.id}.json`)) } }));
const videos = (n, from = 1) => Array.from({ length: n }, (_, i) => ({ kind: 'video', key: 'vid' + String(from + i).padStart(8, '0'), title: 'Short number ' + (from + i), summary: 'A short film.', credit: 'Made by Ryagram.' }));
const post = (over = {}) => ({ id: 'pAAAAAAAAAAAAAAAAAAAAAA', kind: 'recipe', item_kind: 'recipe', title: 'A recipe', summary: 'About it.', licence: 'CC0-1.0', youtube_id: null, credit: null, at: '2026-12-21T12:00:00+00:00',
  film_slug: null, handle: 'maker-one', display_name: 'Maker', official: false, ...over });
const fill = (c, sel, v) => { c.q(sel).value = v; };

test.beforeEach(async () => { await server.reset(); });

// ---------------------------------------------------------------------------------------------------------------- the pages the build wrote
test(`[${MODE}] the three pages: their hooks, a policy with no inline script, the one video host, the same sign-in as /app/, and no profile or post page in a search`, () => {
  const app = read('app/index.html');
  const csp = s => s.match(/Content-Security-Policy" content="([^"]+)"/)[1];
  for (const [k, h] of Object.entries(pages)) {
    const c = csp(h);
    assert.match(h, new RegExp(`<body class="ryagram-look" data-community-page="${k}">`));
    assert.match(c, /script-src 'self' https:\/\/cdn\.jsdelivr\.net\/npm\/@supabase\/supabase-js@2\.117\.2\/dist\/umd\/supabase\.js;/); assert.doesNotMatch(c, /unsafe-inline|unsafe-eval|\*/);
    assert.match(c, /frame-src https:\/\/www\.youtube-nocookie\.com;/);
    assert.equal(c.match(/script-src[^;]+/)[0], csp(app).match(/script-src[^;]+/)[0]);
    assert.deepEqual([...h.matchAll(/<script\b([^>]*)>/g)].map(m => (m[1].match(/\ssrc="([^"]+)"/) || [])[1].replace(/\?v=.*/, '')),
      ['/assets/ryagram-config.js', 'https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.117.2/dist/umd/supabase.js', '/assets/community-rules.js', '/assets/community-report.js', '/assets/community-v1.js']);
    assert.ok(!/<script(?![^>]*\ssrc=)/.test(h), 'no inline script'); assert.ok(!/\son[a-z]+="|style="/.test(h), 'no inline handler or style');
    assert.ok(h.includes(app.match(/integrity="(sha384-[^"]+)"/)[1]));
  }
  assert.match(v1Js, /persistSession: true, autoRefreshToken: true, detectSessionInUrl: false/);      // the one sign-in /app/ keeps
  assert.match(csp(pages.post), /connect-src 'self' https:\/\/jxtkfishqfxuptwjzczz\.supabase\.co wss:/);
  assert.doesNotMatch(csp(pages.feed), /connect-src 'self'/);
  for (const k of ['profile', 'post']) assert.match(pages[k], /<meta name="robots" content="noindex">/);
  assert.doesNotMatch(read('community/index.html'), /noindex/);
  const copy = read('copyright/index.html'); assert.match(copy, /noindex/); assert.match(copy, /THE-AGENT-NAME/);       // agent details stay placeholders until Ryan types them
  assert.doesNotMatch(v1Js.split('\n').map(l => l.replace(/\s\/\/.*$/, '')).join('\n'), /innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|new Function|setAttribute\('on/);
});

// ---------------------------------------------------------------------------------------------------------------- the feed
test(`[${MODE}] FEED: Ryagram's seeded recipes and videos are cards with "by ryagram" and the Ryagram mark; the Beta 1 cards are gone; every card has the Report button`, async () => {
  await server.seed([...recipes, ...videos(2)]);
  const c = await open('feed', PERSON);
  assert.equal(c.qa('[data-community-static]').length, 0, 'the Beta 1 cards are replaced');
  assert.equal(cardIds(c).length, 7); assert.deepEqual(byKind(c).sort(), ['recipe', 'recipe', 'recipe', 'recipe', 'recipe', 'video', 'video']);
  assert.ok(shown(c.q('[data-community-feed-h]')));
  for (const card of c.qa('[data-community-kind]')) {
    assert.match(card.id, /^p[A-Za-z0-9_-]{22}$/);
    const by = card.querySelector('p.community-by');
    assert.equal(by.textContent, 'by ryagram Ryagram'); assert.equal(by.querySelector('a').getAttribute('href'), '/community/profile/?h=ryagram');
    assert.equal(card.querySelectorAll('button.report-open').length, 1);
  }
  assert.equal(c.qa('[data-community-kind=media]').length, 2, 'videos are reported as media');
  assert.equal(c.logs.length, 0);
});

test(`[${MODE}] FEED: Load more adds the next page and goes away at the end`, async () => {
  await server.seed([...recipes, ...videos(36)]); await server.spread();
  const c = await open('feed', 'anon');
  assert.equal(cardIds(c).length, 30); assert.ok(shown(c.q('[data-community-more]')));
  await c.q('[data-community-more]').dispatch('click');
  assert.equal(cardIds(c).length, 41); assert.equal(new Set(cardIds(c)).size, 41); assert.ok(!shown(c.q('[data-community-more]')));
  const feedCalls = c.calls.filter(x => x.name === 'community_feed');
  assert.deepEqual(J(feedCalls[0].args), { p_kind: null, p_before: null, p_limit: 30 }); assert.equal(typeof feedCalls[1].args.p_before, 'string');
});

test(`[${MODE}] FEED: if the feed cannot load, Ryagram's own Beta 1 cards stay with a one-line note and the Report buttons; the hidden filter still works; the page is never empty`, async () => {
  await server.decide('recipe', 'sample-phrase-strung', 'take_down');
  for (const [name, rpc] of [['an error', async n => (n === 'community_feed' ? { data: null, error: { message: 'down' } } : undefined)], ['not a list', async n => (n === 'community_feed' ? { data: { x: 1 } } : undefined)],
    ['a throw', async n => { if (n === 'community_feed') throw new Error('offline'); }]]) {
    const c = await open('feed', PERSON, { rpc });
    assert.equal(c.qa('[data-community-static]').length, 1, name); assert.equal(cardIds(c).length, 8, name + ': the hidden one is still dropped');
    assert.equal(c.q('[data-community-note]').textContent, "The latest posts could not be loaded, so this shows Ryagram's own posts.", name);
    assert.ok(shown(c.q('[data-community-note]'))); assert.equal(c.qa('button.report-open').length, 8, name); assert.ok(c.logs.some(l => /feed could not be loaded/.test(l)), name);
  }
  const none = await open('feed', 'anon', { client: null });
  assert.equal(cardIds(none).length, 9); assert.ok(shown(none.q('[data-community-note]')));
});

test(`[${MODE}] FEED: nothing posted yet shows today's Beta 1 cards, with no failure note`, async () => {
  const c = await open('feed', 'anon');
  assert.equal(cardIds(c).length, 9); assert.ok(!shown(c.q('[data-community-note]'))); assert.equal(c.logs.length, 0);
  assert.equal(c.qa('p.report-row[data-report=signed-out]').length, 9);
});

test(`[${MODE}] FEED: a card the server hands over as waiting or hidden is never shown, and a card that is not a post is skipped`, async () => {
  const feed = [post({ id: 'pBBBBBBBBBBBBBBBBBBBBBB', title: 'Public one' }), post({ id: 'pCCCCCCCCCCCCCCCCCCCCCC', title: 'Waiting one', status: 'waiting_review' }),
    post({ id: 'pDDDDDDDDDDDDDDDDDDDDDD', title: 'Hidden one', status: 'hidden_by_admin' }), post({ id: 'pEEEEEEEEEEEEEEEEEEEEEE', title: 'Withdrawn', status: 'withdrawn' }), { id: 'x', kind: 'recipe' }, null, post({ kind: 'song' })];
  const c = await open('feed', 'anon', { feed });
  assert.deepEqual(c.qa('h3').map(h => h.textContent), ['Public one']);
});

test(`[${MODE}] FEED: user text is text. A hostile title, summary, credit, name and handle make no element and no link`, async () => {
  const evil = '<img src=x onerror=alert(1)>';
  const feed = [post({ title: evil, summary: '<b>bold</b> & "quotes"', handle: 'maker"><script>alert(1)</script>', display_name: evil, kind: 'video', item_kind: 'media', youtube_id: 'dQw4w9WgXcQ', credit: '<i>credit</i>' })];
  const c = await open('feed', 'anon', { feed });
  const card = c.q('section');
  assert.equal(card.querySelector('h3').textContent, evil);
  assert.equal(card.querySelectorAll('img').length + card.querySelectorAll('script').length + card.querySelectorAll('i').length, 0);
  assert.deepEqual(card.querySelectorAll('b').map(x => x.textContent), ['0'], 'the one <b> is the card\'s own vote count');
  assert.equal(card.querySelectorAll('p').map(p => p.textContent).includes('<b>bold</b> & "quotes"'), true);
  assert.ok(card.querySelectorAll('p').map(p => p.textContent).includes('Credit: <i>credit</i>'));
  assert.equal(card.querySelector('p.community-by').querySelectorAll('a').length, 0, 'a handle that is not a handle is not made a link');
  const walk = n => [n, ...n.children.flatMap(walk)];
  assert.ok(walk(c.doc).every(n => n.html === undefined), 'no element had HTML written into it');
});

test(`[${MODE}] CARDS: a film links to its public film page; a video is a button until clicked, then only the no-cookie player; a recipe downloads the recipe file`, async () => {
  const feed = [post({ id: 'pFFFFFFFFFFFFFFFFFFFFFF', kind: 'film', item_kind: 'media', title: 'A film', film_slug: 'rise-of-the-interstate', licence: null }),
    post({ id: 'pGGGGGGGGGGGGGGGGGGGGGG', kind: 'video', item_kind: 'media', title: 'A short', youtube_id: 'dQw4w9WgXcQ', credit: 'Made by Ryagram.', licence: null }),
    post({ id: 'pHHHHHHHHHHHHHHHHHHHHHH', kind: 'recipe', title: 'Cut the words' })];
  const c = await open('feed', PERSON, { feed, rpc: async (n, a) => (n === 'community_recipe' ? { data: JSON.parse(RECIPE_FILE) } : undefined) });
  const [film, video, recipe] = c.qa('[data-community-kind]');
  assert.equal(film.querySelector('a.recipe-tap').getAttribute('href'), '/film/?s=rise-of-the-interstate'); assert.equal(film.querySelector('a.recipe-tap').textContent, 'Watch the film');
  assert.equal(video.querySelectorAll('iframe').length, 0, 'nothing from YouTube before a click'); assert.ok(video.querySelectorAll('p').map(p => p.textContent).includes('Credit: Made by Ryagram.'));
  assert.equal(video.querySelector('div.community-video-holder').querySelectorAll('button').length, 0, 'the button is under the picture, never on it');
  await video.querySelector('button.community-play').dispatch('click');
  assert.equal(video.querySelectorAll('button.community-play').length, 0);
  const fr = video.querySelectorAll('iframe'); assert.equal(fr.length, 1); assert.equal(fr[0].getAttribute('src'), 'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?autoplay=1&rel=0');
  await recipe.querySelector('button.recipe-use').dispatch('click');
  assert.deepEqual(c.calls.filter(x => x.name === 'community_recipe').map(x => J(x.args)), [{ p_id: 'pHHHHHHHHHHHHHHHHHHHHHH' }]);
  assert.equal(c.saved.length, 1); assert.match(c.saved[0][0], /^cut-the-words-HHHHHH\.json$/); assert.deepEqual(JSON.parse(c.saved[0][1]), JSON.parse(RECIPE_FILE));
  const bad = await open('feed', PERSON, { feed: [feed[2]], rpc: async n => (n === 'community_recipe' ? { data: null } : undefined) });
  await bad.q('button.recipe-use').dispatch('click');
  assert.equal(bad.saved.length, 0); assert.equal(bad.q('section p[role=status]').textContent, 'This recipe could not be downloaded. Try again later.');
});

test(`[${MODE}] REPORTS from the feed: a recipe is reported as 'recipe', a film and a video as 'media', each with the post's id`, async () => {
  const feed = [post({ id: 'pFFFFFFFFFFFFFFFFFFFFFF', kind: 'film', item_kind: 'recipe', title: 'A film', film_slug: 'x1' }), post({ id: 'pGGGGGGGGGGGGGGGGGGGGGG', kind: 'video', item_kind: 'recipe', title: 'A short', youtube_id: 'dQw4w9WgXcQ' }),
    post({ id: 'pHHHHHHHHHHHHHHHHHHHHHH', kind: 'recipe', item_kind: 'media', title: 'A recipe' })];
  const c = await open('feed', PERSON, { feed });
  assert.deepEqual(c.qa('[data-community-kind]').map(x => x.getAttribute('data-community-kind')), ['media', 'media', 'recipe']);
  for (const [id, kind] of [['pFFFFFFFFFFFFFFFFFFFFFF', 'media'], ['pGGGGGGGGGGGGGGGGGGGGGG', 'media'], ['pHHHHHHHHHHHHHHHHHHHHHH', 'recipe']]) {
    const card = c.qa('[data-community-kind]').find(x => x.id === id);
    await card.querySelector('button.report-open').dispatch('click');
    const form = card.querySelector('form'); form.querySelectorAll('input').find(i => i.getAttribute('value') === 'other').checked = true;
    await form.dispatch('submit');
    assert.deepEqual(J(c.calls.filter(x => x.name === 'my_community_report_add').pop().args), { p_item_kind: kind, p_item_id: id, p_reason: 'other', p_note: null });
  }
});

test(`[${MODE}] REPORTS: a seeded video is reported as media with its own id and the server keeps the row; signed out sees the sign-in line`, async () => {
  await server.seed(videos(1));
  const c = await open('feed', PERSON);
  const card = c.q('[data-community-kind]'); await card.querySelector('button.report-open').dispatch('click');
  const form = card.querySelector('form'); form.querySelectorAll('input').find(i => i.getAttribute('value') === 'harassment').checked = true; await form.dispatch('submit');
  assert.ok(form.querySelector('p.report-status').textContent.startsWith(c.rules.WORDS.report_queued));
  const rows = await server.rows('media', card.id); assert.equal(rows.length, 1); assert.equal(rows[0].reason, 'harassment');
  const out = await open('feed', 'anon'); assert.equal(out.qa('p.report-row[data-report=signed-out]').length, 1); assert.equal(out.qa('button.report-open').length, 0);
});

// ---------------------------------------------------------------------------------------------------------------- a profile
test(`[${MODE}] PROFILE: name, handle, bio, the Ryagram mark and the person's posts; an unknown or malformed handle gets the plain message`, async () => {
  await server.seed([...recipes.slice(0, 2), ...videos(1)]);
  const c = await open('profile', 'anon', { search: '?h=ryagram' });
  assert.equal(c.q('[data-profile-name]').textContent, 'Ryagram'); assert.equal(c.q('[data-profile-handle]').textContent, 'Handle: ryagram');
  assert.equal(c.q('[data-profile-bio]').textContent, 'Films and recipes made by Ryagram.'); assert.equal(c.q('[data-profile-mark]').textContent, 'Ryagram'); assert.ok(shown(c.q('[data-profile-mark]')));
  assert.equal(c.qa('[data-community-kind]').length, 3); assert.equal(c.pageWin.document.title, 'Ryagram | Ryagram'); assert.equal(c.q('[data-profile-status]').textContent, '');
  assert.equal(c.qa('p.report-row[data-report=signed-out]').length, 3);
  const upper = await open('profile', 'anon', { search: '?h=RyaGram' }); assert.equal(upper.qa('[data-community-kind]').length, 3);
  for (const s of ['?h=nobody-here', '', '?h=', '?h=a', '?h=' + encodeURIComponent('x"><b>')]) {
    const n = await open('profile', 'anon', { search: s });
    assert.equal(n.q('[data-profile-status]').textContent, 'No profile with that name', s); assert.ok(!shown(n.q('[data-profile-box]')), s);
    if (!/nobody/.test(s)) assert.equal(n.calls.length, 0, 'a malformed handle is not even asked: ' + s);
  }
  const bad = await open('profile', 'anon', { search: '?h=ryagram', rpc: async n => (n === 'community_profile' ? { data: null, error: { message: 'down' } } : undefined) });
  assert.equal(bad.q('[data-profile-status]').textContent, 'This profile could not be loaded. Try again later.'); assert.equal(bad.logs.length, 1);
});

test(`[${MODE}] PROFILE: a person's name and bio are text; a profile with no posts says so`, async () => {
  await server.posting(true);
  const evil = '<img src=x onerror=alert(1)>';
  assert.equal((await server.call(PERSON, 'my_community_profile_set', { p_handle: 'maker-one', p_display_name: 'Maker One', p_bio: 'I make recipes.' })).error, undefined);
  const c = await open('profile', 'anon', { search: '?h=maker-one' });
  assert.equal(c.q('[data-profile-name]').textContent, 'Maker One'); assert.equal(c.q('[data-profile-bio]').textContent, 'I make recipes.'); assert.ok(!shown(c.q('[data-profile-mark]')));
  assert.equal(c.q('[data-profile-posts]').textContent, 'No posts yet.');
  const h = await open('profile', 'anon', { search: '?h=maker-one', rpc: async n => (n === 'community_profile' ? { data: { handle: 'maker-one', display_name: evil, bio: evil, official: false, posts: [] } } : undefined) });
  assert.equal(h.q('[data-profile-name]').textContent, evil); assert.equal(h.qa('img').length, 0); assert.equal(h.pageWin.document.title, evil + ' | Ryagram');
});

// ---------------------------------------------------------------------------------------------------------------- the post page
const sendRecipe = async (c, { title = 'Cut the words', summary = 'A recipe that cuts the moments together.', licence = 'CC0-1.0', declared = true, text = RECIPE_FILE, size } = {}) => {
  fill(c, '[data-field=title]', title); fill(c, '[data-field=summary]', summary); fill(c, '[data-field=licence]', licence); c.q('[data-field=declared]').checked = declared;
  if (text !== null) c.q('[data-field=file]').files = [{ size: size || text.length, text: async () => text }];
  else c.q('[data-field=file]').files = [];
  await c.q('[data-form=recipe]').dispatch('submit');
};

test(`[${MODE}] POST, signed out: only "Sign in to post" (to /app/), no form, nothing asked of the server`, async () => {
  const c = await open('post', 'anon');
  assert.ok(shown(c.q('[data-post-signedout]'))); assert.equal(c.q('[data-post-signedout] a').getAttribute('href'), '/app/'); assert.equal(c.q('[data-post-signedout] a').textContent, 'Sign in to post');
  for (const s of ['[data-form=profile]', '[data-form=recipe]', '[data-post-closed]', '[data-post-mine]', '[data-post-films]']) assert.ok(!shown(c.q(s)), s);
  assert.deepEqual(names(c), []);
});

test(`[${MODE}] POST, posting closed: "Posting opens soon", no form, but the person's own posts can still be taken down`, async () => {
  const c = await open('post', PERSON);
  assert.ok(shown(c.q('[data-post-closed]'))); assert.equal(c.q('[data-post-closed]').textContent, 'Posting opens soon');
  for (const s of ['[data-form=profile]', '[data-form=recipe]', '[data-post-films]']) assert.ok(!shown(c.q(s)), s);
  assert.ok(shown(c.q('[data-post-mine]'))); assert.equal(c.q('[data-post-mine-list]').textContent, 'You have not posted anything yet.');
  assert.deepEqual(names(c), ['my_community_posts']);
});

test(`[${MODE}] POST, no profile: the handle and name form only; a taken handle gets the server's sentence; a good one opens the recipe form`, async () => {
  await server.posting(true);
  await server.call(PERSON2, 'my_community_profile_set', { p_handle: 'taken-name', p_display_name: 'Someone' });
  const c = await open('post', PERSON);
  assert.ok(shown(c.q('[data-form=profile]'))); assert.ok(!shown(c.q('[data-form=recipe]'))); assert.ok(!shown(c.q('[data-post-closed]')));
  fill(c, '[data-field=handle]', 'Taken-Name'); fill(c, '[data-field=name]', 'Me'); await c.q('[data-form=profile]').dispatch('submit');
  assert.equal(c.q('[data-post-status]').textContent, 'That handle is taken. Pick another.'); assert.ok(shown(c.q('[data-form=profile]')));
  fill(c, '[data-field=handle]', 'maker-one'); fill(c, '[data-field=name]', 'Maker One'); fill(c, '[data-field=bio]', ''); await c.q('[data-form=profile]').dispatch('submit');
  assert.deepEqual(J(c.calls.filter(x => x.name === 'my_community_profile_set').pop().args), { p_handle: 'maker-one', p_display_name: 'Maker One', p_bio: null });
  assert.ok(shown(c.q('[data-form=recipe]'))); assert.ok(!shown(c.q('[data-form=profile]'))); assert.equal(c.q('[data-post-status]').textContent, '');
  assert.ok(shown(c.q('[data-post-films]'))); assert.equal(c.q('[data-post-films]').textContent, 'Post a film from your films in the app. Open the app');
});

test(`[${MODE}] POST, a recipe: a clean one is Posted and public at once; one that needs a look says so and stays out of the feed; both are in My posts`, async () => {
  await server.posting(true);
  await server.call(PERSON, 'my_community_profile_set', { p_handle: 'maker-one', p_display_name: 'Maker One' });
  const c = await open('post', PERSON);
  assert.ok(shown(c.q('[data-form=recipe]'))); assert.ok(!shown(c.q('[data-form=profile]')));
  await sendRecipe(c);
  assert.equal(c.q('[data-post-status]').textContent, 'Posted'); assert.equal(c.calls.filter(x => x.name === 'my_community_post_recipe').length, 1);
  const sent = c.calls.find(x => x.name === 'my_community_post_recipe').args;
  assert.equal(sent.p_page_says_review, false); assert.equal(sent.p_listing.schema, 'ryagram.community-listing/0'); assert.equal(sent.p_listing.licence.declared, true); assert.deepEqual(J(sent.p_listing.recipe), JSON.parse(RECIPE_FILE));
  assert.equal(c.qa('[data-post-mine-list] li').length, 1); assert.match(c.q('[data-post-mine-list]').textContent, /Cut the words Recipe: Public/);
  await sendRecipe(c, { title: 'Second recipe', summary: 'Joins the moments, in the style of "Some Show Title" for fun.' });
  assert.equal(c.q('[data-post-status]').textContent, 'A person will look at it first');
  assert.equal(c.calls.filter(x => x.name === 'my_community_post_recipe').pop().args.p_page_says_review, true);
  assert.equal(c.qa('[data-post-mine-list] li').length, 2); assert.match(c.q('[data-post-mine-list]').textContent, /Second recipe Recipe: Waiting for a person to look at it/);
  assert.ok(c.qa('[data-post-sentences] li').length >= 1, 'the sentences are shown');
  const feed = await open('feed', 'anon');
  assert.deepEqual(feed.qa('h3').map(h => h.textContent), ['Cut the words']);                  // the waiting one is not in the public feed
  const prof = await open('profile', 'anon', { search: '?h=maker-one' }); assert.deepEqual(prof.qa('h3').map(h => h.textContent), ['Cut the words']);
});

test(`[${MODE}] POST, a recipe the page refuses is never sent: the sentences say what to change`, async () => {
  await server.posting(true);
  await server.call(PERSON, 'my_community_profile_set', { p_handle: 'maker-one', p_display_name: 'Maker One' });
  const c = await open('post', PERSON);
  const sentCount = () => c.calls.filter(x => x.name === 'my_community_post_recipe').length;
  await sendRecipe(c, { summary: 'See my other recipes at https://example.com/mine for more.' });
  assert.equal(sentCount(), 0);
  assert.equal(c.qa('[data-post-sentences] li').map(l => l.textContent).includes(c.rules.WORDS.web), true);
  assert.match(c.q('[data-post-sentences] p').textContent, /cannot be posted yet/);
  await sendRecipe(c, { declared: false }); assert.equal(sentCount(), 0);
  assert.ok(c.qa('[data-post-sentences] li').map(l => l.textContent).includes(c.rules.WORDS.declared));
  await sendRecipe(c, { licence: 'CC-BY-SA-4.0' }); assert.equal(sentCount(), 0);
  await sendRecipe(c, { text: null }); assert.equal(c.q('[data-post-status]').textContent, 'Choose a recipe file first.');
  await sendRecipe(c, { text: 'not json {' }); assert.equal(c.q('[data-post-status]').textContent, 'That file is not a recipe file.');
  await sendRecipe(c, { size: 300 * 1024 }); assert.equal(c.q('[data-post-status]').textContent, c.rules.WORDS.recipe_big);
  assert.equal(sentCount(), 0);
  const song = JSON.parse(RECIPE_FILE); song.lyrics = ['a line']; await sendRecipe(c, { text: JSON.stringify(song) });
  assert.equal(sentCount(), 0);
  const off = await open('post', PERSON, { listsFail: true }); await sendRecipe(off);
  assert.equal(off.q('[data-post-status]').textContent, 'The checks could not be loaded, so nothing was sent. Try again later.'); assert.equal(off.calls.filter(x => x.name === 'my_community_post_recipe').length, 0);
});

test(`[${MODE}] POST, the server says no: its sentence is shown as it is (posting closed since the page loaded, a worker account)`, async () => {
  await server.posting(true);
  await server.call(PERSON, 'my_community_profile_set', { p_handle: 'maker-one', p_display_name: 'Maker One' });
  const c = await open('post', PERSON);
  await server.posting(false);
  await sendRecipe(c);
  assert.equal(c.q('[data-post-status]').textContent, 'Posting to Community is not open yet.');
  const w = await open('post', WORKER), said = (await server.call(WORKER, 'my_community_posts')).error.message;
  assert.ok(said.length > 10); assert.equal(w.q('[data-post-status]').textContent, said);               // whatever the server says, as it says it
  for (const f of ['[data-form=profile]', '[data-form=recipe]']) assert.ok(!shown(w.q(f)));
});

test(`[${MODE}] POST, My posts: Take down withdraws the post, it leaves the feed, and a refused take down shows the server's sentence`, async () => {
  await server.posting(true);
  await server.call(PERSON, 'my_community_profile_set', { p_handle: 'maker-one', p_display_name: 'Maker One' });
  const c = await open('post', PERSON); await sendRecipe(c);
  const id = c.q('[data-post-mine-list] li').getAttribute('data-post-id');
  assert.equal((await open('feed', 'anon')).qa('h3').length > 0, true);
  await c.q('[data-post-mine-list] button').dispatch('click');
  assert.deepEqual(J(c.calls.filter(x => x.name === 'my_community_post_withdraw').pop().args), { p_id: id });
  assert.match(c.q('[data-post-mine-list]').textContent, /Cut the words Recipe: Taken down/); assert.equal(c.qa('[data-post-mine-list] button').length, 0);
  assert.equal((await open('feed', 'anon')).qa('h3').map(h => h.textContent).includes('Cut the words'), false);
  const d = await open('post', PERSON, { rpc: async n => (n === 'my_community_post_withdraw' ? { data: null, error: { message: 'No post of yours to take down with that id.' } } : undefined) });
  await sendRecipe(d, { title: 'Another one' }); await d.q('[data-post-mine-list] button').dispatch('click');
  assert.equal(d.q('[data-post-status]').textContent, 'No post of yours to take down with that id.');
});

test(`[${MODE}] POST, a post hidden by a report shows as hidden in My posts, and a hidden post is not in the feed or the profile`, async () => {
  await server.posting(true);
  await server.call(PERSON, 'my_community_profile_set', { p_handle: 'maker-one', p_display_name: 'Maker One' });
  const c = await open('post', PERSON); await sendRecipe(c);
  const id = c.q('[data-post-mine-list] li').getAttribute('data-post-id');
  await server.call(PERSON2, 'my_community_report_add', { p_item_kind: 'recipe', p_item_id: id, p_reason: 'minor', p_note: null });
  assert.equal((await open('feed', 'anon')).qa('[data-community-kind]').map(x => x.id).includes(id), false);
  assert.equal((await open('profile', 'anon', { search: '?h=maker-one' })).qa('[data-community-kind]').length, 0);
  const again = await open('post', PERSON); assert.match(again.q('[data-post-mine-list]').textContent, /Hidden while a person looks at a report/);
});

test(`[${MODE}] CARDS: "Use this recipe" on a seeded recipe downloads exactly the recipe the server holds; a waiting post's recipe is not given out`, async () => {
  await server.seed(recipes);
  const c = await open('feed', 'anon');
  const card = c.qa('[data-community-post=recipe]').find(x => x.querySelector('h3').textContent === 'A phrase, strung together');
  await card.querySelector('button.recipe-use').dispatch('click');
  assert.equal(c.saved.length, 1); assert.deepEqual(JSON.parse(c.saved[0][1]), JSON.parse(read('community/files/sample-phrase-strung.json')));
  assert.match(c.saved[0][0], /^a-phrase-strung-together-.{6}\.json$/);
  await server.adminSet(card.id, 'hidden_by_admin');
  const gone = await open('feed', 'anon', { feed: [post({ id: card.id })] });                 // a stale page still showing the card
  await gone.q('button.recipe-use').dispatch('click');
  assert.equal(gone.saved.length, 0); assert.equal(gone.q('section p[role=status]').textContent, 'This recipe could not be downloaded. Try again later.');
});

// ---------------------------------------------------------------------------------------------------------------- the feed's look (WEB 12-23, Ryan approved the mockup)
test(`[${MODE}] FEED CARDS: the real posted time, disabled votes and comments, the report line in the foot; nothing is written when the server sent no time`, async () => {
  const feed = [post({ id: 'pBBBBBBBBBBBBBBBBBBBBBB', at: '2026-12-20T09:00:00Z' }), post({ id: 'pCCCCCCCCCCCCCCCCCCCCCC', at: undefined })];
  const c = await open('feed', 'anon', { feed });
  const [a, b] = c.qa('[data-community-kind]');
  const t = a.querySelector('time');
  assert.equal(t.getAttribute('datetime'), '2026-12-20T09:00:00Z'); assert.equal(t.getAttribute('title'), 'Dec 20, 2026'); assert.match(t.textContent, /^(just now|\d+ (minute|hour|day)s? ago|Dec 20, 2026)$/);
  assert.equal(b.querySelector('time'), null);
  assert.ok(a.querySelector('div.community-vote button').hasAttribute('disabled')); assert.equal(a.querySelector('div.community-vote b').textContent, '0');
  assert.ok(a.querySelector('button.community-act').hasAttribute('disabled'));
  assert.equal(a.querySelectorAll('div.community-foot p.report-row').length, 1);
});

test(`[${MODE}] FEED FILTERS: each kind asks the server for that kind; an empty one says so; All asks for everything again`, async () => {
  await server.seed([...recipes, ...videos(2)]);
  const c = await open('feed', 'anon');
  assert.ok(shown(c.q('[data-community-bar]')));
  const pick = async k => { await c.q(`[data-community-filter="${k}"]`).dispatch('click'); return byKind(c); };
  assert.deepEqual(await pick('video'), ['video', 'video']);
  assert.deepEqual(await pick('film'), []); assert.equal(c.q('[data-community-empty]').textContent, 'No films posted yet. Sharing your own is coming soon.'); assert.ok(shown(c.q('[data-community-empty]')));
  assert.equal((await pick('recipe')).length, 5); assert.ok(!shown(c.q('[data-community-empty]')));

  await c.qa('[data-community-filter]')[0].dispatch('click');
  assert.equal(cardIds(c).length, 7);
  assert.deepEqual(c.calls.filter(x => x.name === 'community_feed').map(x => x.args.p_kind), [null, 'video', 'film', 'recipe', null]);
  assert.equal(c.qa('p.report-row').length, 7, 'every drawn card has its report line');
});

test(`[${MODE}] PICTURES: every video picture is asked of our own function (which serves it only while the post is shown); no picture is a file of the site, and none is YouTube`, async () => {
  const win = { RYAGRAM_COMMUNITY_V1_MANUAL: true };
  vm.runInNewContext(v1Js, { window: win, console });
  const { thumbUrl } = win.ryagramCommunityV1;
  for (const id of ['dHZNQs4udVY', 'Ab3_dEfGhIj']) assert.equal(thumbUrl(id, 'https://x.supabase.co'), 'https://x.supabase.co/functions/v1/community-thumb?id=' + id);
  assert.equal(thumbUrl('Ab3_dEfGhIj', ''), null);
  assert.ok(!fs.existsSync(new URL('./assets/community-thumbs/', root)), 'a committed picture could not be taken back');
  for (const p of [pages.feed, pages.profile]) assert.match(p, /img-src 'self' https:\/\/jxtkfishqfxuptwjzczz\.supabase\.co;/);
});

test(`[${MODE}] SHARED LINK to a post older than the first page: the feed is read on until it is there, in order, and it is scrolled to`, async () => {
  await server.seed([...recipes, ...videos(36)]); await server.spread();
  const all = (await server.call('anon', 'community_feed', { p_kind: null, p_before: null, p_limit: 100 })).data;
  const old = all[all.length - 1].id;
  const c = await open('feed', 'anon', { hash: '#' + old });
  assert.equal(cardIds(c).length, 41); assert.deepEqual(cardIds(c), all.map(p => p.id));
  assert.equal(c.calls.filter(x => x.name === 'community_feed').length, 2); assert.ok(!shown(c.q('[data-community-more]'))); assert.ok(!shown(c.q('[data-community-note]')));
  assert.equal(c.qa('p.report-row').length, 41);
  const near = await open('feed', 'anon', { hash: '#' + all[2].id });
  assert.equal(near.calls.filter(x => x.name === 'community_feed').length, 1, 'a post on the first page needs no second call');
  const gone = await open('feed', 'anon', { hash: '#pZZZZZZZZZZZZZZZZZZZZZZ' });
  assert.equal(gone.q('[data-community-note]').textContent, 'That post is not here any more.'); assert.ok(shown(gone.q('[data-community-note]')));
});
