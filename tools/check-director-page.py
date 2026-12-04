"""The Visual Director 'Coming soon' page (WEB 12-02, Ryan's order) in playwright's own Chromium, mock mode, LOCAL server only (127.0.0.1), desktop and phone: Visual Director is in the Coming soon menu and is NOT a top-bar
entry, its page shows the tag, the heading, the payoff line, the three lines, the price line, the teaser and its exact label, there is NO sign-up button (the mock server does not name the id), the teaser runs through its
steps (prompt line typed, three frames drawn, link outlines, film player with three cuts and a progress bar, three sibling chips) and loops, the same person and the same room are drawn in all three frames, a reduced-motion
still does not move, a hidden tab freezes it and leaving the page removes it; nothing scrolls sideways; tap targets are at least 44 px; no page errors. Writes screenshots.

    python tools/check-director-page.py [outdir]        (default: a director-shots folder under TEMP, never another session's folder)
"""
import http.server
import os
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get('TEMP') or os.environ.get('TMP') or '.') / 'director-shots'
LINE = 'Your AI draws every scene. Ryagram makes the film.'
LINES = ['Tell your own AI the story and it draws each scene.', 'Ryagram keeps your characters and places looking the same from scene to scene.', 'Then it cuts the scenes into a finished film: a DIY remodel, a recipe, a how-to, an illustrated book.']
PRICE = 'Included with a Ryagram subscription.'
LABEL = 'Illustration: Visual Director is coming soon.'
PROMPTS = ['Scene 1: the room before', 'Scene 2: painting the wall', 'Scene 3: the finished room']
CHIPS = ['Cooking', 'How-tos', 'Illustrated books']
SC = "document.querySelector('.sdr').dataset"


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
                links = p.evaluate("[...document.querySelectorAll('.dept-bar a[href=\"#/d/visual_director\"]')].map(a => !!a.closest('.soon-group'))")
                check(len(links) >= 1 and all(links), f'{tag}: Visual Director is listed only inside the Coming soon menu, never as a top-bar entry ({links})')
                if p.locator('.dept-menu').is_visible():
                    p.locator('.dept-menu').click()
                elif p.locator('.soon-group summary').count():
                    p.locator('.soon-group summary').click()
                names = [i.split(chr(10))[0] for i in p.locator('.soon-group ul li').all_inner_texts()]
                check([x.split(' ')[0] for x in names].index('Visual') == [x.split(' ')[0] for x in names].index('Geo') + 1, f'{tag}: Visual Director is in the Coming soon menu right after Geo Zoom (Community follows) ({names})')
                p.locator('.soon-group ul a', has_text='Visual Director').last.click()
                p.wait_for_selector('h1:has-text("Visual Director")', timeout=15000)
                main = p.inner_text('main')
                check('coming soon' in main.lower() and LINE in main, f'{tag}: the tag, the heading and the payoff line')
                check(all(t in main for t in LINES) and PRICE in main, f'{tag}: the three lines and the price line')
                check(LABEL in main and p.locator('.sdr').count() == 1 and p.locator('.sk').get_attribute('aria-label'), f'{tag}: the teaser, its region label and its exact label')
                check(p.locator('#soon-notify').count() == 0 and 'Nothing to sign up for yet' in main, f'{tag}: no sign-up button while the server has not announced the id, and the page says so')
                check(p.get_by_role('button').filter(has_text='Be first').count() == 0, f'{tag}: no Be first to try it button without the announcement')
                check(p.evaluate("document.querySelector('.sdr').getAttribute('aria-hidden') === 'true' && document.querySelector('.sk-sr').textContent.length > 100"), f'{tag}: the scene is aria-hidden and the description is there for a screen reader')
                check(p.evaluate("document.querySelectorAll('.sdr-svg > .sdr-fr').length") == 3 and p.evaluate("document.querySelectorAll('.sdr-svg .rm-sky').length") == 3 and p.evaluate("document.querySelectorAll('.sdr-svg .rm-hall').length") == 3 and p.evaluate("document.querySelectorAll('.sdr-svg .ch-cap').length") == 3, f'{tag}: three frames, each with the same window, doorway and red-capped person')
                same = p.evaluate("""(() => { const g = i => { const r = document.querySelectorAll('.sdr-svg .sdr-fr')[i]; const q = s => { const e = r.querySelector(s); return e ? e.outerHTML : ''; }; return ['.rm-sky', '.rm-hall', '.rm-mull', '.ch-cap', '.ch-brim'].map(q).join('|'); }; return g(0) === g(1) && g(1) === g(2); })()""")
                check(same, f'{tag}: the window, the doorway and the cap are drawn identically in the three frames')
                p.wait_for_function(f"() => {SC}.s === '1'", timeout=20000)
                p.wait_for_timeout(1300)
                check(p.evaluate("[...document.querySelectorAll('.sdr-ty')].filter(e => getComputedStyle(e).display !== 'none').map(e => e.textContent)") == [PROMPTS[0]], f'{tag}: the prompt chip types the line for scene 1')
                p.wait_for_function(f"() => {SC}.f1 === '1'", timeout=20000); p.wait_for_timeout(1600)
                if name == 'desktop' and scheme == 'dark':
                    p.locator('.sdr').screenshot(path=str(OUT / f'director-{name}-{scheme}-scene1.png'))
                p.wait_for_function(f"() => {SC}.s === '2'", timeout=20000); p.wait_for_function(f"() => {SC}.f2 === '1'", timeout=20000); p.wait_for_timeout(1600)
                p.wait_for_function(f"() => {SC}.s === '3'", timeout=20000); p.wait_for_function(f"() => {SC}.f3 === '1'", timeout=20000); p.wait_for_timeout(1600)
                check(p.evaluate("[...document.querySelectorAll('.sdr-ty')].filter(e => getComputedStyle(e).display !== 'none').map(e => e.textContent)") == [PROMPTS[2]], f'{tag}: the prompt chip shows the line for scene 3')
                check(p.evaluate("[...document.querySelectorAll('.sdr-svg .sdr-cover')].every(e => getComputedStyle(e).transform.startsWith('matrix(0'))"), f'{tag}: all three frames have drawn themselves')
                p.wait_for_function(f"() => {SC}.link === '1'", timeout=20000); p.wait_for_timeout(1300)
                check(p.evaluate("[...document.querySelectorAll('.lk')].length") == 9 and p.evaluate("[...document.querySelectorAll('.lk-b')].every(e => getComputedStyle(e).strokeDashoffset === '0px')"), f'{tag}: the outlines pulse and the two brackets link the same person and room across the frames')
                if name == 'desktop' and scheme == 'dark':
                    p.locator('.sdr').screenshot(path=str(OUT / f'director-{name}-{scheme}-link.png'))
                p.wait_for_function(f"() => {SC}.cut === '2'", timeout=20000); p.wait_for_timeout(500)
                check(p.evaluate("getComputedStyle(document.querySelector('.sdr-player')).opacity") == '1' and p.evaluate("getComputedStyle(document.querySelector('.pc2')).opacity") == '1' and p.evaluate("getComputedStyle(document.querySelector('.pc1')).opacity") == '0', f'{tag}: the strip became a film player showing cut 2 of 3')
                if name == 'desktop' and scheme == 'dark':
                    p.locator('.sdr').screenshot(path=str(OUT / f'director-{name}-{scheme}-film.png'))
                p.wait_for_function(f"() => {SC}.chips === '1'", timeout=20000); p.wait_for_timeout(1050)
                check(p.evaluate("[...document.querySelectorAll('.sdr-chip')].map(e => e.textContent + getComputedStyle(e).opacity)") == [c + '1' for c in CHIPS], f'{tag}: the three sibling chips have drifted in')
                if scheme == 'dark':
                    p.locator('.sdr').screenshot(path=str(OUT / f'director-{name}-{scheme}-chips.png'))
                p.wait_for_function(f"() => {SC}.run === '1' && {SC}.play === '0' && {SC}.f1 === '0'", timeout=20000)
                check(p.evaluate(f"{SC}.chips") == '0', f'{tag}: the loop restarts from an empty prompt')
                p.screenshot(path=str(OUT / f'director-{name}-{scheme}.png'), full_page=True)
                small = p.evaluate("[...document.querySelectorAll('main a, main button, main summary, header a, header button')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 44 && e.getBoundingClientRect().height > 0).map(e => e.textContent.trim().slice(0, 20) + ':' + Math.round(e.getBoundingClientRect().height))")
                if name == 'phone':
                    check(not small, f'{tag}: tap targets are at least 44 px high ({small})')
                check(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'{tag}: nothing scrolls sideways')
                p.evaluate("Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
                a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(2500)
                check(a == p.evaluate(f"JSON.stringify({SC})"), f'{tag}: a hidden tab freezes the teaser')
                p.evaluate("location.hash = '#/d/games'"); p.wait_for_timeout(600)
                check(p.locator('.sdr').count() == 0, f'{tag}: leaving the page removes the teaser')
                check(not errs, f'{tag}: no page errors {errs[:1]}')
                ctx.close()
            errs = []
            ctx, p = open_page(b, opts, 'dark', True, errs)
            p.evaluate("location.hash = '#/d/visual_director'"); p.wait_for_selector('.sdr', timeout=15000); p.wait_for_timeout(1500)
            a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(3000)
            check(p.evaluate(f"{SC}.still") == '1' and a == p.evaluate(f"JSON.stringify({SC})") and p.evaluate(f"{SC}.f3") == '1' and p.evaluate(f"{SC}.chips") == '1' and p.evaluate(f"{SC}.play") == '0', f'{name} reduced motion: one finished still of the filmstrip with all three frames and the chips, and nothing moves')
            check(p.evaluate("[...document.querySelectorAll('.sdr-chip')].every(e => getComputedStyle(e).opacity === '1')") and p.evaluate("[...document.querySelectorAll('.sdr-svg .sdr-cover')].every(e => getComputedStyle(e).transform.startsWith('matrix(0'))"), f'{name} reduced motion: the three frames and the chips are visible')
            p.locator('.sk').screenshot(path=str(OUT / f'director-{name}-reduced-still.png'))
            check(not errs, f'{name} reduced motion: no page errors {errs[:1]}')
            ctx.close()
        b.close()
    srv.shutdown()
    print('ALL OK' if ok else 'SOME FAILED')
    sys.exit(0 if ok else 1)


main()
