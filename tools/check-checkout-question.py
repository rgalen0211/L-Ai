"""The checkout question (WEB 12-03, the page half of the Ohio tax correction): playwright's OWN chromium (never channel chrome), mock mode, LOCAL server only. Run ONE at a time.
Exercises #/credits: pressing Buy opens the question and moves focus into it; Continue with nothing answered says word 13 and sends nothing; a business purchase from Ohio needs a county
(the ZIP narrows the list); a personal purchase goes through (and never carries a county); the server's refusal shows as word 15 / word 16 and the step stays open; Back and Escape close it
and return focus to the button; keyboard only; a Subscribe button opens the same question; Manage plan opens none; 390 px has no sideways scroll. Writes screenshots under its outdir.
Not part of the node suite (needs the browser).

    python tools/check-checkout-question.py [outdir]        (default <worktree>/tmp-checkout-question-shots, inside this worktree; delete it when done)
"""
import http.server
import socketserver
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'tmp-checkout-question-shots'
BASE = ''


def serve():
    global BASE
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(ROOT), **k)

        def log_message(self, *a):
            pass

        def end_headers(self):
            self.send_header('Cache-Control', 'no-store')
            super().end_headers()
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)
    BASE = f'http://127.0.0.1:{srv.server_address[1]}'
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


FOCUS = "() => { const a = document.activeElement; return a ? (a.id || a.textContent.trim().slice(0, 40) || a.tagName) : ''; }"


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    OUT.mkdir(parents=True, exist_ok=True)
    srv = serve()
    ok = True

    def check(cond, what):
        nonlocal ok
        print(('  ok   ' if cond else '  FAIL ') + what)
        ok = ok and bool(cond)
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            for width, height in ((1280, 900), (390, 844)):
                print(f'-- {width} px')
                ctx = b.new_context(viewport={'width': width, 'height': height}, has_touch=width < 500)
                page = ctx.new_page()
                errors = []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(f'{BASE}/app/?mock#/credits', wait_until='load')
                page.wait_for_selector('.offer button', timeout=20000)
                buy = page.locator('.offer button', has_text='Buy').first
                panel = page.locator('form.checkout-question')
                check(panel.count() == 0, 'no question before anything is pressed')
                buy.click()
                check(panel.count() == 1 and panel.is_visible(), 'Buy opens the question')
                check(page.evaluate(FOCUS).endswith('-title') or page.evaluate("() => document.activeElement.closest('form.checkout-question') !== null"), 'focus moved into the question')
                text = panel.inner_text()
                for w in ('Before you buy', 'Who is this purchase for?', 'My business', 'Me, for personal use', 'Where will you use Ryagram?', 'Country', 'We keep a record of your answer with your purchase.', 'Continue to payment', 'Back'):
                    check(w in text, f'shows "{w}"')
                check(page.locator('form.checkout-question input[type=radio]:checked').count() == 0, 'nothing is pre-selected (use)')
                check(page.eval_on_selector('form.checkout-question select[name=country]', 'e => e.value') == '', 'nothing is pre-selected (country)')
                check(not page.locator('form.checkout-question select[name=state]').is_visible(), 'State is hidden until the country is the United States')
                check(not page.locator('form.checkout-question select[name=county]').is_visible(), 'County is hidden until an Ohio business purchase')
                labels = page.eval_on_selector_all('form.checkout-question select, form.checkout-question input[type=text]', "els => els.map(e => !!document.querySelector('label[for=\"' + e.id + '\"]'))")
                check(all(labels), 'every field has a label')
                page.screenshot(path=str(OUT / f'open-{width}.png'), full_page=True)
                # unanswered
                page.locator('form.checkout-question button[type=submit]').click()
                errs = [t for t in page.locator('form.checkout-question .cq-error:visible').all_inner_texts()]
                check(len(errs) >= 2 and all(e == 'Please choose one to continue.' for e in errs), f'unanswered says word 13 under each part ({errs})')
                check(page.locator('form.checkout-question').count() == 1 and '#/credits?paid' not in page.evaluate('location.hash'), 'and nothing was sent (still the question, no paid return)')
                # US + Ohio + business: county required, the ZIP narrows
                page.check('form.checkout-question input[value=business]')
                page.select_option('form.checkout-question select[name=country]', 'US')
                check(page.locator('form.checkout-question select[name=state]').is_visible(), 'State shows for the United States')
                page.locator('form.checkout-question button[type=submit]').click()
                check('Please choose one to continue.' in panel.inner_text() and page.locator('form.checkout-question .cq-error:visible').count() >= 1, 'US without a state is told')
                page.select_option('form.checkout-question select[name=state]', 'OH')
                check(page.locator('form.checkout-question select[name=county]').is_visible() and page.locator('form.checkout-question input[name=zip]').is_visible(), 'Ohio business shows ZIP and County')
                check(page.locator('form.checkout-question select[name=county] option').count() == 89, 'all 88 Ohio counties are the choices (plus the prompt)')
                page.locator('form.checkout-question button[type=submit]').click()
                check(page.locator('form.checkout-question .cq-error:visible').count() == 1 and '#/credits?paid' not in page.evaluate('location.hash'), 'Ohio business with no county is told, nothing sent')
                page.fill('form.checkout-question input[name=zip]', '43001')
                page.wait_for_function("() => document.querySelectorAll('form.checkout-question select[name=county] option').length === 3", timeout=5000)
                opts = page.eval_on_selector_all('form.checkout-question select[name=county] option', 'o => o.map(x => x.textContent)')
                check(opts == ['Choose your county', 'Franklin', 'Licking'], f'a ZIP narrows the counties ({opts})')
                # personal: the county never travels
                page.select_option('form.checkout-question select[name=county]', 'Licking')
                page.check('form.checkout-question input[value=personal]')
                check(not page.locator('form.checkout-question select[name=county]').is_visible(), 'personal hides the county')
                page.screenshot(path=str(OUT / f'filled-{width}.png'), full_page=True)
                if width == 1280:
                    # the error line: the server's refusal keeps the step open
                    page.evaluate("() => { window.ryagramMockCheckoutRefusal = { error: 'Choose the Ohio county where you will use Ryagram.', code: 'county_required' }; }")
                    page.locator('form.checkout-question button[type=submit]').click()
                    page.wait_for_selector('form.checkout-question .cq-failure:visible', timeout=5000)
                    check(page.inner_text('form.checkout-question .cq-failure') == 'Couldn’t save your answer just now. Try again.', 'a fixable refusal reads word 15')
                    check(panel.count() == 1, 'the step stays open after a refusal')
                    page.evaluate("() => { window.ryagramMockCheckoutRefusal = { error: 'Tax is not set up.', code: 'tax_not_ready' }; }")
                    page.locator('form.checkout-question button[type=submit]').click()
                    page.wait_for_function("() => document.querySelector('form.checkout-question .cq-failure').textContent.startsWith('Buying is not')", timeout=5000)
                    check(page.inner_text('form.checkout-question .cq-failure') == 'Buying is not available just now. Try again later.', 'tax_not_ready reads word 16')
                    page.evaluate("() => { window.ryagramMockCheckoutRefusal = { error: 'You already have a plan. Use Manage plan to change or cancel it.', code: null }; }")
                    page.locator('form.checkout-question button[type=submit]').click()
                    page.wait_for_function("() => document.querySelector('form.checkout-question .cq-failure').textContent.startsWith('You already')", timeout=5000)
                    check(True, 'any other refusal shows the server\u2019s plain sentence in the same place')
                    page.screenshot(path=str(OUT / f'refused-{width}.png'), full_page=True)
                # personal goes through
                before = page.evaluate('location.hash')
                page.locator('form.checkout-question button[type=submit]').click()
                try:
                    page.wait_for_function("() => location.hash.startsWith('#/credits?paid=')", timeout=8000)
                    went = True
                except Exception:
                    went = False
                check(went, 'a personal answer goes through to the (mock) checkout hand-off')
                page.goto(f'{BASE}/app/?mock#/credits', wait_until='load')
                page.wait_for_selector('.offer button', timeout=20000)
                # keyboard: focus returns
                buy = page.locator('.offer button', has_text='Buy').first
                buy.focus(); page.keyboard.press('Enter')
                check(panel.count() == 1, 'Enter on Buy opens the question (keyboard)')
                page.keyboard.press('Escape')
                check(panel.count() == 0, 'Escape closes it')
                check(page.evaluate("() => document.activeElement.textContent.trim()") == 'Buy', 'and focus is back on the Buy button')
                buy.focus(); page.keyboard.press('Enter')
                page.locator('form.checkout-question button', has_text='Back').click()
                check(panel.count() == 0 and page.evaluate("() => document.activeElement.textContent.trim()") == 'Buy', 'Back closes it and returns focus to Buy')
                # keyboard only through the whole form: Tab to the radio, Space, Tab to country, type, Enter
                buy.focus(); page.keyboard.press('Enter')
                page.keyboard.press('Tab'); page.keyboard.press('Space')
                check(page.locator('form.checkout-question input[type=radio]:checked').count() == 1, 'Tab then Space chooses a use (keyboard only)')
                page.keyboard.press('Tab'); page.keyboard.press('ArrowDown')            # a chosen radio group is one Tab stop
                check(page.evaluate("() => document.activeElement.name") == 'country' and page.eval_on_selector('form.checkout-question select[name=country]', 'e => e.value') != '', 'Tab reaches Country and the arrow keys choose in it (keyboard only)')
                # a plan opens the same question, only one at a time
                sub = page.locator('.offer button', has_text='Subscribe').first
                if sub.count():
                    page.locator('[role=tab]', has_text='Monthly plans').first.click()          # plans sit on the second flip page
                    page.wait_for_function("() => !document.querySelector('#section-plans').inert", timeout=5000)
                    sub.click(timeout=8000)
                    check(panel.count() == 1, 'Subscribe opens the question too (and only one is open at a time)')
                    page.keyboard.press('Escape')
                    check(page.evaluate("() => document.activeElement.textContent.trim()") == 'Subscribe', 'Escape returns focus to Subscribe')
                manage = page.locator('button', has_text='Manage plan')
                if manage.count():
                    manage.click()
                    check(panel.count() == 0, 'Manage plan opens no question')
                check(not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), 'no sideways scroll')
                check(not errors, f'no page errors {errors}')
                ctx.close()
            b.close()
    finally:
        srv.shutdown(); srv.server_close()
    print('RESULT:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
