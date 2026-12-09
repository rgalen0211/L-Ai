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
ENGINE = Path(os.environ.get("AMV_TEST_ENGINE") or os.path.join(tempfile.gettempdir(), "Ryagram-songreq-1206"))     # read only: the server imports its recipe module; the AMV engine itself is the stand-in below
FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


import desktop_maker as dm  # noqa: E402
import maker_amv as ma  # noqa: E402
import ryagram_folder_pick as FP  # noqa: E402

GUESS_DEFAULT = ma.LAST_CLIP_GUESS_S                              # the real value, before any part of this test shortens it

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
NEW = [dm.MODE_AMV, dm.MODE_AMV_BETA_LINE, *ma.WORDS.values(), *ma.STAGE_WORDS.values(), ma.STAGE_DEFAULT, ma.STAGE_START, ma.STAGE_MAKING, ma.STAGE_UNSURE, *[w for t in ma._FX_WORDS for w in t[1:]], *[w for _k, w in ma._FX_FLAGS]]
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
check(PAGE_AMV.index('<h1 tabindex="-1">Compilations</h1>') < PAGE_AMV.index('id="modes"') < PAGE_AMV.index('id="mode-comp-a"') < PAGE_AMV.index('id="mode-amv"'), "the strip is at the top, under the name and above every card; the AMV section comes after the cards")
check('id="airq"' in PAGE_AMV and PAGE_AMV.index('id="mode-comp-a"') < PAGE_AMV.index('id="airq"') < PAGE_AMV.index('id="mode-comp-b"'), "the AI's request card is still outside both wrappers: it shows in every mode")
tags = re.findall(r"<script\b[^>]*>", PAGE_AMV)
check(tags == ['<script src="/share-model.js">', '<script src="/share.js">', '<script src="/amv-model.js">', '<script src="/amv.js">', '<script src="/maker.js">'], f"scripts: the Share box's two (FACES 12-09), the model and the board, then the page script last, none inline ({tags})")
check(not re.search(r"<style|\sstyle=|\son[a-z]+=", PAGE_BOTH) and '<link rel="stylesheet" href="/amv.css">' in PAGE_AMV and PAGE_AMV.index("/maker.css") < PAGE_AMV.index("/amv.css"), "no inline style or handler; the board's style loads after the page's own")
ids = re.findall(r'\bid="([^"]+)"', PAGE_BOTH)
check(len(ids) == len(set(ids)), "no id is used twice on the page with every switch on")
modeblock = JS[JS.index(BLOCK_START):JS.index(BLOCK_END)]
check("airq" not in modeblock and "newreq" not in modeblock and "signin" not in modeblock and "AMV" not in modeblock, "the mode block never touches the request card, the compilation form or the sign-in card")

# ---------------------------------------------------------------------------------------------------- C and D  the real server and the stand-in engine
print("C  the real server with the stand-in engine")
STANDIN = r'''
import hashlib, json, os, pathlib, subprocess, sys, time
kind, arg = sys.argv[1], sys.argv[2]
LOG = os.environ.get("STANDIN_LOG") or str(pathlib.Path(__file__).with_name("calls.log"))
SCHEMA = "ryagram.amv-answer/0"
STOPPED = "Stopped after 7 of 400 clips were read. Nothing was cut and nothing was made; every clip already read is kept, so a second run carries on."
BIG_REFUSAL = ("Not enough picture for this song, so nothing was cut: 12.3 s of CALM picture is missing (the song's calm parts need 40.0 s; the folder has 27.7 s); 8.1 s of BUSY picture is missing "
               "(the song's loud parts need 30.0 s; the folder has 21.9 s); 6.0 s of picture is missing (the song needs 70.0 s; the folder has 64.0 s). Add videos to the show folder, or choose a shorter song.")
SHORT = "Your footage lasts 1.0 of the 1.1 minutes of your song, so the film would stop early (at 1:01 of the song's 1:04)."
def log(x):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(x) + "\n")
def refuse(text, cancelled=False):
    # the REAL refusal (amv_request._refusal): ok false, kind amv, cancelled bool, error (words), warnings [error]; the exit code is 2 and stdout still holds the JSON
    print(json.dumps({"schema": SCHEMA, "ok": False, "kind": "amv", "cancelled": cancelled, "error": text, "warnings": [text]}))
    sys.exit(2)
if kind == "cancel":
    pathlib.Path(arg).write_text("stop")
    log({"kind": "cancel", "flag": arg})
    print(json.dumps({"ok": True, "cancel_flag": arg}))
    sys.exit(0)
req = json.load(open(arg, encoding="utf-8"))
log({"kind": kind, "req": req})
name = pathlib.Path(req["song"]).name
flag = pathlib.Path(req["cancel_flag"])
def progress(k, n):
    # the REAL progress: one small JSON, the only stage today is footage, clip counts from 0 and is written BEFORE that clip is read, name is the video file's own name
    pathlib.Path(req["progress_file"]).write_text(json.dumps({"stage": "footage", "clip": k, "of": n, "name": "scene" + str(k + 1) + ".mkv"}))
if "hang" in name:
    child = subprocess.Popen([sys.executable, "-I", "-B", "-c", "import time; time.sleep(25)"])
    pathlib.Path(LOG).with_name("child.pid").write_text(str(child.pid))
    time.sleep(25)
    sys.exit(0)
if "traceback" in name:
    print('Traceback (most recent call last):\n  File "C:\\Users\\someone\\engine\\amv.py", line 3, in plan\nValueError: bad C:\\Users\\someone\\secret.mp4')
    sys.exit(1)
if "chatter" in name:
    print("hello, this is plain text and not an answer")
    sys.exit(0)
if "crash" in name:
    sys.exit(3)
if "silent" in name:
    sys.exit(0)
if "stopmid" in name and kind == "plan":
    progress(2, 12)
    sys.exit(1)
if "noerr" in name:
    print(json.dumps({"schema": SCHEMA, "ok": False, "kind": "amv", "cancelled": False}))
    sys.exit(2)
if "unknownans" in name:
    print(json.dumps({"schema": SCHEMA, "result": "something new"}))
    sys.exit(0)
if "buildmid" in name and kind == "build":
    progress(1, 3)
    sys.exit(1)
if "pathrefuse" in name:
    refuse("Could not read C:\\Users\\someone\\secret\\clip.mp4 here")
if "plainrefuse" in name:
    refuse("There is not enough footage for this music.")
if "bigrefuse" in name:
    refuse(BIG_REFUSAL)
if "hugerefuse" in name:
    refuse(BIG_REFUSAL + " " + BIG_REFUSAL)
if ("beatrefuse" in name and req.get("bpm") is None or "beatstill" in name) and kind == "plan":
    refuse("The song could not be read for its beat: no steady beat found: only 38% of the strong attacks line up with the best 97.0 BPM grid (confidence 0.38; this tempo needs 0.46). If you know the song's tempo, give it with --bpm")
if "net" in name and kind == "plan":
    print(json.dumps({"ok": True, "plan_id": "plan00net1", "metrics": {"cuts": 4}, "network_attempts": 2}))
    sys.exit(0)
pid = "amvplan-" + hashlib.sha256((name + pathlib.Path(req["folder"]).name).encode()).hexdigest()     # the real plan id is long: 72 characters
if kind == "plan":
    if flag.exists():
        refuse(STOPPED, True)                    # a stop flag that was not cleared would stop THIS run at once
    if "cancelplan" in name:
        refuse("Halted at your request (code zzz). Nothing was made.", True)
    for k in range(3):
        progress(k, 3)
        time.sleep(0.03)
    summary = ("AMV plan " + pid + " for " + name + ": nothing has been encoded.\n  42 cuts, 1:01 of a 1:04 song; 1 to 4 beats per cut (mean 2.1).\n"
               "  2 loud and 3 calm part(s); the drop is at 0:31.\n  40 of 55 shots used, from 6 video(s) (1 left out).\n"
               "  effects on: speed ramps, freeze + flash, punch-in zoom, a real ending.\n  " + SHORT)
    parts = [{"start_ms": 0, "end_ms": 9000, "label": None, "kind": "calm", "cuts": 3, "beats": 6}, {"start_ms": 9000, "end_ms": 30000, "label": None, "kind": "loud", "cuts": 20, "beats": 40},
             {"start_ms": 30000, "end_ms": 45000, "label": "Chorus", "kind": "loud", "cuts": 14, "beats": 30}, {"start_ms": 45000, "end_ms": 55000, "label": None, "kind": "calm", "cuts": 3, "beats": 6},
             {"start_ms": 55000, "end_ms": 64000, "label": None, "kind": "calm", "cuts": 2, "beats": 4}]
    print(json.dumps({"schema": SCHEMA, "ok": True, "kind": "amv", "plan_id": pid, "buildable": True, "warnings": [SHORT, "One video was too dark to use.", "see C:\\Users\\someone\\x.log for more"],
                      "metrics": {"cuts": 42, "planned_ms": 61000, "song_ms": 64000, "shots_used": 40, "shots_total": 55, "clips_read": 6, "clips_left_out": 1},
                      "shortfall": SHORT, "short": True,
                      "effects": {"freeze_flash": 2, "punch_in_zoom": 1, "speed_ramp": 2, "impact_shots": 0, "real_ending": True, "crossfades": False},
                      "parts": parts, "beats_per_cut": {"histogram": {"1": 3, "2": 30, "4": 9}, "min": 1, "max": 4, "mean": 2.1}, "summary": summary, "network_attempts": 0}))
    sys.exit(0)
if req.get("plan_id") != pid:
    refuse("That plan is not the one that was made.")
slow = "slow" in name
n = 400 if slow else 3
for i in range(n):
    if slow and i == 0:
        pathlib.Path(req["out"]).write_bytes(b"PART")
    progress(i, n)
    if flag.exists() and "latestop" not in name:
        refuse("There is not enough footage for this music." if "failstop" in name else STOPPED, "failstop" not in name)
    time.sleep(0.05)
if "makestage" in name:
    pathlib.Path(req["progress_file"]).write_text(json.dumps({"stage": "making", "done": 2, "of": 3}))       # ENGINE ef7d5aee: the making stage, written when it starts
if not slow:
    time.sleep(0.8)                              # the reading is over: the progress file stops changing while the film is made
film = pathlib.Path(req["out"])
if "nofilm" in name:
    print(json.dumps({"schema": SCHEMA, "ok": True, "kind": "amv", "plan_id": pid, "film": film.name, "cuts": 42, "seconds": 61.0, "warnings": [], "network_attempts": 0}))
    sys.exit(0)
film.write_bytes(b"INVENTED-FILM-BYTES-" * 2000)
print(json.dumps({"schema": SCHEMA, "ok": True, "kind": "amv", "plan_id": pid, "film": "someother.mp4" if "otherfilm" in name else film.name, "cuts": 42, "seconds": 61.0, "warnings": [], "network_attempts": 0}))
'''
SECRETS = ("someone", "secret", "Traceback", "engine\\\\", "C:\\\\Users")
BIG_TEXT = ("Not enough picture for this song, so nothing was cut: 12.3 s of CALM picture is missing (the song's calm parts need 40.0 s; the folder has 27.7 s); 8.1 s of BUSY picture is missing "
            "(the song's loud parts need 30.0 s; the folder has 21.9 s); 6.0 s of picture is missing (the song needs 70.0 s; the folder has 64.0 s). Add videos to the show folder, or choose a shorter song.")
BIG_EXPECT = BIG_TEXT.replace("the show folder", "your folder")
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
    ma.LAST_CLIP_GUESS_S = 0.3                                    # the stand-in's build pauses 0.8 s after its last clip: that is "the file stopped changing"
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

    def choose(song="my-music.mp3", folder="clips", inside="a.mp4"):
        f = tmp / "music" / song
        f.write_bytes(b"INVENTED-SOUND")
        (tmp / folder).mkdir(exist_ok=True)
        if inside:
            (tmp / folder / inside).write_bytes(b"x")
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
        pl = (v and v["plan"]) or {"plan_id": "", "metrics": {}, "shortfall": "", "warnings": [], "effects": [], "parts": {}, "beats_per_cut": None}
        check(v is not None and v["state"] == "planned" and len(pl["plan_id"]) == 72 and pl["metrics"].get("cuts") == 42 and pl["metrics"].get("song_ms") == 64000 and pl["metrics"].get("shots_total") == 55 and pl.get("short") is True and pl.get("buildable") is True,
              "the plan the page gets from the engine's shape (a long plan id: this stand-in's is 72 characters, the real one is 16, see part I): id, metrics, short, buildable")
        check(pl["effects"] == ["Freeze frame and flash on 2 hits", "Punch-in zoom on 1 hit", "Speed ramp on 2 shots", "A real ending"], f"CC2 2  the effects dict of counts is named in plain words, only the ones that are on ({pl['effects']})")
        check(pl["beats_per_cut"] == {"min": 1, "max": 4}, "CC2 3  beats per cut: the dict becomes its min and max")
        check(pl["parts"] == {"loud": 2, "calm": 3, "labels": ["Chorus"]}, f"CC2 3  parts with a label that is None: the loud and calm counts, and the labelled one by its label ({pl['parts']})")
        check("summary" not in pl and "nothing has been encoded" not in json.dumps(v) and "AMV plan" not in json.dumps(v), "CC2 1  the engine's five-line summary is never shown or passed on: the page builds its own summary from the metrics")
        check(pl["shortfall"].startswith("Your footage lasts") and pl["warnings"] == ["One video was too dark to use."], "the engine's plain sentences come through; a warning with a path in it is dropped, never shown; the shortfall is not said twice")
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
        n_cancel0 = len([x for x in calls() if x["kind"] == "cancel"])
        late_stop = None
        t0 = time.time()
        while time.time() < t0 + 40:
            v = J("GET", "/api/amv/status")[1]
            if v["progress"]:
                seen.append(v["progress"])
                if v["progress"]["phase"] == "unsure" and late_stop is None:
                    late_stop = J("POST", "/api/amv/cancel", {})        # F3: the page is not sure Stop still works: it refuses in words
            if not v["busy"]:
                break
            time.sleep(0.02)
        check(v["state"] == "done" and v["film"] and v["film"].endswith(".mp4") and v["path"] and Path(v["path"]).resolve().is_relative_to((tmp / "films").resolve()) and Path(v["path"]).is_file(), "the build finishes: the film is in the films folder, its name and its printed path are in the answer")
        ph = [p["phase"] for p in seen]
        rd = [p for p in seen if p["phase"] == "reading"]
        check("reading" in ph and "unsure" in ph and "making" not in ph and ph.index("reading") < len(ph) - 1 - ph[::-1].index("unsure") and ph[-1] == "unsure", f"F1  the engine at this base never says making: after the last clip and a long quiet the page says it is not sure, never Making your film ({sorted(set(ph))})")
        check(all(p["stage"] == ma.STAGE_UNSURE and p["clip"] == 3 and p["of"] == 3 for p in seen if p["phase"] == "unsure") and ma.STAGE_UNSURE == "Working on it, still reading or making. This can take a while.", "F1  the unsure words are Working on it, still reading or making, with the last clip kept")
        check(late_stop is not None and late_stop[0] == 200 and len([x for x in calls() if x["kind"] == "cancel"]) == n_cancel0 + 1, "F3  Stop while the page is not sure it still works: it is asked for (the film may still be in its reading), the flag is set")
        check(rd and all(p["stage"] == "Reading your videos" and p["name"].startswith("scene") and p["name"].endswith(".mkv") and "\\" not in p["name"] and "/" not in p["name"] and 1 <= p["clip"] <= 3 and p["of"] == 3 for p in rd) and rd[-1]["clip"] == 3, f"CC2 4  progress: clip k of n (the engine counts from 0, the page from 1), a bare file name ({len(seen)} readings)")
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
        # --- F1 + F3: only the engine's own making stage is called making; from there on Stop is refused in words
        def build_for(song):
            choose(song=song)
            J("POST", "/api/amv/rights", {"ok": True})
            J("POST", "/api/amv/plan", {})
            plan_ = settle()["plan"]
            if plan_ is None:
                check(False, "CC2 5  the stop flag is deleted when a run ends: a Look after a Stop still plans (" + song.split("-")[0] + ")")
                return
            J("POST", "/api/amv/build", {"plan_id": plan_["plan_id"]})
        n3 = len([x for x in calls() if x["kind"] == "cancel"])
        build_for("makestage-music.mp3")
        seen2, refused, t0 = [], None, time.time()
        while time.time() < t0 + 40:
            v = J("GET", "/api/amv/status")[1]
            if v["progress"]:
                seen2.append(v["progress"])
                if v["progress"]["phase"] == "making" and refused is None:
                    refused = J("POST", "/api/amv/cancel", {})
            if not v["busy"]:
                break
            time.sleep(0.02)
        mk = [p for p in seen2 if p["phase"] == "making"]
        check(mk and all(p["stage"] == "Making your film" and p["done"] == 2 and p["of"] == 3 and p["clip"] is None for p in mk) and not [p for p in seen2 if p["phase"] == "unsure"], f"F1  the engine's own making stage ({{stage making, done 2, of 3}}) is shown as making with done 2 of 3, and is never turned into unsure ({sorted(set(p['phase'] for p in seen2))})")
        check(refused is not None and refused[0] == 400 and refused[1].get("error") == ma.WORDS["cannot_stop"] and len([x for x in calls() if x["kind"] == "cancel"]) == n3, "F3  Stop in the making stage: refused in words (the film is being made now and cannot be stopped), no flag is set, the engine is not asked")
        check(v["state"] == "done" and v["message"].startswith("Your film is ready: amv-") and v["film"], "F3  a build nobody stopped ends with Your film is ready")
        # a Stop that was accepted (during the reading) but the engine finished the film anyway: said honestly, never a plain ready
        guess_keep, ma.LAST_CLIP_GUESS_S = ma.LAST_CLIP_GUESS_S, GUESS_DEFAULT
        try:
            build_for("latestop-music.mp3")
            t_up = time.time()
            while time.time() < t_up + 30 and not ((J("GET", "/api/amv/status")[1] or {}).get("progress") or {}).get("clip"):
                time.sleep(0.02)
            st, v = J("POST", "/api/amv/cancel", {})
            late = settle(secs=40)
        finally:
            ma.LAST_CLIP_GUESS_S = guess_keep
        check(not (tmp / "work" / "amv" / "cancel.flag").exists(), "CC2 5  the stop flag is deleted when a run that was stopped too late ends (the engine never clears its own)")
        check(st == 200 and late is not None and late["state"] == "done" and late["message"].startswith(ma.WORDS["late_film"]) and "Your film is ready" not in late["message"] and late["film"] and Path(late["path"]).is_file(), f"F3  Stop pressed but the film was finished anyway: the page says Stop came too late and shows the film, never Your film is ready ({late and late['message']})")
        # --- Stop
        n_films0 = len(list((tmp / "films").glob("amv-*.mp4")))
        a, b = choose(song="slow-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        pl = settle()["plan"]
        n2 = len(calls())
        J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})
        t_up = time.time()
        while time.time() < t_up + 30 and not ((J("GET", "/api/amv/status")[1] or {}).get("progress") or {}).get("clip"):      # wait until the build is really reading (a fixed sleep was a timing flake on a busy computer)
            time.sleep(0.05)
        st, v = J("POST", "/api/amv/cancel", {})
        check(st == 200 and ((v.get("stopping") is True and v.get("busy") is True) or v.get("state") == "cancelled"), f"Stop is wired: it answers at once that it is stopping ({st} {v.get('error') or v.get('state')})")
        v = settle(secs=30)
        cc = [x for x in calls()[n2:] if x["kind"] == "cancel"]
        check(v is not None and v["state"] == "cancelled" and v["message"] == ma.WORDS["stopped"] and v["film"] is None and len(cc) == 1 and Path(cc[0]["flag"]).resolve().is_relative_to((tmp / "work").resolve()), "Stop reaches the engine as a flag file in the work folder; the build ends as stopped, no film")
        check(not [p for p in (tmp / "films").iterdir() if p.name.startswith("amv-") and p.stat().st_size == 0] and len([p for p in (tmp / "films").glob("amv-*.mp4")]) == n_films0, "a stopped build leaves no film behind (only the films made before are there)")
        check(J("POST", "/api/amv/cancel", {})[1].get("error") == ma.WORDS["nothing_running"], "Stop when nothing runs: one plain sentence")
        # --- CC2 5: a stop ends as an ANSWER with cancelled true (ok false); the page reads the FLAG, never the words, and clears the stop flag
        flagf = Path(cc[0]["flag"]) if cc else None
        check(flagf is not None and not flagf.exists(), "CC2 5  the stop flag is deleted when the run ends (the engine never clears its own)")
        choose(song="afterstop-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        v = settle()
        check(v is not None and v["state"] == "planned" and v["plan"] is not None, "CC2 5  the next run after a Stop is not stopped at once (the flag was cleared)")
        choose(song="cancelplan-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        v = settle()
        check(v is not None and v["state"] == "cancelled" and v["message"] == ma.WORDS["stopped"] and v["plan"] is None and "zzz" not in json.dumps(v), "CC2 5  a plan that ends as an answer with cancelled true is Stopped (state cancelled), whatever words came with it")
        choose(song="failstop-slow-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        pl = settle()["plan"]
        J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})
        time.sleep(0.4)
        J("POST", "/api/amv/cancel", {})
        v = settle(secs=30)
        check(v is not None and v["state"] == "failed" and v["message"] == "There is not enough footage for this music.", "CC2 5  Stop was pressed but the engine answered a refusal that is not cancelled: it is a failure, the flag decides, not the press")
        # --- the engine timeout ends the engine AND what it started (GAMES note b): by PID through the platform helper, like every other engine run
        choose(song="hang-music.mp3")
        rfh = tmp / "work" / "request-hang.json"
        rfh.write_text(json.dumps({"song": str(dm.STATE["amv"]["song"]), "folder": str(dm.STATE["amv"]["folder"]), "progress_file": str(tmp / "work" / "amv" / "p.json"), "cancel_flag": str(tmp / "work" / "amv" / "c.flag")}), encoding="utf-8")
        plat = dm._plat()
        real_kill, kills = plat.kill_tree, []
        plat.kill_tree = lambda p, **k: (kills.append(p.pid), real_kill(p, **k))[1]
        was_t, ma.ENGINE_TIMEOUT_S = ma.ENGINE_TIMEOUT_S, 3
        try:
            got = ma.engine_call("plan", rfh)
        finally:
            ma.ENGINE_TIMEOUT_S = was_t
            plat.kill_tree = real_kill
        cpid = int((tmp / "child.pid").read_text()) if (tmp / "child.pid").is_file() else 0

        def alive(pid):
            if not pid:
                return False
            if os.name == "nt":
                return str(pid) in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
            try:
                os.kill(pid, 0)
                return True
            except OSError:
                return False
        time.sleep(0.5)
        still = alive(cpid)
        if still:
            subprocess.run(["taskkill", "/PID", str(cpid), "/F"], capture_output=True) if os.name == "nt" else os.kill(cpid, 9)       # my own stand-in's child, by PID
        check(got is None and len(kills) == 1 and cpid > 0 and not still, f"the engine timeout ends the engine and what it started, through the platform's kill_tree (kills {len(kills)}, child still alive: {still})")
        # --- the progress file, read the way the engine writes it (CC2 4): not there yet, fresh, stale, a stage we do not know, garbage
        stp = dm.STATE["amv"]
        keep_p = {k: stp[k] for k in ("busy", "state", "progress_file")}
        pf_ = tmp / "work" / "amv" / "prog-unit.json"
        stp.update(busy=True, state="building", progress_file=pf_)
        pf_.unlink(missing_ok=True)
        p0 = ma.progress()
        check(p0 is not None and p0["phase"] == "start" and p0["stage"] == "Getting ready" and p0["clip"] is None, "CC2 4  before the first clip the progress file does not exist: the page is told it is getting ready")
        pf_.write_text(json.dumps({"stage": "footage", "clip": 1, "of": 3, "name": "C:\\clips\\x\\scene2.mkv"}))
        p1 = ma.progress()
        check(p1["phase"] == "reading" and p1["clip"] == 2 and p1["of"] == 3 and p1["name"] == "scene2.mkv" and p1["stage"] == "Reading your videos", "CC2 4  clip 1 (from 0) of 3 is read as clip 2 of 3, with the bare file name")
        pf_.write_text(json.dumps({"stage": "footage", "clip": 9, "of": 3, "name": "a.mkv"}))
        check(ma.progress()["clip"] == 3, "CC2 4  a clip number past the end is held at the last one")
        guess1, ma.LAST_CLIP_GUESS_S = ma.LAST_CLIP_GUESS_S, GUESS_DEFAULT
        old = time.time() - 60
        os.utime(pf_, (old, old))
        p2 = ma.progress()
        check(GUESS_DEFAULT == 1800.0, "F1  the guess is 30 minutes (1800 s) of quiet after the LAST clip was announced")
        check(p2["phase"] == "reading" and p2["stage"] == "Reading your videos" and p2["clip"] == 3 and p2["of"] == 3 and p2["name"] == "a.mkv", "F1  the last clip announced a minute ago and nothing newer: still Reading clip 3 of 3 (a quiet file is not the making stage)")
        old = time.time() - 1801
        os.utime(pf_, (old, old))
        p2u = ma.progress()
        check(p2u["phase"] == "unsure" and p2u["stage"] == "Working on it, still reading or making. This can take a while." and p2u["clip"] == 3 and p2u["of"] == 3, "F1  after the guess (30 minutes of quiet after the LAST clip) the page says it is not sure, never Making your film")
        pf_.write_text(json.dumps({"stage": "footage", "clip": 1, "of": 3, "name": "a.mkv"}))
        os.utime(pf_, (old, old))
        check(ma.progress()["phase"] == "reading", "F1  a long quiet at clip 2 of 3 (not the last) is still reading, whatever its age")
        pf_.write_text(json.dumps({"stage": "footage", "clip": 9, "of": 3, "name": "a.mkv"}))
        os.utime(pf_, (old, old))
        stp["state"] = "planning"
        check(ma.progress()["phase"] == "reading", "CC2 4  a plan has no film to make: an old progress file there still means reading, however old")
        stp["state"] = "building"
        pf_.write_text(json.dumps({"stage": "making", "done": 1, "of": 3}))
        p5 = ma.progress()
        check(p5 == {"phase": "making", "stage": "Making your film", "clip": None, "of": 3, "done": 1, "name": ""}, f"F1  the engine's own making stage ({{stage making, done 1, of 3}}) is the making state, with done 1 of 3 ({p5})")
        pf_.write_text(json.dumps({"stage": "making", "of": 3}))
        check(ma.progress()["phase"] == "making" and ma.progress()["done"] is None, "F1  a making stage with no count is still the making state, with no count")
        stp["state"] = "planning"
        check(ma.progress()["phase"] == "working", "F1  a making stage during a Look is not trusted: Working on it")
        stp["state"] = "building"
        ma.LAST_CLIP_GUESS_S = guess1
        # a Stop the engine could not take: nothing was asked, so a film that is finished anyway is NOT called a late Stop
        pf_.write_text(json.dumps({"stage": "footage", "clip": 0, "of": 3, "name": "a.mkv"}))
        keep_c = {k: stp.get(k) for k in ("cancel_flag", "stop_asked")}
        keep_ec, ma.engine_call = ma.engine_call, (lambda kind, arg: None)
        stp["cancel_flag"], stp["stop_asked"] = tmp / "work" / "amv" / "unit.flag", False
        try:
            ma.cancel({})
            f3 = "no refusal"
        except ma.Problem as e_:
            f3 = str(e_)
        finally:
            ma.engine_call = keep_ec
        check(f3 == ma.WORDS["stop_failed"] and stp["stop_asked"] is False, "F3  a Stop the engine could not take: refused in one sentence, and nothing counts as asked (a finished film is then not a late Stop)")
        stp.update(keep_c)
        pf_.write_text(json.dumps({"stage": "footage", "clip": 9, "of": 3, "name": "a.mkv"}))
        pf_.write_text(json.dumps({"stage": "something-new", "clip": 1, "of": 3, "name": "a.mkv"}))
        check(ma.progress()["phase"] == "working" and ma.progress()["stage"] == "Working on it", "a stage we do not know is just Working on it")
        pf_.write_text("{not json")
        check(ma.progress()["phase"] == "start", "a progress file that cannot be read is treated as not there yet")
        pf_.unlink(missing_ok=True)
        stp.update(keep_p)
        # --- refusals say one plain sentence, whatever the engine did
        ONE = "Your folder has 1 file that looks like a video (its subfolders were looked at too)."      # the stand-in's folder holds a.mp4 only
        W0 = "It stopped before the first video was read. " + ONE + " Nothing was made."
        cases = [("traceback-music.mp3", "The AMV maker answered with something this page cannot read. " + W0), ("chatter-music.mp3", "The AMV maker answered with something this page cannot read. " + W0),
                 ("crash-music.mp3", "The AMV maker ended without an answer (exit code 3). " + W0),
                 ("pathrefuse-music.mp3", "The AMV could not be planned. The AMV maker gave a reason that cannot be shown here. " + W0),
                 ("plainrefuse-music.mp3", "There is not enough footage for this music."), ("net-music.mp3", ma.WORDS["network"]),
                 ("silent-music.mp3", "The AMV maker ended without an answer (exit code 0). " + W0),
                 ("noerr-music.mp3", "The AMV could not be planned. The AMV maker did not say why. " + W0),
                 ("unknownans-music.mp3", "The AMV maker answered something this page does not know. " + W0),
                 ("bigrefuse-music.mp3", BIG_EXPECT), ("hugerefuse-music.mp3", "The AMV could not be planned. The AMV maker gave a reason that cannot be shown here. " + W0),
                 ("stopmid-music.mp3", "The AMV maker ended without an answer (exit code 1). It stopped while reading clip 3 of 12. Nothing was made.")]
        for song, want in cases:
            choose(song=song)
            J("POST", "/api/amv/rights", {"ok": True})
            J("POST", "/api/amv/plan", {})
            v = settle()
            check(v is not None and v["state"] == "failed" and v["message"] == want and v["plan"] is None and not any(x in json.dumps(v) for x in SECRETS) and str(tmp) not in json.dumps(v), f"the engine's answer for {song.split('-')[0]}: one plain sentence, no raw text, no path")
        check(len(BIG_TEXT) > 300 and BIG_EXPECT.startswith("Not enough picture for this song") and "show folder" not in BIG_EXPECT and BIG_EXPECT.endswith("Add videos to your folder, or choose a shorter song."), f"F2  the long Not enough picture refusal ({len(BIG_TEXT)} characters, three kinds short) is shown whole, in the page's words, not the generic line")
        # F5: the folder dialog gives nothing usable: the AMV page's own sentence, the compilation page's sentence unchanged
        pf_keep = ma.pick_folder_dialog

        def _nothing():
            raise FP.NothingChosen(FP.NOTHING_WORDS)
        ma.pick_folder_dialog = _nothing
        try:
            f5 = J("POST", "/api/amv/folder", {})
        finally:
            ma.pick_folder_dialog = pf_keep
        check(f5[0] == 400 and f5[1].get("error") == ma.WORDS["no_folder"] and "folder above" not in f5[1].get("error", "") and "Choose the folder of your videos" in f5[1].get("error", ""), "F5  the folder dialog gave nothing usable: the AMV page says its own sentence (press Choose the folder of your videos), not the one about the folder above")
        check(FP.NOTHING_WORDS == "No folder was chosen. Open the folder you want and press Select Folder again, or pick it from the folder above.", "F5  the compilation page's sentence in ryagram_folder_pick is unchanged")
        # a build that fails the same way
        choose(song="okgood-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        pl = settle()["plan"]
        choose(song="okgood-music.mp3")                              # the same file again: the tick is cleared, a plan must be looked at again
        check(J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})[1].get("error") == ma.WORDS["need_rights"], "choosing again clears the tick: Make it needs the tick again")
        J("POST", "/api/amv/rights", {"ok": True})
        check(J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})[1].get("error") == ma.WORDS["need_plan"], "choosing again also clears the plan: Make it needs a new look first")
        for song, said in (("nofilm-music.mp3", "an engine that says ok but made no film"), ("otherfilm-music.mp3", "an engine that names another film than the one asked for")):
            choose(song=song)
            J("POST", "/api/amv/rights", {"ok": True})
            J("POST", "/api/amv/plan", {})
            pl = settle()["plan"]
            J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})
            v = settle()
            check(v["state"] == "failed" and v["message"] == ma.WORDS["build_failed"] and v["film"] is None and not any(x in json.dumps(v) for x in SECRETS), said + ": one plain sentence, no film left in the films folder")
        for song, want in (("buildmid-music.mp3", "The AMV maker ended without an answer (exit code 1). It stopped while reading clip 2 of 3. Nothing was kept."),):
            choose(song=song)
            J("POST", "/api/amv/rights", {"ok": True})
            J("POST", "/api/amv/plan", {})
            pl = settle()["plan"]
            J("POST", "/api/amv/build", {"plan_id": pl["plan_id"]})
            v = settle()
            check(v["state"] == "failed" and v["message"] == want and v["film"] is None and not any(x in json.dumps(v) for x in SECRETS), f"W3  a build that failed for {song.split('-')[0]} says what it knows: how the engine ended and where it had got to, no path")
        # --- the folder words: only names are looked at, and only when the run gave no clip
        for inside, folder, want in (("notes.txt", "f-txt", "Your folder has 1 file, and it does not look like a video (its subfolders were looked at too)."), (None, "f-empty", "Your folder is empty.")):
            choose(song="silent-music.mp3", folder=folder, inside=inside)
            J("POST", "/api/amv/rights", {"ok": True})
            J("POST", "/api/amv/plan", {})
            v = settle()
            check(v["state"] == "failed" and v["message"] == "The AMV maker ended without an answer (exit code 0). It stopped before the first video was read. " + want + " Nothing was made.", f"W4  the folder holds {'only a text file' if inside else 'nothing'}: the page says so in its own count, not as the cause")
        (tmp / "f-deep").mkdir(exist_ok=True)
        (tmp / "f-deep" / "s1").mkdir(exist_ok=True)
        (tmp / "f-deep" / "s1" / "ep1.mkv").write_bytes(b"x")
        (tmp / "f-deep" / "s1" / "ep2.MKV").write_bytes(b"x")
        choose(song="silent-music.mp3", folder="f-deep", inside=None)
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        v = settle()
        check("Your folder has 2 files that look like videos (its subfolders were looked at too)." in v["message"], "W4  episodes inside a subfolder are counted (the engine reads subfolders too)")
        engine_log = (tmp / "work" / "amv" / "engine-last.log")
        check(engine_log.is_file() and "silent" in engine_log.read_text(encoding="utf-8") and "engine-last" not in json.dumps(v) and str(tmp) not in json.dumps(v), "W5  how the engine ended is kept in a log inside the app's own work folder (for finding the cause), and never shown on the page")
        # --- the tempo box (Ryan's RC2 walk: the song's beat could not be found; the page hid the engine's sentence)
        BEAT_ENGINE = ("The song could not be read for its beat: no steady beat found: only 38% of the strong attacks line up with the best 97.0 BPM grid (confidence 0.38; this tempo needs 0.46). "
                       "If you know the song's tempo, give it with --bpm")
        BEAT_PAGE = "Ryagram could not find a steady beat in this song, so the AMV could not be planned. Nothing was made. If you know the song's tempo, type it below and press Look first again."      # GAMES 12-09 12:37, letter for letter
        BEAT_AGAIN = "Ryagram could not find a steady beat in this song, so the AMV could not be planned. Nothing was made. You can try a different tempo, or choose another song."
        choose(song="beatrefuse-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/plan", {})
        v = settle()
        check(v["state"] == "failed" and v["message"] == BEAT_PAGE and "--" not in v["message"] and "38" not in v["message"] and "confidence" not in v["message"] and v["tempo"] == {"show": True, "bpm": None, "hint": 97.0}, "T1  the beat refusal is shown in GAMES' words instead of the engine's (no percent, no confidence, no command-line words), the tempo box is shown with the engine's 97.0 as a hint only")
        n_before = len(calls())
        for what, body in (("text", {"bpm": "97"}), ("true", {"bpm": True}), ("low", {"bpm": 39.9}), ("high", {"bpm": 250.1}), ("list", {"bpm": [97]}), ("nan", {"bpm": float("nan")}), ("extra key", {"bpm": 97, "x": 1}), ("no key", {})):
            r_ = J("POST", "/api/amv/tempo", body)
            check(r_[0] == 400 and r_[1].get("error") in ("Type a number from 40 to 250.", ma.WORDS["bad_request"]), f"T2  a tempo that is {what} is refused in a sentence")
        check(J("GET", "/api/amv/status")[1]["tempo"]["bpm"] is None and len(calls()) == n_before, "T2  a refused tempo changes nothing and starts nothing")
        r_ = J("POST", "/api/amv/tempo", {"bpm": 97})
        check(r_[0] == 200 and r_[1]["tempo"] == {"show": True, "bpm": 97.0, "hint": 97.0} and r_[1]["rights"] is True and r_[1]["state"] == "idle", "T3  a typed tempo is kept (the tick stays), the old failure is cleared")
        J("POST", "/api/amv/plan", {})
        pl = settle()
        lastplan = [c for c in calls() if c.get("kind") == "plan"][-1]
        check(pl["state"] == "planned" and lastplan["req"].get("bpm") == 97.0 and pl["plan"]["tempo_given"] == 97.0, "T4  the next Look sends the tempo as the request key bpm, and the plan says it used the tempo that was typed")
        sig_keep = dm.STATE["amv"]["bpm"]
        dm.STATE["amv"]["bpm"] = 120.0                                    # the tempo moved after the plan was looked at (by anything)
        r_ = J("POST", "/api/amv/build", {"plan_id": pl["plan"]["plan_id"]})
        check(r_[0] == 400 and r_[1].get("error") == ma.WORDS["plan_changed"], "T5  a Make with another tempo than the plan that was shown is refused as a changed plan")
        dm.STATE["amv"]["bpm"] = sig_keep
        J("POST", "/api/amv/build", {"plan_id": pl["plan"]["plan_id"]})
        settle()
        lastbuild = [c for c in calls() if c.get("kind") == "build"][-1]
        check(lastbuild["req"].get("bpm") == 97.0, "T5  the Make sends the same tempo the Look used")
        r_ = J("POST", "/api/amv/tempo", {"bpm": 100})
        check(r_[1]["plan"] is None and r_[1]["state"] == "idle" and J("POST", "/api/amv/build", {"plan_id": pl["plan"]["plan_id"]})[1].get("error") == ma.WORDS["need_plan"], "T6  a changed tempo drops the plan that was shown: Look first again")
        r_ = J("POST", "/api/amv/tempo", {"bpm": None})
        check(r_[1]["tempo"]["bpm"] is None, "T6  an empty tempo box clears the tempo")
        J("POST", "/api/amv/tempo", {"bpm": 97})
        choose(song="beatrefuse-other-music.mp3")
        check(J("GET", "/api/amv/status")[1]["tempo"] == {"show": False, "bpm": None, "hint": None}, "T7  choosing a new song clears the tempo, its box and its hint")
        choose(song="beatstill-music.mp3")
        J("POST", "/api/amv/rights", {"ok": True})
        J("POST", "/api/amv/tempo", {"bpm": 90})
        J("POST", "/api/amv/plan", {})
        v = settle()
        check(v["state"] == "failed" and v["message"] == BEAT_AGAIN and v["tempo"]["bpm"] == 90.0, "T7  a Look with a tempo typed that still fails to find the beat says so, and offers another tempo or another song")
        # the sentence, and variants, in the unit
        bp = ma.beat_problem(BEAT_ENGINE)
        check(isinstance(bp, ma.BeatProblem) and str(bp) == BEAT_PAGE and bp.hint == 97.0, "T8  the exact sentence the engine gave (WORKER's, 12-09): GAMES' words instead of it, the guessed tempo read as 97.0")
        check(str(ma.beat_problem(BEAT_ENGINE, True)) == BEAT_AGAIN, "T8  a Look with a tempo that still fails: the same refusal, then You can try a different tempo, or choose another song")
        for what, raw, hint in (("no tempo in it", "The song could not be read for its beat: no steady beat found. If you know the song's tempo, give it with --bpm", None),
                                ("a tempo of 300", "The song could not be read for its beat: no steady beat found: best 300.0 BPM grid. If you know the song's tempo, give it with --bpm", None),
                                ("a tempo of 3.5", "The song could not be read for its beat: the best 3.5 BPM grid. If you know the song's tempo, give it with --bpm", None),
                                ("a whole number", "The song could not be read for its beat: no steady beat found: only 30% line up with the best 120 BPM grid. If you know the song's tempo, give it with --bpm", 120.0),
                                ("no advice at the end", "The song could not be read for its beat: no steady beat found: best 88.5 BPM grid", 88.5),
                                ("a path in its reasons", "The song could not be read for its beat: could not open C:\\Users\\x\\a.mp3. If you know the song's tempo, give it with --bpm", None)):
            b = ma.beat_problem(raw)
            check(isinstance(b, ma.BeatProblem) and b.hint == hint and str(b) == BEAT_PAGE, f"T8  a beat refusal with {what}: always GAMES' words, a sane hint or none, never a command-line word, a number of the engine's or a path")
        adv = ma.refusal_problem({"error": "The folder holds too little. Add more videos. If you know it, give it with --bpm"}, "L", "T")
        adv2 = ma.refusal_problem({"error": "Give it with --bpm. Nothing was read."}, "L", "T")
        adv3 = ma.refusal_problem({"error": "--bpm"}, "L", "T")
        check(type(adv) is ma.Problem and str(adv) == "The folder holds too little. Add more videos." and isinstance(adv2, ma.Vague) and isinstance(adv3, ma.Vague), "T8  another engine sentence loses only a TRAILING sentence that names a command-line switch; one in the middle, or nothing left, is still not shown")
        check(ma.beat_problem("The song was not found. Choose it again.") is None and ma.beat_problem(None) is None and ma.beat_problem({"a": 1}) is None, "T8  another refusal is not taken for the beat refusal")
        check([ma.valid_tempo(x) for x in (40, 250, 97.5, 39.99, 250.01, True, "97", None, float("inf"))] == [40.0, 250.0, 97.5, None, None, None, None, None, None], "T9  a tempo is a real number from 40 to 250 (the engine's range), nothing else")
        # --- the paths guard (unit)
        st_ = dm.STATE["amv"]
        good = {"song": str(st_["song"]), "folder": str(st_["folder"]), "plan_dir": str(tmp / "work" / "amv" / "plan"), "progress_file": str(tmp / "work" / "amv" / "p.json"), "cancel_flag": str(tmp / "work" / "amv" / "c.flag")}
        ma.guard_request(dict(good))
        ma.guard_request(dict(good, out=str(tmp / "films" / "a.mp4")), out_ok=True)
        bads = {"song elsewhere": dict(good, song=str(tmp / "other" / "x.mp3")), "folder elsewhere": dict(good, folder=str(tmp / "other")), "work path outside": dict(good, progress_file=str(tmp / "other" / "p.json")),
                "cancel flag outside": dict(good, cancel_flag=str(tmp / "films" / "c.flag")), "dotdot": dict(good, folder=str(tmp / "clips" / ".." / "other")), "plan dir outside": dict(good, plan_dir=str(tmp / "other"))}
        bads.update({"bpm as text": dict(good, bpm="97"), "bpm too high": dict(good, bpm=300), "bpm true": dict(good, bpm=True)})
        ma.guard_request(dict(good, bpm=97.0))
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
const PLAN = { plan_id: 'amvplan-0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef', metrics: { cuts: 42, planned_ms: 61000, song_ms: 64000, shots_used: 40, shots_total: 55, clips_read: 6, clips_left_out: 1 }, shortfall: 'The footage runs out 3 seconds before the music ends.', short: true, effects: ['Speed ramp on 2 shots', 'A real ending'], parts: { loud: 2, calm: 3, labels: ['Chorus'] }, warnings: ['One video was too dark to use.'], beats_per_cut: { min: 1, max: 4 }, buildable: true, summary: 'AMV plan amvplan-0123 for song.mp3: nothing has been encoded. THE ENGINE SUMMARY' };
const host = {
  status: async () => JSON.parse(JSON.stringify(m.st)),
  pickSong: async () => { m.calls.push('song'); Object.assign(m.st, { song: 'my-music.mp3', rights: false, plan: null }); return JSON.parse(JSON.stringify(m.st)); },
  pickFolder: async () => { m.calls.push('folder'); Object.assign(m.st, { folder: 'clips', rights: false, plan: null }); return JSON.parse(JSON.stringify(m.st)); },
  tempo: async bpm => { m.calls.push('tempo:' + bpm); m.st.tempo = { show: true, bpm, hint: 97 }; return JSON.parse(JSON.stringify(m.st)); },
  rights: async ok => { m.calls.push('rights:' + ok); m.st.rights = !!ok; return JSON.parse(JSON.stringify(m.st)); },
  plan: async () => { m.calls.push('plan'); if (m.failNext) { const t = m.failNext; m.failNext = null; throw new Error(t); } if (m.cancelNext) { m.cancelNext = false; Object.assign(m.st, { plan: null, state: 'cancelled', busy: false, stopping: false, message: 'Stopped. Nothing was kept.' }); return JSON.parse(JSON.stringify(m.st)); } if (m.planningNext) { m.planningNext = false; Object.assign(m.st, { plan: null, state: 'planning', busy: true, progress: { phase: 'reading', stage: 'Reading your videos', clip: 1, of: 3, name: 'scene1.mkv' } }); return JSON.parse(JSON.stringify(m.st)); } m.st.plan = PLAN; m.st.state = 'planned'; m.st.busy = false; m.st.progress = null; m.st.message = ''; return JSON.parse(JSON.stringify(m.st)); },
  build: async id => { m.calls.push('build:' + id); Object.assign(m.st, { state: 'building', busy: true, progress: { phase: 'reading', stage: 'Reading your videos', clip: 2, of: 3, name: 'scene2.mkv' } }); return JSON.parse(JSON.stringify(m.st)); },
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
  const tbox = document.getElementById('amv-tempo'), tsec = () => document.getElementById('amv-s-tempo').hidden;
  O.tempo0 = tsec();
  tbox.value = '12'; await tbox.on.change({ target: tbox, isTrusted: true }); await settle();
  O.tempoBad = { calls: m.calls.filter(c => c.startsWith('tempo')).length, msg: textOf(document.getElementById('amv-msg')) };
  tbox.value = '97.5'; await tbox.on.change({ target: tbox, isTrusted: false }); await settle();
  O.tempoScript = m.calls.filter(c => c.startsWith('tempo')).length;
  tbox.value = '97.5'; await tbox.on.change({ target: tbox, isTrusted: true }); await settle();
  O.tempoOk = { calls: m.calls.filter(c => c.startsWith('tempo')), hidden: tsec(), value: tbox.value, hint: textOf(document.getElementById('amv-tempo-hint')), msg: textOf(document.getElementById('amv-msg')), label: textOf(document.getElementById('amv-s-tempo')) };
  tbox.value = ''; await tbox.on.change({ target: tbox, isTrusted: true }); await settle();
  O.tempoClear = m.calls.filter(c => c.startsWith('tempo')).pop(); O.tempoClearValue = tbox.value;
  // a press that is not a person's (a script's click) does nothing
  const callsBefore = m.calls.length; const lk = document.getElementById('amv-look'); await lk.on.click({ target: lk, isTrusted: false }); await settle();
  O.scriptPress = m.calls.length === callsBefore;
  await click('amv-look'); await settle();
  O.planned = { make: dis('amv-make'), lines: textOf(document.getElementById('amv-plan-lines')), warns: textOf(document.getElementById('amv-plan-warns')), hidden: document.getElementById('amv-s-plan').hidden };
  await click('amv-make'); await settle();
  O.building = { stop: dis('amv-stop'), make: dis('amv-make'), look: dis('amv-look'), pick: dis('amv-pick-music'), tick: dis('amv-tick'), card: !!document.getElementById('amv-progress'), line: textOf(document.getElementById('amv-progress-line')),
    bar: document.getElementById('amv-progress') && (function () { let b = null; walk(document.getElementById('amv-progress'), n => { if (n.tag === 'progress') b = n; }); return b ? b.attrs.value + '/' + b.attrs.max : null; })() };
  const heading = () => { let s = null; walk(document.getElementById('amv-progress'), n => { if (n.tag === 'strong' && !s) s = textOf(n); }); return s; };
  const barOf = () => { let b = null; walk(document.getElementById('amv-progress'), n => { if (n.tag === 'progress') b = n; }); return b ? (b.attrs.value === undefined ? 'indeterminate' : b.attrs.value + '/' + b.attrs.max) : null; };
  const settleCard = async () => { await new Promise(r => setTimeout(r, 40)); await settle(); };
  O.buildingHead = heading();                                       // F1/F4: neutral until the engine says it is making the film
  m.st.progress = { phase: 'reading', stage: 'Reading your videos', clip: 3, of: 3, name: 'scene3.mkv' };      // the LAST clip is being read
  await settleCard();
  O.lastClip = { head: heading(), line: textOf(document.getElementById('amv-progress-line')), bar: barOf(), stop: dis('amv-stop'), note: !!document.getElementById('amv-stop-note') };
  m.st.progress = { phase: 'working', stage: 'Working on it', clip: 2, of: 3, name: 'scene2.mkv' };           // a stage the page does not know
  await settleCard();
  O.unknown = { head: heading(), line: textOf(document.getElementById('amv-progress-line')), bar: barOf() };
  m.st.progress = { phase: 'unsure', stage: 'Working on it, still reading or making. This can take a while.', clip: 3, of: 3, name: 'scene3.mkv' };
  await settleCard();
  O.unsure = { head: heading(), line: textOf(document.getElementById('amv-progress-line')), bar: barOf(), stop: dis('amv-stop'), note: (e => e ? textOf(e) : null)(document.getElementById('amv-stop-note')) };
  m.st.progress = { phase: 'making', stage: 'Making your film', clip: null, of: 3, done: 2, name: '' };       // the engine's own making stage
  await settleCard();
  O.making = { head: heading(), line: textOf(document.getElementById('amv-progress-line')), bar: barOf(), stop: dis('amv-stop'), note: (e => e ? textOf(e) : null)(document.getElementById('amv-stop-note')) };
  m.st.progress = { phase: 'making', stage: 'Making your film', clip: null, of: 3, done: null, name: '' };    // making, no count
  await settleCard();
  O.makingNoCount = { line: textOf(document.getElementById('amv-progress-line')), bar: barOf() };
  m.st.progress = { phase: 'reading', stage: 'Reading your videos', clip: 2, of: 3, name: 'scene2.mkv' };
  await settleCard();
  await click('amv-stop'); await settle();
  O.stopping = { text: textOf(document.getElementById('amv-progress')), stop: dis('amv-stop') };
  m.st.stopping = false;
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
  O.failedAttrs = { role: document.getElementById('amv-msg').attrs.role, kind: document.getElementById('amv-msg').attrs['data-kind'] || null };
  m.cancelNext = true;                                             // the engine ended the run as an answer with cancelled true: the maker's state is cancelled
  await click('amv-look'); await settle();
  O.cancelled = { text: textOf(document.getElementById('amv-msg')), role: document.getElementById('amv-msg').attrs.role, kind: document.getElementById('amv-msg').attrs['data-kind'] || null, live: textOf(document.getElementById('amv-live')) };
  m.planningNext = true;                                           // a plan that is still being read: the card is drawn for it too
  await click('amv-look'); await settle();
  const pc = document.getElementById('amv-progress');
  O.planning = { text: pc ? textOf(pc) : null, line: pc ? textOf(document.getElementById('amv-progress-line')) : null, bar: pc ? (function () { let b = null; walk(pc, n => { if (n.tag === 'progress') b = n; }); return b ? b.attrs.value + '/' + b.attrs.max : null; })() : null, stop: dis('amv-stop') };
  Object.assign(m.st, { state: 'planned', busy: false, progress: null, plan: PLAN, message: '' });
  await new Promise(r => setTimeout(r, 40)); await settle();
  O.planAgain = !!document.getElementById('amv-plan-lines');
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
            check(F["planned"]["make"] is False and F["planned"]["hidden"] is False and "Length: 1:01 (the music is 1:04)." in F["planned"]["lines"] and "Cuts: 42." in F["planned"]["lines"] and "runs out 3 seconds" in F["planned"]["lines"] and "Effects on: Speed ramp on 2 shots, A real ending." in F["planned"]["lines"] and "too dark" in F["planned"]["warns"], "the plan view: length, cuts, the shortfall line, the effects, the warning; Make it works")
            check("Shots used: 40 of 55." in F["planned"]["lines"] and "Videos read: 6, left out: 1." in F["planned"]["lines"] and "Cuts last 1 to 4 beats." in F["planned"]["lines"] and "Parts: 2 loud, 3 calm." in F["planned"]["lines"] and "Named parts: Chorus." in F["planned"]["lines"], "CC2 1  the plan summary is built on the page from the metrics: the shots, the videos, the beats a cut lasts, the loud and calm parts and the named ones")
            check("THE ENGINE SUMMARY" not in F["all"] and "nothing has been encoded" not in F["all"] and "AMV plan" not in F["all"] and "amvplan-" not in F["all"], "CC2 1  the engine's own summary (and the plan id in it) is nowhere on the board")
            check(F["building"]["stop"] is False and F["building"]["make"] is True and F["building"]["look"] is True and F["building"]["pick"] is True and F["building"]["tick"] is True and F["building"]["card"] is True and F["building"]["bar"] == "1/3" and F["building"]["line"] == "Reading clip 2 of 3: scene2.mkv", "while it builds: only Stop works, the progress card shows the stage, the clip and a bar")
            check(F["buildingHead"] == "Working on your film", "F1/F4  the card is headed Working on your film while it reads, not Making your film from the first second")
            check(F["lastClip"] == {"head": "Working on your film", "line": "Reading clip 3 of 3: scene3.mkv", "bar": "2/3", "stop": False, "note": False}, f"F1/F4  at the LAST clip the card still says Reading clip 3 of 3, the bar counts the finished clips (2 of 3, never full), Stop works ({F['lastClip']})")
            check(F["unknown"] == {"head": "Working on your film", "line": "Working on it", "bar": "indeterminate"}, "F4  a stage the page does not know says Working on it with an indeterminate bar (no value)")
            check(F["tempo0"] is True and F["tempoBad"]["calls"] == 0 and F["tempoBad"]["msg"] == "Type a number from 40 to 250." and F["tempoScript"] == 0, "T10  the tempo box is hidden until the engine could not read the beat; a tempo outside 40 to 250 is refused on the page before anything is sent, and a script's change does nothing")
            check(F["tempoOk"]["calls"] == ["tempo:97.5"] and F["tempoOk"]["hidden"] is False and F["tempoOk"]["value"] == "97.5" and "Ryagram's best guess was 97. Use it only if it sounds right." in F["tempoOk"]["hint"] and "Not sure? Count the beats you tap along to in 15 seconds and multiply by 4." in F["tempoOk"]["hint"] and F["tempoOk"]["msg"] == "" and "Tempo of the song (beats per minute)" in F["tempoOk"]["label"] and F["tempoClear"] == "tempo:null" and F["tempoClearValue"] == "", f"T10  a good tempo is sent as a number, the engine's guess is shown as a guess (not filled in), an empty box clears it ({F['tempoOk']})")
            check(F["unsure"]["head"] == "Working on your film" and F["unsure"]["line"] == "Working on it, still reading or making. This can take a while." and F["unsure"]["bar"] == "indeterminate" and F["unsure"]["stop"] is False and F["unsure"]["note"] == "Stop may come too late if the film is already being made.", f"F1/F3  the long quiet after the last clip: Working on it, still reading or making, an indeterminate bar, Stop STAYS ON and the line says it may come too late ({F['unsure']})")
            check(F["making"] == {"head": "Making your film", "line": "Making your film: 2 of 3 done", "bar": "2/3", "stop": True, "note": "The film is being made now and cannot be stopped. Wait for it to finish."}, f"F1/F3  only the engine's making stage heads the card Making your film, shows done 2 of 3 with the bar from done, and says Stop cannot work ({F['making']})")
            check(F["makingNoCount"] == {"line": "Making your film", "bar": "indeterminate"}, f"F1  a making stage with no count: no invented progress, an indeterminate bar ({F['makingNoCount']})")
            check(F["planning"]["text"] is not None and "Looking at your videos" in F["planning"]["text"] and F["planning"]["line"] == "Reading clip 1 of 3: scene1.mkv" and F["planning"]["bar"] == "0/3" and F["planning"]["stop"] is False and F["planAgain"] is True, "CC2 4  a plan that is being read draws the card too (Looking at your videos, the clip, Stop works), and the plan comes back after it")
            check("build:amvplan-0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef" in F["calls"] and F["calls"].count("plan") == 4, "Make it sends the plan id the page was shown")
            check("cancel" in F["calls"] and "Stopping..." in F["stopping"]["text"] and F["stopping"]["stop"] is True, "Stop is wired: it asks the maker to cancel and the card says it is stopping")
            check(F["done"]["path"] == "Your film is at: FILMS/amv-1.mp4" and "Your film is ready" in F["done"]["msg"] and F["done"]["src"] == "blob:film1" and F["done"]["cardGone"] is True, "when it is done: the printed path, the film inline, the progress card gone")
            check("open" in F["calls"] and F["opened"] == "Opened the folder.", "Open the folder asks the maker and says it did")
            check(F["failed"] == "The film could not be made. Nothing was kept." and F["failedAttrs"] == {"role": "alert", "kind": None}, "a failure shows only the sentence the maker gave, as an alert")
            check(F["cancelled"] == {"text": "Stopped. Nothing was kept.", "role": "status", "kind": "stopped", "live": "Stopped. Nothing was kept."}, "CC2 5  the state cancelled is drawn as Stopped (a quiet status, not an alert, not a failure)")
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
    group = [h2 for h2, _ in rules(inner)] if head.startswith(chr(64) + "media") else ([] if head.startswith(chr(64) + "keyframes amv-") else [head])      # a keyframes block (its own amv- name) holds no selector
    for sel_list in group:
        for sel in sel_list.split(","):
            if not sel.strip().startswith(".amv-mount"):
                bad.append(sel.strip())
check(not bad and len(rules(css)) > 15, f"every selector of amv.css starts with .amv-mount, so it cannot restyle the page it sits in ({bad[:3]})")
check(re.search(r"progress:not\(\[value\]\)\{background:repeating-linear-gradient", css) is not None and "animation:amv-wait" in css and "@keyframes amv-wait" in css and "prefers-reduced-motion" in css, "W10  a bar with no value is drawn as moving stripes on an empty track (still stripes for reduced motion), never a fill")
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

# ---------------------------------------------------------------------------------------------------- I  the REAL engine's answers (recorded 12-08 on invented media)
print("I  the real answers of the engine entry, recorded (tests/fixtures/amv_real)")
REAL = TOOLS.parent / "tests" / "fixtures" / "amv_real"
real_plan = json.loads((REAL / "plan-ok.json").read_text(encoding="utf-8"))
real_build = json.loads((REAL / "build-ok.json").read_text(encoding="utf-8"))
real_stop = json.loads((REAL / "plan-cancelled.json").read_text(encoding="utf-8"))
real_prog = json.loads((REAL / "progress.json").read_text(encoding="utf-8"))
real_refusals = json.loads((REAL / "refusals.json").read_text(encoding="utf-8"))
try:
    rv = ma.plan_view(real_plan)
except ma.Problem as e_:
    rv = {"refused": str(e_)}
check(rv == {"plan_id": "c0df552a114d4021", "metrics": {"cuts": 30, "planned_ms": 59749, "song_ms": 60000, "shots_used": 30, "shots_total": 39, "clips_read": 12, "clips_left_out": 0}, "shortfall": None, "short": False,
              "effects": ["A real ending"], "parts": {"loud": 0, "calm": 0, "labels": ["intro"]}, "warnings": [], "beats_per_cut": {"min": 4, "max": 4}, "buildable": True},
      "REAL  the engine's own plan answer (a 16-character plan id, a part with kind null, a null shortfall, effects all zero but the ending) becomes the plan the page shows")
check("summary" not in json.dumps(rv) and "nothing has been encoded" not in json.dumps(rv), "REAL  none of the engine's summary text is passed on")
if NODE:
    pn = subprocess.run([NODE, "-e", "global.window={};require(process.argv[1]);const M=window.ryagramAmvModel;console.log(JSON.stringify(M.planLines(JSON.parse(process.argv[2]))))", str(TOOLS / "maker-amv" / "amv-model.js"), json.dumps(rv)], capture_output=True, text=True, encoding="utf-8")
    check(pn.returncode == 0 and json.loads(pn.stdout.strip().splitlines()[-1]) == ["Length: 1:00 (the music is 1:00).", "Cuts: 30.", "Shots used: 30 of 39.", "Videos read: 12.", "Cuts last 4 beats.", "Named parts: intro."],
          "REAL  the board's plan lines for that plan (a part with no loud or calm count draws no 'Parts: 0 loud, 0 calm' line)")
check(real_build["ok"] is True and real_build["film"].endswith(".mp4") and "/" not in real_build["film"] and "\\" not in real_build["film"] and real_build["network_attempts"] == 0 and real_build["plan_id"] == real_plan["plan_id"] and real_build["cuts"] == 30,
      "REAL  the build answer holds the film's bare file name, the plan id that was shown, and no network use (the page joins the name to the films folder)")
check(real_stop["ok"] is False and real_stop["cancelled"] is True and ma.clean_text(real_stop["error"]) is not None, "REAL  a stopped plan is an answer with ok false and cancelled true (the page reads the flag, not the words)")
try:
    ma.plan_view(real_stop)
    stop_view = None
except ma.Problem as e:
    stop_view = str(e)
check(stop_view is not None and ma.clean_text(stop_view) == stop_view and "Traceback" not in stop_view, "REAL  a stopped answer is never taken for a plan")
said = {}
for k, ans in real_refusals.items():
    try:
        ma.plan_view(ans)
        said[k] = None
    except ma.Problem as e:
        said[k] = str(e)
check(all(s and ma.clean_text(s) == s for s in said.values()), f"REAL  every real refusal reaches the person as one plain sentence ({len(said)} answers)")
check(said["engine_missing_song"] == "The song was not found. Choose it again." and said["engine_missing_folder"] == "Your folder was not found. Choose it again.", "REAL  the engine's own plain sentences for a missing song and a missing folder are shown, the show folder in the page's words (your folder)")
check(ma.clean_text("There are no videos in the show folder: it has no files.") == "There are no videos in your folder: it has no files." and ma.clean_text("Add videos to the show folder, or choose a shorter song.") == "Add videos to your folder, or choose a shorter song." and ma.clean_text("Your show folder is empty.") == "Your folder is empty." and "show folder" not in " ".join(said.values()), "F2  the words show folder are said as your folder (folder), in every engine sentence the page shows")
check(ma.clean_text(BIG_TEXT) is None and ma.clean_text(BIG_TEXT, ma.REFUSAL_LIMIT) == BIG_EXPECT and ma.refusal({"error": BIG_TEXT}, "x") == BIG_EXPECT and ma.refusal({"error": BIG_TEXT + " " + BIG_TEXT}, "fallback") == "fallback" and ma.refusal({"error": "C:\\a\\b show folder " + BIG_TEXT[:100]}, "fallback") == "fallback", "F2  a refusal keeps its reason up to 600 characters (the other sentences keep 300); longer, or with a path in it, is the fixed sentence")
check(said["engine_no_tick"] == "The AMV could not be planned. The AMV maker gave a reason that cannot be shown here. Nothing was made." and "--my-song" in real_refusals["engine_no_tick"]["error"], "REAL  a real sentence that names a program switch is replaced by the page's own sentence (a reason it cannot show, and what it knows)")
check(ma.refusal(real_refusals["engine_build_bad_plan"], ma.WORDS["build_failed"]).startswith("The plan changed since you looked at it"), "REAL  a build refused for a plan that changed says so in the engine's plain words")
# the real progress file, read by the page's own progress()
ma.attach(dm)
ma.LAST_CLIP_GUESS_S = GUESS_DEFAULT                              # the real guess, whatever an earlier part set
stp = dm.STATE["amv"]
keep_r = {k: stp[k] for k in ("busy", "state", "progress_file")}
rtmp = Path(tempfile.mkdtemp(prefix="amv-real-"))
rpf = rtmp / "progress.json"
rpf.write_text(json.dumps(real_prog), encoding="utf-8")
stp.update(busy=True, state="planning", progress_file=rpf)
pr = ma.progress()
check(pr == {"phase": "reading", "stage": "Reading your videos", "clip": 1, "of": 12, "name": "scene01.mp4"}, "REAL  the engine's own progress file (clip 0 of 12, stage footage) is read as clip 1 of 12")
stp["state"] = "building"
old_t = time.time() - 60
os.utime(rpf, (old_t, old_t))
pr = ma.progress()
check(pr["phase"] == "reading" and pr["stage"] == "Reading your videos" and pr["clip"] == 1, "REAL  a build whose file is old while clip 1 of 12 is still being read is NOT said to be making the film (a long clip leaves the file unchanged)")
rpf.write_text(json.dumps(dict(real_prog, clip=11, name="scene12.mp4")), encoding="utf-8")
os.utime(rpf, (old_t, old_t))
pr = ma.progress()
check(pr["phase"] == "reading" and pr["clip"] == 12 and pr["of"] == 12 and pr["stage"] == "Reading your videos", "REAL  the last clip (12 of 12) announced a minute ago and nothing since is still Reading clip 12 of 12, never Making your film")
old_t = time.time() - 1801
os.utime(rpf, (old_t, old_t))
pr = ma.progress()
check(pr["phase"] == "unsure" and pr["clip"] == 12 and pr["of"] == 12, "REAL  after half an hour of quiet at the last clip the page says it is not sure (Working on it, still reading or making)")
stp.update(keep_r)
shutil.rmtree(rtmp, ignore_errors=True)

# ---------------------------------------------------------------------------------------------------- no dialog
# ---------------------------------------------------------------------------------------------------- the tempo rules of the model (node)
print("the tempo box rules (the model under node)")
if not NODE:
    check(False, "node is not on the path: the tempo rules DID NOT RUN")
else:
    tp = subprocess.run([NODE, "-e", "global.window={};require(process.argv[1]);const M=window.ryagramAmvModel;console.log(JSON.stringify([['',' 97 ','97.5','40','250','39.99','250.5','abc','1e2','97,5','-90','0x60','97.555','9999'].map(x=>M.parseTempo(x)),M.parseTempo(null),M.parseTempo(undefined),M.planLines({metrics:{cuts:3},tempo_given:97}),M.planLines({metrics:{cuts:3}}),[97,97.04,39,300,null,'97',NaN].map(x=>M.tempoGuess(x)),[M.can({song:'a',busy:false}).tempo,M.can({song:'a',busy:true}).tempo,M.can({song:null,busy:false}).tempo]]))", str(TOOLS / "maker-amv" / "amv-model.js")], capture_output=True, text=True, encoding="utf-8")
    try:
        TP = json.loads(tp.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        TP = None
    check(TP is not None, "the tempo rules ran under node")
    if TP is not None:
        okv = [r["ok"] for r in TP[0]]
        vals = [r["value"] for r in TP[0]]
        check(okv == [True, True, True, True, True, False, False, False, False, False, False, False, False, False] and vals[:5] == [None, 97, 97.5, 40, 250] and TP[1] == {"ok": True, "value": None} and TP[2] == {"ok": True, "value": None}, f"T11  the tempo box takes an empty box or a plain number from 40 to 250 (two decimals at most), nothing else ({okv})")
        check("Tempo: 97 beats a minute (the one you typed)." in TP[3] and not any(x.startswith("Tempo") for x in TP[4]), "T11  the plan says the tempo that was typed, and only then")
        check(TP[5][0] == "Ryagram's best guess was 97. Use it only if it sounds right." and TP[5][1] == "Ryagram's best guess was 97. Use it only if it sounds right." and TP[5][2:] == ["", "", "", "", ""] and TP[6] == [True, False, False], f"T11  the engine's guess is said as a guess, only when it is a sane number; the box is for an idle page with a song ({TP[5][2:]})")

print("the end: no dialog was reached")
check(not TK_HITS0 and not DIALOG_REFUSED0, f"no picker was reached in this whole run (tk hits {len(TK_HITS0)}, refused dialog commands {len(DIALOG_REFUSED0)})")
print()
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
sys.exit(1 if FAILS else 0)
