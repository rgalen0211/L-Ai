"""Screenshots of the Ryagram pages INSIDE an AI chat, at the two chat widths and a phone (CONNECT, 2026-12-18; Ryan: the in-chat Ryagram should look as polished as the redesigned website).

    py -I tools/shoot-chat-look.py [outdir]    (needs node, playwright and its own headless chromium; TEMP/TMP on D:; offline: a stand-in host, nothing is fetched)

Pages: the home panel (view picker, upload your own data, look button), the account card, the compilation card and the chat editor on a data film (its Look controls).
Widths: Claude chat 672 px and ChatGPT chat 720 px are the ASSUMED widths of a reply column in each app (the apps do not publish them; the real host can differ), plus a 390 px phone.
The host behind the panel is drawn in each app's own dark chat colour (Claude #262624, ChatGPT #212121). Each page is cut to the height it reports to the host.
Exit 1 if a page throws, asks the network for anything, or scrolls sideways."""
import json
import os
import subprocess
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get('TEMP', '.')) / 'ryagram-chat-look'
APP = 'https://uselai.com/app/'
SIZES = [('claude', 672, '#262624'), ('chatgpt', 720, '#212121'), ('phone', 390, '#212121')]

# the editor check's own stand-in host and fixtures: everything before its main() (the file has no main guard, so it is not imported)
_src = (ROOT / 'tools' / 'check-chat-editor.py').read_text(encoding='utf-8').split('\ndef main():')[0]
cce = type('cce', (), {})()
_ns = {'__file__': str(ROOT / 'tools' / 'check-chat-editor.py'), '__name__': 'cce'}
sys.argv = [sys.argv[0]] + sys.argv[2:]
exec(compile(_src, 'check-chat-editor.py', 'exec'), _ns)
for _k in ('page_html', 'INIT', 'HOST', 'NAMES', 'PROJECT', 'SUMMARY'):
    setattr(cce, _k, _ns[_k])

JS = """
import { homeHtml, homeView } from %s;
import { cardHtml } from %s;
import { compilationHtml } from %s;
const rows = ['data_films', 'compilations', 'geo_intelligence', 'games', 'animation_studio', 'studio'].map((id, i) => ({ id, label: id, status: i === 0 ? 'working' : 'soon' }));
process.stdout.write(JSON.stringify({ home: homeHtml(%s), view: homeView(rows, ['myFilms']).data, card: cardHtml(%s), comp: compilationHtml(%s) }));
""" % tuple([json.dumps((ROOT / ('supabase/functions/connect-core/' + f)).as_uri()) for f in ('home_panel.ts', 'mcp_app.ts', 'compilation_card.ts')] + [json.dumps(APP)] * 3)
r = subprocess.run(['node', '--input-type=module', '-e', JS], capture_output=True, text=True, encoding='utf-8', cwd=str(ROOT))
if r.returncode:
    print(r.stderr)
    sys.exit(2)
BUILT = json.loads(r.stdout)

HOST = """<!doctype html><meta charset=utf-8><body style="margin:0;padding:16px 0;background:%s"><iframe id=f sandbox="allow-scripts" style="display:block;border:0;width:%dpx;height:300px"></iframe><script>
window.__in = [];
const f = document.getElementById('f');
addEventListener('message', ev => {
  if (ev.source !== f.contentWindow) return;
  const m = ev.data; if (!m || m.jsonrpc !== '2.0') return;
  window.__in.push(m);
  if (m.method === 'ui/initialize' && m.id !== undefined) f.contentWindow.postMessage({ jsonrpc: '2.0', id: m.id, result: { protocolVersion: '2026-01-26', hostInfo: { name: 'stand-in', version: '1' }, hostCapabilities: { message: { text: {} }, openLinks: {} } } }, '*');
  if (m.method === 'ui/notifications/size-changed') f.style.height = m.params.height + 'px';
});
window.__send = (s) => f.contentWindow.postMessage({ jsonrpc: '2.0', method: 'ui/notifications/tool-result', params: { structuredContent: s, content: [] } }, '*');
</script>"""

bad = []


def note(ok, what):
    print(('  ok   ' if ok else '  FAIL ') + what)
    if not ok:
        bad.append(what)


def simple(b, name, html, sc, size):
    label, width, ground = size
    ctx = b.new_context(viewport={'width': width, 'height': 900}, device_scale_factor=2)
    pg = ctx.new_page()
    errs, reqs = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('request', lambda q: reqs.append(q.url) if not q.url.startswith(('data:', 'about:', 'blob:')) else None)
    pg.set_content(HOST % (ground, width))
    pg.evaluate("(h) => { document.getElementById('f').srcdoc = h; }", html)
    pg.wait_for_function("window.__in.some(m => m.method === 'ui/notifications/initialized')", timeout=8000)
    pg.evaluate("(s) => window.__send(s)", sc)
    pg.wait_for_timeout(500)
    fr = pg.frames[1]
    over = fr.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
    note(over <= 0 and not errs and not reqs, '%s at %s (%d px): no sideways scroll (%s), no error (%s), no request (%s)' % (name, label, width, over, errs[:1], reqs[:1]))
    pg.locator('#f').screenshot(path=str(OUT / ('%s-%s.png' % (name, label))))
    ctx.close()


def editor(b, size):
    label, width, ground = size
    ctx = b.new_context(viewport={'width': width, 'height': 900}, device_scale_factor=2)
    h = ctx.new_page()
    errs, reqs = [], []
    h.on('pageerror', lambda e: errs.append(str(e)))
    h.on('request', lambda q: reqs.append(q.url) if not q.url.startswith(('data:', 'about:', 'blob:')) else None)
    doc = cce.page_html()
    fake_js = (ROOT / 'tests/fake-editor-rpcs.js').read_text(encoding='utf-8')
    names = cce.NAMES + ['editor_film_card']
    host = cce.HOST.replace('<body style="margin:0;background:#262624">', '<body style="margin:0;padding:16px 0;background:%s">' % ground)
    h.set_content(host.replace('__DOC__', json.dumps(doc).replace('</', '<' + chr(92) + '/')).replace('__NAMES__', json.dumps(names)).replace('__CTX__', json.dumps({'theme': 'dark', 'displayMode': 'inline', 'availableDisplayModes': ['inline']})))
    h.add_script_tag(content=fake_js)
    h.evaluate(cce.INIT, [cce.PROJECT, cce.SUMMARY])
    h.wait_for_function("window.__log.some(m => m.method === 'ui/notifications/initialized')", timeout=8000)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540"><rect width="960" height="540" fill="#14141a"/>'
           '<rect x="120" y="120" width="300" height="300" rx="18" fill="#23232d"/><rect x="460" y="180" width="380" height="240" rx="18" fill="#6fd1bd"/>'
           '<text x="60" y="80" fill="#f4f3ef" font-size="38" font-weight="800">New homes permitted, 2024</text></svg>')
    look = {'network.color': '#6fd1bd', 'network.base_color': '#c9a66b', 'network.context_color': '#5a5a66', 'state.fill': '#23232d', 'page.background': '#14141a'}
    card = {'schema': 1, 'basis': {'story_sha256': 'a' * 64, 'view': 'network', 'theme': 'dark3'}, 'look': look, 'frame': {'label': '2024', 'width': 960, 'height': 540, 'svg': svg}}
    h.evaluate("""(ans) => { const old = window.hostCall;
        window.hostCall = async (n, a) => { if (n !== 'editor_film_card') return old(n, a); window.__calls.push([n, a]);
          return { content: [{ type: 'text', text: 'ok' }], structuredContent: { data: ans } }; }; }""", {'state': 'ready', 'stale': False, 'built_sha256': 'a' * 64, 'card': card})
    h.evaluate("(sc) => openWith(sc)", {'project_id': cce.PROJECT, 'mode': 'data', 'title': 'New homes permitted per 1,000 residents'})
    fr = h.frames[1]
    try:
        fr.wait_for_selector('.le-panel', timeout=8000)
    except Exception:
        print('the editor drew no panel; the page says:', fr.inner_text('body')[:300], '| errors:', errs[:3])
        raise
    h.wait_for_timeout(1500)
    over = fr.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
    note(over <= 0 and not errs and not reqs, 'editor at %s (%d px): no sideways scroll (%s), no error (%s), no request (%s)' % (label, width, over, errs[:1], reqs[:1]))
    h.locator('#v').screenshot(path=str(OUT / ('editor-%s.png' % label)))
    ctx.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    chrome = os.environ.get('RYAGRAM_TEST_CHROME')
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch()
        try:
            for size in SIZES:
                simple(b, 'home', BUILT['home'], BUILT['view'], size)
                simple(b, 'account', BUILT['card'], {'account': 'alice.example.test', 'credits_available': 100, 'credits_held': 3, 'projects': [{'id': 'a', 'title': 'New homes permitted'}, {'id': 'b', 'title': 'Adult obesity by state'}]}, size)
                simple(b, 'compilation', BUILT['comp'], {'looked_up': True, 'has_request': True, 'request': {'phrase': 'great news', 'search': 'every', 'folders': ['My Videos', 'Holiday']}, 'run': {'state': 'matching', 'matches': 3, 'current': True}}, size)
                editor(b, size)
        finally:
            b.close()
    print('pictures in', OUT)
    if bad:
        print('FAILED:', len(bad))
        sys.exit(1)
    print('ALL OK')


main()
