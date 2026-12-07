"""Make a song: ONE flow, Plan my song -> look at every word -> Make my film (FACES 12-07, the owner's walk of the song page). THE REAL DIALOG IS NEVER SHOWN HERE (tkinter is stubbed before any
import, subprocess.run refuses a dialog command but lets ffmpeg and node through). Invented media only: a few seconds of generated sine tone and a generated test picture; no speech, no lyrics.
The real render() runs with a stand-in engine run (the film is an invented file); the real page script (tools/maker-song/song.js) runs under node in a small stand-in page.

  A  the real render(): the answer names the film's path, the maker's own last film is that film, the page's film route serves only it (token door, inside the films folder, an mp4, not too big)
  B  the page script: Plan my song, a progress card while it plans, the board with Make my film at the BOTTOM (and the top one) and Plan again, the card while the film renders, the film inline, the path, Open the folder
  C  the page script: a failing render, a film that cannot be fetched, a folder that will not open, an answer with no film
  D  the words, the files and the textarea (vertical only), and the old words are gone

    py -I -B tests/test_app_song_flow.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import time
import types
from pathlib import Path

# ---- no real dialog, even in-process: tkinter is replaced BEFORE anything imports it, and subprocess.run refuses a dialog command (FACES 12-07)
os.environ["RYAGRAM_NO_DIALOGS"] = "1"
_tk0 = types.ModuleType("tkinter")
_fd0 = types.ModuleType("tkinter.filedialog")
TK_HITS0 = []


def _no_tk_dialog0(*a, **k):
    TK_HITS0.append(1)          # nothing is drawn: it answers "cancelled" and the check at the end of the test FAILS
    return ""


_fd0.askdirectory = _fd0.askopenfilename = _fd0.askopenfilenames = _fd0.asksaveasfilename = _no_tk_dialog0
_tk0.filedialog = _fd0
_tk0.Tk = _no_tk_dialog0
sys.modules["tkinter"] = _tk0
sys.modules["tkinter.filedialog"] = _fd0
import subprocess as _sp0  # noqa: E402

_real_run0 = _sp0.run
DIALOG_REFUSED0 = []


def _no_dialog_run0(cmd, *a, **k):
    text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
    if "filedialog" in text or "askdirectory" in text or ("ryagram_folder_pick" in text and "--com" in text):
        DIALOG_REFUSED0.append(text[:60])
        raise AssertionError("a test tried to open a real file or folder dialog: stub every picker it can reach")
    return _real_run0(cmd, *a, **k)


_sp0.run = _no_dialog_run0
# ---- end guard

import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import desktop_maker as dm  # noqa: E402
import maker_song as ms  # noqa: E402

ok = True


def check(c, w):
    global ok
    print(("  ok   " if c else "  FAIL ") + w)
    if not c:
        ok = False


FF = shutil.which("ffmpeg")
NODE = shutil.which("node")
tmp = Path(tempfile.mkdtemp(prefix="flow-test-"))
films = tmp / "films"
films.mkdir()
media = tmp / "media"
media.mkdir()
if not NODE:
    print("  SKIPPED  node is not here: the page script cases (B, C) DID NOT RUN")
if not FF:
    print("  SKIPPED  ffmpeg is not here: the invented film is plain bytes and the real-mp4 case DID NOT RUN")


def make_film(path: Path) -> bool:
    """Invented: a generated test picture and a sine tone, two seconds. Nothing is spoken or sung."""
    if not FF:
        path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 600)
        return False
    p = subprocess.run([FF, "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "testsrc=duration=2:size=160x90:rate=12", "-f", "lavfi", "-i", "sine=frequency=300:duration=2", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-shortest", str(path)], capture_output=True, text=True)
    return p.returncode == 0


clip = media / "clip.mp4"
REAL_MP4 = make_film(clip)
check(clip.is_file() and clip.stat().st_size > 100, "an invented video was made")

PLAN = {"schema": ms.SCHEMA, "track": {"file_name": "my-song.wav", "seconds": 10}, "guide": None, "cast": [{"id": "v-a", "name": None}],
        "lines": [{"text": "la la", "words": [{"w": "la", "beat_s": 1.0, "end_s": 1.5, "status": "whole", "speaker_id": "v-a", "file_name": "clip.mp4", "src_s": 1.0, "src_e": 1.4, "stretch": 1.0, "offset_ms": 3, "alternatives": []},
                                                {"w": "la", "beat_s": 2.0, "end_s": 2.5, "status": "whole", "speaker_id": "v-a", "file_name": "clip.mp4", "src_s": 1.2, "src_e": 1.6, "stretch": 1.0, "offset_ms": -4, "alternatives": []}]}]}
ms.attach(dm)
S = ms.S()
dm.STATE["out"] = films
dm.STATE["job"] = None
dm.blur_refusal = lambda: ""
dm.default_model = lambda *a, **k: "base"
S.update(plan={"plan_id": "0123456789abcdef", "view": PLAN}, recipe=tmp / "recipe.json", work=tmp / "work", binds=[(clip, "v1")], built_music=tmp / "music.wav", forge=False)
RUNS = []
FAIL_RUN = [False]


def stand_in_run(args, what):
    """The engine run, stood in: it writes an invented film at the --out path and a receipt next to it (or fails, like the engine does)."""
    RUNS.append(list(args))
    if FAIL_RUN[0]:
        return 1, "", "The film could not be made.\n"
    out = Path(args[args.index("--out") + 1])
    make_film(out)
    out.with_suffix(".receipt.json").write_text(json.dumps({"offsets": {"max_abs_ms": 12}}), encoding="utf-8")
    return 0, "", ""


ms._run = stand_in_run

# ---------------------------------------------------------------------------------------------------- A  the real render() and the film route
print("A  the real render() and the film route")
ans = ms.render({"plan": PLAN})
film = films / str(ans.get("film"))
check(ans.get("path") == str(film) and film.is_file() and film.parent == films, "the render answer names the film's own path, inside the films folder")
check(set(ans) == {"message", "film", "path"} and ans["film"].startswith("song-") and ans["film"].endswith(".mp4"), "the render answer is the message, the film's name and its path, and nothing else")
check(str(dm.STATE.get("last_film")) == str(film) and dm.last_film() == film, "the maker's own last film is the one just made, so its Open the folder shows it")
check(S.get("film") == film and ms.film_file() == film, "the page's own film is the one just made")
check(ans["message"].startswith("Your film is ready: " + film.name), "the plain sentence still says the film is ready")
dsrc = (TOOLS / "desktop_maker.py").read_text(encoding="utf-8")
check(re.search(r'elif path == "/api/open-folder":\s+f = last_film\(\)', dsrc) is not None, "the maker's own open-folder door opens only the last film it made (no path is sent to it)")


def route(path, auth_ok=True):
    got = {}
    calls = {"auth": 0}

    def send(code, body, ctype, csp=None):
        got.update(code=code, body=body, ctype=ctype, csp=csp)

    def send_json(code, obj):
        got.update(code=code, json=obj)

    def auth(query_ok=False):
        calls["auth"] += 1
        return auth_ok

    dm.STATE["song_on"] = True
    handled = ms.get(path, "", send, send_json, auth, lambda: True)
    got["handled"] = handled
    got["auth_calls"] = calls["auth"]
    return got


g = route("/api/song/film")
check(g.get("code") == 200 and g.get("ctype") == "video/mp4" and g.get("body") == film.read_bytes() and g.get("csp") == ms.SONG_CSP, "the film route serves the film, as video/mp4, with the song page's own content policy")
if REAL_MP4:
    check(g["body"][4:8] == b"ftyp", "what the film route serves is a real mp4 (ftyp box)")
g = route("/api/song/film", auth_ok=False)
check(g.get("auth_calls") == 1 and "code" not in g and g.get("handled") is True, "the film route needs the maker's token door: refused, nothing is sent")
check(not re.search(r"[?&]t=", "/api/song/film"), "the film route takes no token in its address")
film.unlink()
g = route("/api/song/film")
check(g.get("code") == 404 and g["json"] == {"error": ms.FILM_GONE_WORDS}, "a film that was deleted answers one plain sentence")
outside = tmp / "elsewhere.mp4"
make_film(outside)
S["film"] = outside
g = route("/api/song/film")
check(g.get("code") == 404 and "body" not in g, "a film outside the films folder is never served")
S["film"] = films / "notes.txt"
(films / "notes.txt").write_text("x", encoding="ascii")
g = route("/api/song/film")
check(g.get("code") == 404 and "body" not in g, "a file that is not an mp4 is never served")
S["film"] = None
check(route("/api/song/film").get("code") == 404, "no film made yet answers the plain sentence")
ans2 = ms.render({"plan": PLAN})
film2 = films / ans2["film"]
big0 = ms.FILM_PLAY_MAX
ms.FILM_PLAY_MAX = 10
g = route("/api/song/film")
ms.FILM_PLAY_MAX = big0
check(g.get("code") == 404 and "body" not in g, "a film bigger than the player limit is not read into the page")
check(route("/api/song/film").get("code") == 200, "and is served again under the limit")
time.sleep(1.2)                                               # a film is named by the second: the failing run must not share the name of the one before it
FAIL_RUN[0] = True
before = sorted(p.name for p in films.glob("song-*.mp4"))
try:
    ms.render({"plan": PLAN})
    failed = None
except ms.Problem as e:
    failed = str(e)
FAIL_RUN[0] = False
check(failed is not None and not re.search(r"[A-Za-z]:|\\\\|/", failed) and sorted(p.name for p in films.glob("song-*.mp4")) == before and S.get("film") == film2, "a failed render says why in plain words, makes no film, and leaves the page's film as it was")
SENT = [ms.FILM_GONE_WORDS]
check(ms.FILM_GONE_WORDS == "That film is not there any more.", "the film-gone sentence is the one written")
check(all(s.isascii() and s.endswith(".") and not re.search(r"[A-Za-z]:|\\|/", s) for s in SENT), "the new server sentence is plain ASCII, ends in a full stop and holds no path")
msrc = (TOOLS / "maker_song.py").read_text(encoding="utf-8")
check("Press Build" not in msrc and "then make the film" not in msrc and "Build the plan first" not in msrc, "the maker's sentences for the song page no longer send the person to a Build button that is not there")
check("Press Plan again" in msrc, "the maker's sentences say Plan again")
json.dump(ans2, (tmp / "render.json").open("w", encoding="utf-8"))
json.dump(PLAN, (tmp / "plan.json").open("w", encoding="utf-8"))

DRIVER = r"""
// Drives the REAL song page script (tools/maker-song/song.js) and the real model in a tiny stand-in page (no browser, no window). Prints one JSON object of what it saw.
const fs = require('fs'), vm = require('vm');
const [, , pagePath, modelPath, renderPath, planPath] = process.argv;
const rd = p => fs.readFileSync(p, 'utf8').replace(/\r\n/g, '\n');
const planJ = JSON.parse(rd(planPath)), renderAns = JSON.parse(rd(renderPath));
class Node {}
class Text extends Node { constructor(t) { super(); this.text = t; this.parent = null; } }
class El extends Node {
  constructor(tag) { super(); this.tag = tag; this.attrs = {}; this.children = []; this.parent = null; this.on = {}; this.style = {}; this.value = ''; this._src = ''; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  removeAttribute(k) { delete this.attrs[k]; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  addEventListener(t, f) { this.on[t] = f; }
  append(...ks) { for (const k of ks) { k.parent = this; this.children.push(k); } }
  replaceChildren() { for (const c of this.children) c.parent = null; this.children = []; }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter(c => c !== this); this.parent = null; }
  focus() {} scrollIntoView() {}
  get disabled() { return 'disabled' in this.attrs; } set disabled(v) { if (v) this.attrs.disabled = ''; else delete this.attrs.disabled; }
  get hidden() { return 'hidden' in this.attrs; } set hidden(v) { if (v) this.attrs.hidden = ''; else delete this.attrs.hidden; }
  get className() { return this.attrs.class || ''; } set className(v) { this.attrs.class = v; }
  get src() { return this._src; } set src(v) { this._src = v; }
  get textContent() { return textOf(this); } set textContent(t) { this.replaceChildren(); const x = new Text(String(t)); x.parent = this; this.children.push(x); }
  play() { return Promise.resolve(); } pause() {}
}
const textOf = n => n instanceof Text ? n.text : n.children.map(textOf).join('');
const body = new El('body'), html = new El('html'), head = new El('head');
const walk = (n, f) => { if (n instanceof El) { f(n); n.children.forEach(c => walk(c, f)); } };
const find = (pred) => { let r = null; walk(body, n => { if (!r && pred(n)) r = n; }); return r; };
for (const id of ['top', 'live', 'msg', 's-words', 's-videos', 's-music', 's-board', 's-film', 'player']) { const e = new El(id === 'player' ? 'audio' : 'section'); e.attrs.id = id; if (id === 's-board' || id === 's-film') e.hidden = true; body.append(e); }
const document = {
  createElement: t => new El(t), createTextNode: t => new Text(String(t)), documentElement: html, head,
  getElementById: id => find(n => n.attrs.id === id),
  querySelector: sel => { const m = /^\[data-key="([^"]+)"\]$/.exec(sel); return m ? find(n => n.attrs['data-key'] === m[1]) : null; },
  querySelectorAll: sel => { const m = /^#(\S+) (\w+)$/.exec(sel); const out = []; if (!m) return out; const root = find(n => n.attrs.id === m[1]); if (root) walk(root, n => { if (n !== root && n.tag === m[2]) out.push(n); }); return out; },
};
const calls = [], hold = {}, release = {}, mode = { render: 'ok', film: 'ok', folder: 'ok' }, intervals = new Set(), revoked = [];
let urlN = 0, ivN = 0;
const reply = (ok, status, obj) => ({ ok, status, json: async () => obj, blob: async () => ({ size: 9 }) });
const fetch = async (path, opts = {}) => {
  const key = path === '/api/song/build' ? 'build' : path === '/api/song/render' ? 'render' : path === '/api/song/film' ? 'film' : null;
  calls.push({ path, method: opts.method || 'GET', headers: opts.headers || {}, body: opts.body || null });
  if (key && hold[key]) await hold[key];
  if (path === '/api/song' && (opts.method || 'GET') === 'GET') return reply(true, 200, { plan: null });
  if (path === '/api/song') return reply(true, 200, { saved: true });
  if (path === '/api/song/build') return reply(true, 200, { plan: planJ });
  if (path === '/api/song/render') return mode.render === 'ok' ? reply(true, 200, renderAns) : mode.render === 'nofilm' ? reply(true, 200, { message: 'M ONLY' }) : reply(false, 400, { error: 'THE FILM COULD NOT BE MADE' });
  if (path === '/api/song/film') return mode.film === 'ok' ? reply(true, 200, {}) : reply(false, 404, { error: 'gone' });
  if (path === '/api/open-folder') return mode.folder === 'ok' ? reply(true, 200, { folder: 'x' }) : reply(false, 400, { error: 'NO FOLDER WINDOW' });
  return reply(false, 404, { error: 'unknown ' + path });
};
const sandbox = { document, Node, fetch, location: { search: '?t=tok', href: '' }, sessionStorage: { getItem: () => null, setItem() {} }, URLSearchParams, setTimeout, clearTimeout,
  setInterval: f => { const id = ++ivN; intervals.add(id); return id; }, clearInterval: id => { intervals.delete(id); },
  URL: { createObjectURL: () => 'blob:film-' + (++urlN), revokeObjectURL: u => revoked.push(u) }, console };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(rd(modelPath), sandbox);
vm.runInContext(rd(pagePath), sandbox);
const tick = () => new Promise(r => setImmediate(r));
const settle = async () => { for (let i = 0; i < 20; i++) await tick(); };
const $ = id => document.getElementById(id);
const click = async el => { if (!el) { O.missing = (O.missing || 0) + 1; return; } await el.on.click({ target: el }); await settle(); };
const O = {};
const snap = () => {
  const p = $('progress'), film = $('film'), fp = $('film-path');
  return { progress: !!p, title: p ? textOf(p.children[0].children[0]) : null, stages: document.querySelectorAll('#progress li').map(li => li.className + (li.attrs['aria-current'] ? '*' : '')), nstages: document.querySelectorAll('#progress li').length,
    bar: p ? !!find(n => n.tag === 'progress' && !('value' in n.attrs)) : false, ivs: intervals.size,
    render: $('render') && $('render').disabled, renderText: $('render') && textOf($('render')), bottom: $('render-bottom') ? $('render-bottom').disabled : null, bottomText: $('render-bottom') ? textOf($('render-bottom')) : null,
    again: $('plan-again') ? $('plan-again').disabled : null, againText: $('plan-again') ? textOf($('plan-again')) : null, build: $('build') ? textOf($('build')) : null, buildDis: $('build') ? $('build').disabled : null,
    panelHidden: $('s-film').hidden, boardHidden: $('s-board').hidden, filmTag: film ? film.tag : null, filmSrc: film ? film.src : null, filmControls: film ? ('controls' in film.attrs) : null, path: fp ? textOf(fp) : null,
    msgText: $('film-msg') ? textOf($('film-msg')) : null, open: !!$('open-folder'), openText: $('open-folder') ? textOf($('open-folder')) : null, folderNote: $('folder-note') ? textOf($('folder-note')) : null,
    noplay: $('film-noplay') ? textOf($('film-noplay')) : null, failed: $('film-failed') ? textOf($('film-failed')) : null, live: textOf($('live')), msg: textOf($('msg')), failedInPanel: !!$('film-failed') };
};
(async () => {
  for (let i = 0; i < 100 && html.attrs['data-ready'] !== '1'; i++) await tick();
  O.ready = html.attrs['data-ready'] === '1';
  O.top = { render: textOf($('render')), renderId: !!$('render'), bottomBefore: !!$('render-bottom') };
  O.buildBefore = snap().build;
  const S = sandbox.window.ryagramSong.state;
  S.lyrics = 'la la'; S.videos = [{ file_name: 'clip.mp4' }]; S.track = { file_name: 'my-song.wav', seconds: 10 };
  // plan, held in the middle
  hold.build = new Promise(r => { release.build = r; });
  const pb = click($('build')); await settle();
  O.planning = snap();
  release.build(); await pb; await settle();
  O.planned = snap();
  // make the film from the BOTTOM button, held in the middle
  hold.render = new Promise(r => { release.render = r; });
  const pr = click($('render-bottom')); await settle();
  O.making = snap(); O.callsDuring = calls.map(c => c.method + ' ' + c.path);
  release.render(); await pr; await settle();
  O.done = snap();
  O.filmCall = calls.filter(c => c.path === '/api/song/film').map(c => ({ method: c.method, token: c.headers['X-Maker-Token'], pathHasToken: /tok/.test(c.path) }));
  await click($('open-folder'));
  O.opened = snap(); O.openCall = calls.filter(c => c.path === '/api/open-folder').map(c => ({ method: c.method, body: c.body }));
  // Plan again clears the film of the old plan
  await click($('plan-again'));
  O.replanned = snap();
  // the top button makes the film as well
  await click($('render'));
  O.topMade = snap();
  const nRender = calls.filter(c => c.path === '/api/song/render').length;
  // a film that cannot be fetched: the path stays, no player, the folder button stays
  mode.film = 'gone'; await click($('render-bottom'));
  O.noPlay = snap();
  mode.film = 'ok';
  // open folder fails: the sentence is shown
  mode.render = 'ok'; await click($('render-bottom')); mode.folder = 'no'; await click($('open-folder'));
  O.folderFail = snap(); mode.folder = 'ok';
  // a render that fails: the sentence is under the plan, no player, the buttons are back
  mode.render = 'fail'; await click($('render-bottom'));
  O.failed = snap();
  // an answer with no film (the practice build): the message only
  mode.render = 'nofilm'; await click($('render-bottom'));
  O.nofilm = snap();
  O.renders = calls.filter(c => c.path === '/api/song/render').length; O.saves = calls.filter(c => c.path === '/api/song' && c.method === 'POST').length; O.nRenderTop = nRender;
  O.revoked = revoked.length;
  console.log(JSON.stringify(O));
})().catch(e => { console.log('DRIVER ERROR ' + e.stack); process.exit(1); });
"""

# ---------------------------------------------------------------------------------------------------- B, C  the page script
print("B  the page script: plan, check, make, see the film")
O = {}
if NODE:
    (tmp / "driver.js").write_text(DRIVER, encoding="utf-8")
    p = subprocess.run([NODE, str(tmp / "driver.js"), str(TOOLS / "maker-song" / "song.js"), str(TOOLS / "maker-song" / "song-model.js"), str(tmp / "render.json"), str(tmp / "plan.json")],
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    try:
        O = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        print("  driver said:", (p.stdout + p.stderr)[-600:])
    check(bool(O), "the page driver ran")
if O:
    T = lambda k: O.get(k) or {}    # noqa: E731
    check(O.get("ready") is True and O["top"]["render"] == "Make my film" and O["top"]["renderId"] is True, "the top button is Make my film (the id render is kept)")
    check(O.get("buildBefore") == "Plan my song", "the step 3 button says Plan my song")
    pl = T("planning")
    check(pl.get("progress") is True and pl.get("title") == "Planning your song" and pl.get("nstages") == 1 and pl.get("stages") == ["now*"] and pl.get("bar") is True and pl.get("ivs") == 1, f"while it plans a progress card shows what it is doing, with one running clock and no percent ({pl.get('title')}, {pl.get('stages')})")
    check(pl.get("build") == "Planning..." and pl.get("buildDis") is True and pl.get("panelHidden") is False, "while it plans the button says Planning... and is off")
    pd = T("planned")
    check(pd.get("progress") is False and pd.get("ivs") == 0 and pd.get("panelHidden") is True, "when the plan is ready the card goes and its clock stops")
    check(pd.get("live") == "Your song is planned. Look at each line, then press Make my film.", f"the page says the plan is ready and what to press ({pd.get('live')})")
    check(pd.get("boardHidden") is False and pd.get("bottomText") == "Make my film" and pd.get("againText") == "Plan again", "the board ends with a big Make my film button and a Plan again button")
    check(pd.get("render") is False and pd.get("bottom") is False and pd.get("again") is False and pd.get("build") == "Plan my song", "the top and the bottom Make my film are both on once there is a plan, and Plan again is on")
    mk = T("making")
    check(mk.get("progress") is True and mk.get("title") == "Making your film" and mk.get("nstages") == 2 and mk.get("stages") == ["done", "now*"] and mk.get("bar") is True and mk.get("ivs") == 1, f"while the film is made a progress card shows its stages: the plan is saved, the film is being made ({mk.get('stages')})")
    check(mk.get("render") is True and mk.get("bottom") is True and mk.get("again") is True, "while the film is made both Make my film buttons and Plan again are off")
    cd = O.get("callsDuring", [])
    check(cd[-2:] == ["POST /api/song", "POST /api/song/render"], f"the plan is saved before the film is asked for ({cd[-2:]})")
    dn = T("done")
    check(dn.get("filmTag") == "video" and dn.get("filmControls") is True and str(dn.get("filmSrc", "")).startswith("blob:") and "tok" not in str(dn.get("filmSrc")), f"the finished film is shown inline with play controls, from a blob: address with no token ({dn.get('filmSrc')})")
    check(O.get("filmCall") == [{"method": "GET", "token": "tok", "pathHasToken": False}], f"the film is fetched with the token in a header, not in the address ({O.get('filmCall')})")
    check(dn.get("path") == "Your film is saved here: " + ans2["path"], f"the output path is printed in plain text ({dn.get('path')})")
    check(dn.get("msgText") == ans2["message"] and dn.get("live", "").startswith("Your film is ready"), "the maker's plain sentence about the film is shown")
    check(dn.get("open") is True and dn.get("openText") == "Open the folder" and dn.get("progress") is False and dn.get("ivs") == 0 and dn.get("render") is False and dn.get("bottom") is False, "Open the folder is offered, the card is gone and the buttons are back")
    check(O.get("openCall") == [{"method": "POST", "body": "{}"}] and T("opened").get("folderNote") == "Opened the folder.", f"Open the folder asks the maker's own door and sends no path ({O.get('openCall')})")
    rp = T("replanned")
    check(rp.get("filmTag") is None and rp.get("path") is None and rp.get("panelHidden") is True, "planning again takes the old film off the page")
    tm = T("topMade")
    check(tm.get("filmTag") == "video" and tm.get("path") == "Your film is saved here: " + ans2["path"], "the top Make my film makes the film just the same")
    print("C  failures")
    npl = T("noPlay")
    check(npl.get("filmTag") is None and npl.get("noplay") == "The film could not be played here. It is saved at the place named above: use Open the folder." and npl.get("path") is not None and npl.get("open") is True, f"a film that cannot be fetched says so, still prints the path and keeps Open the folder ({npl.get('noplay')})")
    ff = T("folderFail")
    check(ff.get("folderNote") == "NO FOLDER WINDOW", "a folder that will not open shows the maker's sentence")
    fl = T("failed")
    check(fl.get("failed") == "THE FILM COULD NOT BE MADE" and fl.get("filmTag") is None and fl.get("progress") is False and fl.get("ivs") == 0 and fl.get("render") is False and fl.get("bottom") is False and fl.get("msg") == "THE FILM COULD NOT BE MADE", f"a failed render shows its sentence under the plan and at the top, no film, the buttons are back ({fl.get('failed')})")
    nf = T("nofilm")
    check(nf.get("msgText") == "M ONLY" and nf.get("filmTag") is None and nf.get("path") is None and nf.get("open") is False, "an answer with no film (the practice build) shows only its message")
    check(O.get("revoked", 0) >= 1, "an old film's blob address is let go when a new one is made")

# ---------------------------------------------------------------------------------------------------- D  the words, the files, the textarea
print("D  the words, the files, the textarea")
sj = (TOOLS / "maker-song" / "song.js").read_text(encoding="utf-8")
css = (TOOLS / "maker-song" / "song.css").read_text(encoding="utf-8")
html = (TOOLS / "maker-song" / "song.html").read_text(encoding="utf-8")
m = re.search(r"textarea\{([^}]*)\}", css)
check(m is not None and re.search(r"resize:\s*vertical", m.group(1)) is not None and not re.search(r"resize:\s*(both|horizontal|none)", css), "the words box resizes up and down only")
check(re.search(r'id="s-board".*id="s-film".*<audio', html, re.S) is not None, "the film panel sits right under the plan")
check(not re.search(r"'(Build my song|Build again|Building\.\.\.|Make the film)'", sj) and "Press Make the film" not in sj and "press Build again" not in sj, "the old words (Build my song, Build again, Building..., Make the film) are gone from the page")
check(sj.count("MAKE_BTN") >= 3 and "'Plan my song'" in sj and "'Plan again'" in sj, "the words are named once, as constants")
consts = re.findall(r"const (?:PLAN|MAKE|FILM|OPEN|FOLDER|PLANNING|PLANNED)\w* = ([^;]+);", sj)
check(all(s.isascii() for s in re.findall(r"'([^']*)'", " ".join(consts))), "the new page sentences are plain ASCII")
nocom = re.sub(r"(?m)^\s*//.*$|\s//.*$", "", sj)
check("innerHTML" not in nocom and "insertAdjacentHTML" not in nocom, "no HTML is built from text")
check(not TK_HITS0 and not DIALOG_REFUSED0, "no picker or dialog was reached (the stubs and the guard were never hit)")
shutil.rmtree(tmp, ignore_errors=True)
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
