"""Describe your film (#/describe, GAMES 12-06, Ryan's 12:41 redesign), real Chrome, mock mode, LOCAL server only, at PHONE width (390 x 844, touch)
and at desktop width: the home's Start card opens it; the tutorial is a small link; a typed description, a county pick, a state and a year find the
county permits data with why and what it does not cover; Use this data opens the builder on its Review with the note; Ryan's own test sentence gets
"Ryagram doesn't have this data yet." with the asks answered and the closest labelled; every control 44 px or more on the phone, no sideways scroll,
no page errors. Writes screenshots. Not part of the node suite.

    python tools/check-describe-film.py [outdir]        (default: describe-film-shots in the system temp folder)
"""
import http.server
import socketserver
import sys
import tempfile
import threading
import urllib.parse
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / 'describe-film-shots'
RYAN = 'every murder, per county, 1 dot = 20 murders, all recorded U.S. history, 0.25 s per dot, by time of death'

BIG = r"""() => {
  const out = [];
  const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && !el.closest('[hidden],[aria-hidden=true]'); };
  for (const el of document.querySelectorAll('main button, main select, main textarea, main input, main a.button, main label.describe-place')) {
    if (!vis(el) || el.id === 'mock-outcome' || el.type === 'radio') continue;
    if (el.getBoundingClientRect().height < 43.5) out.push(el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + ':' + (el.textContent || el.value || '').trim().slice(0, 24) + ' ' + Math.round(el.getBoundingClientRect().height));
  }
  return out;
}"""


def serve():
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(ROOT), **k)

        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header('Cache-Control', 'no-store')
            super().end_headers()
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)          # its own port (11-06)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_address[1]}'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    srv, base = serve()
    ok = True

    def check(cond, what):
        nonlocal ok
        print(('  ok   ' if cond else '  FAIL ') + what)
        ok = ok and bool(cond)

    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel='chrome')
            try:
                for label, kw in [('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)),
                                  ('desktop', dict(viewport={'width': 1280, 'height': 900}))]:
                    print(f'-- {label}')
                    ctx = b.new_context(**kw)
                    p = ctx.new_page()
                    errors = []
                    p.on('pageerror', lambda e: errors.append(str(e)))
                    p.goto(f'{base}/app/?mock#/', wait_until='load')
                    p.wait_for_selector('#first-film', timeout=20000)
                    check(p.get_attribute('#first-film', 'href') == '#/build' and p.inner_text('#first-film').strip() == 'Describe your film', 'the Start card opens Describe your film')
                    p.goto(f'{base}/app/?mock#/describe', wait_until='load')          # the standalone form (the Review's Back to data, shared results addresses); the Start card opens the one start screen, walked below
                    p.wait_for_selector('h1:has-text("Describe your film")', timeout=15000)
                    check(p.locator('a.describe-learn[href="#/build"]').count() == 1, 'the tutorial is a small "Learn how (tutorial)" link')
                    check(p.locator('input[name="dsc-place"][value="city"]').is_disabled(), 'a city is greyed (not yet)')
                    check(p.locator('#dsc-state').is_hidden(), 'no state list for the whole country')
                    if label == 'phone':
                        small = p.evaluate(BIG)
                        check(not small, f'every control 44 px or more {small}')
                    check(not p.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'no sideways scroll (form)')
                    p.screenshot(path=str(OUT / f'{label}-1-form.png'), full_page=True)
                    p.fill('#dsc-text', 'new homes built in my county since 2000')
                    p.check('input[name="dsc-place"][value="county"]')
                    check(p.locator('#dsc-state').is_visible(), 'the state list shows for counties in a state')
                    p.select_option('#dsc-state', 'Texas')
                    p.fill('#dsc-from', '2000')
                    p.click('#dsc-find')
                    p.wait_for_selector('h1:has-text("Data that fits")', timeout=15000)
                    first = p.locator('[data-ds]').first
                    check(first.get_attribute('data-ds') == 'bps_county_permits', 'the county permits data is the first match')
                    t = first.inner_text()
                    check('Matched on:' in t and 'Source: U.S. Census Bureau' in t and 'Licence:' in t, 'the match says why, its source and its licence')
                    check(not p.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'no sideways scroll (results)')
                    p.screenshot(path=str(OUT / f'{label}-2-matches.png'), full_page=True)
                    p.click('[data-use="bps_county_permits"]')
                    p.wait_for_selector('[data-from-note]', timeout=15000)
                    note = p.inner_text('[data-from-note]')
                    check('From your description: "new homes built in my county since 2000".' in note and 'the map still shows the whole country' in note, f'the Review opens with the note: {note[:90]}')
                    check(p.locator('a.back:has-text("Back to data")').count() == 1, 'a back link to the matches')
                    p.screenshot(path=str(OUT / f'{label}-3-review.png'), full_page=True)
                    p.goto(f'{base}/app/?mock#/describe/results?' + urllib.parse.urlencode({'q': RYAN, 'place': 'county'}), wait_until='load')
                    p.wait_for_selector('h1.describe-none', timeout=15000)
                    check(p.inner_text('h1.describe-none').strip() == "Ryagram doesn't have this data yet.", "Ryan's sentence: the plain no")
                    body = p.inner_text('main')
                    check('Seconds per dot is not built yet' in body and 'not by time of day' in body, 'the asks are answered')
                    check('It is not the same thing.' in body, 'the closest is labelled not the same thing')
                    check(p.locator('[data-use]').count() == p.locator('a.button.secondary[data-use]').count(), 'the closest is never the main button')
                    check(not p.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'no sideways scroll (no match)')
                    p.screenshot(path=str(OUT / f'{label}-4-not-yet.png'), full_page=True)
                    # the ONE start screen inside the builder (Ryan 12-06 13:00)
                    p.goto(f'{base}/app/?mock#/build', wait_until='load')
                    p.evaluate("localStorage.removeItem(window.ryagramTutorialCard.key())")
                    p.reload(wait_until='load')
                    p.wait_for_selector('.describe-start', timeout=15000)
                    check(p.locator('main h1:visible').first.inner_text().strip() == 'Describe your film', 'the builder opens on the one start screen')
                    check(p.locator('[data-welcome]').is_visible() and p.locator('[data-tutorial-link]').is_hidden(), 'a new person sees the welcome card, not the small link')
                    check(p.locator('text=Ready-made films').count() == 0, 'no ready-made films on the start screen')
                    check(p.locator('[data-ds]').count() == 3, f'every dataset when nothing is typed ({p.locator("[data-ds]").count()})')
                    check(p.locator('[data-own-data]').count() == 1, 'Use my own data is on the screen')
                    if label == 'phone':
                        small = p.evaluate(BIG)
                        check(not small, f'start screen: every control 44 px or more {small}')
                    check(not p.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'no sideways scroll (start screen)')
                    p.screenshot(path=str(OUT / f'{label}-5-start.png'), full_page=True)
                    # Use my own data (uploads on in mock): name the film, then its page opens on Advanced with today's upload panel
                    check(p.get_attribute('a[data-own-data]', 'href') == '#/own-data', 'Use my own data is a link (uploads on in mock)')
                    p.click('a[data-own-data]')
                    p.wait_for_selector('main h1:visible:has-text("Use my own data")', timeout=15000)
                    check(p.locator('#od-title').count() == 1 and p.locator('label[for="od-title"]').inner_text().strip() == 'Name your film', 'it asks for the film\'s name first')
                    if label == 'phone':
                        small = p.evaluate(BIG)
                        check(not small, f'own data: every control 44 px or more {small}')
                    check(not p.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'no sideways scroll (own data)')
                    p.screenshot(path=str(OUT / f'{label}-5b-own-data.png'), full_page=True)
                    p.fill('#od-title', 'My county data')
                    p.click('form:has(#od-title) button[type="submit"]')
                    p.wait_for_function("/^#\\/v\\/[0-9a-f-]{36}\\?section=advanced$/.test(location.hash)", timeout=15000)
                    p.wait_for_selector('#upload-file', state='visible', timeout=15000)
                    check(p.locator('#upload-rights').count() == 1, 'the new film opens on Advanced: the file chooser and the rights tick are there')
                    check(p.locator('#advanced-panel[data-from-own]').count() == 1 and 'Add your spreadsheet here' in p.inner_text('#advanced-panel .form-note'), 'its lead says what the tab is for')
                    check('from=own' not in p.evaluate('location.hash'), 'the marker has left the address (a reload or a flip stays readable)')
                    here = p.evaluate('location.hash')          # the mock keeps its data in memory, so leave and come back by the address (a reload would forget the new film)
                    p.evaluate("location.hash = '#/'"); p.wait_for_selector('h1:has-text("Your projects")', timeout=15000)
                    p.evaluate("h => { location.hash = h }", here); p.wait_for_selector('#upload-file', state='visible', timeout=15000)
                    check(p.locator('#advanced-panel[data-from-own]').count() == 0, 'opened again from its address: Advanced, with today\'s lead')
                    p.screenshot(path=str(OUT / f'{label}-5c-upload.png'), full_page=False)
                    p.goto(f'{base}/app/?mock#/', wait_until='load'); p.goto(f'{base}/app/?mock#/build', wait_until='load')
                    p.wait_for_selector('.describe-start', timeout=15000)
                    p.fill('#dsc-text', 'homes built')
                    p.wait_for_function("document.querySelectorAll('[data-ds]').length === 1", timeout=5000)
                    check(p.locator('[data-ds]').first.get_attribute('data-ds') == 'bps_county_permits', 'typing filters the list live')
                    check('null' not in p.inner_text('.describe-start'), 'no stray "null" on the start screen (matches)')
                    p.click('[data-use="bps_county_permits"]')
                    p.wait_for_selector('[data-from-note]', timeout=15000)
                    check('From your description: "homes built".' in p.inner_text('[data-from-note]'), 'Use this data opens the Review with the note')
                    p.goto(f'{base}/app/?mock#/', wait_until='load')
                    p.goto(f'{base}/app/?mock#/build', wait_until='load')
                    p.reload(wait_until='load')
                    p.wait_for_selector('.describe-start', timeout=15000)
                    p.click('[data-welcome-dismiss]')
                    p.reload(wait_until='load')
                    p.wait_for_selector('.describe-start', timeout=15000)
                    check(p.locator('[data-welcome]').count() == 0 and p.locator('[data-tutorial-link]').is_visible(), 'after Not now: no card on reload, the small Tutorial link instead')
                    p.evaluate("localStorage.removeItem(window.ryagramTutorialCard.key())")
                    p.goto(f'{base}/app/?mock#/build/sample', wait_until='load')
                    p.wait_for_selector('.builder-steps', timeout=15000)
                    for _ in range(8):
                        if p.locator('[data-ready-link]').count():
                            break
                        nxt = p.locator('.builder-nav button.primary')
                        if not nxt.count() or nxt.first.is_disabled():
                            break
                        nxt.first.click()
                        p.wait_for_timeout(300)
                    check(p.locator('[data-ready-link]').count() == 1, 'the tutorial ends with a link to the ready-made films')
                    check(p.evaluate("localStorage.getItem(window.ryagramTutorialCard.key())") == 'done' and p.evaluate("window.ryagramTutorialCard.key()") == 'ryagram.tutorialCard:mock-user', 'finishing the tutorial marks it done, for this account')
                    p.click('[data-ready-link]')
                    p.wait_for_selector('text=Ready-made films', timeout=15000)
                    check(p.locator('.describe-start').count() == 0, 'the ready-made films screen, reached from the tutorial only')
                    p.goto(f'{base}/app/?mock#/', wait_until='load'); p.goto(f'{base}/app/?mock#/build', wait_until='load'); p.reload(wait_until='load')
                    p.wait_for_selector('.describe-start', timeout=15000)
                    p.fill('#dsc-text', 'volcano eruptions')
                    p.wait_for_selector('.describe-start .describe-none', timeout=5000)
                    check('null' not in p.inner_text('.describe-start'), 'no stray "null" on the start screen (no match)')
                    check(not errors, f'no page errors {errors[:3]}')
                    ctx.close()
            finally:
                b.close()
    finally:
        srv.shutdown()
    print('PASS' if ok else 'FAIL', '- screenshots in', OUT)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
