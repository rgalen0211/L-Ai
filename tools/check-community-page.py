"""The Community 'Coming soon' page (WEB 12-02, Ryan's order) in playwright's own Chromium, mock mode, LOCAL server only (127.0.0.1), desktop and phone: Community is in the Coming soon menu and is NOT a top-bar
entry, its page shows the tag, the heading, the payoff line, the three lines, the price line, the teaser and its exact label, there is NO sign-up button (the mock server does not name the id), the teaser runs through
its steps (a recipe card with a film picture, four step icons and a Recipe tag; the Private to Public switch flips; the card flies into a feed with one more recipe and two Frames cards; a coin tag; Use this recipe is
tapped and the viewer's own film takes the recipe's look) and loops, a reduced-motion still does not move, a hidden tab freezes it and leaving the page removes it; nothing scrolls sideways; tap targets are at least
44 px; no page errors. Writes screenshots.

    python tools/check-community-page.py [outdir]        (default: a community-shots folder under TEMP, never another session's folder)
"""
import http.server
import os
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get('TEMP') or os.environ.get('TMP') or '.') / 'community-shots'
LINE = 'Share how you make your films. Or sell it.'
LINES = ['Save how you made a film as a recipe: the steps, the look and the frames.', 'Share it in a public channel, or keep it in a private one for your team or your fans.', 'Sell your recipes and frame templates, or use other people’s. Only films you made yourself can be shared.']
PRICE = 'Included with a Ryagram subscription.'
LABEL = 'Illustration: Community is coming soon.'
SC = "document.querySelector('.scm').dataset"
CARDS = "[...document.querySelectorAll('.scm-card')]"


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

    def wait(p, expr):
        p.wait_for_function(f"() => {SC}.{expr}", timeout=20000)

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name, opts in (('desktop', dict(viewport={'width': 1280, 'height': 900})), ('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True))):
            for scheme in ('dark', 'light'):
                tag = f'{name} {scheme}'
                errs = []
                shot = scheme == 'dark'
                ctx, p = open_page(b, opts, scheme, False, errs)
                links = p.evaluate("[...document.querySelectorAll('.dept-bar a[href=\"#/d/community\"]')].map(a => !!a.closest('.soon-group'))")
                check(len(links) >= 1 and all(links), f'{tag}: Community is listed only inside the Coming soon menu, never as a top-bar entry ({links})')
                if p.locator('.dept-menu').is_visible():
                    p.locator('.dept-menu').click()
                elif p.locator('.soon-group summary').count():
                    p.locator('.soon-group summary').click()
                names = [i.split(chr(10))[0] for i in p.locator('.soon-group ul li').all_inner_texts()]
                check([x.split(' ')[0] for x in names].index('Community') == [x.split(' ')[0] for x in names].index('Visual') + 1, f'{tag}: Community is in the Coming soon menu right after Visual Director (Voice Match follows) ({names})')
                p.locator('.soon-group ul a', has_text='Community').last.click()
                p.wait_for_selector('h1:has-text("Community")', timeout=15000)
                main = p.inner_text('main')
                check('coming soon' in main.lower() and LINE in main, f'{tag}: the tag, the heading and the payoff line')
                check(all(t in main for t in LINES) and PRICE in main, f'{tag}: the three lines and the price line')
                check(LABEL in main and p.locator('.scm').count() == 1 and p.locator('.sk').get_attribute('aria-label'), f'{tag}: the teaser, its region label and its exact label')
                check(p.locator('#soon-notify').count() == 0 and 'Nothing to sign up for yet' in main, f'{tag}: no sign-up button while the server has not announced the id, and the page says so')
                check(p.get_by_role('button').filter(has_text='Be first').count() == 0, f'{tag}: no Be first to try it button without the announcement')
                check(p.evaluate("document.querySelector('.scm').getAttribute('aria-hidden') === 'true' && document.querySelector('.sk-sr').textContent.length > 100"), f'{tag}: the scene is aria-hidden and the description is there for a screen reader')
                check(p.evaluate(f"{CARDS}.length") == 4 and p.evaluate("[...document.querySelectorAll('.scm-tag')].map(e => e.textContent).join()") == 'Recipe,Recipe,Frames,Frames', f'{tag}: four cards: two Recipe and two Frames, each tagged')
                check(p.evaluate("[...document.querySelectorAll('.scm-seg')].map(e => e.textContent).join()") == 'Private,Public' and p.evaluate("document.querySelectorAll('.scm-seg svg').length") == 2, f'{tag}: the switch has Private and Public, each with its icon')
                check(p.evaluate("document.querySelectorAll('.cA .scm-st svg').length") == 4 and p.evaluate("document.querySelectorAll('.scm-grid').length") == 2, f'{tag}: the recipe card has four step icons; the two frame cards are grids of frames')
                wait(p, "c === '1'"); p.wait_for_timeout(1200)
                check(p.evaluate(f"{SC}.ch") == 'priv', f'{tag}: the switch starts on Private')
                geo = p.evaluate("""(() => { const f = document.querySelector('.scm-feed').getBoundingClientRect(), a = document.querySelector('.cA').getBoundingClientRect(); return [Math.abs((a.left + a.right) / 2 - (f.left + f.right) / 2), Math.abs((a.top + a.bottom) / 2 - (f.top + f.bottom) / 2), getComputedStyle(document.querySelector('.cB')).opacity]; })()""")
                check(geo[0] < 12 and geo[1] < 12 and geo[2] == '0', f'{tag}: before the feed the recipe card is alone, in the middle ({geo})')
                wait(p, "i4 === '1'"); p.wait_for_timeout(700)
                check(p.evaluate("[...document.querySelectorAll('.cA .scm-st')].every(e => getComputedStyle(e).opacity !== '0')"), f'{tag}: the four step icons have drawn in')
                if shot:
                    p.locator('.scm').screenshot(path=str(OUT / f'community-{name}-1-recipe-card.png'))
                wait(p, "ch === 'pub'"); p.wait_for_timeout(700)
                check(p.evaluate("getComputedStyle(document.querySelector('.scm-seg-pub')).color") == 'rgb(26, 18, 6)', f'{tag}: the switch has flipped to Public')
                if shot:
                    p.locator('.scm').screenshot(path=str(OUT / f'community-{name}-2-channel-flip.png'))
                wait(p, "feed === '1'"); p.wait_for_timeout(2300)
                geo = p.evaluate("""(() => { const r = [...document.querySelectorAll('.scm-card')].map(c => c.getBoundingClientRect()); return [r[0].left < r[1].left, r[2].top > r[0].top - 2 || r[2].left < r[3].left, [...document.querySelectorAll('.scm-card')].every(c => getComputedStyle(c).opacity === '1')]; })()""")
                check(all(geo), f'{tag}: the card flew into its place in the feed beside the other three, all visible ({geo})')
                if shot:
                    p.locator('.scm').screenshot(path=str(OUT / f'community-{name}-3-feed.png'))
                wait(p, "coin === '1'"); p.wait_for_timeout(900)
                check(p.evaluate("getComputedStyle(document.querySelector('.scm-coin')).opacity") == '1' and p.evaluate("document.querySelectorAll('.cB .scm-coin').length") == 1, f'{tag}: the coin tag sits on one card')
                if shot:
                    p.locator('.scm').screenshot(path=str(OUT / f'community-{name}-4-coin-tag.png'))
                wait(p, "viewer === '1'"); p.wait_for_timeout(900)
                grey = p.evaluate("getComputedStyle(document.querySelector('.scm-vthumb .tb-h1')).fill")
                check(p.evaluate("getComputedStyle(document.querySelector('.scm-use')).opacity") == '1' and p.evaluate("getComputedStyle(document.querySelector('.scm-vw')).opacity") == '1', f'{tag}: the viewer arrives and Use this recipe shows on the card')
                wait(p, "applied === '1'"); p.wait_for_timeout(1300)
                recipe_fill = p.evaluate("getComputedStyle(document.querySelector('.cB .tb-h1')).fill")
                new_fill = p.evaluate("getComputedStyle(document.querySelector('.scm-vthumb .tb-h1')).fill")
                check(new_fill == recipe_fill and new_fill != grey, f'{tag}: the viewer\'s own film changed to the recipe\'s look ({grey} to {new_fill})')
                check(p.evaluate("[...document.querySelectorAll('.scm-pdot')].every(e => getComputedStyle(e).opacity === '1')"), f'{tag}: the three palette dots arrived')
                check(p.evaluate("(() => { const s = document.querySelector('.scm'), r = s.getBoundingClientRect(); return s.scrollWidth <= s.clientWidth && [...s.querySelectorAll('.scm-card, .scm-coin, .scm-vw, .scm-pill')].every(e => { const b = e.getBoundingClientRect(); return b.left >= r.left - 1 && b.right <= r.right + 1; }); })()"), f'{tag}: at the end of the story nothing is cut off at the edge of the picture')
                if shot:
                    p.locator('.scm').screenshot(path=str(OUT / f'community-{name}-5-use-this-recipe.png'))
                p.screenshot(path=str(OUT / f'community-{name}-{scheme}.png'), full_page=True)
                p.wait_for_function(f"() => {SC}.run === '1' && {SC}.feed === '0' && {SC}.ch === 'priv'", timeout=20000)
                check(p.evaluate(f"{SC}.applied") == '0' and p.evaluate(f"{SC}.coin") == '0', f'{tag}: the loop restarts from the lone Private card')
                small = p.evaluate("[...document.querySelectorAll('main a, main button, main summary, header a, header button')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 44 && e.getBoundingClientRect().height > 0).map(e => e.textContent.trim().slice(0, 20) + ':' + Math.round(e.getBoundingClientRect().height))")
                if name == 'phone':
                    check(not small, f'{tag}: tap targets are at least 44 px high ({small})')
                check(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'{tag}: nothing scrolls sideways')
                p.evaluate("Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
                a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(2500)
                check(a == p.evaluate(f"JSON.stringify({SC})"), f'{tag}: a hidden tab freezes the teaser')
                p.evaluate("location.hash = '#/d/games'"); p.wait_for_timeout(600)
                check(p.locator('.scm').count() == 0, f'{tag}: leaving the page removes the teaser')
                check(not errs, f'{tag}: no page errors {errs[:1]}')
                ctx.close()
            errs = []
            ctx, p = open_page(b, opts, 'dark', True, errs)
            p.evaluate("location.hash = '#/d/community'"); p.wait_for_selector('.scm', timeout=15000); p.wait_for_timeout(1500)
            a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(3000)
            check(p.evaluate(f"{SC}.still") == '1' and a == p.evaluate(f"JSON.stringify({SC})") and p.evaluate(f"{SC}.feed") == '1' and p.evaluate(f"{SC}.coin") == '1' and p.evaluate(f"{SC}.applied") == '1' and p.evaluate(f"{SC}.ch") == 'pub', f'{name} reduced motion: one finished still of the feed with the coin tag and the restyled film, and nothing moves')
            check(p.evaluate(f"{CARDS}.every(c => getComputedStyle(c).opacity === '1' && getComputedStyle(c).transform === 'none')") and p.evaluate("getComputedStyle(document.querySelector('.scm-coin')).opacity") == '1' and p.evaluate("getComputedStyle(document.querySelector('.scm-vthumb .tb-h1')).fill") == p.evaluate("getComputedStyle(document.querySelector('.cB .tb-h1')).fill"), f'{name} reduced motion: the four cards, the coin tag and the restyled film are visible')
            p.locator('.sk').screenshot(path=str(OUT / f'community-{name}-reduced-still.png'))
            check(not errs, f'{name} reduced motion: no page errors {errs[:1]}')
            ctx.close()
        b.close()
    srv.shutdown()
    print('ALL OK' if ok else 'SOME FAILED')
    sys.exit(0 if ok else 1)


main()
