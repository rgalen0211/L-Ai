"""The S1 WATCH-ALONG on the Games host screen (assets/app-games.js with assets/game-watch.js) in real Chrome, LOCAL server and the TEST-ONLY relay (tools/game-relay.mjs) only,
desktop (1280 px) and phone (390 px): the lobby offers "Watch along with your own stream"; a MADE-UP subtitle file picked from this computer gives its rounds and first pause
time; a bad time is refused in words; Set shows the TV's time paused; Playing makes the clock run (the shown time moves on by itself); the subtitle file never leaves the page
(no request carries its text); no outside request; no sideways scroll; no console errors. Screenshots go to the folder named by --shots (default: none).
    python tools/check-game-watch.py [--shots <folder>]"""
import http.server, json, os, re, socketserver, subprocess, sys, tempfile, threading, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
GOLD = json.loads((ROOT / 'tests/fixtures/game-watch-golden.json').read_text(encoding='utf-8'))
EP = GOLD['cases'][0]['text']
SHOTS = Path(sys.argv[sys.argv.index('--shots') + 1]) if '--shots' in sys.argv else None
SCRIPTS = ['game-score.js', 'game-rounds.js', 'game-gap-rounds.js', 'game-watch.js', 'game-names.js', 'game-room.js', 'app-games.js']
SHEETS = ''.join(re.findall(r'<link rel="stylesheet" href="/assets/[^"]+">', (ROOT / 'app/index.html').read_text(encoding='utf-8')))          # the page's own sheets (WEB 11-29)
HARNESS = ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>watch check</title>'
           + SHEETS + '<body><main><div class="games-host" id="slot"></div></main>'
           + ''.join(f'<script src="/assets/{s}"></script>' for s in SCRIPTS) +
           '<script>function h(tag, attrs, ...kids){const el=document.createElement(tag);for(const [k,v] of Object.entries(attrs||{})){if(v==null||v===false)continue;'
           'if(k.startsWith("on"))el.addEventListener(k.slice(2),v);else if(k==="class")el.className=v;else el.setAttribute(k,v===true?"":v);}'
           'for(const c of kids.flat()){if(c!=null&&c!==false)el.append(c);}return el;}'
           'window.host=window.ryagramGamesHost.mount(document.getElementById("slot"),{h,Room:window.ryagramGameRoom,Score:window.ryagramGameScore,Rounds:window.ryagramGameRounds,cfg:{},Switches:{featureOn:function(n){return n==="gameWatch";}}});'
           '</script></body></html>')
FAILED = []


def check(ok, what):
    print(('  OK    ' if ok else '  FAIL  ') + what, flush=True)
    if not ok:
        FAILED.append(what)


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.split('?')[0] == '/__watch.html':
            body = HARNESS.encode('utf-8')
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(body))); self.end_headers()
            self.wfile.write(body); return
        super().do_GET()
    def end_headers(self):
        self.send_header('Cache-Control', 'no-store'); super().end_headers()


srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), H)          # its own port: a fixed one can be bound twice at once on Windows
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
relay = subprocess.Popen(['node', str(ROOT / 'tools/game-relay.mjs'), '0'], stdout=subprocess.PIPE, text=True)
try:
    line = relay.stdout.readline()
    rport = int(re.search(r'RELAY (\d+)', line).group(1))
    tmp = Path(tempfile.mkdtemp(prefix='ryagram-watch-check-'))
    srt = tmp / 'Made Up S03E07.srt'
    FIND_LINE = 'On day 30 the purple volcano juggled my squeaky teapot again'          # made up and said once: the episode repeats every 20 days otherwise
    EP = re.sub(r'On day 30 [^\r\n]+', FIND_LINE, EP, count=1)
    srt.write_text(EP, encoding='utf-8')
    with sync_playwright() as pw:
        chrome = os.environ.get('RYAGRAM_TEST_CHROME')
        b = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch(channel='chrome')
        for width, height in ((1280, 900), (390, 844)):
            p = b.new_page(viewport={'width': width, 'height': height})
            errors, outside, carried = [], [], []
            p.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
            p.on('pageerror', lambda e: errors.append(str(e)))
            def seen(r):
                if not r.url.startswith(('http://127.0.0.1', 'data:', 'blob:')):
                    outside.append(r.url)
                if 'walrus borrowed' in (r.post_data or '') or 'walrus%20borrowed' in r.url:
                    carried.append(r.url)
            p.on('request', seen)
            p.goto(f'http://127.0.0.1:{PORT}/__watch.html?relay=http://127.0.0.1:{rport}#/d/games')
            p.wait_for_selector('#gh-code', timeout=15000)
            check(p.locator('#gh-mode-watch').count() == 1, f'{width}px: the lobby offers "Watch along with your own stream"')
            p.locator('#gh-mode-watch').check()
            p.wait_for_selector('#gw-file')
            check('never uploaded or saved' in p.locator('#gw-privacy').inner_text(), f'{width}px: the privacy line says the file stays on this device')
            check(p.locator('#gh-start').is_disabled(), f'{width}px: Deal the first round waits (no file, no player)')
            p.locator('#gw-file').set_input_files(str(srt))
            p.wait_for_function("document.querySelector('#gw-plan') && /rounds in this episode/.test(document.querySelector('#gw-plan').textContent)", timeout=10000)
            plan = p.locator('#gw-plan').inner_text()
            check(bool(re.match(r'^\d+ rounds in this episode\. The first pause is at \d+:\d\d \(TV time\)\.$', plan)), f'{width}px: the file gives its rounds and first pause: {plan}')
            p.fill('#gw-time', 'soon'); p.click('#gw-set')
            check('is not a time' in p.locator('#gw-note').inner_text(), f'{width}px: a bad time is refused in words')
            p.fill('#gw-time', '1:30'); p.click('#gw-set')
            p.wait_for_timeout(700)
            check(p.locator('#gw-tv').inner_text() == '1:30 (paused)', f'{width}px: Set shows the TV paused at 1:30')
            check(p.locator('#gw-say').inner_text().startswith('Paused at 1:30.'), f'{width}px: and says to press Playing')
            p.click('#gw-play')
            p.wait_for_timeout(2300)
            tv = p.locator('#gw-tv').inner_text()
            check(bool(re.match(r'^1:3[23] \(playing\)$', tv)), f'{width}px: Playing: the clock runs on by itself ({tv})')
            check(p.locator('#gw-say').inner_text().startswith('Next pause at '), f'{width}px: and counts down to the next pause')
            line = FIND_LINE
            p.fill('#gw-heard', line); p.click('#gw-find')
            p.wait_for_timeout(500)
            note = p.locator('#gw-note').inner_text()
            check(note.startswith('Found it: the TV is at ') and p.locator('#gw-tv').inner_text().endswith('(paused)'), f'{width}px: Find with a line just heard sets the clock there, paused: {note[:60]}')
            p.fill('#gw-heard', 'purple elephants dance slowly tomorrow'); p.click('#gw-find')
            p.wait_for_timeout(300)
            check('not in this episode' in p.locator('#gw-note').inner_text(), f'{width}px: Find with words not in the episode says so in words')
            sw = p.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
            check(sw, f'{width}px: no sideways scroll')
            if SHOTS:
                SHOTS.mkdir(parents=True, exist_ok=True)
                p.screenshot(path=str(SHOTS / f'watch-along-host-{width}.png'), full_page=True)
            box = p.evaluate("(() => { const b = document.querySelector('#gw-box'); const cs = b && getComputedStyle(b); return cs ? [cs.borderTopStyle, getComputedStyle(document.querySelector('#gw-say')).fontSize] : null; })()")
            check(bool(box) and box[0] != 'none', f'{width}px: the house styles reach the watch box (games-host and the page sheets are loaded): {box}')
            check(errors == [], f'{width}px: no console errors {errors[:2]}')
            check(outside == [], f'{width}px: no outside request {outside[:2]}')
            check(carried == [], f'{width}px: MUST-FAIL: no request carries the subtitle file\'s text')
            p.close()
        b.close()
finally:
    relay.terminate()
    srv.shutdown()
print('FAILED: ' + '; '.join(FAILED) if FAILED else 'ALL OK')
sys.exit(1 if FAILED else 0)
