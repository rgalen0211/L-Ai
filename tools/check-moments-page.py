"""The Moments 'Coming soon' page (WEB 12-02, Ryan's order) in playwright's own Chromium, mock mode, LOCAL server only (127.0.0.1), desktop and phone: Moments is in the Coming soon menu and is NOT a top-bar entry,
its page shows the tag, the heading, the payoff line, the three lines, the price line, the teaser and its exact label, there is NO sign-up button (the mock server does not name the id), the teaser runs through its
steps and loops, a reduced-motion still does not move, a hidden tab freezes it and leaving the page removes it; nothing scrolls sideways; tap targets are at least 44 px; no page errors. Writes screenshots.

    python tools/check-moments-page.py [outdir]        (default: a moments-shots folder under TEMP, never another session's folder)
"""
import http.server
import os
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get('TEMP') or os.environ.get('TMP') or '.') / 'moments-shots'
LINE = 'Tell it how you want to feel. It cuts a short film from your own videos.'
LINES = ['Say “make me laugh” or “give me hope”.', 'It finds the moments in your own videos that carry that feeling.', 'It cuts them into a short film with a beginning, a build and a payoff.']
PRICE = 'Included with a Ryagram subscription.'
LABEL = 'Illustration: Moments is coming soon.'
SC = "document.querySelector('.smo').dataset"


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
                links = p.evaluate("[...document.querySelectorAll('.dept-bar a[href=\"#/d/moments\"]')].map(a => !!a.closest('.soon-group'))")
                check(len(links) >= 1 and all(links), f'{tag}: Moments is listed only inside the Coming soon menu, never as a top-bar entry ({links})')
                if p.locator('.dept-menu').is_visible():
                    p.locator('.dept-menu').click()
                elif p.locator('.soon-group summary').count():
                    p.locator('.soon-group summary').click()
                names = [i.split(chr(10))[0] for i in p.locator('.soon-group ul li').all_inner_texts()]
                check([x.split(' ')[0] for x in names].index('Moments') == [x.split(' ')[0] for x in names].index('Forecasts') + 1, f'{tag}: Moments is in the Coming soon menu right after Forecasts (Geo Zoom and Visual Director follow) ({names})')
                p.locator('.soon-group ul a', has_text='Moments').last.click()
                p.wait_for_selector('h1:has-text("Moments")', timeout=15000)
                main = p.inner_text('main')
                check('coming soon' in main.lower() and LINE in main, f'{tag}: the tag, the heading and the payoff line')
                check(all(t in main for t in LINES) and PRICE in main, f'{tag}: the three lines and the price line')
                check(LABEL in main and p.locator('.smo').count() == 1 and p.locator('.sk').get_attribute('aria-label'), f'{tag}: the teaser, its region label and its exact label')
                check(p.locator('#soon-notify').count() == 0 and 'Nothing to sign up for yet' in main, f'{tag}: no sign-up button while the server has not announced the id, and the page says so')
                check(p.get_by_role('button').filter(has_text='Be first').count() == 0, f'{tag}: no Be first to try it button without the announcement')
                check(p.evaluate("document.querySelector('.smo').getAttribute('aria-hidden') === 'true' && document.querySelector('.sk-sr').textContent.length > 100"), f'{tag}: the scene is aria-hidden and the description is there for a screen reader')
                p.wait_for_function(f"() => {SC}.card === '1'", timeout=20000)
                check(p.evaluate(f"{SC}.arc === '1' && {SC}.l1 === '1' && {SC}.l2 === '1' && {SC}.l3 === '1' && document.querySelectorAll('.smo-slot[data-on=\"1\"]').length === 4 && document.querySelectorAll('.smo-thumb.on').length === 4"), f'{tag}: the clips light up and drop onto the timeline, the arc and its three labels, then the card')
                p.wait_for_function(f"() => {SC}.card === '0' && {SC}.run === '1'", timeout=20000)
                p0 = p.evaluate("document.querySelector('.smo-typed').textContent")
                p.wait_for_function(f"() => {SC}.card === '1'", timeout=20000)
                p.wait_for_function(f"() => {SC}.card === '0'", timeout=20000)
                p1 = p.evaluate("document.querySelector('.smo-typed').textContent")
                check(p0 != p1 and {p0, p1} <= {'make me laugh', 'give me hope'}, f'{tag}: the loop restarts and the other prompt comes next ({p0!r} then {p1!r})')
                p.screenshot(path=str(OUT / f'moments-{name}-{scheme}.png'), full_page=True)
                small = p.evaluate("[...document.querySelectorAll('main a, main button, main summary, header a, header button')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 44 && e.getBoundingClientRect().height > 0).map(e => e.textContent.trim().slice(0, 20) + ':' + Math.round(e.getBoundingClientRect().height))")
                if name == 'phone':
                    check(not small, f'{tag}: tap targets are at least 44 px high ({small})')
                check(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'{tag}: nothing scrolls sideways')
                p.evaluate("Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
                a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(2500)
                check(a == p.evaluate(f"JSON.stringify({SC})"), f'{tag}: a hidden tab freezes the teaser')
                p.evaluate("location.hash = '#/d/games'"); p.wait_for_timeout(600)
                check(p.locator('.smo').count() == 0, f'{tag}: leaving the page removes the teaser')
                check(not errs, f'{tag}: no page errors {errs[:1]}')
                ctx.close()
            errs = []
            ctx, p = open_page(b, opts, 'dark', True, errs)
            p.evaluate("location.hash = '#/d/moments'"); p.wait_for_selector('.smo', timeout=15000); p.wait_for_timeout(1500)
            a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(3000)
            check(p.evaluate(f"{SC}.still") == '1' and a == p.evaluate(f"JSON.stringify({SC})") and p.evaluate(f"{SC}.card") == '1', f'{name} reduced motion: one finished still and nothing moves')
            p.locator('.sk').screenshot(path=str(OUT / f'moments-{name}-reduced-still.png'))
            check(not errs, f'{name} reduced motion: no page errors {errs[:1]}')
            ctx.close()
        b.close()
    srv.shutdown()
    print('ALL OK' if ok else 'SOME FAILED')
    sys.exit(0 if ok else 1)


main()
