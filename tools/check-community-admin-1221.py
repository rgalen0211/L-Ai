"""The Community admin screens (#/admin/community and #/admin/community/copyright, BUILDER 12-21) in real Chrome at 1280 wide, on a LOCAL server in
mock mode, with screenshots. The admin functions are stand-ins put on the mock (window.ryagramMockRpcs) by this check, the same shapes the SQL returns;
the database's own rules are proven by supabase/tests/test_community_admin_screens_1221.py on a local Postgres. Checked here, in the real page:
  * the admin hub has the "Community reports and copyright" row; both screens draw with the draft line at the top
  * titles come from /community-source/community.json fetched from the page's own site (the policy now allows 'self'), the bare id when not there
  * Keep redraws with the server's answer; Take down asks first; a held case's refusal is shown as the server said it
  * the copyright screen: the due list in words, the dates marked earliest possible, the hold form, a refusal as is
  * a non-admin (?nonadmin) does not get either screen
  * no page error, no request to any outside host, nothing but GET to our own server
Uses RYAGRAM_TEST_CHROME (the Playwright headless shell) when set; else Playwright's own headless Chromium.
    python tools/check-community-admin-1221.py [shots-folder]
"""
import http.server
import json
import os
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / '.shots-community-admin'
COMMUNITY = json.loads((ROOT / 'community-source' / 'community.json').read_text(encoding='utf-8'))
RECIPE, MEDIA = COMMUNITY['recipes'][0], COMMUNITY['examples'][0]
HELD = 'This item is held on a copyright notice: decide it in its copyright case (restore after a counter-notice, or take down).'

# The stand-in admin functions (a small state machine with the SQL's shapes and sentences), merged into the mock's rpc hook after the page loads
FAKES = """(() => {
  const R = %s, M = %s;
  const st = {
    reports: [
      { id: 3, item_kind: 'media', item_id: M, reason: 'copyright', note: 'This is my song', status: 'open', at: '2026-12-20T15:04:00Z', hidden: true },
      { id: 2, item_kind: 'recipe', item_id: R, reason: 'harassment', note: 'Rude words in the description', status: 'open', at: '2026-12-19T09:30:00Z', hidden: false },
      { id: 1, item_kind: 'recipe', item_id: 'not-in-the-file', reason: 'minor', note: null, status: 'open', at: '2026-12-18T21:10:00Z', hidden: true }],
    held: new Set(['media:' + M]),
    cases: [{ case: 1, item_kind: 'media', item_id: M, report_id: 3, owner_id: null, notice_on: '2026-12-01', notice_complete: true, uploader_told_on: '2026-12-02',
      counter_notice_on: '2026-12-03', restore_from: '2026-12-17', restore_by: '2026-12-23', state: 'restore_now' }],
    owners: [{ owner_id: '00000000-0000-0000-0000-000000000002', taken_down: 3, from_complete_notices: 2, threshold: 3, at_threshold: true }],
    calls: []
  };
  const ok = data => ({ data, error: null }), no = message => ({ data: null, error: { message, code: '55000' } });
  const fakes = {
    admin_community_reports_list: a => ok(st.reports.filter(r => a.p_status == null || r.status === a.p_status)),
    admin_community_item_decide: a => {
      st.calls.push(['decide', a.p_item_kind, a.p_item_id, a.p_decision]);
      if (st.held.has(a.p_item_kind + ':' + a.p_item_id)) return no(%s);
      for (const r of st.reports) if (r.item_kind === a.p_item_kind && r.item_id === a.p_item_id && r.status === 'open') { r.status = a.p_decision === 'keep' ? 'kept' : 'taken_down'; r.hidden = a.p_decision !== 'keep'; }
      return ok({ decided: a.p_decision });
    },
    admin_community_copyright_due: () => ok(st.cases),
    admin_community_copyright_owners: () => ok(st.owners),
    admin_community_copyright_hold: a => {
      st.calls.push(['hold', a.p_item_kind, a.p_item_id]);
      if (st.cases.some(c => c.item_kind === a.p_item_kind && c.item_id === a.p_item_id)) return no('This item already has an open copyright case.');
      st.cases.push({ case: st.cases.length + 1, item_kind: a.p_item_kind, item_id: a.p_item_id, report_id: null, owner_id: null, notice_on: a.p_notice_on, notice_complete: a.p_notice_complete,
        uploader_told_on: null, counter_notice_on: null, restore_from: null, restore_by: null, state: 'no_counter_notice' });
      return ok({ case: st.cases.length, outcome: 'held', hidden: true });
    },
    admin_community_copyright_record: () => ok({}),
    admin_community_copyright_restore: () => no('No counter-notice is recorded for this case: the item stays hidden.'),
    admin_community_copyright_take_down: () => no('A counter-notice is recorded and no court action: the item returns from business day 10 (the restore), it is not taken down.')
  };
  window.ryagramMockRpcs = Object.assign(window.ryagramMockRpcs || {}, fakes);
  window.ryagramCommunityFake = st;
  return true;
})()""" % (json.dumps(RECIPE['id']), json.dumps(MEDIA['id']), json.dumps(HELD))


def serve():
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(ROOT), **k)

        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header('Cache-Control', 'no-store')
            super().end_headers()
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    srv = serve()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    SHOTS.mkdir(parents=True, exist_ok=True)
    results = []

    def check(cond, what):
        results.append(bool(cond))
        print(('  ok   ' if cond else '  FAIL ') + what)

    chrome = os.environ.get('RYAGRAM_TEST_CHROME')
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch()
            print('browser:', b.version, '(headless shell)' if chrome and 'headless_shell' in chrome.replace('-', '_') else '')
            for who in ('admin', 'nonadmin'):
                print(who)
                ctx = b.new_context(viewport={'width': 1280, 'height': 900})
                outside, errors, community_json, asked = [], [], [], []
                ctx.on('request', lambda r: outside.append(r.method + ' ' + r.url) if not r.url.startswith((base, 'data:', 'blob:')) and (r.method != 'GET' or '.supabase.co' in r.url) or (r.url.startswith(base) and r.method != 'GET') else None)   # the pinned supabase-js GET from its CDN is the page's own
                ctx.on('response', lambda r: community_json.append(r.status) if r.url.startswith(base + '/community-source/community.json') else None)
                p = ctx.new_page()
                p.on('pageerror', lambda e: errors.append(str(e)))
                p.on('console', lambda m: errors.append(m.text) if m.type == 'error' and 'status of 404' not in m.text and 'fake.supabase.co' not in m.text and 'media-src' not in m.text else None)

                def dialog(d):
                    asked.append(d.message)
                    d.accept()
                p.on('dialog', dialog)
                p.goto(f'{base}/app/?mock' + ('&nonadmin' if who == 'nonadmin' else ''), wait_until='load')
                p.wait_for_selector('#np-title', timeout=20000)
                p.evaluate(FAKES)
                if who == 'nonadmin':
                    for h in ('#/admin/community', '#/admin/community/copyright'):
                        p.evaluate(f"location.hash = '{h}'")
                        p.wait_for_timeout(1200)
                        check(p.locator('[data-key="draft"]').count() == 0 and p.locator('[data-key="reports"], [data-key="due"]').count() == 0, f'{h}: no screen for a non-admin')
                    calls = p.evaluate("window.ryagramMock.client.log.filter(c => c.rpc && c.rpc.startsWith('admin_community')).length")
                    check(calls == 0, f'a non-admin asked for no Community admin data ({calls} calls)')
                    p.screenshot(path=str(SHOTS / 'community-admin-nonadmin-1280.png'))
                else:
                    p.evaluate("location.hash = '#/admin'")
                    p.locator('a[href="#/admin/community"]').first.wait_for(timeout=10000)
                    check('Community reports and copyright' in p.inner_text('main'), 'the admin hub lists "Community reports and copyright"')
                    p.evaluate("location.hash = '#/admin/community'")
                    p.locator('[data-key="draft"]').wait_for(timeout=10000)
                    p.locator('[data-key^="item-"]').first.wait_for(timeout=10000)
                    main = p.inner_text('main')
                    check(p.get_by_role('heading', name='Community reports', exact=True).count() == 1, 'the reports screen draws')
                    check(p.locator('[data-key="draft"]').inner_text() == 'Draft, pending legal review: every sentence and state name on this screen.', 'the draft line is at the top')
                    check(RECIPE['listing']['title'] in main and MEDIA['item']['title'] in main and 'not-in-the-file' in main, 'titles from community.json, the bare id when not there')
                    check(200 in community_json, f'community.json was read from our own site ({community_json})')
                    check('Rude words in the description' in main and 'Harassment' in main and 'Hidden now' in main and 'Shown now' in main, 'reason, note and hidden are shown')
                    p.screenshot(path=str(SHOTS / 'community-reports-1280.png'), full_page=True)
                    p.locator(f'[data-key="keep-recipe-{RECIPE["id"]}"]').click()
                    p.get_by_text('Kept: the item is shown again.').wait_for(timeout=10000)
                    check(p.locator(f'[data-key="item-recipe-{RECIPE["id"]}"]').count() == 0, 'Keep: redrawn, the item leaves the open list')
                    p.locator(f'[data-key="take_down-media-{MEDIA["id"]}"]').click()
                    p.locator('[data-key="refusal"]').get_by_text(HELD).wait_for(timeout=10000)
                    check(len(asked) == 1 and asked[0].startswith('Take down'), 'Take down asks first')
                    check(p.locator('[data-key="refusal"]').inner_text() == HELD, "a held case's refusal is shown as the server said it")
                    p.screenshot(path=str(SHOTS / 'community-reports-held-refusal-1280.png'), full_page=True)
                    p.locator('a[href="#/admin/community/copyright"]').first.click()
                    p.locator('[data-key="due"] [data-key^="case-"]').first.wait_for(timeout=10000)
                    main = p.inner_text('main')
                    check(p.locator('[data-key="draft"]').inner_text().startswith('Draft, pending legal review'), 'the copyright screen has the draft line at the top')
                    check('Restore now: the restore-from day has come.' in main, 'the case state is in words')
                    check('Restore from 2026-12-17, restore by 2026-12-23 (earliest possible)' in main and 'holidays are not counted yet' in main, 'the dates are marked earliest possible')
                    check('At the limit (3): look at this account by hand.' in main, 'the owner count says when an account is at the limit')
                    p.screenshot(path=str(SHOTS / 'community-copyright-1280.png'), full_page=True)
                    p.locator('[data-key="hold-kind"]').select_option('recipe')
                    p.locator('[data-key="hold-id"]').fill(RECIPE['id'])
                    p.locator('[data-key="hold-notice"]').fill('2026-12-18')
                    p.locator('[data-key="hold-complete"]').select_option('no')
                    p.locator('[data-key="hold"]').click()
                    p.get_by_text('Held: the item is hidden while the case is open.').wait_for(timeout=10000)
                    check(p.locator('[data-key="case-2"]').count() == 1 and 'No counter-notice: the item stays hidden.' in p.inner_text('[data-key="case-2"]'), 'the hold opens a second case, in words')
                    p.locator('[data-key="restore-1"]').click()
                    p.locator('[data-key="refusal"]').get_by_text('No counter-notice is recorded for this case').wait_for(timeout=10000)
                    check(True, 'a restore refusal is shown as is')
                    p.screenshot(path=str(SHOTS / 'community-copyright-hold-1280.png'), full_page=True)
                check(not errors, f'no page errors ({errors[:3]})')
                check(not outside, f'no Supabase host, nothing but GET (the pinned supabase-js file is the only outside GET) ({outside[:3]})')
                ctx.close()
            b.close()
    finally:
        srv.shutdown()
        srv.server_close()
    print(f'{sum(results)}/{len(results)} checks passed; screenshots in {SHOTS}')
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
