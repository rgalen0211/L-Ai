"""Zoom map Beta page check (GEO 11-30, CC1 step E): the zoom map's Beta tag, its What Beta means line, and the shared feedback control under the map, in mock mode,
at 1280 and 390. Local only (127.0.0.1). Usage: py -I -B tools/check-zoom-map-beta.py . <shots dir outside the repo>"""
import http.server, pathlib, socketserver, sys, threading
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def log_message(self, *a): pass
srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_address[1]}'
bad = 0
def check(ok, what):
    global bad
    print(('  ok   ' if ok else '  FAIL ') + what); bad += 0 if ok else 1
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, opts in (('desktop', dict(viewport={'width': 1280, 'height': 900})), ('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True))):
        print(name)
        ctx = b.new_context(**opts); p = ctx.new_page(); errs = []
        p.on('pageerror', lambda e: errs.append(str(e)))
        p.goto(f'{base}/app/?mock&aiconnected&zoommap#/labs/map', wait_until='load')
        p.wait_for_selector('#zm-svg path.zm-state', timeout=20000)
        check((p.locator('#zm-beta').text_content() or '').strip() == 'Beta' and p.locator('h1:has(#zm-beta)').count() == 1, 'the Beta tag sits in the title')
        check('Beta means it works but is not finished' in p.locator('#zm-beta-means').inner_text(), 'the What Beta means line is under it')
        fb = p.locator('#zm-feedback section.bfb')
        check(fb.count() == 1 and fb.get_attribute('data-bfb-part') == 'zoom_map', 'the feedback control shows on the whole map, part zoom_map (mock mode)')
        p.select_option('#zm-state', '39'); p.wait_for_selector('#zm-county', timeout=20000)
        p.wait_for_function("document.querySelectorAll('#zm-county option').length > 2", timeout=20000)
        p.select_option('#zm-county', '39113'); p.wait_for_selector('#zm-county-facts', timeout=20000)
        fb = p.locator('#zm-feedback section.bfb')
        check(fb.count() == 1, 'one control after a county is picked')
        fb.locator('button.bfb-choice[data-choice="worked"]').click(); fb.locator('button.bfb-send').click()
        p.wait_for_timeout(800)
        st = fb.locator('.bfb-status').inner_text()
        check('Sent' in st, 'Send says it was sent (mock): ' + st)
        widths = p.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        check(widths[0] <= widths[1], f'no sideways scroll ({widths[0]} <= {widths[1]})')
        small = p.evaluate("[...document.querySelectorAll('#zm-feedback button')].filter(x => x.getBoundingClientRect().height < 44).length")
        check(small == 0, 'every feedback button is at least 44 px tall')
        p.screenshot(path=str(OUT / f'beta-{name}.png'), full_page=True)
        check(not errs, f'no page errors ({errs})')
        ctx.close()
    b.close()
srv.shutdown()
print('RESULT: ' + ('PASS' if not bad else f'FAIL ({bad})'))
sys.exit(1 if bad else 0)
