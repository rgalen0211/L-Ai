"""The app's folder pickers (FACES 12-07, Ryan's n1g3 walk): opening INSIDE a folder and pressing Select Folder with the Folder box empty must take the open folder; naming the folder from outside must
still work. One module, tools/ryagram_folder_pick.py, makes every folder dialog. THE REAL DIALOG IS NEVER SHOWN HERE: the result chain gets fake dialogs, subprocess.run is guarded, and the COM part
creates the real dialog OBJECT but never calls Show.

  A  clean_pick(): what a dialog's answer becomes (an existing absolute folder, or nothing)
  B  the result chain with fake dialogs, both ways by name (from inside the folder with the box empty / from outside with the folder named), cancel, nothing usable, a crashed dialog process, the Tk fallback
  C  the real COM object, no window: SetOptions/GetOptions, SetTitle, SetFolder/GetFolder, the vtable slots the module relies on (NOT Show / GetResult / Close: those need a shown dialog)
  D  the call sites: every picker goes through the module with its own title; the message is passed on in each answer; cancel stays silent
  E  static: no other tools/ file makes a folder dialog; the module is in the bundle list; the page shows the message

    py -I -B tests/test_app_folder_pick.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

# ---- no real dialog, even in-process: a planted fault may put tkinter askdirectory straight into a picker, so tkinter is replaced BEFORE anything imports it (FACES 12-07, CC1's find)
import types  # noqa: E402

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
# ---- end guard

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import desktop_maker as dm  # noqa: E402
import make_app_bundle as mab  # noqa: E402
import maker_edit as me  # noqa: E402
import maker_song as ms  # noqa: E402
import ryagram_folder_pick as FP  # noqa: E402

ok = True
NAMES = []


def check(c, w):
    global ok
    print(("  ok   " if c else "  FAIL ") + w)
    NAMES.append(w)
    ok = ok and bool(c)


def guard_run(*a, **k):
    raise AssertionError("a real subprocess was started: " + str(a[0])[:120])


FP.subprocess.run = guard_run            # nothing may start a dialog (or any process) in this test; part D swaps a recorder in


class Fake:
    """A fake dialog: answers what it is told, remembers every title it was asked with."""

    def __init__(self, answer=None, boom=False):
        self.answer, self.boom, self.titles = answer, boom, []

    def __call__(self, title):
        self.titles.append(title)
        if self.boom:
            raise RuntimeError("the dialog process died")
        return self.answer


def chain(com, tk=None):
    """(kind, value): ('path', p) | ('cancel', None) | ('message', words)."""
    try:
        got = FP.pick_folder("T", com=com, tk=tk or Fake(None))
    except FP.NothingChosen as e:
        return "message", str(e)
    return ("cancel", None) if got is None else ("path", got)


TMP = Path(tempfile.mkdtemp(prefix="folderpick-"))
BS = chr(92)
folder = TMP / "my clips"
folder.mkdir()
afile = TMP / "a file.txt"
afile.write_text("x")
inside = TMP / "my clips" / "season 2"
inside.mkdir()

print("A. clean_pick")
check(FP.clean_pick(str(folder)) == str(folder), "an existing absolute folder is kept")
check(FP.clean_pick("  " + str(folder) + "  ") == str(folder), "spaces around the answer are stripped")
check(FP.clean_pick(str(folder).replace(BS, "/")) == str(Path(str(folder).replace(BS, "/"))), "the forward-slash form (what Tk answers) is accepted")
check(FP.clean_pick(str(folder).replace("/", BS)) == str(folder), "the back-slash form is accepted")
for bad in ("", "   ", None, 5, b"x", [str(folder)], {"a": 1}, "my clips", "." + BS + "my clips", "../x", str(TMP / "nowhere"), str(afile), "C:" + "x", str(folder) + "\x00"):
    check(FP.clean_pick(bad) is None, f"clean_pick({bad!r}) is nothing")
check(FP.clean_pick(str(afile)) is None, "a FILE is not a folder (not an existing directory)")
here = os.getcwd()
os.chdir(TMP)
try:
    check(os.path.isdir("my clips") and FP.clean_pick("my clips") is None and FP.clean_pick(".") is None, "a RELATIVE path is nothing even when it names a folder beside the program (relative paths are refused)")
finally:
    os.chdir(here)
check(isinstance(FP.nothing_words(), str) and FP.nothing_words() == FP.NOTHING_WORDS and FP.NOTHING_WORDS.isascii() and "Select Folder" in FP.NOTHING_WORDS, "the plain sentence is ASCII and names the button")

print("B. the result chain (fake dialogs)")
k, v = chain(Fake({"status": "ok", "result": str(folder), "current": str(TMP)}))
check(k == "path" and v == str(folder), "from outside (folder named): the dialog's result path is used, not the folder it was open in")
k, v = chain(Fake({"status": "ok", "result": "", "current": str(folder)}))
check(k == "path" and v == str(folder), "from inside the folder (box empty): the result is empty, the folder that is open is used")
k, v = chain(Fake({"status": "ok", "result": "   ", "current": str(inside)}))
check(k == "path" and v == str(inside), "from inside the folder (box empty): a blank result also falls back to the open folder")
k, v = chain(Fake({"status": "ok", "result": str(TMP / "nowhere"), "current": str(folder)}))
check(k == "path" and v == str(folder), "a result that is not a folder falls back to the open folder")
k, v = chain(Fake({"status": "ok", "result": "", "current": ""}))
check(k == "message" and v == FP.NOTHING_WORDS, "both paths empty: nothing is picked and the plain sentence is the answer")
k, v = chain(Fake({"status": "ok", "result": str(afile), "current": ""}))
check(k == "message" and v == FP.NOTHING_WORDS, "a result that is not a directory (and no open folder): the plain sentence")
k, v = chain(Fake({"status": "ok", "result": str(afile), "current": str(afile)}))
check(k == "message", "neither path is a directory: the plain sentence")
k, v = chain(Fake({"status": "cancel"}))
check(k == "cancel", "a plain cancel is nothing and stays silent (no message)")
tkf = Fake(str(folder))
k, v = chain(Fake(None), tkf)
check(k == "path" and v == str(folder) and tkf.titles == ["T"], "the dialog process failed (no answer): the Tk fallback is used, with the same title")
tkf = Fake(str(folder))
k, v = chain(Fake(boom=True), tkf)
check(k == "path" and v == str(folder), "the dialog process crashed (an exception): the Tk fallback is used")
tkf = Fake(str(folder))
k, v = chain(Fake({"status": "error", "what": "Show 0x80004005"}), tkf)
check(k == "path" and v == str(folder), "an error line from the dialog process: the Tk fallback is used")
tkf = Fake("")
k, v = chain(Fake(None), tkf)
check(k == "message" and v == FP.NOTHING_WORDS, "the Tk fallback also answers empty: the plain sentence")
tkf = Fake(str(afile))
k, v = chain(Fake(None), tkf)
check(k == "message", "the Tk fallback answers something that is not a folder: the plain sentence")
tkf = Fake(str(folder))
chain(Fake({"status": "ok", "result": str(folder), "current": ""}), tkf)
chain(Fake({"status": "cancel"}), tkf)
check(tkf.titles == [], "Tk is NOT opened when the dialog process answered (chosen or cancelled)")
check(FP.parse_com_output('{"status": "ok", "result": "x", "current": ""}\n') == {"status": "ok", "result": "x", "current": ""} and FP.parse_com_output('{"status": "cancel"}') == {"status": "cancel"},
      "the dialog process's JSON line is read")
for junk in ("", "Traceback (most recent call last):\nOSError", '{"status": "error", "what": "x"}', "[1]", '"x"', "null"):
    check(FP.parse_com_output(junk) is None, f"a dialog process line that is not an answer is a failure: {junk[:30]!r}")

print("C. the real FileOpenDialog object, no window (Show is never called)")
if sys.platform != "win32":
    print("  SKIPPED  not Windows: the COM part runs only on Windows")
else:
    ole = FP.Ole()
    check(ole.init() < 0x80000000, "CoInitializeEx")
    dlg = ole.create_dialog()
    check(bool(dlg), "CoCreateInstance made the real FileOpenDialog (CLSID and IID right)")
    hr0, before = ole.get_options(dlg)
    check(hr0 == 0, f"GetOptions works on a fresh dialog (flags {before:#x})")
    want = before | FP.FOLDER_OPTIONS
    check(ole.set_options(dlg, want) == 0, "SetOptions(pick folders | force file system | path must exist) is S_OK")
    hr1, after = ole.get_options(dlg)
    check(hr1 == 0 and after == want, f"GetOptions returns the same flags that were set ({after:#x} == {want:#x}): slots 9 and 10 are SetOptions and GetOptions")
    check(after & FP.FOS_PICKFOLDERS and after & FP.FOS_FORCEFILESYSTEM and after & FP.FOS_PATHMUSTEXIST, "all three folder flags are on")
    check(ole.set_title(dlg, "Choose a folder of videos") == 0, "SetTitle is S_OK (slot 17)")
    hr2, item = ole.item_from_path(str(folder))
    check(hr2 == 0 and bool(item), "SHCreateItemFromParsingName made a shell item for a real temp folder")
    check(ole.set_folder(dlg, item) == 0, "SetFolder with that folder is S_OK (slot 12)")
    hr3, cur = ole.get_folder(dlg)
    if hr3 == 0 and cur:
        got = ole.fs_path(cur)
        check(os.path.normcase(os.path.normpath(got)) == os.path.normcase(os.path.normpath(str(folder))),
              f"GetFolder BEFORE Show works on this Windows and returns the folder that was set (slot 13; GetDisplayName slot 5 gives its file system path): {got}")
        ole.release(cur)
    else:
        check(hr3 == 0x8000FFFF, f"GetFolder before Show is not allowed on this Windows: HRESULT {hr3:#x} (E_UNEXPECTED expected); only the slots that worked are proven")
    check(ole.fs_path(item) and os.path.normcase(os.path.normpath(ole.fs_path(item))) == os.path.normcase(os.path.normpath(str(folder))), "IShellItem.GetDisplayName(SIGDN_FILESYSPATH) gives the folder's path (slot 5)")
    check(FP.V_SHOW == 3 and FP.V_SETOPTIONS == 9 and FP.V_GETOPTIONS == 10 and FP.V_SETFOLDER == 12 and FP.V_GETFOLDER == 13 and FP.V_SETTITLE == 17 and FP.V_GETRESULT == 20 and FP.V_CLOSE == 23
          and FP.V_GETDISPLAYNAME == 5, "the module's slot numbers are the IFileDialog / IShellItem ones in the brief")
    ole.release(item)
    ole.release(dlg)
    ole.uninit()
    print("  note  Show (3), GetResult (20) and Close (23) are NOT exercised: they need a shown dialog, so they are proven only on a walk")

print("D. the call sites")
SEEN = []


def route(fake_com):
    """Make every module-level dialog a fake for one call site test."""
    FP.run_com_dialog = fake_com
    FP.run_tk_dialog = Fake(None)


real_com, real_tk = FP.run_com_dialog, FP.run_tk_dialog
for fn, title in ((dm.pick_folder_path, "Choose a folder of videos"), (ms.pick_folder_dialog, "Choose a folder of videos"), (me.pick_image_folder_dialog, "Choose a folder of pictures")):
    f = Fake({"status": "ok", "result": "", "current": str(folder)})
    route(f)
    check(fn() == str(folder) and f.titles == [title], f"{fn.__module__}.{fn.__name__}: from inside the folder (box empty) gives the open folder, titled {title!r}")
    f = Fake({"status": "ok", "result": str(inside), "current": str(folder)})
    route(f)
    check(fn() == str(inside), f"{fn.__module__}.{fn.__name__}: from outside (folder named) gives that folder")
    route(Fake({"status": "cancel"}))
    check(fn() is None, f"{fn.__module__}.{fn.__name__}: a cancel is None")
    route(Fake({"status": "ok", "result": "", "current": ""}))
    try:
        fn()
        check(False, f"{fn.__module__}.{fn.__name__}: nothing usable raises NothingChosen")
    except FP.NothingChosen as e:
        check(str(e) == FP.NOTHING_WORDS, f"{fn.__module__}.{fn.__name__}: nothing usable raises NothingChosen with the plain sentence")

# the maker's main page route
dm.act = lambda *a, **k: None
dm.folder_answer = lambda got: {"folder": got, "found": 1, "used": 1, "message": "ok"}
route(Fake({"status": "ok", "result": "", "current": str(folder)}))
a = dm.pick_folder_answer()
check(a.get("folder") == str(folder), "/api/pick-folder from inside the folder (box empty): the folder is registered")
route(Fake({"status": "ok", "result": str(inside), "current": str(folder)}))
check(dm.pick_folder_answer().get("folder") == str(inside), "/api/pick-folder from outside (folder named): the folder is registered")
route(Fake({"status": "cancel"}))
check(dm.pick_folder_answer() == {"folder": None}, "/api/pick-folder: a cancel answers {'folder': None} with no message (silent)")
route(Fake({"status": "ok", "result": "", "current": ""}))
a = dm.pick_folder_answer()
check(a.get("folder") is None and a.get("message") == FP.NOTHING_WORDS, "/api/pick-folder: nothing usable answers no folder and the plain sentence")

# the AI card's folder choice
class FakeR:
    def listing(self, pid):
        return {"folders": [{"name": "clips"}]}

    class folders:  # noqa: N801
        saved = []

        @staticmethod
        def set(pid, name, got):
            FakeR.folders.saved.append((pid, name, got))


dm._runner = lambda: FakeR()
dm._run_project = lambda body: "pid"
route(Fake({"status": "ok", "result": "", "current": str(folder)}))
b = dm.request_folder_choose({"name": "clips"})
check(b.get("chosen") is True and FakeR.folders.saved and FakeR.folders.saved[-1][2] == str(folder), "AI card folder choice, from inside the folder (box empty): the open folder is kept")
route(Fake({"status": "cancel"}))
check(dm.request_folder_choose({"name": "clips"}) == {"chosen": False}, "AI card folder choice: a cancel is {'chosen': False}, silent")
route(Fake({"status": "ok", "result": "", "current": ""}))
try:
    dm.request_folder_choose({"name": "clips"})
    check(False, "AI card folder choice: nothing usable raises the plain sentence")
except dm.Problem as e:
    check(str(e) == FP.NOTHING_WORDS, "AI card folder choice: nothing usable says the plain sentence (the card shows it where it shows its other messages)")

# the data folder choice
class FakeD:
    folder = None

    def set_folder(self, p):
        FakeD.folder = p

    def view(self):
        return {"view": 1}


dm.downloads_obj = lambda: FakeD()
dm.STATE["work"] = TMP
route(Fake({"status": "ok", "result": "", "current": str(folder)}))
dm.downloads_post("folder", {})
check(FakeD.folder == folder and (TMP / "data-folder.txt").read_text(encoding="utf-8") == str(folder), "data folder, from inside the folder (box empty): the open folder is kept")
FakeD.folder = None
route(Fake({"status": "cancel"}))
check(dm.downloads_post("folder", {}) == {"view": 1} and FakeD.folder is None, "data folder: a cancel changes nothing and says nothing")
route(Fake({"status": "ok", "result": "", "current": ""}))
try:
    dm.downloads_post("folder", {})
    check(False, "data folder: nothing usable raises the plain sentence")
except dm.Problem as e:
    check(str(e) == FP.NOTHING_WORDS, "data folder: nothing usable says the plain sentence")

# the song page and the edit page
route(Fake({"status": "cancel"}))
check(ms.pick_folder() == {}, "song page: a cancel answers {} (as before)")
check(me.pick_image_folder() == {}, "pictures: a cancel answers {} (as before)")
route(Fake({"status": "ok", "result": "", "current": ""}))
for nm, fn in (("song page", ms.pick_folder), ("pictures", me.pick_image_folder)):
    try:
        fn()
        check(False, f"{nm}: nothing usable raises the plain sentence")
    except ms.Problem as e:
        check(str(e) == FP.NOTHING_WORDS, f"{nm}: nothing usable says the plain sentence (the page shows its Problem sentences)")
FP.run_com_dialog, FP.run_tk_dialog = real_com, real_tk
os.environ["RYAGRAM_NO_DIALOGS"] = "1"
FP.subprocess.run = lambda *a, **k: (_ for _ in ()).throw(AssertionError("started a process with RYAGRAM_NO_DIALOGS set"))
check(FP.run_com_dialog("x") is None and FP.run_tk_dialog("x") is None, "with RYAGRAM_NO_DIALOGS set neither real dialog starts any process (a check's own guard)")
del os.environ["RYAGRAM_NO_DIALOGS"]

# the real dialog functions' commands (recorded, never run)
cmds = []


def rec(cmd, *a, **k):
    cmds.append(cmd)
    import types
    return types.SimpleNamespace(returncode=0, stdout='{"status": "cancel"}\n', stderr="")


FP.subprocess.run = rec
FP.run_com_dialog("Choose a folder of videos")
FP.run_tk_dialog("Choose a folder of pictures")
FP.subprocess.run = guard_run
if sys.platform == "win32":
    check(len(cmds) == 2 and cmds[0][-2:] == ["--com", "Choose a folder of videos"] and cmds[0][2].endswith("ryagram_folder_pick.py"),
          "the COM dialog runs this module's own file with --com and the title, in its own process")
else:
    check(len(cmds) == 1, "off Windows no COM process is started")
tkcmd = cmds[-1]
check(tkcmd[1] == "-c" and tkcmd[3] == "Choose a folder of pictures" and "askdirectory(title=sys.argv[1]" in tkcmd[2], "the Tk fallback program takes the title as an argument and opens askdirectory")
try:
    compile(tkcmd[2], "<python -c>", "exec")
    check(True, "the Tk fallback program compiles")
except SyntaxError:
    check(False, "the Tk fallback program compiles")
compile((TOOLS / "ryagram_folder_pick.py").read_text(encoding="utf-8"), "ryagram_folder_pick.py", "exec")
check(True, "the dialog module compiles")

print("E. static")
bad = []
for p in sorted(TOOLS.rglob("*.py")):
    rel = p.relative_to(TOOLS).as_posix()
    if rel == "ryagram_folder_pick.py" or rel.startswith(("check-", "check_")) or "mutants" in rel or "/check" in rel or rel.startswith("e2e-ride"):
        continue
    t = p.read_text(encoding="utf-8", errors="replace")
    if re.search(r"askdirectory|FolderBrowser|IFileOpenDialog|IFileDialog|SHBrowseForFolder", t):
        bad.append(rel)
check(not bad, f"no other tools/ program makes a folder dialog (askdirectory, FolderBrowser, IFileOpenDialog): {bad}")
for fname, fnname in (("desktop_maker.py", "pick_folder_path"), ("maker_song.py", "pick_folder_dialog"), ("maker_edit.py", "pick_image_folder_dialog")):
    t = (TOOLS / fname).read_text(encoding="utf-8")
    m = re.search(r"def " + fnname + r"\(\) -> str \| None:(.*?)\n\n\n", t.replace("\r\n", "\n"), re.S)
    body = m.group(1) if m else ""
    check(bool(m) and "FP.pick_folder(" in body and "subprocess" not in body and "askdirectory" not in body, f"{fname}.{fnname} only calls the module")
    check("import ryagram_folder_pick as FP" in t, f"{fname} imports the module")
dmt = (TOOLS / "desktop_maker.py").read_text(encoding="utf-8")
check(dmt.count("except FP.NothingChosen") >= 3, "desktop_maker catches NothingChosen at its three folder choices")
check('self._json(200, pick_folder_answer())' in dmt, "the /api/pick-folder route answers with pick_folder_answer()")
check(re.search(r"if \(r\.folder\) \{[^\n]*\} else if \(r\.message\) \{ folderNotes\[s\.id\] = r\.message;", dmt) is not None, "the maker page shows the message where it shows the other folder messages")
check("ryagram_folder_pick.py" in mab.RUNTIME_TOOLS, "make_app_bundle.RUNTIME_TOOLS lists ryagram_folder_pick.py")
check("ryagram_folder_pick.py" in mab.shipped("", False)[0] and "ryagram_folder_pick.py" in mab.shipped("--song", False)[0], "the bundle always carries ryagram_folder_pick.py")

check(not TK_HITS0, "no other tools/ program makes a folder dialog: no picker reached tkinter in this test (it would have opened a window)")

print()
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
