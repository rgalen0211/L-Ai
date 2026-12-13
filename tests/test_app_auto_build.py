"""FACES 12-06: the per-request switch "Build automatically when the plan is ready" on a compilation request's card. Invented names, folders and a made-up draft only; no engine, no speech model, no network,
no browser (the page half is in tools/check-ai-card-chrome.py, in real Chrome).

    A  the settings: off by default, kept in the app's own file on this computer, read back, bad ids dropped
    B  the switch's view and its setter: compilations only (a song request has none and is refused), a real yes or no, nothing sent
    C  a plan made with the switch on is due ONE automatic Build; a plan made with it off, or whose switch was turned on after it was ready, is not (no retroactive firing)
    D  one plan, at most one automatic Build (a claim is used up at once, also when the Build is then refused); the switch turned off again, a plan with no places, a page that is not open, a missing folder: no automatic Build
    E  the app's own doors over real HTTP on 127.0.0.1: request-auto-build, request-build with and without "auto", and the card's view
    F  what is sent: nothing about the switch reaches the site (no call, no report key)
    py -I -B tests/test_app_auto_build.py          (exit 0 = every check passed)
Must-fails: tests/test_app_auto_build_mutants.py plants one fault at a time on a scratch copy."""
from __future__ import annotations

import http.client
import inspect
import io
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import desktop_maker as D  # noqa: E402
import ryagram_requests as RR  # noqa: E402

RR._nap = lambda s: None
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


PID = "11111111-2222-3333-4444-555555555555"
SONG_PID = "99999999-8888-7777-6666-555555555555"
SHA = "ab" * 32
NAMES = ["Holiday Clips", "Birthday Tapes"]
FILES = ["a.mp4", "b.mp4"]
BASE_REQ = {"schema": "ryagram.compilation-request/0", "phrase": "purple banana", "search": "every", "folders": NAMES, "song": False, "clean_cuts": False, "rules": []}
CALLS = []
PLACES = [6]


class FakeProc:
    def __init__(self, rc):
        self.returncode, self.stdout, self.stderr = rc, io.StringIO(""), io.StringIO("")

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = -9


def arg(cmd, flag):
    return next(c[len(flag) + 1:] for c in cmd if c.startswith(flag + "="))


def popen(cmd, **kw):
    CALLS.append("plan" if "draft-request" in cmd else "build" if "build-edit" in cmd else "other")
    if "draft-request" in cmd:
        n = PLACES[0]
        clips = [{"file_name": FILES[i % 2], "in_s": 2.0 + i * 5, "out_s": 4.0 + i * 5, "text": "purple banana"} for i in range(n)]
        edit = {"schema": "ryagram.edit/0", "mode": "compilation", "clips": clips, "effects": {"padding": {"lead_ms": 120, "trail_ms": 160}}}
        Path(arg(cmd, "--out")).write_text(json.dumps({"schema": "ryagram.request-draft/0", "found": n, "edit": edit}), encoding="utf-8")
        Path(arg(cmd, "--report-file")).write_text(json.dumps({"project_id": arg(cmd, "--project"), "request_sha256": "cd" * 32, "state": "done", "matches": n, "clips": n, "film_seconds": 9.0, "error_code": None}) + "\n", encoding="utf-8")
        return FakeProc(0)
    if "build-edit" in cmd:
        Path(arg(cmd, "--out")).write_bytes(b"film")
        p = FakeProc(0)
        p.stdout = io.StringIO("built x.mp4 (9.0 s) from 6 clip(s); receipt beside it\n")
        return p
    raise AssertionError("unexpected command")


class SignIn:
    """Stand-in for the app's SignIn: serves two requests (a plain compilation and a SONG one) and records every other call the app would make."""

    def __init__(self):
        self.calls, self._n = [], 0

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        if route == RR.ROUTE:
            return 200, {"requests": [{"project_id": PID, "title": "Family", "request": BASE_REQ, "sha256": SHA, "updated_at": "2026-12-06T10:00:00Z"},
                                      {"project_id": SONG_PID, "title": "Song", "request": {**BASE_REQ, "song": True, "phrase": "la la la"}, "sha256": "cd" * 32, "updated_at": "2026-12-06T10:00:00Z"}]}
        self.calls.append((method, route, json.loads(json.dumps(body))))
        self._n += 1
        return 200, {"run_id": self._n}


def make_runner(tmp, settings=None, grace=1e6, names_chosen=True):
    settings = settings or RR.RequestSettings(Path(tmp) / "work" / "request-settings.json")
    si = SignIn()
    airq = RR.AiRequests(si, clock=lambda: 1e9)
    airq.status(force=True)
    fm = RR.FolderMap(Path(tmp) / "request-folders.json")
    have = {}
    for nm in NAMES:
        d = Path(tmp) / "Users" / "Ana" / ("Private_" + nm.replace(" ", "_"))
        d.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            (d / f).write_bytes(b"not a real video")
        have[nm] = str(d)
        if names_chosen:
            fm.set(PID, nm, d)
    run = RR.RequestRunner(airq, si, fm, engine_dir=tmp, work_dir=Path(tmp) / "work", out_dir=Path(tmp) / "films", popen=popen, kill=lambda p: p.kill(), poll_s=0.01,
                           probe=lambda: (0, "usage: ryagram.local draft-request [--report-file REPORT_FILE] [--project PROJECT] [--preview] [--request-sha256 HEX] request"), state_file=Path(tmp) / "open.json",
                           page_grace_s=grace, reap_s=0.02, today=lambda: "2026-12-06", settings=settings)
    return si, run


def refused(fn, *a):
    try:
        fn(*a)
    except RR.RunRefused as e:
        return str(e)
    except Exception as e:  # noqa: BLE001
        return "CRASH " + repr(e)
    return None


# ======================================================================================= A
print("A. the settings")
with tempfile.TemporaryDirectory() as tmp:
    f = Path(tmp) / "s.json"
    s = RR.RequestSettings(f)
    check("A1 the switch is off for every request until the person turns it on", s.auto_build(PID) is False and s.auto_build("x") is False, None)
    s.set_auto_build(PID, True)
    check("A2 turning it on is remembered for that request only", s.auto_build(PID) is True and s.auto_build(SONG_PID) is False, None)
    s2 = RR.RequestSettings(f)
    check("A3 it is read back from the app's own file after a restart", s2.auto_build(PID) is True and s2.hole_pass is True, f.read_text(encoding="utf-8") if f.exists() else "no file")
    s2.set_hole_pass(False)
    s3 = RR.RequestSettings(f)
    check("A4 the second-listen choice and the switch live side by side in the one file", s3.auto_build(PID) is True and s3.hole_pass is False, f.read_text(encoding="utf-8"))
    s3.set_auto_build(PID, False)
    check("A5 turning it off is remembered", RR.RequestSettings(f).auto_build(PID) is False and "auto_build" not in f.read_text(encoding="utf-8"), f.read_text(encoding="utf-8"))
    f.write_text(json.dumps({"schema": RR.RequestSettings.SCHEMA, "hole_pass": True, "auto_build": [PID, 5, "bad id with spaces", "../x", None, "a" * 80, "local-abc"]}), encoding="utf-8")
    s4 = RR.RequestSettings(f)
    check("A6 an odd file keeps only plain ids (a number, spaces, a path and an over-long id are dropped)", s4.auto_build(PID) and s4.auto_build("local-abc") and not s4.auto_build("../x") and not s4.auto_build("bad id with spaces") and len(s4._auto) == 2, s4._auto)
    f.write_text("not json", encoding="utf-8")
    check("A7 a damaged file means every switch is off", RR.RequestSettings(f).auto_build(PID) is False, None)
    big = RR.RequestSettings(Path(tmp) / "big.json")
    for i in range(RR.AUTO_CAP + 20):
        big.set_auto_build(f"id-{i}", True)
    check("A8 the list of remembered requests has a cap", len(big._auto) == RR.AUTO_CAP and big.auto_build(f"id-{RR.AUTO_CAP + 19}") and not big.auto_build("id-0"), len(big._auto))
    check("A9 nothing in the settings class reaches a network or a process", not any(w in inspect.getsource(RR.RequestSettings) for w in ("signin", "urllib", "socket", "subprocess", "requests.")), None)

# ======================================================================================= B
print("B. the switch's view and setter")
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    v = run.auto_build_view(PID)
    check("B1 a plain compilation request has the switch, off, with the exact label and no sentence", v == {"available": True, "on": False, "label": "Build automatically when the plan is ready", "note": ""}, v)
    v2 = run.set_auto_build(PID, True)
    check("B2 turned on, its view says so, in the one plain sentence", v2["on"] is True and v2["note"] == "This will build as soon as the plan is ready.", v2)
    check("B3 a SONG request has no switch (available false, nothing else)", run.auto_build_view(SONG_PID) == {"available": False}, run.auto_build_view(SONG_PID))
    e = refused(run.set_auto_build, SONG_PID, True)
    check("B4 turning it on for a SONG request is refused, in words, and nothing is kept", e and "song" in e.lower() and not run.settings.auto_build(SONG_PID), e)
    check("B5 a request that is not on the list is refused", refused(run.set_auto_build, "00000000-0000-0000-0000-000000000000", True) == RR.AUTO_GONE, None)
    check("B6 only a real yes or no counts (a string, a number, none)", all(refused(run.set_auto_build, PID, x) == "Bad request." for x in ("yes", 1, None, "true")) and run.settings.auto_build(PID) is True, None)
    check("B7 turned off again", run.set_auto_build(PID, False)["on"] is False and not run.settings.auto_build(PID), None)

# ======================================================================================= C
print("C. which plans are due an automatic Build")


def plan_done(run, pid=PID):
    run.touch()
    run.plan(pid)
    run.join(10)


with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    run.set_auto_build(PID, True)
    plan_done(run)
    st = run.status()
    check("C1 a plan made while the switch is on is ready and due its one automatic Build", st["state"] == "drafted" and st.get("auto_due") is True, st)
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    plan_done(run)
    st = run.status()
    check("C2 a plan made with the switch off is ready and is NOT due one", st["state"] == "drafted" and "auto_due" not in st, st)
    run.set_auto_build(PID, True)
    st = run.status()
    check("C3 turning the switch on AFTER the plan is ready does not fire (no retroactive Build): the plan waits for the person's own press", st["state"] == "drafted" and "auto_due" not in st and CALLS.count("build") == 0, st)
    check("C4 ... and a claim for it is refused", refused(run.auto_claim, PID) == RR.AUTO_REFUSED, None)
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    run.touch()
    run.plan(PID)
    run.set_auto_build(PID, True)
    run.join(10)
    check("C5 a switch turned on at any time before the plan is ready (here right after Plan was pressed) counts", run.status().get("auto_due") is True, run.status())

# ======================================================================================= D
print("D. one plan, one automatic Build, and when none")
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    run.set_auto_build(PID, True)
    plan_done(run)
    CALLS.clear()
    check("D1 the claim is accepted once", refused(run.auto_claim, PID) is None, None)
    check("D2 a second claim for the same plan is refused at once (the claim is used up)", refused(run.auto_claim, PID) == RR.AUTO_REFUSED and "auto_due" not in run.status(), run.status())
    check("D3 a claim does not start a build by itself (the page's Build call does)", CALLS.count("build") == 0 and run.status()["state"] == "drafted", CALLS)
    run.build(PID)
    run.join(10)
    check("D4 the Build the claim allowed made exactly one film", CALLS.count("build") == 1 and run.status()["state"] == "built", (CALLS, run.status()))
    check("D4b the film an automatic Build made is marked as automatic in the card's view (so the card shows the list of matches for review)", run.status().get("auto_built") is True, run.status())
    check("D5 once built, nothing is due again and a claim is refused", "auto_due" not in run.status() and refused(run.auto_claim, PID) == RR.AUTO_REFUSED, None)
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    run.set_auto_build(PID, True)
    plan_done(run)
    run.set_auto_build(PID, False)
    check("D6 the switch turned off again before the claim: nothing is due and a claim is refused", "auto_due" not in run.status() and refused(run.auto_claim, PID) == RR.AUTO_REFUSED, run.status())
    run.set_auto_build(PID, True)
    check("D6b ... turned on again before any claim, the plan that was made while it was on is still due its one", refused(run.auto_claim, PID) is None and refused(run.auto_claim, PID) == RR.AUTO_REFUSED, None)
PLACES[0] = 0
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    run.set_auto_build(PID, True)
    plan_done(run)
    st = run.status()
    check("D7 a plan that found no places is not built by itself (the person decides)", "auto_due" not in st and refused(run.auto_claim, PID) == RR.AUTO_REFUSED, st)
PLACES[0] = 6
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp, grace=60.0)
    run.set_auto_build(PID, True)
    run.last_seen = time.time() - 600
    run.job = None
    run.plan(PID)
    run.last_seen = time.time() - 600          # nobody has asked about it for ten minutes: the page is not open
    run.join(10)
    check("D8 a plan that finished while the page was not open is not built by itself", run.status()["state"] == "drafted" and "auto_due" not in run.status(), run.status())
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    run.settings.set_auto_build(SONG_PID, True)       # forced into the file by hand: the setter would refuse it
    check("D10 a song request with its switch forced on has none: its view says unavailable", run.auto_build_view(SONG_PID) == {"available": False}, None)
    run.job = {"kind": "plan", "project_id": SONG_PID, "state": "drafted", "rep": type("R", (), {"final": False})(), "names": NAMES, "auto": True, "auto_taken": False, "draft": "x"}
    check("D11 even a hand-made ready plan for a song request with the flag set is not due and a claim is refused", refused(run.auto_claim, SONG_PID) == RR.AUTO_REFUSED and run._auto_due(run.job) is False, run.job)
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp, names_chosen=False)
    run.set_auto_build(PID, True)
    run.touch()
    CALLS.clear()
    e = refused(run.plan, PID)
    run.join(10)
    st = run.status()
    check("D12 with no folder chosen Plan does not start, so nothing is ever due", st.get("state") == "failed" and "auto_due" not in st and CALLS.count("build") == 0, st)

with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    plan_done(run)
    run.build(PID)
    run.join(10)
    check("D13 a film the person's own press of Build made is NOT marked automatic (its list of matches stays behind Details as before)", run.status()["state"] == "built" and "auto_built" not in run.status(), run.status())
    run.settings.set_auto_build(PID, True)
    plan_done(run)
    check("D14 a plan that is merely ready (claim not made) is not marked automatic", "auto_built" not in run.status(), run.status())

# ======================================================================================= E
print("E. the doors over HTTP")
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    saved = {k: D.STATE.get(k) for k in ("runner", "port", "token", "activity", "job", "out", "songrunner")}
    D.STATE.update(runner=run, token="tok-auto", job=None, activity=D.ActivityLog(tmp, enabled=False), out=Path(tmp) / "films", songrunner=None)
    srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
    D.STATE["port"] = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def http_(method, path, body=None, token="tok-auto"):
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
        h = {"Content-Type": "application/json"}
        if token is not None:
            h["X-Maker-Token"] = token
        c.request(method, path, json.dumps(body) if body is not None else None, h)
        r = c.getresponse()
        data = r.read()
        c.close()
        try:
            return r.status, json.loads(data or b"{}")
        except ValueError:
            return r.status, {}
    try:
        CALLS.clear()
        s, v = http_("GET", f"/api/request-run?project={PID}")
        check("E1 the card's view carries the switch (off, exact label)", s == 200 and v.get("auto") == {"available": True, "on": False, "label": "Build automatically when the plan is ready", "note": ""}, (s, v.get("auto")))
        s, v = http_("GET", f"/api/request-run?project={SONG_PID}")
        check("E2 a song request's view says the switch is not available", s == 200 and v.get("auto") == {"available": False}, (s, v.get("auto")))
        s, v = http_("POST", "/api/request-auto-build", {"project_id": SONG_PID, "on": True})
        check("E3 the door refuses the switch for a SONG request (400) and keeps nothing", s == 400 and not run.settings.auto_build(SONG_PID), (s, v))
        bad = [http_("POST", "/api/request-auto-build", b)[0] for b in ({"project_id": PID, "on": "yes"}, {"project_id": PID}, {"on": True}, {"project_id": PID, "on": True, "x": 1}, {"project_id": "nope", "on": True})]
        check("E4 the door refuses a text answer, a missing key, no project, an extra key and a bad id (400)", bad == [400] * 5 and not run.settings.auto_build(PID), bad)
        check("E5 a wrong token is refused (403)", http_("POST", "/api/request-auto-build", {"project_id": PID, "on": True}, token="wrong")[0] == 403 and not run.settings.auto_build(PID), None)
        s, v = http_("POST", "/api/request-auto-build", {"project_id": PID, "on": True})
        check("E6 a good press turns it on and answers with the view", s == 200 and v.get("on") is True and v.get("note") == "This will build as soon as the plan is ready.", (s, v))
        s1, v1 = http_("POST", "/api/request-build", {"project_id": PID, "auto": True})
        check("E7 an automatic Build before any plan is refused (400) and starts nothing", s1 == 400 and CALLS.count("build") == 0, (s1, v1))
        plan_done(run)
        s, v = http_("GET", f"/api/request-run?project={PID}")
        check("E9 after Plan the view says the plan is ready and due its one automatic Build", v["run"]["state"] == "drafted" and v["run"].get("auto_due") is True, v["run"])
        bad = [http_("POST", "/api/request-build", b)[0] for b in ({"project_id": PID, "auto": False}, {"project_id": PID, "auto": "yes"}, {"project_id": PID, "auto": 1}, {"project_id": PID, "x": 1})]
        check("E8 with a plan waiting, 'auto' must be exactly true and no other key is taken (400), and nothing is built", bad == [400] * 4 and CALLS.count("build") == 0, (bad, CALLS))
        s2, _ = http_("POST", "/api/request-build", {"project_id": PID, "auto": True})
        run.join(10)
        check("E10 the automatic Build starts exactly one build", s2 == 200 and CALLS.count("build") == 1 and run.status()["state"] == "built", (s2, CALLS))
        s_, v_ = http_("GET", f"/api/request-run?project={PID}")
        check("E10b the card's view says the finished film was built automatically", v_["run"].get("auto_built") is True, v_["run"])
        s3, v3 = http_("POST", "/api/request-build", {"project_id": PID, "auto": True})
        check("E11 asking again for the same plan is refused in words (400) and builds nothing more", s3 == 400 and "own press" in v3.get("error", "") and CALLS.count("build") == 1, (s3, v3))
        # a plan made with the switch off: only a plain press builds
        run.set_auto_build(PID, False)
        CALLS.clear()
        plan_done(run)
        s4, v4 = http_("POST", "/api/request-build", {"project_id": PID, "auto": True})
        check("E12 with the switch off, an automatic Build is refused (400) however it is asked", s4 == 400 and CALLS.count("build") == 0, (s4, v4))
        s5, _ = http_("POST", "/api/request-build", {"project_id": PID})
        run.join(10)
        check("E13 the person's own press of Build still works as before", s5 == 200 and CALLS.count("build") == 1, (s5, CALLS))
        # the claim is used up even when the door then refuses to start (something else is running)
        run.set_auto_build(PID, True)
        CALLS.clear()
        plan_done(run)
        D.STATE["job"] = {"proc": type("P", (), {"poll": staticmethod(lambda: None)})()}
        s6, v6 = http_("POST", "/api/request-build", {"project_id": PID, "auto": True})
        D.STATE["job"] = None
        s7, v7 = http_("POST", "/api/request-build", {"project_id": PID, "auto": True})
        check("E14 an automatic Build that the door refuses (something else is running) uses the claim up: the plan waits for the person's press, and the second ask is refused", s6 == 400 and s7 == 400 and "own press" in v7.get("error", "") and CALLS.count("build") == 0, (s6, v6, s7, v7))
        s8, _ = http_("POST", "/api/request-build", {"project_id": PID})
        run.join(10)
        check("E15 and the person's own press then builds it", s8 == 200 and CALLS.count("build") == 1, (s8, CALLS))
    finally:
        srv.shutdown()
        D.STATE.update(saved)
    check("E16 the new door is in the activity log's closed list of endpoints", "request-auto-build" in D.ENDPOINTS, None)

# ======================================================================================= F
print("F. nothing about the switch is sent")
with tempfile.TemporaryDirectory() as tmp:
    si, run = make_runner(tmp)
    before = len(si.calls)
    run.set_auto_build(PID, True)
    run.set_auto_build(PID, False)
    run.set_auto_build(PID, True)
    run.auto_build_view(PID)
    check("F1 turning the switch on and off sends nothing to the site", len(si.calls) == before, si.calls[before:])
    plan_done(run)
    run.auto_claim(PID)
    run.build(PID)
    run.join(10)
    blob = json.dumps(si.calls)
    check("F2 a plan and an automatic Build report to the site exactly as a manual one does: no report mentions the switch", "auto" not in blob.lower() and PID in blob, blob[:200])
    check("F3 the site's report keys are the ten they were plus AUTOPILOT 12-13 hits_confirmed, none of them about the switch", len(RR.REPORT_KEYS) == 11 and RR.REPORT_KEYS[-1] == "hits_confirmed" and not any("auto" in k for k in RR.REPORT_KEYS), RR.REPORT_KEYS)
    src_ = inspect.getsource(RR.RequestRunner.set_auto_build) + inspect.getsource(RR.RequestRunner.auto_build_view) + inspect.getsource(RR.RequestRunner.auto_claim)
    check("F4 the three switch methods never touch the sign-in object or a send function", "signin" not in src_ and "_send" not in src_ and "report_run" not in src_, None)
    check("F5 the settings file holds only the second-listen choice and the ids of requests whose switch is on", set(json.loads(Path(run.settings.path).read_text(encoding="utf-8"))) <= {"schema", "hole_pass", "auto_build"} if run.settings.path else True, None)

print()
print("FAILED: " + str(len(FAILS)) + " " + "; ".join(FAILS) if FAILS else "all passed")
sys.exit(1 if FAILS else 0)
