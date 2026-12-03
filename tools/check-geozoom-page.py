"""The Geo Zoom 'Coming soon' page (WEB 12-02, Ryan's order) in playwright's own Chromium, mock mode, LOCAL server only (127.0.0.1), desktop and phone: Geo Zoom is in the Coming soon menu and is NOT a top-bar entry,
its page shows the tag, the heading, the payoff line, the three lines, the price line, the teaser and its exact label, there is NO sign-up button (the mock server does not name the id), the teaser runs through its
steps (national film, tap, county list, zoom, rebuilt county) and loops, a reduced-motion still does not move, a hidden tab freezes it and leaving the page removes it; nothing scrolls sideways; tap targets are at least 44 px; no page errors. Writes screenshots.

    python tools/check-geozoom-page.py [outdir]        (default: a geozoom-shots folder under TEMP, never another session's folder)
"""
import http.server
import os
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get('TEMP') or os.environ.get('TMP') or '.') / 'geozoom-shots'
LINE = 'Watch the nation. Then see your own county.'
LINES = ['National data films with county data get a “See this for your county?” button.', 'Pick your county and the film rebuilds around it.', 'Same story, same data, drawn for where you live.']
PRICE = 'Included with a Ryagram subscription.'
LABEL = 'Illustration: Geo Zoom is coming soon.'
SC = "document.querySelector('.sgz').dataset"


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(ROOT), **k)

        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header('Cache-Control', 'no-store')
            super().end_headers()
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ok = True

    def check(cond, what):
        nonlocal ok
        print(('  ok   ' if cond else '  FAIL ') + what)
        ok = ok and bool(cond)

    def open_page(b, opts, scheme='dark', reduced=False, errs=None):
        ctx = b.new_context(color_scheme=scheme, reduced_motion='reduce' if reduced else 'no-preference', **opts)
        p = ctx.new_page()
        p.on('pageerror', lambda e: errs.append(str(e)))
        p.on('console', lambda m: errs.append(m.text) if m.type == 'error' and 'ERR_' not in m.text and 'fonts.g' not in m.text else None)
        p.goto(f'{base}/app/?mock&aiconnected#/', wait_until='load')
        p.wait_for_selector('.dept-bar', timeout=20000)
        return ctx, p

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name, opts in (('desktop', dict(viewport={'width': 1280, 'height': 900})), ('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True))):
            for scheme in ('dark', 'light'):
                tag = f'{name} {scheme}'
                errs = []
                ctx, p = open_page(b, opts, scheme, False, errs)
                links = p.evaluate("[...document.querySelectorAll('.dept-bar a[href=\"#/d/geo_zoom\"]')].map(a => !!a.closest('.soon-group'))")
                check(len(links) >= 1 and all(links), f'{tag}: Geo Zoom is listed only inside the Coming soon menu, never as a top-bar entry ({links})')
                if p.locator('.dept-menu').is_visible():
                    p.locator('.dept-menu').click()
                elif p.locator('.soon-group summary').count():
                    p.locator('.soon-group summary').click()
                names = [i.split(chr(10))[0] for i in p.locator('.soon-group ul li').all_inner_texts()]
                check([x.split(' ')[0] for x in names].index('Geo') == [x.split(' ')[0] for x in names].index('Moments') + 1, f'{tag}: Geo Zoom is in the Coming soon menu right after Moments (Visual Director follows) ({names})')
                p.locator('.soon-group ul a', has_text='Geo Zoom').last.click()
                p.wait_for_selector('h1:has-text("Geo Zoom")', timeout=15000)
                main = p.inner_text('main')
                check('coming soon' in main.lower() and LINE in main, f'{tag}: the tag, the heading and the payoff line')
                check(all(t in main for t in LINES) and PRICE in main, f'{tag}: the three lines and the price line')
                check(LABEL in main and p.locator('.sgz').count() == 1 and p.locator('.sk').get_attribute('aria-label'), f'{tag}: the teaser, its region label and its exact label')
                check(p.locator('#soon-notify').count() == 0 and 'Nothing to sign up for yet' in main, f'{tag}: no sign-up button while the server has not announced the id, and the page says so')
                check(p.get_by_role('button').filter(has_text='Be first').count() == 0, f'{tag}: no Be first to try it button without the announcement')
                check(p.evaluate("document.querySelector('.sgz').getAttribute('aria-hidden') === 'true' && document.querySelector('.sk-sr').textContent.length > 100"), f'{tag}: the scene is aria-hidden and the description is there for a screen reader')
                p.wait_for_function(f"() => {SC}.cur === '2'", timeout=20000)
                check(p.evaluate("[...document.querySelectorAll('.sgz-opt')].map(e => e.textContent).join('|')") == 'Eastbrook County|Marlow County|Tillery County' and p.evaluate("getComputedStyle(document.querySelector('.sgz-pick')).opacity") != '0', f'{tag}: the county list is open with the three invented names')
                p.wait_for_function(f"() => {SC}.zoom === '1' && {SC}.county === '0'", timeout=20000)
                p.wait_for_timeout(800)
                if name == 'desktop' and scheme == 'dark':
                    p.locator('.sgz').screenshot(path=str(OUT / f'geozoom-{name}-{scheme}-zooming.png'))
                p.wait_for_function(f"() => {SC}.county === '1' && {SC}.line === '1'", timeout=20000)
                p.wait_for_timeout(2600)
                check(p.evaluate("document.querySelector('.sgz-tag').textContent") == 'Your county' and p.evaluate("getComputedStyle(document.querySelector('.sgz-tag')).opacity") == '1' and p.evaluate("getComputedStyle(document.querySelector('.sgz-cell')).opacity") == '1', f'{tag}: the film rebuilds: the county cells, the line and the Your county tag')
                check(p.evaluate("(() => { const m = document.querySelector('.sgz-marlow').getBoundingClientRect(), s = document.querySelector('.sgz-svg').getBoundingClientRect(); return m.width > s.width * 0.35 && m.left >= s.left && m.right <= s.left + s.width * 0.75; })()"), f'{tag}: the map has zoomed in on the county outline (it fills the map window)')
                if scheme == 'dark':
                    p.locator('.sgz').screenshot(path=str(OUT / f'geozoom-{name}-{scheme}-rebuilt.png'))
                p.wait_for_function(f"() => {SC}.run === '1' && {SC}.zoom === '0' && {SC}.county === '0'", timeout=20000)
                check(p.evaluate(f"{SC}.line") == '0', f'{tag}: the loop restarts from the national film')
                p.wait_for_timeout(1700)
                if scheme == 'dark':
                    p.locator('.sgz').screenshot(path=str(OUT / f'geozoom-{name}-{scheme}-national.png'))
                p.screenshot(path=str(OUT / f'geozoom-{name}-{scheme}.png'), full_page=True)
                small = p.evaluate("[...document.querySelectorAll('main a, main button, main summary, header a, header button')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 44 && e.getBoundingClientRect().height > 0).map(e => e.textContent.trim().slice(0, 20) + ':' + Math.round(e.getBoundingClientRect().height))")
                if name == 'phone':
                    check(not small, f'{tag}: tap targets are at least 44 px high ({small})')
                check(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'{tag}: nothing scrolls sideways')
                p.evaluate("Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
                a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(2500)
                check(a == p.evaluate(f"JSON.stringify({SC})"), f'{tag}: a hidden tab freezes the teaser')
                p.evaluate("location.hash = '#/d/games'"); p.wait_for_timeout(600)
                check(p.locator('.sgz').count() == 0, f'{tag}: leaving the page removes the teaser')
                check(not errs, f'{tag}: no page errors {errs[:1]}')
                ctx.close()
            errs = []
            ctx, p = open_page(b, opts, 'dark', True, errs)
            p.evaluate("location.hash = '#/d/geo_zoom'"); p.wait_for_selector('.sgz', timeout=15000); p.wait_for_timeout(1500)
            a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(3000)
            check(p.evaluate(f"{SC}.still") == '1' and a == p.evaluate(f"JSON.stringify({SC})") and p.evaluate(f"{SC}.county") == '1' and p.evaluate(f"{SC}.zoom") == '1', f'{name} reduced motion: one finished still of the zoomed county and nothing moves')
            p.locator('.sk').screenshot(path=str(OUT / f'geozoom-{name}-reduced-still.png'))
            check(not errs, f'{name} reduced motion: no page errors {errs[:1]}')
            ctx.close()
        b.close()
    srv.shutdown()
    print('ALL OK' if ok else 'SOME FAILED')
    sys.exit(0 if ok else 1)


main()
