"""'See your county' on REAL PUBLIC DATA (GEO 12-06, Ryan's 11:50 line) in real Chrome, LOCAL server only, on the sample film page /film/?sample=county-population.

  flag OFF -> no section; flag ON -> the section; the same page marked uploaded_data true -> no section even with the flag on
  open, pick Ohio, then Montgomery: the words say BEA's own 2024 and 1969 figures (537,443 and 601,509), the Observed label and the source line; the canvas drew lit
  (orange) pixels; ONLY the index and oh.json were fetched from /film/remix/ (no other state); Texas then Harris: 5,009,302 and 1,709,436; the whole state of Ohio
  every request stayed on 127.0.0.1 (but the film page's own font sheet, which its CSP allows); no page error
  phone width 375: no sideways scroll, the selects and buttons are at least 44 px tall
Writes stills for Ryan's test card. Not part of the node suite (needs Chrome).

    py -3.12 tools/check-county-remix.py [outdir]
"""
import json
import tempfile
import re
import sys
import threading
import http.server
import socketserver
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / 'check-county-remix'      # the caller's TEMP, never a session folder
SAMPLE = 'county-population'
FONTS = ('https://fonts.googleapis.com/', 'https://fonts.gstatic.com/')


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(ROOT), **k)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)          # its own port (a fixed one can be bound twice at once on Windows)
    base = f'http://127.0.0.1:{srv.server_address[1]}'
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    cfg_src = (ROOT / 'assets' / 'ryagram-config.js').read_text(encoding='utf8')
    ok = True

    def check(c, what):
        nonlocal ok
        print(('  ok   ' if c else '  FAIL ') + what)
        ok = ok and bool(c)

    def config(on):
        return re.sub(r'seeYourCounty:\s*(?:true|false)', 'seeYourCounty: ' + ('true' if on else 'false'), cfg_src)

    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel='chrome')

            def open_page(on, uploaded=False, width=1100):
                ctx = b.new_context(viewport={'width': width, 'height': 900}, is_mobile=width < 500, has_touch=width < 500)
                remix, offsite = [], []
                def guard(r):
                    if not r.request.url.startswith(base):
                        if not r.request.url.startswith(FONTS):            # the film page's own font sheet (its CSP allows it), not part of the remix
                            offsite.append(r.request.url)
                        return r.abort()
                    return r.continue_()
                ctx.route('**/*', guard)                                       # FIRST: Playwright tries the last-added route first, so the overrides below win
                ctx.route('**/assets/ryagram-config.js*', lambda r: r.fulfill(status=200, content_type='text/javascript', body=config(on)))
                ctx.on('request', lambda rq: remix.append(rq.url.split('/film/remix/')[1]) if '/film/remix/' in rq.url else None)
                if uploaded:
                    def sample(r):
                        d = json.loads((ROOT / 'film' / 'samples' / f'{SAMPLE}.json').read_text(encoding='utf8'))
                        d['summary']['uploaded_data'] = True
                        r.fulfill(status=200, content_type='application/json', body=json.dumps(d))
                    ctx.route(f'**/film/samples/{SAMPLE}.json', sample)
                p = ctx.new_page()
                errs = []
                p.on('pageerror', lambda e: errs.append(str(e)))
                p.goto(f'{base}/film/?sample={SAMPLE}', wait_until='load')
                p.wait_for_selector('h1')
                p.wait_for_timeout(400)
                return ctx, p, remix, offsite, errs

            def pick(p, state, county_label):
                p.select_option('#remix-state', label=state)
                p.locator('#remix-county:not([disabled]) option').nth(2).wait_for(state='attached')     # (wait_for_function evaluates a string: the page's CSP forbids that)
                p.select_option('#remix-county', label=county_label)
                p.click('#remix-go')
                p.wait_for_timeout(4800)                                       # 56 years at 70 ms

            def lit_pixels(p):
                return p.evaluate("""() => { const c = document.querySelector('#remix-canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
                  let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 220 && d[i + 1] > 120 && d[i + 1] < 160 && d[i + 2] < 70) n++; return n; }""")

            print('flag off / uploaded data')
            ctx, p, *_ = open_page(False)
            check(p.locator('#remix').count() == 0, 'flag off: no "See your county" section')
            ctx.close()
            ctx, p, *_ = open_page(True, uploaded=True)
            check(p.locator('#remix').count() == 0, 'uploaded_data true: no section even with the flag on')
            ctx.close()

            print('flag on, desktop')
            ctx, p, remix, offsite, errs = open_page(True)
            check(p.locator('#remix').count() == 1, 'flag on: the section is there')
            p.click('#remix-open')
            p.locator('#remix-state:not([disabled])').wait_for()
            pick(p, 'Ohio', 'Montgomery')
            live = p.inner_text('#remix-live')
            print('   ' + live)
            check('537,443' in live and '601,509' in live and '2024' in live and '1969' in live, "Montgomery, OH: BEA's 2024 and 1969 figures in the words")
            check('(Observed)' in live, 'the Observed label')
            check(p.inner_text('#remix-source').startswith('Source: U.S. Bureau of Economic Analysis'), 'the source line under the picture')
            check(lit_pixels(p) > 200, 'the canvas drew the lit county (orange pixels)')
            p.screenshot(path=str(OUT / 'syc-desktop-montgomery-oh.png'), full_page=True)
            check(sorted(set(remix)) == ['county-population.json', 'county-population/oh.json'], f'only the index and oh.json fetched: {sorted(set(remix))}')
            pick(p, 'Texas', 'Harris')
            live = p.inner_text('#remix-live')
            print('   ' + live)
            check('5,009,302' in live and '1,709,436' in live, "Harris, TX: BEA's 2024 and 1969 figures")
            p.screenshot(path=str(OUT / 'syc-desktop-harris-tx.png'), full_page=True)
            pick(p, 'Ohio', 'The whole state (Ohio)')
            live = p.inner_text('#remix-live')
            print('   ' + live)
            check(live.startswith('Ohio: population') and '11,883,304' in live, "the whole state: Ohio's own BEA row")
            check(offsite == [], f'nothing left 127.0.0.1: {offsite[:3]}')
            check(errs == [], f'no page error: {errs[:2]}')
            ctx.close()

            print('phone 375')
            ctx, p, remix, offsite, errs = open_page(True, width=375)
            p.click('#remix-open')
            p.locator('#remix-state:not([disabled])').wait_for()
            pick(p, 'Ohio', 'Montgomery')
            sideways = p.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
            check(sideways <= 0, f'no sideways scroll at 375 ({sideways}px)')
            small = p.evaluate("""() => [...document.querySelectorAll('#remix select, #remix button')].filter(e => e.getBoundingClientRect().height < 44).map(e => e.id)""")
            check(small == [], f'selects and buttons at least 44 px: {small}')
            check(p.evaluate("document.querySelector('#remix-canvas').height > document.querySelector('#remix-canvas').width"), 'phone: the picture stacks (taller than wide)')
            p.locator('#remix').screenshot(path=str(OUT / 'syc-phone-montgomery-oh.png'))
            check(offsite == [] and errs == [], 'phone: nothing off-site, no page error')
            ctx.close()
            b.close()
    finally:
        srv.shutdown()
    print('RESULT ' + ('PASS' if ok else 'FAIL') + f'  (stills in {OUT})')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
