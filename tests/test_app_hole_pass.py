"""v19 of the desktop app (FACES 12-01): the Compilations engine path now listens a second time to quiet stretches (30 s or more with no word), and the app must (1) never let the engine's two local numbers
hole_done / hole_total reach the site, (2) say in plain words that listening can take longer and let the person switch the second listen off (the app then passes --no-hole-pass, and only when the
engine's own help lists it), and (3) keep the per-video and overall bars moving forward with and without those two keys. Plain Python, no network, no browser, no speech model, no GPU: a stand-in sign-in
records every call the app would make, a stand-in engine process writes scripted progress lines, and (when RYAGRAM_ENGINE_DIR is set to an export of faces-compilations-holes-1130) the engine's own help and its
own progress tracker are used. Every name, folder and request below is invented.

    py -I -B tests/test_app_hole_pass.py          (exit 0 = every check passed)
"""
from __future__ import annotations

import inspect
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import desktop_maker as D  # noqa: E402
import ryagram_requests as RR  # noqa: E402

def PVOLD(*a):
    """v21: the progress view gained a "files" count; the older checks compare the rest exactly as before."""
    r = RR.progress_view(*a)
    return None if r is None else {k: v for k, v in r.items() if k != "files"}



RR._nap = lambda s: None
FAILS = []
SKIPPED = []
DOT = " " + chr(0xB7) + " "


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


PID = "11111111-2222-3333-4444-555555555555"
SITE_SHA = "ab" * 32
NAMES = ["Holiday Clips", "Birthday Tapes"]
REQUEST = {"schema": "ryagram.compilation-request/0", "phrase": "purple elephant", "search": "every", "folders": NAMES, "song": False, "clean_cuts": False, "rules": [], "texts": [], "note": ""}
HELP_BASE = "usage: ryagram.local draft-request [--report-file REPORT_FILE] [--project PROJECT] [--preview] [--request-sha256 HEX] [--progress-file FILE]"
HELP_HOLE = HELP_BASE + " [--no-hole-pass] request\n\noptions:\n  --no-hole-pass        skip the second listen to quiet stretches\n"
HELP_MENTION = HELP_BASE + " request\n\noptions:\n  --progress-file FILE  not the same as the option named --no-hole-pass in another engine\n"


class SignIn:
    """Stand-in for the app's SignIn: records every report the app would make."""

    def __init__(self):
        self.calls, self._n = [], 0

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        if route == RR.ROUTE:
            return 200, {"requests": [{"project_id": PID, "title": "Family", "request": REQUEST, "sha256": SITE_SHA, "updated_at": "2026-11-27T10:00:00Z"}]}
        self.calls.append((method, route, json.loads(json.dumps(body))))
        self._n += 1
        return 200, {"run_id": self._n}

    def reports(self):
        return [b for (_m, r, b) in self.calls if r == RR.REPORT_ROUTE]


class HoldProc:
    """An engine that is still running until it is killed."""

    def __init__(self):
        self.returncode = None
        self.stdout, self.stderr = io.StringIO(""), io.StringIO("")

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = -9


def arg(cmd, flag):
    return next(c[len(flag) + 1:] for c in cmd if c.startswith(flag + "="))


def has_flag(cmd, flag):
    return flag in cmd or any(c.startswith(flag + "=") for c in cmd)


def line(i, fp, pct, hole=None, n=3, phase="listening"):
    d = {"phase": phase, "file_index": i, "file_count": n, "file_name": f"Clip_{i}.mp4", "file_percent": fp, "percent": pct, "seconds_left_estimate": None}
    if hole:
        d["hole_done"], d["hole_total"] = hole
    return d


def strip(d):
    return {k: v for k, v in d.items() if k not in ("hole_done", "hole_total")}


def until(fn, secs=4.0):
    end = time.time() + secs
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.02)
    return fn()


def make_run(tmp, first_line, seen, help_text=HELP_HOLE, settings=None):
    si = SignIn()
    airq = RR.AiRequests(si, clock=lambda: 1e9)
    airq.status(force=True)
    fm = RR.FolderMap(Path(tmp) / "request-folders.json")
    for n in NAMES:
        d = Path(tmp) / "Users" / "Ana" / ("Private_" + n.replace(" ", "_"))
        d.mkdir(parents=True, exist_ok=True)
        fm.set(PID, n, d)

    def popen(cmd, **kw):
        seen.append(list(cmd))
        if "draft-request" in cmd:
            Path(arg(cmd, "--report-file")).write_text(json.dumps({"project_id": arg(cmd, "--project"), "request_sha256": "cd" * 32, "state": "planning", "matches": None, "clips": None, "film_seconds": None, "error_code": None}) + "\n", encoding="utf-8")
            if first_line is not None and has_flag(cmd, "--progress-file"):
                Path(arg(cmd, "--progress-file")).write_text(json.dumps(first_line) + "\n", encoding="utf-8")
        return HoldProc()
    run = RR.RequestRunner(airq, si, fm, engine_dir=tmp, work_dir=Path(tmp) / "work", out_dir=Path(tmp) / "films", popen=popen, kill=lambda p: p.kill(), poll_s=0.01, probe=lambda: (0, help_text),
                           state_file=Path(tmp) / "request-open-run.json", page_grace_s=1e6, reap_s=0.02, sleep=lambda s: None, settings=settings)
    return si, run


def append(run, seen, d):
    pf = Path(arg(seen[0], "--progress-file"))
    with open(pf, "a", encoding="utf-8") as f:
        f.write(json.dumps(d) + "\n")


def stop(run):
    run.cancel()
    run.join(10)


# ================= H1: reading the two optional numbers (this computer's own view only)
pl = RR.parse_progress_line
check("H1 a listening line with hole_done and hole_total gives the local view both numbers", pl(line(1, 90, 54, (1, 3)))["hole_done"] == 1 and pl(line(1, 90, 54, (1, 3)))["hole_total"] == 3, pl(line(1, 90, 54, (1, 3))))
check("H1 every other key of the line is read exactly as it is without them", strip(pl(line(1, 90, 54, (1, 3)))) == pl(line(1, 90, 54)) and "hole_total" not in pl(line(1, 90, 54)), (pl(line(1, 90, 54, (1, 3))), pl(line(1, 90, 54))))
check("H1 a line with no hole keys is read as it always was (no hole key appears from nowhere)", set(pl(line(2, 40, 45))) == {"file_index", "file_count", "file_percent", "percent", "file_name", "phase"}, pl(line(2, 40, 45)))
bad_pairs = [(None, 3), (1, None), (3, 3), (4, 3), (-1, 3), (0, 0), (1, 1001), (True, 3), (1, True), (1.0, 3), (1, 3.0), ("1", "3")]
got = []
for hd, ht in bad_pairs:
    d = line(1, 90, 54)
    if hd is not None:
        d["hole_done"] = hd
    if ht is not None:
        d["hole_total"] = ht
    got.append(pl(d))
check("H1 a lone number, done not below total, a negative, zero, over 1000, a bool, a float and a string are NOT read (neither key of the pair)", all("hole_done" not in g and "hole_total" not in g for g in got) and all(g["percent"] == 54 for g in got), got)
check("H1 the largest pair the engine may write (999 of 1000) is read", pl(line(1, 90, 54, (999, 1000)))["hole_total"] == 1000, pl(line(1, 90, 54, (999, 1000))))
check("H1 a hole pair on a line that is not a listening line (matching, building, done) is not read", all("hole_total" not in pl(line(3, 100, 95, (1, 3), phase=p)) for p in ("matching", "building", "done", "failed", "cancelled", "planning")), [pl(line(3, 100, 95, (1, 3), phase=p)) for p in ("matching", "planning")])

# ================= H2: the site's numbers stay a closed list of three keys
SITE3 = ("step_done", "step_total", "percent")
seq = [line(1, 10, 5), line(1, 90, 54, (0, 3)), line(1, 93, 55, (1, 3)), line(1, 100, 60), line(2, 90, 87, (0, 2)), line(3, 100, 95, phase="matching")]
check("H2 the site's progress numbers are the same with the two hole numbers present as with them left out, for every line (plan)", all(RR.site_progress(pl(x), "plan") == RR.site_progress(pl(strip(x)), "plan") for x in seq), [(RR.site_progress(pl(x), "plan"), RR.site_progress(pl(strip(x)), "plan")) for x in seq])
check("H2 a listening line with the hole pair tells the site exactly step 1 of 3 and 55 percent", RR.site_progress(pl(line(1, 93, 55, (1, 3))), "plan") == {"step_done": 1, "step_total": 3, "percent": 55}, RR.site_progress(pl(line(1, 93, 55, (1, 3))), "plan"))
check("H2 the same for a build view that was handed hole keys (it reads none)", RR.site_progress(pl(dict(line(1, 100, 97, (1, 3)), phase="building")), "build") == RR.site_progress(pl(dict(line(1, 100, 97), phase="building")), "build"), None)
check("H2 whatever the engine writes, the site numbers are within the three keys and whole numbers (hole keys of every shape)",
      all(set(RR.site_progress(pl(dict(line(1, 50, 40), hole_done=a, hole_total=b)), "plan")) <= set(SITE3) and all(type(v) is int for v in RR.site_progress(pl(dict(line(1, 50, 40), hole_done=a, hole_total=b)), "plan").values())
          for a in (None, 0, 1, 5, 2.5, "x", True, -3, 10 ** 9) for b in (None, 0, 3, 9, 1.5, "y", False, 10 ** 9)), None)
check("H2 clean_progress (what the reporter keeps) drops the hole numbers if they are ever handed to it", RR.clean_progress({"step_done": 1, "step_total": 3, "percent": 55, "hole_done": 1, "hole_total": 3}) == {"step_done": 1, "step_total": 3, "percent": 55}, RR.clean_progress({"step_done": 1, "step_total": 3, "percent": 55, "hole_done": 1, "hole_total": 3}))
si = SignIn()
res = RR.report_run(si, {"project_id": PID, "request_sha256": SITE_SHA, "state": "planning", "step_done": 1, "step_total": 3, "percent": 55, "hole_done": 1, "hole_total": 3}, sha256=SITE_SHA)
check("H2 a report body that carries a hole key is refused by the app itself: the site never sees it", res == "app_refused" and not si.calls, (res, si.calls))
check("H2 the report keys are the ten they were plus AUTOPILOT 12-13 hits_confirmed, none of them a hole key", len(RR.REPORT_KEYS) == 11 and RR.REPORT_KEYS[-1] == "hits_confirmed" and not any("hole" in k for k in RR.REPORT_KEYS) and RR.PROGRESS_KEYS == SITE3, RR.REPORT_KEYS)
src_lines = [ln for ln in inspect.getsource(RR).splitlines() if re.search(r"hole_(done|total)", ln)]
allowed = inspect.getsource(RR.parse_progress_line) + inspect.getsource(RR.progress_view)
check("H2 the two hole names appear in the app's source only where a line is read and where this computer's own words are made (nowhere that builds a report)", src_lines and all(ln in allowed for ln in src_lines), [ln for ln in src_lines if ln not in allowed])

# ================= H3: the words
view = RR.progress_view(pl(line(1, 93, 55, (1, 3))), "plan")
check("H3 while a video's second listen runs the card says so in one plain line, with the windows heard of the windows to hear", view["detail"] == "This video: 93%" + DOT + RR.HOLE_NOW + ": 1 of 3" + DOT + "Overall: 55%" and RR.HOLE_NOW == "Listening again to the quiet stretches of this video", view)
check("H3 the headline is the one it always was (the video's number and name)", view["headline"] == "Listening to video 1 of 3: Clip_1.mp4", view)
check("H3 without the hole numbers the progress words are exactly the old words", PVOLD(pl(line(1, 93, 55)), "plan") == {"headline": "Listening to video 1 of 3: Clip_1.mp4", "detail": "This video: 93%" + DOT + "Overall: 55%", "overall": 55, "file_pct": 93}, PVOLD(pl(line(1, 93, 55)), "plan"))
check("H3 the bars carry the engine's numbers on a hole line (overall 55, this video 93)", view["overall"] == 55 and view["file_pct"] == 93, view)
check("H3 a build never shows the second-listen words, even if its line carries the keys", "again" not in RR.progress_view(pl(dict(line(1, 100, 97, (1, 3)), phase="building")), "build")["detail"], RR.progress_view(pl(dict(line(1, 100, 97, (1, 3)), phase="building")), "build"))
check("H3 matching, with a stale pair, shows no second-listen words (the pair is not read outside listening)", "again" not in RR.progress_view(pl(line(3, 100, 95, (1, 3), phase="matching")), "plan")["detail"], None)
intro = RR.HOLE_INTRO
check("H3 the sentence for a first Plan says listening can take longer because the quiet stretches are heard again, promises no time and no number", intro == "Listening can take longer, because Ryagram also listens again to the quiet stretches in your videos."
      and not re.search(r"[0-9%]|minute|second|hour|faster|quick|soon", intro, re.IGNORECASE) and intro.count(".") == 1 and len(intro) < 120, intro)
check("H3 the checkbox words are plain (no jargon: no 'hole', no 'pass', no 'engine', no flag)", not re.search(r"hole|pass\b|engine|--", RR.HOLE_LABEL + RR.HOLE_INTRO + RR.HOLE_NOW, re.IGNORECASE) and RR.HOLE_LABEL == "Also listen again to the quiet stretches in my videos", RR.HOLE_LABEL)

# ================= H4: the bars never go back, with and without the hole keys (scripted sequences, the real runner reading a progress file)
SEQ = [line(1, 10, 5), line(1, 60, 30), line(1, 90, 54), line(1, 90, 54, (0, 3)), line(1, 93, 55, (1, 3)), line(1, 96, 57, (2, 3)), line(1, 100, 60),
       line(2, 5, 61), line(2, 90, 87), line(2, 90, 87, (0, 2)), line(2, 95, 88, (1, 2)), line(2, 100, 90), line(3, 40, 93), line(3, 100, 94)]


def detail_of(x):
    bits = ["This video: " + str(x["file_percent"]) + "%"]
    if "hole_total" in x:
        bits.append("Listening again to the quiet stretches of this video: " + str(x["hole_done"]) + " of " + str(x["hole_total"]))
    bits.append("Overall: " + str(x["percent"]) + "%")
    return DOT.join(bits)


def drive(with_holes):
    """Run the whole scripted sequence through a real runner and return what the page would be told after each line: (overall, this video, detail)."""
    seen, got = [], []
    with tempfile.TemporaryDirectory() as tmp:
        lines = [x if with_holes else strip(x) for x in SEQ]
        si, run = make_run(tmp, lines[0], seen)
        run.plan(PID)
        first = until(lambda: run.status().get("progress") is not None)
        if not first:
            stop(run)
            return None
        for i, x in enumerate(lines):
            if i:
                append(run, seen, x)
            want = detail_of(x)
            ok = until(lambda: (run.status().get("progress") or {}).get("detail") == want)
            p = run.status().get("progress") or {}
            got.append((p.get("overall"), p.get("file_pct"), p.get("detail"), ok))
        stop(run)
    return got


for label, wh in (("with", True), ("without", False)):
    g = drive(wh)
    check(f"H4 {label} hole keys: every scripted line reached the page, with the words made from that line (the page was told {len(SEQ)} lines)", g is not None and len(g) == len(SEQ) and all(x[3] for x in g), g)
    if not g:
        continue
    overall = [x[0] for x in g]
    check(f"H4 {label} hole keys: the overall percent never goes down and is always a number (the bar is never hidden)", all(isinstance(v, int) for v in overall) and all(b >= a for a, b in zip(overall, overall[1:])) and overall == [x["percent"] for x in SEQ], overall)
    check(f"H4 {label} hole keys: inside one video its own bar never goes down; it starts again from the video's start on the next video", all(b >= a for (a, i), (b, j) in zip([(x["file_percent"], x["file_index"]) for x in SEQ], [(x["file_percent"], x["file_index"]) for x in SEQ][1:]) if i == j)
          and [x[1] for x in g] == [x["file_percent"] for x in SEQ], [x[1] for x in g])
    check(f"H4 {label} hole keys: the second-listen words are on the page exactly for the lines that carry the pair", [("again" in x[2]) for x in g] == [(("hole_total" in x) if wh else False) for x in SEQ], [x[2] for x in g])

# ================= H5: what the SITE is told, from a real run whose engine writes the hole numbers
SHOT = line(1, 93, 55, (1, 3))


def site_view(with_holes):
    seen = []
    with tempfile.TemporaryDirectory() as tmp:
        si, run = make_run(tmp, SHOT if with_holes else strip(SHOT), seen)
        run.plan(PID)
        until(lambda: run.status().get("progress") is not None)
        until(lambda: run.last_rep is not None and run.last_rep.progress == {"step_done": 1, "step_total": 3, "percent": 55})
        sent_progress = run.last_rep.progress
        run.last_rep.heartbeat(0)                                  # the numbers go out now, as they would after the 10 s gap
        reps = si.reports()
        blob = json.dumps(si.calls)
        stop(run)
        return sent_progress, reps, blob, si.reports()


pw, rw, blobw, allw = site_view(True)
po, ro, bloblo, allo = site_view(False)
check("H5 the run's progress numbers for the site are step 1 of 3 and 55 percent: the same with and without the hole numbers", pw == po == {"step_done": 1, "step_total": 3, "percent": 55}, (pw, po))
check("H5 a report with the progress numbers really went out in the run with hole numbers (the check is not empty)", any(set(b) & set(SITE3) for b in rw), rw)
check("H5 every report body has only keys of the route's closed list", all(set(b) <= set(RR.REPORT_KEYS) for b in allw), allw)
check("H5 no report body, in any call, holds the text 'hole' or the pair's values as a key", "hole" not in blobw and all("hole_done" not in b and "hole_total" not in b for b in allw), blobw[:200])
check("H5 the report bodies are the same, key by key, with and without the hole numbers on the engine's lines", [sorted(b) for b in allw] == [sorted(b) for b in allo] and [{k: b[k] for k in SITE3 if k in b} for b in allw] == [{k: b[k] for k in SITE3 if k in b} for b in allo], (allw, allo))

# ================= H6: the switch reaches the engine, and only when the engine's own help lists the flag
cmd0 = RR.plan_command("py", "req.json", "wd", "out.json", "base", "rep.jsonl", PID, [("A", "C:/x")], SITE_SHA, "prog.jsonl")
cmd1 = RR.plan_command("py", "req.json", "wd", "out.json", "base", "rep.jsonl", PID, [("A", "C:/x")], SITE_SHA, "prog.jsonl", no_hole_pass=True)
check("H6 by default the Plan command has no hole option (the engine's own default, on, applies)", "--no-hole-pass" not in cmd0 and cmd0[-2:] == ["--", "req.json"], cmd0)
check("H6 switched off, the command carries the plain option --no-hole-pass (no value), before the request file", cmd1.count("--no-hole-pass") == 1 and [c for c in cmd1 if c != "--no-hole-pass"] == cmd0 and cmd1.index("--no-hole-pass") < cmd1.index("--"), cmd1)
check("H6 only a real True turns the option on in the command (a string or a 1 does not)", all("--no-hole-pass" not in RR.plan_command("py", "r", "w", "o", "base", "rf", PID, [], SITE_SHA, None, no_hole_pass=v) for v in ("yes", 1, None, False, "True")), None)
for label, helptxt, off, expect in (("an engine that lists it, switched ON (the default)", HELP_HOLE, False, False), ("an engine that lists it, switched OFF", HELP_HOLE, True, True),
                                    ("an older engine, switched OFF", HELP_BASE + " request\n", True, False), ("an engine whose help only mentions it inside another option's words, switched OFF", HELP_MENTION, True, False)):
    seen = []
    with tempfile.TemporaryDirectory() as tmp:
        st = RR.RequestSettings(Path(tmp) / RR.SETTINGS_NAME)
        si, run = make_run(tmp, line(1, 5, 2), seen, help_text=helptxt, settings=st)
        if off:
            st.set_hole_pass(False)
        run.plan(PID)
        until(lambda: seen)
        got = seen[0] if seen else []
        check(f"H6 {label}: the Plan command {'carries' if expect else 'does not carry'} --no-hole-pass", ("--no-hole-pass" in got) is expect and bool(got), got)
        stop(run)
with tempfile.TemporaryDirectory() as tmp:
    seen = []
    st = RR.RequestSettings(Path(tmp) / RR.SETTINGS_NAME)
    st.set_hole_pass(False)
    si, run = make_run(tmp, line(1, 5, 2), seen, settings=st)
    run.plan(PID)
    until(lambda: seen)
    first_cmd = list(seen[0])
    stop(run)
    check("H6 the option is passed to draft-request only; the other options are the ones they were (--progress-file, --preview, the report file)", has_flag(first_cmd, "--progress-file") and "--preview" in first_cmd and has_flag(first_cmd, "--report-file") and first_cmd.count("--no-hole-pass") == 1, first_cmd)
    bc = RR.build_command("py", Path(tmp) / "e.json", Path(tmp) / "cut", Path(tmp) / "f.mp4", [], None)
    check("H6 a Build never gets it", "--no-hole-pass" not in bc, bc)

# ================= H7: the switch is kept in the app's own settings file, default on
with tempfile.TemporaryDirectory() as tmp:
    f = Path(tmp) / "work" / RR.SETTINGS_NAME
    s0 = RR.RequestSettings(f)
    check("H7 with no settings file the second listen is on", s0.hole_pass is True and not f.exists(), None)
    s0.set_hole_pass(False)
    check("H7 switching it off writes one small file in the work folder (schema and one yes/no), nothing else", f.is_file() and json.loads(f.read_text(encoding="utf-8")) == {"schema": RR.RequestSettings.SCHEMA, "hole_pass": False} and not list(f.parent.glob("*.tmp")), list(f.parent.iterdir()) if f.parent.is_dir() else "no work folder was made")
    check("H7 a new start (a new object on the same file) still has it off", RR.RequestSettings(f).hole_pass is False, None)
    s0.set_hole_pass(True)
    check("H7 switching it on again is kept too", RR.RequestSettings(f).hole_pass is True and json.loads(f.read_text(encoding="utf-8"))["hole_pass"] is True, None)
    for nm, content in (("damaged", "{not json"), ("of another schema", json.dumps({"schema": "x/0", "hole_pass": False})), ("with a string yes/no", json.dumps({"schema": RR.RequestSettings.SCHEMA, "hole_pass": "false"})),
                        ("a list", "[1,2]"), ("with a zero", json.dumps({"schema": RR.RequestSettings.SCHEMA, "hole_pass": 0}))):
        f.write_text(content, encoding="utf-8")
        check(f"H7 a settings file that is {nm} means the default (on), never a crash and never silently off", RR.RequestSettings(f).hole_pass is True, content)
    check("H7 the settings file holds no path, no name and no word of any request", set(json.loads(json.dumps({"schema": RR.RequestSettings.SCHEMA, "hole_pass": False}))) == {"schema", "hole_pass"}, None)
    ro_dir = Path(tmp) / "ro"
    ro_dir.write_text("a file, so the folder cannot be made", encoding="utf-8")
    s1 = RR.RequestSettings(ro_dir / RR.SETTINGS_NAME)
    s1.set_hole_pass(False)
    check("H7 a settings file that cannot be written still switches it off for this session (no crash)", s1.hole_pass is False, None)
check("H7 the settings file's name is the one the app's start writes into the work folder, beside request-folders.json", RR.SETTINGS_NAME == "request-settings.json" and "RequestSettings(Path(STATE[\"work\"]) / _rq.SETTINGS_NAME)" in inspect.getsource(D.make_server), None)

# ================= H8: the card: what the page is told, the door, the checkbox
SAVE = {k: D.STATE.get(k) for k in ("runner",)}


def hole_of():
    return D.request_run_status(PID).get("hole") or {}

try:
    with tempfile.TemporaryDirectory() as tmp:
        seen = []
        st = RR.RequestSettings(Path(tmp) / RR.SETTINGS_NAME)
        si, run = make_run(tmp, None, seen, settings=st)
        D.STATE["runner"] = run
        got = D.request_run_status(PID)
        check("H8 the card's status holds the second-listen choice: available, on, the label; and the one sentence while it is on", got.get("hole") == {"available": True, "on": True, "label": RR.HOLE_LABEL, "note": RR.HOLE_INTRO}, got.get("hole"))
        check("H8 the old keys of the status are all still there", {"folders", "run"} <= set(got), set(got))
        off = D.request_hole_pass({"on": False})
        check("H8 the door switches it off, says so, and the sentence goes (a switched-off person gets the old words)", off == {"available": True, "on": False, "label": RR.HOLE_LABEL, "note": ""} and RR.RequestSettings(Path(tmp) / RR.SETTINGS_NAME).hole_pass is False, off)
        check("H8 the status then shows it off", hole_of().get("on") is False and hole_of().get("note") == "", hole_of())
        errs = []
        for body in ({}, {"on": "false"}, {"on": 0}, {"on": None}, {"on": 1}, {"on": True, "extra": 1}, {"On": True}, {"on": [True]}):
            try:
                D.request_hole_pass(body)
                errs.append(("accepted", body))
            except D.Problem as e:
                if str(e) != "Bad request.":
                    errs.append((str(e), body))
        check("H8 the door takes exactly one key, a real true or false: anything else is 'Bad request.' and changes nothing", not errs and RR.RequestSettings(Path(tmp) / RR.SETTINGS_NAME).hole_pass is False, errs)
        bad_run = []
        for v in ("false", 0, None, 1, [False]):
            try:
                run.set_hole_pass(v)
                bad_run.append(v)
            except RR.RunRefused:
                pass
        check("H8 the runner itself takes only a real true or false (anything else is refused and changes nothing)", not bad_run and run.settings.hole_pass is False, bad_run)
        D.request_hole_pass({"on": True})
        check("H8 and switching it on again works", hole_of().get("on") is True, None)
        stop(run)
    with tempfile.TemporaryDirectory() as tmp:
        seen = []
        si, run = make_run(tmp, None, seen, help_text=HELP_BASE + " request\n")
        D.STATE["runner"] = run
        check("H8 an engine without the option: the card gets nothing about it (no checkbox, no sentence: the old card)", hole_of() == {"available": False}, hole_of())
        stop(run)
    D.STATE["runner"] = None
    try:
        D.request_hole_pass({"on": False})
        refused = False
    except D.Problem:
        refused = True
    check("H8 with no signed-in computer the door says to sign in first", refused, None)
finally:
    D.STATE.update(SAVE)
check("H8 the door is one of the page's own routes (the activity log's closed vocabulary knows it)", "request-hole-pass" in D.ENDPOINTS, None)
js = D.JS if hasattr(D, "JS") else D.PAGE
seg = js[js.find("const hole = r.hole"):js.find("const hole = r.hole") + 1100] if "const hole = r.hole" in js else ""
check("H8 the page draws the checkbox only when the status says it is available, from the status's own label and sentence", "r.hole && r.hole.available" in seg and "hole.label" in seg and "hole.note" in seg and "type: 'checkbox'" in seg, seg[:200])
check("H8 the checkbox is a person's press only (a script's change does nothing) and is closed while a run is going", "!ev.isTrusted" in seg and "disabled: busy" in seg and "checked: !!hole.on" in seg, seg[:300])
check("H8 the press posts exactly one key, on, to the one door", "api('/api/request-hole-pass', { on: bx.checked })" in seg, seg[:300])
check("H8 the new words are in the page's source only through the status (the card's JS holds no copy that could drift)", "listens again" not in js and "Also listen again" not in js, None)

# ================= H9: the engine's own help and its own progress tracker (needs RYAGRAM_ENGINE_DIR: an export of faces-compilations-holes-1130 or later)
ENGINE = os.environ.get("RYAGRAM_ENGINE_DIR", "")
cp = Path(ENGINE) / "ryagram" / "local" / "compilation_progress.py" if ENGINE else None
if not cp or not cp.is_file() or "second_pass" not in cp.read_text(encoding="utf-8"):
    print("SKIPPED  v19 H9 the real-engine checks (set RYAGRAM_ENGINE_DIR to an export of faces-compilations-holes-1130 or later): NOT RUN, not a pass")
    SKIPPED.append("H9")
else:
    env = dict(os.environ, PYTHONPATH=ENGINE, PYTHONIOENCODING="utf-8", NO_PROXY="127.0.0.1,localhost")
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, "-B", "-m", "ryagram.local", "draft-request", "--help"], cwd=tmp, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        helptext = r.stdout + r.stderr
        check("H9 the real engine's own help for draft-request lists --no-hole-pass (the app's own test for passing it)", r.returncode == 0 and RR.help_lists_flag(helptext, RR.HOLE_FLAG), helptext[-300:])
        cmd = RR.plan_command(sys.executable, Path(tmp) / "r.json", Path(tmp) / "wd", Path(tmp) / "o.json", "base", Path(tmp) / "rep.jsonl", PID, [("A", str(tmp))], SITE_SHA, Path(tmp) / "p.jsonl", no_hole_pass=True)
        flags = sorted({c.split("=", 1)[0] for c in cmd[3:] if c.startswith("--") and c != "--"})
        check("H9 every option the app's Plan command uses, with the switch off, is in the real engine's own help", "--no-hole-pass" in flags and all(f in helptext for f in flags), [f for f in flags if f not in helptext])
        script = ("import json,sys\nfrom ryagram.local.compilation_progress import Tracker\nout=open(sys.argv[1],'w',encoding='utf-8')\n"
                  "def local(rec):\n    out.write(json.dumps(rec)+'\\n'); out.flush()\n"
                  "t=Tracker(local=local, local_every_s=0)\nfiles=[('a.mp4',60000),('b.mp4',30000)]\nt.begin(files)\n"
                  "for i,(p,_w) in enumerate(files,1):\n    t.event({'stage':'listening','n':i,'of':2,'name':p,'path':p})\n"
                  "    for f in (0.2,0.5,0.9):\n        t.event({'stage':'hearing','path':p,'fraction':f})\n"
                  "    for d in range(0,4):\n        t.event({'stage':'second_pass','path':p,'done':d,'total':3})\n    t.event({'stage':'heard','path':p})\n"
                  "t.event({'stage':'listened'})\nout.close()\n")
        outp = Path(tmp) / "real.jsonl"
        r = subprocess.run([sys.executable, "-B", "-c", script, str(outp)], cwd=tmp, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
        raw = [json.loads(x) for x in outp.read_text(encoding="utf-8").splitlines()] if outp.is_file() else []
        check("H9 the real tracker wrote lines, some with the two hole keys (and not the last line of a video's pass)", r.returncode == 0 and len(raw) > 8 and sum(1 for x in raw if "hole_total" in x) >= 4, (r.returncode, r.stderr[-200:], len(raw)))
        views = [RR.parse_progress_line(json.dumps(x)) for x in raw]
        check("H9 the app reads the hole pair on exactly the real lines that have it", [("hole_total" in v) for v in views] == [("hole_total" in x) for x in raw], None)
        check("H9 the site is told the same numbers for every real line with and without its hole keys, and only the three keys", all(RR.site_progress(v, "plan") == RR.site_progress(RR.parse_progress_line(json.dumps(strip(x))), "plan") and set(RR.site_progress(v, "plan")) <= set(SITE3) for v, x in zip(views, raw)), None)
        pcts = [v.get("percent") for v in views]
        check("H9 the real lines' overall percent never goes down and the page's overall bar is never hidden", all(isinstance(p, int) for p in pcts) and all(b >= a for a, b in zip(pcts, pcts[1:])) and all(isinstance(RR.progress_view(v, "plan")["overall"], int) for v in views if RR.progress_view(v, "plan")), pcts)
        fp = [(v["file_index"], v["file_percent"]) for v in views if v["phase"] == "listening"]
        check("H9 inside one real video the page's own bar never goes down", all(b[1] >= a[1] for a, b in zip(fp, fp[1:]) if a[0] == b[0]), fp)
        words = [RR.progress_view(v, "plan")["detail"] for v in views if v["phase"] == "listening"]
        check("H9 the second-listen words are on real lines with the pair and on no other", [("again" in w) for w in words] == [("hole_total" in v) for v in views if v["phase"] == "listening"] and any("again" in w for w in words), words[:6])

print()
print(f"{len(FAILS)} FAIL" if FAILS else "all passed", "| sections not run:", SKIPPED or "none")
sys.exit(1 if FAILS else 0)
