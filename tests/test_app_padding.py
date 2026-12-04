"""CONNECT 12-03 (Ryan's walk 4 finding 3): 'Start earlier' and 'End later' for ALL clips, on the Check-each-match step. Invented clips and a made-up draft only; nothing is cut by a real ffmpeg.

    A  tools/ryagram_padding.py: the two numbers, the windows, the clamps, the draft's edit list moved and not changed in place
    B  the Check-each-match clip is cut with the chosen padding (default = the draft's own window), and the answer's listening time follows it
    C  the runner keeps the choice with the draft; Build writes the moved edit list, plans nothing again, and an untouched Build is the draft byte for byte
    D  the app's door (/api/calibrate-pad) over real HTTP on 127.0.0.1, and the view carries the sliders only while the draft waits for Build
    E  the page's sliders, run in node: a person's press only, the replay, the clip is heard again before an answer
Must-fails: tests/app_padding_mutants.py plants one fault at a time."""
from __future__ import annotations

import http.client
import io
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ryagram_calibrate as C  # noqa: E402
import ryagram_padding as P  # noqa: E402
import ryagram_requests as RR  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


# ======================================================================================= A
print("A. the module")
check("A1 a value is a number from 0 to 3 on the 0.01 grid; text, a bool, nan, inf and out of range are refused", P.clean(0) == 0.0 and P.clean(3) == 3.0 and P.clean(1.234) == 1.23 and P.clean("1") is None and P.clean(True) is None and P.clean(float("nan")) is None
      and P.clean(float("inf")) is None and P.clean(-0.01) is None and P.clean(3.01) is None, [P.clean(x) for x in (0, 3, 1.234, "1", True, -0.01, 3.01)])
try:
    P.choice(0.1, "x")
    check("A2 a choice with a bad number is refused in words", False)
except P.PaddingError as e:
    check("A2 a choice with a bad number is refused in words", "0 to 3" in str(e), str(e))
check("A3 a draft with no padding says today's 0.12 and 0.16; one that says another number is believed", P.baked({}) == (0.12, 0.16) and P.baked({"effects": {"padding": {"lead_ms": 200, "trail_ms": 280}}}) == (0.2, 0.28)
      and P.baked({"effects": {"padding": {"lead_ms": -5, "trail_ms": "x"}}}) == (0.12, 0.16), None)
CL = {"id": "c1", "file_name": "F/a.mp4", "in_s": 10.0, "out_s": 11.5, "words": [{"w": "x", "s": 10.12, "e": 10.5}, {"w": "y", "s": 10.6, "e": 11.34}]}
check("A4 the default choice gives the draft's own window", P.window(CL, 0.12, 0.16, 0.12, 0.16) == (10.0, 11.5), P.window(CL, 0.12, 0.16, 0.12, 0.16))
check("A5 start earlier moves the start back by the difference, end later moves the end on", P.window(CL, 0.62, 0.16, 0.12, 0.16) == (9.5, 11.5) and P.window(CL, 0.12, 1.16, 0.12, 0.16) == (10.0, 12.5), (P.window(CL, 0.62, 0.16, 0.12, 0.16), P.window(CL, 0.12, 1.16, 0.12, 0.16)))
check("A6 0 before and 0 after stop at the matched words, never inside them", P.window(CL, 0.0, 0.0, 0.12, 0.16) == (10.12, 11.34), P.window(CL, 0.0, 0.0, 0.12, 0.16))
CLW = {"id": "cw", "file_name": "F/a.mp4", "in_s": 10.0, "out_s": 11.5, "words": [{"w": "x", "s": 10.12, "e": 10.5}, {"w": "y", "s": 10.6, "e": 11.45}]}
check("A6b a last word that ends later than the draft's end less the trailing padding stays whole: 0 after ends at that word, not inside it", P.window(CLW, 0.12, 0.0, 0.12, 0.16) == (10.0, 11.45), P.window(CLW, 0.12, 0.0, 0.12, 0.16))
CL0 = {"id": "c0", "file_name": "F/a.mp4", "in_s": 0.0, "out_s": 1.0, "words": [{"w": "x", "s": 0.05, "e": 0.8}]}
check("A7 a clip at the very start of its file: 0 before keeps the first word (the draft's window had been cut short), and more before never goes below 0", P.window(CL0, 0.0, 0.16, 0.12, 0.16)[0] == 0.05 and P.window(CL0, 3.0, 0.16, 0.12, 0.16)[0] == 0.0, P.window(CL0, 0.0, 0.16, 0.12, 0.16))
check("A8 the end stops at the end of the file when its length is known", P.window(CL, 0.12, 3.0, 0.12, 0.16, file_s=12.0) == (10.0, 12.0) and P.window(CL, 0.12, 3.0, 0.12, 0.16, file_s=None)[1] > 12.0, P.window(CL, 0.12, 3.0, 0.12, 0.16, file_s=12.0))
check("A9 a window that would be shorter than a clip can be keeps the draft's own", P.window({"id": "c", "in_s": 5.0, "out_s": 5.4, "words": []}, 0.0, 0.0, 0.12, 0.16) == (5.0, 5.4), None)
EDIT = {"schema": "x", "clips": [CL, {"id": "card-1", "slide": {"text": "T"}, "in_s": 0.0, "out_s": 3.0}, {"id": "picture-1", "slide": {"image_id": "i"}, "in_s": 0.0, "out_s": 3.0},
                                  {"id": "c2", "file_name": "F/b.mp4", "in_s": 20.0, "out_s": 21.0, "words": []}], "effects": {"padding": {"lead_ms": 120, "trail_ms": 160}, "other": 1}, "render": {"preset": "720p30"}}
snap = json.dumps(EDIT, sort_keys=True)
new = P.apply(EDIT, 0.62, 1.16)
check("A10 apply moves every video clip and leaves cards and pictures alone, and the draft is not changed in place", json.dumps(EDIT, sort_keys=True) == snap and new["clips"][0]["in_s"] == 9.5 and new["clips"][0]["out_s"] == 12.5 and new["clips"][3]["in_s"] == 19.5
      and new["clips"][3]["out_s"] == 22.0 and new["clips"][1] == EDIT["clips"][1] and new["clips"][2] == EDIT["clips"][2], new["clips"])
check("A11 apply writes the choice into effects.padding (milliseconds) and keeps every other key", new["effects"] == {"padding": {"lead_ms": 620, "trail_ms": 1160}, "other": 1} and new["render"] == EDIT["render"], new["effects"])
check("A12 the default choice returns an equal copy: today's film, byte for byte", json.dumps(P.apply(EDIT, 0.12, 0.16), sort_keys=True) == snap, None)
probed = []
P.apply(EDIT, 0.62, 0.16, probe=lambda n: probed.append(n))
check("A13 the file's length is asked only when an end gets longer", probed == [], probed)
P.apply(EDIT, 0.12, 0.66, probe=lambda n: probed.append(n))
check("A14 ... and once per file", sorted(str(x) for x in probed) == ["F/a.mp4", "F/b.mp4"], probed)


def boom(n):
    raise OSError("no ffprobe")


try:
    a15 = P.apply(EDIT, 0.12, 0.66, probe=boom)["clips"][0]["out_s"]
except Exception as e:  # noqa: BLE001
    a15 = repr(e)
check("A15 a probe that fails never refuses the build: the end is simply not clamped", a15 == 12.0, a15)
check("A16 seconds() adds the video clips only", P.seconds(EDIT) == 2.5, P.seconds(EDIT))

# ======================================================================================= B
print("B. the Check-each-match clip")
PID = "11111111-2222-3333-4444-555555555555"
SHA = "ab" * 32
NAMES = ["Holiday Clips", "Birthday Tapes"]
FILES = ("Wedding_Day2.mp4", "Bedtime_Story_7.mp4")


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


class SignIn:
    def __init__(self):
        self.calls = []

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        self.calls.append((method, route, json.loads(json.dumps(body))))
        return 200, {"ok": True}


def world(tmp):
    have, root = {}, Path(tmp) / "Users" / "Ana"
    for nm in NAMES:
        d = root / ("Private_" + nm.replace(" ", "_"))
        d.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            (d / f).write_bytes(b"not a real video")
        have[nm] = str(d)
    return have


def draft_clips(n=8):
    out = []
    for i in range(n):
        a = 2.0 + i * 5
        out.append({"id": f"c{i}", "file_name": f"{NAMES[i % 2]}/{FILES[i % 2]}", "in_s": a, "out_s": a + 1.5, "words": [{"w": "a", "s": round(a + 0.12, 3), "e": round(a + 0.6, 3)}, {"w": "b", "s": round(a + 0.65, 3), "e": round(a + 1.34, 3)}]})
    return out


CUTS = []


def cutter(src, start, end, dst):
    CUTS.append((round(start, 3), round(end, 3)))
    Path(dst).write_bytes(b"CUT%.3f-%.3f" % (start, end))
    return True


with tempfile.TemporaryDirectory() as tmp:
    have = world(tmp)
    clock = Clock()
    cal = C.Calibrate(Path(tmp) / "calibrate.json", Path(tmp) / "clips", SignIn(), clock=clock, cutter=cutter, framer=lambda *a: False, seed=3, prober=lambda p: 100.0)
    src = {"sha": SHA, "phrase": "purple banana", "clips": draft_clips(), "have": have}
    cal.ensure(PID, src, have)
    v = cal.view(PID, SHA)
    own = [i for i in cal._data["lists"][cal.key(PID, SHA)]["items"] if i["kind"] == "own"]
    check("B1 the list keeps each draft clip's own window and the span of its matched words", all("draft_in" in i and i.get("span") for i in own) and own[0]["draft_in"] == 2.0 and own[0]["span"] == [2.12, 3.34], own[0])
    ref0 = own[0]["ref"]
    CUTS.clear()
    cal.clip(PID, SHA, ref0, have, (0.12, 0.16, 0.12, 0.16))
    check("B2 the default choice plays the draft's own window: the film's clip, not the match plus a second more", CUTS == [(2.0, 3.5)], CUTS)
    cal.clip(PID, SHA, ref0, have, (0.62, 1.16, 0.12, 0.16))
    check("B3 start earlier 0.62 and end later 1.16 play the window Build will cut", CUTS[-1] == (1.5, 4.5), CUTS)
    cal.clip(PID, SHA, ref0, have, (0.0, 0.0, 0.12, 0.16))
    check("B4 0 and 0 play from the first matched word to the last", CUTS[-1] == (2.12, 3.34), CUTS)
    n = len(CUTS)
    cal.clip(PID, SHA, ref0, have, (0.0, 0.0, 0.12, 0.16))
    check("B5 the same choice asked again is served from the file already cut", len(CUTS) == n, len(CUTS))
    cal.clip(PID, SHA, ref0, have, (0.12, 3.0, 0.12, 0.16))       # a 4.34 s window: it has to play for 4.14 s before an answer is taken


    def answered():
        try:
            cal.answer(PID, SHA, ref0, "confirm")
            return True
        except C.Refused:
            return False
    first = answered()
    clock.t += 3.8                                                  # past the v18 window's 3.3 s, short of this window's 4.14 s
    second = answered()
    clock.t += 1.0
    third = answered()
    check("B6 the answer's listening time follows the window that was played (a 4.34 s clip: refused at once, still refused at 3.8 s, taken at 4.8 s)", (first, second, third) == (False, False, True), (first, second, third))
    cal.clip(PID, SHA, ref0, have, (0.12, 0.16, 0.12, 0.16))      # another window is another clip: the time starts again
    clock.t += 0.5
    cal._data["lists"][cal.key(PID, SHA)]["answers"].pop(cal._item(cal._data["lists"][cal.key(PID, SHA)], ref0)["id"], None)
    try:
        cal.answer(PID, SHA, ref0, "reject")
        refused9 = False
    except C.Refused:
        refused9 = True
    check("B9 a new window starts the listening time again (an answer 0.5 s after the window changed is refused)", refused9, refused9)
    cal.clip(PID, SHA, ref0, have, None)
    check("B7 without a choice the clip is the v18 window with a second more each side (a list or an app that has no draft padding)", CUTS[-1] == (1.0, 4.5), CUTS[-1])
    cal2 = C.Calibrate(Path(tmp) / "c2.json", Path(tmp) / "clips2", SignIn(), clock=clock, cutter=cutter, framer=lambda *a: False, seed=3, prober=lambda p: 4.0)
    cal2.ensure(PID, src, have)
    r2 = [i for i in cal2._data["lists"][cal2.key(PID, SHA)]["items"] if i["kind"] == "own"][0]["ref"]
    cal2.clip(PID, SHA, r2, have, (0.12, 3.0, 0.12, 0.16))
    check("B8 a file shorter than the clip ends the clip at the end of the file", CUTS[-1][1] == 4.0, CUTS[-1])

# ======================================================================================= C
print("C. Build with the choice")
FILM_DAY = "2026-12-03"
BUILT = []
CALLS = []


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
    CALLS.append(["plan" if "draft-request" in cmd else "build" if "build-edit" in cmd else "other"])
    if "draft-request" in cmd:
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


class SiteSignIn(SignIn):
    def api(self, method, route, body):
        if route == RR.ROUTE:
            return 200, {"requests": [{"project_id": PID, "title": "Family", "request": {"schema": "ryagram.compilation-request/0", "phrase": "purple banana", "search": "every", "folders": NAMES, "song": False, "clean_cuts": False, "rules": []},
                                       "sha256": SHA, "updated_at": "2026-12-03T10:00:00Z"}]}
        if route == RR.REPORT_ROUTE:
            self.calls.append((method, route, json.loads(json.dumps(body))))
            return 200, {"run_id": len(self.calls)}
        return super().api(method, route, body)


def make_runner(tmp):
    si = SiteSignIn()
    airq = RR.AiRequests(si, clock=lambda: 1e9)
    airq.status(force=True)
    have = world(tmp)
    fm = RR.FolderMap(Path(tmp) / "request-folders.json")
    for nm, d in have.items():
        fm.set(PID, nm, d)
    run = RR.RequestRunner(airq, si, fm, engine_dir=tmp, work_dir=Path(tmp) / "work", out_dir=Path(tmp) / "films", popen=popen, kill=lambda p: p.kill(), poll_s=0.01,
                           probe=lambda: (0, "usage: ryagram.local draft-request [--report-file REPORT_FILE] [--project PROJECT] [--preview] [--request-sha256 HEX] request"), state_file=Path(tmp) / "open.json", page_grace_s=1e6, reap_s=0.02, today=lambda: FILM_DAY)
    return si, run, have


with tempfile.TemporaryDirectory() as tmp:
    si, run, have = make_runner(tmp)
    check("C1 before any Plan there is no padding to choose", run.pad_view(PID) is None and run.pad_choice(PID) is None, None)
    try:
        run.set_pad(PID, 0.5, 0.5)
        check("C2 a choice before Plan is refused in words", False)
    except RR.RunRefused as e:
        check("C2 a choice before Plan is refused in words", "Press Plan" in str(e), str(e))
    except Exception as e:  # noqa: BLE001
        check("C2 a choice before Plan is refused in words", False, repr(e))
    run.plan(PID)
    run.join(10)
    pv = run.pad_view(PID)
    check("C3 after Plan the sliders start at today's padding: 0.12 and 0.16, from 0 to 3 in 0.01 steps", pv == {"lead": 0.12, "trail": 0.16, "default_lead": 0.12, "default_trail": 0.16, "min": 0.0, "max": 3.0, "step": 0.01}, pv)
    check("C4 the clip source carries the draft's baked padding for the card", run.calibration_source(PID)["baked"] == (0.12, 0.16), run.calibration_source(PID).get("baked"))
    for bad in ((-1, 0.1), (0.1, 3.5), ("a", 0.1), (True, 0.1), (None, 0.1)):
        try:
            run.set_pad(PID, *bad)
            check(f"C5 a bad choice {bad!r} is refused", False)
            break
        except RR.RunRefused:
            check(f"C5 a bad choice {bad!r} is refused", run.pad_view(PID)["lead"] == 0.12, None)
        except Exception as e:  # noqa: BLE001
            check(f"C5 a bad choice {bad!r} is refused", False, repr(e))
            break
    run.job["pad"] = None
    check("C6 a good choice is kept and the view says so", run.set_pad(PID, 0.5, 1.0)["lead"] == 0.5 and run.pad_choice(PID) == (0.5, 1.0, 0.12, 0.16), run.pad_choice(PID))
    run.set_pad(PID, 0.12, 0.16)
    check("C7 setting it back to today's padding forgets the choice", run.pad_choice(PID)[:2] == (0.12, 0.16) and run.job.get("pad") is None, run.job.get("pad"))
    run.set_pad(PID, 0.62, 1.16)
    plans_before = CALLS.count(["plan"])
    run.build(PID)
    run.join(10)
    ed = BUILT[-1]
    c0 = ed["clips"][0]
    check("C8 Build cuts every clip with the chosen padding: the start 0.5 s earlier than the draft's, the end one second later", (c0["in_s"], c0["out_s"]) == (1.5, 4.5) and all(round(c["in_s"], 3) == round(2.0 + i * 5 - 0.5, 3) and round(c["out_s"], 3) == round(3.5 + i * 5 + 1.0, 3) for i, c in enumerate(ed["clips"])), [(c["in_s"], c["out_s"]) for c in ed["clips"]])
    check("C9 ... effects.padding says 620 and 1160, and Build planned nothing again (no second draft-request)", ed["effects"]["padding"] == {"lead_ms": 620, "trail_ms": 1160} and CALLS.count(["plan"]) == plans_before == 1 and CALLS.count(["build"]) == 1, CALLS)
    check("C10 after Build started the card's clip still follows the choice (the sliders themselves are gone)", run.pad_choice(PID) is not None and run.pad_view(PID) is None, (run.pad_choice(PID), run.pad_view(PID)))

with tempfile.TemporaryDirectory() as tmp:
    BUILT.clear()
    si, run, have = make_runner(tmp)
    run.plan(PID)
    run.join(10)
    draft = json.loads((Path(run.job["draft"])).read_text(encoding="utf-8"))["edit"]
    run.build(PID)
    run.join(10)
    check("C11 an untouched Build writes the draft's own edit list, byte for byte (today's film)", json.dumps(BUILT[-1], sort_keys=True) == json.dumps(draft, sort_keys=True), None)

# ======================================================================================= D
print("D. the door over HTTP")
try:
    import desktop_maker as D
except Exception as e:  # noqa: BLE001
    D = None
    check("D0 desktop_maker imports", False, repr(e))
if D is not None:
    with tempfile.TemporaryDirectory() as tmp:
        BUILT.clear()
        si, run, have = make_runner(tmp)
        cal = C.Calibrate(Path(tmp) / "work" / "calibrate-answers.json", Path(tmp) / "work" / "calibrate-clips", si, clock=Clock(), cutter=cutter, framer=lambda *a: False, seed=3, prober=lambda p: 100.0)
        saved = {k: D.STATE.get(k) for k in ("runner", "calib", "port", "token", "activity", "job", "out")}
        D.STATE.update(runner=run, calib=cal, token="tok-pad", job=None, activity=D.ActivityLog(tmp, enabled=False), out=Path(tmp) / "films")
        srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
        port = srv.server_address[1]
        D.STATE["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def http_(method, path, body=None, token="tok-pad", raw=False):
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
            Q = f"?project={PID}"
            s0, e0 = http_("POST", "/api/calibrate-pad", {"project_id": PID, "lead": 0.5, "trail": 0.5})
            check("D1 before Plan the door answers in words (400), nothing stored", s0 == 400 and "Plan" in e0.get("error", ""), (s0, e0))
            run.plan(PID)
            run.join(10)
            s1, v1 = http_("GET", "/api/calibrate" + Q)
            p1 = v1.get("pad") or {}
            check("D2 the view carries the sliders at today's padding, with the words", s1 == 200 and (p1.get("lead"), p1.get("trail"), p1.get("min"), p1.get("max"), p1.get("step")) == (0.12, 0.16, 0.0, 3.0, 0.01) and (p1.get("words") or {}).get("start") == "Start earlier" and (p1.get("words") or {}).get("end") == "End later", (s1, p1))
            check("D3 the words name no file, folder or path", not any(x in json.dumps(p1) for x in (*FILES, "Private_", "Holiday", "Users", ".mp4", tmp)), None)
            s2, v2 = http_("POST", "/api/calibrate-pad", {"project_id": PID, "lead": 0.62, "trail": 1.16})
            check("D4 a good choice comes back as the new view", s2 == 200 and (v2.get("pad") or {}).get("lead") == 0.62 and (v2.get("pad") or {}).get("trail") == 1.16 and v2.get("available"), (s2, str(v2)[:160]))
            it0 = (v1.get("items") or [{"id": "x"}])[0]["id"]
            CUTS.clear()
            c1, data = http_("GET", f"/api/calibrate-clip{Q}&item={it0}&t=tok-pad", token=None, raw=True)
            own_first = next(i for i in cal._data["lists"][cal.key(PID, SHA)]["items"] if i["ref"] == it0)
            win_ = tuple(own_first.get("win") or ())
            check("D5 the clip the page plays is cut with the chosen padding", c1 == 200 and data.startswith(b"CUT") and win_ == (own_first["draft_in"] - 0.5, own_first["draft_out"] + 1.0), (c1, data[:20], own_first))
            bad = []
            for what, body in (("a text number", {"project_id": PID, "lead": "x", "trail": 0.1}), ("out of range", {"project_id": PID, "lead": 4, "trail": 0.1}), ("an extra key", {"project_id": PID, "lead": 0.1, "trail": 0.1, "all": True}),
                               ("a missing key", {"project_id": PID, "lead": 0.1}), ("no project", {"lead": 0.1, "trail": 0.1})):
                st_, _e = http_("POST", "/api/calibrate-pad", body)
                bad.append((what, st_))
            check("D6 the door refuses a text number, out of range, an extra key, a missing key and no project (400)", all(st_ == 400 for _w, st_ in bad), bad)
            sx, _ = http_("POST", "/api/calibrate-pad", {"project_id": PID, "lead": 0.1, "trail": 0.1}, token="wrong")
            sg, _ = http_("GET", "/api/calibrate-pad", token="tok-pad")
            check("D7 a wrong token is refused (403) and a GET changes nothing", sx == 403 and sg != 200 and run.pad_choice(PID)[:2] == (0.62, 1.16), (sx, sg, run.pad_choice(PID)))
            rb = http_("POST", "/api/request-build", {"project_id": PID})
            run.join(10)
            check("D8 Build through the app's own door uses the choice and does not plan again", BUILT and (BUILT[-1]["clips"][0]["in_s"], BUILT[-1]["clips"][0]["out_s"]) == (1.5, 4.5), (rb, [(c["in_s"], c["out_s"]) for c in BUILT[-1]["clips"]][:2] if BUILT else None))
            s3, v3 = http_("GET", "/api/calibrate" + Q)
            check("D9 once Build has started the view has no sliders", s3 == 200 and "pad" not in v3, (s3, list(v3)))
        finally:
            srv.shutdown()
            D.STATE.update(saved)
        check("D10 the new door is in the activity log's closed list of endpoints", "calibrate-pad" in D.ENDPOINTS, None)
        check("D11 the new tool travels in the app: ryagram_padding.py is a runtime tool of the bundle", "ryagram_padding.py" in __import__("make_app_bundle").RUNTIME_TOOLS, None)

# ======================================================================================= E
print("E. the page")
if D is not None:
    js = D.maker_js()
    css = D.CSS
    test_src = (Path(__file__).resolve().parent / "test_app_calibrate.py").read_text(encoding="utf-8")
    MOCK = test_src.split('MOCK = r"""')[1].split('"""')[0]

    def grab(src, marker):
        s0 = src.find(marker)
        depth, i = 0, s0
        while s0 >= 0 and i < len(src):
            depth += (src[i] == "{") - (src[i] == "}")
            i += 1
            if depth == 0 and i > s0 + 30:
                break
        return src[s0:i] if s0 >= 0 else ""

    cv_src = grab(js, "function calibrateView(x) {") + "\n" + grab(js, "function filmPlayer(pid) {") + grab(js, "function filmLabel(run) {")
    check("E1 the page script has the matches card with the padding box and its handler", "async function setPad(" in cv_src and "function padBox(" in cv_src and "'/api/calibrate-pad'" in cv_src, len(cv_src))
    check("E2 the sliders are range inputs from the view's own numbers, and a synthetic event does nothing", "type: 'range'" in cv_src and "if (!ev.isTrusted) return; setPad(" in cv_src, None)
    check("E3 the page writes no markup for them (no innerHTML, no inline style)", ".innerHTML" not in cv_src and "setAttribute('style'" not in cv_src, None)
    check("E4 the stylesheet has the box", ".calibrate-pad{" in css and ".calibrate-pad-row" in css, None)
    VIEW = {"available": True, "title": "Check your matches", "intro": "INTRO", "hint": "HINT", "phrase": "purple banana", "confirmed": 0, "rejected": 0, "needed": 10, "progress_words": "Confirmed: 0.", "complete": False,
            "opt_in": False, "optin_words": "My answers may help.", "optin_note": "NOTE", "sent": False, "can_send": False, "send_words": "Answer every clip to send.", "send_label": "Send my answers",
            "items": [{"n": 1, "id": "aaaaaaaaaaaa", "phrase": "purple banana", "answer": None, "unplayable": False}, {"n": 2, "id": "bbbbbbbbbbbb", "phrase": "purple banana", "answer": None, "unplayable": False}],
            "pad": {"lead": 0.12, "trail": 0.16, "default_lead": 0.12, "default_trail": 0.16, "min": 0.0, "max": 3.0, "step": 0.01,
                    "words": {"title": "Clip padding for the whole film", "start": "Start earlier", "end": "End later", "unit": "s", "hint": "PADHINT", "reset": "Back to the usual padding"}}}
    JS = MOCK + r"""
%s
(async () => {
  const out = {}; const x = { project_id: 'p-1' };
  const V = %s;
  RESP['/api/calibrate'] = V;
  RESP['/api/calibrate-pad'] = (p, b) => ({ ...V, pad: { ...V.pad, lead: b.lead, trail: b.trail } });
  let btns0;
  const cv = calibrateView(x); cv.ensureLoaded(); await tick();
  const all = () => words(cv.node).replace(/\s+/g, ' ');
  out.text = all();
  const ranges = find(cv.node, n => n.tag === 'input' && n.attrs.type === 'range');
  out.ranges = ranges.map(r => [r.attrs.class, r.attrs.min, r.attrs.max, r.attrs.step, r.attrs.value]);
  const player = find(cv.node, n => n.tag === 'video')[0];
  const reset0 = find(cv.node, n => n.tag === 'button' && words(n).trim() === 'Back to the usual padding')[0];
  out.resetDisabledAtDefault = reset0.attrs.disabled;
  ranges.forEach(r => { r.value = r.attrs.value; });      // a real range input answers .value with what it shows
  player.duration = 2; player.paused = false; player.currentTime = 0; NOW = 0;
  btns0 = find(cv.node, n => n.tag === 'li');
  find(btns0[0], n => n.tag === 'button' && words(n).trim() === 'Play')[0].attrs.onclick({ isTrusted: true });
  player.listeners.play({ isTrusted: true });
  for (const t of [0.5, 1, 1.5, 2]) { NOW += 500; player.currentTime = t; player.listeners.timeupdate({ isTrusted: true }); }
  player.listeners.ended({ isTrusted: true }); await tick();
  out.confirmOpenBeforeMove = find(find(cv.node, n => n.tag === 'li')[0], n => n.tag === 'button' && words(n).trim() === 'Confirm')[0].attrs.disabled;
  CALLS.length = 0;
  ranges[0].attrs.onchange({ isTrusted: false, currentTarget: { value: '0.5' } }); await tick();
  out.syntheticCalls = CALLS.length;
  ranges[0].attrs.onchange({ isTrusted: true, currentTarget: { value: '0.62' } }); await tick();
  out.calls = CALLS.slice();
  out.src = player.src || ''; out.played = player.played || 0;
  const ranges2 = find(cv.node, n => n.tag === 'input' && n.attrs.type === 'range');
  out.after = ranges2.map(r => r.attrs.value);
  out.text2 = all();
  const rows = find(cv.node, n => n.tag === 'li');
  const confirm0 = find(rows[0], n => n.tag === 'button' && words(n).trim() === 'Confirm')[0];
  out.confirmClosedAfterMove = confirm0.attrs.disabled;
  const reset1 = find(cv.node, n => n.tag === 'button' && words(n).trim() === 'Back to the usual padding')[0];
  out.resetDisabledMoved = reset1.attrs.disabled;
  CALLS.length = 0;
  reset1.attrs.onclick({ isTrusted: true }); await tick();
  out.resetCalls = CALLS.slice();
  const V2 = { ...V }; delete V2.pad; RESP['/api/calibrate'] = V2;
  const cv2 = calibrateView(x); cv2.ensureLoaded(); await tick();
  out.noBoxWithoutPad = find(cv2.node, n => n.tag === 'input' && n.attrs.type === 'range').length;
  console.log(JSON.stringify(out));
})();
""" % (cv_src, json.dumps(VIEW))
    if not shutil.which("node"):
        print("SKIPPED  E5 to E9 the sliders run in node (no node on PATH): NOT RUN, not a pass")
        FAILS.append("node missing")
    else:
        r = subprocess.run(["node", "-e", JS], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:  # noqa: BLE001
            o = {}
        check("E5 the card shows the title, both labels, both sliders at today's numbers with the view's own limits", "Clip padding for the whole film" in o.get("text", "") and "Start earlier" in o.get("text", "") and "End later" in o.get("text", "") and "0.12 s" in o.get("text", "") and "0.16 s" in o.get("text", "")
              and o.get("ranges") == [["calibrate-pad-lead", "0", "3", "0.01", "0.12"], ["calibrate-pad-trail", "0", "3", "0.01", "0.16"]], (r.stderr[-300:], o.get("ranges"), o.get("text", "")[:200]))
        check("E6 at today's padding the 'Back to the usual padding' button is closed", o.get("resetDisabledAtDefault") is True, o.get("resetDisabledAtDefault"))
        check("E7 a synthetic event sends nothing; a real one posts the two numbers (lead from the moved slider, trail from the other) to the app's door", o.get("syntheticCalls") == 0 and o.get("calls") and o["calls"][0][0] == "/api/calibrate-pad"
              and o["calls"][0][1] == {"project_id": "p-1", "lead": 0.62, "trail": 0.16}, o.get("calls"))
        check("E8 then the clip being checked plays again (its address is set and play is called), and the sliders show the saved numbers", "/api/calibrate-clip" in o.get("src", "") and "aaaaaaaaaaaa" in o.get("src", "") and o.get("played") == 2 and o.get("after") == ["0.62", "0.16"], (o.get("src"), o.get("played"), o.get("after")))
        check("E9 the clip has to be heard again before an answer (Confirm is closed after a move), and the reset button opens and puts today's numbers back with one press", o.get("confirmOpenBeforeMove") is False and o.get("confirmClosedAfterMove") is True and o.get("resetDisabledMoved") is False and o.get("resetCalls")
              and o["resetCalls"][0][1] == {"project_id": "p-1", "lead": 0.12, "trail": 0.16}, (o.get("confirmClosedAfterMove"), o.get("resetDisabledMoved"), o.get("resetCalls")))
        check("E10 without the view's pad (Build already started, or nothing planned) there are no sliders", o.get("noBoxWithoutPad") == 0, o.get("noBoxWithoutPad"))

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
