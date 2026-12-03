"""The Voice Match 'Coming soon' page (WEB 12-02, Ryan's order) in playwright's own Chromium, mock mode, LOCAL server only (127.0.0.1), desktop and phone: Voice Match is in the Coming soon menu and is NOT a top-bar
entry, its page shows the tag, the heading, the payoff line, the three lines, the price line, the teaser and its exact label, there is NO sign-up button (the mock server does not name the id), the teaser runs through
its steps (a made-up robot butler says a line and its wave draws in; a made-up player's wave draws on top and lines up in two steps; a dial lands on the illustrative score; four tip chips pop in, each with an arrow)
and loops, a reduced-motion still does not move, a hidden tab freezes it and leaving the page removes it; no sound is made and no microphone is asked for; nothing scrolls sideways; tap targets are at least 44 px;
no page errors. Writes screenshots.

    python tools/check-voicematch-page.py [outdir]        (default: a voicematch-shots folder under TEMP, never another session's folder)
"""
import http.server
import os
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get('TEMP') or os.environ.get('TMP') or '.') / 'voicematch-shots'
LINE = 'Do your best impression. See how close you got.'
LINES = ['Pick a voice and say a line your way.', 'Ryagram scores your impression out of 100.', 'Tips on pitch, tone, timing and pronunciation tell you what to tweak.']
PRICE = 'Included with a Ryagram subscription.'
LABEL = 'Illustration: Voice Match is coming soon.'
SC = "document.querySelector('.svm').dataset"
BARS = "[...document.querySelectorAll('.svm-tb .svm-b')]"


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
        ctx.add_init_script("window.__media = 0; for (const k of ['AudioContext', 'webkitAudioContext']) { if (window[k]) { const O = window[k]; window[k] = function () { window.__media++; return new O(); }; } } if (navigator.mediaDevices) { const g = navigator.mediaDevices.getUserMedia; navigator.mediaDevices.getUserMedia = function () { window.__media++; return g.apply(this, arguments); }; } HTMLMediaElement.prototype.play = function () { window.__media++; return Promise.resolve(); };")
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
        for name, opts in (('desktop', dict(viewport={'width': 1280, 'height': 900})), ('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)), ('narrow', dict(viewport={'width': 320, 'height': 700}, device_scale_factor=2, is_mobile=True, has_touch=True))):
            for scheme in ('dark', 'light'):
                tag = f'{name} {scheme}'
                errs = []
                shot = scheme == 'dark'
                ctx, p = open_page(b, opts, scheme, False, errs)
                links = p.evaluate("[...document.querySelectorAll('.dept-bar a[href=\"#/d/voice_match\"]')].map(a => !!a.closest('.soon-group'))")
                check(len(links) >= 1 and all(links), f'{tag}: Voice Match is listed only inside the Coming soon menu, never as a top-bar entry ({links})')
                if p.locator('.dept-menu').is_visible():
                    p.locator('.dept-menu').click()
                elif p.locator('.soon-group summary').count():
                    p.locator('.soon-group summary').click()
                names = [i.split(chr(10))[0] for i in p.locator('.soon-group ul li').all_inner_texts()]
                check(names[-1].startswith('Voice Match') and names[-2].startswith('Community'), f'{tag}: Voice Match is last in the Coming soon menu, after Community ({names})')
                p.locator('.soon-group ul a', has_text='Voice Match').last.click()
                p.wait_for_selector('h1:has-text("Voice Match")', timeout=15000)
                main = p.inner_text('main')
                check('coming soon' in main.lower() and LINE in main, f'{tag}: the tag, the heading and the payoff line')
                check(all(t in main for t in LINES) and PRICE in main, f'{tag}: the three lines and the price line')
                check(LABEL in main and p.locator('.svm').count() == 1 and p.locator('.sk').get_attribute('aria-label'), f'{tag}: the teaser, its region label and its exact label')
                check(p.locator('#soon-notify').count() == 0 and 'Nothing to sign up for yet' in main, f'{tag}: no sign-up button while the server has not announced the id, and the page says so')
                check(p.get_by_role('button').filter(has_text='Be first').count() == 0, f'{tag}: no Be first to try it button without the announcement')
                check(p.evaluate("document.querySelector('.svm').getAttribute('aria-hidden') === 'true' && document.querySelector('.sk-sr').textContent.length > 100"), f'{tag}: the scene is aria-hidden and the description is there for a screen reader')
                check(p.evaluate("document.querySelectorAll('.svm-tb .svm-b').length") == 32 and p.evaluate("document.querySelectorAll('.svm-pb .svm-b').length") == 32, f'{tag}: two waves of 32 bars each')
                check(p.evaluate("[...document.querySelectorAll('.svm-cw')].map(e => e.textContent).join()") == 'Pitch,Tone,Timing,Clarity' and p.evaluate("document.querySelectorAll('.svm-chip .svm-ar').length") == 4, f'{tag}: four tip chips, each with an arrow')
                check(p.evaluate("[...document.querySelectorAll('.svm-ar')].map(e => e.classList.contains('ar-up') ? 'up' : 'down').join()") == 'up,down,up,down', f'{tag}: the arrows are up, down, up, down')
                check(p.evaluate("document.querySelector('.svm-num').textContent") == '87' and p.evaluate("document.querySelector('.svm-cap').textContent") == 'Tea is served. Splendid day!', f'{tag}: the illustrative score and the invented line')
                wait(p, "bot === '1'"); p.wait_for_timeout(350)
                check(p.evaluate("getComputedStyle(document.querySelector('.svm-cap')).opacity") != '0' and p.evaluate(f"{BARS}.every(e => new DOMMatrix(getComputedStyle(e).transform).d < 0.05)"), f'{tag}: the robot butler and its line show before its wave draws (0.8 s in)')
                wait(p, "tw === '1'"); p.wait_for_timeout(2200)
                check(p.evaluate(f"{BARS}.filter(e => new DOMMatrix(getComputedStyle(e).transform).d > 0.15).length") >= 28, f'{tag}: the target wave has drawn in')
                if shot:
                    p.locator('.svm').screenshot(path=str(OUT / f'voicematch-{name}-1-target-wave.png'))
                wait(p, "pw === '1'"); p.wait_for_timeout(1700)
                gap0 = p.evaluate("[...document.querySelectorAll('.svm-pb .svm-b')].reduce((a, e, i) => a + Math.abs(new DOMMatrix(getComputedStyle(e).transform).d - new DOMMatrix(getComputedStyle(document.querySelectorAll('.svm-tb .svm-b')[i]).transform).d), 0)")
                check(p.evaluate("getComputedStyle(document.querySelector('.svm-pl')).opacity") == '1' and p.evaluate("getComputedStyle(document.querySelector('.svm-mic')).opacity") == '1' and gap0 > 2, f'{tag}: the player and the drawn mic are there, and the second wave starts off the first (gap {gap0:.1f})')
                check(p.evaluate("getComputedStyle(document.querySelector('.svm-pb .svm-b')).backgroundColor") != p.evaluate("getComputedStyle(document.querySelector('.svm-tb .svm-b')).backgroundColor"), f'{tag}: the two waves are different colours')
                if shot:
                    p.locator('.svm').screenshot(path=str(OUT / f'voicematch-{name}-2-player-wave.png'))
                wait(p, "al === '2'"); p.wait_for_timeout(2300)
                gap2 = p.evaluate("[...document.querySelectorAll('.svm-pb .svm-b')].reduce((a, e, i) => a + Math.abs(new DOMMatrix(getComputedStyle(e).transform).d - new DOMMatrix(getComputedStyle(document.querySelectorAll('.svm-tb .svm-b')[i]).transform).d), 0)")
                check(gap2 < gap0 * 0.25, f'{tag}: the waves have lined up closely (gap {gap0:.1f} to {gap2:.1f})')
                if shot:
                    p.locator('.svm').screenshot(path=str(OUT / f'voicematch-{name}-3-waves-aligned.png'))
                wait(p, "num === '1'"); p.wait_for_timeout(900)
                off = p.evaluate("parseFloat(getComputedStyle(document.querySelector('.dl-fg')).strokeDashoffset)")
                check(abs(off - 13) < 1 and p.evaluate("getComputedStyle(document.querySelector('.svm-num')).opacity") == '1', f'{tag}: the dial has swept up and landed on the score ({off})')
                if shot:
                    p.locator('.svm').screenshot(path=str(OUT / f'voicematch-{name}-4-score.png'))
                wait(p, "c4 === '1'"); p.wait_for_timeout(900)
                check(p.evaluate("[...document.querySelectorAll('.svm-chip')].every(e => getComputedStyle(e).opacity === '1')"), f'{tag}: the four tip chips have popped in')
                check(p.evaluate("(() => { const s = document.querySelector('.svm'), r = s.getBoundingClientRect(); return s.scrollWidth <= s.clientWidth && [...s.querySelectorAll('.svm-who *, .svm-wave, .svm-dial, .svm-chip')].every(e => { const b = e.getBoundingClientRect(); return b.width === 0 || (b.left >= r.left - 1 && b.right <= r.right + 1); }); })()"), f'{tag}: nothing is cut off at the edge of the picture')
                check(p.evaluate("(() => { const c = [...document.querySelectorAll('.svm-chip')].map(e => e.getBoundingClientRect()); return c.every((a, i) => c.every((b, j) => i === j || a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top + 1 || b.bottom <= a.top + 1)); })()"), f'{tag}: the chips do not overlap')
                check(p.evaluate("[...document.querySelectorAll('.svm-chip')].every(e => e.scrollWidth <= e.clientWidth + 1)"), f'{tag}: every chip word fits its chip')
                if shot:
                    p.locator('.svm').screenshot(path=str(OUT / f'voicematch-{name}-5-tip-chips.png'))
                p.screenshot(path=str(OUT / f'voicematch-{name}-{scheme}.png'), full_page=True)
                p.wait_for_function(f"() => {SC}.run === '1' && {SC}.bot === '0' && {SC}.al === '0'", timeout=20000)
                check(p.evaluate(f"{SC}.num") == '0' and p.evaluate(f"{SC}.c1") == '0' and p.evaluate(f"{SC}.pw") == '0', f'{tag}: the loop restarts from the empty stage')
                small = p.evaluate("[...document.querySelectorAll('main a, main button, main summary, header a, header button')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 44 && e.getBoundingClientRect().height > 0).map(e => e.textContent.trim().slice(0, 20) + ':' + Math.round(e.getBoundingClientRect().height))")
                if name in ('phone', 'narrow'):
                    check(not small, f'{tag}: tap targets are at least 44 px high ({small})')
                check(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'{tag}: nothing scrolls sideways')
                check(p.evaluate('window.__media') == 0, f'{tag}: no sound is made and no microphone is asked for')
                p.evaluate("Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
                a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(2500)
                check(a == p.evaluate(f"JSON.stringify({SC})"), f'{tag}: a hidden tab freezes the teaser')
                p.evaluate("location.hash = '#/d/games'"); p.wait_for_timeout(600)
                check(p.locator('.svm').count() == 0, f'{tag}: leaving the page removes the teaser')
                check(not errs, f'{tag}: no page errors {errs[:1]}')
                ctx.close()
            errs = []
            ctx, p = open_page(b, opts, 'dark', True, errs)
            p.evaluate("location.hash = '#/d/voice_match'"); p.wait_for_selector('.svm', timeout=15000); p.wait_for_timeout(1500)
            a = p.evaluate(f"JSON.stringify({SC})"); p.wait_for_timeout(3000)
            check(p.evaluate(f"{SC}.still") == '1' and a == p.evaluate(f"JSON.stringify({SC})") and p.evaluate(f"{SC}.al") == '2' and p.evaluate(f"{SC}.num") == '1' and p.evaluate(f"{SC}.c4") == '1' and p.evaluate(f"{SC}.pw") == '1', f'{name} reduced motion: one finished still with both waves, the score and the four tips, and nothing moves')
            check(p.evaluate("[...document.querySelectorAll('.svm-chip')].every(c => getComputedStyle(c).opacity === '1')") and p.evaluate("getComputedStyle(document.querySelector('.svm-num')).opacity") == '1' and p.evaluate("[...document.querySelectorAll('.svm-pb .svm-b')].every(e => new DOMMatrix(getComputedStyle(e).transform).d > 0.1)"), f'{name} reduced motion: both waves, the score and the four tips are visible')
            p.locator('.sk').screenshot(path=str(OUT / f'voicematch-{name}-reduced-still.png'))
            check(not errs, f'{name} reduced motion: no page errors {errs[:1]}')
            ctx.close()
        b.close()
    srv.shutdown()
    print('ALL OK' if ok else 'SOME FAILED')
    sys.exit(0 if ok else 1)


main()
