"""Your own data, PREVIEW and POPULATION FOR RATES (GAMES 12-06; Ryan's 13:00 walk item 4, mockup 6; WORKER's interface 13:34), in real Chrome, mock mode, LOCAL server
only, with `uploads` switched on in a LOCAL copy of the config: an invented state table (State, Year, Homicides, Population; every number made up) is uploaded; the
confirm screen shows the preview of the first rows as the film will read them; choosing Population as the population column while it is still ticked as a value is
refused in words; unticking it there turns the value column into "Homicides per 100,000 people" with the rate worked out; "Show as" per 1,000 changes it; the trust box
still stops the confirm until ticked; then the confirm goes through. Desktop and phone; no sideways scroll; no page errors. Writes screenshots. Not part of the node suite.

    python tools/check-upload-preview.py [outdir]        (default: upload-preview-shots in the system temp folder)
"""
import http.server
import re
import socketserver
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / 'upload-preview-shots'
CSV = 'State,Year,Homicides,Population\nAlabama,2019,30,200000\nAlabama,2020,45,200000\nAlaska,2019,0,50000\nAlaska,2020,4,0\n'
POP = 'select[aria-label="Population, for rates (optional)"]'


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

    cfg = (ROOT / 'assets' / 'ryagram-config.js').read_text(encoding='utf-8')
    cfg = re.sub(r'aiFirst:\s*true', 'aiFirst: false', re.sub(r'departments:\s*true', 'departments: false', cfg))
    flipped = re.sub(r'uploads:\s*false', 'uploads: true', cfg)
    tmp = Path(tempfile.mkdtemp())
    f = tmp / 'homicides-invented.csv'
    f.write_text(CSV, encoding='utf-8')
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel='chrome')
            try:
                for name, opts in (('desktop', dict(viewport={'width': 1280, 'height': 900})),
                                   ('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True))):
                    print(f'-- {name}')
                    ctx = b.new_context(**opts)
                    ctx.route('**/assets/ryagram-config.js*', (lambda body: (lambda route: route.fulfill(status=200, content_type='text/javascript', body=body)))(flipped))
                    p = ctx.new_page()
                    errors = []
                    p.on('pageerror', lambda e: errors.append(str(e)))
                    p.on('dialog', lambda d: d.accept())
                    p.goto(f'{base}/app/?mock', wait_until='load')
                    p.wait_for_selector('#np-title', timeout=20000)
                    p.fill('#np-title', 'Invented homicides')
                    p.click('button:text-is("Create")')
                    p.wait_for_selector('h1:has-text("Version 1")', timeout=20000)
                    p.wait_for_selector('.uploads-panel', state='attached', timeout=15000)
                    adv = p.locator('details.advanced-panel')
                    if adv.count() and adv.first.get_attribute('open') is None:
                        p.get_by_role('tab', name=re.compile('Advanced')).click(); adv.first.locator('summary').first.click()
                    p.get_by_role('tab', name=re.compile('Advanced')).click(); p.locator('.uploads-panel').scroll_into_view_if_needed()
                    p.set_input_files('#upload-file', str(f))
                    if not p.is_checked('#upload-rights'):
                        p.check('#upload-rights')
                    p.get_by_role('button', name='Upload').click()
                    p.wait_for_selector('.mapping-form', timeout=20000)
                    form = p.locator('.mapping-form')
                    # the place and period by hand, so the check does not lean on the mock's guess
                    form.locator('select[aria-label="The place column"]').select_option('0')
                    form.locator('select[aria-label="The period column"]').select_option('1')
                    check(form.locator('.upload-preview').count() == 1, 'the preview table is on the confirm screen')
                    heads = form.locator('.upload-preview th').all_inner_texts()
                    check(heads[:3] == ['Place', 'Year', 'Homicides'], f'the preview columns read as the film will: {heads}')
                    check(form.locator('.upload-preview tbody tr').count() == 4, 'one preview row per row of the file (up to 5)')
                    check(form.locator('.upload-rate-per').is_hidden(), 'no "Show as" until a population column is chosen')
                    form.locator('.upload-preview-box').scroll_into_view_if_needed(); p.screenshot(path=str(OUT / f'{name}-1-preview.png'))      # the viewport: element shots of the tabbed panel come out clipped
                    form.locator(POP).select_option(label='Population')
                    check(form.locator('.upload-rate-per').is_visible(), '"Show as" appears once a population column is chosen')
                    if p.locator('#prov-publisher').count():   # mock mode always shows the S5 source fields: fill them so only the rate and trust checks can stop the confirm
                        p.fill('#prov-publisher', 'Me'); p.locator('select[aria-label="What lets you use it"]').select_option('own_data')
                        p.fill('#prov-unit', 'people'); p.check('#prov-attest')
                    p.check('#trust-ack')
                    pop_box = form.locator('.value-row', has_text='Population').locator('input[type=checkbox]')
                    if not pop_box.is_checked():
                        pop_box.check()                     # the case Ryan's file hits: the reader guessed both number columns as values
                    p.get_by_role('button', name='These are right').click()
                    p.wait_for_timeout(500)
                    check('Population is also ticked as a value. Untick it under Columns of values.' in p.inner_text('.uploads-panel') and form.count() == 1,
                          'population still ticked as a value: refused in words, nothing saved ' + repr(form.locator('.app-error, [role=alert]').all_inner_texts()[:3]))
                    pop_box.uncheck()
                    hom_box = form.locator('.value-row', has_text='Homicides').locator('input[type=checkbox]')
                    if not hom_box.is_checked():
                        hom_box.check()
                    heads = form.locator('.upload-preview th').all_inner_texts()
                    check(heads == ['Place', 'Year', 'Homicides per 100,000 people'], f'the rate column: {heads}')
                    cells = [r.locator('td').nth(2).inner_text() for r in form.locator('.upload-preview tbody tr').all()]
                    check(cells == ['15', '22.5', '0', 'left out: no usable population'], f'the rates, and the row with no usable population: {cells}')
                    form.locator('select[aria-label="Show as"]').select_option(label='per 1,000 people')
                    check(form.locator('.upload-preview th').nth(2).inner_text() == 'Homicides per 1,000 people', 'Show as per 1,000 people changes the column')
                    check(not p.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'no sideways scroll')
                    form.locator('.upload-preview-box').scroll_into_view_if_needed(); p.screenshot(path=str(OUT / f'{name}-2-rate.png'))      # the viewport: element shots of the tabbed panel come out clipped
                    p.uncheck('#trust-ack')
                    p.get_by_role('button', name='These are right').click()
                    p.wait_for_timeout(500)
                    check('Tick the box to use this data anyway.' in p.inner_text('.uploads-panel') and form.count() == 1, 'the trust box still stops the confirm')
                    p.check('#trust-ack')
                    p.get_by_role('button', name='These are right').click()
                    p.wait_for_selector('.upload-card button:has-text("Use in this film")', timeout=15000)
                    check(True, 'with the box ticked and population unticked as a value, the confirm goes through')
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
