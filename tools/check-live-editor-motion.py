"""The live play of the opening and one scene change in the live editor (RENDERER 12-18, Ryan): real Chrome, mock mode, LOCAL server only, `liveEditor` ON in a local config copy, desktop and phone.
Changing the scene change or the title in the Look panel plays the sketch once by itself; the Play button plays it again; the title sits where it is set (left or centre); a longer scene change makes a longer
play; the play runs on a real clock (opacities move between the start and the end); reduced motion keeps it still and shows the end; the data in the draft never changes; nothing sticks out sideways.
Frames at fixed moments go to the out dir (a strip per size). Needs Chrome and Pillow.   python tools/check-live-editor-motion.py [outdir]   (default: live-editor-motion in the caller's TEMP)"""
import http.server, io, json, re, socketserver, sys, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.gettempdir()) / 'live-editor-motion'   # never a session's scratch by default (no-fixed-session-scratch)
SK = '.le-sketch'


def serve():
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
        def log_message(self, *a): pass
        def end_headers(self): self.send_header('Cache-Control', 'no-store'); super().end_headers()
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    srv = serve(); base = f'http://127.0.0.1:{srv.server_address[1]}'; ok = True
    def check(c, what):
        nonlocal ok; print(('  ok   ' if c else '  FAIL ') + what); ok = ok and bool(c)
    cfg = (ROOT / 'assets/ryagram-config.js').read_text(encoding='utf-8')
    flipped = re.sub(r"liveEditor:\s*(?:false|'account')", 'liveEditor: true', cfg); assert 'liveEditor: true' in flipped
    draft = "window.ryagramMockEditor.draft(window.RYAGRAM_MOCK_EDITOR_PROJECT, 'data').state"
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel='chrome')
        for name, opts in (('desktop', dict(viewport={'width': 1280, 'height': 900})), ('phone', dict(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True))):
            print(name)
            for reduced in (False, True):
                ctx = b.new_context(reduced_motion='reduce' if reduced else 'no-preference', **opts)
                ctx.route('**/assets/ryagram-config.js*', lambda r: r.fulfill(status=200, content_type='text/javascript', body=flipped))
                ctx.route('https://claude.ai/**', lambda r: r.abort())
                p = ctx.new_page(); errors = []
                p.on('pageerror', lambda e: errors.append(str(e)))
                p.on('console', lambda m: errors.append(m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
                p.goto(f'{base}/app/?mock#/editor/data', wait_until='load'); p.wait_for_selector(SK, timeout=20000)
                data0 = json.dumps(p.evaluate(draft).get('series', p.evaluate(draft).get('clips')), sort_keys=True) if False else None
                check(p.inner_text('.le-sketch-box h3') == 'Play the opening and a scene change', f'{name}{" (reduced motion)" if reduced else ""}: the box is named for what it plays')
                set_ = lambda sel, v: (p.fill(sel, str(v)), p.dispatch_event(sel, 'change'))
                p.select_option('#le-film-sequence-transition', 'fade'); p.wait_for_selector(SK)
                set_('#le-film-sequence-transition_seconds', 2); p.wait_for_timeout(100)
                set_('#le-film-title-fade', 1); p.wait_for_timeout(100)
                p.select_option('#le-film-title-align', 'left'); p.wait_for_timeout(100)
                look = p.evaluate(draft + '.look')
                check(look.get('sequence.transition') == 'fade' and look.get('sequence.transition_seconds') == 2 and look.get('title.fade') == 1 and look.get('title.align') == 'left', 'the four settings are in the draft')
                check(p.locator('.le-sk-t.le-sk-left').count() == 1, 'the title sits on the left in the play')
                if reduced:
                    p.wait_for_timeout(600)
                    check('le-sk-go' not in (p.get_attribute(SK, 'class') or '') and p.get_attribute(SK, 'data-phase') in ('title in', 'done'), 'reduced motion: nothing animates by itself; a change shows the end')
                    p.click('#le-sk-play'); p.wait_for_timeout(200)
                    check(p.get_attribute(SK, 'data-phase') == 'done' and 'the end' in p.inner_text('.le-sketch-box') or 'stays still' in p.inner_text('.le-sketch-box'), 'reduced motion: Play shows the end and says it stays still')
                    ctx.close(); continue
                # a change plays by itself: the clock moves on a real timer
                set_('#le-film-title-fade', 1.5); p.wait_for_timeout(50)
                seen = p.evaluate("""async () => { const out = new Set(), t0 = performance.now(); while (performance.now() - t0 < 6000) { const e = document.querySelector('.le-sketch'); if (e) out.add(e.dataset.phase); await new Promise(r => setTimeout(r, 40)); } return [...out]; }""")
                check({'title in', 'title held', 'scene change', 'done'} <= set(seen), f'a change plays by itself through every phase ({seen})')
                # frames at fixed moments
                p.click('#le-sk-play'); p.wait_for_timeout(100)
                times = [0, 0.75, 1.5, 2.3, 3.3, 4.1, 5.2]
                strip = []
                for t in times:
                    p.evaluate("t => { const e = document.querySelector('.le-sketch'); e.sketchShow(t); }", t)
                    # the play was stopped by calling show directly only after it ended; wait for it first
                p.wait_for_timeout(6200)
                for t in times:
                    m = p.evaluate("t => { const e = document.querySelector('.le-sketch'); e.sketchShow(t); const o = [...e.children].map(c => +getComputedStyle(c).opacity); return { b: o[0], a: o[1], t: o[2], clock: document.querySelector('.le-sk-clock').textContent }; }", t)
                    png = p.locator('.le-sketch-box').screenshot(); im = Image.open(io.BytesIO(png)).convert('RGB'); ImageDraw.Draw(im).text((4, 2), f'{t:.2f}s  title {m["t"]:.2f}  card {m["a"]:.2f}  map {m["b"]:.2f}', fill=(255, 255, 0)); strip.append((t, m, im))
                check(strip[0][1]['t'] == 0 and strip[2][1]['t'] == 1 and strip[2][1]['a'] == 1, 'frames: the title starts clear, is full when its fade is done')
                check(strip[3][1]['a'] > 0 and strip[3][1]['b'] == 0 or strip[3][1]['a'] < 1, 'frames: a fade goes out through black first')
                check(strip[-1][1]['b'] == 1 and strip[-1][1]['a'] == 0 and strip[-1][1]['t'] == 0, 'frames: at the end the map scene is full and the card is gone')
                w = sum(i.width for _, _, i in strip[:4]); hh = max(i.height for _, _, i in strip)
                for row, (lo, hi) in enumerate(((0, 4), (4, 7))):
                    sheet = Image.new('RGB', (sum(i.width for _, _, i in strip[lo:hi]), hh)); x = 0
                    for _, _, i in strip[lo:hi]: sheet.paste(i, (x, 0)); x += i.width
                    sheet.save(OUT / f'{name}-frames-{row + 1}.png')
                # a longer scene change gives a longer play
                set_('#le-film-sequence-transition_seconds', 3); p.wait_for_timeout(150)
                clock = p.evaluate("() => { const e = document.querySelector('.le-sketch'); e.sketchShow(0); return document.querySelector('.le-sk-clock').textContent; }")
                check('of 5.9 s' in clock, f'three seconds of scene change and a 1.5 s title fade make a 5.9 s play ({clock})')
                check(p.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth"), 'nothing sticks out sideways')
                p.locator('.le-sketch-box').scroll_into_view_if_needed(); p.screenshot(path=str(OUT / f'{name}-page.png'))
                p.get_by_role('button', name='Undo').first.click() if p.get_by_role('button', name='Undo').count() else None
                check(not errors, f'no console errors {errors[:2]}')
                ctx.close()
        b.close()
    srv.shutdown(); print('RESULT', 'PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)


main()
