"""The one-page Beta feedback form (#/feedback, GAMES 12-06), real Chrome, mock mode, LOCAL server only, at PHONE width (390 x 844, touch):
the account page links to it; it asks which part; choosing one shows WEB's control for that part; a note with a link is refused with the control's own sentence and
nothing is sent; a plain note is sent and thanked; every control 44 px or more, no sideways scroll, no page errors. Writes screenshots. Not part of the node suite.

    python tools/check-feedback-page.py [outdir]        (default: feedback-page-shots in the system temp folder)
"""
import http.server
import socketserver
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / 'feedback-page-shots'

BIG = r"""() => {
  const out = [];
  const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && !el.closest('[hidden],[aria-hidden=true]'); };
  for (const el of document.querySelectorAll('main button, main select, main summary, main textarea, main a.button')) {
    if (!vis(el) || el.id === 'mock-outcome') continue;
    if (el.getBoundingClientRect().height < 43.5) out.push(el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + ':' + (el.textContent || '').trim().slice(0, 24) + ' ' + Math.round(el.getBoundingClientRect().height));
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
                ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
                p = ctx.new_page()
                errors = []
                p.on('pageerror', lambda e: errors.append(str(e)))
                p.goto(f'{base}/app/?mock#/account', wait_until='load')
                p.wait_for_selector('[data-feedback-link] a', timeout=20000)
                check(p.get_attribute('[data-feedback-link] a', 'href') == '#/feedback', 'the account page links to the feedback page')
                p.click('[data-feedback-link] a')
                p.wait_for_selector('h1:has-text("Beta feedback")', timeout=15000)
                opts = p.locator('#feedback-part option')
                check(opts.count() == 12, f'one closed question: eleven parts (Karaoke and Community with BUILDER b690ab9a) and "Choose a part" ({opts.count()})')
                check(p.locator('.bfb').count() == 0 and 'Choose a part above' in p.inner_text('main'), 'nothing to send before a part is chosen')
                p.screenshot(path=str(OUT / '1-page.png'), full_page=True)
                p.select_option('#feedback-part', 'data_films')
                p.wait_for_selector('.bfb[data-bfb-part="data_films"]', timeout=5000)
                check(True, 'choosing Data films shows the control for that part')
                small = p.evaluate(BIG)
                check(not small, f'every control 44 px or more {small}')
                check(not p.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'no sideways scroll')
                p.click('.bfb-choice[data-choice="broke"]')
                p.fill('.bfb-note', 'see www.example.com')
                p.click('.bfb-send')
                p.wait_for_timeout(300)
                err = p.inner_text('.bfb-error') if p.locator('.bfb-error:not([hidden])').count() else ''
                check('Leave out file names, folders and links' in err, f'a link is refused with the control\'s own sentence ({err[:80]})')
                p.fill('.bfb-note', 'The film page did not load the second time.')
                p.click('.bfb-send')
                p.wait_for_selector('.bfb-status:has-text("Sent. Thank you.")', timeout=10000)
                check(True, 'a plain note is sent and thanked')
                p.screenshot(path=str(OUT / '2-sent.png'), full_page=True)
                check(not errors, f'no page errors {errors}')
                ctx.close()
            finally:
                b.close()
    finally:
        srv.shutdown(); srv.server_close()
    print('RESULT:', 'PASS' if ok else 'FAIL')
    sys.exit(0 if ok else 1)


main()
