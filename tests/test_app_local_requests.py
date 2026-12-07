"""CONNECT 12-03 (Ryan's walk 5 finding A6): 'New compilation', a request written IN THE APP instead of through the person's AI. Invented words, folders and clips only; no real engine, no ffmpeg, no network.

    A  tools/ryagram_local_requests.py: the closed request, the connector's limits, the local id, the file (atomic, capped, checked again when read)
    B  RequestRunner: Plan, Build, Cancel on a local request with the same code as a site one, and NOTHING about it reported (no report, heartbeat, close, check answer)
    C  the app's door over real HTTP on 127.0.0.1 (save, the list, the folder names, Plan, Check each match, Build, Play it here)
    D  the page, run in node: the box, a person's press only, the list made here, the Check-each-match card without Send
Must-fails: tests/app_local_requests_mutants.py plants one fault at a time.   py -B tests/test_app_local_requests.py"""
from __future__ import annotations

import http.client
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import ryagram_calibrate as C  # noqa: E402
import ryagram_local_requests as LR  # noqa: E402
import ryagram_requests as RR  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


class guard:
    """A part of this test that stops with an error is a FAILED check (with the error), never a crash of the whole run: a fault that breaks a part is then caught, not hidden."""
    n = 0

    def __enter__(self):
        guard.n += 1
        self.k = guard.n
        return self

    def __exit__(self, et, ev, tb):
        if et is not None and issubclass(et, Exception):
            check(f"part {self.k} ran to its end", False, repr(ev))
            return True
        return False


def refused(fn, *a):
    try:
        fn(*a)
    except LR.LocalRefused as e:
        return str(e)
    except Exception as e:  # noqa: BLE001
        return "CRASH " + repr(e)
    return None


# ======================================================================================= A
print("A. the module")
GOOD = {"phrase": "purple banana", "folders": ["Holiday Clips", "Birthday Tapes"], "search": "every"}
mk = LR.make(GOOD)
check("A1 a good body makes the closed request: the connector's own fields, song and clean cuts off, no rules, texts or note", mk == {"schema": "ryagram.compilation-request/0", "phrase": "purple banana", "search": "every", "folders": ["Holiday Clips", "Birthday Tapes"], "song": False, "clean_cuts": False, "rules": [], "texts": [], "note": ""}, mk)
site_shape = {"schema", "phrase", "search", "folders", "song", "clean_cuts", "rules", "texts", "note"}
check("A2 it has exactly the fields of a request the connector writes (the ones the plan step reads)", set(mk) == site_shape, set(mk) ^ site_shape)
check("A3 the phrase: 200 letters are taken, 201 are refused in words, blank and non-text are refused", LR.make({**GOOD, "phrase": "a" * 200})["phrase"] == "a" * 200 and refused(LR.make, {**GOOD, "phrase": "a" * 201}) == LR.W_PHRASE_LONG
      and refused(LR.make, {**GOOD, "phrase": "   "}) == LR.W_PHRASE_NONE and refused(LR.make, {**GOOD, "phrase": ""}) == LR.W_PHRASE_NONE and refused(LR.make, {**GOOD, "phrase": 5}) == LR.W_BAD, None)
check("A4 a phrase that is a place on a computer (a drive, a share, a home folder, a parent folder, an address) is refused", all(refused(LR.make, {**GOOD, "phrase": p}) == LR.W_PLACE for p in ("find C:\\Users\\Ana\\Videos", "\\\\server\\share", "see /Users/ana/v", "go ../up", "https://x.example/a", "D:/clips")), None)
check("A5 markup marks and control characters in the words are cleaned away, not kept", LR.make({**GOOD, "phrase": "a <b>\nc"})["phrase"] == "a b c", LR.make({**GOOD, "phrase": "a <b>\nc"})["phrase"])
nine = [f"Folder {i}" for i in range(9)]
check("A6 at most 8 folders: 8 are taken, 9 are refused in words; the same name twice is one; blank lines are skipped", len(LR.make({**GOOD, "folders": nine[:8]})["folders"]) == 8 and refused(LR.make, {**GOOD, "folders": nine}) == LR.W_FOLDERS_MANY
      and LR.make({**GOOD, "folders": nine[:8] + ["Folder 0", " ", ""]})["folders"] == nine[:8] and refused(LR.make, {**GOOD, "folders": []}) == LR.W_FOLDERS_NONE and refused(LR.make, {**GOOD, "folders": ["", "  "]}) == LR.W_FOLDERS_NONE, None)
bad_names = ["a/b", "C:\\x", "a\\b", "..", ".", "-x", "a=b", "a*b", "a?b", 'a"b', "a<b", "a|b", "x" * 81, "my.com", "a\x01b", "file://x", "C:/x"]
check("A7 a folder name is a short name: a slash, colon, wildcard, '.', '..', a leading '-', '=', 80+ letters, a link or a control character is refused", all(refused(LR.make, {**GOOD, "folders": [n]}) == LR.W_FOLDER_BAD for n in bad_names), [n for n in bad_names if refused(LR.make, {**GOOD, "folders": [n]}) != LR.W_FOLDER_BAD])
check("A8 80 letters are taken, and a name with spaces and accents", LR.make({**GOOD, "folders": ["x" * 80, "Mum's caf\u00e9 2019"]})["folders"] == ["x" * 80, "Mum's caf\u00e9 2019"], None)
check("A9 a SONG is not accepted: the body holds three keys and nothing else (a song, a note, a path, clean cuts are refused), and search is every or words", all(refused(LR.make, {**GOOD, k: v}) == LR.W_BAD for k, v in (("song", True), ("song", False), ("note", "x"), ("path", "D:/x"), ("clean_cuts", True)))
      and refused(LR.make, {"phrase": "x", "folders": ["a"]}) == LR.W_BAD and refused(LR.make, {**GOOD, "search": "song"}) == LR.W_BAD and refused(LR.make, "x") == LR.W_BAD and refused(LR.make, {**GOOD, "folders": "a"}) == LR.W_BAD
      and refused(LR.make, {**GOOD, "folders": [3]}) == LR.W_BAD and LR.make({**GOOD, "search": "words"})["search"] == "words" and LR.make(GOOD)["song"] is False, None)
sha = LR.fingerprint(mk)
lid = LR.id_for(sha)
check("A10 the local id is id-shaped (the engine and every door of the app take only that shape), its version digit is 0, and is_local says so", re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", lid) is not None and lid[14] == "0" and lid.startswith("00000000-") and LR.is_local(lid) and RR._UUID.match(lid) is not None, lid)
check("A11 a site project id (a random version-4 id) is never local: 3000 of them, none is_local; text, None and a text prefix are not local", not any(LR.is_local(str(uuid.uuid4())) for _ in range(3000)) and not any(LR.is_local(x) for x in (None, 5, "local-abc", "00000000-1111-4222-8333-444444444444", "", "x" * 36)), None)
check("A12 the id follows the request: the same request, the same id; another search, another id", LR.id_for(LR.fingerprint(LR.make(GOOD))) == lid and LR.id_for(LR.fingerprint(LR.make({**GOOD, "search": "words"}))) != lid, None)
src_ts = (HERE.parent / "supabase" / "functions" / "connect-core" / "tools.ts").read_text(encoding="utf-8")
m_name = re.search(r"const NAME_PATTERN = String\.raw`([^`]*)`", src_ts)
m_place = re.search(r"const PLACE = /(.*)/;", src_ts)
m_phrase = re.search(r'phrase: \{ type: "string", minLength: 1, maxLength: (\d+), description: "The words to find', src_ts)
m_fold = re.search(r'folders: \{ type: "array", minItems: 1, maxItems: (\d+|MAX_FOLDERS)\b', src_ts)
if m_fold and m_fold.group(1) == "MAX_FOLDERS":     # main (a5f6c4bc) names the limit; n1f writes the number
    m_fold = re.search(r"const MAX_FOLDERS = (\d+);", src_ts)
js2py = lambda t: re.sub(r"(?<!\\)\\/", "/", t.replace('\\u0000', '\\x00').replace('\\u001f', '\\x1f'))      # the same rule, written for JavaScript and for Python (a lone \/ is just /)
check("A13 the limits are the connector's own: the same name rule, the same place rule, the same phrase length; the app's 8 folders is at most the connector's (10 on n1f, 8 on main) and equals the plan step's", bool(m_name and m_place and m_phrase and m_fold) and js2py(m_name.group(1)) == LR._mc.NAME.pattern
      and js2py(m_place.group(1)) == LR._PLACE.pattern and int(m_phrase.group(1)) == LR.PHRASE_MAX and LR.MAX_FOLDERS <= int(m_fold.group(1)) and LR.MAX_FOLDERS == RR.MAX_FOLDERS, (m_name and m_name.group(1), m_place and m_place.group(1), m_phrase and m_phrase.groups(), m_fold and m_fold.groups()))
check("A14 the copies of the app's own path and link rules are the plan step's, letter for letter", LR._PATHISH.pattern == RR._PATHISH.pattern and LR._LINKISH.pattern == RR._LINKISH.pattern and LR._PATHISH.flags == RR._PATHISH.flags and LR._LINKISH.flags == RR._LINKISH.flags, None)

with tempfile.TemporaryDirectory() as tmp, guard():
    f = Path(tmp) / "work" / LR.FILE_NAME
    st = LR.LocalRequests(f)
    check("A15 nothing is kept before the first save and no file is made", st.listing() == [] and not f.exists(), None)
    calls = []
    real_replace = LR.os.replace
    LR.os.replace = lambda a, b: (calls.append((str(a), str(b))), real_replace(a, b))[1]
    try:
        r1 = st.save(GOOD)
    finally:
        LR.os.replace = real_replace
    check("A16 a save answers with the id and the words, and the file is made whole at a temporary name and then moved over (never written in place)", r1 == {"saved": True, "project_id": lid, "words": LR.W_SAVED} and len(calls) == 1 and calls[0][0].endswith(".tmp") and calls[0][1] == str(f)
          and f.is_file() and not Path(str(f) + ".tmp").exists(), (r1, calls))
    text = f.read_text(encoding="utf-8")
    check("A17 the file holds the request fields and no path: no drive letter, no slash path, not the work folder's name, and no id or fingerprint", json.loads(text)["schema"] == LR.FILE_SCHEMA and "purple banana" in text and tmp not in text and not re.search(r"[A-Za-z]:[\\/]|\\\\", text) and lid not in text and sha not in text, text)
    before = f.read_bytes()
    LR.os.replace = lambda a, b: (_ for _ in ()).throw(OSError("disk full"))
    try:
        w = refused(st.save, {**GOOD, "phrase": "second try"})
    finally:
        LR.os.replace = real_replace
    check("A18 a save that cannot finish its move changes nothing: the old file is whole, the list is as it was, and the person is told in words", w == LR.W_NOT_SAVED and f.read_bytes() == before and len(st.listing()) == 1 and st.listing()[0]["phrase"] == "purple banana", (w, f.read_bytes() == before))
    again = st.save(GOOD)
    check("A19 the same request saved again is still one row (no copy)", again["project_id"] == lid and len(st.listing()) == 1, st.listing())
    st.save({**GOOD, "phrase": "later one"})
    check("A20 the list shows the newest first, in the plain fields a read request has, plus local; no path, no id inside the words", [x["phrase"] for x in st.listing()] == ["later one", "purple banana"]
          and set(st.listing()[0]) == {"project_id", "title", "phrase", "mode", "search", "note", "updated_at", "folders", "sha256", "local"} and all(x["local"] is True and x["mode"] == "phrase" for x in st.listing()), st.listing()[0])
    got = st.request_for(lid)
    check("A21 request_for gives the request and its fingerprint (a copy), recheck says current while it is held and changed when it is not, nothing is ever cleaned away", got is not None and got[0] == mk and got[1] == sha and st.recheck(lid, sha) == "current" and st.recheck(lid, "0" * 64) == "changed" and st.recheck("00000000-0000-0000-0000-000000000000", sha) == "changed"
          and st.request_for(str(uuid.uuid4())) is None and st.folders_dropped(lid) is False and st.folders_over_cap(lid) is False, None)
    got[0]["phrase"] = "changed outside"
    check("A22 what request_for gives is a copy: changing it changes nothing kept", st.request_for(lid)[0]["phrase"] == "purple banana", None)
    st2 = LR.LocalRequests(f)
    check("A23 a new start reads the same list back", [x["project_id"] for x in st2.listing()] == [x["project_id"] for x in st.listing()] and st2.request_for(lid)[1] == sha, None)

with tempfile.TemporaryDirectory() as tmp, guard():
    f = Path(tmp) / "w" / LR.FILE_NAME
    st = LR.LocalRequests(f)
    words = []
    for i in range(LR.MAX_KEPT + 3):
        words.append(st.save({"phrase": f"phrase {i}", "folders": ["Holiday Clips"], "search": "every"})["words"])
    ph = [x["phrase"] for x in st.listing()]
    check("A24 at most MAX_KEPT (20) are kept: the newest; the oldest go; the person is told when one went, not before", len(ph) == LR.MAX_KEPT == 20 and ph[0] == "phrase 22" and ph[-1] == "phrase 3" and words[19] == LR.W_SAVED and words[20] == LR.W_SAVED_DROPPED, (len(ph), ph[:1], ph[-1:], words[19:21]))
    check("A25 the file holds the same 20, and a new start reads 20", len(json.loads(f.read_text(encoding="utf-8"))["requests"]) == 20 and len(LR.LocalRequests(f).listing()) == 20, None)

with tempfile.TemporaryDirectory() as tmp, guard():
    f = Path(tmp) / LR.FILE_NAME
    ok_req = LR.make(GOOD)
    cases = [{**ok_req, "song": True}, {**ok_req, "phrase": "see C:\\Users\\Ana\\Videos"}, {**ok_req, "folders": nine}, {**ok_req, "extra": 1}, {**ok_req, "folders": ["a/b"]}, {**ok_req, "search": "song"}, {**ok_req, "note": "hi"}, {**ok_req, "rules": [{"x": 1}]}, "text", {**ok_req, "phrase": "a" * 201}, ok_req]
    f.write_text(json.dumps({"schema": LR.FILE_SCHEMA, "requests": cases}), encoding="utf-8")
    kept = LR.LocalRequests(f).listing()
    check("A26 a hand-edited file is checked again as it is read: a song, a place, nine folders, another key, a note, a rule, a long phrase are dropped; the one good request stays", len(kept) == 1 and kept[0]["phrase"] == "purple banana", kept)
    for what, content in (("a damaged file", "{not json"), ("another schema", json.dumps({"schema": "x", "requests": [ok_req]})), ("a list", "[]"), ("no list", json.dumps({"schema": LR.FILE_SCHEMA}))):
        f.write_text(content, encoding="utf-8")
        check(f"A27 {what} reads as an empty list, not a crash", LR.LocalRequests(f).listing() == [], what)
    f.write_text(json.dumps({"schema": LR.FILE_SCHEMA, "requests": [ok_req] * 30}), encoding="utf-8")
    check("A28 a file with more than the cap keeps only the cap (and the same request listed twice is one)", len(LR.LocalRequests(f).listing()) == 1, None)
    f.write_text(json.dumps({"schema": LR.FILE_SCHEMA, "requests": [{**ok_req, "phrase": f"p{i}"} for i in range(30)]}), encoding="utf-8")
    check("A29 ... and 30 different ones keep the newest 20", len(LR.LocalRequests(f).listing()) == 20 and LR.LocalRequests(f).listing()[0]["phrase"] == "p29", None)

# ======================================================================================= B
print("B. the runner: the same Plan, Check each match and Build; nothing reported")
SITE_PID = "11111111-2222-4333-8444-555555555555"
SITE_SHA = "ab" * 32
NAMES = ["Holiday Clips", "Birthday Tapes"]
FILES = ("Wedding_Day2.mp4", "Bedtime_Story_7.mp4")
SITE_REQ = {"schema": "ryagram.compilation-request/0", "phrase": "site words", "search": "every", "folders": NAMES, "song": False, "clean_cuts": False, "rules": [], "texts": [], "note": ""}
REQFILES, CALLS, BUILT = [], [], []


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


class SignIn:
    """A stand-in for the signed-in computer that records EVERY request the app makes of the site."""

    def __init__(self):
        self.all = []

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        self.all.append((method, route, json.loads(json.dumps(body))))
        if route == RR.ROUTE:
            return 200, {"requests": [{"project_id": SITE_PID, "title": "Family", "request": SITE_REQ, "sha256": SITE_SHA, "updated_at": "2026-12-03T10:00:00Z"}]}
        if route == RR.REPORT_ROUTE:
            return 200, {"run_id": len(self.all)}
        return 200, {"ok": True}

    def reports(self):
        return [b for _m, r, b in self.all if r == RR.REPORT_ROUTE]


class FakeProc:
    def __init__(self, rc):
        self.returncode, self.stdout, self.stderr = rc, io.StringIO(""), io.StringIO("")

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = -9


def arg(cmd, flag):
    return next(c[len(flag) + 1:] for c in cmd if c.startswith(flag + "="))


def draft_clips(n=6):
    out = []
    for i in range(n):
        a = 2.0 + i * 5
        out.append({"id": f"c{i}", "file_name": f"{NAMES[i % 2]}/{FILES[i % 2]}", "in_s": a, "out_s": a + 1.5, "words": [{"w": "a", "s": round(a + 0.12, 3), "e": round(a + 0.6, 3)}, {"w": "b", "s": round(a + 0.65, 3), "e": round(a + 1.34, 3)}]})
    return out


def popen(cmd, **kw):
    CALLS.append("plan" if "draft-request" in cmd else "build" if "build-edit" in cmd else "other")
    if "draft-request" in cmd:
        REQFILES.append((json.loads(Path(cmd[-1]).read_text(encoding="utf-8")), cmd))
        edit = {"schema": "ryagram.edit/0", "mode": "compilation", "clips": draft_clips(6), "effects": {"padding": {"lead_ms": 120, "trail_ms": 160}}}
        Path(arg(cmd, "--out")).write_text(json.dumps({"schema": "ryagram.request-draft/0", "found": 6, "edit": edit}), encoding="utf-8")
        Path(arg(cmd, "--report-file")).write_text(json.dumps({"project_id": arg(cmd, "--project"), "request_sha256": "cd" * 32, "state": "done", "matches": 6, "clips": 6, "film_seconds": 9.0, "error_code": None}) + "\n", encoding="utf-8")
        return FakeProc(0)
    if "build-edit" in cmd:
        BUILT.append(json.loads(Path(cmd[-1]).read_text(encoding="utf-8")))
        Path(arg(cmd, "--out")).write_bytes(b"film")
        p = FakeProc(0)
        p.stdout = io.StringIO("built x.mp4 (9.0 s) from 6 clip(s); receipt beside it\n")
        return p
    raise AssertionError("unexpected command")


def world(tmp):
    have, root = {}, Path(tmp) / "Users" / "Ana"
    for nm in NAMES:
        d = root / ("Private_" + nm.replace(" ", "_"))
        d.mkdir(parents=True, exist_ok=True)
        for f_ in FILES:
            (d / f_).write_bytes(b"not a real video")
        have[nm] = str(d)
    return have


USAGE = "usage: ryagram.local draft-request [--report-file REPORT_FILE] [--project PROJECT] [--preview] [--request-sha256 HEX] request"


def make_runner(tmp, *, choose=True, local_request=GOOD, page_grace_s=1e6, send=None, with_local=True):
    si = SignIn()
    airq = RR.AiRequests(si, clock=lambda: 1e9)
    airq.status(force=True)
    si.all.clear()                                          # what the app asked of the site while it started does not count
    have = world(tmp)
    store = LR.LocalRequests(Path(tmp) / "work" / LR.FILE_NAME)
    saved = store.save(local_request) if local_request else None
    local_id = saved["project_id"] if saved else None
    fm = RR.FolderMap(Path(tmp) / "request-folders.json")
    if choose:
        for nm, d in have.items():
            fm.set(SITE_PID, nm, d)
            if local_id:
                fm.set(local_id, nm, d)
    run = RR.RequestRunner(airq, si, fm, engine_dir=tmp, work_dir=Path(tmp) / "work", out_dir=Path(tmp) / "films", popen=popen, kill=lambda p: p.kill(), poll_s=0.01, send=send, probe=lambda: (0, USAGE),
                           state_file=Path(tmp) / "open.json", page_grace_s=page_grace_s, reap_s=0.02, today=lambda: "2026-12-03", local=store if with_local else None)
    return si, run, have, store, local_id


with tempfile.TemporaryDirectory() as tmp, guard():
    REQFILES.clear(); CALLS.clear(); BUILT.clear()
    si, run, have, store, LID = make_runner(tmp)
    listing = run.listing(LID)
    check("B1 the folder names of a local request are listed like a read one's, with whether each is chosen (never a path)", listing == {"folders": [{"name": n, "chosen": True} for n in GOOD["folders"]]} and tmp not in json.dumps(listing), listing)
    out = run.plan(LID)
    run.join(10)
    st = run.status()
    check("B2 Plan starts and the draft is ready, exactly like a read request", out == {"started": True} and st.get("state") == "drafted" and st.get("project_id") == LID and st.get("found"), (out, st))
    req_file, cmd = REQFILES[-1]
    check("B3 the engine is given the stored request as its request file, the local id as --project, its own fingerprint, and each chosen folder", req_file == store.request_for(LID)[0] and arg(cmd, "--project") == LID and arg(cmd, "--request-sha256") == store.request_for(LID)[1]
          and sorted(c for c in cmd if c.startswith("--folder=")) == sorted(f"--folder={n}={have[n]}" for n in GOOD["folders"]) and "--preview" in cmd, cmd)
    check("B4 NOTHING was asked of the site for it: no report, no read, no call of any kind", si.all == [], si.all)
    check("B5 the page's status carries no complaint about updates and says to press Build (nothing about keeping a page open for Ryagram)", st.get("reports_not_sent") == 0 and "site_said" not in st and "app_said" not in st and st.get("next") == "Press Build." and "Ryagram" not in st.get("words", "") + st.get("next", ""), st)
    check("B6 no open-run file was written (it would be sent to the site at the next start)", not (Path(tmp) / "open.json").exists() and run.last_rep.local is True and run.last_rep.opened is False, None)
    pv = run.pad_view(LID)
    cs = run.calibration_source(LID)
    check("B7 the padding choice and the Check-each-match source work for it as for any request", pv is not None and pv["default_lead"] == 0.12 and cs and cs["sha"] == store.request_for(LID)[1] and cs["phrase"] == "purple banana" and set(cs["have"]) == set(NAMES), (pv, cs and cs.get("sha")))
    run.build(LID)
    run.join(10)
    st = run.status()
    check("B8 Build makes the film in the films folder, with the same words as any film, and still nothing reaches the site", st.get("state") == "built" and st.get("film", "").endswith(".mp4") and (Path(tmp) / "films" / st["film"]).read_bytes() == b"film" and si.all == [] and CALLS == ["plan", "build"] and BUILT, (st, si.all))
    check("B9 the film is remembered for Play it here by its local id, and found again", run.film_to_play(LID) == Path(tmp) / "films" / st["film"] and json.loads((Path(tmp) / "work" / RR.FILMS_NAME).read_text(encoding="utf-8")).get(LID) == st["film"], None)
    check("B10 the film's name comes from the phrase and the day (it never holds the id)", st["film"].startswith("purple banana") and LID not in st["film"], st["film"])

with tempfile.TemporaryDirectory() as tmp, guard():
    REQFILES.clear(); CALLS.clear(); BUILT.clear()
    si, run, have, store, LID = make_runner(tmp)
    run.plan(SITE_PID)
    run.join(10)
    reps_site = len(si.reports())
    check("B11 CONTROL: a request that the site holds is still reported (a planning step and a closing one reach the site), so B4's silence is about local requests only", reps_site >= 1 and all(b["project_id"] == SITE_PID for b in si.reports()) and si.reports()[0]["state"] == "planning", si.reports())
    run.plan(LID)
    run.join(10)
    reps = si.reports()
    check("B12 a local Plan after a site one still closes the site run (cancelled), and not one report names the local id", any(b["project_id"] == SITE_PID and b["state"] == "cancelled" for b in reps) and not any(LID in json.dumps(b) for b in reps) and not any(LID in json.dumps(c) for c in si.all), reps)
    run.cancel()
    st = run.status()
    check("B13 Cancel on a local plan that is waiting for Build: stopped, in the usual words, and nothing about it sent", st.get("state") == "cancelled" and st.get("words") == RR.CANCELLED_WORDS[0] and not any(LID in json.dumps(c) for c in si.all), st)

with tempfile.TemporaryDirectory() as tmp, guard():
    REQFILES.clear(); CALLS.clear()
    si, run, have, store, LID = make_runner(tmp, choose=False)
    out = run.plan(LID)
    run.join(10)
    st = run.status()
    check("B14 a name with no folder chosen stops Plan in words (folder_not_chosen), the engine is not run, and nothing is sent", out == {"started": False, "error_code": "folder_not_chosen"} and st.get("state") == "failed" and CALLS == [] and si.all == [], (out, st, si.all))

with tempfile.TemporaryDirectory() as tmp, guard():
    REQFILES.clear(); CALLS.clear()
    sent = []
    si, run, have, store, LID = make_runner(tmp, send=lambda p: sent.append(p) or True)
    run.plan(LID)
    run.join(10)
    run.build(LID)
    run.join(10)
    check("B15 even the app's own report sender is never handed a step of a local run", sent == [] and run.status().get("state") == "built", sent)

with tempfile.TemporaryDirectory() as tmp, guard():
    si = SignIn()
    got = RR.report_run(si, {"project_id": LID, "state": "planning"}, sha256=sha)
    check("B16 report_run itself refuses a local id (app_refused) and does not ask the site", got == "app_refused" and si.all == [], (got, si.all))
    check("B17 ... while a site id still goes (control)", RR.report_run(si, {"project_id": SITE_PID, "state": "planning"}, sha256=SITE_SHA) == "ok" and len(si.reports()) == 1, si.all)
    got2 = []
    clk = Clock()
    rp = RR.RunReporter(si, LID, sha, send=lambda p: got2.append(p) or True, clock=clk)
    a = rp.step("planning")
    clk.t += 10000
    b = rp.heartbeat(0)
    c = rp.step("building", matches=3, clips=3)
    d = rp.step("done", matches=3, clips=3, film_seconds=5)
    rp.resend_final()
    check("B18 a reporter for a local id keeps its steps in memory (for the page) and sends nothing: no step, no heartbeat, no repeat of the final", a is True and b is False and c is True and d is True and got2 == [] and rp.final is True and rp.sent[-1]["state"] == "done" and rp.failures == 0 and rp.local is True, (got2, rp.sent))
    rp2 = RR.RunReporter(si, SITE_PID, SITE_SHA, send=lambda p: got2.append(p) or True, clock=clk)
    rp2.step("planning")
    check("B19 CONTROL: a reporter for a site id sends", len(got2) == 1 and rp2.local is False, got2)
    # an open-run file that names a local id (hand-planted) sends nothing at the next start
    OPEN = Path(tmp) / "open.json"
    OPEN.write_text(json.dumps({"project_id": LID, "request_sha256": sha, "at": int(time.time())}), encoding="utf-8")
    sir = SignIn()
    run3 = RR.RequestRunner(RR.AiRequests(sir), sir, RR.FolderMap(), engine_dir=tmp, work_dir=Path(tmp) / "w3", out_dir=Path(tmp) / "f3", state_file=OPEN, probe=lambda: (0, USAGE), sleep=lambda s: None)
    run3.recover()
    run3.join(10)
    check("B20 a left-over open-run file that names a local id sends nothing at the next start, and is cleared", sir.reports() == [] and not OPEN.exists(), (sir.reports(), OPEN.exists()))

with tempfile.TemporaryDirectory() as tmp, guard():
    REQFILES.clear(); CALLS.clear()
    si, run, have, store, LID = make_runner(tmp, page_grace_s=0.01)
    run.plan(LID)
    run.join(10)
    time.sleep(0.5)
    st1 = run.status()
    check("B21 a local plan waiting for Build is NOT closed because the page was quiet (nothing is open anywhere else): it stays ready", st1.get("state") == "drafted", st1)
with tempfile.TemporaryDirectory() as tmp, guard():
    REQFILES.clear(); CALLS.clear()
    si, run, have, store, LID = make_runner(tmp, page_grace_s=0.01)
    run.plan(SITE_PID)
    run.join(10)
    time.sleep(0.5)
    st2 = run.status()
    check("B22 CONTROL: a site plan IS closed on Ryagram when the page is quiet", st2.get("state") == "cancelled" and "closed on Ryagram" in st2.get("words", ""), st2)

with tempfile.TemporaryDirectory() as tmp, guard():
    REQFILES.clear(); CALLS.clear()
    si, run, have, store, LID = make_runner(tmp, with_local=False)
    try:
        run.plan(LID)
        ok23 = False
    except RR.RunRefused as e:
        ok23 = "not on this computer's list" in str(e)
    check("B23 a runner with no local store knows no local id, and never asks the site about it", ok23 and si.all == [] and CALLS == [] and run.listing(LID) == {"folders": []}, si.all)
    # a site that sent a local-looking project id: dropped as it is read
    class Odd(SignIn):
        def api(self, method, route, body):
            if route == RR.ROUTE:
                return 200, {"requests": [{"project_id": LID, "title": "Odd", "request": SITE_REQ, "sha256": SITE_SHA, "updated_at": "x"}]}
            return super().api(method, route, body)
    odd = RR.AiRequests(Odd(), clock=lambda: 1e9)
    rows = odd.status(force=True)["requests"]
    check("B24 a site row that carries a local-looking project id is never believed: its id is blank, it cannot run, and the local request of that id is not reachable through the site's list", rows[0]["project_id"] == "" and odd.request_for(LID) is None, rows)

with tempfile.TemporaryDirectory() as tmp, guard():
    clk = Clock()
    si = SignIn()
    cal = C.Calibrate(Path(tmp) / "c.json", Path(tmp) / "clips", si, clock=clk, cutter=lambda s, a, b, d: Path(d).write_bytes(b"CUT") or True, framer=lambda *a: False, seed=3, prober=lambda p: 100.0)
    have = world(tmp)
    cal.ensure(LID, {"sha": sha, "phrase": "purple banana", "clips": draft_clips(8), "have": have}, have)
    lst = cal._data["lists"][cal.key(LID, sha)]
    for i in lst["items"]:
        lst["answers"][i["id"]] = "confirm"
    lst["opt_in"] = True
    r_send = r_opt = None
    try:
        cal.send(LID, sha)
        r_send = "SENT"
    except C.Refused as e:
        r_send = str(e)
    try:
        cal.set_opt_in(LID, sha, False)
        r_opt = "CHANGED"
    except C.Refused as e:
        r_opt = str(e)
    check("B25 the answers of a request written here are never sent, even complete and ticked: Send is refused in words and the site is not asked; the opt-in cannot be changed either", r_send == C.W_LOCAL and r_opt == C.W_LOCAL and si.all == [] and not lst["sent"], (r_send, r_opt, si.all))
    cal.ensure(SITE_PID, {"sha": SITE_SHA, "phrase": "site words", "clips": draft_clips(8), "have": have}, have)
    l2 = cal._data["lists"][cal.key(SITE_PID, SITE_SHA)]
    for i in l2["items"]:
        l2["answers"][i["id"]] = "confirm"
    l2["opt_in"] = True
    res = cal.send(SITE_PID, SITE_SHA)
    check("B26 CONTROL: the same complete, ticked list of a site request is sent", res.get("sent") is True and any(r == C.CALIBRATE_ROUTE for _m, r, _b in si.all), res)

# ======================================================================================= C
print("C. the door over HTTP")
try:
    import desktop_maker as D
except Exception as e:  # noqa: BLE001
    D = None
    check("C0 desktop_maker imports", False, repr(e))
if D is not None:
    with tempfile.TemporaryDirectory() as tmp, guard():
        REQFILES.clear(); CALLS.clear(); BUILT.clear()
        si, run, have, store, _l = make_runner(tmp, local_request=None)
        cal = C.Calibrate(Path(tmp) / "work" / "calibrate-answers.json", Path(tmp) / "work" / "calibrate-clips", si, clock=Clock(), cutter=lambda s, a, b, d: Path(d).write_bytes(b"CUT") or True, framer=lambda *a: False, seed=3, prober=lambda p: 100.0)
        saved = {k: D.STATE.get(k) for k in ("runner", "calib", "port", "token", "activity", "job", "out", "airq", "local")}
        saved_fns = {k: getattr(D, k) for k in ("_request_model_problem", "clip_room_problem", "pick_folder_path", "folder_answer")}
        D.STATE.update(runner=run, calib=cal, token="tok-lr", job=None, activity=D.ActivityLog(tmp, enabled=False), out=Path(tmp) / "films", airq=run.airq, local=store)
        D._request_model_problem = lambda m: None
        D.clip_room_problem = lambda: None
        D.pick_folder_path = lambda: have[NAMES[0]]
        D.folder_answer = lambda p: {"used": 2, "message": "2 videos."}
        srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
        port = srv.server_address[1]
        D.STATE["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def http_(method, path, body=None, token="tok-lr", raw=False):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            h = {"Content-Type": "application/json"}
            if token is not None:
                h["X-Maker-Token"] = token
            c.request(method, path, json.dumps(body) if body is not None else None, h)
            r = c.getresponse()
            data = r.read()
            c.close()
            if raw:
                return r.status, data
            try:
                return r.status, json.loads(data or b"{}")
            except ValueError:
                return r.status, {}
        try:
            s0, r0 = http_("GET", "/api/ai-requests")
            check("C1 before anything is written the list has the site's request and an empty 'made here' list", s0 == 200 and r0.get("on") is True and len(r0.get("requests", [])) == 1 and r0.get("local") == [], (s0, r0))
            s1, r1 = http_("POST", "/api/local-request-save", GOOD)
            LID2 = r1.get("project_id", "")
            check("C2 the save door takes the body and answers with the id and the words", s1 == 200 and r1.get("saved") is True and LR.is_local(LID2) and r1.get("words") == LR.W_SAVED, (s1, r1))
            s2, r2 = http_("GET", "/api/ai-requests")
            loc = r2.get("local") or []
            check("C3 the list now shows it under 'local', apart from what the AI asked for, in plain fields and no path", len(loc) == 1 and loc[0]["project_id"] == LID2 and loc[0]["phrase"] == "purple banana" and loc[0]["folders"] == GOOD["folders"] and len(r2["requests"]) == 1
                  and r2["requests"][0]["project_id"] == SITE_PID and tmp not in json.dumps(r2) and LID2 not in json.dumps(r2["requests"]), (s2, r2))
            before = (Path(tmp) / "work" / LR.FILE_NAME).read_bytes()
            bad = []
            for what, body in (("a song", {**GOOD, "song": True}), ("an extra key", {**GOOD, "path": "D:/x"}), ("a missing key", {"phrase": "x", "folders": ["a"]}), ("a long phrase", {**GOOD, "phrase": "a" * 201}),
                               ("nine folders", {**GOOD, "folders": nine}), ("a place in the words", {**GOOD, "phrase": "C:\\Users\\Ana"}), ("a place as a folder", {**GOOD, "folders": ["D:\\clips"]}), ("no folder", {**GOOD, "folders": []}),
                               ("a text folder list", {**GOOD, "folders": "a"}), ("a bad search", {**GOOD, "search": "song"}), ("no words", {**GOOD, "phrase": ""})):
                st_, e_ = http_("POST", "/api/local-request-save", body)
                bad.append((what, st_, e_.get("error", "")))
            check("C4 every bad body is a 400 with a plain sentence, and nothing was kept", all(st_ == 400 and err for _w, st_, err in bad) and (Path(tmp) / "work" / LR.FILE_NAME).read_bytes() == before, bad)
            sx, _ = http_("POST", "/api/local-request-save", {**GOOD, "phrase": "other"}, token="wrong")
            sn, _ = http_("POST", "/api/local-request-save", {**GOOD, "phrase": "other"}, token=None)
            sg, _ = http_("GET", "/api/local-request-save")
            check("C5 a wrong or missing token is refused (403), a GET is not the door, and nothing was kept", sx == 403 and sn == 403 and sg != 200 and (Path(tmp) / "work" / LR.FILE_NAME).read_bytes() == before, (sx, sn, sg))
            s6, r6 = http_("GET", f"/api/request-run?project={LID2}")
            check("C6 the folder names are listed for the local request through the same door as a read one's, in the request's order, each with a yes or no (walk 5 A3: a name chosen for an earlier request shows as chosen), no path", s6 == 200 and [f.get("name") for f in r6.get("folders", [])] == GOOD["folders"] and all(set(f) == {"name", "chosen"} and isinstance(f["chosen"], bool) for f in r6["folders"]) and tmp not in json.dumps(r6), (s6, r6))
            s7, r7 = http_("POST", "/api/request-folder", {"project_id": LID2, "name": NAMES[0]})
            s8, _r8 = http_("POST", "/api/request-folder", {"project_id": LID2, "name": "Not in the request"})
            run.folders.set(LID2, NAMES[1], have[NAMES[1]])
            check("C7 choosing a folder for a name uses the same folder-name memory (kept under the local id, never sent), and a name the request does not hold is refused", s7 == 200 and r7.get("chosen") is True and run.folders.get(LID2).get(NAMES[0]) == have[NAMES[0]] and s8 == 400, (s7, r7, s8))
            s9, r9 = http_("POST", "/api/request-plan", {"project_id": LID2})
            run.join(10)
            s10, r10 = http_("GET", f"/api/request-run?project={LID2}")
            check("C8 Plan through the app's own door runs and the draft is ready", s9 == 200 and r9.get("started") is True and (r10.get("run") or {}).get("state") == "drafted" and (r10["run"] or {}).get("project_id") == LID2, (s9, r9, r10))
            s11, v11 = http_("GET", f"/api/calibrate?project={LID2}")
            check("C9 Check each match is there for it, marked as written here: no opt-in, nothing to send, and no free-render words", s11 == 200 and v11.get("available") is True and v11.get("local") is True and v11.get("opt_in") is False and v11.get("can_send") is False and "free render" not in v11.get("progress_words", "") and v11.get("progress_words", "").startswith("Confirmed: "), (s11, {k: v11.get(k) for k in ("available", "local", "opt_in", "can_send", "progress_words")}))
            s12, e12 = http_("POST", "/api/calibrate-send", {"project_id": LID2})
            s13, e13 = http_("POST", "/api/calibrate-optin", {"project_id": LID2, "on": True})
            check("C10 the door refuses to send its answers or to tick the opt-in, in words", s12 == 400 and e12.get("error") == C.W_LOCAL and s13 == 400 and e13.get("error") == C.W_LOCAL, (s12, e12, s13, e13))
            s14, r14 = http_("POST", "/api/request-build", {"project_id": LID2})
            run.join(10)
            s15, r15 = http_("GET", f"/api/request-run?project={LID2}")
            check("C11 Build through the app's own door makes the film", s14 == 200 and (r15["run"] or {}).get("state") == "built" and (r15["run"] or {}).get("film", "").endswith(".mp4") and BUILT, (s14, r14, r15.get("run")))
            s16, r16 = http_("GET", f"/api/play-check?project={LID2}")
            check("C12 Play it here works for it (the film the app built, inside its films folder)", s16 == 200 and r16.get("playable") is True, (s16, r16))
            check("C13 through all of it the site was asked for nothing about the local request: no call carries its id, and no report went out for it", not any(LID2 in json.dumps(c) for c in si.all) and not any(r == RR.REPORT_ROUTE for _m, r, _b in si.all), [c for c in si.all if LID2 in json.dumps(c)])
            D.STATE["local"] = None
            s17, e17 = http_("POST", "/api/local-request-save", GOOD)
            s18, r18 = http_("GET", "/api/ai-requests")
            check("C14 without a local store (not signed in to Ryagram) the door says to sign in, and the list has no 'local'", s17 == 400 and "Sign this computer in" in e17.get("error", "") and "local" not in r18, (s17, e17, r18.keys()))
        finally:
            srv.shutdown()
            D.STATE.update(saved)
            for k, v in saved_fns.items():
                setattr(D, k, v)
    check("C15 the new door is in the activity log's closed list of endpoints", "local-request-save" in D.ENDPOINTS, None)
    mab = __import__("make_app_bundle")
    check("C16 the new tool travels in the app: ryagram_local_requests.py is a runtime tool of the bundle", "ryagram_local_requests.py" in mab.RUNTIME_TOOLS and (HERE.parent / "tools" / "ryagram_local_requests.py").is_file(), None)
    importers = [p.name for p in (HERE.parent / "tools").glob("*.py") if re.search(r"^\s*import ryagram_local_requests\b", p.read_text(encoding="utf-8", errors="replace"), re.M)]
    check("C17 every program that imports it travels in the app too", importers and all(n in mab.RUNTIME_TOOLS for n in importers), importers)
    src_all = "".join((HERE.parent / "tools" / n).read_text(encoding="utf-8") for n in ("ryagram_local_requests.py",))
    check("C18 the module names no network, process or upload (standard library: hashlib, json, os, re, threading, pathlib only)", not re.search(r"urllib|http\.client|socket|subprocess|import requests|signin|put_file|upload", re.sub(r'""".*?"""', "", src_all, flags=re.S)), None)

# ======================================================================================= D
print("D. the page")
if D is not None:
    js = D.maker_js()
    css = D.CSS
    test_src = (HERE / "test_app_calibrate.py").read_text(encoding="utf-8")
    MOCK = test_src.split('MOCK = r"""')[1].split('"""')[0]

    def grab(src, marker):
        s0 = src.find(marker)
        if s0 < 0:
            return ""
        depth, i, opened = 0, s0, False
        while i < len(src):
            depth += (src[i] == "{") - (src[i] == "}")
            opened = opened or depth > 0
            i += 1
            if opened and depth == 0:
                break
        return src[s0:i]

    nr_src = grab(js, "function newRequestView(onSaved) {")
    dl_src = grab(js, "function drawLocal(r) {")
    dr_src = grab(js, "function drawRequests(r) {")
    cv_src = grab(js, "function calibrateView(x) {")
    page = D.PAGE
    check("D1 the page script has the box and the list made here", "async function save()" in nr_src and "'/api/local-request-save'" in nr_src and "localSig" in js and "list.map(x =>" in dl_src, (len(nr_src), len(dl_src)))
    check("D2 a press the browser did not make itself saves nothing (isTrusted), and the list is drawn from the answer of the list's own question", "onclick: ev => { if (!ev.isTrusted) return; save(); }" in nr_src and "drawLocal(r);" in dr_src, None)
    check("D3 the page writes no markup for them (no innerHTML, no inline style, no setAttribute style)", ".innerHTML" not in nr_src + dl_src and "setAttribute('style'" not in nr_src + dl_src and 'style="' not in (page.split('id="newreq"')[1].split("</section>")[0]), None)
    check("D4 the section is in the page (hidden until the list says this computer is signed in), with its own heading, and the stylesheet has its rules", 'id="newreq"' in page and 'aria-labelledby="h-newreq"' in page and re.search(r'<section class="logbox" id="newreq"[^>]* hidden>', page) is not None and ".newreq-form" in css and "#newreq-list" in css, None)
    check("D5 it sits beside What your AI asked for, after it, in the same page", page.index('id="airq"') < page.index('id="newreq"') < page.index('id="links"'), None)
    JS = MOCK + r"""
const DOM = {}; const $ = id => (DOM[id] = DOM[id] || { id, hidden: true, textContent: '', kids: [], replaceChildren(...k) { this.kids = k.flat(); } });
const runCalls = []; function runBlock(x) { runCalls.push(x.project_id); return el('div', { class: 'runreq-stub' }, (x.ui && x.ui.summary) || ''); }      // the real block puts the summary in its row line
let refreshed = 0; function refreshRequests() { refreshed++; }
%s
%s
(async () => {
  const out = {};
  RESP['/api/local-request-save'] = { saved: true, project_id: '00000000-0000-0000-0000-000000000000', words: 'SAVEDWORDS' };
  const nr = newRequestView(() => { refreshed++; });
  const find1 = (pred) => find(nr.node, pred)[0];
  const phrase = find1(n => n.tag === 'input' && n.attrs.type === 'text'), area = find1(n => n.tag === 'textarea'), order = find1(n => n.tag === 'input' && n.attrs.type === 'checkbox'), go = find1(n => n.tag === 'button');
  out.labels = find(nr.node, n => n.tag === 'label').map(n => words(n).trim()); out.goWords = words(go).trim(); out.note = words(nr.node);
  out.ids = [phrase.attrs.id, area.attrs.id, order.attrs.id];
  phrase.value = 'purple banana'; area.value = ' Holiday Clips \n\n Birthday Tapes \r\n'; order.checked = false;
  go.attrs.onclick({ isTrusted: false }); await tick();
  out.syntheticCalls = CALLS.length;
  go.attrs.onclick({ isTrusted: true }); await tick();
  out.calls = CALLS.slice(); out.msg = find1(n => n.attrs && n.attrs.id === 'newreq-msg').textContent; out.cleared = [phrase.value, area.value, order.checked]; out.refreshed = refreshed; out.goDisabled = go.disabled;
  phrase.value = 'x'; area.value = 'a'; order.checked = true; CALLS.length = 0;
  RESP['/api/local-request-save'] = new Error('NOT SAVED WORDS');
  go.attrs.onclick({ isTrusted: true }); await tick();
  out.calls2 = CALLS.slice(); out.msg2 = find1(n => n.attrs && n.attrs.id === 'newreq-msg').textContent; out.kept = [phrase.value, area.value, order.checked]; out.goDisabled2 = go.disabled; out.refreshed2 = refreshed;
  // the list made here
  const R = (list, on) => ({ on, local: list });
  const X = { project_id: '00000000-1111-0222-3333-444444444444', phrase: 'purple banana', search: 'every', folders: ['A'], local: true };
  drawLocal(null); out.hiddenNull = $('newreq').hidden;
  drawLocal({ on: false, local: [X] }); out.hiddenOff = $('newreq').hidden;
  drawLocal({ on: true }); out.hiddenNoList = $('newreq').hidden;
  drawLocal(R([], true)); out.shownEmpty = !$('newreq').hidden; out.headEmpty = $('newreq-h').hidden; out.rowsEmpty = $('newreq-list').kids.length;
  drawLocal(R([X, { ...X, project_id: '00000000-1111-0222-3333-444444444445', phrase: 'second', search: 'words' }], true));
  out.shown = !$('newreq').hidden; out.head = $('newreq-h').hidden; out.rows = $('newreq-list').kids.map(k => words(k).replace(/\s+/g, ' ').trim()); out.runCalls = runCalls.slice();
  drawLocal(R([X, { ...X, project_id: '00000000-1111-0222-3333-444444444445', phrase: 'second', search: 'words' }], true)); out.runCallsAgain = runCalls.length;
  console.log(JSON.stringify(out));
})();
""" % (nr_src, dl_src.replace("function drawLocal(r) {", "let localSig = '';\nfunction drawLocal(r) {", 1))
    if not shutil.which("node") or not (nr_src and dl_src):
        print("SKIPPED  D6 to D13 the box runs in node (no node on PATH, or the function was not found): NOT RUN, not a pass")
        FAILS.append("node missing")
    else:
        with tempfile.TemporaryDirectory() as tmp, guard():
            jf = Path(tmp) / "nr.js"
            jf.write_text(JS, encoding="utf-8")
            r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:  # noqa: BLE001
            o = {"error": (r.stdout + r.stderr)[-500:]}
        check("D6 the box has a words field, a folder-names field, one switch, a Save button, and says nothing is sent", o.get("labels") == ["Words to look for", "Folder names, one on each line", "Find the words in this order, one place each"] and o.get("goWords") == "Save" and "Nothing is sent." in o.get("note", ""), o)
        check("D7 a press the browser did not make itself sends nothing; a real press sends the words, the names one by one (blanks and spaces gone) and the switch, and nothing else", o.get("syntheticCalls") == 0
              and o.get("calls") == [["/api/local-request-save", {"phrase": "purple banana", "folders": ["Holiday Clips", "Birthday Tapes"], "search": "every"}]], o)
        check("D8 after a save the app's words are shown, the fields are cleared, the list is asked for again, and the button is open again", o.get("msg") == "SAVEDWORDS" and o.get("cleared") == ["", "", False] and o.get("refreshed") == 1 and o.get("goDisabled") is False, o)
        check("D9 the switch sends 'words' when ticked, and a refusal shows the app's sentence, keeps what the person typed, and does not ask for the list again", o.get("calls2") == [["/api/local-request-save", {"phrase": "x", "folders": ["a"], "search": "words"}]] and o.get("msg2") == "NOT SAVED WORDS" and o.get("kept") == ["x", "a", True] and o.get("goDisabled2") is False and o.get("refreshed2") == 1, o)
        check("D10 the section stays hidden when the list is not there, or this computer is not signed in, and shows (without the heading) when signed in with nothing made here", o.get("hiddenNull") is True and o.get("hiddenOff") is True and o.get("hiddenNoList") is True and o.get("shownEmpty") is True and o.get("headEmpty") is True and o.get("rowsEmpty") == 0, o)
        check("D11 each request made here is a row with the same words as a read one, newest first as the app sent them, each with its own Plan, Check and Build block", o.get("shown") is True and o.get("head") is False and o.get("rows") == ["A compilation of every time: \u201cpurple banana\u201d", "A compilation of the words: \u201csecond\u201d"] and o.get("runCalls") == ["00000000-1111-0222-3333-444444444444", "00000000-1111-0222-3333-444444444445"], o)
        check("D12 the same list again is not drawn again (a run that is going keeps its block)", o.get("runCallsAgain") == 2, o)
    JSC = MOCK + r"""
%s
(async () => {
  const out = {}; const x = { project_id: 'p-1' };
  const V = %s;
  RESP['/api/calibrate'] = V;
  for (const local of [false, true]) {
    CALLS.length = 0;
    RESP['/api/calibrate'] = { ...V, local };
    const cv = calibrateView(x); cv.ensureLoaded(); await tick();
    out['optin_' + local] = find(cv.node, n => n.attrs && n.attrs.class === 'calibrate-optin').length;
    out['send_' + local] = find(cv.node, n => n.tag === 'button' && words(n).trim() === 'Send my answers').length;
    out['box_' + local] = find(cv.node, n => n.tag === 'input' && n.attrs.type === 'checkbox').length;
    out['rows_' + local] = find(cv.node, n => n.tag === 'li').length;
    out['prog_' + local] = words(cv.node).replace(/\s+/g, ' ');
  }
  console.log(JSON.stringify(out));
})();
""" % (cv_src, json.dumps({"available": True, "title": "Check your matches", "intro": "INTRO", "hint": "HINT", "phrase": "purple banana", "confirmed": 1, "rejected": 0, "needed": 10, "progress_words": "Confirmed: 1.", "complete": False,
                           "opt_in": False, "optin_words": "OPTINWORDS", "optin_note": "OPTINNOTE", "sent": False, "can_send": False, "send_words": "SENDWORDS", "send_label": "Send my answers",
                           "items": [{"n": 1, "id": "aaaaaaaaaaaa", "phrase": "purple banana", "answer": None, "unplayable": False}]}))
    if shutil.which("node") and cv_src:
        with tempfile.TemporaryDirectory() as tmp, guard():
            jf = Path(tmp) / "cal.js"
            jf.write_text(JSC, encoding="utf-8")
            r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:  # noqa: BLE001
            o = {"error": (r.stdout + r.stderr)[-500:]}
        check("D13 CONTROL: a request the AI wrote still shows the opt-in, its words and the Send button", o.get("optin_false") == 1 and o.get("send_false") == 1 and o.get("box_false") == 1 and "OPTINWORDS" in o.get("prog_false", ""), o)
        check("D14 a request written here shows the matches and the count, and no opt-in, no checkbox, no Send button and none of their words", o.get("optin_true") == 0 and o.get("send_true") == 0 and o.get("box_true") == 0 and o.get("rows_true") == 1 and "OPTINWORDS" not in o.get("prog_true", "") and "SENDWORDS" not in o.get("prog_true", "") and "Confirmed: 1." in o.get("prog_true", ""), o)
    else:
        print("SKIPPED  D13 D14 the matches card runs in node (no node on PATH): NOT RUN, not a pass")
        FAILS.append("node missing")

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
