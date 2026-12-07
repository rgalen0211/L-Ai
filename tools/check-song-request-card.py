"""The card for a SONG request your AI saved (FACES 12-06; contract CONNECT-SONG-REQUEST-APP-CONTRACT-1206): tools/ryagram_song_requests.py, its routes and card in the desktop maker, against a STAND-IN
engine (a tiny `ryagram.local` that writes a log of every command it is given). No network, no real song, no real videos, no speech model. Part A-I run the runner on its own; part J runs the real maker
and the real card in Chrome (playwright), the way check-maker-newreq-chrome.py does.

    py -I -B tools/check-song-request-card.py <a Ryagram folder that has ryagram/local (a kit folder or a checkout)> <scratch base folder on D:>

Every rule has a case that FAILS if the rule is removed (tools/check-song-request-card-mutants.py plants each fault on a scratch copy)."""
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
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
ENGINE = Path(sys.argv[1]).resolve()
BASE = Path(sys.argv[2])
FAILED = []
PID = "11111111-2222-3333-4444-555555555555"
SHA = "b" * 64
PHRASE = "hello moon"

STAND_IN = r"""import sys, json, hashlib
from pathlib import Path
a = sys.argv[1:]
LOG = Path(__file__).resolve().parents[3] / "engine-calls.jsonl"
cmd = a[0]
rest = a[1:]
req = Path(rest[rest.index("--") + 1]) if "--" in rest else None
opts = [x for x in rest[:rest.index("--")]] if "--" in rest else rest
def opt(name):
    for x in opts:
        if x.startswith(name + "="):
            return x.split("=", 1)[1]
    return None
folders = sorted(x.split("=", 1)[1] for x in opts if x.startswith("--folder="))
song = opt("--song")
request = json.loads(req.read_text(encoding="utf-8")) if req else {}
def pid_for():
    return hashlib.sha256(json.dumps([request.get("phrase"), Path(song).read_bytes().hex(), folders]).encode()).hexdigest()[:16]
entry = {"cmd": cmd, "argv": a, "song": song, "approve": opt("--approve-plan"), "request": request}
def log():
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
stem = Path(song).stem if song else ""
if cmd == "song-plan-request":
    if stem.startswith("refuse"):
        entry["rc"] = 2; log(); print("refused: Choose a song as a sound file.", file=sys.stderr); sys.exit(2)
    if stem.startswith("bug"):
        entry["rc"] = 4; log(); print("blocked: a network attempt was made", file=sys.stderr); sys.exit(4)
    ok = not stem.startswith("cannot")
    plan = {"schema": "ryagram.request-song-plan/0", "built": False, "can_build": ok, "plan_id": pid_for() if ok else None, "clips": 3 if ok else 0, "seconds_estimate": 12.5 if ok else 0,
            "gaps": ["moon"] if ok else ["hello", "moon"], "complete": False, "near_words": 0, "estimated_words": 0, "folders": [], "notes": ["Pictures, texts and cards are not drawn into song films."],
            "says": "The song can be sung from your files: 3 clip(s), about 12.5 seconds. These words have no clip and will be left out: moon. Press Build in the Ryagram app to make it." if ok else "The song cannot be sung from these files: no film can be made. Words with no clip: hello, moon."}
    Path(opt("--out")).write_text(json.dumps(plan), encoding="utf-8")
    entry["plan_id"] = plan["plan_id"]; entry["rc"] = 0 if ok else 3; log(); sys.exit(0 if ok else 3)
if cmd == "song-build-request":
    got = opt("--approve-plan")
    if not got or got != pid_for():
        entry["rc"] = 2; log(); print("refused: A song is built only for the plan you were shown.", file=sys.stderr); sys.exit(2)
    films = Path(opt("--films-dir")); films.mkdir(parents=True, exist_ok=True)
    (films / "song-from-request-12345678.mp4").write_bytes(b"film")
    entry["rc"] = 0; log()
    print("built song-from-request-12345678.mp4 (12.5 s) from 3 clip(s); receipt beside it"); sys.exit(0)
entry["rc"] = 9; log(); sys.exit(9)
"""


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILED.append(what)


import ryagram_requests as RQ  # noqa: E402
import ryagram_song_requests as SR  # noqa: E402


def row(**kw):
    req = {"schema": "ryagram.compilation-request/0", "phrase": PHRASE, "search": "every", "mode": "song", "song": True, "folders": ["Clips", "More"], "song_file": "C:/Users/x/evil.mp3", **kw}
    return {"project_id": PID, "title": "Moon song", "request": req, "sha256": SHA, "updated_at": "2026-12-06T10:00:00Z"}


class FakeAirq:
    """The AI's saved request, as the runner asks for it. It records what it was asked: the song card asks the site only 'is this request still current' (recheck), nothing else."""

    def __init__(self, r=None):
        self.r = r or row()
        self.calls = []
        self.seen = "current"

    def request_for(self, pid):
        self.calls.append("request_for")
        return ({**self.r["request"], "folders": list(self.r["request"]["folders"])}, self.r["sha256"]) if pid == self.r["project_id"] else None

    def recheck(self, pid, sha):
        self.calls.append("recheck")
        return self.seen

    def status(self, force=False):
        return {"on": True, "requests": [RQ._clean(self.r)], "message": ""}

    def folders_dropped(self, pid):
        return False

    def folders_over_cap(self, pid):
        return False


tmp = Path(tempfile.mkdtemp(prefix="ZZTsongcard-", dir=str(BASE)))
srv = None
try:
    eng = tmp / "stand-in" / "engine"
    (eng / "ryagram" / "local").mkdir(parents=True)
    (eng / "ryagram" / "__init__.py").write_text("", encoding="utf-8")
    (eng / "ryagram" / "local" / "__init__.py").write_text("", encoding="utf-8")
    (eng / "ryagram" / "local" / "__main__.py").write_text(STAND_IN, encoding="utf-8")
    LOG = eng.parent / "engine-calls.jsonl"
    songs = tmp / "songs"
    songs.mkdir()
    for n, b in (("ok.mp3", b"x1"), ("other.mp3", b"x2"), ("cannot-me.mp3", b"x3"), ("refuse-me.mp3", b"x4"), ("bug-me.mp3", b"x5"), ("notes.txt", b"hi")):
        (songs / n).write_bytes(b)
    d1, d2, d3 = tmp / "Videos A", tmp / "Videos B", tmp / "Videos C"
    for d in (d1, d2, d3):
        d.mkdir()
        (d / "clip.mp4").write_bytes(b"not really a video")

    def calls():
        return [json.loads(x) for x in LOG.read_text(encoding="utf-8").splitlines()] if LOG.is_file() else []

    def fresh(name, airq=None):
        w = tmp / name
        films = w / "films"
        LOG.unlink(missing_ok=True)          # each section reads only its own commands
        a = airq or FakeAirq()
        fm = RQ.FolderMap(w / "folders.json")
        return SR.SongRunner(a, fm, engine_dir=eng, work_dir=w / "work", out_dir=films, poll_s=0.05), a, fm, films

    def ready(r, fm, song="ok.mp3"):
        fm.set(PID, "Clips", d1)
        fm.set(PID, "More", d2)
        r.set_song(PID, songs / song)
        r.set_rights(PID, True)

    def refused(fn, *a):
        try:
            fn(*a)
        except SR.SongRefused as e:
            return str(e)
        return None

    print("A. a song request is told apart, and says so on the page's list")
    check(RQ._clean(row())["song"] is True, "song: true is marked as a song request")
    old = row()
    old["request"].pop("song")
    check(RQ._clean(old).get("song") is True, "an old row with mode song is marked too")
    plain = row(song=False, mode="phrase")
    plain["request"].pop("song")
    check("song" not in RQ._clean(plain), "a plain compilation request is not marked: its card and its flow are as before")

    print("B. the card before any choice: the phrase only as quoted text; nothing is run")
    r, a, fm, films = fresh("b")
    v = r.view(PID)
    check(v["song"] is True and v["line"] == "\u201c" + PHRASE + "\u201d", "the AI's phrase is shown as quoted text")
    ev = SR.quoted("a <b>big</b> line")
    check("<" not in ev and ">" not in ev and ev.startswith("“") and ev.endswith("”"), "markup is cut out of the quoted line and it stays quoted")
    check(v["state"] == "needs" and not v["song_chosen"] and v["song_name"] == "" and not v["can_plan"] and not v["can_build"], "no song is chosen for the person: the card asks for one")
    check([f["name"] for f in v["folders"]] == ["Clips", "More"] and not any(f["chosen"] for f in v["folders"]), "each folder NAME of the request is listed, none chosen")
    check("evil" not in json.dumps(v) and "C:" not in json.dumps(v), "a song file named in the request is not shown or used")
    check(r.view("22222222-2222-3333-4444-555555555555") == {"song": False}, "a request that is not on the list is not a song card")
    pl = FakeAirq(row(song=False, mode="phrase"))
    r2, _, _, _ = fresh("b2", pl)
    check(r2.view(PID) == {"song": False} and refused(r2.plan, PID) == SR.W_NOT_SONG, "a plain compilation request is never planned by the song runner")
    check(calls() == [], "reading the card ran no engine command")

    print("C. See the plan: choices first, then the plan command only (no film, no build)")
    r, a, fm, films = fresh("c")
    check(refused(r.plan, PID) == SR.W_NEED_FOLDERS, "no folders chosen: said in words, nothing run")
    fm.set(PID, "Clips", d1)
    check(refused(r.plan, PID) == SR.W_NEED_FOLDERS, "one folder missing: said in words")
    fm.set(PID, "More", d2)
    check(refused(r.plan, PID) == SR.W_NEED_SONG, "no song: said in words (the request's song_file is never used)")
    check(refused(r.set_song, PID, songs / "notes.txt") == SR.W_NOT_SOUND and refused(r.set_song, PID, songs / "nope.mp3") == SR.W_NOT_SOUND, "a file that is not a sound is refused, in the song maker's own words")
    r.set_song(PID, songs / "ok.mp3")
    check(refused(r.plan, PID) == SR.W_NEED_RIGHTS, "the tick comes first")
    v = r.set_rights(PID, True)
    check(v["state"] == "ready" and v["can_plan"] and not v["can_build"], "chosen and ticked: See the plan is open, Build is not")
    check(calls() == [], "choosing and ticking ran no engine command")
    r.plan(PID)
    r.join()
    cs = calls()
    check([c["cmd"] for c in cs] == ["song-plan-request"], "See the plan ran song-plan-request, and only that")
    check(cs[0]["song"] == str(songs / "ok.mp3") and "evil" not in json.dumps(cs[0]["argv"]), "the song handed to the engine is the one the person chose, never the request's")
    check(not any(films.glob("*")) if films.exists() else True, "the plan step wrote no film")
    check("--approve-plan" not in " ".join(cs[0]["argv"]) and cs[0]["request"]["song"] is True, "the plan command carries no approval and the request file as saved")
    v = r.view(PID)
    check(v["state"] == "planned" and v["can_build"] and "The song can be sung" in v["says"] and v["gaps"] == ["moon"] and v["seconds"] == 12.5, "the plan is shown: its sentence, the words left out, the seconds")
    check(v["notes"] and "not drawn into song films" in v["notes"][0], "the engine's note about pictures and texts is shown")
    check(a.calls.count("recheck") >= 1 and set(a.calls) <= {"request_for", "recheck"}, "the site was asked only whether the request is still the current one")

    print("D. exit codes")
    r, a, fm, films = fresh("d")
    ready(r, fm, "cannot-me.mp3")
    r.plan(PID); r.join()
    v = r.view(PID)
    check(v["state"] == "cannot" and not v["can_build"] and v["gaps"] == ["hello", "moon"] and SR.W_CANNOT in v["words"], "exit 3: it cannot be sung, the gaps are shown, Build stays shut")
    check(refused(r.build, PID) == SR.W_PLAN_FIRST and [c["cmd"] for c in calls()].count("song-build-request") == 0, "and a Build press on it runs nothing")
    ready(r, fm, "refuse-me.mp3")
    r.plan(PID); r.join()
    v = r.view(PID)
    check(v["state"] == "refused" and "Choose a song as a sound file." in v["words"] and not v["can_build"], "exit 2: the engine's own words (its stderr) are shown")
    ready(r, fm, "bug-me.mp3")
    r.plan(PID); r.join()
    v = r.view(PID)
    check(v["state"] == "bug" and "nothing was made" in v["words"] and not v["can_build"] and not any(films.glob("*")), "exit 4: it says nothing was made")

    print("E. Build: only the person's press, only for THAT plan, with its id")
    r, a, fm, films = fresh("e")
    ready(r, fm)
    check(refused(r.build, PID) == SR.W_PLAN_FIRST and calls() == [], "Build with no plan: refused, nothing run")
    r.plan(PID); r.join()
    pid1 = calls()[-1]["plan_id"]
    before = len(calls())
    for _ in range(3):
        r.view(PID)
    check(len(calls()) == before and [c["cmd"] for c in calls()].count("song-build-request") == 0, "opening and reading the card, with a plan waiting, builds nothing")
    time.sleep(0.5)
    check([c["cmd"] for c in calls()].count("song-build-request") == 0, "nor does waiting")
    r.build(PID); r.join()
    cs = [c for c in calls() if c["cmd"] == "song-build-request"]
    check(len(cs) == 1 and cs[0]["approve"] == pid1 and any(x == "--approve-plan=" + pid1 for x in cs[0]["argv"]), "Build ran song-build-request once, with --approve-plan and THAT plan's id")
    check(cs[0]["song"] == str(songs / "ok.mp3") and "evil" not in json.dumps(cs[0]["argv"]), "with the person's own song")
    v = r.view(PID)
    check(v["state"] == "built" and v["film"] == "song-from-request-12345678.mp4" and (films / v["film"]).is_file() and SR.W_BUILT in v["words"], "the film is said to exist only after the build command reported it, and it is there")
    check(refused(r.build, PID) == SR.W_PLAN_FIRST, "one press, one plan: a second Build needs a new plan")
    v0 = fresh("e0")[0].view(PID)
    check("built" not in v0["state"] and v0["film"] == "" and "Your film" not in v0["words"], "before any build the card never says a film exists")

    print("F. a changed song or folder makes the plan out of date")
    r, a, fm, films = fresh("f")
    ready(r, fm)
    r.plan(PID); r.join()
    r.set_song(PID, songs / "other.mp3")
    v = r.view(PID)
    check(v["state"] == "stale" and not v["can_build"] and not v["rights"] and v["words"] == SR.W_STALE, "a changed song: the plan is out of date, the tick is asked again")
    r.set_rights(PID, True)
    check(refused(r.build, PID) == SR.W_STALE, "Build on the old plan is refused")
    check([c["cmd"] for c in calls()].count("song-build-request") == 0, "and nothing was built")
    r.plan(PID); r.join()
    pid2 = calls()[-1]["plan_id"]
    r.build(PID); r.join()
    bs = [c for c in calls() if c["cmd"] == "song-build-request"]
    check(len(bs) == 1 and bs[0]["approve"] == pid2 and bs[0]["song"] == str(songs / "other.mp3"), "the new plan is shown first; Build then uses the NEW plan's id")
    r, a, fm, films = fresh("f2")
    ready(r, fm)
    r.plan(PID); r.join()
    fm.set(PID, "More", d3)
    v = r.view(PID)
    check(v["state"] == "stale" and refused(r.build, PID) == SR.W_STALE, "a changed folder: the same")
    a.seen = "changed"
    check(refused(r.plan, PID) == SR.W_CHANGED, "a request the AI changed since the list was read is not planned from the old copy")

    print("F3. the tick taken back after the plan stops Build")
    r, a, fm, films = fresh("f3")
    ready(r, fm)
    r.plan(PID); r.join()
    r.set_rights(PID, False)
    check(refused(r.build, PID) == SR.W_NEED_RIGHTS, "the right-to-use tick taken back after the plan: Build is refused")
    check([c["cmd"] for c in calls()].count("song-build-request") == 0, "and nothing was built")

    print("G. cancel, and one at a time")
    r, a, fm, films = fresh("g")
    ready(r, fm)
    check(r.cancel() == {"state": "none"}, "cancel with nothing running says so")

    print("H. nothing about the song goes anywhere")
    src = (HERE / "ryagram_song_requests.py").read_text(encoding="utf-8")
    imports = set(re.findall(r"^(?:import|from) (\w+)", src, flags=re.M))
    check(imports <= {"__future__", "hashlib", "json", "os", "re", "subprocess", "sys", "threading", "pathlib", "maker_song", "ryagram_words_cache"}, "the module imports no network library")
    check(not re.search(r"\.api\(|urlopen|socket|requests\.|http\.client|signin|upload", src), "it names no site call, uploader or sign-in")
    check(src.count("build_command(") == 2 and src.count("def build(") == 1 and src.count("--approve-plan=") == 1, "the build command is made in one place and used in one place")
    body = src[src.index("    def build("):src.index("    def cancel(")]
    check("build_command(" in body and "plan[\"plan_id\"]" in body, "and it is built there with the plan's own id")
    check(src.count("SongRunner.build") == 0 and len(re.findall(r"\.build\(", src)) == 0, "nothing in the module calls build itself")

    print("I. the plain (non-song) draft path is as it was")
    dsrc = (HERE / "desktop_maker.py").read_text(encoding="utf-8")
    check("def request_plan(body: dict)" in dsrc and "r.plan, pid, model" in dsrc.replace("_run_call(r.plan, pid, model)", "r.plan, pid, model"), "request-plan still goes to the compilation runner")
    rsrc = (HERE / "ryagram_requests.py").read_text(encoding="utf-8")
    check('"song_request" if req.get("song") is True or req.get("mode") == "song"' in rsrc and "Compilations do not make songs." in rsrc, "the compilation runner still refuses a song request in its own words")

    print("J. the card in the real maker, in real Chrome")
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:  # noqa: BLE001
        sync_playwright = None
        check(False, f"playwright is available ({e})")
    if sync_playwright:
        spec = importlib.util.spec_from_file_location("desktop_maker", HERE / "desktop_maker.py")
        dm = importlib.util.module_from_spec(spec)
        sys.modules["desktop_maker"] = dm
        spec.loader.exec_module(dm)
        import ryagram_signin as si  # noqa: E402
        mk = tmp / "maker"
        shutil.copytree(ENGINE / "ryagram", mk / "engine" / "ryagram", ignore=shutil.ignore_patterns("__pycache__"))
        (mk / "engine" / "ryagram" / "local" / "__main__.py").write_text(STAND_IN, encoding="utf-8")
        (mk / "recipes").mkdir()
        for n in list((ENGINE / "recipes").glob("*.json"))[:2]:
            shutil.copy(n, mk / "recipes" / n.name)
        dm.faster_whisper_missing = lambda: False
        srv = dm.make_server(mk / "engine", mk / "recipes", mk / "work", mk / "films", port=0, token="tok", activity=False, site="https://jxtkfishqfxuptwjzczz.supabase.co/functions/v1/node",
                             signin_store=si.MemoryStore(), approval_hosts=("uselai.com",))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        fa = FakeAirq()
        dm.STATE["airq"] = fa
        dm.STATE["runner"].airq = fa
        sr = dm.STATE["songrunner"]
        sr.airq = fa
        base = f"http://127.0.0.1:{dm.STATE['port']}"
        order = [d1, d2]
        dm.pick_folder_path = lambda: str(order.pop(0)) if order else str(d3)
        sr.pick = lambda: str(songs / "ok.mp3")

        def calls():  # noqa: F811
            f = mk / "engine-calls.jsonl"
            return [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()] if f.is_file() else []

        def post(path, body):
            req = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={"X-Maker-Token": "tok", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=20) as r_:
                    return r_.status, json.loads(r_.read() or b"{}")
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read() or b"{}")

        outside, errors = [], []
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="chrome")
            pg = b.new_context(viewport={"width": 1100, "height": 1900}).new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.on("request", lambda r_: outside.append(r_.url) if not re.match(r"^(http://127\.0\.0\.1:\d+/|data:|blob:)", r_.url) else None)
            pg.goto(base + "/?t=tok#compilations", wait_until="load")
            pg.wait_for_function("() => !document.getElementById('airq').hidden && document.querySelector('#airq-list li')", timeout=60000)
            pg.wait_for_timeout(2500)
            card = pg.locator("#airq-list [data-song-card]")
            check(card.count() == 1, "a song request shows the song card")
            lis = pg.locator("#airq-list > li")
            check(lis.count() == 1 and pg.locator("#airq-list button", has_text=re.compile(r"^Plan$")).count() == 0 and pg.locator("#airq-list .calibrate-card").count() == 0, "not the compilation card: no Plan button, no Check-each-match card")
            check(card.locator(".song-line").inner_text() == "\u201c" + PHRASE + "\u201d", "the AI's phrase is on the card only as quoted text")
            check("evil" not in card.inner_text() and "C:" not in card.inner_text(), "no file named by the request appears")
            txt = card.inner_text()
            check("Nothing is sent." in txt and "A film exists only after Ryagram says it is built." in txt, "the card says it is local and that a film exists only after the build")
            check(calls() == [], "opening the card ran no engine command")
            check(pg.get_by_role("button", name="See the plan").is_disabled() and pg.get_by_role("button", name="Build").is_disabled(), "See the plan and Build are shut until the choices are made")
            for _ in range(2):
                card.get_by_role("button", name="Choose where it is").first.click()
                pg.wait_for_timeout(700)
            check("chosen on this computer" in card.inner_text() and "not chosen yet" not in card.inner_text(), "each folder name has a real folder chosen")
            card.get_by_role("button", name="Choose your song").click()
            pg.wait_for_function("() => document.querySelector('[data-song-card] .song-name').textContent.includes('ok.mp3')", timeout=20000)
            check(card.get_by_role("button", name="Choose another song").count() == 1, "the person's own song is chosen with the song file dialog")
            check(pg.get_by_role("button", name="See the plan").is_disabled(), "See the plan stays shut until the right to use the song is ticked")
            card.get_by_label("I have the right to use this song.").check()
            pg.wait_for_function("() => !([...document.querySelectorAll('[data-song-card] button')].find(b => b.textContent === 'See the plan').disabled)", timeout=20000)
            check(calls() == [], "choosing and ticking ran no engine command")
            pg.get_by_role("button", name="See the plan").click()
            pg.wait_for_function("() => document.querySelector('[data-song-card] .song-says')", timeout=60000)
            card_txt = card.inner_text()
            check("The song can be sung" in card_txt and "About 12.5 seconds." in card_txt and "Words left out of the song: moon." in card_txt, "the plan shows its sentence, the seconds and the words left out")
            cs = calls()
            check([c["cmd"] for c in cs] == ["song-plan-request"] and not any((mk / "films").glob("*")), "See the plan ran only song-plan-request, and no film exists")
            plan1 = cs[0]["plan_id"]
            # a click the browser did not make itself does not build
            pg.evaluate("() => [...document.querySelectorAll('[data-song-card] button')].find(b => b.textContent === 'Build').click()")
            pg.wait_for_timeout(1500)
            for _ in range(3):
                urllib.request.urlopen(urllib.request.Request(base + "/api/request-song?project=" + PID, headers={"X-Maker-Token": "tok"}), timeout=10).read()
            pg.wait_for_timeout(1500)
            check([c["cmd"] for c in calls()].count("song-build-request") == 0, "a script's click, reading the card again and waiting build nothing")
            st, obj = post("/api/request-song-build", {"project_id": "99999999-2222-3333-4444-555555555555"})
            check(st == 400 and obj.get("error") and [c["cmd"] for c in calls()].count("song-build-request") == 0, "a Build for a request that is not a song request is refused in words")
            # a changed song makes the plan out of date
            sr.pick = lambda: str(songs / "other.mp3")
            card.get_by_role("button", name="Choose another song").click()
            pg.wait_for_function("() => document.querySelector('[data-song-card] .song-name').textContent.includes('other.mp3')", timeout=20000)
            check("You changed the song or a folder after the plan was made." in card.inner_text() and pg.get_by_role("button", name="Build").is_disabled(), "a changed song: the card says the plan is out of date and Build is shut")
            st, obj = post("/api/request-song-build", {"project_id": PID})
            check(st == 400 and SR.W_STALE in obj.get("error", "") and [c["cmd"] for c in calls()].count("song-build-request") == 0, "and Build sent by hand on that old plan is refused")
            card.get_by_label("I have the right to use this song.").check()
            pg.wait_for_function("() => !([...document.querySelectorAll('[data-song-card] button')].find(b => b.textContent === 'See the plan').disabled)", timeout=20000)
            pg.get_by_role("button", name="See the plan").click()
            pg.wait_for_function("() => !([...document.querySelectorAll('[data-song-card] button')].find(b => b.textContent === 'Build').disabled)", timeout=60000)
            plan2 = [c for c in calls() if c["cmd"] == "song-plan-request"][-1]["plan_id"]
            check(plan2 != plan1, "the new plan is its own plan")
            pg.get_by_role("button", name="Build").click()
            pg.wait_for_function("() => document.querySelector('[data-song-card] .song-film')", timeout=60000)
            bs = [c for c in calls() if c["cmd"] == "song-build-request"]
            check(len(bs) == 1 and bs[0]["approve"] == plan2 and bs[0]["approve"] != plan1, "Build ran song-build-request once, for the NEW plan's id")
            card_txt = card.inner_text()
            check("Your film is built." in card_txt and "song-from-request-12345678.mp4" in card_txt and (mk / "films" / "song-from-request-12345678.mp4").is_file(), "the card says the film exists only now, after the command reported it")
            check(pg.get_by_role("button", name="Build").is_disabled(), "and Build is shut again")
            check(outside == [] and errors == [], f"the page asked nothing of any host but this computer, no page errors {outside[:2]} {errors[:2]}")
            pg.screenshot(path=str(tmp / "song-card.png"))
            b.close()
        check(all(c in ("request_for", "recheck") for c in fa.calls), "the site stand-in was asked only the one read about the request")
finally:
    try:
        if srv:
            srv.shutdown()
    except Exception:  # noqa: BLE001
        pass
    shutil.rmtree(tmp, ignore_errors=True)

print()
if FAILED:
    print(f"FAILED: {len(FAILED)}")
    for f in FAILED:
        print("  -", f)
    sys.exit(1)
print("all passed")
