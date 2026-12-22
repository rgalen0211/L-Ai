// The admin screens for Community reports and copyright (BUILDER 12-21, Ryan's Community option 1): assets/app-community-admin.js with the REAL
// assets/app-data.js calls over a stand-in supabase client (no database here; the same screens against a local Postgres with every migration are
// tests/community_admin_pg_1221.mjs, run by supabase/tests/test_community_admin_screens_1221.py). What it proves:
//   * the routes are gated like #/admin/ops (opsOn() and data.isAppAdmin()), the nav row is there, the page loads the file with a version stamp
//   * the data calls name the right functions and arguments (status 'all' is null; decisions are exactly 'keep' and 'take_down')
//   * reports: grouped per item, with the title from community-source/community.json (the bare id when it is not there), kind, reason, note, when and hidden;
//     Keep and Take down call the decision; Take down asks first (no call on No); the page is redrawn after each call; a refusal is shown AS IS
//   * copyright: the hold form, the due list in words with restore-from/by marked earliest possible, Record / Restore / Take down (asked first), owner counts
//   * both screens carry the draft line at the top; every refusal is the server's own sentence
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { h, page, visible, loadAdmin, loadData, read, COMMUNITY } from './community-admin-dom.mjs';

const A = loadAdmin();
// Arguments are built inside the vm context (other prototypes): compare them as plain data
const plain = v => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));
const RECIPE = COMMUNITY.recipes[0], MEDIA = COMMUNITY.examples[0];

// A stand-in database for the two screens: reports, hidden items, one held case; refusals in the server's words
function fakeDb() {
  const st = {
    reports: [
      { id: 3, item_kind: 'media', item_id: MEDIA.id, reason: 'copyright', note: 'my song', status: 'open', at: '2026-12-20T10:00:00Z', hidden: false },
      { id: 2, item_kind: 'recipe', item_id: RECIPE.id, reason: 'harassment', note: null, status: 'open', at: '2026-12-19T09:00:00Z', hidden: false },
      { id: 1, item_kind: 'recipe', item_id: 'gone-recipe', reason: 'minor', note: null, status: 'open', at: '2026-12-18T09:00:00Z', hidden: true }
    ],
    held: new Set([`media:${MEDIA.id}`]),
    cases: [{ case: 7, item_kind: 'media', item_id: MEDIA.id, report_id: 3, owner_id: null, notice_on: '2026-12-01', notice_complete: true, uploader_told_on: '2026-12-02',
      counter_notice_on: '2026-12-03', restore_from: '2026-12-17', restore_by: '2026-12-23', state: 'restore_now' }],
    owners: [{ owner_id: null, taken_down: 1, from_complete_notices: 1, threshold: 3, at_threshold: false }],
    calls: []
  };
  const refuse = message => ({ data: null, error: { message, code: '55000' } });
  const rpc = async (name, args) => {
    st.calls.push([name, plain(args)]);
    if (name === 'admin_community_reports_list') return { data: st.reports.filter(r => args.p_status == null || r.status === args.p_status), error: null };
    if (name === 'admin_community_item_decide') {
      if (st.held.has(`${args.p_item_kind}:${args.p_item_id}`)) return refuse('This item is held on a copyright notice: decide it in its copyright case (restore after a counter-notice, or take down).');
      for (const r of st.reports) if (r.item_kind === args.p_item_kind && r.item_id === args.p_item_id && r.status === 'open') { r.status = args.p_decision === 'keep' ? 'kept' : 'taken_down'; r.hidden = args.p_decision !== 'keep'; }
      return { data: { decided: args.p_decision }, error: null };
    }
    if (name === 'admin_community_copyright_due') return { data: st.cases, error: null };
    if (name === 'admin_community_copyright_owners') return { data: st.owners, error: null };
    if (name === 'admin_community_copyright_restore') return refuse('The counter-notice came on 2026-12-03: the item can return from 2026-12-17 (business day 10).');
    if (name === 'admin_community_copyright_take_down') return refuse('A counter-notice is recorded and no court action: the item returns from business day 10 (the restore), it is not taken down.');
    if (name === 'admin_community_copyright_record') return { data: { recorded: args.p_what }, error: null };
    if (name === 'admin_community_copyright_hold') return args.p_item_id === 'twice' ? refuse('This item already has an open copyright case.') : { data: { case: 8 }, error: null };
    return refuse(`no fake for ${name}`);
  };
  return { st, rpc };
}
function screens({ confirm = () => true } = {}) {
  const db = fakeDb();
  const asked = [];
  const ui = A.create({ h, data: loadData(db.rpc), titles: async () => COMMUNITY, confirm: t => { asked.push(t); return confirm(t); } });
  return { db, ui, asked };
}
const called = (db, name) => db.st.calls.filter(c => c[0] === name);

test('routes: both screens are gated like #/admin/ops (opsOn() and isAppAdmin()), a nav row names them, and the page loads the file with a version stamp', () => {
  const lib = read('assets/app-library.js');
  assert.match(lib, /else if \(opsOn\(\) && hash === '#\/admin\/community' && await data\.isAppAdmin\(\)\) view = await communityUi\(\)\.reportsView\(\);/);
  assert.match(lib, /else if \(opsOn\(\) && hash === '#\/admin\/community\/copyright' && await data\.isAppAdmin\(\)\) view = await communityUi\(\)\.copyrightView\(\);/);
  assert.equal((lib.match(/communityUi\(\)\./g) || []).length, 3, 'no other way into the screens (the posts screen is the third: tests/community-posts-1221.test.mjs)');
  assert.match(lib, /\['#\/admin\/community', 'Community reports and copyright', '[^']+', 'People', opsOn\(\)\]/);
  const html = read('app/index.html');
  assert.match(html, /<script src="\/assets\/app-community-admin\.js\?v=[0-9a-z]+"><\/script>/);
  assert.ok(html.indexOf('/assets/app-community-admin.js') < html.indexOf('/assets/app-library.js'), 'loaded before the library that uses it');
  assert.match(/connect-src ([^;]*)/.exec(html)[1], /^'self' https:\/\/jxtkfishqfxuptwjzczz\.supabase\.co wss:\/\/jxtkfishqfxuptwjzczz\.supabase\.co$/, 'the page may read community.json from its own site, and nothing else new');
});

test('data calls: the function names and arguments the SQL takes; all = null; decisions exactly keep and take_down', async () => {
  const calls = [];
  const d = loadData(async (n, a) => { calls.push([n, plain(a)]); return { data: [], error: null }; });
  await d.adminCommunityReports('all', 50); await d.adminCommunityReports('taken_down');
  await d.adminCommunityDecide('media', 'x', 'keep'); await d.adminCommunityDecide('recipe', 'y', 'take_down');
  await d.adminCopyrightHold({ kind: 'media', id: 'x', noticeOn: '2026-12-01', complete: false, reportId: 3, ownerId: '', why: '' });
  await d.adminCopyrightRecord(7, 'counter_notice', '2026-12-03'); await d.adminCopyrightRestore(7); await d.adminCopyrightTakeDown(7); await d.adminCopyrightDue(); await d.adminCopyrightOwners();
  assert.deepEqual(calls, [
    ['admin_community_reports_list', { p_status: null, p_limit: 50 }], ['admin_community_reports_list', { p_status: 'taken_down', p_limit: 100 }],
    ['admin_community_item_decide', { p_item_kind: 'media', p_item_id: 'x', p_decision: 'keep' }], ['admin_community_item_decide', { p_item_kind: 'recipe', p_item_id: 'y', p_decision: 'take_down' }],
    ['admin_community_copyright_hold', { p_item_kind: 'media', p_item_id: 'x', p_notice_on: '2026-12-01', p_notice_complete: false, p_report_id: 3, p_owner_id: null, p_why: null }],
    ['admin_community_copyright_record', { p_case_id: 7, p_what: 'counter_notice', p_on: '2026-12-03', p_why: null }], ['admin_community_copyright_restore', { p_case_id: 7, p_why: null }],
    ['admin_community_copyright_take_down', { p_case_id: 7, p_why: null }], ['admin_community_copyright_due', undefined], ['admin_community_copyright_owners', undefined]]);
  const refused = loadData(async () => ({ data: null, error: { message: 'Only an admin can do this.', code: '42501' } }));
  await assert.rejects(refused.adminCommunityReports('open'), { message: 'Only an admin can do this.' });
});

test('reports: one entry per item with title (or the bare id), kind, reason, note, when and hidden; the draft line is at the top', async () => {
  const { ui } = screens();
  const p = page(await ui.reportsView());
  assert.equal(p.key('draft').textContent, 'Draft, pending legal review: every sentence and state name on this screen.');
  assert.ok(p.children.indexOf(p.key('draft')) <= 2, 'the draft line is at the top');
  const m = p.key(`item-media-${MEDIA.id}`), r = p.key(`item-recipe-${RECIPE.id}`), gone = p.key('item-recipe-gone-recipe');
  assert.equal(m.key('title').textContent, MEDIA.item.title);
  assert.equal(r.key('title').textContent, RECIPE.listing.title);
  assert.equal(gone.key('title').textContent, 'gone-recipe', 'an item not in community.json shows its bare id');
  assert.match(m.textContent, /Media/); assert.match(r.textContent, /Recipe/);
  assert.match(m.key('report-3').textContent, /^Copyright \u00b7 Open \u00b7 2026-12-20 10:00/); assert.match(m.textContent, /\u201cmy song\u201d/);
  assert.match(r.key('report-2').textContent, /^Harassment/);
  assert.equal(gone.key('hidden').textContent, 'Hidden now'); assert.equal(r.key('hidden').textContent, 'Shown now');
});

test('reports: the filters ask the server for open, kept, taken down and all', async () => {
  const { ui, db } = screens();
  const p = page(await ui.reportsView());
  for (const v of ['kept', 'taken_down', 'all', 'open']) await p.key(`filter-${v}`).click();
  assert.deepEqual(called(db, 'admin_community_reports_list').map(c => c[1].p_status), ['open', 'kept', 'taken_down', null, 'open']);
  assert.equal(p.key('filter-open').getAttribute('aria-pressed'), 'true');
});

test('reports: Keep decides keep and redraws; Take down asks first, does nothing on No, and decides take_down on Yes', async () => {
  let answer = false;
  const { ui, db, asked } = screens({ confirm: () => answer });
  const p = page(await ui.reportsView());
  const before = called(db, 'admin_community_reports_list').length;
  await p.key(`keep-recipe-${RECIPE.id}`).click();
  assert.deepEqual(called(db, 'admin_community_item_decide').at(-1)[1], { p_item_kind: 'recipe', p_item_id: RECIPE.id, p_decision: 'keep' });
  assert.equal(called(db, 'admin_community_reports_list').length, before + 1, 'redrawn after the call');
  assert.equal(asked.length, 0, 'Keep does not ask');
  assert.equal(p.key('message').textContent, 'Kept: the item is shown again.');
  await page([p]).key('take_down-recipe-gone-recipe').click();
  assert.equal(asked.length, 1); assert.match(asked[0], /^Take down \u201cgone-recipe\u201d\?/);
  assert.equal(called(db, 'admin_community_item_decide').length, 1, 'No: nothing is decided');
  answer = true;
  await p.key('take_down-recipe-gone-recipe').click();
  assert.deepEqual(called(db, 'admin_community_item_decide').at(-1)[1], { p_item_kind: 'recipe', p_item_id: 'gone-recipe', p_decision: 'take_down' });
});

test('reports: a held copyright case refuses Keep and Take down, and the server\u2019s sentence is shown as is (then the list is redrawn)', async () => {
  const { ui, db } = screens();
  const p = page(await ui.reportsView());
  const n = called(db, 'admin_community_reports_list').length;
  for (const b of [`keep-media-${MEDIA.id}`, `take_down-media-${MEDIA.id}`]) {
    await p.key(b).click();
    assert.ok(visible(p.key('refusal')));
    assert.equal(p.key('refusal').textContent, 'This item is held on a copyright notice: decide it in its copyright case (restore after a counter-notice, or take down).');
    assert.ok(p.key('message').hidden, 'no success line beside a refusal');
  }
  assert.equal(called(db, 'admin_community_reports_list').length, n + 2);
});

test('copyright: the draft line, the due list in words, restore dates marked earliest possible, and the owner counts', async () => {
  const { ui } = screens();
  const p = page(await ui.copyrightView());
  assert.equal(p.key('draft').textContent, A.WORDS.draft);
  assert.equal(p.key('state-7').textContent, 'Restore now: the restore-from day has come.');
  assert.equal(p.key('dates-7').textContent, 'Restore from 2026-12-17, restore by 2026-12-23 (earliest possible)');
  assert.match(p.key('dates-note').textContent, /EARLIEST possible days: weekends are skipped, but holidays are not counted yet\./);
  assert.match(p.key('case-7').textContent, new RegExp(MEDIA.item.title));
  assert.match(p.key('owner-unknown').textContent, /^Owner unknown 1 taken down \(1 from complete notices\) \u00b7 Below the limit \(3\)\.$/);
  for (const s of Object.keys(A.CASE_STATE)) assert.ok(A.CASE_STATE[s].length > 10, s);
});

test('copyright: Restore and Take down show the server\u2019s refusal as is; Take down asks first; Record sends the day', async () => {
  let answer = false;
  const { ui, db, asked } = screens({ confirm: () => answer });
  const p = page(await ui.copyrightView());
  await p.key('restore-7').click();
  assert.equal(p.key('refusal').textContent, 'The counter-notice came on 2026-12-03: the item can return from 2026-12-17 (business day 10).');
  await p.key('take-down-7').click();
  assert.equal(asked.length, 1); assert.equal(called(db, 'admin_community_copyright_take_down').length, 0, 'No: nothing is taken down');
  answer = true;
  await p.key('take-down-7').click();
  assert.equal(p.key('refusal').textContent, 'A counter-notice is recorded and no court action: the item returns from business day 10 (the restore), it is not taken down.');
  await p.key('record-7').click();
  assert.equal(p.key('refusal').textContent, 'Give the day it happened.');
  assert.equal(called(db, 'admin_community_copyright_record').length, 0);
  p.key('record-what-7').value = 'uploader_told'; p.key('record-on-7').value = '2026-12-04';
  await p.key('record-7').click();
  assert.deepEqual(called(db, 'admin_community_copyright_record').at(-1)[1], { p_case_id: 7, p_what: 'uploader_told', p_on: '2026-12-04', p_why: null });
  assert.equal(p.key('message').textContent, 'Recorded.'); assert.ok(p.key('refusal').hidden);
});

test('copyright: the hold form checks the two must-haves, sends every field, and shows a refusal as is', async () => {
  const { ui, db } = screens();
  const p = page(await ui.copyrightView());
  await p.key('hold').click();
  assert.equal(p.key('refusal').textContent, A.WORDS.needItem);
  p.key('hold-kind').value = 'media'; p.key('hold-id').value = ' x1 ';
  await p.key('hold').click();
  assert.equal(p.key('refusal').textContent, A.WORDS.needNotice);
  p.key('hold-notice').value = '2026-12-01'; p.key('hold-complete').value = 'no'; p.key('hold-report').value = '3'; p.key('hold-owner').value = ' 00000000-0000-0000-0000-000000000002 '; p.key('hold-why').value = 'email notice';
  await p.key('hold').click();
  assert.deepEqual(called(db, 'admin_community_copyright_hold').at(-1)[1], { p_item_kind: 'media', p_item_id: 'x1', p_notice_on: '2026-12-01', p_notice_complete: false, p_report_id: 3,
    p_owner_id: '00000000-0000-0000-0000-000000000002', p_why: 'email notice' });
  assert.equal(p.key('message').textContent, A.WORDS.held);
  p.key('hold-id').value = 'twice'; p.key('hold-notice').value = '2026-12-01';
  await p.key('hold').click();
  assert.equal(p.key('refusal').textContent, 'This item already has an open copyright case.');
});

test('a load the server refuses shows its sentence on both screens and draws no row', async () => {
  const refuse = async () => ({ data: null, error: { message: 'Only an admin can do this.', code: '42501' } });
  const ui = A.create({ h, data: loadData(refuse), titles: async () => COMMUNITY, confirm: () => true });
  for (const view of [ui.reportsView, ui.copyrightView]) {
    const p = page(await view());
    assert.ok(visible(p.key('refusal')));
    assert.equal(p.key('refusal').textContent, 'Only an admin can do this.');
    assert.deepEqual([...p.keys('item-'), ...p.keys('case-')], []);
  }
});

test('a refusal is never replaced by a generic line: long, dated or code-like server sentences come through unchanged; only an empty one gets ours', () => {
  for (const s of ['The counter-notice came on 2026-12-03: the item can return from 2026-12-17 (business day 10).', 'x'.repeat(400), 'permission denied for function admin_community_copyright_due'])
    assert.equal(A.refusal(new Error(s)), s);
  assert.equal(A.refusal(new Error('')), A.WORDS.refusedEmpty); assert.equal(A.refusal(null), A.WORDS.refusedEmpty);
});

test('the file writes text only (no innerHTML, no eval) and is plain ASCII', () => {
  const src = read('assets/app-community-admin.js');
  assert.ok(!/innerHTML|outerHTML|insertAdjacentHTML|eval\(|new Function/.test(src));
  assert.ok(![...src].some(c => c.charCodeAt(0) > 127));
});
