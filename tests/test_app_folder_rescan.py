"""A chosen folder is read AGAIN when Plan or Build starts (FACES 12-07, Ryan's n1g3 walk: he added a 6th file to a folder the song page had counted as 5, and the page kept saying 5 until he chose the folder again).
Every place that takes a chosen folder re-scans it with the engine's own expand_folder (the call the picker makes), uses what is there at that moment, and says what changed since it was chosen in plain words:
  Using all 6 videos in TestVideos, 1 new since you chose it.     /     1 video that was in TestVideos is gone: 4 are used.     /     a folder over the engine's cap: the engine's own sentence.
A whole folder that is gone keeps today's refusal. Nothing changed: nothing extra is said (the page must not nag).

  A  the song page (tools/maker_song.py: Build is the plan; the page script is tools/maker-song/song.js + song-model.js, run under node)
  B  the compilation maker's folder slots (desktop_maker.precheck = Plan's check, start_job = Plan and Build; the page script's refreshNotes)
  C  the AI cards (request_plan / request_build for a compilation request, request_song_post plan / build for a song request)
  D  what is NOT re-read, on purpose: the data folder (a place to save to) and the pictures folder (turned into single picture ids at choosing)

Tiny INVENTED files in a temp folder and a FAKE engine whose expand_folder, Refused and parse_binds follow the real engine's contract and wording (tools/check-maker-song-wire.py fakes it the same way). Nothing is run
against the real engine or anybody's media. No dialog can open: the guard below, a picker stub on every site, and no real process is started.

    py -I -B tests/test_app_folder_rescan.py         (prints ok / FAIL lines, exits 1 on a failure)
"""
# ---- no real dialog, ever: a check that reaches a picker it did not stub FAILS here instead of opening a window on the desktop (FACES 12-07)
import os as _os0
import subprocess as _sp0
_os0.environ["RYAGRAM_NO_DIALOGS"] = "1"
_real_run0 = _sp0.run


def _no_dialog_run0(cmd, *a, **k):
    text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
    if "filedialog" in text or "askdirectory" in text or ("ryagram_folder_pick" in text and "--com" in text):
        raise AssertionError("a check tried to open a real file or folder dialog: stub every picker it can reach")
    return _real_run0(cmd, *a, **k)


_sp0.run = _no_dialog_run0
# ---- end guard
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
import desktop_maker as dm  # noqa: E402
import maker_song as ms  # noqa: E402
import ryagram_folder_pick as FP  # noqa: E402

ok = True


def check(c, w):
    global ok
    print(("  ok   " if c else "  FAIL ") + w)
    ok = ok and bool(c)


def no_picker(*a, **k):
    raise AssertionError("a real folder or file picker was reached")


FP.run_com_dialog = no_picker           # nothing in this test may reach a real dialog; every site below gets its own stub as well
FP.run_tk_dialog = no_picker
dm.pick_files = no_picker
ms.pick_audio_file = no_picker


# ------------------------------------------------------------------------------------------------ a fake engine with the real engine's contract (any depth, fixed order, a cap, the engine's own sentences)
class Refused(Exception):
    pass


class Bind(NamedTuple):
    path: Path
    start_ms: int | None = None
    end_ms: int | None = None
    from_folder: bool = False


class Binds(dict):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.folders = []


class FakeE:
    Refused = Refused
    cap = 300
    calls = []

    @classmethod
    def expand_folder(cls, slot, folder, limit=None, walk_cap=None):
        folder = Path(folder)
        cls.calls.append((slot, folder))
        limit = cls.cap if limit is None else limit
        found = sorted(((q.relative_to(folder).as_posix().lower(), q) for q in folder.rglob("*") if q.is_file() and q.suffix.lower() in (".mp4", ".mkv", ".mov")), key=lambda t: t[0])
        if not found:
            raise Refused(f"There are no videos in the folder \u201c{folder.name}\u201d (.mp4, .mkv, .mov).")
        used = found[:limit]
        n, m = len(found), len(used)
        msg = (f"Found {n:,} videos in \u201c{folder.name}\u201d; this run uses the first {m:,}, in alphabetical order." if n > m else f"Using all {n:,} video{'s' if n != 1 else ''} in \u201c{folder.name}\u201d.")
        return [Bind(q.resolve(), from_folder=True) for _k, q in used], {"slot": slot, "folder": folder.name, "found": n, "used": m, "message": msg, "pictures": 0, "audio": 0, "also": "", "unreadable_folders": []}

    @classmethod
    def parse_binds(cls, items):
        out = Binds()
        for item in items:
            slot, _sep, raw = str(item).partition("=")
            if Path(raw).is_dir():
                files, info = cls.expand_folder(slot, Path(raw))
                out.setdefault(slot, []).extend(files)
                out.folders.append(info)
                continue
            if not Path(raw).is_file():
                raise Refused(f"{Path(raw).name}: no such file")
            out.setdefault(slot, []).append(Bind(Path(raw).resolve()))
        return out


TMP = Path(tempfile.mkdtemp(prefix="folderrescan-"))
MEDIA = TMP / "media"
MEDIA.mkdir()
dm.STATE["E"] = FakeE
dm.STATE["work"] = TMP / "work"
dm.STATE["out"] = TMP / "films"
dm.STATE["work"].mkdir()
dm.STATE["attempts"] = {}
dm.STATE["R"] = types.SimpleNamespace(validate_recipe=lambda rec: None, parse_recipe=lambda raw: {"name": "t", "slots": [{"id": "clips", "label": "Clips", "multiple": True}], "find": {"text": "x"}})      # stand-in recipe checks


def mk(folder: Path, names):
    for n in names:
        p = folder / n
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"not a real video, just a name")


def folder_with(name, n=5):
    d = MEDIA / name
    if d.exists():
        shutil.rmtree(d)
    mk(d, [f"a{i}.mp4" for i in range(1, n)] + ["sub/z1.mp4"])         # n videos, one of them a level down
    return d


FILES5 = ["a1.mp4", "a2.mp4", "a3.mp4", "a4.mp4", "sub/z1.mp4"]

# ================================================================================================= A. the song page
print("A. the song page: Build re-reads every chosen folder")
ms.attach(dm)
dm.STATE["song_on"] = True
ms.S()["track"] = MEDIA / "my-song.wav"
mk(MEDIA, ["my-song.wav"])
picked = {"p": None}
ms.pick_folder_dialog = lambda: picked["p"]
runs = []


def fake_run(args, what):
    runs.append(list(args))
    return 0, json.dumps({"ok": True, "plan_id": "0123456789abcdef", "view": {"lines": []}}), ""


ms._run = fake_run
ms._door_problems = lambda: []
dm.default_model = lambda *a, **k: "base"


def choose(name, n=5):
    d = folder_with(name, n)
    picked["p"] = str(d)
    return d, ms.pick_folder()


def req_of(name, r):
    return {"lines": ["la la la"], "videos": r["videos"], "folders": [{"name": name}], "track": {"file_name": "my-song.wav"}}


def build(req):
    try:
        return ms.build(req), None
    except ms.Problem as e:
        return None, str(e)


d, r = choose("TestVideos")
check(r["folder"] == {"name": "TestVideos", "found": 5, "used": 5} and [v["file_name"] for v in r["videos"]] == ["TestVideos/" + f for f in FILES5], "song page: a folder of 5 is chosen and counted as 5 (as before)")
req = req_of("TestVideos", r)
FakeE.calls.clear()
ans, err = build(req)
check(err is None and any(c[1] == d for c in FakeE.calls), "song page Build: the folder is read again by the engine's own expand_folder (the picker's call)")
check(ans is not None and "refreshed" not in ans and set(ans) == {"plan"}, "song page Build: nothing changed says nothing extra (no refreshed answer)")

mk(d, ["a5.mp4"])                                         # the n1g3 case: a 6th file is added after the folder was chosen
ans, err = build(req)
ref = (ans or {}).get("refreshed") or [{}]
check(err is None and ref[0].get("note") == "Using all 6 videos in TestVideos, 1 new since you chose it.", f"song page Build: a 6th file says 6 videos and 1 new since you chose it ({ref[0].get('note')!r})")
check(ref[0].get("found") == 6 and ref[0].get("used") == 6 and [v["file_name"] for v in ref[0].get("videos", [])] == ["TestVideos/a1.mp4", "TestVideos/a2.mp4", "TestVideos/a3.mp4", "TestVideos/a4.mp4", "TestVideos/a5.mp4", "TestVideos/sub/z1.mp4"], "song page Build: the refreshed answer carries the new count and all 6 names")
args = runs[-1]
check(args.count("--bind") >= 2 and f"footage-1={ms.S()['folders']['TestVideos']}" in args and not any(a.endswith(".mp4") for a in args), "song page Build: the engine is given the whole folder, not the old list of files")
ans, err = build(req)
check(err is None and ((ans or {}).get("refreshed") or [{}])[0].get("note") == "Using all 6 videos in TestVideos, 1 new since you chose it.", "song page Build: the sentence stays true on the next Build (still 1 new since you chose it)")
picked["p"] = str(d)
r2 = ms.pick_folder()
ans, err = build(req_of("TestVideos", r2))
check(r2["folder"]["found"] == 6 and err is None and "refreshed" not in ans, "song page Build: choosing the folder again starts from what it holds now (no sentence)")

d, r = choose("gonevid")
req = req_of("gonevid", r)
(d / "a2.mp4").unlink()
ans, err = build(req)
ref = (ans or {}).get("refreshed") or [{}]
check(err is None, f"song page Build: a video the page still lists that is gone is not refused any more ({err!r})")
check(ref[0].get("note") == "1 video that was in gonevid is gone: 4 are used.", f"song page Build: a video that is gone says it is gone and 4 are used ({ref[0].get('note')!r})")
check(ref[0].get("found") == 4 and ref[0].get("used") == 4 and len(ref[0].get("videos", [])) == 4, "song page Build: the gone video leaves the refreshed list (4 names)")
(d / "a3.mp4").unlink()
ans, err = build(req)
check(((ans or {}).get("refreshed") or [{}])[0].get("note") == "2 videos that were in gonevid are gone: 3 are used.", "song page Build: two gone are said in the plural")

d, r = choose("both")
req = req_of("both", r)
mk(d, ["b1.mp4", "b2.mp4"])
(d / "a1.mp4").unlink()
ans, err = build(req)
check(((ans or {}).get("refreshed") or [{}])[0].get("note") == "Using all 6 videos in both, 2 new since you chose it, and 1 that was there is gone.", f"song page Build: new and gone together are both said ({((ans or {}).get('refreshed') or [{}])[0].get('note')!r})")

d, r = choose("vanish")
req = req_of("vanish", r)
shutil.rmtree(d)
ans, err = build(req)
check(ans is None and err == "vanish/a1.mp4 is no longer where it was. Choose your videos again.", f"song page Build: a whole folder that is gone keeps today's refusal sentence ({err!r})")
ms.S()["videos"]["loose.mp4"] = MEDIA / "my-song.wav"
ans, err = build({**req, "videos": [{"file_name": "loose.mp4"}]})
check(ans is None and err == "The folder vanish is no longer where it was. Choose it again.", f"song page Build: a whole folder that is gone, listed only as a folder, keeps the folder sentence ({err!r})")

d, r = choose("emptied")
req = req_of("emptied", r)
for p in list(d.rglob("*.mp4")):
    p.unlink()
ans, err = build(req)
check(ans is None and err is not None and "no videos in the folder" in err and "emptied" in err, f"song page Build: a folder that is empty now is refused in the engine's words ({err!r})")

FakeE.cap = 3
d, r = choose("bigfolder")
req = req_of("bigfolder", r)
check(r["folder"] == {"name": "bigfolder", "found": 5, "used": 3}, "song page: over the cap the picker says found 5, uses 3 (the engine's cap)")
ans, err = build(req)
check(err is None and "refreshed" not in ans, "song page Build: over the cap and nothing changed says nothing")
mk(d, ["a0.mp4"])
want = FakeE.expand_folder("x", d)[1]["message"]
ans, err = build(req)
note = ((ans or {}).get("refreshed") or [{}])[0].get("note", "")
check(note == want + " It had 5 when you chose it." and "uses the first 3" in note and "new since" not in note and "Using all" not in note, f"song page Build: a folder over the engine's cap says the engine's own words, not a count that is wrong ({note!r})")
for nm in ("a0", "a1", "a2", "a3"):
    (d / (nm + ".mp4")).unlink()
ans, err = build(req)
note = ((ans or {}).get("refreshed") or [{}])[0].get("note", "")
check(note == "Using all 2 videos in bigfolder; it had 5 when you chose it.", f"song page Build: a folder that was over the cap and is under it now says how many it had ({note!r})")
FakeE.cap = 300

# the page script, run under node: what the page does with the refreshed answer
print("A2. the song page script (node)")
NODE_JS = r"""
const fs = require('fs');
const M = require(process.argv[2]);
const out = {};
const S = { folders: [{ name: 'TestVideos', found: 5, used: 5 }, { name: 'other', found: 2, used: 2 }], videos: [{ file_name: 'TestVideos/a1.mp4', folder: 'TestVideos' }, { file_name: 'other/o1.mp4', folder: 'other' }, { file_name: 'loose.mp4' }] };
out.before = M.folderNote(S.folders[0]);
const refreshed = [{ name: 'TestVideos', found: 6, used: 6, note: 'Using all 6 videos in TestVideos, 1 new since you chose it.', videos: [1, 2, 3, 4, 5, 6].map(i => ({ file_name: 'TestVideos/a' + i + '.mp4' })) }];
out.notes = M.applyRefreshed(S, refreshed);
out.folder = S.folders[0];
out.other = S.folders[1];
out.shown = M.folderNote(S.folders[0]);
out.videos = S.videos.map(v => v.file_name);
out.folderOf = S.videos.filter(v => v.folder === 'TestVideos').length;
const S2 = JSON.parse(JSON.stringify(S));
out.none = M.applyRefreshed(S2, undefined).length + M.applyRefreshed(S2, []).length;
out.same = JSON.stringify(S2) === JSON.stringify(S);
const S3 = JSON.parse(JSON.stringify(S));
const bad = [{ name: 'ghost', found: 1, used: 1, note: 'x', videos: [{ file_name: 'ghost/a.mp4' }] }, { name: 'TestVideos', found: 6, used: 6, note: 'y', videos: 'no' }, { name: 'TestVideos', found: 2, used: 9, note: 'z', videos: [{ file_name: 'TestVideos/a.mp4' }] }, { name: 'TestVideos', found: 6, used: 6, note: 'w', videos: [{ file_name: 'C:/x/a.mp4' }] }, null, 7];
out.bad = M.applyRefreshed(S3, bad).length;
out.badSame = JSON.stringify(S3) === JSON.stringify(S);
out.plain = M.folderNote(M.normalizeFolder({ name: 'TestVideos', found: 6, used: 6 }));
out.capped = M.folderNote(M.normalizeFolder({ name: 'big', found: 1240, used: 300 }));
console.log(JSON.stringify(out));
"""
js = TMP / "page-check.js"
js.write_text(NODE_JS, encoding="utf-8")
pr = subprocess.run(["node", str(js), (TOOLS / "maker-song" / "song-model.js").as_posix()], capture_output=True, text=True, encoding="utf-8", timeout=60)
try:
    J = json.loads(pr.stdout.strip().splitlines()[-1])
except (ValueError, IndexError):
    J = {}
    print(pr.stdout[-300:], pr.stderr[-300:])
check(J.get("before") == "Using all 5 videos in TestVideos.", "song page script: before a refresh the folder says what it said when chosen")
check(J.get("notes") == ["Using all 6 videos in TestVideos, 1 new since you chose it."], "song page script: applyRefreshed gives back the sentence to say")
check(J.get("folder") == {"name": "TestVideos", "found": 6, "used": 6, "note": "Using all 6 videos in TestVideos, 1 new since you chose it."} and J.get("other") == {"name": "other", "found": 2, "used": 2}, "song page script: the refreshed folder takes the new count, another folder is left alone")
check(J.get("shown") == "Using all 6 videos in TestVideos, 1 new since you chose it." and J.get("plain") == "Using all 6 videos in TestVideos." and J.get("capped") == "Found 1,240 videos in big; this run uses 300.", "song page script: the folder row shows the refreshed sentence; a folder with no refresh shows the old words")
check(J.get("folderOf") == 6 and "loose.mp4" in (J.get("videos") or []) and "other/o1.mp4" in (J.get("videos") or []), "song page script: the folder's 6 names replace its old list; other videos stay")
check(J.get("none") == 0 and J.get("same") is True, "song page script: no refreshed answer changes nothing")
check(J.get("bad") == 0 and J.get("badSame") is True, "song page script: a refreshed answer it cannot read (unknown folder, no list, bad counts, a full path) changes nothing")
sj = (TOOLS / "maker-song" / "song.js").read_text(encoding="utf-8")
check("M.applyRefreshed(S, r.refreshed)" in sj and re.search(r"say\(\(noted\.length \? noted\.join\(' '\) \+ ' ' : ''\) \+ 'Your song is built", sj) is not None, "song page script: Build applies the refreshed folders and says their sentences")

# ================================================================================================= B. the compilation maker's folder slots
print("B. the compilation maker's folder slots: Plan's check and Plan/Build re-read every chosen folder")
dm.recipe_bytes = lambda body: b"{}"
dm.offered_models = lambda: ("base",)
dm.faster_whisper_missing = lambda: False
dm._listen_seconds = lambda b: 2.0
dm.blur_refusal = lambda: ""
dm.clip_room_problem = lambda: None
dm.recipe_file_for = lambda body: TMP / "recipe.json"
dm.shutil.which = lambda n: "ffmpeg"
os_env = __import__("os").environ
os_env.pop("RYAGRAM_MODEL_DIR", None)


class FakeProc:
    started = []

    def __init__(self, cmd, *a, **k):
        FakeProc.started.append(list(cmd))
        self.stdout, self.stderr, self.pid = io.StringIO(""), io.StringIO(""), 0

    def poll(self):
        return 0


real_popen = dm.subprocess.Popen
dm.subprocess.Popen = FakeProc


def slot_folder(name, n=5):
    d = folder_with(name, n)
    a = dm.folder_answer(str(d))
    return d, a, {"recipe": "x", "binds": {"clips": [str(d)]}, "model": "base"}


d, a, body = slot_folder("slotclips")
check(a["found"] == 5 and a["used"] == 5 and a["message"] == "Using all 5 videos in \u201cslotclips\u201d.", "maker slot: choosing a folder counts it (the engine's own sentence, as before)")
FakeE.calls.clear()
pc = dm.precheck(body)
check(any(c[1] == d for c in FakeE.calls), "maker slot Plan: the folder is read again (the check asks the engine, as before)")
check("refreshed" not in pc, "maker slot Plan: nothing changed adds no refreshed answer")
mk(d, ["a5.mp4"])
pc = dm.precheck(body)
ref = pc.get("refreshed") or [{}]
check(ref[0].get("note") == "Using all 6 videos in slotclips, 1 new since you chose it." and ref[0].get("slot") == "clips" and ref[0].get("found") == 6 and ref[0].get("used") == 6, f"maker slot Plan: a 6th file says 6 videos and 1 new since you chose it ({ref[0].get('note')!r})")
check(pc["bind_count"] == 6 and pc["slots"][0]["files"][0]["name"].startswith("slotclips (a folder: 6 videos)"), "maker slot Plan: the plan itself lists 6 videos")
dm.STATE["planned"] = dm._plan_key(body)
ans = dm.start_job("build", body)
check((ans.get("refreshed") or [{}])[0].get("note") == "Using all 6 videos in slotclips, 1 new since you chose it." and {"id", "kind", "film"} <= set(ans), f"maker slot Build: the start answer carries the same sentence ({ans!r})")
dm.STATE["job"] = None
ans = dm.start_job("plan", body)
check((ans.get("refreshed") or [{}])[0].get("note") == "Using all 6 videos in slotclips, 1 new since you chose it.", "maker slot Plan: the start answer carries the same sentence")
dm.STATE["job"] = None
check(any(a2.startswith("clips=") and a2.endswith("slotclips") for cmd in FakeProc.started for a2 in cmd), "maker slot Build: the engine is handed the folder itself (it reads it again)")
dm.subprocess.Popen = real_popen                                   # (a fake Popen only for the two start_job calls above)

d, a, body = slot_folder("slotgone")
(d / "a2.mp4").unlink()
pc = dm.precheck(body)
check(((pc.get("refreshed") or [{}])[0]).get("note") == "1 video that was in slotgone is gone: 4 are used." and pc["bind_count"] == 4, "maker slot Plan: a video that is gone says it is gone and 4 are used")
mk(d, ["n1.mp4", "n2.mp4"])
pc = dm.precheck(body)
check(((pc.get("refreshed") or [{}])[0]).get("note") == "Using all 6 videos in slotgone, 2 new since you chose it, and 1 that was there is gone.", "maker slot Plan: new and gone together are both said")

d, a, body = slot_folder("slotvanish")
shutil.rmtree(d)
pc = dm.precheck(body)
check("refreshed" not in pc and "slotvanish: no such file" in pc["problems"], f"maker slot Plan: a whole folder that is gone keeps the engine's refusal ({pc['problems']})")

FakeE.cap = 3
d, a, body = slot_folder("slotbig")
check(a["found"] == 5 and a["used"] == 3, "maker slot: over the cap the picker says found 5, uses 3")
check("refreshed" not in dm.precheck(body), "maker slot Plan: over the cap and nothing changed says nothing")
mk(d, ["a0.mp4"])
want = FakeE.expand_folder("x", d)[1]["message"]
note = (dm.precheck(body).get("refreshed") or [{}])[0].get("note", "")
check(note == want + " It had 5 when you chose it." and "uses the first 3" in note, f"maker slot Plan: a folder over the engine's cap says the engine's own words ({note!r})")
FakeE.cap = 300

mj = dm.maker_js()
check("refreshNotes(c.refreshed);" in mj and "const bo = await api('/api/build', rb); refreshNotes(bo.refreshed);" in mj, "maker page script: Plan and Build show the refreshed sentence under the slot")
line = next((ln for ln in mj.splitlines() if ln.strip().startswith("const refreshNotes = ")), "")
NODE2 = r"""
const vm = require('vm');
const line = process.argv[2];
let drawn = 0;
const ctx = { folderNotes: { clips: 'old words' }, drawSlots: () => { drawn++; } };
vm.runInNewContext(line + '\nthis.refreshNotes = refreshNotes;', ctx);
const out = {};
out.n1 = ctx.refreshNotes([{ slot: 'clips', note: 'Using all 6 videos in X, 1 new since you chose it.' }]);
out.after = ctx.folderNotes.clips; out.drawn1 = drawn;
out.n2 = ctx.refreshNotes(undefined) + ctx.refreshNotes([]) + ctx.refreshNotes([{ slot: 'clips', note: '' }, null, { note: 'x' }]);
out.same = ctx.folderNotes.clips; out.drawn2 = drawn;
ctx.refreshNotes([{ slot: 'clips', note: 'A.' }, { slot: 'clips', note: 'B.' }]);
out.two = ctx.folderNotes.clips;
console.log(JSON.stringify(out));
"""
js2 = TMP / "page-check2.js"
js2.write_text(NODE2, encoding="utf-8")
pr = subprocess.run(["node", str(js2), line], capture_output=True, text=True, encoding="utf-8", timeout=60)
try:
    J2 = json.loads(pr.stdout.strip().splitlines()[-1])
except (ValueError, IndexError):
    J2 = {}
    print(pr.stdout[-300:], pr.stderr[-300:])
check(J2.get("n1") == 1 and J2.get("after") == "Using all 6 videos in X, 1 new since you chose it." and J2.get("drawn1") == 1, "maker page script: refreshNotes puts the sentence in the slot's note and draws the slots")
check(J2.get("n2") == 0 and J2.get("same") == J2.get("after") and J2.get("drawn2") == 1, "maker page script: nothing to say changes nothing and draws nothing")
check(J2.get("two") == "A. B.", "maker page script: two folders in one slot are both said")

# ================================================================================================= C. the AI cards
print("C. the AI cards: Plan and Build on a request read its chosen folders again")


class FakeR:
    def __init__(self):
        self.path = None
        self.calls = []
        outer = self

        class folders:  # noqa: N801
            @staticmethod
            def get(pid):
                return {"clips": outer.path} if outer.path else {}

        self.folders = folders

    def listing(self, pid):
        return {"folders": [{"name": "clips"}]}

    def plan(self, pid, model="base"):
        self.calls.append("plan")
        return {"started": True}

    def build(self, pid):
        self.calls.append("build")
        return {"started": True}


R = FakeR()
dm.STATE["runner"] = R
dm._runner = lambda: R
dm._song_runner = lambda: R
dm._run_project = lambda body: "pid"
dm._request_may_start = lambda r: None
dm._song_may_start = lambda: None
dm._request_model_problem = lambda m: ""
BODY = {"project_id": "pid"}

card = folder_with("cardclips")
R.path = str(card)
dm.pick_folder_path = no_picker
dm.folder_answer(str(card))                                       # choosing the folder (request_folder_choose is covered by tests/test_app_folder_pick.py) records what it held through this same call
check(dm.request_plan(BODY) == {"started": True} and dm.request_build(BODY) == {"started": True} and dm.request_song_post("plan", BODY) == {"started": True} and dm.request_song_post("build", BODY) == {"started": True}, "AI cards: nothing changed adds no refreshed answer (the answers are as before)")
mk(card, ["a5.mp4"])
want = "Using all 6 videos in cardclips, 1 new since you chose it."
for label, fn in (("AI card Plan", lambda: dm.request_plan(BODY)), ("AI card Build", lambda: dm.request_build(BODY)), ("song card Plan", lambda: dm.request_song_post("plan", BODY)), ("song card Build", lambda: dm.request_song_post("build", BODY))):
    a = fn()
    rr = (a.get("refreshed") or [{}])[0]
    check(a.get("started") is True and rr.get("note") == want and rr.get("name") == "clips" and rr.get("used") == 6, f"{label}: a 6th file says 6 videos and 1 new since you chose it, by the request's folder name ({rr.get('note')!r})")
(card / "a1.mp4").unlink()
mk(card, ["a6.mp4"])
(card / "a2.mp4").unlink()
note = ((dm.request_plan(BODY).get("refreshed") or [{}])[0]).get("note")
check(note == "Using all 5 videos in cardclips, 2 new since you chose it, and 2 that were there are gone.", f"AI card Plan: new and gone together are both said ({note!r})")
for nm in ("a3", "a4", "a5"):
    (card / (nm + ".mp4")).unlink()
note = ((dm.request_plan(BODY).get("refreshed") or [{}])[0]).get("note")
check(note == "Using all 2 videos in cardclips, 1 new since you chose it, and 4 that were there are gone.", f"AI card Plan: what is gone is said ({note!r})")
shutil.rmtree(card)
check(dm.request_plan(BODY) == {"started": True} and dm.request_build(BODY) == {"started": True}, "AI card: a whole folder that is gone adds nothing here (the run keeps its own refusal sentence)")
FakeE.cap = 3
card = folder_with("cardbig")
R.path = str(card)
dm.folder_answer(str(card))
check("refreshed" not in dm.request_plan(BODY), "AI card Plan: over the cap and nothing changed says nothing")
mk(card, ["a0.mp4"])
want_msg = FakeE.expand_folder("x", card)[1]["message"]
note = ((dm.request_plan(BODY).get("refreshed") or [{}])[0]).get("note", "")
check(note == want_msg + " It had 5 when you chose it.", f"AI card Plan: a folder over the engine's cap says the engine's own words ({note!r})")
FakeE.cap = 300
dmt = (TOOLS / "desktop_maker.py").read_text(encoding="utf-8")
check("const refreshSaid = a => { if (a && a.refreshed && a.refreshed.length) msg.textContent = a.refreshed.map(f => f.note).join(' '); return a; };" in dmt
      and "try { await api('/api/request-plan', { project_id: x.project_id }).then(refreshSaid); }" in dmt and "try { await api('/api/request-build', { project_id: x.project_id }).then(refreshSaid); }" in dmt, "AI card page script: Plan and Build show the refreshed sentence where the card shows its other messages")
check("const a = await api(path, { project_id: x.project_id, ...(extra || {}) }); if (a && a.refreshed && a.refreshed.length) msg.textContent = a.refreshed.map(f => f.note).join(' '); return a;" in dmt
      and "await act('/api/request-song-plan'); draw();" in dmt and "await act('/api/request-song-build'); draw();" in dmt, "song card page script: Plan and Build show the refreshed sentence where the card shows its other messages")

# ================================================================================================= D. what is not re-read, and the rest
print("D. the shared words, the data folder, the bundle")
for label, text in (("the maker page script", dm.maker_js()), ("the song page script", sj), ("the song page model", (TOOLS / "maker-song" / "song-model.js").read_text(encoding="utf-8"))):
    jf = TMP / (re.sub(r"\W+", "-", label) + ".js")
    jf.write_text(text, encoding="utf-8")
    cp = subprocess.run(["node", "--check", str(jf)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    check(cp.returncode == 0, f"page scripts compile (node --check): {label} {cp.stderr.strip()[:200] if cp.returncode else ''}")
st = lambda names, found=None, used=None: {"found": len(names) if found is None else found, "used": len(names) if used is None else used, "names": names, "message": "m"}   # noqa: E731
check(FP.rescan_note("X", st(["a", "b"]), st(["a", "b"])) == "", "the words: nothing changed is an empty sentence")
check(FP.rescan_note("X", None, st(["a"])) == "" and FP.rescan_note("X", st(["a"]), None) == "", "the words: no earlier count, nothing to compare")
check(FP.rescan_note("X", st(["a"]), st(["a", "b"])) == "Using all 2 videos in X, 1 new since you chose it.", "the words: one new")
check(FP.rescan_note("X", st(["a", "b"]), st(["a"])) == "1 video that was in X is gone: 1 is used.", "the words: one gone, one left")
check(FP.rescan_note("X", st(["a", "b", "c"]), st(["a", "b", "c", "d", "e"])) == "Using all 5 videos in X, 2 new since you chose it.", "the words: two new")
check(FP.rescan_note("X", st(["a"] * 1), st(["b"])) == "Using all 1 video in X, 1 new since you chose it, and 1 that was there is gone.", "the words: one swapped for another says both")
check(all(ord(ch) < 128 for ch in FP.rescan_note("X", st(["a"]), st(["a", "b", "c"]))) and "@" not in FP.rescan_note("X", st(["a", "b"]), st(["a"])), "the words are ASCII with no at sign")
src = (TOOLS / "desktop_maker.py").read_text(encoding="utf-8")
m = re.search(r"def downloads_post\(.*?\n\n\n", src.replace("\r\n", "\n"), re.S)
check(m is not None and "expand_folder" not in m.group(0), "data folder: it is a place to save to, never read for a count, so it has nothing to re-scan")
mep = (TOOLS / "maker_edit.py").read_text(encoding="utf-8")
check("S()[\"images\"][iid] = q.resolve()" in mep, "pictures folder: its files become single picture ids when it is chosen, and only those ids reach a film, so a new file is never used silently")
sys.path.insert(0, str(TOOLS))
import make_app_bundle as mab  # noqa: E402
check("ryagram_folder_pick.py" in mab.RUNTIME_TOOLS and "ryagram_folder_pick.py" in mab.shipped("", False)[0], "bundle: the one module the new words live in already travels in the app (RUNTIME_TOOLS needs no change)")

dm.subprocess.Popen = real_popen
print()
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
