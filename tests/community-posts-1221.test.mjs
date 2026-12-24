// Community version 1, the page half (BUILDER 12-21, CC1 paste "Community v1", items 2 and 3): the Posts tab of #/admin/community (assets/app-community-admin.js
// postsView) and "Post to Community" on a published film (assets/app-library.js sharePanel), with the REAL assets/app-data.js calls over a stand-in supabase
// client. The same calls against a local Postgres with every migration are in tests/community_admin_pg_1221.mjs (posts part). What it proves:
//   * the posts route is gated like the other admin screens; the button is gated by communityPosts (off in ryagram-config.js) and calls my_community_post_film
//   * posts waiting for review come first; Approve asks first (no call on No); Hide needs a reason and sends it; Show puts a hidden post back
//   * the copyright hold form gets the post's kind, id and owner_id filled in from the post's row
//   * the seed reads the site's seed file and calls admin_community_seed ONCE per click with it, and shows the server's added / skipped / waiting
//   * a YouTube link becomes the 11-character id and goes through admin_community_seed with kind video; a link that is not YouTube makes no call
//   * the posting switch: Open asks first and the question names the DMCA agent; Close does not ask; the state is read from my_community_posts
//   * blocked names: add and remove, nothing sent when the box is empty; every refusal is the server's own sentence, as is
// Every name, title and id here is invented.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { h, page, visible, loadAdmin, loadData, read, COMMUNITY } from './community-admin-dom.mjs';

const A = loadAdmin();
const plain = v => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));
const SEED = JSON.parse(read('community-source/community-seed-1221.json'));
const ANN = '000000000000000000000000000000a2';
const HOLD_REFUSAL = 'This post is hidden by a report or a copyright case: decide it there.';
const CAP = 'Community takes films up to 1080p, 120 seconds and 50 MB. Make a shorter or smaller version of this film to post it.';

function fakeDb() {
  const st = {
    posts: [
      { id: 'pPUBLIC00000000000000001', kind: 'recipe', item_kind: 'recipe', owner_id: ANN, handle: 'ann-makes', title: 'Quiet hellos', summary: 'Finds hellos.', status: 'public',
        review: [], at: '2026-12-21T12:00:00Z', status_at: null, status_why: null, youtube_id: null, seed: false, hidden: false },
      { id: 'pWAITING0000000000000001', kind: 'recipe', item_kind: 'recipe', owner_id: ANN, handle: 'ann-makes', title: 'Hellos from Big Town', summary: 'Finds hellos.', status: 'waiting_review',
        review: [{ field: 'summary', rule: 'review_names' }], at: '2026-12-21T09:00:00Z', status_at: null, status_why: null, youtube_id: null, seed: false, hidden: false },
      { id: 'pHIDDEN00000000000000001', kind: 'film', item_kind: 'media', owner_id: ANN, handle: 'ann-makes', title: 'Rivers by year', summary: null, status: 'hidden_by_admin',
        review: [], at: '2026-12-21T11:00:00Z', status_at: '2026-12-21T11:30:00Z', status_why: 'off topic', youtube_id: null, seed: false, hidden: false },
      { id: 'pHELD0000000000000000001', kind: 'recipe', item_kind: 'recipe', owner_id: ANN, handle: 'ann-makes', title: 'Held by a report', summary: null, status: 'public',
        review: [], at: '2026-12-21T10:00:00Z', status_at: null, status_why: null, youtube_id: null, seed: false, hidden: true }
    ],
    seeded: new Set(), open: false, blocked: new Set(), calls: []
  };
  const refuse = message => ({ data: null, error: { message, code: '42501' } });
  const rpc = async (name, args) => {
    st.calls.push([name, plain(args)]);
    if (name === 'admin_community_posts') return { data: st.posts.filter(p => args.p_status == null || p.status === args.p_status), error: null };
    if (name === 'admin_community_post_set') {
      const p = st.posts.find(x => x.id === args.p_id);
      if (args.p_status === 'public' && p.hidden) return refuse(HOLD_REFUSAL);
      p.status = args.p_status; p.status_why = args.p_why;
      return { data: { id: p.id, status: p.status }, error: null };
    }
    if (name === 'my_community_posts') return { data: { profile: null, posting_open: st.open, posts: [] }, error: null };
    if (name === 'admin_community_posting_set') { st.open = args.p_open; return { data: { posting_open: st.open }, error: null }; }
    if (name === 'admin_community_blocked_name') { if (args.p_add) st.blocked.add(args.p_name); else st.blocked.delete(args.p_name); return { data: { names: st.blocked.size }, error: null }; }
    if (name === 'admin_community_seed') {
      let added = 0, skipped = 0;
      for (const it of args.p_items) {
        if (it.kind === 'video' && !/^[A-Za-z0-9_-]{11}$/.test(it.key)) return refuse(`Seed video video:${it.key} needs the 11-character YouTube id as its key.`);
        const k = `${it.kind}:${it.key}`;
        if (st.seeded.has(k)) skipped++; else { st.seeded.add(k); added++; }
      }
      return { data: { added, skipped, waiting_review: 0 }, error: null };
    }
    if (name === 'my_community_post_film') return refuse(CAP);
    return refuse(`no fake for ${name}`);
  };
  return { st, rpc };
}
async function posts({ confirm = () => true, seed } = {}) {
  const db = fakeDb();
  const asked = [], went = [];
  const ui = A.create({ h, data: loadData(db.rpc), titles: async () => COMMUNITY, confirm: t => { asked.push(t); return confirm(t); },
    seed: seed || (async () => SEED), go: hash => went.push(hash) });
  const p = page(await ui.postsView());
  return { db, ui, asked, went, p };
}
const called = (db, name) => db.st.calls.filter(c => c[0] === name);
const order = p => p.keys('post-').filter(e => /^post-p/.test(e.attrs['data-key'])).map(e => e.attrs['data-key'].slice(5));

test('routes and gates: the posts screen is gated like the other admin screens; the film button is gated by communityPosts, which the live config does not set', () => {
  const lib = read('assets/app-library.js');
  assert.match(lib, /else if \(opsOn\(\) && hash === '#\/admin\/community\/posts' && await data\.isAppAdmin\(\)\) view = await communityUi\(\)\.postsView\(\);/);
  assert.equal((lib.match(/communityUi\(\)\./g) || []).length, 3, 'no other way into the admin screens');
  assert.match(lib, /const communityPostsOn = \(\) => window\.ryagramConfig\?\.communityPosts === true \|\| !!window\.ryagramMock;/);
  assert.match(lib, /function communityBlock\(\) \{\n {8}if \(!communityPostsOn\(\)\) return null;/);
  assert.equal((lib.match(/communityBlock\(\)/g) || []).length, 2, 'defined once, drawn once (on the published page only)');
  assert.match(lib, /shareBlock\(page\.slug, url\), communityBlock\(\)\);/);
  assert.match(lib, /if \(!confirm\(COMMUNITY_POST\.confirm\)\) return;/, 'posting asks first');
  assert.match(lib, /const r = await data\.myCommunityPostFilm\(v\.id, null, null\);/);
  assert.match(lib, /catch \(err\) \{ fail\.textContent = String\(\(err && err\.message\) \|\| ''\)\.trim\(\) \|\| COMMUNITY_POST\.noReason; fail\.hidden = false; \}/, 'the server sentence as is');
  assert.doesNotMatch(read('assets/ryagram-config.js'), /communityPosts/, 'off on the live site until Community v1 ships');
});

test('data calls: the admin and posting calls name the right functions and arguments', async () => {
  const db = fakeDb();
  const d = loadData(db.rpc);
  await d.adminCommunityPosts('all', 50); await d.adminCommunityPosts('waiting_review');
  await d.adminCommunityPostSet('pPUBLIC00000000000000001', 'hidden_by_admin', 'why'); await d.adminCommunityPostingSet(true); await d.adminCommunityBlockedName('Zorblax', false);
  await d.adminCommunitySeed([{ kind: 'video', key: 'abcdefghijk' }]); await d.myCommunityPosts();
  await assert.rejects(d.myCommunityPostFilm('11111111-1111-1111-1111-111111111111', null, null), err => err.message === CAP);
  assert.deepEqual(db.st.calls, [
    ['admin_community_posts', { p_status: null, p_limit: 50 }], ['admin_community_posts', { p_status: 'waiting_review', p_limit: 200 }],
    ['admin_community_post_set', { p_id: 'pPUBLIC00000000000000001', p_status: 'hidden_by_admin', p_why: 'why' }], ['admin_community_posting_set', { p_open: true }],
    ['admin_community_blocked_name', { p_name: 'Zorblax', p_add: false }], ['admin_community_seed', { p_items: [{ kind: 'video', key: 'abcdefghijk' }] }],
    ['my_community_posts', undefined], ['my_community_post_film', { p_version: '11111111-1111-1111-1111-111111111111', p_title: null, p_summary: null }]]);
});

test('the posts list: draft line at the top, waiting posts first with their review signs, then newest first; tabs to the other screens', async () => {
  const { p } = await posts();
  assert.equal(p.key('draft').textContent, A.WORDS.draft);
  assert.deepEqual(order(p), ['pWAITING0000000000000001', 'pPUBLIC00000000000000001', 'pHIDDEN00000000000000001', 'pHELD0000000000000000001']);
  assert.equal(p.key('waiting-count').textContent, '1 waiting for review.');
  assert.equal(p.key('review-pWAITING0000000000000001').textContent, 'For review: capitalised names.');
  assert.equal(p.key('why-pHIDDEN00000000000000001').textContent, 'Note: off topic');
  assert.ok(p.key('held-pHELD0000000000000000001'), 'hidden by a report or a case is marked');
  const tabs = p.key('tabs');
  assert.deepEqual([...tabs.walk()].filter(e => e.tag === 'a').map(e => e.attrs.href), ['#/admin/community', '#/admin/community/copyright']);
  assert.equal([...tabs.walk()].find(e => e.tag === 'strong').textContent, 'Posts');
  // buttons by status: Approve only on waiting; Show only on hidden by admin; Hide on waiting and public; none of them on a withdrawn post
  assert.ok(p.key('approve-pWAITING0000000000000001') && !p.key('approve-pPUBLIC00000000000000001'));
  assert.ok(p.key('show-pHIDDEN00000000000000001') && !p.key('show-pPUBLIC00000000000000001'));
  assert.ok(p.key('hide-pPUBLIC00000000000000001') && p.key('hide-pWAITING0000000000000001') && !p.key('hide-pHIDDEN00000000000000001'));
});

test('Approve asks first: No sends nothing; Yes makes the post public, says so, and reads the list again', async () => {
  const no = await posts({ confirm: () => false });
  await no.p.key('approve-pWAITING0000000000000001').click();
  assert.equal(called(no.db, 'admin_community_post_set').length, 0);
  assert.deepEqual(no.asked, [A.WORDS.confirmApprove('Hellos from Big Town')]);
  const yes = await posts();
  const before = called(yes.db, 'admin_community_posts').length;
  await yes.p.key('approve-pWAITING0000000000000001').click();
  assert.deepEqual(called(yes.db, 'admin_community_post_set'), [['admin_community_post_set', { p_id: 'pWAITING0000000000000001', p_status: 'public', p_why: null }]]);
  assert.equal(yes.p.key('message').textContent, A.WORDS.approved);
  assert.equal(called(yes.db, 'admin_community_posts').length, before + 1, 'redrawn');
  assert.ok(!yes.p.key('approve-pWAITING0000000000000001'), 'no longer waiting');
});

test('Hide needs a reason and sends it; Show puts a hidden post back; a refusal is the server sentence as is', async () => {
  const { db, p } = await posts();
  await p.key('hide-pPUBLIC00000000000000001').click();
  assert.equal(called(db, 'admin_community_post_set').length, 0);
  assert.equal(p.key('refusal').textContent, A.WORDS.needWhy);
  p.key('hide-why-pPUBLIC00000000000000001').value = '  not a recipe  ';
  await p.key('hide-pPUBLIC00000000000000001').click();
  assert.deepEqual(called(db, 'admin_community_post_set').at(-1), ['admin_community_post_set', { p_id: 'pPUBLIC00000000000000001', p_status: 'hidden_by_admin', p_why: 'not a recipe' }]);
  assert.equal(p.key('message').textContent, A.WORDS.hiddenDone);
  assert.ok(!visible(p.key('refusal')));
  await p.key('show-pHIDDEN00000000000000001').click();
  assert.deepEqual(called(db, 'admin_community_post_set').at(-1), ['admin_community_post_set', { p_id: 'pHIDDEN00000000000000001', p_status: 'public', p_why: null }]);
  assert.equal(p.key('message').textContent, A.WORDS.shownDone);
  // the held post: hide it by admin, then Show is refused by the server, and its sentence shows as is
  p.key('hide-why-pHELD0000000000000000001').value = 'checking';
  await p.key('hide-pHELD0000000000000000001').click();
  await p.key('show-pHELD0000000000000000001').click();
  assert.equal(p.key('refusal').textContent, HOLD_REFUSAL);
  assert.ok(!visible(p.key('message')));
});

test('the copyright hold form gets the post filled in: kind, id and the owner_id, then the screen says so; it is read once', async () => {
  const { ui, went, p } = await posts();
  await p.key('to-hold-pHIDDEN00000000000000001').click();
  assert.deepEqual(went, ['#/admin/community/copyright']);
  const c = page(await ui.copyrightView());
  assert.deepEqual([c.key('hold-kind').value, c.key('hold-id').value, c.key('hold-owner').value], ['media', 'pHIDDEN00000000000000001', ANN]);
  assert.equal(c.key('message').textContent, A.WORDS.holdFilled);
  const again = page(await ui.copyrightView());
  assert.deepEqual([again.key('hold-kind').value, again.key('hold-id').value, again.key('hold-owner').value], ['', '', ''], 'only once');
});

test('the seed: the site seed file, sent as is, ONE call per click; the counts are the server\'s; a second click skips all', async () => {
  const { db, p } = await posts();
  await p.key('seed').click();
  assert.deepEqual(called(db, 'admin_community_seed'), [['admin_community_seed', { p_items: SEED }]]);
  assert.equal(p.key('message').textContent, 'Added 8, skipped 0 already there, 0 waiting for review.');
  await p.key('seed').click();
  assert.equal(called(db, 'admin_community_seed').length, 2);
  assert.equal(p.key('message').textContent, 'Added 0, skipped 8 already there, 0 waiting for review.');
  const missing = await posts({ seed: async () => null });
  await missing.p.key('seed').click();
  assert.equal(called(missing.db, 'admin_community_seed').length, 0);
  assert.equal(missing.p.key('refusal').textContent, A.WORDS.seedMissing);
});

test('a YouTube link becomes the 11-character id; anything else is not a video link', () => {
  for (const [link, id] of [['https://youtu.be/UC4j77KYVQ8', 'UC4j77KYVQ8'], ['https://www.youtube.com/watch?v=h32_9Gd8cOg&t=3', 'h32_9Gd8cOg'], ['youtube.com/shorts/6Vgfp4WzHh4', '6Vgfp4WzHh4'],
    ['https://m.youtube.com/watch?v=6Vgfp4WzHh4', '6Vgfp4WzHh4'], ['https://www.youtube.com/embed/6Vgfp4WzHh4', '6Vgfp4WzHh4'], ['6Vgfp4WzHh4', '6Vgfp4WzHh4'],
    [' https://youtu.be/UC4j77KYVQ8?si=abc ', 'UC4j77KYVQ8'],
    ['https://vimeo.com/123456789', null], ['https://youtube.com.evil.example/watch?v=6Vgfp4WzHh4', null], ['https://www.youtube.com/watch?v=short', null],
    ['https://www.youtube.com/@ryagram', null], ['', null], ['not a link at all', null]]) assert.equal(A.youtubeId(link), id, link);
});

test('Add a Ryagram video: sent through admin_community_seed with kind video and the typed words; a bad link sends nothing', async () => {
  const { db, p } = await posts();
  p.key('video-link').value = 'https://www.youtube.com/vimeo';
  await p.key('video-add').click();
  assert.equal(called(db, 'admin_community_seed').length, 0);
  assert.equal(p.key('video-refusal').textContent, A.WORDS.badLink);
  p.key('video-link').value = 'https://youtube.com/shorts/Ab3_dEfGhIj';
  p.key('video-title').value = ' Bridges by decade ';
  p.key('video-summary').value = 'Every bridge, decade by decade.';
  p.key('video-credit').value = 'Made by Ryagram. Data: an invented source.';
  await p.key('video-add').click();
  assert.deepEqual(called(db, 'admin_community_seed'), [['admin_community_seed', { p_items: [{ kind: 'video', key: 'Ab3_dEfGhIj', title: 'Bridges by decade',
    summary: 'Every bridge, decade by decade.', credit: 'Made by Ryagram. Data: an invented source.' }] }]]);
  assert.equal(p.key('video-result').textContent, 'Added 1, skipped 0 already there, 0 waiting for review.');
  assert.ok(visible(p.key('video-result')) && !visible(p.key('video-refusal')) && !visible(p.key('message')), 'said under the button, not at the top');
  assert.equal(p.key('video-link').value, '', 'the form is cleared');
  assert.deepEqual([p.key('video-summary-count').textContent, p.key('video-credit-count').textContent], ['0\u00a0/\u00a0300', '0\u00a0/\u00a0200'], 'the counts start over');
});

test('Add a Ryagram video: the result and the refusals sit right under the button; a refusal keeps every field', async () => {
  const db = fakeDb();
  const SAID = 'Seed video video:Ab3_dEfGhIj is refused by the card check. Nothing was seeded.';
  const rpc = async (name, args) => (name === 'admin_community_seed' ? { data: null, error: { message: SAID, code: '22023' } } : db.rpc(name, args));
  const nodes = await A.create({ h, data: loadData(rpc), titles: async () => COMMUNITY, confirm: () => true, seed: async () => SEED, go: () => {} }).postsView();
  const p = page(nodes);
  const at = nodes.indexOf(p.key('video-add'));
  assert.deepEqual(Array.from(nodes).slice(at + 1, at + 3).map(e => e.attrs['data-key']), ['video-result', 'video-refusal']);
  const typed = { 'video-link': 'https://youtu.be/Ab3_dEfGhIj', 'video-title': 'Bridges', 'video-summary': 'Line one.\nLine two.', 'video-credit': 'Ryagram' };
  for (const [k, value] of Object.entries(typed)) p.key(k).value = value;
  await p.key('video-add').click();
  assert.equal(p.key('video-refusal').textContent, SAID, 'the server sentence as is');
  assert.ok(visible(p.key('video-refusal')) && !visible(p.key('video-result')) && !visible(p.key('refusal')));
  for (const [k, value] of Object.entries(typed)) assert.equal(p.key(k).value, value, `${k} stays filled`);
  p.key('video-link').value = 'https://vimeo.com/1';
  await p.key('video-add').click();
  assert.equal(p.key('video-refusal').textContent, A.WORDS.badLink);
  assert.equal(p.key('video-title').value, 'Bridges', 'a bad link clears nothing');
  await p.key('blocked-add').click();
  assert.ok(!visible(p.key('video-refusal')), 'another action takes the old line away');
});

test('Add a Ryagram video: Summary is a text area of 3 rows toward 300, Credit counts toward 200, live', async () => {
  const { p } = await posts();
  const summary = p.key('video-summary'), credit = p.key('video-credit');
  assert.deepEqual([summary.tag, summary.getAttribute('rows'), summary.getAttribute('maxlength'), credit.getAttribute('maxlength')], ['textarea', '3', '300', '200']);
  assert.deepEqual([p.key('video-summary-count').textContent, p.key('video-credit-count').textContent], ['0\u00a0/\u00a0300', '0\u00a0/\u00a0200']);
  summary.value = 'Line one.\nTwo.';
  for (const fn of summary.listeners.input) await fn();
  credit.value = 'Ryagram';
  for (const fn of credit.listeners.input) await fn();
  assert.deepEqual([p.key('video-summary-count').textContent, p.key('video-credit-count').textContent], ['14\u00a0/\u00a0300', '7\u00a0/\u00a0200']);
});

test('the posting switch: the state from my_community_posts; Open asks first and names the DMCA agent; No sends nothing; Close does not ask', async () => {
  const no = await posts({ confirm: () => false });
  assert.equal(no.p.key('posting-state').textContent, A.WORDS.switchClosed);
  await no.p.key('posting-open').click();
  assert.equal(called(no.db, 'admin_community_posting_set').length, 0);
  assert.equal(no.asked.length, 1);
  assert.match(no.asked[0], /DMCA agent is registered/);
  const yes = await posts();
  await yes.p.key('posting-open').click();
  assert.deepEqual(called(yes.db, 'admin_community_posting_set'), [['admin_community_posting_set', { p_open: true }]]);
  assert.equal(yes.p.key('posting-state').textContent, A.WORDS.switchOpen);
  assert.equal(yes.p.key('message').textContent, A.WORDS.opened);
  const asks = yes.asked.length;
  await yes.p.key('posting-close').click();
  assert.equal(yes.asked.length, asks, 'closing does not ask');
  assert.deepEqual(called(yes.db, 'admin_community_posting_set').at(-1), ['admin_community_posting_set', { p_open: false }]);
  assert.equal(yes.p.key('posting-state').textContent, A.WORDS.switchClosed);
});

test('blocked names: add and remove send the typed name; an empty box sends nothing; the count is the server\'s', async () => {
  const { db, p } = await posts();
  await p.key('blocked-add').click();
  assert.equal(called(db, 'admin_community_blocked_name').length, 0);
  assert.equal(p.key('refusal').textContent, A.WORDS.needName);
  p.key('blocked-name').value = ' Zorblax Chronicles ';
  await p.key('blocked-add').click();
  assert.deepEqual(called(db, 'admin_community_blocked_name'), [['admin_community_blocked_name', { p_name: 'Zorblax Chronicles', p_add: true }]]);
  assert.equal(p.key('message').textContent, 'Done. 1 name is blocked.');
  p.key('blocked-name').value = 'Zorblax Chronicles';
  await p.key('blocked-remove').click();
  assert.deepEqual(called(db, 'admin_community_blocked_name').at(-1), ['admin_community_blocked_name', { p_name: 'Zorblax Chronicles', p_add: false }]);
  assert.equal(p.key('message').textContent, 'Done. 0 names are blocked.');
});

test('a list that cannot load shows the server sentence and no rows', async () => {
  const db = fakeDb();
  const rpc = async (name, args) => (name === 'admin_community_posts' ? { data: null, error: { message: 'Only an admin can do this.' } } : db.rpc(name, args));
  const p = page(await A.create({ h, data: loadData(rpc), confirm: () => true, seed: async () => SEED, go: () => {} }).postsView());
  assert.equal(p.key('refusal').textContent, 'Only an admin can do this.');
  assert.equal(order(p).length, 0);
});

test('Add a Ryagram video: the server is asked to keep the picture, once, after the post is in; if it cannot, the line says so and the fields stay for a retry', async () => {
  const db = fakeDb();
  const asked = [];
  let ok = true;
  const invoke = async (name, { body }) => { asked.push([name, plain(body), db.st.calls.filter(c => c[0] === 'admin_community_seed').length]); return ok ? { data: { stored: true }, error: null } : { data: null, error: { message: 'non-2xx' } }; };
  const p = page(await A.create({ h, data: loadData(db.rpc, undefined, invoke), titles: async () => COMMUNITY, confirm: () => true, seed: async () => SEED, go: () => {} }).postsView());
  p.key('video-link').value = 'https://youtu.be/Ab3_dEfGhIj'; p.key('video-title').value = 'Bridges';
  ok = false;
  await p.key('video-add').click();
  assert.equal(p.key('video-result').textContent, `Added 1, skipped 0 already there, 0 waiting for review. ${A.WORDS.noPicture}`);
  assert.equal(p.key('video-title').value, 'Bridges', 'kept for the retry');
  ok = true;
  await p.key('video-add').click();
  assert.equal(p.key('video-result').textContent, 'Added 0, skipped 1 already there, 0 waiting for review.');
  assert.equal(p.key('video-title').value, '');
  assert.deepEqual(asked, [['community-thumb', { youtube_id: 'Ab3_dEfGhIj' }, 1], ['community-thumb', { youtube_id: 'Ab3_dEfGhIj' }, 2]]);
});
