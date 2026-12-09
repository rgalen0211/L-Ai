"""One saved-words folder for every engine run (FACES 12-07, Ryan: a video is heard once ever, shared by every song, compilation, game and AMV run). Stub engine and environment inspection only: no real
engine, no real video, no network. THE REAL DIALOG IS NEVER SHOWN HERE (tkinter is stubbed before any import, subprocess.run is guarded). Nothing real is proven until the kit carries the engine half
(Ryagram engine-globalwords-1207, RYAGRAM_WORDS_CACHE).

  A  the folder rule (tools/ryagram_words_cache.words_folder): <work base>/saved-words on D:, None on C: and for a base that is not a full local folder name or sits inside a video folder
  B  every engine spawn site builds its environment through the one helper: the REAL env dict each site hands to its process (subprocess stubbed) carries RYAGRAM_WORDS_CACHE when the rule gives a folder
     and does not when it gives None; the parent process is never changed
  C  the already-heard note: shown per video when the engine says so, nothing when the field is missing or odd, never an error; the sentence is one constant
  D  static: the module is in the bundle list and every spawn site imports it

    py -I -B tests/test_app_global_words.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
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


def _no_dialog_run0(cmd, *a, **k):
    text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
    if "filedialog" in text or "askdirectory" in text or ("ryagram_folder_pick" in text and "--com" in text):
        raise AssertionError("a test tried to open a real file or folder dialog: stub every picker it can reach")
    return _real_run0(cmd, *a, **k)


_sp0.run = _no_dialog_run0
# ---- end guard

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import desktop_maker as dm  # noqa: E402
import make_app_bundle as mab  # noqa: E402
import maker_edit as me  # noqa: E402
import maker_song as ms  # noqa: E402
import ryagram_requests as rq  # noqa: E402
import ryagram_song_requests as srq  # noqa: E402
import ryagram_words_cache as WC  # noqa: E402

ok = True


def check(c, w):
    global ok
    print(("  ok   " if c else "  FAIL ") + w)
    if not c:
        ok = False


VAR = "RYAGRAM_WORDS_CACHE"
ENV0 = os.environ.get(VAR)


class set_env:
    """Sets (or removes) the variable for ONE block and always puts back what was there."""

    def __init__(self, value):
        self.value = value

    def __enter__(self):
        self.old = os.environ.get(VAR)
        if self.value is None:
            os.environ.pop(VAR, None)
        else:
            os.environ[VAR] = self.value

    def __exit__(self, *a):
        if self.old is None:
            os.environ.pop(VAR, None)
        else:
            os.environ[VAR] = self.old


# ---------------------------------------------------------------------------------------------------- A  the folder rule
print("A  the folder rule")
f, why = WC.words_folder(r"D:\Ryagram\work")
check(f == r"D:\Ryagram\work\saved-words" and why == "ok", "work base on D: gives <base>\\saved-words")
f, why = WC.words_folder("D:/Ryagram/work/")
check(f == "D:/Ryagram/work/saved-words" and why == "ok", "forward slashes and a trailing slash give <base>/saved-words")
check(WC.FOLDER_NAME == "saved-words", "the folder is named saved-words")
f, why = WC.words_folder(Path(r"E:\films\work"))
check(f is not None and f.endswith("saved-words") and f.startswith("E:"), "a Path object on E: works the same")
f, why = WC.words_folder(r"C:\Users\x\work")
check(WC.ALLOW_C_DRIVE is True and f == "C:\\Users\\x\\work\\saved-words" and why == "ok", "work base on C: gives <base>\\saved-words while ALLOW_C_DRIVE is True (the owner decides)")
WC.ALLOW_C_DRIVE = False
f, why = WC.words_folder(r"C:\Users\x\work")
check(f is None and why == "on-c", "with ALLOW_C_DRIVE False a work base on C: gives None, reason on-c (the old rule)")
f, why = WC.words_folder(r"c:\Users\x\work")
check(f is None and why == "on-c", "a lower-case c: is C: too (switch off)")
f, why = WC.words_folder("C:/work")
check(f is None and why == "on-c", "C: with forward slashes is C: too (switch off)")
WC.ALLOW_C_DRIVE = True
check(WC.words_folder("")[0] is None and WC.words_folder(None)[0] is None and WC.words_folder(None)[1] == "no-base", "no work base: None, reason no-base")
check(WC.words_folder("work")[0] is None and WC.words_folder("work")[1] == "not-local", "a relative base: None, reason not-local")
check(WC.words_folder(r"\\server\share\work")[0] is None, "a network name: None")
check(WC.words_folder(5)[0] is None, "an odd value: None, no error")
f, why = WC.words_folder(r"D:\Videos\clips\work", video_folders=[r"D:\Videos"])
check(f is None and why == "inside-videos", "a base INSIDE a video folder is refused")
f, why = WC.words_folder(r"D:\videos", video_folders=[r"D:\Videos"])
check(f is None and why == "inside-videos", "a base that IS a video folder is refused (case ignored)")
f, why = WC.words_folder(r"D:\Videos2\work", video_folders=[r"D:\Videos"])
check(f == r"D:\Videos2\work\saved-words", "a folder that only starts with the same letters is not inside it")
f, why = WC.words_folder(r"D:\Ryagram\work", video_folders=[r"D:\Videos", r"E:\more"])
check(f == r"D:\Ryagram\work\saved-words", "a base outside every video folder is allowed")
check(WC.words_folder("/data/work")[0] == "/data/work/saved-words", "a full folder name on another system works the same")

# ---------------------------------------------------------------------------------------------------- B  every spawn gets the variable (or not)
print("B  every engine spawn")
tmp = Path(tempfile.mkdtemp(prefix="gw-test-"))
if os.path.splitdrive(os.path.abspath(tempfile.gettempdir()))[0].upper() == "C:":
    print("NOT RUN: the system temp folder is on C:; set TEMP to a scratch folder on D: first (nothing but code goes on C:). Nothing was proved.")
    sys.exit(2)
BASE_D, BASE_C = os.path.join(tempfile.gettempdir(), "gw-test-work"), r"C:\gw-test-work"
WANT = BASE_D + "\\saved-words"


class Captured(Exception):
    pass


def spawn_stub(box):
    def fake(cmd, *a, **k):
        box["env"] = k.get("env")
        raise Captured()
    return fake


def env_of_helper(base):
    return WC.child_env(r"D:\eng", base, base=dict(PATH="p"))


h = env_of_helper(BASE_D)
check(h.get(VAR) == WANT and h["PYTHONPATH"] == r"D:\eng" and h["PYTHONIOENCODING"] == "utf-8" and h["NO_PROXY"] == "127.0.0.1,localhost" and h["PATH"] == "p", "child_env: the old settings stay and the variable is added")
h = env_of_helper(BASE_C)
check(h.get(VAR) == BASE_C + "\\saved-words" and h["PYTHONPATH"] == r"D:\eng", "child_env: a base on C: carries the variable while ALLOW_C_DRIVE is True")
WC.ALLOW_C_DRIVE = False
h = env_of_helper(BASE_C)
check(VAR not in h and h["PYTHONPATH"] == r"D:\eng", "child_env: a base on C: leaves the variable out with ALLOW_C_DRIVE False")
WC.ALLOW_C_DRIVE = True
check(VAR not in env_of_helper(None), "child_env: no base leaves the variable out")


def capture_dm(base):
    box = {}
    saved = {k: dm.STATE.get(k, "<none>") for k in ("engine", "work", "out", "job", "runner", "songrunner")}
    saved_fns = {n: getattr(dm, n) for n in ("precheck", "recipe_file_for", "_work_for", "blur_refusal", "clip_room_problem")}
    real_popen = dm.subprocess.Popen
    try:
        dm.STATE.update(engine=tmp, work=base, out=tmp / "films", job=None, runner=None, songrunner=None)
        dm.precheck = lambda body: {"ok": True, "film": "a.mp4", "model": "base", "args": [], "bind_count": 1, "problems": []}
        dm.recipe_file_for = lambda body: tmp / "r.json"
        dm._work_for = lambda body: tmp / "w"
        dm.blur_refusal = lambda: None
        dm.clip_room_problem = lambda: None
        dm.subprocess.Popen = spawn_stub(box)
        try:
            dm.start_job("plan", {})
        except Captured:
            pass
    finally:
        dm.subprocess.Popen = real_popen
        for n, v in saved_fns.items():
            setattr(dm, n, v)
        for k, v in saved.items():
            if v == "<none>":
                dm.STATE.pop(k, None)
            else:
                dm.STATE[k] = v
    return box.get("env")


def capture_ms(base):
    box = {}
    saved = {k: dm.STATE.get(k, "<none>") for k in ("engine", "work", "node", "job")}
    real_popen, real_room, real_dm = ms.subprocess.Popen, dm.clip_room_problem, ms._dm
    try:
        ms._dm = dm
        dm.STATE.update(engine=tmp, work=base, node=None, job=None)
        dm.clip_room_problem = lambda: None
        ms.subprocess.Popen = spawn_stub(box)
        try:
            ms._run(["plan"], "plan")
        except Captured:
            pass
    finally:
        ms.subprocess.Popen = real_popen
        dm.clip_room_problem = real_room
        ms._dm = real_dm
        for k, v in saved.items():
            if v == "<none>":
                dm.STATE.pop(k, None)
            else:
                dm.STATE[k] = v
    return box.get("env")


def capture_me(base):
    box = {}
    saved = {k: dm.STATE.get(k, "<none>") for k in ("engine", "work")}
    real_run, real_dm = me.subprocess.run, me._dm
    try:
        me._dm = dm
        dm.STATE.update(engine=tmp, work=base)
        me.subprocess.run = spawn_stub(box)
        try:
            me._run_engine(["plan"])
        except Captured:
            pass
    finally:
        me.subprocess.run = real_run
        me._dm = real_dm
        for k, v in saved.items():
            if v == "<none>":
                dm.STATE.pop(k, None)
            else:
                dm.STATE[k] = v
    return box.get("env")


def capture_runner(cls, base):
    box = {}
    if cls is rq.RequestRunner:
        r = cls(None, None, None, engine_dir=tmp, work_dir=base, out_dir=tmp / "films", popen=spawn_stub(box))
    else:
        r = cls(None, None, engine_dir=tmp, work_dir=base, out_dir=tmp / "films", popen=spawn_stub(box))
    try:
        r._start({}, ["x"])
    except Captured:
        pass
    return box.get("env")


SITES = [("desktop_maker.start_job (plan/build)", capture_dm), ("maker_song._run (song plan and build)", capture_ms), ("maker_edit._run_engine (picture film)", capture_me),
         ("ryagram_requests.RequestRunner._start (a request's plan and build)", lambda b: capture_runner(rq.RequestRunner, b)),
         ("ryagram_song_requests.SongRunner._start (a song request's plan and build)", lambda b: capture_runner(srq.SongRunner, b))]
for name, fn in SITES:
    with set_env(None):
        e = fn(BASE_D)
        check(isinstance(e, dict) and e.get(VAR) == WANT and e.get("PYTHONPATH") == str(tmp), f"{name}: work base on D: the engine's env has RYAGRAM_WORDS_CACHE = <base>\\saved-words")
        check(VAR not in os.environ, f"{name}: the parent process was not changed")
        e = fn(BASE_C)
        check(isinstance(e, dict) and e.get(VAR) == BASE_C + "\\saved-words" and e.get("PYTHONPATH") == str(tmp), f"{name}: work base on C: the engine's env has RYAGRAM_WORDS_CACHE while ALLOW_C_DRIVE is True")
        if fn in (capture_dm, capture_ms, capture_me):         # the two runners always have a work folder; these three read it from the app's state
            e = fn(None)
            check(isinstance(e, dict) and VAR not in e, f"{name}: no work base: no variable, no error")
check(os.environ.get(VAR) == ENV0, "this test put the variable back exactly as it found it")

# ---------------------------------------------------------------------------------------------------- C  the already-heard note
print("C  the already-heard note")
def _raises(fn):
    try:
        fn()
        return False
    except Exception:  # noqa: BLE001
        return True


check(not any(_raises(lambda x=x: WC.heard_notes(x)) for x in (None, {}, {"heard_videos": None}, {"heard_videos": 3}, {"heard_videos": [None, 4]}, [], "x")), "a missing or odd field never raises an error")
check(not _raises(lambda: srq.clean_plan({"can_build": False})) and not _raises(lambda: srq.clean_plan({"heard_videos": {"a": 1}})), "a song request plan without the field, or with an odd one, never raises an error")
check(WC.HEARD_NOTE == "Already heard.", "the one sentence is the constant HEARD_NOTE")
got = WC.heard_notes({"heard_videos": ["a.mp4", "sub/b.mp4"]})
check(got == [{"name": "a.mp4", "note": WC.HEARD_NOTE}, {"name": "sub/b.mp4", "note": WC.HEARD_NOTE}], "heard videos each get the note")
check(WC.heard_notes({}) == [] and WC.heard_notes({"heard_videos": []}) == [] and WC.heard_notes(None) == [] and WC.heard_notes("x") == [], "a missing or empty field shows nothing")
check(WC.heard_notes({"heard_videos": "a.mp4"}) == [] and WC.heard_notes({"heard_videos": {"a": 1}}) == [] and WC.heard_notes({"heard_videos": 7}) == [], "a field of the wrong kind shows nothing and does not raise")
check(WC.heard_notes({"heard_videos": [1, None, "", "  ", {"x": 1}, "ok.mp4", "ok.mp4", "bad\x00name"]}) == [{"name": "ok.mp4", "note": WC.HEARD_NOTE}], "odd entries are dropped, a name is listed once")
check(len(WC.heard_notes({"heard_videos": [f"v{i}.mp4" for i in range(1000)]})) == WC.MAX_HEARD, "the list is capped")
plan = srq.clean_plan({"can_build": True, "plan_id": "ab" * 8, "says": "x", "heard_videos": ["a.mp4"]})
check(plan is not None and plan["heard"] == ["a.mp4"], "the song request plan keeps the heard names")
plan = srq.clean_plan({"can_build": True, "plan_id": "ab" * 8, "says": "x"})
check(plan is not None and plan["heard"] == [], "a song request plan with no field has an empty list (nothing shown)")
plan = srq.clean_plan({"can_build": True, "plan_id": "ab" * 8, "says": "x", "heard_videos": 5})
check(plan is not None and plan["heard"] == [], "a song request plan with an odd field has an empty list, no error")
src = (TOOLS / "ryagram_song_requests.py").read_text(encoding="utf-8")
check('"heard_note": WC.HEARD_NOTE' in src and 'heard=list(plan.get("heard") or [])' in src, "the song request card status carries the heard names and the sentence only for a plan")
msrc = (TOOLS / "maker_song.py").read_text(encoding="utf-8")
check('heard = WC.heard_notes(ans)' in msrc and 'if heard:\n            out["heard"] = heard' in msrc, "the song maker's plan answer carries the heard list only when there is one")
dsrc = (TOOLS / "desktop_maker.py").read_text(encoding="utf-8")
check("class: 'note song-heard'" in dsrc and "v.heard_note" in dsrc, "the song request card draws a note per heard video")
jsrc = (TOOLS / "maker-song" / "song.js").read_text(encoding="utf-8")
check("id: 'heard-videos'" in jsrc and "S.heardVideos = Array.isArray(r.heard)" in jsrc, "the song maker page draws a note per heard video and tolerates no field")
check("Already heard" not in jsrc and "Already heard" not in dsrc, "the sentence lives only in the Python constant")

# ---------------------------------------------------------------------------------------------------- D  static: the bundle and the imports
print("D  the bundle and the imports")
check("ryagram_words_cache.py" in mab.RUNTIME_TOOLS, "make_app_bundle.RUNTIME_TOOLS lists ryagram_words_cache.py")
check("ryagram_words_cache.py" in mab.shipped("", False)[0] and "ryagram_words_cache.py" in mab.shipped("--song", False)[0], "the bundle always carries ryagram_words_cache.py")
for fname in ("desktop_maker.py", "maker_song.py", "maker_edit.py", "ryagram_requests.py", "ryagram_song_requests.py"):
    t = (TOOLS / fname).read_text(encoding="utf-8")
    check("import ryagram_words_cache as WC" in t and "WC.child_env(" in t, f"{fname} imports the module and builds its engine env with it")
    check(len(re.findall(r"env\d* = dict\(os\.environ, PYTHONPATH", t)) == (1 if fname == "ryagram_requests.py" else 0), f"{fname} has no engine env of its own left" + (" (only the --help probe)" if fname == "ryagram_requests.py" else ""))

check(not TK_HITS0, "no picker reached tkinter in this test (it would have opened a window)")
import shutil  # noqa: E402

shutil.rmtree(tmp, ignore_errors=True)         # my own temp folder, made by this run

print()
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
