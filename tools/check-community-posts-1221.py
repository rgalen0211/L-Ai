"""Community version 1 in real Chrome at 1280 wide (BUILDER 12-21): the admin Posts tab (#/admin/community/posts) and "Post to Community" on a published film,
on a LOCAL server in mock mode, with screenshots. The server functions are stand-ins put on the mock by this check (the SQL's shapes and sentences); the
database's own rules are proven by supabase/tests/test_community_posts_1221.py and test_community_admin_screens_1221.py on a local Postgres.
Uses RYAGRAM_TEST_CHROME (the Playwright headless shell) when set; else Playwright's own headless Chromium.
    python tools/check-community-posts-1221.py [shots-folder]
"""
import importlib.util
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / '.shots-community-posts'
spec = importlib.util.spec_from_file_location('admin_check', ROOT / 'tools' / 'check-community-admin-1221.py')
admin_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(admin_check)                                        # its local server only
CAP = 'Community takes films up to 1080p, 120 seconds and 50 MB. Make a shorter or smaller version of this film to post it.'
FAKES = """(() => {
  const ok = data => ({ data, error: null }), no = message => ({ data: null, error: { message, code: '42501' } });
  const OWNER = '00000000-0000-0000-0000-0000000000a2';
  const row = (id, kind, title, status, at, more) => ({ id, kind, item_kind: kind === 'recipe' ? 'recipe' : 'media', owner_id: OWNER, handle: 'ann-makes', title, summary: 'Finds the moments people say hello.',
    status, review: [], at, status_at: at, status_why: null, youtube_id: null, seed: false, hidden: false, ...more });
  const st = { open: false, seeded: new Set(), names: new Set(), film: ['refuse', 'ok'], calls: [], posts: [
    row('pPUBLIC', 'recipe', 'Quiet hellos', 'public', '2026-12-21T12:00:00Z'),
    row('pWAIT', 'recipe', 'Hellos from Big Town', 'waiting_review', '2026-12-20T09:00:00Z', { review: [{ field: 'summary', rule: 'review_names' }] }),
    row('pHELD', 'film', 'Rivers by year', 'hidden_by_admin', '2026-12-19T09:00:00Z', { hidden: true, status_why: 'checking the source' })] };
  const fakes = {
    admin_community_posts: a => ok(st.posts.filter(p => !a.p_status || p.status === a.p_status)),
    admin_community_post_set: a => { st.calls.push(['set', a.p_id, a.p_status, a.p_why]); const p = st.posts.find(x => x.id === a.p_id);
      if (a.p_status === 'public' && p.hidden) return no('This post is hidden by a report or a copyright case: decide it there.');
      p.status = a.p_status; p.status_why = a.p_why; return ok({ id: p.id, status: p.status }); },
    my_community_posts: () => ok({ profile: null, posting_open: st.open, posts: [] }),
    admin_community_posting_set: a => { st.open = a.p_open; return ok({ posting_open: st.open }); },
    admin_community_blocked_name: a => { if (a.p_add) st.names.add(a.p_name); else st.names.delete(a.p_name); return ok({ names: st.names.size }); },
    admin_community_seed: a => { let added = 0, skipped = 0; st.calls.push(['seed', a.p_items.length, a.p_items[0].kind, a.p_items[0].key]);
      for (const i of a.p_items) { const k = i.kind + ':' + i.key; if (st.seeded.has(k)) skipped++; else { st.seeded.add(k); added++; } } return ok({ added, skipped, waiting_review: 0 }); },
    admin_community_copyright_due: () => ok([]), admin_community_copyright_owners: () => ok([]),
    my_community_post_film: a => { st.calls.push(['film', a.p_version]); return st.film.shift() === 'ok' ? ok({ id: 'pFILM', status: 'public', review: [] }) : no(%r); }
  };
  window.ryagramMockRpcs = Object.assign(window.ryagramMockRpcs || {}, fakes);
  window.ryagramPostsFake = st;
  const db = window.ryagramMock.client.db, v = db.versions[0];
  v.state = 'complete';
  db.film_pages.push({ version_id: v.id, owner_id: 'mock-user', slug: 'abcdefghijklmnopqrstuv', title: 'Obesity and fast food', published: true, published_at: '2026-12-21T10:00:00Z' });
  return v.id;
})()""" % CAP


def main():
    srv = admin_check.serve()
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    SHOTS.mkdir(parents=True, exist_ok=True)
    results, asked, errors, outside, seed_reads = [], [], [], [], []

    def check(cond, what):
        results.append(bool(cond))
        print(('  ok   ' if cond else '  FAIL ') + what)
    chrome = os.environ.get('RYAGRAM_TEST_CHROME')
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch()
            print('browser:', b.version)

            def open_page(query):
                p = b.new_context(viewport={'width': 1280, 'height': 900}).new_page()
                p.on('pageerror', lambda e: errors.append(str(e)))
                p.on('dialog', lambda d: (asked.append(d.message), d.accept()))
                p.on('request', lambda r: outside.append(r.method + ' ' + r.url) if (r.url.startswith(base) and r.method != 'GET') or '.supabase.co' in r.url else None)
                p.on('response', lambda r: seed_reads.append(r.status) if r.url.startswith(base + '/community-source/community-seed-1221.json') else None)
                p.goto(f'{base}/app/?mock{query}', wait_until='load')
                p.wait_for_selector('#np-title', timeout=20000)
                return p, p.evaluate(FAKES)

            p, _ = open_page('&nonadmin')
            p.evaluate("location.hash = '#/admin/community/posts'")
            p.wait_for_timeout(1200)
            check(p.locator('[data-key="posts"]').count() == 0 and p.evaluate("window.ryagramMock.client.log.filter(c => (c.rpc || '').startsWith('admin_community')).length") == 0,
                  'a non-admin gets no Posts tab and asks for no data')

            p, version = open_page('')

            def key(k):
                return p.locator(f'[data-key="{k}"]')

            def said(k, text):
                key(k).get_by_text(text).wait_for(timeout=10000)
                check(key(k).inner_text() == text, f'{k}: {text}')
            p.evaluate("location.hash = '#/admin/community'")
            p.locator('a[href="#/admin/community/posts"]').first.click()
            key('post-pWAIT').wait_for(timeout=10000)
            check(p.locator('[data-key="posts"] li').first.get_attribute('data-key') == 'post-pWAIT', 'the waiting post is first, though not the newest')
            check(key('draft').inner_text().startswith('Draft, pending legal review'), 'the draft line is at the top')
            check(key('posting-state').inner_text() == 'Posting is CLOSED: only Ryagram posts.', 'the posting state shows')
            check(p.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'no sideways scroll at 1280')
            p.screenshot(path=str(SHOTS / 'community-posts-1280.png'), full_page=True)
            key('approve-pWAIT').click()
            said('message', 'Approved: the post is on Community.')
            check(len(asked) == 1 and asked[0].startswith('Approve'), 'Approve asks first')
            key('hide-pPUBLIC').click()
            said('refusal', 'Say why it is hidden first.')
            key('hide-why-pPUBLIC').fill('off topic')
            key('hide-pPUBLIC').click()
            said('message', 'Hidden: the post is off Community.')
            key('show-pHELD').click()
            said('refusal', 'This post is hidden by a report or a copyright case: decide it there.')
            p.screenshot(path=str(SHOTS / 'community-posts-refusal-1280.png'), full_page=True)
            key('seed').click()
            said('message', 'Added 8, skipped 0 already there, 0 waiting for review.')
            key('seed').click()
            said('message', 'Added 0, skipped 8 already there, 0 waiting for review.')
            check(200 in seed_reads or 304 in seed_reads, f'the seed file was read from our own site ({seed_reads})')
            key('video-link').fill('https://www.youtube.com/shorts/Ab3_dEfGhIj')
            key('video-title').fill('Bridges by decade')
            key('video-credit').fill('Made by Ryagram. Data: an invented source.')
            key('video-summary').fill('Every bridge,\ndecade by decade.')
            check(key('video-summary-count').inner_text() == '31\u00a0/\u00a0300', 'the summary is counted as typed')
            check(key('video-credit-count').inner_text() == '42\u00a0/\u00a0200', 'the credit is counted as typed')
            key('video-add').click()
            said('video-result', 'Added 1, skipped 0 already there, 0 waiting for review.')
            check(key('video-link').input_value() == '' and key('video-summary-count').inner_text() == '0\u00a0/\u00a0300', 'the form is cleared, the count starts over')
            check(p.evaluate('window.ryagramPostsFake.calls.at(-1)') == ['seed', 1, 'video', 'Ab3_dEfGhIj'], 'the Short became its 11-character id')
            key('blocked-name').fill('Zorblax Chronicles')
            key('blocked-add').click()
            said('message', 'Done. 1 name is blocked.')
            key('posting-open').click()
            said('message', 'Posting is open.')
            check('DMCA agent is registered' in asked[-1], 'Open posting asks first and names the DMCA agent')
            check(key('posting-state').inner_text() == 'Posting is OPEN: people with a profile can post.', 'the state is read again')
            p.screenshot(path=str(SHOTS / 'community-posts-after-1280.png'), full_page=True)
            key('to-hold-pHELD').click()
            key('hold-owner').wait_for(timeout=10000)
            check((key('hold-kind').input_value(), key('hold-id').input_value(), key('hold-owner').input_value()) == ('media', 'pHELD', '00000000-0000-0000-0000-0000000000a2'),
                  "the hold form has the post's kind, id and owner")
            p.screenshot(path=str(SHOTS / 'community-hold-filled-1280.png'), full_page=True)

            p.evaluate(f"location.hash = '#/v/{version}'")
            key('community-post').wait_for(timeout=15000)
            key('community-post').click()
            key('community-block').get_by_text(CAP).wait_for(timeout=10000)
            check(key('community-block').locator('.app-error').inner_text() == CAP, "a refusal is the server's sentence as is")
            check(asked[-1].startswith('Post this film to Community?'), 'posting asks first')
            key('community-block').screenshot(path=str(SHOTS / 'post-to-community-refused-1280.png'))
            key('community-post').click()
            said('community-note', 'Posted to Community.')
            check(p.evaluate('window.ryagramPostsFake.calls.at(-1)') == ['film', version], "the film's own version was sent")
            p.locator('.share-panel').scroll_into_view_if_needed()
            p.screenshot(path=str(SHOTS / 'post-to-community-1280.png'))
            check(not errors, f'no page errors ({errors[:3]})')
            check(not outside, f'no Supabase host, nothing but GET ({outside[:3]})')
            b.close()
    finally:
        srv.shutdown()
        srv.server_close()
    print(f'{sum(results)}/{len(results)} checks passed; screenshots in {SHOTS}')
    return 0 if all(results) else 1


if __name__ == '__main__':
    sys.exit(main())
