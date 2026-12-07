"""THE FIRST DATA FILM ON A FRESH ACCOUNT (GAMES 12-06, overnight item 2; the first-film path's "tested on a fresh account"), real Chrome, mock mode with
NO projects (?mock&empty), LOCAL server only, `uploads` switched on in a LOCAL copy of the config, desktop and phone. Two ways a new person makes a first film:

  A. From a description: Your projects (empty) -> "Make your first film" -> Describe your film -> type -> Use this data -> the Review with the note (Pace 2; then Back to the
     film type, Bar race, Top N 5 in the story, and Back to the map, where Top N goes away) ->
     "Make the film and a free contact sheet" -> Version 1 -> the free first picture strip (what was free, what the full film uses, how to buy).
  B. From their own file: Describe your film -> Use my own data -> Name your film -> Create -> the new film opens on Advanced with the upload ->
     an invented file in Ryan's shape (state, county, fips, year, homicides, population; Examplia counties, fips 99xxx, every number made up) -> rights tick ->
     Upload -> the columns (fips as the place, year, counties in a state, homicides, population for rates) -> the preview per 100,000 -> the trust tick ->
     These are right -> Use in this film -> Make contact sheet -> the free first picture strip.
  C. From a ready-made film, as the tutorial links them (#/build/ready): EACH ready-made start the catalog offers (in mock: Housing, Health, Work), each on its
     own fresh account -> one click -> the Review with the data, years and title filled -> Make the film and a free contact sheet -> Version 1 -> the strip.

At every screen: no sideways scroll; on the phone every button and field 44 px or more; at the end no page error. Writes screenshots. Not part of the node suite.

    python tools/check-first-data-film.py [outdir]        (default: first-data-film-shots in the system temp folder)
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
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / 'first-data-film-shots'
RYAN_CSV = ('state,county,fips,year,homicides,population\n'
            'Examplia,Alder County,99001,2019,14,150000\nExamplia,Birch County,99003,2019,3,73000\nExamplia,Cedar County,99005,2019,0,9000\n')
POP = 'select[aria-label="Population, for rates (optional)"]'
BIG = r"""() => {
  const out = [];
  const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && !el.closest('[hidden],[aria-hidden=true]'); };
  for (const el of document.querySelectorAll('main button, main select, main summary, main input:not([type=hidden]):not([type=radio]):not([type=checkbox]):not([type=file]), main a.button')) {
    if (!vis(el) || el.id === 'mock-outcome' || el.closest('.mock-bar')) continue;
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
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)          # its own port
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
    flipped = re.sub(r'uploads:\s*false', 'uploads: true', cfg)
    tmp = Path(tempfile.mkdtemp())
    rf = tmp / 'ryan-shape-invented.csv'
    rf.write_text(RYAN_CSV, encoding='utf-8')
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel='chrome')
            try:
                for name, opts in (('desktop', dict(viewport={'width': 1280, 'height': 900})),
                                   ('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True))):
                    for way in ('A', 'B', 'C-housing', 'C-health', 'C-work'):
                        print(f'-- {name}, way {way}')
                        ctx = b.new_context(**opts)
                        ctx.route('**/assets/ryagram-config.js*', (lambda body: (lambda route: route.fulfill(status=200, content_type='text/javascript', body=body)))(flipped))
                        p = ctx.new_page()
                        errors = []
                        p.on('pageerror', lambda e: errors.append(str(e)))
                        p.on('dialog', lambda d: d.accept())
                        n = [0]

                        def screen(label):
                            n[0] += 1
                            p.wait_for_timeout(300)
                            check(not p.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), f'{label}: no sideways scroll')
                            if name == 'phone':
                                small = p.evaluate(BIG)
                                check(not small, f'{label}: every button and field 44 px or more {small}')
                            p.screenshot(path=str(OUT / f'{name}-{way}{n[0]}-{re.sub("[^a-z0-9]+", "-", label.lower())}.png'))

                        p.goto(f'{base}/app/?mock&empty#/', wait_until='load')
                        p.wait_for_selector('h1:has-text("Your projects")', timeout=20000)
                        check(p.locator('#first-film').count() == 1, 'a fresh account sees "Make your first film"')
                        screen('your projects, empty')
                        p.click('#first-film')
                        p.wait_for_selector('main h1:visible:has-text("Describe your film")', timeout=15000)
                        screen('describe your film')
                        if way.startswith('C-'):
                            p.evaluate("location.hash = '#/build/ready'")          # the ready-made films, as the tutorial links them
                            p.wait_for_selector('h2:has-text("Start from a ready-made film")', timeout=15000)
                            offered = sorted(p.eval_on_selector_all('.builder-start', 'els => els.map(e => e.dataset.start)'))
                            check(offered == ['health', 'housing', 'work'], f'the ready-made films the mock catalog allows {offered}')
                            screen('ready-made films')
                            p.click(f'.builder-start[data-start="{way[2:]}"]')
                            p.wait_for_selector('.builder-summary', timeout=15000)
                            summary = p.inner_text('.builder-summary')
                            check(' to ' in summary and 'Source:' in p.inner_text('main') and 'Licence:' in p.inner_text('main'), f'one click lands on the Review, filled, with source and licence ({summary[:90]!r})')
                            screen('the review')
                            p.click('button:has-text("Make the film and a free contact sheet")')
                        elif way == 'A':
                            p.fill('#dsc-text', 'new homes built in my county since 2000')
                            p.wait_for_selector('[data-use="bps_county_permits"]', timeout=10000)
                            p.click('[data-use="bps_county_permits"]')
                            p.wait_for_selector('[data-from-note]', timeout=15000)
                            check('From your description' in p.inner_text('[data-from-note]'), 'Use this data opens the Review with the note')
                            check('2000 to 2024' in p.inner_text('.builder-summary'), 'the years written in the sentence ("since 2000") are the film\'s years')
                            p.wait_for_selector('[data-adjust]', timeout=10000)          # mockup 4: adjust the film
                            adj = p.inner_text('[data-adjust]')
                            check('Only the controls this kind of film supports are shown.' in adj and 'film about 25 seconds' in adj and 'Not offered for this film:' in adj, f'the adjust block, in the mockup\'s words ({adj[:140]!r})')
                            p.fill('#bd-pace', '2'); p.locator('#bd-pace').dispatch_event('change')
                            p.wait_for_function("document.querySelector('[data-film-length]').textContent.includes('50 seconds')", timeout=5000)
                            check('"hold_seconds": 2' in p.input_value('#bd-story'), 'Pace 2 writes hold_seconds 2 into the story that Make sends')
                            screen('the review')

                            def to_type_and_back(kind):          # Review -> Back x3 -> What kind of film? -> pick -> Next x3 -> Review
                                for _ in range(3):
                                    p.click('.builder-nav button:has-text("Back")')
                                p.wait_for_selector('h2:has-text("What kind of film?")', timeout=10000)
                                p.check(f'input[name="bd-type"][value="{kind}"]')
                                for _ in range(3):
                                    p.click('.builder-nav button:has-text("Next")')
                                p.wait_for_selector('[data-adjust]', timeout=15000)

                            to_type_and_back('bars')          # mockup 4's Top N, on a bar race of the same data
                            adj = p.inner_text('[data-adjust]')
                            check(p.locator('#bd-top').count() == 1 and 'Top N (only for bar races)' not in adj, f'a bar race shows Top N and no longer lists it as not offered ({adj[:160]!r})')
                            p.fill('#bd-top', '5'); p.locator('#bd-top').dispatch_event('change')
                            p.wait_for_function("document.querySelector('#bd-story').value.includes('\"top_n\": 5')", timeout=5000)
                            check(True, 'Top N 5 writes settings.top_n 5 into the story that Make sends')
                            screen('the review, bar race')
                            to_type_and_back('map')          # back to the map: Top N goes away again
                            check(p.locator('#bd-top').count() == 0 and 'Top N (only for bar races)' in p.inner_text('[data-adjust]'), 'the map hides Top N again')
                            p.click('button:has-text("Make the film and a free contact sheet")')
                        else:
                            p.click('a[data-own-data]')
                            p.wait_for_selector('#od-title', timeout=15000)
                            screen('use my own data')
                            p.fill('#od-title', 'My county data')
                            p.click('form:has(#od-title) button[type="submit"]')
                            p.wait_for_selector('#upload-file', state='visible', timeout=15000)
                            check('Add your spreadsheet here' in p.inner_text('#advanced-panel .form-note'), 'the new film opens on its upload, and says so')
                            screen('the upload')
                            p.set_input_files('#upload-file', str(rf))
                            if not p.is_checked('#upload-rights'):
                                p.check('#upload-rights')
                            p.get_by_role('button', name='Upload').click()
                            p.wait_for_selector('.mapping-form', timeout=20000)
                            form = p.locator('.mapping-form')
                            form.locator('select[aria-label="The place column"]').select_option('2')
                            form.locator('select[aria-label="The period column"]').select_option('3')
                            form.locator('input[type=radio][value="us_counties"]').check()
                            form.locator('select[aria-label="Column with the state"]').select_option('0')
                            for col in ('fips', 'population', 'county'):
                                box = form.locator('.value-row', has_text=re.compile('^' + col)).locator('input[type=checkbox]')
                                if box.count() and box.first.is_checked():
                                    box.first.uncheck()
                            hom = form.locator('.value-row', has_text=re.compile('^homicides')).locator('input[type=checkbox]')
                            if not hom.is_checked():
                                hom.check()
                            form.locator(POP).select_option(label='population')
                            heads = form.locator('.upload-preview th').all_inner_texts()
                            check(heads == ['Place', 'Year', 'homicides per 100,000 people'], f'the preview reads per 100,000 {heads}')
                            if p.locator('#prov-publisher').count():
                                p.fill('#prov-publisher', 'Me'); p.locator('select[aria-label="What lets you use it"]').select_option('own_data')
                                p.fill('#prov-unit', 'people'); p.check('#prov-attest')
                            p.check('#trust-ack')
                            form.locator('.upload-preview-box').scroll_into_view_if_needed()
                            screen('the columns and the preview')
                            p.get_by_role('button', name='These are right').click()
                            use = p.locator('.upload-card button:has-text("Use in this film")')
                            use.first.wait_for(timeout=15000)
                            use.first.click()
                            p.wait_for_function("document.body.innerText.includes('Your data is now this film')", timeout=15000)
                            check(True, 'Use in this film: the data is the film’s data')
                            p.get_by_role('tab', name=re.compile('Make it')).click()
                            p.wait_for_timeout(1500)          # let the slide finish: a click mid-slide scrolls the hidden viewport sideways (a test artifact, not what a tap does)
                            sheet = p.locator('button:has-text("Make contact sheet")')
                            check(sheet.count() >= 1 and sheet.first.is_enabled(), 'Make contact sheet is there and on')
                            sheet.first.click()
                        p.wait_for_selector('h1:has-text("Version 1")', timeout=20000)
                        p.wait_for_selector('.next-strip:not([hidden])', timeout=40000)
                        strip = p.inner_text('.next-strip')
                        check('free' in strip and 'credits' in strip and 'Buy credits' in strip, f'the free first picture, and how the full film is paid ({strip[:120]})')
                        check('$' not in strip, 'and no money on the page')
                        p.evaluate("window.scrollTo(0, document.querySelector('.next-strip').getBoundingClientRect().top + scrollY - 160)"); p.wait_for_timeout(900)          # page scroll only (scrollIntoView would also slide the section carousel sideways)
                        screen('the first picture')
                        check(not p.evaluate("[...document.querySelectorAll('.flip-viewport')].some(e => e.scrollLeft)"), 'the sections sit straight (no half-shifted panel)')
                        check(not errors, f'no page errors {errors[:3]}')
                        ctx.close()
            finally:
                b.close()
    finally:
        srv.shutdown(); srv.server_close()
    print('PASS' if ok else 'FAIL', '- screenshots in', OUT)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
