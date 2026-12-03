"""The Beta feedback control under a Compilations build, real Chrome, mock mode, LOCAL server only (WEB 2026-11-29). At 390 and 1280 px: the control shows (mock), has the Beta tag, four choices, a note and Send,
no sideways scroll, every tap target at least 44 px, a refused note shows the server's sentence, a sent note says thanks. Drives the mock with ?compon&comprun=done. Takes shots into the outdir.
Needs Chrome.   python tools/check-beta-feedback.py [outdir]"""
import http.server, re, socketserver, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('D:/Ryagram-scratch/WEB/betafb-shots-1129')
OUT.mkdir(parents=True, exist_ok=True)


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def log_message(self, *a): pass
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store'); super().end_headers()


srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True


def check(cond, msg):
    global ok
    print(('ok   ' if cond else 'FAIL ') + msg)
    ok = ok and bool(cond)


SMALL = """[...document.querySelectorAll('.bfb button, .bfb textarea, .bfb summary')].filter(e=>e.offsetParent).map(e=>{const r=e.getBoundingClientRect();return [e.className||e.tagName,Math.round(r.height)]}).filter(x=>x[1]<44)"""

try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w in (1280, 390):
            c = b.new_context(viewport={'width': w, 'height': 900 if w > 500 else 844}, is_mobile=w < 500, color_scheme='dark')
            c.route(re.compile(r'https://fonts\..*'), lambda r, _q: r.abort())
            p = c.new_page(); errs = []
            p.on('pageerror', lambda e: errs.append(str(e)[:200]))
            p.goto(f'http://127.0.0.1:{PORT}/app/?mock&compon&comprun=done#/d/compilations', wait_until='load')
            try: p.wait_for_selector('#comp-phrase', timeout=15000)
            except Exception:
                p.reload(); p.wait_for_selector('#comp-phrase', timeout=30000)
            p.fill('#comp-phrase', 'of the people'); p.fill('#comp-folders', 'Interviews'); p.click('#comp-save')
            p.wait_for_selector('.bfb', timeout=15000)
            tag = f'{w}'
            check(p.locator('.bfb-tag').first.inner_text().strip().lower() == 'beta', f'{tag}: Beta tag')
            check(p.locator('.bfb-choice').count() == 4, f'{tag}: four choices')
            check(p.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), f'{tag}: no sideways scroll')
            check(p.evaluate(SMALL) == [], f'{tag}: every tap target is at least 44 px: {p.evaluate(SMALL)}')
            box = p.locator('.bfb').first
            box.scroll_into_view_if_needed()
            p.screenshot(path=str(OUT / f'beta-feedback-{tag}-1-idle.png'))
            p.click('.bfb-send'); p.wait_for_timeout(150)
            check('Pick one' in p.locator('.bfb-error').first.inner_text(), f'{tag}: no choice shows the server sentence')
            p.click('.bfb-choice[data-choice=broke]')
            p.fill('.bfb-note', 'write me at a@b.com'); p.click('.bfb-send'); p.wait_for_timeout(150)
            check('email addresses' in p.locator('.bfb-error').first.inner_text(), f'{tag}: an email is refused')
            p.screenshot(path=str(OUT / f'beta-feedback-{tag}-2-refused.png'))
            p.fill('.bfb-note', 'The matching step stopped at 40 percent.'); p.click('.bfb-send'); p.wait_for_timeout(400)
            check('Sent. Thank you.' in p.locator('.bfb-status').first.inner_text(), f'{tag}: sent says thanks')
            p.screenshot(path=str(OUT / f'beta-feedback-{tag}-3-sent.png'))
            check(not errs, f'{tag}: no page errors {errs}')
            c.close()
        b.close()
finally:
    srv.shutdown()
sys.exit(0 if ok else 1)
