"""Two small follow-ups on the song page (FACES 12-07): the film is served in chunks (never read whole into server memory), and both Plan buttons are off while a film is made.
THE REAL DIALOG IS NEVER SHOWN HERE (tkinter is stubbed before any import, subprocess.run refuses a dialog command but lets ffmpeg and node through). Invented bytes only.

  A  copy_chunks: one chunk at a time, byte for byte
  B  the real server: a film of more than five chunks arrives identical, no read_bytes, every old rule kept
  C  the real page script under node: both Plan buttons off while a film is made, on again after success or failure

    py -I -B tests/test_app_song_polish.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
from __future__ import annotations

import os
import re
import sys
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
import tempfile  # noqa: E402
import threading  # noqa: E402
import builtins  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
NODE = shutil.which("node")
ENGINE = Path(os.environ.get("MERGED_PAGE_ENGINE", "D:/Ryagram-scratch/CONNECT/Ryagram-songreq-1206"))     # read only: the server imports its recipe and local-build modules
FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


import desktop_maker as dm  # noqa: E402
import maker_song as ms  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="song-polish-"))
for d in ("rec", "work", "films", "other"):
    (tmp / d).mkdir()
films = tmp / "films"
CH = ms.FILM_CHUNK

# ---------------------------------------------------------------------------------------------------- A  the film is copied in chunks
print("A  the film is copied in chunks")
check(CH == 1 << 20, "the film is copied one megabyte at a time")
data = b"\x00\x00\x00\x18ftypmp42" + bytes((i * 7 + 3) % 251 for i in range(5 * (1 << 20) + 12345))
film = films / "song-polish.mp4"
film.write_bytes(data)


class Rec:
    def __init__(self, raw):
        self.raw, self.sizes = raw, []

    def read(self, n=-1):
        self.sizes.append(n)
        r, self.raw = self.raw[:n], self.raw[n:]
        return r


rec = Rec(data)
out = []
ms.copy_chunks(rec, out.append, len(data))
check(b"".join(out) == data and len(out) == 6 and all(len(x) <= CH for x in out), "copy_chunks hands over the bytes whole and in pieces of at most one chunk")
check(rec.sizes and all(0 < n <= CH for n in rec.sizes), "copy_chunks never asks the file for more than one chunk at a time")
rec2 = Rec(data[:1000])
out2 = []
ms.copy_chunks(rec2, out2.append, 5000)
check(b"".join(out2) == data[:1000], "a file that ends early ends the copy, with no endless loop")

# ---------------------------------------------------------------------------------------------------- B  the real server
print("B  the real server")
if not (ENGINE / "ryagram" / "local" / "engine.py").is_file():
    check(False, f"the read-only engine folder {ENGINE} is not here: part B DID NOT RUN")
else:
    TOK = "tok-A_b.9"
    srv = dm.make_server(ENGINE, tmp / "rec", tmp / "work", films, port=0, token=TOK)
    dm.STATE["song_on"] = True
    ms.attach(dm)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = dm.STATE["port"]

    def get(path, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        c.putrequest("GET", path, skip_host=True)
        c.putheader("Host", f"127.0.0.1:{port}")
        for k, v in (headers or {}).items():
            c.putheader(k, v)
        c.endheaders()
        r = c.getresponse()
        res = (r.status, {k.lower(): v for k, v in r.getheaders()}, r.read())
        c.close()
        return res

    H = {"X-Maker-Token": TOK}
    S = ms.S()
    dm.STATE["out"] = films
    pth = Path
    RB = []
    real_rb = pth.read_bytes

    def spy_rb(self, *a, **k):
        RB.append(str(self))
        return real_rb(self, *a, **k)

    real_cc = ms.copy_chunks
    WR = []

    def spy_cc(fh, write, size, chunk=CH):
        return real_cc(fh, lambda b: (WR.append(len(b)), write(b))[1], size, chunk)

    real_open = builtins.open
    BIG = []

    def spy_open(f, mode="r", *a, **k):
        fh = real_open(f, mode, *a, **k)
        if "b" in mode and str(f).endswith("song-polish.mp4"):
            BIG.append(1)
        return fh

    try:
        S.update(film=film)
        pth.read_bytes = spy_rb
        ms.copy_chunks = spy_cc
        builtins.open = spy_open
        try:
            st, h, body = get("/api/song/film", H)
        finally:
            pth.read_bytes = real_rb
            ms.copy_chunks = real_cc
            builtins.open = real_open
        check(st == 200 and body == data, "a film of more than five chunks arrives byte for byte the same")
        check(h.get("content-length") == str(len(data)) and h.get("content-type") == "video/mp4", "it carries its Content-Length and the video type")
        check(not [p for p in RB if p.endswith("song-polish.mp4")], "the server never calls read_bytes on the film")
        check(len(WR) == 6 and max(WR) <= CH and sum(WR) == len(data), f"the server wrote it in {len(WR)} pieces, none bigger than one chunk")
        check(BIG, "the film was opened once, as a file, for the copy")
        check("no-store" in h.get("cache-control", "") and h.get("x-content-type-options") == "nosniff" and h.get("content-security-policy") == ms.SONG_CSP, "the same headers as before: no cache, no sniffing, the song policy")
        # every old rule
        st, h, body = get("/api/song/film")
        check(st in (401, 403) and body != data, "no header token: refused")
        st, h, body = get("/api/song/film?t=" + TOK)
        check(st in (401, 403) and body != data, "a token in the address is not accepted for the film")
        st, h, body = get("/api/song/film?path=" + str(film), H)
        check(st == 200 and body == data, "a path in the request is ignored: only the film the page made")
        S.update(film=film)
        sm = films / "other.mp4"
        sm.write_bytes(data[:2000])
        st, h, body = get("/api/song/film?f=other.mp4", H)
        check(body == data, "no request words choose another file")
        odd = films / "song-x.mov"
        odd.write_bytes(data[:2000])
        S.update(film=odd)
        st, h, body = get("/api/song/film", H)
        check(st == 404 and json.loads(body)["error"] == ms.FILM_GONE_WORDS == "That film is not there any more.", "a file that is not an mp4 is not served, with the same words")
        outside = tmp / "other" / "song-out.mp4"
        outside.write_bytes(data[:2000])
        S.update(film=outside)
        st, h, body = get("/api/song/film", H)
        check(st == 404 and json.loads(body)["error"] == ms.FILM_GONE_WORDS, "a film outside the films folder is not served")
        S.update(film=films / "song-gone.mp4")
        st, h, body = get("/api/song/film", H)
        check(st == 404 and json.loads(body)["error"] == ms.FILM_GONE_WORDS, "a film that is gone answers with the same words")
        S.update(film=film)
        cap = ms.FILM_PLAY_MAX
        ms.FILM_PLAY_MAX = len(data) - 1
        try:
            st, h, body = get("/api/song/film", H)
        finally:
            ms.FILM_PLAY_MAX = cap
        check(st == 404 and json.loads(body)["error"] == ms.FILM_GONE_WORDS and cap == 700_000_000, "a film over the 700 MB cap is not served (404, same words)")
        # the module without the server's file door still answers, in chunks, with no read_bytes
        got = {}
        RB.clear()
        pth.read_bytes = spy_rb
        try:
            ms.get("/api/song/film", "", lambda c, b, t, csp=None: got.update(code=c, body=b), lambda c, o: got.update(code=c, j=o), lambda query_ok=False: True, lambda: True)
        finally:
            pth.read_bytes = real_rb
        check(got.get("code") == 200 and got.get("body") == data and not [p for p in RB if p.endswith("song-polish.mp4")], "without the file door the module still answers whole bytes, still without read_bytes")
    finally:
        srv.shutdown()
        srv.server_close()

# ---------------------------------------------------------------------------------------------------- C  both Plan buttons while a film is made (the real page script, under node)
print("C  both Plan buttons while a film is made")
if not NODE:
    check(False, "node is not here: part C DID NOT RUN")
else:
    fsrc = (ROOT / "tests" / "test_app_song_flow.py").read_text(encoding="utf-8")
    DRIVER = fsrc[fsrc.index('DRIVER = r"""') + len('DRIVER = r"""'):]
    DRIVER = DRIVER[:DRIVER.index('"""')]
    marker = "O.making = snap(); O.callsDuring"
    extra = "O.making = snap(); const nb0 = calls.filter(c => c.path === '/api/song/build').length; await click($('build')); await click($('plan-again')); O.buildsDuring = calls.filter(c => c.path === '/api/song/build').length - nb0; O.msgDuring = textOf($('msg')); O.callsDuring"
    assert marker in DRIVER
    DRIVER = DRIVER.replace(marker, extra, 1)
    PLAN = {"schema": ms.SCHEMA, "track": {"file_name": "my-song.wav", "seconds": 10}, "guide": None, "cast": [{"id": "v-a", "name": None}],
            "lines": [{"text": "la la", "words": [{"w": "la", "beat_s": 1.0, "end_s": 1.5, "status": "whole", "speaker_id": "v-a", "file_name": "clip.mp4", "src_s": 1.0, "src_e": 1.4, "stretch": 1.0, "offset_ms": 3, "alternatives": []},
                                                    {"w": "la", "beat_s": 2.0, "end_s": 2.5, "status": "whole", "speaker_id": "v-a", "file_name": "clip.mp4", "src_s": 1.2, "src_e": 1.6, "stretch": 1.0, "offset_ms": -4, "alternatives": []}]}]}
    json.dump({"message": "Your film is ready: song-x.mp4, in films.", "film": "song-x.mp4", "path": "films/song-x.mp4"}, (tmp / "render.json").open("w", encoding="utf-8"))
    json.dump(PLAN, (tmp / "plan.json").open("w", encoding="utf-8"))
    (tmp / "driver.js").write_text(DRIVER, encoding="utf-8")
    p = subprocess.run([NODE, str(tmp / "driver.js"), str(TOOLS / "maker-song" / "song.js"), str(TOOLS / "maker-song" / "song-model.js"), str(tmp / "render.json"), str(tmp / "plan.json")],
                       capture_output=True, text=True, encoding="utf-8", timeout=120)
    O = {}
    try:
        O = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        print("  driver said:", (p.stdout + p.stderr)[-600:])
    check(bool(O) and O.get("ready"), "the page driver ran")
    if O:
        mk = O.get("making", {})
        check(mk.get("buildDis") is True and mk.get("again") is True, "while a film is made the top Plan my song and the Plan again buttons are both off")
        check(mk.get("render") is True and mk.get("bottom") is True, "and both Make buttons are off, as before")
        check(O.get("buildsDuring") == 0, "pressing either Plan button during the render starts no plan (no build call)")
        check("render is already running" in (O.get("msgDuring") or ""), "and it says the render is running, in the sentence the page already had")
        pl = O.get("planning", {})
        check(pl.get("buildDis") is True and pl.get("again") in (True, None), "while it plans the button is still off")
        dn = O.get("done", {})
        check(dn.get("buildDis") is False and dn.get("again") is False and dn.get("render") is False and dn.get("bottom") is False, "after the film is made every button is back on")
        fl = O.get("failed", {})
        check(fl.get("buildDis") is False and fl.get("again") is False and fl.get("bottom") is False, "after a render that fails every button is back on")
        check(O.get("planned", {}).get("buildDis") is False, "after a plan the top button is on")

# ---------------------------------------------------------------------------------------------------- no dialog
print("the end: no dialog was reached")
check(not TK_HITS0 and not DIALOG_REFUSED0, f"no picker was reached in this whole run (tk hits {len(TK_HITS0)}, refused dialog commands {len(DIALOG_REFUSED0)})")
print()
print("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED")
shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if FAILS else 0)
