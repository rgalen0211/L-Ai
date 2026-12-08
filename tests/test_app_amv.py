"""Make an AMV (Beta), the third mode of the compilation page (FACES 12-07, S1: a STAND-IN engine only; no real engine, no real media, no network).
THE REAL DIALOG IS NEVER SHOWN HERE (tkinter is stubbed before any import, subprocess.run refuses a dialog command but lets ffmpeg and node through). Invented names and bytes only.
The real server (tools/desktop_maker.py on a free local port) answers the page and the routes; the engine is a tiny script with the same JSON shape as the real one (ENGINE 8626f905);
the page script's mode block and the real AMV board (tools/maker-amv/amv.js, amv-model.js) run under node in small stand-in pages.

  A  the words: the mode name, the Beta line, every sentence ASCII, no path, no name; the personal-use draft is NOT shown
  B  the page: the strip only with --amv, three choices with --song too, where the board sits, the scripts, no inline script or style
  C  the real server with the stand-in engine: off without --amv; the token; the tick before anything; plan, plan id, build, Stop, film, Open the folder; refusals say one plain sentence
  D  the paths: only the chosen song and folder and the app's own folders go to the engine; the film is served only from the films folder
  E  the page script's mode block (node): the AMV choice mounts the board once, keeps it, the address #mode=amv, signed out
  F  the board mounted (node): ids all amv-, the tick gates everything, Make it sends the id that was shown, Stop is wired, nothing raw is shown
  G  the style: every rule of amv.css is under .amv-mount
  H  the bundle: maker_amv.py and the page folder travel only with --amv

    py -I -B tests/test_app_amv.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import threading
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

import http.client  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
NODE = shutil.which("node")
ENGINE = Path(os.environ.get("AMV_TEST_ENGINE", "D:/Ryagram-scratch/CONNECT/Ryagram-songreq-1206"))     # read only: the server imports its recipe module; the AMV engine itself is the stand-in below
FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


import desktop_maker as dm  # noqa: E402
import maker_amv as ma  # noqa: E402

PAGE_OFF = dm.page_html()
JS_OFF = dm.maker_js()
dm.STATE["amv_on"] = True
PAGE_AMV = dm.page_html()
dm.STATE["song_on"] = True
PAGE_BOTH = dm.page_html()
dm.STATE["song_on"] = False
JS = dm.maker_js()
AMV_JS = (TOOLS / "maker-amv" / "amv.js").read_text(encoding="utf-8")
AMV_MODEL = (TOOLS / "maker-amv" / "amv-model.js").read_text(encoding="utf-8")
AMV_CSS = (TOOLS / "maker-amv" / "amv.css").read_text(encoding="utf-8")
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
NEW = [dm.MODE_AMV, dm.MODE_AMV_BETA_LINE, *ma.WORDS.values(), *ma.STAGE_WORDS.values(), ma.STAGE_DEFAULT]
MODEL_WORDS = None
if NODE:
    p = subprocess.run([NODE, "-e", "global.window={};require(process.argv[1]);const M=window.ryagramAmvModel;console.log(JSON.stringify([M.WORDS,M.SHOW_NOTICE,M.NOTICE_DRAFT]))", str(TOOLS / "maker-amv" / "amv-model.js")], capture_output=True, text=True, encoding="utf-8")
    if p.returncode == 0:
        MODEL_WORDS = json.loads(p.stdout.strip().splitlines()[-1])
        NEW += list(MODEL_WORDS[0].values())
check(dm.MODE_AMV == "Make an AMV" and dm.MODE_AMV_BETA_LINE == dm.MODE_SONG_BETA_LINE == "Beta: early, expect rough results.", "the mode name and the Beta line (the song choice's own sentence, reused)")
check(len(NEW) > 40 and all(s.isascii() and not re.search(r"[A-Za-z]:\\|/|\.(mkv|mp4)", s) for s in NEW) and bytes([82, 121, 97, 110]).decode() not in " ".join(NEW), f"every new sentence is plain ASCII, holds no path and no name ({len(NEW)} sentences)")
check(MODEL_WORDS is not None and MODEL_WORDS[1] is False and "for your own use" in MODEL_WORDS[2], "the personal-use notice is only a DRAFT: its switch is off, so the page does not show it")
check("for your own use" not in PAGE_AMV and "for your own use" not in AMV_JS.replace("M.NOTICE_DRAFT", "") and "SHOW_NOTICE ?" in AMV_JS, "the board draws the notice only behind the switch (nothing of it is in the page itself)")
check(all(w.isascii() for w in (AMV_JS + AMV_MODEL + AMV_CSS).splitlines()[0:0]) and (AMV_JS + AMV_MODEL + AMV_CSS).isascii(), "the board's three files are ASCII only")

# ---------------------------------------------------------------------------------------------------- B  the page
print("B  the page")
check('id="modes"' not in PAGE_OFF and 'id="mode-amv"' not in PAGE_OFF and "AMV" not in PAGE_OFF and "/amv.js" not in PAGE_OFF and "/amv.css" not in PAGE_OFF and "Make an AMV" not in JS_OFF, "WITHOUT --amv (and without --song) the page has no strip, no AMV section, no AMV script or style")
dm.STATE["amv_on"] = False
dm.STATE["song_on"] = True
PAGE_SONG_ONLY = dm.page_html()
dm.STATE["song_on"] = False
dm.STATE["amv_on"] = True
check('id="mode-amv"' not in PAGE_SONG_ONLY and "mode-btn-amv" not in PAGE_SONG_ONLY and "/amv.js" not in PAGE_SONG_ONLY and PAGE_SONG_ONLY.count('role="radio"') == 2 and "Make an AMV" not in PAGE_SONG_ONLY, "with only --song the page is as it was: two choices, nothing of the AMV")
strip = section(PAGE_AMV, "modes") or ""
check(strip.count('role="radio"') == 2 and dm.MODE_COMPILATION in strip and dm.MODE_AMV in strip and dm.MODE_SONG not in strip and dm.MODE_STRIP_LABEL in strip and 'role="radiogroup"' in strip, "with --amv alone the strip has two choices: the compilation one and Make an AMV, under the old label")
check(re.search(r'id="mode-btn-compilation"[^>]*aria-checked="true"', strip) is not None and re.search(r'id="mode-btn-amv"[^>]*aria-checked="false"', strip) is not None and strip.count('class="beta-tag"') == 1 and strip.index("Make an AMV") < strip.index("beta-tag"), "the compilation choice is the one chosen when the page opens; Beta sits on the AMV choice only")
strip3 = section(PAGE_BOTH, "modes") or ""
check(strip3.count('role="radio"') == 3 and strip3.index(dm.MODE_COMPILATION) < strip3.index(dm.MODE_SONG) < strip3.index(dm.MODE_AMV) and strip3.count('class="beta-tag"') == 2, "with --song and --amv the strip has three choices, in that order")
amv = section(PAGE_AMV, "mode-amv") or ""
check(PAGE_AMV.count(dm.MODE_AMV_BETA_LINE) == 1 and dm.MODE_AMV_BETA_LINE in amv and 'id="amv-board"' in amv and " hidden" in amv[:amv.index(">") + 1], "the Beta line is in the AMV section only, once; the section starts hidden")
check(PAGE_AMV.index("<h1>") < PAGE_AMV.index('id="modes"') < PAGE_AMV.index('id="mode-comp-a"') < PAGE_AMV.index('id="mode-amv"'), "the strip is at the top, under the name and above every card; the AMV section comes after the cards")
check('id="airq"' in PAGE_AMV and PAGE_AMV.index('id="mode-comp-a"') < PAGE_AMV.index('id="airq"') < PAGE_AMV.index('id="mode-comp-b"'), "the AI's request card is still outside both wrappers: it shows in every mode")
tags = re.findall(r"<script\b[^>]*>", PAGE_AMV)
check(tags == ['<script src="/amv-model.js">', '<script src="/amv.js">', '<script src="/maker.js">'], f"scripts: the model and the board first, the page script last, none inline ({tags})")
check(not re.search(r"<style|\sstyle=|\son[a-z]+=", PAGE_BOTH) and '<link rel="stylesheet" href="/amv.css">' in PAGE_AMV and PAGE_AMV.index("/maker.css") < PAGE_AMV.index("/amv.css"), "no inline style or handler; the board's style loads after the page's own")
ids = re.findall(r'\bid="([^"]+)"', PAGE_BOTH)
check(len(ids) == len(set(ids)), "no id is used twice on the page with every switch on")
modeblock = JS[JS.index(BLOCK_START):JS.index(BLOCK_END)]
check("airq" not in modeblock and "newreq" not in modeblock and "signin" not in modeblock and "AMV" not in modeblock, "the mode block never touches the request card, the compilation form or the sign-in card")

# ---------------------------------------------------------------------------------------------------- C and D  the real server and the stand-in engine
print("C  the real server with the stand-in engine")
STANDIN = r'''
import hashlib, json, os, pathlib, sys, time
kind, arg = sys.argv[1], sys.argv[2]
LOG = os.environ.get("STANDIN_LOG") or str(pathlib.Path(__file__).with_name("calls.log"))
def log(x):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(x) + "\n")
if kind == "cancel":
    pathlib.Path(arg).write_text("stop")
    log({"kind": "cancel", "flag": arg})
    print(json.dumps({"ok": True}))
    sys.exit(0)
req = json.load(open(arg, encoding="utf-8"))
log({"kind": kind, "req": req})
name = pathlib.Path(req["song"]).name
if "traceback" in name:
    print('Traceback (most recent call last):\n  File "C:\\Users\\someone\\engine\\amv.py", line 3, in plan\nValueError: bad C:\\Users\\someone\\secret.mp4')
    sys.exit(1)
if "chatter" in name:
    print("hello, this is plain text and not an answer")
    sys.exit(0)
if "crash" in name:
    sys.exit(3)
if "pathrefuse" in name:
    print(json.dumps({"ok": False, "error": "Could not read C:\\Users\\someone\\secret\\clip.mp4 here"}))
    sys.exit(0)
if "plainrefuse" in name:
    print(json.dumps({"ok": False, "error": "There is not enough footage for this music."}))
    sys.exit(0)
if "net" in name and kind == "plan":
    d = {"ok": True, "plan_id": "plan00net1", "metrics": {"cuts": 4}, "network_attempts": 2}
    print(json.dumps(d))
    sys.exit(0)
pid = "plan" + hashlib.sha1((name + pathlib.Path(req["folder"]).name).encode()).hexdigest()[:8]
if kind == "plan":
    print(json.dumps({"ok": True, "plan_id": pid, "warnings": ["One video was too dark to use.", "see C:\\Users\\someone\\x.log for more"],
                      "metrics": {"cuts": 42, "planned_ms": 61000, "song_ms": 64000, "shots_used": 40, "shots_total": 55, "clips_read": 6, "clips_left_out": 1},
                      "summary": "A cut on every second beat, 42 cuts.", "shortfall": "The footage runs out 3 seconds before the music ends.", "short": True,
                      "effects": ["flash on the drop", "slow zoom"], "parts": ["Verse", "Chorus"], "beats_per_cut": 2, "buildable": True, "kind": "amv-plan", "network_attempts": 0}))
    sys.exit(0)
if req.get("plan_id") != pid:
    print(json.dumps({"ok": False, "error": "That plan is not the one that was made."}))
    sys.exit(0)
slow = "slow" in name
for i in range(1, (400 if slow else 3) + 1):
    if slow and i == 1:
        pathlib.Path(req["out"]).write_bytes(b"PART")
    pathlib.Path(req["progress_file"]).write_text(json.dumps({"stage": "cutting", "clip": i, "of": 400 if slow else 3, "name": "C:\\clips\\scene" + str(i) + ".mp4"}))
    if pathlib.Path(req["cancel_flag"]).exists():
        print(json.dumps({"ok": False, "cancelled": True}))
        sys.exit(0)
    time.sleep(0.05)
if "nofilm" in name:
    print(json.dumps({"ok": True}))
    sys.exit(0)
pathlib.Path(req["out"]).write_bytes(b"INVENTED-FILM-BYTES-" * 2000)
print(json.dumps({"ok": True, "kind": "amv-build", "network_attempts": 0}))
'''
SECRETS = ("someone", "secret", "Traceback", "engine\\\\", "C:\\\\Users")
if not (ENGINE / "ryagram" / "local" / "engine.py").is_file():
    check(False, f"the read-only engine folder {ENGINE} is not here: parts C and D DID NOT RUN")
else:
    tmp = Path(tempfile.mkdtemp(prefix="amv-test-"))
    for d in ("rec", "work", "films", "music", "clips", "clips2", "other"):
        (tmp / d).mkdir()
    (tmp / "standin.py").write_text(STANDIN, encoding="utf-8")
    LOG = tmp / "calls.log"
    os.environ["STANDIN_LOG"] = str(LOG)
    ma.ENGINE_CMD = [sys.executable, "-I", "-B", str(tmp / "standin.py")]
    TOK = "tok-A_b.9"
    srv = dm.make_server(ENGINE, tmp / "rec", tmp / "work", tmp / "films", port=0, token=TOK)
    dm.STATE["amv_on"] = False                                    # the first answers are the ones of a maker started without --amv
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = dm.STATE["port"]

    def req(method, path, body=None, headers=None, host=None, token=True):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        c.putrequest(method, path, skip_host=True)
        c.putheader("Host", host or f"127.0.0.1:{port}")
        hd = dict(headers or {})
        if token and "X-Maker-Token" not in hd:
            hd["X-Maker-Token"] = TOK
        for k, v in hd.items():
            c.putheader(k, v)
        data = json.dumps(body).encode() if body is not None else None
        if data is not None:
            c.putheader("Content-Type", "application/json")
            c.putheader("Content-Length", str(len(data)))
        c.endheaders(data)
        r = c.getresponse()
        out = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return out

    def J(method, path, body=None, **k):
        st, h, b = req(method, path, body, **k)
        try:
            return st, json.loads(b)
        except ValueError:
            return st, None

    def calls():
        return [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines()] if LOG.is_file() else []

    def settle(want=("planned", "failed", "cancelled", "done"), secs=40):
        t0 = time.time()
        while time.time() < t0 + secs:
            st, v = J("GET", "/api/amv/status")
            if v and not v["busy"] and v["state"] in want:
                return v
            time.sleep(0.05)
        return None

    picks = {"song": None, "folder": None, "dialogs": 0}
    ma.pick_audio_file = lambda: (picks.__setitem__("dialogs", picks["dialogs"] + 1) or picks["song"])
    ma.pick_folder_dialog = lambda: (picks.__setitem__("dialogs", picks["dialogs"] + 1) or picks["folder"])
    opened = []
    dm.open_in_folder = lambda f: opened.append(str(f))

    def choose(song="my-music.mp3", folder="clips"):
        f = tmp / "music" / song
        f.write_bytes(b"INVENTED-SOUND")
        (tmp / folder / "a.mp4").write_bytes(b"x")
        picks["song"], picks["folder"] = str(f), str(tmp / folder)
        a = J("POST", "/api/amv/song", {})
        b = J("POST", "/api/amv/folder", {})
        return a, b

    try:
        # --- off without --amv
        st, h, body = req("GET", f"/?t={TOK}", token=False)
        check(st == 200 and b'id="modes"' not in body and b"mode-amv" not in body and "blob:" not in h["content-security-policy"], "WITHOUT --amv: the page the server sends has no strip and keeps the old content policy")
        check(req("GET", "/amv.js")[0] == 404 and req("GET", "/api/amv/status")[0] == 404 and req("POST", "/api/amv/plan", {})[0] == 404 and req("GET", f"/amv?t={TOK}", token=False)[0] == 404, "WITHOUT --amv: the AMV script, the routes and /amv do not exist (404)")
        ma.attach(dm)
        dm.STATE["amv_on"] = True
        st, h, body = req("GET", f"/?t={TOK}", token=False)
        csp = h["content-security-policy"]
        check(st == 200 and b'id="modes"' in body and b'id="mode-amv"' in body and "media-src 'self' blob:" in csp and csp.count("blob:") == 1 and "script-src 'self';" in csp and "frame-ancestors 'none'" in csp, "with --amv: the strip and the board slot are in the page, and the page allows blob: for the film (media only)")
        check(all(req("GET", p, token=False)[0] == 200 and len(req("GET", p, token=False)[2]) > 300 for p in ("/amv.js", "/amv-model.js", "/amv.css")) and req("GET", "/amv.js", host="evil.example", token=False)[0] == 403, "the board's script, model and style are served, to this host name only")
        s403 = [req("GET", "/amv", token=False), req("GET", "/amv?t=wrong", token=False), req("GET", f"/amv?t={TOK}", host="evil.example", token=False)]
        check(all(r[0] == 403 and "location" not in r[1] for r in s403), "/amv with no token, a wrong token, another host name: refused, and no Location header")
        st, h, body = req("GET", f"/amv?t={TOK}&next=http://evil.example/", token=False)
        check(st == 302 and h.get("location") == f"/?t={TOK}#mode=amv" and body == b"", "/amv with the token: a redirect to the page, AMV mode, with the same token and nothing else")
        check(req("GET", "/api/amv/status", token=False)[0] == 403 and req("POST", "/api/amv/plan", {}, token=False)[0] == 403 and req("GET", "/api/amv/status", headers={"X-Maker-Token": "wrong"})[0] == 403 and req("GET", "/api/amv/film", token=False)[0] == 403, "every AMV route needs the token header")
        st, v = J("GET", "/api/amv/status")
        check(st == 200 and v["state"] == "idle" and v["busy"] is False and v["song"] is None and v["folder"] is None and v["rights"] is False and v["plan"] is None and v["film"] is None, "the first answer: nothing chosen, no tick, no plan, no film")

        # --- the tick comes first: nothing is read, planned or made without it
        a, b = choose()
        check(a[0] == 200 and a[1]["song"] == "my-music.mp3" and b[0] == 200 and b[1]["folder"] == "clips" and picks["dialogs"] == 2, "choosing music and a folder: the answers hold NAMES only")
        txt = json.dumps([a, b])
        check(str(tmp) not in txt and "\\" not in txt and "/" not in txt.replace("application/json", ""), "no path is in either answer")
        check(calls() == [], "choosing reads nothing: the engine has not been called")
        n0 = len(calls())
        r1, r2 = J("POST", "/api/amv/plan", {}), J("POST", "/api/amv/build", {"plan_id": "plan12345678"})
        check(r1[0] == 400 and r1[1].get("error") == ma.WORDS["need_rights"] and r2[0] == 400 and len(calls()) == n0, "plan WITHOUT the tick: refused in one sentence, the engine never called")
        check(J("POST", "/api/amv/rights", {"ok": "yes"})[0] == 400 and J("POST", "/api/amv/rights", {"ok": True, "x": 1})[0] == 400 and J("POST", "/api/amv/rights", {})[0] == 400, "the tick takes a plain true or false and nothing else")
        st, v = J("POST", "/api/amv/rights", {"ok": True})
        check(st == 200 and v["rights"] is True, "the tick, once chosen, is kept")
        # choosing again resets the tick
        a2 = choose(song="other-music.mp3")
        st, v = J("GET", "/api/amv/status")
        check(v["rights"] is False and v["song"] == "other-music.mp3", "choosing other music needs a new tick (the old one is cleared)")
        J("POST", "/api/amv/rights", {"ok": True})
        # --- plan
        st, v = J("POST", "/api/amv/plan", {})
        check(st == 200 and v["state"] == "planning" and v["busy"] is True, "Look first starts the plan and answers at once (the page polls)")
        st2, v2 = J("POST", "/api/amv/plan", {})
        check(st2 == 400 and v2["error"] == ma.WORDS["busy"], "a second Look first while one runs: refused in one sentence")
        v = settle()
        pl = (v and v["plan"]) or {"plan_id": "", "metrics": {}, "summary": None, "shortfall": "", "warnings": [], "effects": [], "parts": []}
        check(v is not None and v["state"] == "planned" and pl["plan_id"].startswith("plan") and pl["metrics"].get("cuts") == 42 and pl["metrics"].get("song_ms") == 64000 and pl.get("short") is True and pl["effects"] == ["flash on the drop", "slow zoom"] and pl["parts"] == ["Verse", "Chorus"] and pl.get("beats_per_cut") == 2 and pl.get("buildable") is True,
              "the plan the page gets: id, metrics, shortfall, effects, parts, beats per cut")
        check(pl["summary"] == "A cut on every second beat, 42 cuts." and pl["shortfall"].startswith("The footage runs out") and pl["warnings"] == ["One video was too dark to use."], "the engine's plain sentences come through; a warning with a path in it is dropped, never shown")
        check(not any(x in json.dumps(v) for x in SECRETS) and str(tmp) not in json.dumps({k: x for k, x in (v or {}).items() if k != "path"}), "no path and no engine text is in the whole status")
        # the request the engine got
        c = ([x for x in calls() if x["kind"] == "plan"] or [{"req": {}}])[-1]["req"]
        check(c.get("song") == str((tmp / "music" / "other-music.mp3").resolve()) and c.get("folder") == str((tmp / "clips").resolve()) and c.get("my_song") is True, "D  the engine got the song and the folder the person chose, and the tick (my_song)")
        check(bool(c) and all(Path(c.get(k) or "/nowhere").resolve().is_relative_to((tmp / "work").resolve()) for k in ("plan_dir", "progress_file", "cancel_flag")) and "out" not in c and "plan_id" not in c, "D  its own files are inside the app's work folder; a plan has no film path and no plan id")
        # --- build: only the plan that was shown
        n1 = len(calls())
        w1 = J("POST", "/api/amv/build", {"plan_id": "plan-other-one"})
        w2 = J("POST", "/api/amv/build", {})
        w3 = J("POST", "/api/amv/build", {"plan_id": pl["plan_id"], "out": str(tmp / "other" / "x.mp4")})
        w4 = J("POST", "/api/amv/build", {"plan_id": pl["plan_id"], "song": str(tmp / "other" / "x.mp3")})
        check(w1[0] == 400 and w1[1].get("error") == ma.WORDS["not_that_plan"] and w2[0] == 400 and w3[0] == 400 and w4[0] == 400 and len(calls()) == n1, "Make it with a plan id that was not shown, none, or a path of its own: refused, the engine never called")
        sf = tmp / "music" / "other-music.mp3"
        sf.write_bytes(b"INVENTED-SOUND-CHANGED-LONGER")
        w5 = J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})
        check(w5[0] == 400 and w5[1].get("error") == ma.WORDS["plan_changed"] and len(calls()) == n1, "the music changed after the plan was looked at: Make it is refused, the engine never called")
        sf.write_bytes(b"INVENTED-SOUND")
        os.utime(sf, ns=(sf.stat().st_atime_ns, sf.stat().st_mtime_ns))
        v = J("POST", "/api/amv/plan", {})[1]
        v = settle()
        pl = v["plan"]
        st, v = J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})
        check(st == 200 and v["state"] == "building" and v["busy"] is True, "Make it for the plan that was shown starts the build and answers at once")
        seen = []
        t0 = time.time()
        while time.time() < t0 + 40:
            v = J("GET", "/api/amv/status")[1]
            if v["progress"]:
                seen.append(v["progress"])
            if not v["busy"]:
                break
            time.sleep(0.02)
        check(v["state"] == "done" and v["film"] and v["film"].endswith(".mp4") and v["path"] and Path(v["path"]).resolve().is_relative_to((tmp / "films").resolve()) and Path(v["path"]).is_file(), "the build finishes: the film is in the films folder, its name and its printed path are in the answer")
        check(seen and all(p["stage"] == "Cutting the clips" and p["name"].startswith("scene") and "\\" not in p["name"] and "/" not in p["name"] for p in seen) and seen[-1]["of"] == 3, f"progress: a plain stage word, the clip number, a bare file name ({len(seen)} readings)")
        b = ([x for x in calls() if x["kind"] == "build"] or [{"req": {}}])[-1]["req"]
        check(b.get("plan_id") == pl["plan_id"] and Path(b.get("out") or "/nowhere").resolve().parent == (tmp / "films").resolve() and b.get("song") == c.get("song") and b.get("folder") == c.get("folder"), "D  the engine got the plan id that was shown and a film path inside the films folder")
        film = Path(v["path"])
        stt, hh, bd = req("GET", "/api/amv/film")
        check(stt == 200 and hh["content-type"] == "video/mp4" and bd == film.read_bytes() and hh["content-length"] == str(len(bd)) and "blob:" in hh["content-security-policy"], "the film is served with its length, from the films folder")
        # a film outside the films folder is never served or opened
        outside = tmp / "other" / "evil.mp4"
        outside.write_bytes(b"NOT-A-FILM")
        keep = dm.STATE["amv"]["film"]
        dm.STATE["amv"]["film"] = outside
        check(req("GET", "/api/amv/film")[0] == 404 and J("POST", "/api/amv/open-folder", {})[0] == 400 and opened == [], "D  a film that is not inside the films folder is not served and not opened")
        link = tmp / "films" / "link.mp4"
        try:
            os.symlink(outside, link)
            dm.STATE["amv"]["film"] = link
            check(req("GET", "/api/amv/film")[0] == 404, "D  a link inside the films folder that leads out is not served")
        except (OSError, NotImplementedError):
            check(True, "D  (this computer does not allow a link here: the link case was not run)")
        dm.STATE["amv"]["film"] = keep
        st, v = J("POST", "/api/amv/open-folder", {})
        check(st == 200 and v == {"opened": True} and opened == [str(film)] and J("POST", "/api/amv/open-folder", {"path": "C:\\x"})[0] == 400, "Open the folder shows the film in the computer's own window and answers no path; a body with a path is refused")
        # --- Stop
        a, b = choose(song="slow-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        pl = settle()["plan"]
        n2 = len(calls())
        J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})
        time.sleep(0.4)
        st, v = J("POST", "/api/amv/cancel", {})
        check(st == 200 and v["stopping"] is True and v["busy"] is True, "Stop is wired: it answers at once that it is stopping")
        v = settle(secs=30)
        cc = [x for x in calls()[n2:] if x["kind"] == "cancel"]
        check(v is not None and v["state"] == "cancelled" and v["message"] == ma.WORDS["stopped"] and v["film"] is None and len(cc) == 1 and Path(cc[0]["flag"]).resolve().is_relative_to((tmp / "work").resolve()), "Stop reaches the engine as a flag file in the work folder; the build ends as stopped, no film")
        check(not [p for p in (tmp / "films").iterdir() if p.name.startswith("amv-") and p.stat().st_size == 0] and len([p for p in (tmp / "films").glob("amv-*.mp4")]) == 1, "a stopped build leaves no film behind (only the first one is there)")
        check(J("POST", "/api/amv/cancel", {})[1].get("error") == ma.WORDS["nothing_running"], "Stop when nothing runs: one plain sentence")
        # --- refusals say one plain sentence, whatever the engine did
        cases = [("traceback-music.mp3", ma.WORDS["no_answer"]), ("chatter-music.mp3", ma.WORDS["no_answer"]), ("crash-music.mp3", ma.WORDS["no_answer"]), ("pathrefuse-music.mp3", ma.WORDS["plan_failed"]),
                 ("plainrefuse-music.mp3", "There is not enough footage for this music."), ("net-music.mp3", ma.WORDS["network"])]
        for song, want in cases:
            choose(song=song)
            J("POST", "/api/amv/rights", {"ok": True})
            J("POST", "/api/amv/plan", {})
            v = settle()
            check(v is not None and v["state"] == "failed" and v["message"] == want and v["plan"] is None and not any(x in json.dumps(v) for x in SECRETS) and str(tmp) not in json.dumps(v), f"the engine's answer for {song.split('-')[0]}: one plain sentence, no raw text, no path")
        # a build that fails the same way
        choose(song="okgood-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        pl = settle()["plan"]
        choose(song="okgood-music.mp3")                              # the same file again: the tick is cleared, a plan must be looked at again
        check(J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})[1].get("error") == ma.WORDS["need_rights"], "choosing again clears the tick: Make it needs the tick again")
        J("POST", "/api/amv/rights", {"ok": True})
        check(J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})[1].get("error") == ma.WORDS["need_plan"], "choosing again also clears the plan: Make it needs a new look first")
        for song in ("nofilm-music.mp3",):
            choose(song=song)
            J("POST", "/api/amv/rights", {"ok": True})
            J("POST", "/api/amv/plan", {})
            pl = settle()["plan"]
            J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})
            v = settle()
            check(v["state"] == "failed" and v["message"] == ma.WORDS["build_failed"] and v["film"] is None and not any(x in json.dumps(v) for x in SECRETS), "an engine that says ok but made no film: one plain sentence, no film")
        # --- the paths guard (unit)
        st_ = dm.STATE["amv"]
        good = {"song": str(st_["song"]), "folder": str(st_["folder"]), "plan_dir": str(tmp / "work" / "amv" / "plan"), "progress_file": str(tmp / "work" / "amv" / "p.json"), "cancel_flag": str(tmp / "work" / "amv" / "c.flag")}
        ma.guard_request(dict(good))
        ma.guard_request(dict(good, out=str(tmp / "films" / "a.mp4")), out_ok=True)
        bads = {"song elsewhere": dict(good, song=str(tmp / "other" / "x.mp3")), "folder elsewhere": dict(good, folder=str(tmp / "other")), "work path outside": dict(good, progress_file=str(tmp / "other" / "p.json")),
                "cancel flag outside": dict(good, cancel_flag=str(tmp / "films" / "c.flag")), "dotdot": dict(good, folder=str(tmp / "clips" / ".." / "other")), "plan dir outside": dict(good, plan_dir=str(tmp / "other"))}
        for what, r_ in bads.items():
            try:
                ma.guard_request(r_)
                check(False, f"D  the guard refuses {what}")
            except ma.Problem as e:
                check(str(e) == ma.WORDS["outside"], f"D  the guard refuses {what}, in one sentence")
        for what, r_ in {"film outside": dict(good, out=str(tmp / "other" / "a.mp4")), "film beside the films folder": dict(good, out=str(tmp / "films" / ".." / "a.mp4")), "a film in a plan": dict(good, out=str(tmp / "films" / "a.mp4"))}.items():
            try:
                ma.guard_request(r_, out_ok=what != "a film in a plan")
                check(False, f"D  the guard refuses {what}")
            except ma.Problem:
                check(True, f"D  the guard refuses {what}")
        # --- the one-at-a-time door with the song maker and the main job
        dm.STATE["amv"]["busy"] = True
        check(dm.clip_film_running() is True, "the page's own one-at-a-time check sees the AMV run")
        dm.STATE["amv"]["busy"] = False
        # the door is shut from BOTH sides (GAMES 12-07): a song film cannot start while an AMV run is busy, and an AMV run cannot start while the song maker is busy
        import maker_song as _ms0
        _ms0.attach(dm)
        dm.STATE["amv"]["busy"] = True
        try:
            _ms0._claim()
            check(False, "the song maker refuses to start while an AMV run is busy")
        except _ms0.Problem:
            check(True, "the song maker refuses to start while an AMV run is busy")
        dm.STATE["amv"]["busy"] = False
        was_song_on = dm.STATE.get("song_on")
        dm.STATE["song_on"] = True
        _ms0.S()["busy"] = True
        try:
            ma._claim()
            check(False, "an AMV run refuses to start while the song maker is busy")
        except ma.Problem:
            check(True, "an AMV run refuses to start while the song maker is busy")
        _ms0.S()["busy"] = False
        dm.STATE["song_on"] = was_song_on
        ma._release()
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
        ma.ENGINE_CMD = None

# ---------------------------------------------------------------------------------------------------- E  the page script's mode block (node)
print("E  the mode block of the page script (node)")
DRIVER_E = r"""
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
  if (sc.amv !== false) { mk('mode-amv', { hidden: true }); mk('amv-board'); }
  const bc = mk('mode-btn-compilation', { dataset: { mode: 'compilation' } }), bs = mk('mode-btn-song', { dataset: { mode: 'song' } });
  const ba = sc.amv !== false ? mk('mode-btn-amv', { dataset: { mode: 'amv' } }) : null;
  const btns = ba ? [bc, bs, ba] : [bc, bs];
  const mounts = [], amvMounts = [], urls = [];
  const document = { getElementById: id => els[id] || null, querySelectorAll: sel => sel === '#modes [role=radio]' ? btns : [] };
  const window = { ryagramSongMount: (root, host, opts) => { mounts.push({ root: root.id, opts }); return Promise.resolve(); }, ryagramSongApiHost: o => ({ token: o.token, back: o.back }),
    ryagramAmvMount: (root, host, opts) => { amvMounts.push({ root: root.id, token: host.token, opts }); return Promise.resolve(); }, ryagramAmvApiHost: o => ({ token: o.token, keys: Object.keys(o).sort().join(',') }) };
  const history = { replaceState: (a, b, u) => urls.push(u) };
  const location = { pathname: '/', search: '?t=tok', hash: sc.hash || '' };
  const body = `const T = 'tok'; const $ = id => document.getElementById(id);\n${block}\nreturn { setMode, modeGate, get mode() { return mode; } };`;
  const api = new Function('document', 'window', 'history', 'location', body)(document, window, history, location);
  const snap = () => ({ mode: api.mode, a: els['mode-comp-a'].hidden, b: els['mode-comp-b'].hidden, song: els['mode-song'].hidden, amv: els['mode-amv'] ? els['mode-amv'].hidden : null, strip: els.modes.hidden,
    checked: btns.map(b => b.attrs['aria-checked']), tab: btns.map(b => b.tabIndex), mounts: mounts.length, amvMounts: amvMounts.length, urls: urls.slice() });
  const res = { start: snap(), steps: [] };
  for (const step of sc.steps || []) {
    if (step[0] === 'click') els['mode-btn-' + step[1]].on.click();
    else if (step[0] === 'gate') api.modeGate(step[1]);
    else if (step[0] === 'key') { const b = els['mode-btn-' + step[1]]; let prevented = false; b.on.keydown({ key: step[2], preventDefault() { prevented = true; } }); res.prevented = prevented; }
    res.steps.push(snap());
  }
  res.amvMount0 = amvMounts[0] || null;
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


if not NODE:
    check(False, "node is not on the path: parts E and F DID NOT RUN")
else:
    work = Path(tempfile.mkdtemp(prefix="amv-node-"))
    try:
        (work / "yes.js").write_text(JS[JS.index(BLOCK_START):JS.index(BLOCK_END)], encoding="utf-8")
        dm.MODE_STRIP_SIGNED_OUT = False
        (work / "no.js").write_text(dm.maker_js()[dm.maker_js().index(BLOCK_START):dm.maker_js().index(BLOCK_END)], encoding="utf-8")
        dm.MODE_STRIP_SIGNED_OUT = True
        (work / "sc.json").write_text(json.dumps([
            {"hash": "", "steps": [["click", "amv"], ["click", "compilation"], ["click", "amv"], ["click", "song"], ["click", "amv"]]},
            {"hash": "#mode=amv", "steps": []},
            {"hash": "#mode=song", "steps": []},
            {"hash": "#mode=amv", "amv": False, "steps": []},
            {"hash": "", "steps": [["key", "compilation", "ArrowLeft"], ["key", "amv", "ArrowRight"]]},
            {"hash": "", "steps": [["gate", {"state": "signed_out"}], ["click", "amv"], ["gate", {"state": "signed_in"}]]},
        ]), encoding="utf-8")
        R = run_driver(DRIVER_E, [work / "yes.js", work / "sc.json"], work)
        if R is None:
            check(False, "the mode block ran under node")
        else:
            r0, r1, r2, r3, r4, r5 = R
            s = r0["steps"]
            check(s[0]["mode"] == "amv" and s[0]["a"] is True and s[0]["b"] is True and s[0]["song"] is True and s[0]["amv"] is False and s[0]["amvMounts"] == 1 and s[0]["checked"] == ["false", "false", "true"] and s[0]["urls"] == ["/?t=tok#mode=amv"], "choosing AMV: the compilation cards and the song section hidden, the AMV section shown, the board mounted once, the address says #mode=amv")
            check(r0["amvMount0"] == {"root": "amv-board", "token": "tok", "opts": {"idPrefix": "amv-"}}, "the board is mounted in its slot with the page's own token and the amv- id prefix")
            check(s[1]["mode"] == "compilation" and s[1]["a"] is False and s[1]["amv"] is True and s[1]["amvMounts"] == 1 and s[2]["mode"] == "amv" and s[2]["amvMounts"] == 1, "back to compilation: the cards come back; AMV again keeps the same board (mounted once: nothing chosen is lost)")
            check(s[3]["mode"] == "song" and s[3]["amv"] is True and s[3]["song"] is False and s[3]["mounts"] == 1 and s[3]["amvMounts"] == 1 and s[4]["mode"] == "amv" and s[4]["song"] is True and s[4]["amvMounts"] == 1, "song and AMV are two sections: each hides the other, each is mounted once")
            check(r1["start"]["mode"] == "amv" and r1["start"]["amv"] is False and r1["start"]["amvMounts"] == 1 and r1["start"]["urls"] == [], "an address with #mode=amv opens in AMV mode, and writes nothing to the address by itself")
            check(r2["start"]["mode"] == "song" and r2["start"]["amvMounts"] == 0, "an address with #mode=song still opens the song, with no AMV board mounted")
            check(r3["start"]["mode"] == "compilation" and r3["start"]["amvMounts"] == 0, "WITHOUT the AMV section in the page, #mode=amv opens the compilation mode and mounts nothing")
            check(r4["steps"][0]["mode"] == "amv" and r4["prevented"] is True and r4["steps"][1]["mode"] == "compilation", "the arrow keys walk the strip, three choices around")
            g = r5["steps"]
            check(g[1]["mode"] == "amv" and g[1]["strip"] is False and g[2]["mode"] == "amv", "SIGNED OUT, strip allowed: the AMV mode opens with no sign-in and stays")
        (work / "sc2.json").write_text(json.dumps([{"hash": "#mode=amv", "steps": []}, {"hash": "", "steps": [["gate", {"state": "signed_out"}], ["click", "amv"], ["gate", {"state": "signed_in"}], ["click", "amv"], ["gate", {"state": "signed_out"}]]}]), encoding="utf-8")
        R2 = run_driver(DRIVER_E, [work / "no.js", work / "sc2.json"], work)
        if R2 is None:
            check(False, "the other answer ran under node")
        else:
            q0, q1 = R2
            t = q1["steps"]
            check(q0["start"]["mode"] == "compilation" and q0["start"]["amvMounts"] == 0, "the other answer (strip only when signed in): an address with #mode=amv does not open the board before the sign-in answer is known")
            check(t[1]["mode"] == "compilation" and t[1]["amvMounts"] == 0 and t[3]["mode"] == "amv" and t[3]["amvMounts"] == 1 and t[4]["mode"] == "compilation" and t[4]["strip"] is True, "the other answer: signed out, a press on AMV does nothing; signed in it opens; signing out goes back to compilation mode")
    finally:
        shutil.rmtree(work, ignore_errors=True)

# ---------------------------------------------------------------------------------------------------- F  the board mounted (node)
print("F  the AMV board mounted in a page (node)")
DRIVER_F = r"""
const fs = require('fs'), vm = require('vm');
const [, , modelPath, amvPath, pagePath] = process.argv;
const rd = p => fs.readFileSync(p, 'utf8').replace(/\r\n/g, '\n');
class Node {}
class Text extends Node { constructor(t) { super(); this.text = t; this.parent = null; } }
class El extends Node {
  constructor(tag) { super(); this.tag = tag; this.attrs = {}; this.children = []; this.parent = null; this.on = {}; this._src = ''; this.checked = false; }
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
}
const textOf = n => n instanceof Text ? n.text : n.children.map(textOf).join('');
const body = new El('body'), html = new El('html');
const walk = (n, f) => { if (n instanceof El) { f(n); n.children.forEach(c => walk(c, f)); } };
const find = pred => { let r = null; walk(body, n => { if (!r && pred(n)) r = n; }); return r; };
const root = new El('div'); root.attrs.id = 'amv-board'; body.append(root);
const pageIds = JSON.parse(rd(pagePath));
const document = { createElement: t => new El(t), createTextNode: t => new Text(String(t)), documentElement: html, getElementById: id => find(n => n.attrs.id === id) };
const sandbox = { document, Node, fetch: async () => ({ ok: false, status: 404, json: async () => ({}) }), location: { search: '?t=tok' }, sessionStorage: { getItem: () => null, setItem() {} }, URLSearchParams, setTimeout, clearTimeout, URL: { createObjectURL: () => 'blob:x', revokeObjectURL() {} }, console };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(rd(modelPath), sandbox);
vm.runInContext(rd(amvPath), sandbox);
const tick = () => new Promise(r => setImmediate(r));
const settle = async () => { for (let i = 0; i < 30; i++) await tick(); };
// a made-up maker: the same answers the real routes give, kept by the test
const SECRET_TEXT = 'Traceback C:\\Users\\someone\\engine.py';
const m = { st: { state: 'idle', busy: false, song: null, folder: null, rights: false, plan: null, progress: null, message: '', stopping: false, film: null, path: null }, calls: [] };
const PLAN = { plan_id: 'plan00aa11bb', metrics: { cuts: 42, planned_ms: 61000, song_ms: 64000, shots_used: 40, shots_total: 55, clips_read: 6, clips_left_out: 1 }, summary: 'A cut on every second beat.', shortfall: 'The footage runs out 3 seconds before the music ends.', short: true, effects: ['slow zoom'], parts: ['Verse'], warnings: ['One video was too dark to use.'], beats_per_cut: 2, buildable: true };
const host = {
  status: async () => JSON.parse(JSON.stringify(m.st)),
  pickSong: async () => { m.calls.push('song'); Object.assign(m.st, { song: 'my-music.mp3', rights: false, plan: null }); return JSON.parse(JSON.stringify(m.st)); },
  pickFolder: async () => { m.calls.push('folder'); Object.assign(m.st, { folder: 'clips', rights: false, plan: null }); return JSON.parse(JSON.stringify(m.st)); },
  rights: async ok => { m.calls.push('rights:' + ok); m.st.rights = !!ok; return JSON.parse(JSON.stringify(m.st)); },
  plan: async () => { m.calls.push('plan'); if (m.failNext) { const t = m.failNext; m.failNext = null; throw new Error(t); } m.st.plan = PLAN; m.st.state = 'planned'; return JSON.parse(JSON.stringify(m.st)); },
  build: async id => { m.calls.push('build:' + id); Object.assign(m.st, { state: 'building', busy: true, progress: { stage: 'Cutting the clips', clip: 2, of: 3, name: 'scene2.mp4' } }); return JSON.parse(JSON.stringify(m.st)); },
  cancel: async () => { m.calls.push('cancel'); m.st.stopping = true; return JSON.parse(JSON.stringify(m.st)); },
  openFolder: async () => { m.calls.push('open'); return { opened: true }; },
  film: async () => ({ url: 'blob:film1' }),
};
const click = id => { const b = document.getElementById(id); return b.on.click({ target: b, isTrusted: true }); };
const dis = id => document.getElementById(id).disabled;
(async () => {
  const O = {};
  O.noAutoBoot = !html.attrs['data-ready'] && root.children.length === 0;
  O.api = typeof sandbox.ryagramAmvMount + '/' + typeof sandbox.ryagramAmvApiHost;
  const p1 = sandbox.ryagramAmvMount(root, host, { idPrefix: 'amv-', pollMs: 5 });
  const p2 = sandbox.ryagramAmvMount(root, host, { idPrefix: 'amv-', pollMs: 5 });
  await p1; await settle();
  O.sameMount = p1 === p2; O.ready = root.attrs['data-ready'] === '1' && !html.attrs['data-ready']; O.rootClass = root.className;
  const idsOf = () => { const a = []; walk(root, n => { if (n.attrs.id) a.push(n.attrs.id); }); return a; };
  O.ids0 = idsOf();
  O.collide = idsOf().filter(i => pageIds.includes(i) && i !== 'amv-board');
  O.start = { tick: dis('amv-tick'), look: dis('amv-look'), make: dis('amv-make'), stop: dis('amv-stop'), pick: dis('amv-pick-music') };
  await click('amv-pick-music'); await settle();
  O.afterMusic = { tick: dis('amv-tick'), look: dis('amv-look'), name: document.getElementById('amv-music-name').textContent };
  await click('amv-pick-folder'); await settle();
  O.afterFolder = { tick: dis('amv-tick'), look: dis('amv-look'), make: dis('amv-make') };
  const tick1 = document.getElementById('amv-tick'); tick1.checked = true;
  await tick1.on.change({ target: tick1, isTrusted: true }); await settle();
  O.afterTick = { look: dis('amv-look'), make: dis('amv-make'), checked: document.getElementById('amv-tick').checked };
  // a press that is not a person's (a script's click) does nothing
  const callsBefore = m.calls.length; const lk = document.getElementById('amv-look'); await lk.on.click({ target: lk, isTrusted: false }); await settle();
  O.scriptPress = m.calls.length === callsBefore;
  await click('amv-look'); await settle();
  O.planned = { make: dis('amv-make'), lines: textOf(document.getElementById('amv-plan-lines')), warns: textOf(document.getElementById('amv-plan-warns')), hidden: document.getElementById('amv-s-plan').hidden };
  await click('amv-make'); await settle();
  O.building = { stop: dis('amv-stop'), make: dis('amv-make'), look: dis('amv-look'), pick: dis('amv-pick-music'), tick: dis('amv-tick'), card: !!document.getElementById('amv-progress'), line: textOf(document.getElementById('amv-progress-line')),
    bar: document.getElementById('amv-progress') && (function () { let b = null; walk(document.getElementById('amv-progress'), n => { if (n.tag === 'progress') b = n; }); return b ? b.attrs.value + '/' + b.attrs.max : null; })() };
  await click('amv-stop'); await settle();
  O.stopping = { text: textOf(document.getElementById('amv-progress')), stop: dis('amv-stop') };
  // the maker says the build is done
  Object.assign(m.st, { state: 'done', busy: false, stopping: false, progress: null, film: 'amv-1.mp4', path: 'FILMS/amv-1.mp4', message: 'Your film is ready: amv-1.mp4, in films.' });
  await new Promise(r => setTimeout(r, 40)); await settle();
  O.done = { path: textOf(document.getElementById('amv-film-path')), msg: textOf(document.getElementById('amv-film-msg')), src: (function () { let v = null; walk(root, n => { if (n.tag === 'video') v = n; }); return v && v.src; })(), cardGone: !document.getElementById('amv-progress') };
  await click('amv-open-folder'); await settle();
  O.opened = textOf(document.getElementById('amv-folder-note'));
  // a failure: only the sentence the maker gave is drawn
  m.failNext = 'The film could not be made. Nothing was kept.';
  await click('amv-look'); await settle();
  O.failed = textOf(document.getElementById('amv-msg'));
  O.calls = m.calls;
  O.idsAll = idsOf();
  O.buttons = (() => { const a = []; walk(root, e => { if (e.tag === 'button') a.push(textOf(e)); }); return a; })();
  O.all = textOf(root);
  O.headings = (() => { const a = []; walk(root, e => { if (/^h[1-6]$/.test(e.tag)) a.push(e.tag); }); return a; })();
  console.log(JSON.stringify(O));
})().catch(e => { console.log(JSON.stringify({ crash: String(e && e.stack || e).slice(0, 300) })); });
"""
if NODE:
    work = Path(tempfile.mkdtemp(prefix="amv-node2-"))
    try:
        page_ids = sorted(set(re.findall(r'\bid="([^"]+)"', PAGE_BOTH)) | set(re.findall(r"\bid: '([^']+)'", JS)) | set(re.findall(r"getElementById\('([^']+)'\)", JS)))
        (work / "ids.json").write_text(json.dumps(page_ids), encoding="utf-8")
        F = run_driver(DRIVER_F, [TOOLS / "maker-amv" / "amv-model.js", TOOLS / "maker-amv" / "amv.js", work / "ids.json"], work)
        if F is None or "crash" in F:
            check(False, "the AMV board ran mounted under node" + ("" if F is None else f" ({F['crash'][:160]})"))
        else:
            check(F["noAutoBoot"] is True and F["api"] == "function/function", "loading the board script mounts nothing by itself and offers the mount and the maker's host")
            check(F["sameMount"] is True and F["ready"] is True and "amv-mount" in F["rootClass"], "a second mount call is the same mount; the root is marked ready and carries the amv-mount class")
            check(len(F["ids0"]) >= 12 and all(i.startswith("amv-") for i in F["ids0"]) and all(i.startswith("amv-") for i in F["idsAll"]), f"every id the board made starts with amv- ({len(F['idsAll'])} ids)")
            check(F["collide"] == [] and len(page_ids) > 100, f"none of the board's ids is an id the page uses ({F['collide']}; {len(page_ids)} page ids compared)")
            check(F["start"] == {"tick": True, "look": True, "make": True, "stop": True, "pick": False}, "at the start only the two Choose buttons work: the tick, Look first, Make it and Stop are off")
            check(F["afterMusic"]["tick"] is True and F["afterMusic"]["look"] is True and "my-music.mp3" in F["afterMusic"]["name"] and F["afterFolder"]["tick"] is False and F["afterFolder"]["look"] is True and F["afterFolder"]["make"] is True, "the tick can be ticked only once the music AND the folder are chosen; Look first still waits for the tick")
            check(F["afterTick"] == {"look": False, "make": True, "checked": True}, "ticked: Look first works; Make it still waits for a plan")
            check(F["scriptPress"] is True, "a press that is not a person's (a script's click) does nothing")
            check(F["planned"]["make"] is False and F["planned"]["hidden"] is False and "Length: 1:01 (the music is 1:04)." in F["planned"]["lines"] and "Cuts: 42." in F["planned"]["lines"] and "runs out 3 seconds" in F["planned"]["lines"] and "Effects on: slow zoom." in F["planned"]["lines"] and "too dark" in F["planned"]["warns"], "the plan view: length, cuts, the shortfall line, the effects, the warning; Make it works")
            check(F["building"]["stop"] is False and F["building"]["make"] is True and F["building"]["look"] is True and F["building"]["pick"] is True and F["building"]["tick"] is True and F["building"]["card"] is True and F["building"]["bar"] == "2/3" and F["building"]["line"] == "Cutting the clips, clip 2 of 3: scene2.mp4", "while it builds: only Stop works, the progress card shows the stage, the clip and a bar")
            check("build:plan00aa11bb" in F["calls"] and F["calls"].count("plan") == 2, "Make it sends the plan id the page was shown")
            check("cancel" in F["calls"] and "Stopping..." in F["stopping"]["text"] and F["stopping"]["stop"] is True, "Stop is wired: it asks the maker to cancel and the card says it is stopping")
            check(F["done"]["path"] == "Your film is at: FILMS/amv-1.mp4" and "Your film is ready" in F["done"]["msg"] and F["done"]["src"] == "blob:film1" and F["done"]["cardGone"] is True, "when it is done: the printed path, the film inline, the progress card gone")
            check("open" in F["calls"] and F["opened"] == "Opened the folder.", "Open the folder asks the maker and says it did")
            check(F["failed"] == "The film could not be made. Nothing was kept.", "a failure shows only the sentence the maker gave")
            check(F["headings"] and "h1" not in F["headings"] and "Back to Plan" not in F["buttons"] and F["all"].count("for your own use") == 0, "no heading of its own, no back button, and the DRAFT notice is not on the board")
            check(not any(x in F["all"] for x in ("Traceback", "someone", "C:\\")), "nothing raw is on the board")
    finally:
        shutil.rmtree(work, ignore_errors=True)

# ---------------------------------------------------------------------------------------------------- G  the style
print("G  the style")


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


css = re.sub(r"/\*.*?\*/", "", AMV_CSS, flags=re.S)
bad = []
for head, inner in rules(css):
    group = [h2 for h2, _ in rules(inner)] if head.startswith(chr(64) + "media") else [head]
    for sel_list in group:
        for sel in sel_list.split(","):
            if not sel.strip().startswith(".amv-mount"):
                bad.append(sel.strip())
check(not bad and len(rules(css)) > 15, f"every selector of amv.css starts with .amv-mount, so it cannot restyle the page it sits in ({bad[:3]})")
check(":root" not in css and "body" not in css and "html" not in css and "{*" not in css.replace(" ", "") and "\n*" not in css, "no :root, body, html or bare * rule")
check(".amv-mount{--a-ink:var(--ink," in css, "its own colours are variables of .amv-mount that read the page's, with plain fallbacks")

# ---------------------------------------------------------------------------------------------------- H  the bundle
print("H  the bundle")
import make_app_bundle as mab  # noqa: E402

t_none, p_none = mab.shipped("", False)
t_amv, p_amv = mab.shipped("--amv", False)
t_both, p_both = mab.shipped("--song --amv", False)
check("maker_amv.py" not in t_none and "maker-amv" not in p_none and "maker_amv.py" not in mab.shipped("--song", False)[0] and "maker-amv" not in mab.shipped("--edit --live", False)[1], "a build without --amv carries neither maker_amv.py nor the AMV page folder")
check("maker_amv.py" in t_amv and "maker-amv" in p_amv and "maker_song.py" in t_amv and "maker-song" not in p_amv and "maker_amv.py" in t_both and {"maker-amv", "maker-song"} <= set(p_both), "a build with --amv carries both; the song page folder only with --song")
check((TOOLS / "maker_amv.py").is_file() and all((TOOLS / "maker-amv" / f).is_file() for f in ("amv.js", "amv-model.js", "amv.css")) and not (TOOLS / "maker-amv" / "fixture.js").exists(), "the files the build names are there (and no test fixture beside the page)")
check("--amv" in mab.MAKER_EXTRA_ALLOWED and 'add_argument("--amv"' in (TOOLS / "desktop_maker.py").read_text(encoding="utf-8"), "the start file may pass --amv and the maker knows the switch (the build checks for it)")

# ---------------------------------------------------------------------------------------------------- no dialog
print("the end: no dialog was reached")
check(not TK_HITS0 and not DIALOG_REFUSED0, f"no picker was reached in this whole run (tk hits {len(TK_HITS0)}, refused dialog commands {len(DIALOG_REFUSED0)})")
print()
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
