"""The song maker INSIDE the compilation page (FACES 12-07, the owner's decision): one page, a mode strip at the top, the song board mounted in it, /song kept as a redirect.
THE REAL DIALOG IS NEVER SHOWN HERE (tkinter is stubbed before any import, subprocess.run refuses a dialog command but lets ffmpeg and node through). Invented text only; no media is made.
The real server (tools/desktop_maker.py on a free local port, a read-only engine folder) answers the page and the redirect; the real page script's mode block and the real song board
(tools/maker-song/song.js, song-model.js, fixture.js) run under node in small stand-in pages.

  A  the words: the mode names, the Beta line (one place, song mode only), the label, no old link, nothing for a later AMV mode
  B  the page: the strip, where each card sits, the request card in both modes, the scripts, the style, no inline script or style
  C  the real server: the page's content policy, /song as a redirect (token rules, no leak), the assets, the retired page
  D  the page script's mode block (node): signed out and signed in, the switch, the hash, the board mounted once and kept
  E  the song board mounted (node): every id carries the song- prefix, none collides with the page's, the root is marked, no Back to Plan, no heading
  F  the style: every rule of song.css is under .song-mount
  G  the bundle: maker_song.py travels with every build

    py -I -B tests/test_app_merged_page.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import threading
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

import http.client  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
NODE = shutil.which("node")
ENGINE = Path(os.environ.get("MERGED_PAGE_ENGINE", "MERGED_PAGE_ENGINE-is-not-set"))     # read only: the server imports its recipe and local-build modules
FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


import desktop_maker as dm  # noqa: E402
import maker_song as ms  # noqa: E402

PAGE_OFF = dm.page_html()
dm.STATE["song_on"] = True
PAGE_ON = dm.page_html()
JS = dm.maker_js()
SONG_JS = (TOOLS / "maker-song" / "song.js").read_text(encoding="utf-8")
SONG_CSS = (TOOLS / "maker-song" / "song.css").read_text(encoding="utf-8")
BLOCK_START, BLOCK_END = "  // ---- FACES 12-07: the mode strip", "  if ($('vm-link'))"


def section(html, sid):
    """the text of the div or section with this id, up to its matching close (counted by tag name)"""
    m = re.search(r'<(div|section)[^>]*\bid="%s"' % re.escape(sid), html)
    if not m:
        return None
    tag, i, depth = m.group(1), m.start(), 0
    for t in re.finditer(r"<(/?)%s\b" % tag, html[i:]):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            return html[i:i + t.end() + len(tag) + 2]
    return None


# ---------------------------------------------------------------------------------------------------- A  the words
print("A  the words")
check(dm.MODE_COMPILATION == "Every time someone says..." and dm.MODE_SONG == "Make a song", "the two mode names are the owner's words")
check(dm.MODE_SONG_BETA_LINE == "Beta: early, expect rough results." and dm.MODE_BETA_WORD == "Beta", "the Beta line is one sentence, in a constant")
NEW = [dm.MODE_COMPILATION, dm.MODE_SONG, dm.MODE_SONG_BETA_LINE, dm.MODE_STRIP_LABEL]
check(all(s.isascii() and not re.search(r"[A-Za-z]:\\|/|\.(mkv|mp4)", s) for s in NEW) and "Ryan" not in " ".join(NEW), "every new sentence is plain ASCII, holds no path and no name")
check(dm.MODE_AMV == "Make an AMV" and "AMV" not in PAGE_ON and "amv" not in PAGE_ON.lower() and "AMV" not in JS, "without the AMV switch nothing of the AMV mode is built or shown")
check("Sing a line to your music" not in PAGE_ON and "Sing a line to your music" not in JS and not hasattr(dm, "SONG_LINK") and re.search(r'<a class="button[^>]*id="song-link"', PAGE_ON) is None and PAGE_ON.count('id="song-link"') == 1 and 'id="song-link" href="#mode=song"' in PAGE_ON, "the old link is gone from the page, the script and the module; id song-link is now only the Make a song tile on Home (12-08, app shell), pointing at the song mode")
check(dm.SONG_MODE_HASH == "#mode=song" and dm.MODE_STRIP_SIGNED_OUT is True, "the old address lands on #mode=song; the strip shows signed out (one constant: the owner's answer is pending)")

# ---------------------------------------------------------------------------------------------------- B  the page
print("B  the page")
check('id="modes"' not in PAGE_OFF and 'id="mode-song"' not in PAGE_OFF and "/song.js" not in PAGE_OFF and "/song.css" not in PAGE_OFF, "with the song switch off there is no strip, no board slot and no board script")
strip = section(PAGE_ON, "modes") or ""
check('role="radiogroup"' in strip and dm.MODE_STRIP_LABEL in strip, "with the switch on the strip is a radio group with its label")
check(strip.count('role="radio"') == 2 and dm.MODE_COMPILATION in strip and dm.MODE_SONG in strip, "two choices, named as the constants say")
check(re.search(r'id="mode-btn-compilation"[^>]*aria-checked="true"', strip) is not None and re.search(r'id="mode-btn-song"[^>]*aria-checked="false"', strip) is not None, "the compilation choice is the one chosen when the page opens")
check(strip.count('class="beta-tag"') == 1 and strip.index(dm.MODE_SONG) < strip.index("beta-tag") and "beta-tag" not in strip[:strip.index('id="mode-btn-song"')], "Beta sits on the song choice only")
check(PAGE_ON.index('<h1 tabindex="-1">Compilations</h1>') < PAGE_ON.index('id="modes"') < PAGE_ON.index('id="mode-comp-a"'), "the strip is at the top, under the name and above every card")
song = section(PAGE_ON, "mode-song") or ""
check(PAGE_ON.count(dm.MODE_SONG_BETA_LINE) == 1 and dm.MODE_SONG_BETA_LINE in song and 'id="song-board"' in song and " hidden" in song[:song.index(">") + 1], "the Beta line is in the song section only, once; the section starts hidden")
ca, cb = section(PAGE_ON, "mode-comp-a") or "", section(PAGE_ON, "mode-comp-b") or ""
check('id="mode-comp-a"' in PAGE_ON and 'id="newreq"' in cb and 'id="manual"' in cb and all(i not in ca and i not in cb for i in ('id="signin"', 'id="gamenight"', 'id="links"', 'id="play-card"')) and all(PAGE_ON.index('id="view-' + v + '"') > PAGE_ON.index('id="mode-comp-b"') for v in ('games', 'films', 'settings')), "12-08 (app shell): the compilation flow keeps two wrappers (the strip's links above; the new compilation form and the by-hand recipe below); sign-in, Game night, your film and the private link now sit in their own views (Settings, Game night, My films), after the song and AMV sections, so the mode strip never hides them")
check('id="airq"' not in ca and 'id="airq"' not in cb and PAGE_ON.index('id="mode-comp-a"') < PAGE_ON.index('id="airq"') < PAGE_ON.index('id="mode-comp-b"'), "the AI's request card (song requests too) is outside both wrappers: it shows in both modes")
check("songBlock" in JS and "request-song" in JS and JS.count("data-song-card") >= 1, "the song request card is still drawn by the page script")
modeblock = JS[JS.index(BLOCK_START):JS.index(BLOCK_END)]
check("airq" not in modeblock and "newreq" not in modeblock and "signin" not in modeblock, "the mode block never touches the request card, the compilation form or the sign-in card")
tags = re.findall(r"<script\b[^>]*>", PAGE_ON)
check(tags == ['<script src="/share-model.js">', '<script src="/share.js">', '<script src="/song-model.js">', '<script src="/song.js">', '<script src="/maker.js">'], f"scripts: the Share box's two (FACES 12-09), the model and the board, then the page script last, none inline ({tags})")
check(not re.search(r"<style|\sstyle=|\son[a-z]+=", PAGE_ON) and '<link rel="stylesheet" href="/song.css">' in PAGE_ON and PAGE_ON.index("/maker.css") < PAGE_ON.index("/song.css"), "no inline style or handler; the board's style loads after the page's own")
check(len(re.findall(r'\bid="(?:build|plan|cancel|words)"', PAGE_ON)) == 4, "the page's own build, plan, cancel and words ids are each there once")
ids = re.findall(r'\bid="([^"]+)"', PAGE_ON)
check(len(ids) == len(set(ids)), "no id is used twice on the page as served")

# ---------------------------------------------------------------------------------------------------- C  the real server
print("C  the real server")
if not (ENGINE / "ryagram" / "local" / "engine.py").is_file():
    check(False, f"the read-only engine folder {ENGINE} is not here: part C DID NOT RUN")
else:
    tmp = Path(tempfile.mkdtemp(prefix="merged-page-"))
    for d in ("rec", "work", "films"):
        (tmp / d).mkdir()
    TOK = "tok-A_b.9"
    srv = dm.make_server(ENGINE, tmp / "rec", tmp / "work", tmp / "films", port=0, token=TOK)
    dm.STATE["song_on"] = False                                   # the first answers are the ones of a maker started without --song
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = dm.STATE["port"]

    def get(path, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        c.putrequest("GET", path, skip_host=True)
        c.putheader("Host", host or f"127.0.0.1:{port}")
        for k, v in (headers or {}).items():
            c.putheader(k, v)
        c.endheaders()
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return out

    try:
        st, h, body = get(f"/?t={TOK}")
        check(st == 200 and "media-src 'self';" in h["content-security-policy"] and "blob:" not in h["content-security-policy"] and b'id="modes"' not in body, "song off: the page keeps its old content policy (no blob:) and has no strip")
        check(get(f"/song?t={TOK}")[0] == 404 and get("/song.js")[0] == 404 and "location" not in get(f"/song?t={TOK}")[1], "song off: /song and the board script do not exist (404, no Location)")
        ms.attach(dm)
        dm.STATE["song_on"] = True
        st, h, body = get(f"/?t={TOK}")
        csp = h["content-security-policy"]
        check(st == 200 and "media-src 'self' blob:" in csp and "script-src 'self';" in csp and "style-src 'self';" in csp and "connect-src 'self';" in csp and "default-src 'none'" in csp and "frame-ancestors 'none'" in csp and csp.count("blob:") == 1, "song on: the page allows blob: for the sound and the film (media only) and nothing else more than before")
        check(b'id="modes"' in body and b'id="mode-song"' in body, "song on: the strip and the board slot are in the page the server sends")
        s403 = [get("/song"), get("/song?t=wrong"), get(f"/song?t={TOK}", host="evil.example"), get(f"/song?t={TOK}x")]
        check(all(r[0] == 403 and "location" not in r[1] for r in s403), "/song with no token, a wrong token, another host name: refused, and no Location header (nothing to leak)")
        st, h, body = get(f"/song?t={TOK}")
        check(st == 302 and h.get("location") == f"/?t={TOK}#mode=song" and body == b"", "/song with the token: a redirect to the page, song mode, with the same token and nothing else")
        st, h, body = get("/song", headers={"X-Maker-Token": TOK})
        check(st == 302 and h.get("location") == "/#mode=song" and "tok" not in h.get("location", ""), "/song with the token in the header: a redirect with no token in the address")
        st, h, body = get(f"/song?t={TOK}&next=http://evil.example/&u=%0d%0aX-A:b")
        check(st == 302 and h.get("location") == f"/?t={TOK}#mode=song" and "evil" not in h.get("location", "") and not h.get("location", "").startswith("//") and "x-a" not in h, "nothing else from the request is copied into the Location (no open redirect, no header split)")
        old = get(f"/song.html?t={TOK}")
        check(get("/song/")[0] != 302 and old[0] in (403, 404) and b'id="top"' not in old[2], "the old page file is not served any more")
        check(all(get(p)[0] == 200 and len(get(p)[2]) > 500 for p in ("/song.js", "/song-model.js", "/song.css")) and get("/song.js", host="evil.example")[0] == 403, "the board's script, model and style are served, to this host name only")
        check(get("/api/song")[0] == 403 and get("/api/song", headers={"X-Maker-Token": TOK})[0] == 200, "the song routes still need the token header, and answer with it")
        check("/song" not in ms.ASSETS and ms.get("/song", "", lambda *a, **k: None, lambda *a, **k: None, lambda **k: True, lambda: True) is False, "the song module itself no longer serves the old page at /song")
        st, h, body = get("/maker.js")
        check(st == 200 and b"ryagramSongMount" in body and b"mode=song" in body, "the page script is served with the mode block")
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)

# ---------------------------------------------------------------------------------------------------- D  the page script's mode block (node)
print("D  the mode block of the page script (node)")
DRIVER_D = r"""
const fs = require('fs');
const block = fs.readFileSync(process.argv[2], 'utf8');
const scenarios = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const out = [];
for (const sc of scenarios) {
  const els = {};
  const mk = (id, extra) => { const e = Object.assign({ id, hidden: false, attrs: {}, cls: new Set(['button', 'secondary']), dataset: {}, tabIndex: 0, on: {}, focused: false }, extra || {});
    e.setAttribute = (k, v) => { e.attrs[k] = String(v); }; e.addEventListener = (t, f) => { e.on[t] = f; }; e.focus = () => { e.focused = true; };
    e.classList = { toggle: (c, on) => { if (on) e.cls.add(c); else e.cls.delete(c); } }; els[id] = e; return e; };
  mk('modes'); mk('mode-comp-a'); mk('mode-comp-b'); mk('mode-song', { hidden: true }); mk('song-board');
  const bc = mk('mode-btn-compilation', { dataset: { mode: 'compilation' } }), bs = mk('mode-btn-song', { dataset: { mode: 'song' } });
  const mounts = [], urls = [];
  const document = { getElementById: id => els[id] || null, querySelectorAll: sel => sel === '#modes [role=radio]' ? [bc, bs] : [] };
  const window = { ryagramSongMount: (root, host, opts) => { mounts.push({ root: root.id, token: host.token, opts, back: host.back }); return Promise.resolve(); }, ryagramSongApiHost: o => ({ token: o.token, back: o.back }) };
  const history = { replaceState: (a, b, u) => urls.push(u) };
  const location = { pathname: '/', search: '?t=tok', hash: sc.hash || '' };
  const body = `const T = 'tok'; const $ = id => document.getElementById(id);\n${block}\nreturn { setMode, modeGate, get mode() { return mode; } };`;
  const api = new Function('document', 'window', 'history', 'location', body)(document, window, history, location);
  const snap = () => ({ mode: api.mode, a: els['mode-comp-a'].hidden, b: els['mode-comp-b'].hidden, song: els['mode-song'].hidden, strip: els.modes.hidden,
    checked: [bc.attrs['aria-checked'], bs.attrs['aria-checked']], tab: [bc.tabIndex, bs.tabIndex], primary: [bc.cls.has('primary'), bs.cls.has('primary')], mounts: mounts.length, urls: urls.slice() });
  const res = { start: snap(), steps: [] };
  for (const step of sc.steps || []) {
    if (step[0] === 'click') els['mode-btn-' + step[1]].on.click();
    else if (step[0] === 'gate') api.modeGate(step[1]);
    else if (step[0] === 'key') { const b = els['mode-btn-' + step[1]]; let prevented = false; b.on.keydown({ key: step[2], preventDefault() { prevented = true; } }); res.prevented = prevented; }
    res.steps.push(snap());
  }
  if (mounts.length) { res.mount0 = { root: mounts[0].root, token: mounts[0].token, opts: mounts[0].opts }; const answer = mounts[0].back(); res.backAnswer = answer; res.afterBack = snap(); }
  out.push(res);
}
console.log(JSON.stringify(out));
"""


def run_driver(driver_src, args, tmp):
    (tmp / "driver.js").write_text(driver_src, encoding="utf-8")
    p = subprocess.run([NODE, str(tmp / "driver.js")] + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        print(p.stderr[-800:])
        return None
    return json.loads(p.stdout.strip().splitlines()[-1])


def block_of(js):
    return js[js.index(BLOCK_START):js.index(BLOCK_END)]


if not NODE:
    check(False, "node is not on the path: parts D and E DID NOT RUN")
else:
    work = Path(tempfile.mkdtemp(prefix="merged-page-node-"))
    try:
        block_yes = block_of(JS)
        dm.MODE_STRIP_SIGNED_OUT = False
        block_no = block_of(dm.maker_js())
        dm.MODE_STRIP_SIGNED_OUT = True
        check("'yes' === 'yes'" in block_yes and "'no' === 'yes'" in block_no, "the one constant reaches the script: True says yes to a strip signed out, False says no")
        (work / "yes.js").write_text(block_yes, encoding="utf-8")
        (work / "no.js").write_text(block_no, encoding="utf-8")
        SC = [
            {"hash": "", "steps": [["click", "song"], ["click", "compilation"], ["click", "song"]]},
            {"hash": "#mode=song", "steps": []},
            {"hash": "#manual", "steps": []},
            {"hash": "", "steps": [["gate", None], ["click", "song"], ["gate", {"state": "signed_out"}], ["gate", {"state": "signed_in"}]]},
            {"hash": "", "steps": [["key", "compilation", "ArrowRight"], ["key", "song", "ArrowLeft"]]},
        ]
        (work / "sc.json").write_text(json.dumps(SC), encoding="utf-8")
        R = run_driver(DRIVER_D, [work / "yes.js", work / "sc.json"], work)
        if R is None:
            check(False, "the mode block ran under node")
        else:
            r0, r1, r2, r3, r4 = R
            s = r0["start"]
            check(s["mode"] == "compilation" and s["a"] is False and s["b"] is False and s["song"] is True and s["strip"] is False and s["mounts"] == 0, "it opens in compilation mode: the cards shown, the song section hidden, the board not mounted yet")
            check(s["checked"] == ["true", "false"] and s["tab"] == [0, -1] and s["primary"] == [True, False], "the strip says which choice is on (checked, one tab stop, the chosen one is the primary button)")
            c = r0["steps"][0]
            check(c["mode"] == "song" and c["a"] is True and c["b"] is True and c["song"] is False and c["mounts"] == 1 and c["checked"] == ["false", "true"] and c["urls"] == ["/?t=tok#mode=song"], "choosing song: both compilation wrappers hidden, the song section shown, the board mounted once, the address says #mode=song")
            check(r0["mount0"] == {"root": "song-board", "token": "tok", "opts": {"idPrefix": "song-", "heading": False, "noBack": True}}, "the board is mounted in its slot with the page's own token, the song- id prefix, no heading and no Back to Plan")
            c2 = r0["steps"][1]
            check(c2["mode"] == "compilation" and c2["a"] is False and c2["b"] is False and c2["song"] is True and c2["mounts"] == 1 and c2["urls"][-1] == "/?t=tok#mode=compilation", "back to compilation: the cards come back, the song section is hidden, nothing is mounted again")
            check(r0["steps"][2]["mode"] == "song" and r0["steps"][2]["mounts"] == 1, "going to song again keeps the same board (mounted once: what was typed stays)")
            check(r0["backAnswer"] is True and r0["afterBack"]["mode"] == "compilation", "the board's way back (its host's back) returns to compilation mode and says it did")
            check(r1["start"]["mode"] == "song" and r1["start"]["song"] is False and r1["start"]["mounts"] == 1 and r1["start"]["urls"] == [], "an address with #mode=song opens in song mode, and writes nothing to the address by itself")
            check(r2["start"]["mode"] == "compilation" and r2["start"]["mounts"] == 0, "the old #manual address still opens the page in compilation mode")
            g = r3["steps"]
            check(g[0]["strip"] is False and g[0]["mode"] == "compilation" and g[0]["a"] is False and g[0]["b"] is False, "SIGNED OUT, strip allowed: the strip is shown and the compilation cards (the sign-in line or the by-hand recipe) are shown exactly as before")
            check(g[1]["mode"] == "song" and g[1]["strip"] is False and g[2]["mode"] == "song" and g[2]["strip"] is False and g[3]["strip"] is False, "SIGNED OUT: song mode opens with no sign-in and stays; signing in or out later does not move the person")
            check(r4["steps"][0]["mode"] == "song" and r4["prevented"] is True and r4["steps"][1]["mode"] == "compilation", "the arrow keys move between the two choices")
        (work / "sc2.json").write_text(json.dumps([
            {"hash": "#mode=song", "steps": []},
            {"hash": "", "steps": [["gate", {"state": "signed_out"}], ["click", "song"], ["gate", {"state": "signed_in"}], ["click", "song"], ["gate", {"state": "signed_out"}]]},
        ]), encoding="utf-8")
        R2 = run_driver(DRIVER_D, [work / "no.js", work / "sc2.json"], work)
        if R2 is None:
            check(False, "the other answer ran under node")
        else:
            q0, q1 = R2
            t = q1["steps"]
            check(q0["start"]["mode"] == "compilation" and q0["start"]["mounts"] == 0, "the other answer (strip only when signed in): an address with #mode=song does not open the board before the sign-in answer is known")
            check(t[0]["strip"] is True and t[0]["mode"] == "compilation" and t[1]["mode"] == "compilation" and t[1]["mounts"] == 0, "the other answer: signed out hides the strip, stays in compilation mode, and a press on the song choice does nothing")
            check(t[2]["strip"] is False and t[3]["mode"] == "song" and t[3]["mounts"] == 1, "the other answer: signed in shows the strip and song opens")
            check(t[4]["strip"] is True and t[4]["mode"] == "compilation", "the other answer: signing out while in song mode goes back to compilation mode with the strip hidden")
    finally:
        shutil.rmtree(work, ignore_errors=True)

# ---------------------------------------------------------------------------------------------------- E  the board mounted (node)
print("E  the song board mounted in a page (node)")
DRIVER_E = r"""
const fs = require('fs'), vm = require('vm');
const [, , modelPath, songPath, fixPath, pagePath] = process.argv;
const rd = p => fs.readFileSync(p, 'utf8').replace(/\r\n/g, '\n');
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
  get classList() { const self = this; return { add: c => { self.attrs.class = (self.attrs.class ? self.attrs.class + ' ' : '') + c; } }; }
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
const find = pred => { let r = null; walk(body, n => { if (!r && pred(n)) r = n; }); return r; };
const root = new El('div'); root.attrs.id = 'song-board'; body.append(root);
const pageIds = JSON.parse(rd(pagePath));
const document = {
  createElement: t => new El(t), createTextNode: t => new Text(String(t)), documentElement: html, head,
  getElementById: id => find(n => n.attrs.id === id),
  querySelector: sel => { const m = /^\[data-key="([^"]+)"\]$/.exec(sel); return m ? find(n => n.attrs['data-key'] === m[1]) : null; },
  querySelectorAll: sel => { const m = /^#(\S+) (\w+)$/.exec(sel); const out = []; if (!m) return out; const r = find(n => n.attrs.id === m[1]); if (r) walk(r, n => { if (n !== r && n.tag === m[2]) out.push(n); }); return out; }
};
const sandbox = { document, Node, fetch: async () => ({ ok: false, status: 404, json: async () => ({}) }), location: { search: '?t=tok', href: '' }, sessionStorage: { getItem: () => null, setItem() {} }, URLSearchParams, setTimeout, clearTimeout,
  setInterval: () => 1, clearInterval() {}, URL: { createObjectURL: () => 'blob:x', revokeObjectURL() {} }, console };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(rd(modelPath), sandbox);
vm.runInContext(rd(fixPath), sandbox);
vm.runInContext(rd(songPath), sandbox);
const tick = () => new Promise(r => setImmediate(r));
const settle = async () => { for (let i = 0; i < 30; i++) await tick(); };
(async () => {
  const O = {};
  O.noAutoBoot = !html.attrs['data-ready'] && root.children.length === 0;
  O.api = typeof sandbox.ryagramSongMount + '/' + typeof sandbox.ryagramSongApiHost;
  const host = sandbox.ryagramSongFixtureHost;
  let backCalled = 0; host.back = () => { backCalled++; return true; };
  const p1 = sandbox.ryagramSongMount(root, host, { idPrefix: 'song-', heading: false, noBack: true });
  const p2 = sandbox.ryagramSongMount(root, host, { idPrefix: 'song-', heading: false, noBack: true });
  await p1; await settle();
  O.sameMount = p1 === p2;
  O.ready = root.attrs['data-ready'] === '1' && !html.attrs['data-ready'];
  O.rootClass = root.className;
  const S = sandbox.window.ryagramSong.state;
  S.lyrics = host.practiceLyrics; S.videos = [{ file_name: 'clip.mp4' }]; S.track = { file_name: 'my-song.wav', seconds: 40 };
  const idsOf = () => { const a = []; walk(root, n => { if (n.attrs.id) a.push(n.attrs.id); }); return a; };
  O.idsBefore = idsOf();
  const b = document.getElementById('song-build');
  O.hasBuild = !!b; O.plainBuild = !!document.getElementById('build');
  if (b) { await b.on.click({ target: b }); await settle(); }
  O.idsAfter = idsOf();
  O.chips = (() => { let n = 0; walk(root, e => { if (e.tag === 'button' && /chip/.test(e.attrs.class || '')) n++; }); return n; })();
  O.boardShown = !!document.getElementById('song-s-board') && !document.getElementById('song-s-board').hidden;
  O.headings = (() => { const a = []; walk(root, e => { if (/^h[1-6]$/.test(e.tag)) a.push(e.tag + ':' + textOf(e)); }); return a; })();
  O.buttons = (() => { const a = []; walk(root, e => { if (e.tag === 'button') a.push(textOf(e)); }); return a; })();
  O.pointers = (() => { const a = []; walk(root, e => { for (const k of ['for', 'aria-describedby']) if (e.attrs[k]) a.push([k, e.attrs[k], !!document.getElementById(e.attrs[k])]); }); return a; })();
  O.collide = idsOf().filter(i => pageIds.includes(i) && i !== 'song-board');      // song-board is the slot the page gives, not a node the board made
  O.backCalled = backCalled;
  // Make my film, held in the middle: the progress card is the board's own, found by its prefixed id, and its stage list moves
  let release; host.render = () => new Promise(r => { release = r; });
  const mk = document.getElementById('song-render-bottom');
  const pr = mk ? mk.on.click({ target: mk }) : Promise.resolve(); await settle();
  O.card = !!document.getElementById('song-progress');
  O.stages = document.querySelectorAll('#song-progress li').map(li => li.className + (li.attrs['aria-current'] ? '*' : ''));
  if (release) { release({ message: 'Done.' }); } await pr; await settle();
  O.cardGone = !document.getElementById('song-progress');
  console.log(JSON.stringify(O));
})().catch(e => { console.log(JSON.stringify({ crash: String(e && e.stack || e).slice(0, 300) })); });
"""
if NODE:
    work = Path(tempfile.mkdtemp(prefix="merged-page-node2-"))
    try:
        page_ids = sorted(set(re.findall(r'\bid="([^"]+)"', PAGE_ON)) | set(re.findall(r"\bid: '([^']+)'", JS)) | set(re.findall(r"getElementById\('([^']+)'\)", JS)))
        (work / "ids.json").write_text(json.dumps(page_ids), encoding="utf-8")
        E = run_driver(DRIVER_E, [TOOLS / "maker-song" / "song-model.js", TOOLS / "maker-song" / "song.js", TOOLS / "maker-song" / "fixture.js", work / "ids.json"], work)
        if E is None or "crash" in E:
            check(False, "the board ran mounted under node" + ("" if E is None else f" ({E['crash'][:120]})"))
        else:
            check(E["noAutoBoot"] is True and E["api"] == "function/function", "loading the board script mounts nothing by itself (no fixed ids here) and offers the mount and the maker's host")
            check(E["sameMount"] is True and E["ready"] is True and "song-mount" in E["rootClass"], "a second mount call is the same mount; the root is marked ready and carries the song-mount class (the page itself is not marked)")
            check(len(E["idsBefore"]) > 8 and all(i.startswith("song-") for i in E["idsBefore"]) and "song-s-words" in E["idsBefore"] and "song-lyrics" in E["idsBefore"], f"before a plan every id the board made starts with song- ({len(E['idsBefore'])} ids)")
            check(E["hasBuild"] is True and E["plainBuild"] is False, "the plan button is song-build; there is no plain build id from the board")
            check(E["chips"] >= 10 and E["boardShown"] is True and len(E["idsAfter"]) > len(E["idsBefore"]) and all(i.startswith("song-") for i in E["idsAfter"]), f"after a plan the board shows its words ({E['chips']} chips) and every id still starts with song- ({len(E['idsAfter'])} ids)")
            check(E["collide"] == [] and len(page_ids) > 100, f"none of the board's ids is an id the page uses ({E['collide']}; {len(page_ids)} page ids compared)")
            check(len(E["pointers"]) >= 2 and all(x[2] for x in E["pointers"]), f"labels and described-by notes point at ids that exist ({len(E['pointers'])})")
            check(not any(x.startswith("h1:") for x in E["headings"]) and "Back to Plan" not in E["buttons"] and "Save my song" in E["buttons"], "no heading of its own and no Back to Plan (the strip is the way back); Save my song stays")
            check(E["backCalled"] == 0, "nothing calls the host's back by itself")
            check(E["card"] is True and E["stages"] == ["done", "now*"] and E["cardGone"] is True, f"Make my film: the board's own progress card (found by its prefixed id) moves to its second stage, then goes when the film is made ({E['stages']})")
        check("let PFX = '';" in SONG_JS and "document.getElementById('top') && document.getElementById('s-words')" in SONG_JS, "the practice page still boots itself from the nodes song.html has, with no prefix")
    finally:
        shutil.rmtree(work, ignore_errors=True)

# ---------------------------------------------------------------------------------------------------- F  the style
print("F  the style")


def rules(text):
    out, pos = [], 0
    while pos < len(text):
        brace = text.find("{", pos)
        if brace < 0:
            break
        head = text[pos:brace].strip()
        depth, j = 1, brace + 1
        while depth and j < len(text):
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            j += 1
        out.append((head, text[brace + 1:j - 1]))
        pos = j
    return out


css = re.sub(r"/\*.*?\*/", "", SONG_CSS, flags=re.S)
bad = []
for head, inner in rules(css):
    group = [h2 for h2, _ in rules(inner)] if head.startswith("@media") else [head]
    for sel_list in group:
        for sel in sel_list.split(","):
            if not sel.strip().startswith(".song-mount"):
                bad.append(sel.strip())
check(not bad and len(rules(css)) > 20, f"every selector of song.css starts with .song-mount, so it cannot restyle the page it sits in ({bad[:3]})")
check(":root" not in css and "body" not in css and "html" not in css and "{*" not in css.replace(" ", "") and "\n*" not in css, "no :root, body, html or bare * rule")
check(".song-mount{--s-ink:var(--ink," in css, "its own colours are variables of .song-mount that read the page's, with plain fallbacks")
check(".modes{" in dm.CSS and ".song-mount" not in dm.CSS, "the page's own style has the strip and nothing of the board")

# ---------------------------------------------------------------------------------------------------- G  the bundle
print("G  the bundle")
import make_app_bundle as mab  # noqa: E402

for extra in ("", "--song", "--edit", "--live", "--karaoke --voice-match", "--edit --song --live"):
    tools, pages = mab.shipped(extra, False)
    check("maker_song.py" in tools and "ryagram_song_requests.py" in tools, f"a build with {extra or 'no switch'} carries maker_song.py and the song request module")
check("maker-song" not in mab.shipped("", False)[1] and "maker-song" in mab.shipped("--song", False)[1], "the board's page folder still travels only with the song switch")
rsrc = (TOOLS / "ryagram_song_requests.py").read_text(encoding="utf-8")
check(re.search(r"^import maker_song\b|^from maker_song import", rsrc, re.M) is not None, "the reason is still true: ryagram_song_requests imports maker_song at its top")

# ---------------------------------------------------------------------------------------------------- no dialog
print("the end: no dialog was reached")
check(not TK_HITS0 and not DIALOG_REFUSED0, f"no picker was reached in this whole run (tk hits {len(TK_HITS0)}, refused dialog commands {len(DIALOG_REFUSED0)})")
print()
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
