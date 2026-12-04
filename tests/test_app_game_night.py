"""Game night in the desktop app (GAMES 11-29, tools/ryagram_gamenight.py and its four doors in tools/desktop_maker.py): the module with a fake child (what it starts,
what the page may see, the room's own End the night, the stop by PID only), the app's doors over real HTTP on 127.0.0.1 (the token, the bad bodies), and, when the
engine named by RYAGRAM_GAMES_ENGINE (or RYAGRAM_ENGINE) has the one-video night, a REAL night: a MADE-UP video with invented subtitle lines, the real room server
started by the module, a phone joining over 127.0.0.1, End the night, the room closing itself and deleting its folder, the video untouched.

    py -I -B tests/test_app_game_night.py          (exit 0 = every check passed; 2 = the real-engine part was NOT RUN; 1 = a check failed)
"""
from __future__ import annotations

import hashlib
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ryagram_gamenight as G  # noqa: E402

FAILS, NOT_RUN = [], []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()), flush=True)
    if not ok:
        FAILS.append(name)


KEY = "Kk-fake_host_key_123456"
LINES = ["VIDEO NIGHT: Made Up S01E02.mkv. Lines from subtitle track 0 inside the video.",
         "Guess the next line: 5 rounds from this video. The other games need your whole library, so they are off tonight.",
         "Phones on this Wi-Fi: open http://192.168.1.23:51234/phone and type the code (or scan the QR code on the TV).",
         f"TV:    http://127.0.0.1:50999/tv?key={KEY}   (5 rounds; their clips are being made now)",
         "Phone: http://127.0.0.1:50999/phone   code QWERT   (tabs on this computer only)"]


class FakeProc:
    def __init__(self, lines, *, exits=True, pid=4242):
        self.stdout = io.StringIO("".join(x + "\n" for x in lines))
        self.pid = pid
        self._exits = exits
        self.ended = threading.Event()
        self.killed = False

    def poll(self):
        return 0 if (self._exits and self.ended.is_set()) or self.killed else None

    def wait(self, timeout=None):
        t = time.time()
        while self.poll() is None:
            if timeout is not None and time.time() - t > timeout:
                raise subprocess.TimeoutExpired("fake", timeout)
            time.sleep(0.02)
        return 0


class Bench:
    def __init__(self, engine, *, exits=True, lines=LINES):
        self.calls, self.posts, self.kills, self.opened = [], [], [], []
        self.proc = None
        self.lines, self.exits = lines, exits
        self.night = G.GameNight(engine, python="PY", popen=self.popen, opener=self.opener, kill=self.kill, browser=self.opened.append,
                                 sleep=lambda s: time.sleep(0.01), end_wait_s=0.5)

    def popen(self, argv, **kw):
        self.calls.append((argv, kw))
        self.proc = FakeProc(self.lines, exits=self.exits)
        return self.proc

    def opener(self, req, timeout=None):
        self.posts.append((req.full_url, req.data, dict(req.header_items())))
        self.proc.ended.set()                # the room's End the night: the fake room closes itself
        return io.BytesIO(b'{"ok": true}')

    def kill(self, pid):
        self.kills.append(pid)
        self.proc.killed = True


def wait_for(fn, s=5.0):
    t = time.time()
    while time.time() - t < s:
        if fn():
            return True
        time.sleep(0.02)
    return False


# ================= the library guard (GAMES 12-04) =================
# The real nights pass --from-library, and each room inherits this process's environment. The engine finds a library through ryagram.library.data_dir():
# RYAGRAM_LIBRARY_DIR first, then the location.json pointer, then the platform default (LOCALAPPDATA, or XDG) -- on Ryan's PC that is his REAL library.
# So before any real night this process points RYAGRAM_LIBRARY_DIR at a fresh EMPTY folder in the test's own temp, asks the engine's own data_dir() (in a
# child with a room's environment) where it would look, and starts no real night unless the answer is that folder. The library the engine would use
# without the guard is only ever looked at with os.stat (size and modified time) and a folder listing: never opened.
SPAWNED, GUARD = [], {}
LIB_FILES = ("library.db", "library.db-wal", "library.db-shm")


def spawn(argv, **kw):
    """subprocess.Popen for the real nights, noting the environment each room was given."""
    SPAWNED.append(dict(kw.get("env") or {}))
    return subprocess.Popen(argv, **kw)


def room_env():
    return {**os.environ, "RYAGRAM_GAME_ROOM": "1", "RYAGRAM_GAME_ROOM_WIFI": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}


def engine_library(engine, env):
    """Where the engine's own ryagram.library would look with this environment. Run the way a room is run (this Python, in the engine folder, not -I);
    it reads at most the small pointer file, never a library. None when it could not say."""
    code = ("import json; from pathlib import Path; from ryagram.library import data_dir, db_path, location_file; "
            "print(json.dumps({'data_dir': str(data_dir()), 'db': str(db_path()), 'pointer': str(location_file()), 'home': str(Path.home())}))")
    try:
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=str(engine), env=env, capture_output=True, text=True, timeout=60)
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def lib_stat(folder):
    """(name, size, mtime_ns) of each index file there, by os.stat only (the file is never opened); None, None for a file that is not there."""
    out = []
    for n in LIB_FILES:
        try:
            st = os.stat(Path(folder) / n)
            out.append((n, st.st_size, st.st_mtime_ns))
        except OSError:
            out.append((n, None, None))
    return out


def names(folder):
    try:
        return sorted(os.listdir(folder))
    except OSError:
        return None


def inside(p, root) -> bool:
    try:
        Path(p).resolve().relative_to(Path(root).resolve())
        return True
    except (ValueError, OSError):
        return False


def library_guard(engine) -> bool:
    """Set the guard and prove it with the engine's own lookup. False, and no real night starts, when the engine would look anywhere else."""
    before = engine_library(engine, room_env())              # without the guard: where a night would look (stat and listing only from here on)
    GUARD["real"] = Path(before["data_dir"]) if before else None
    GUARD["real_before"] = lib_stat(GUARD["real"]) if before else None
    GUARD["nights_before"] = names(GUARD["real"] / "game-nights") if before else None
    print(f"INFO  without the guard a night would look in: {GUARD['real']} (watched by os.stat and a folder listing only, never opened)", flush=True)
    libdir = tmp / "empty-library"
    libdir.mkdir()
    GUARD["libdir"] = libdir
    os.environ["RYAGRAM_LIBRARY_DIR"] = str(libdir)          # THE GUARD (GAMES 12-04): --from-library can only see this empty test library
    seen = engine_library(engine, room_env())
    ok = bool(seen) and Path(seen["data_dir"]) == libdir and Path(seen["db"]) == libdir / "library.db" and inside(seen["db"], tmp) and not any(libdir.iterdir())
    check("G3.0a MUST-FAIL (GAMES 12-04): with a room's environment the engine's own library lookup lands on the test's EMPTY folder in its own temp",
          ok, (seen, str(libdir)))
    if not ok:
        print("NOT STARTED  the real nights: the engine would look for a library outside this test's empty folder", flush=True)
    return ok


def library_after():
    libdir, envs = GUARD.get("libdir"), [e.get("RYAGRAM_LIBRARY_DIR") for e in SPAWNED]
    if libdir is None:                                         # the guard never ran: nothing here can be proven
        check("G3.0b the library guard ran before the real nights", False, "library_guard was not called")
        return
    check("G3.0b every real room this test started was given RYAGRAM_LIBRARY_DIR = the test's empty folder, inside its own temp",
          bool(envs) and all(x and Path(x) == libdir and inside(x, tmp) for x in envs), envs)
    real = GUARD["real"]
    after = lib_stat(real) if real else None
    check("G3.0c MUST-FAIL (GAMES 12-04): after the real nights only the test's own library folder was in play: it is still empty, and the library the engine "
          "would use without the guard kept its size and modified time (library.db, -wal, -shm: os.stat only) and its game-nights folder is unchanged",
          bool(real) and real != libdir and not inside(real, tmp) and after == GUARD["real_before"] and names(real / "game-nights") == GUARD["nights_before"]
          and names(libdir) == [], (str(real), GUARD["real_before"], after, names(libdir)))


# ================= G1: the module, with a fake child =================
tmp = Path(tempfile.mkdtemp(prefix="ryagram-app-gamenight-"))
try:
    old = tmp / "old-engine"
    old.mkdir()
    b0 = Bench(old)
    check("G1.1 an engine without the one-video night says so in words, and nothing starts", (b0.night.view()["ready"], b0.night.view()["why_not"] == G.NOT_READY) == (False, True))
    try:
        b0.night.start(str(tmp / "x.mkv"))
        check("G1.2 start on that engine is refused", False)
    except G.Refused as e:
        check("G1.2 start on that engine is refused", str(e) == G.NOT_READY and b0.calls == [], (str(e), b0.calls))
    # CONNECT 12-03 (Ryan's walk 4): what a customer reads names no file, no folder and no branch, and does not say "engine"
    for words in (G.NOT_READY, G.NOT_READY_WATCH, b0.night.view()["why_not"]):
        check("G1.2b the not-ready words are for a customer: no file or branch name, no 'engine'", not re.search(r"\.py|\.html|games-|branch|ryagram/|engine|1128|1129", words, re.I) and ("later version of the app" in words or words == "Watch along with your stream: coming soon."), words)
    check("G1.2c the not-ready words are exactly the ones Ryan typed (12-03 18:3x and 18:4x)", G.NOT_READY == "Game night is not part of this copy of Ryagram yet. It will come with a later version of the app." and G.NOT_READY_WATCH == "Watch along with your stream: coming soon." and G.NOT_READY != G.NOT_READY_WATCH)
    eng = tmp / "engine"
    (eng / "ryagram" / "games").mkdir(parents=True)
    (eng / "ryagram" / "games" / "one_video.py").write_text("# stand-in\n", encoding="utf-8")
    video =tmp / "Made Up S01E02.mkv"
    video.write_bytes(b"not really a video")
    b = Bench(eng)
    for what, arg, said in (("no file", "", "Pick a video file"), ("a missing file", str(tmp / "gone.mkv"), "Pick a video file"), ("not a video", str(tmp / "notes.txt"), "not a file this game reads")):
        if what == "not a video":
            (tmp / "notes.txt").write_text("x", encoding="utf-8")
        try:
            b.night.start(arg)
            check(f"G1.3 {what}: refused in words", False)
        except G.Refused as e:
            check(f"G1.3 {what}: refused in words, nothing started", said in str(e) and b.calls == [], (str(e), b.calls))
    v = b.night.start(str(video))
    argv, kw = b.calls[0]
    check("G1.4 it starts the ENGINE's one-video night: room_server --wifi --video <the file> --from-library, in the engine folder",
          (argv[1:], kw["cwd"]) == (["-u", "-m", "ryagram.games.room_server", "--wifi", "--video", str(video.resolve()), "--from-library"], str(eng)), (argv, kw.get("cwd")))
    check("G1.5 the two room switches are on for THAT child only (this process's own environment is unchanged)",
          (kw["env"].get("RYAGRAM_GAME_ROOM"), kw["env"].get("RYAGRAM_GAME_ROOM_WIFI"), os.environ.get("RYAGRAM_GAME_ROOM")) == ("1", "1", None), kw["env"].get("RYAGRAM_GAME_ROOM"))
    check("G1.6 no stdin, its own output read here, no console window", (kw["stdin"], kw["stdout"]) == (subprocess.DEVNULL, subprocess.PIPE))
    wait_for(lambda: b.night.view()["state"] == "running")
    v = b.night.view()
    check("G1.7 running: the video's name, the code, and the HOME WI-FI phone address (it wins over the 127.0.0.1 one)",
          (v["state"], v["video"], v["code"], v["phone"], v["has_tv"]) == ("running", "Made Up S01E02.mkv", "QWERT", "http://192.168.1.23:51234/phone", True), v)
    check("G1.8 MUST-FAIL: the room's host key never reaches the page (not in the view, its lines show key=(hidden))", KEY not in json.dumps(v) and "key=(hidden)" in json.dumps(v), json.dumps(v)[:300])
    try:
        b.night.start(str(video))
        check("G1.9 a second night while one is on: refused", False)
    except G.Refused as e:
        check("G1.9 a second night while one is on: refused, nothing else started", "already on" in str(e) and len(b.calls) == 1)
    b.night.open_tv()
    check("G1.10 Open the TV screen opens the TV page WITH its key in this computer's browser (only there)", b.opened == [f"http://127.0.0.1:50999/tv?key={KEY}"], b.opened)
    b.night.end()
    url, data, hdr = b.posts[0] if b.posts else ("", b"{}", {})          # crash-safe: a missing End is a FAIL, never a crash
    check("G1.11 MUST-FAIL: End the night is the room's OWN End (POST /api/host/end on 127.0.0.1 with its key and the room's header)",
          (url, json.loads(data), hdr.get("X-ryagram-room")) == ("http://127.0.0.1:50999/api/host/end", {"key": KEY}, "1"), (url, data, hdr))
    wait_for(lambda: b.night.view()["state"] == "ended")
    v = b.night.view()
    check("G1.12 the room closed itself: ended, and NOTHING was stopped by force", (v["state"], b.kills, "Its clips are deleted" in v["words"]) == ("ended", [], True), (v, b.kills))
    # a room that does not close: stopped by its own PID only, and the folder it named is reported
    left = tmp / "ryagram-video-night-left"
    left.mkdir()
    b2 = Bench(eng, exits=False, lines=LINES + [f"Nothing is kept: tonight's clips and record are deleted 60 s after End the night (or when you close this window): {left}"])
    b2.night.start(str(video))
    wait_for(lambda: b2.night.view()["state"] == "running")
    b2.night.end()
    wait_for(lambda: b2.night.view()["state"] == "ended")
    v2 = b2.night.view()
    check("G1.13 MUST-FAIL: a room that does not close is stopped by ITS OWN PID only (never by name)", b2.kills == [4242], b2.kills)
    check("G1.14 ...and the folder it named is reported in words (this module deletes nothing)", (v2["folder_left"], left.exists(), str(left) in v2["words"]) == (str(left), True, True), v2)
    # a night that never starts
    b3 = Bench(eng, lines=["No game tonight: No lines for this video. Put its subtitle file beside it with the same name (for example Show S01E01.srt)."])
    b3.night.start(str(video))
    b3.proc.ended.set()
    wait_for(lambda: b3.night.view()["state"] == "failed")
    v3 = b3.night.view()
    check("G1.15 a night that does not start: failed, with the engine's own words in the lines", (v3["state"], any("No lines for this video" in x for x in v3["lines"])) == ("failed", True), v3)
    try:
        b3.night.end()
        check("G1.16 End with no night on: refused in words", False)
    except G.Refused as e:
        check("G1.16 End with no night on: refused in words", "no game night on" in str(e))
    # GEO 11-29 (medium): closing the app mid-night waits for the room to close itself and delete its clips; a room that will not close is stopped and its folder named
    folder_c = tmp / "ryagram-video-night-close1"
    folder_c.mkdir()
    said = []
    bc = Bench(eng, lines=LINES + [f"Nothing is kept: tonight's clips and record are deleted 60 s after End the night (or when you close this window): {folder_c}"])
    bc.night._say = said.append
    bc.night.close_wait_s = 3
    real_open = bc.opener

    def room_deletes(req, timeout=None):                  # the fake room's End: it closes itself and deletes its folder, as the real one does
        shutil.rmtree(folder_c, ignore_errors=True)
        return real_open(req, timeout)
    bc.night._open = room_deletes
    bc.night.start(str(video))
    wait_for(lambda: bc.night.view()["state"] == "running")
    bc.night.close()
    check("G1.19 MUST-FAIL (GEO 11-29): closing the app mid-night is the room's own End, then a wait: the room closed itself, nothing was stopped, its folder is gone",
          (len(bc.posts), bc.kills, folder_c.exists(), any("please wait" in x for x in said)) == (1, [], False, True), (bc.posts, bc.kills, said))
    folder_d = tmp / "ryagram-video-night-close2"
    folder_d.mkdir()
    note = tmp / "work" / "game-night-left.txt"
    bd = Bench(eng, exits=False, lines=LINES + [f"Nothing is kept: tonight's clips and record are deleted 60 s after End the night (or when you close this window): {folder_d}"])
    bd.night.note_file, bd.night.close_wait_s, bd.night._say = note, 1, said.append
    bd.night.start(str(video))
    wait_for(lambda: bd.night.view()["state"] == "running")
    bd.night.close()
    check("G1.20 MUST-FAIL (GEO 11-29): a room that will not close is stopped by its own PID, and the folder it left is written to the note and said in the window",
          (bd.kills, note.read_text(encoding="utf-8").strip() if note.is_file() else "", any(str(folder_d) in x for x in said)) == ([4242], str(folder_d), True),
          (bd.kills, note.is_file(), said))
    nxt = G.GameNight(eng, note_file=note)
    check("G1.21 ...and the next time the app opens, the card names that folder", str(folder_d) in nxt.view()["left_before"], nxt.view()["left_before"])
    shutil.rmtree(folder_d, ignore_errors=True)
    check("G1.22 once that folder is gone the card says nothing more about it (the note is emptied, not deleted)",
          (nxt.view()["left_before"], note.is_file(), note.read_text(encoding="utf-8")) == ("", True, ""), nxt.view()["left_before"])
    # GEO 11-29 (tiny low): two nights cut short in a row are BOTH named, each dropped once its folder is gone
    note2 = tmp / "work2" / "game-night-left.txt"
    two = []
    for k in (1, 2):
        fk = tmp / f"ryagram-video-night-cut{k}"
        fk.mkdir()
        bk = Bench(eng, exits=False, lines=LINES + [f"Nothing is kept: tonight's clips and record are deleted 60 s after End the night (or when you close this window): {fk}"])
        bk.night.note_file, bk.night.close_wait_s, bk.night._say = note2, 1, said.append
        bk.night.start(str(video))
        wait_for(lambda: bk.night.view()["state"] == "running")
        bk.night.close()
        two.append(fk)
    seen = G.GameNight(eng, note_file=note2).view()["left_before"]
    check("G1.24 MUST-FAIL (GEO 11-29): two nights cut short in a row: the card names BOTH folders", all(str(f) in seen for f in two), seen)
    shutil.rmtree(two[0], ignore_errors=True)
    seen = G.GameNight(eng, note_file=note2).view()["left_before"]
    check("G1.25 ...and once the first folder is gone only the second is named, and the note keeps only its line",
          (str(two[0]) in seen, str(two[1]) in seen, note2.read_text(encoding="utf-8").splitlines()) == (False, True, [str(two[1])]), (seen, note2.read_text(encoding="utf-8")))
    # GEO 11-29 (low): the words say deleted only when the folder is gone
    folder_e = tmp / "ryagram-video-night-stayed"
    folder_e.mkdir()
    be = Bench(eng, lines=LINES + [f"Nothing is kept: tonight's clips and record are deleted 60 s after End the night (or when you close this window): {folder_e}"])
    be.night.start(str(video))
    wait_for(lambda: be.night.view()["state"] == "running")
    be.proc.ended.set()                                   # the room closed on its own (its hours), and its folder stayed
    wait_for(lambda: be.night.view()["state"] == "ended")
    ve = be.night.view()
    check("G1.23 MUST-FAIL (GEO 11-29): a room that closed but left its folder: the words name the folder, never 'deleted'",
          (str(folder_e) in ve["words"], "Its clips are deleted" in ve["words"], ve["folder_left"]) == (True, False, str(folder_e)), ve)
    # GAMES 11-29: the watch-along from the card (room_server --watch-along on the person's own copy of the episode)
    check("G1.26 an engine with the one-video night but no watch-along: the watch button is not offered, and its start is refused in words",
          b.night.view()["watch_ready"] is False, b.night.view())
    try:
        b.night.start(str(video), "watch")
        check("G1.27 a watch-along on that engine: refused in words", False)
    except G.Refused as e:
        check("G1.27 a watch-along on that engine: refused in words", str(e) == G.NOT_READY_WATCH)
    engw = tmp / "engine-watch"
    (engw / "ryagram" / "games").mkdir(parents=True)
    for f in ("one_video.py", "watch_along.py"):
        (engw / "ryagram" / "games" / f).write_text("# stand-in\n", encoding="utf-8")
    bw = Bench(engw, lines=["WATCH-ALONG: Made Up S01E02.mkv. Lines from subtitle track 0 inside the video."] + LINES[1:])
    try:
        bw.night.start(str(video), "party")
        check("G1.28 a mode other than night or watch: refused in words", False)
    except G.Refused as e:
        check("G1.28 a mode other than night or watch: refused in words, nothing started", "Watch along" in str(e) and bw.calls == [])
    bw.night.start(str(video), "watch")
    wait_for(lambda: bw.night.view()["state"] == "running")
    argv_w = bw.calls[0][0]
    check("G1.29 the watch-along starts room_server --wifi --watch-along --video <the file> --from-library",
          argv_w[1:] == ["-u", "-m", "ryagram.games.room_server", "--wifi", "--watch-along", "--video", str(video.resolve()), "--from-library"], argv_w)
    vw = bw.night.view()
    check("G1.30 the view says watch mode and is ready for it; the key is still hidden", (vw["mode"], vw["watch_ready"], KEY in json.dumps(vw)) == ("watch", True, False), vw)
    bw.night.end()
    wait_for(lambda: bw.night.view()["state"] == "ended")
    # GEO 11-29 (low): the watch-along also runs from the episode's subtitle file alone
    srt_only = tmp / "Made Up S01E02.en.srt"
    srt_only.write_text("1\n00:00:01,000 --> 00:00:02,000\nA made-up line.\n", encoding="utf-8")
    bs = Bench(engw, lines=["WATCH-ALONG: Made Up S01E02.en.srt. Lines from the subtitle file Made Up S01E02.en.srt."] + LINES[1:])
    bs.night.start(str(srt_only), "watch")
    wait_for(lambda: bs.night.view()["state"] == "running")
    check("G1.31 MUST-FAIL (GEO 11-29): a subtitle file alone starts room_server --wifi --watch-along --subs <file> (no video, no library)",
          bs.calls[0][0][1:] == ["-u", "-m", "ryagram.games.room_server", "--wifi", "--watch-along", "--subs", str(srt_only.resolve())], bs.calls[0][0])
    bs.night.end()
    wait_for(lambda: bs.night.view()["state"] == "ended")
    try:
        Bench(engw).night.start(str(srt_only), "night")
        check("G1.32 a subtitle file for a game NIGHT is refused in words (its clips need the video)", False)
    except G.Refused as e:
        check("G1.32 a subtitle file for a game NIGHT is refused in words (its clips need the video)", "needs the video itself" in str(e))
    seen_code = []

    class R:
        def __init__(self, out):
            self.stdout = out

    def runner(argv, **kw):
        seen_code.append(argv[-1])
        return R('["D:/somewhere/Made Up S01E02.srt"]\n')
    got = bs.night.pick("watch", runner=runner)
    got_n = bs.night.pick("night", runner=runner)
    check("G1.33 the card's own picker: the watch-along offers subtitle files, the game night only videos; one path comes back",
          (got, "*.srt" in seen_code[0], "*.srt" in seen_code[1], "*.mkv" in seen_code[1]) == (["D:/somewhere/Made Up S01E02.srt"], True, False, True), (got, seen_code))
    check("G1.34 a closed dialog picks nothing", bs.night.pick("watch", runner=lambda a, **k: R("")) == [])
    src = (ROOT / "tools" / "ryagram_gamenight.py").read_text(encoding="utf-8")
    check("G1.17 MUST-FAIL: the module never stops a process by name and deletes nothing", not re.search(r"/IM\b|taskkill\s*/IM|pkill|killall|rmtree|unlink\(|os\.remove", src))
    check("G1.18 plain ASCII in the module and this test", all(not re.search(r"[^\x00-\x7f]", p.read_text(encoding="utf-8")) for p in (ROOT / "tools" / "ryagram_gamenight.py", Path(__file__))))

    # ================= G2: the app's doors, over real HTTP on 127.0.0.1 =================
    try:
        import desktop_maker as D
    except Exception as e:  # noqa: BLE001
        D = None
        check("G2 desktop_maker imports", False, repr(e))
    if D is not None:
        check("G2.1 the four doors are in the activity log's closed list of endpoints", all(x in D.ENDPOINTS for x in ("gamenight", "gamenight-start", "gamenight-end", "gamenight-open-tv")))
        check("G2.2 the log keeps only that a night started or ended (no file name, no code)", (D.ACTIVITY_EVENTS.get("gamenight_start"), D.ACTIVITY_EVENTS.get("gamenight_end")) == ((), ()))
        bh = Bench(eng)
        saved = {k: D.STATE.get(k) for k in ("gamenight", "port", "token", "activity", "job")}
        D.STATE.update(gamenight=bh.night, token="tok-gn", job=None, activity=D.ActivityLog(str(tmp), enabled=False))
        srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
        port = srv.server_address[1]
        D.STATE["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def http_(method, path, body=None, token="tok-gn", host=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            h = {"Content-Type": "application/json"}
            if token is not None:
                h["X-Maker-Token"] = token
            if host:
                h["Host"] = host
            try:
                c.request(method, path, json.dumps(body) if body is not None else None, h)
                r = c.getresponse()
                data = r.read()
            except (OSError, http.client.HTTPException):
                return -1, {}
            finally:
                c.close()
            try:
                return r.status, json.loads(data or b"{}")
            except ValueError:
                return r.status, {}
        try:
            s0, v0 = http_("GET", "/api/gamenight")
            check("G2.3 GET /api/gamenight gives the card's view (idle, ready)", s0 == 200 and v0.get("state") == "idle" and v0.get("ready") is True, (s0, v0))
            codes = (http_("GET", "/api/gamenight", token=None)[0], http_("POST", "/api/gamenight-start", {"video": str(video)}, token="wrong")[0],
                     http_("POST", "/api/gamenight-end", {}, host="evil.example")[0])
            check("G2.4 no token, a wrong token or another Host: refused (403), nothing started", codes == (403, 403, 403) and bh.calls == [], (codes, bh.calls))
            bad = [http_("POST", "/api/gamenight-start", body)[0] for body in ({}, {"video": 3}, {"video": str(video), "x": 1}, {"video": str(video), "mode": "party"})]
            check("G2.5 a start body other than {video: text} with an optional mode night or watch: refused (400), nothing started", bad == [400, 400, 400, 400] and bh.calls == [], (bad, bh.calls))
            s1, v1 = http_("POST", "/api/gamenight-start", {"video": str(video)})
            wait_for(lambda: http_("GET", "/api/gamenight")[1].get("state") == "running")
            s2, v2 = http_("GET", "/api/gamenight")
            check("G2.6 a good start runs the night; the page gets the code and never the key", s1 == 200 and v2.get("code") == "QWERT" and KEY not in json.dumps(v2), (s1, v2))
            check("G2.7 Open the TV screen and End the night take no keys (400 with one)",
                  (http_("POST", "/api/gamenight-open-tv", {"x": 1})[0], http_("POST", "/api/gamenight-end", {"x": 1})[0]) == (400, 400))
            bh.night.pick = lambda mode: ["D:/x/Made Up.srt"] if mode == "watch" else ["D:/x/Made Up.mkv"]
            pk = (http_("POST", "/api/gamenight-pick", {"mode": "watch"}), http_("POST", "/api/gamenight-pick", {})[0], http_("POST", "/api/gamenight-pick", {"mode": "party"})[0])
            check("G2.13 the card's picker door: {mode: night|watch} only (400 otherwise); it answers the picked path", (pk[0][0], pk[0][1].get("files"), pk[1], pk[2]) == (200, ["D:/x/Made Up.srt"], 400, 400), pk)
            check("G2.8 Open the TV screen opens it here", http_("POST", "/api/gamenight-open-tv", {})[0] == 200 and len(bh.opened) == 1)
            s3, v3 = http_("POST", "/api/gamenight-end", {})
            wait_for(lambda: http_("GET", "/api/gamenight")[1].get("state") == "ended")
            check("G2.9 End the night ends it through the room's own End", s3 == 200 and len(bh.posts) == 1 and http_("GET", "/api/gamenight")[1].get("state") == "ended", (s3, bh.posts))
            e4 = http_("POST", "/api/gamenight-end", {})
            check("G2.10 End again: a plain 400 in words", e4[0] == 400 and "no game night on" in e4[1].get("error", ""), e4)
            page = D.PAGE if hasattr(D, "PAGE") else ""
            js = D.maker_js() if hasattr(D, "maker_js") else ""
            node = shutil.which("node")
            if node and js:
                jf = tmp / "maker-check.js"
                jf.write_text(js, encoding="utf-8")
                r = subprocess.run([node, "--check", str(jf)], capture_output=True, text=True, timeout=60)
                check("G2.12 MUST-FAIL: the page's own script (with the Game night card's code) parses in node (a broken quote would leave the whole page blank)",
                      r.returncode == 0 and "drawGameNight" in js, r.stderr[-300:])
            else:
                NOT_RUN.append("G2.12 (no node)")
            check("G2.11 the page has the Game night card with its Beta label", 'id="gamenight"' in page and 'id="h-gn">Game night <span class="beta-tag">Beta</span>' in page)
        finally:
            srv.shutdown()
            D.STATE.update(saved)

    # ================= G3: a REAL night on the real engine =================
    engine = os.environ.get("RYAGRAM_GAMES_ENGINE") or os.environ.get("RYAGRAM_ENGINE") or ""
    real = G.GameNight(engine or None, popen=spawn)
    if not engine or real.ready():
        NOT_RUN.append("G3")
        print("NOT RUN  G3 the real night: set RYAGRAM_GAMES_ENGINE to a Ryagram folder with ryagram/games/one_video.py (games-one-video-1128 or later)", flush=True)
    elif not library_guard(engine):                     # GAMES 12-04: no real night unless the engine would look only in the empty test library
        NOT_RUN.append("G3 (the library guard did not hold)")
    else:
        sys.path.insert(0, engine)
        from ryagram.core import binaries  # noqa: E402
        ff = binaries.ffmpeg().argv
        srt = tmp / "lines.srt"
        pairs = [("The walrus borrowed my good umbrella again", "and never brought it back."), ("I told the baker about the purple submarine", "He laughed for an hour."),
                 ("Every Tuesday the parrot reads the weather", "in a very small voice."), ("We painted the lighthouse with orange stripes", "The gulls were furious."),
                 ("My cousin keeps a cactus in the bathtub", "It has a name now."), ("The trumpet fell off the circus wagon", "right into the soup.")]
        t = lambda ms: f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
        out, n = [], 1
        for i, (a, z) in enumerate(pairs):
            s = 2000 + i * 7000
            for st, en, txt in ((s, s + 2400, a), (s + 2700, s + 4300, z)):
                out.append(f"{n}\n{t(st)} --> {t(en)}\n{txt}\n")
                n += 1
        srt.write_text("\n".join(out), encoding="utf-8")
        vdir = tmp / "videos"
        vdir.mkdir()
        vid = vdir / "Made Up S04E01.mkv"
        subprocess.run([*ff, "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "color=c=0x202830:s=320x180:r=25:d=50", "-f", "lavfi", "-i", "sine=f=330:d=50,volume=0.05",
                        "-i", str(srt), "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:s", "srt", "-c:v", "mpeg4", "-q:v", "8", "-c:a", "libmp3lame", "-shortest", str(vid)],
                       check=True, capture_output=True, timeout=300)
        before = hashlib.sha256(vid.read_bytes()).hexdigest()
        try:
            real.start(str(vid))
            ok = wait_for(lambda: real.view()["state"] in ("running", "failed"), 300)
            v = real.view()
            check("G3.1 the real engine's room opens for the made-up video (lines from its subtitle track)",
                  ok and v["state"] == "running" and any("Lines from subtitle track 0" in x for x in v["lines"]) and v["code"], v)
            if v["state"] == "running":
                base, key = real.base, real._key
                req = urllib.request.Request(base + "/api/join", data=json.dumps({"code": v["code"], "name": "Ana"}).encode(), method="POST",
                                             headers={"X-Ryagram-Room": "1", "Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    check("G3.2 a phone joins the real room on 127.0.0.1", bool(json.loads(r.read()).get("token")))
                folder = Path(real.folder) if real.folder else None
                check("G3.3 the room named its own night folder, and it exists while the night is on", bool(folder and folder.exists()), real.folder)
                real.end()
                ended = wait_for(lambda: real.view()["state"] == "ended", 150)
                v = real.view()
                check("G3.4 End the night: the room closes ITSELF (not stopped by force) and says its clips are deleted",
                      ended and "Its clips are deleted" in v["words"] and not v["folder_left"], v)
                check("G3.5 MUST-FAIL: the night's folder is gone", bool(folder) and not folder.exists(), real.folder)
                check("G3.6 MUST-FAIL: the video is byte for byte the same, and nothing was written beside it",
                      (hashlib.sha256(vid.read_bytes()).hexdigest() == before, sorted(p.name for p in vdir.iterdir())) == (True, ["Made Up S04E01.mkv"]))
            else:
                real.close()
            if not real.ready("watch"):
                # a 6-minute made-up episode: the watch rules keep the first and last 2 minutes clear and need 1.2 s of quiet before each answer
                srt6 = tmp / "lines6.srt"
                out6, n6 = [], 1
                for i in range(17):
                    s6 = 5000 + i * 20000
                    for st, en, txt in ((s6, s6 + 2400, f"On day {i} the {pairs[i % 6][0][4:]}"), (s6 + 3900, s6 + 5500, f"and number {i} laughed at it.")):
                        out6.append(f"{n6}\n{t(st)} --> {t(en)}\n{txt}\n")
                        n6 += 1
                srt6.write_text("\n".join(out6), encoding="utf-8")
                vid6 = vdir / "Made Up S04E02.mkv"
                subprocess.run([*ff, "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "color=c=0x202830:s=160x90:r=10:d=360", "-f", "lavfi", "-i", "sine=f=330:d=360,volume=0.05",
                                "-i", str(srt6), "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:s", "srt", "-c:v", "mpeg4", "-q:v", "12", "-c:a", "libmp3lame", "-shortest", str(vid6)],
                               check=True, capture_output=True, timeout=300)
                before6 = hashlib.sha256(vid6.read_bytes()).hexdigest()
                rs = G.GameNight(engine, popen=spawn)
                try:
                    rs.start(str(srt6), "watch")
                    oks = wait_for(lambda: rs.view()["state"] in ("running", "failed"), 300)
                    vs = rs.view()
                    check("G3.9 MUST-FAIL (GEO 11-29): a REAL watch-along from the subtitle file alone opens (no video at all)",
                          oks and vs["state"] == "running" and any(x.startswith("WATCH-ALONG: lines6.srt") for x in vs["lines"]) and bool(vs["code"]), vs)
                    if vs["state"] == "running":
                        rs.end()
                        check("G3.10 ...and End closes it by itself", wait_for(lambda: rs.view()["state"] == "ended", 150), rs.view())
                finally:
                    rs.close()
                rw = G.GameNight(engine, popen=spawn)
                try:
                    rw.start(str(vid6), "watch")
                    okw = wait_for(lambda: rw.view()["state"] in ("running", "failed"), 300)
                    vw = rw.view()
                    check("G3.7 a REAL watch-along on the engine opens for a made-up 6-minute episode (WATCH-ALONG in its lines, a code)",
                          okw and vw["state"] == "running" and any(x.startswith("WATCH-ALONG: Made Up S04E02.mkv") for x in vw["lines"]) and bool(vw["code"]), vw)
                    if vw["state"] == "running":
                        fw = Path(rw.folder) if rw.folder else None
                        rw.end()
                        endedw = wait_for(lambda: rw.view()["state"] == "ended", 150)
                        check("G3.8 ...and End closes it by itself, its folder gone, the video unchanged",
                              (endedw, bool(fw) and not fw.exists(), hashlib.sha256(vid6.read_bytes()).hexdigest() == before6) == (True, True, True), rw.view())
                finally:
                    rw.close()                          # a room this test started never outlives it, even when a check crashes
            else:
                NOT_RUN.append("G3 watch-along")
        except Exception as e:  # noqa: BLE001  a crash proves nothing: counted as a failure
            check(f"G3 ran without crashing ({type(e).__name__}: {e})", False)
            real.close()
        library_after()                                 # GAMES 12-04: the guard held for every room, and the real library is as it was
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if FAILS:
    print(f"\n{len(FAILS)} FAILED: " + "; ".join(FAILS))
    sys.exit(1)
if NOT_RUN:
    print("\nall run checks passed; NOT RUN: " + ", ".join(NOT_RUN) + " (rc 2: not a pass)")
    sys.exit(2)
print("\nALL PASS")
