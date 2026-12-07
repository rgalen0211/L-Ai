"""v11 of the desktop app (FACES 11-28): "Check your matches" (the person presses Confirm or Reject on each of their own matches; answers stay on this computer; a closed count report goes to the site only
on the person's opt-in and press) and the open fixes (a ring while Plan and Build run, a bar for the video and a bar overall, the hand-made section closed). Plain Python, no network, no engine, no speech model, no
real footage: every video is a few invented bytes, every phrase and folder name below is invented.

    py -I -B tests/test_app_calibrate.py          (exit 0 = every check passed)
"""
from __future__ import annotations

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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ryagram_calibrate as C  # noqa: E402
import ryagram_requests as RR  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


PID = "11111111-2222-3333-4444-555555555555"
SHA = "ab" * 32
PHRASE = "purple banana"
NAMES = ["Holiday Clips", "Birthday Tapes"]
SECRET_FILES = ("Secret_Wedding_Day2.mp4", "Bedtime_Story_7.mp4")


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class SignIn:
    def __init__(self, status=200, obj=None, fail=False):
        self.calls, self.code, self.obj, self.fail = [], status, obj if obj is not None else {"ok": True}, fail

    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        self.calls.append((method, route, json.loads(json.dumps(body))))
        if self.fail:
            raise OSError("no internet")
        return self.code, self.obj


def make_world(tmp, n=8, files=SECRET_FILES):
    """Two chosen folders holding invented 'videos' (a few bytes each), and a draft's clips that point into them."""
    have, root = {}, Path(tmp) / "Users" / "Ana"
    for nm in NAMES:
        d = root / ("Private_" + nm.replace(" ", "_"))
        d.mkdir(parents=True, exist_ok=True)
        for f in files:
            (d / f).write_bytes(b"not a real video " + f.encode())
        have[nm] = str(d)
    clips = [{"id": f"c{i}", "file_name": f"{NAMES[i % 2]}/{files[i % 2]}", "in_s": 1.0 + i * 5, "out_s": 3.0 + i * 5, "slot": f"source-{i % 2 + 1}"} for i in range(n)]
    return have, {"sha": SHA, "phrase": PHRASE, "clips": clips}


def fake_cut(src, start, end, dst):
    Path(dst).write_bytes(b"CUT" + str(start).encode() + b"-" + str(end).encode())
    return True


FRAME_CALLS = []


def fake_frame(src, at, dst):
    FRAME_CALLS.append((str(src), at))
    Path(dst).write_bytes(b"JPG" + str(at).encode())
    return True


def new_cal(tmp, si=None, clock=None, cutter=fake_cut, gold=None, seed=7, framer=fake_frame):
    si = si or SignIn()
    clock = clock or Clock()
    return C.Calibrate(Path(tmp) / "work" / "calibrate-answers.json", Path(tmp) / "work" / "calibrate-clips", si, clock=clock, cutter=cutter, framer=framer, gold_dir=gold, seed=seed), si, clock


def answer_all(cal, clock, have, src, how=lambda n, it: "confirm", skip=()):
    """Play each row's clip and answer it, as a person would (the clock moves past the clip's length)."""
    v = cal.view(PID, src["sha"])
    for n, it in enumerate(v["items"], 1):
        if it["id"] in skip:
            continue
        cal.clip(PID, src["sha"], it["id"], have)
        clock.t += 20
        cal.answer(PID, src["sha"], it["id"], how(n, it))
    return cal.view(PID, src["sha"])


def refused(fn, *a):
    try:
        fn(*a)
    except C.Refused as e:
        return str(e)
    return None


# ================= C1: finding the person's own video, only inside the folder they chose =================
with tempfile.TemporaryDirectory() as tmp:
    have, src = make_world(tmp)
    ok1 = C.resolve_source(f"Holiday Clips/{SECRET_FILES[0]}", have)
    check("v11 C1 a draft clip's file is found inside the folder the person chose (by the request's folder name)", ok1 is not None and ok1.is_file() and str(ok1).startswith(str(Path(have['Holiday Clips']).resolve())), ok1)
    ok2 = C.resolve_source(f"Private_Holiday_Clips\\{SECRET_FILES[0]}", have)
    check("v11 C1 ... or by the last part of the chosen directory, written with backslashes", ok2 == ok1, ok2)
    bad = ["Holiday Clips/../../Secret.mp4", "Holiday Clips/..\\x.mp4", "C:/Windows/x.mp4", "Holiday Clips/C:/x.mp4", "/etc/passwd", "", "Nowhere/x.mp4", "Holiday Clips/missing.mp4", None, 5, "Holiday Clips/"]
    check("v11 C1 a `..`, a drive letter, a missing file, a name that is not a folder of the request, or not a string gives nothing", all(C.resolve_source(b, have) is None for b in bad), [b for b in bad if C.resolve_source(b, have)])
    (Path(have["Holiday Clips"]) / "notes.txt").write_text("x", encoding="utf-8")
    check("v11 C1 a file that is not a video is not served", C.resolve_source("Holiday Clips/notes.txt", have) is None, None)
    out = Path(tmp) / "outside"
    out.mkdir()
    (out / "evil.mp4").write_bytes(b"x")
    link = Path(have["Holiday Clips"]) / "linkdir"
    made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(out)], capture_output=True, text=True).returncode == 0 if sys.platform == "win32" else False
    check("v11 C1 a folder link that leads outside the chosen folder is refused", (not made) or C.resolve_source("Holiday Clips/linkdir/evil.mp4", have) is None, made)

# ================= C2: the list =================
with tempfile.TemporaryDirectory() as tmp:
    have, src = make_world(tmp, n=8)
    cal, si, clock = new_cal(tmp)
    lst = cal.ensure(PID, src, have)
    kinds = [i["kind"] for i in lst["items"]]
    check("v11 C2 the list holds the person's own clips, and (with 6 or more) two repeats of earlier ones, no pack clip when there is no pack", kinds.count("own") == 8 and kinds.count("repeat") == 2 and kinds.count("gold") == 0, kinds)
    reps = [i for i in lst["items"] if i["kind"] == "repeat"]
    pos = {i["id"]: n for n, i in enumerate(lst["items"])}
    check("v11 C2 each repeat comes at least 3 rows after the clip it repeats", all(pos[r["id"]] - pos["" + r["of"]] >= 3 for r in reps), [(pos[r["id"]], pos[r["of"]]) for r in reps])
    far = []
    for sd in range(1, 25):
        cs, _s2, _c2 = new_cal(Path(tmp) / f"seed{sd}", seed=sd)
        li = cs.ensure(PID, src, have)["items"]
        ps = {i["id"]: n for n, i in enumerate(li)}
        far += [ps[r["id"]] - ps[r["of"]] for r in li if r["kind"] == "repeat"]
    check("v11 C2 over 24 different draws every repeat comes at least 3 rows after the clip it repeats (never before it)", far and min(far) >= 3, sorted(far)[:5])
    again = cal.ensure(PID, {**src, "clips": list(reversed(src["clips"]))}, have)
    check("v11 C2 a second Plan of the same request does not change the list or open a second one", again is lst or again["items"] == lst["items"], None)
    other = cal.ensure(PID, {**src, "sha": "cd" * 32}, have)
    check("v11 C2 a request that was changed (a new fingerprint) gets its own list", other is not lst and other["items"] != [], None)
    small_have, small = make_world(tmp, n=4)
    cal2, _s, _c = new_cal(Path(tmp) / "b")
    check("v11 C2 a short list (under 6 clips) has no repeats", [i["kind"] for i in cal2.ensure(PID, small, small_have)["items"]] == ["own"] * 4, None)
    holes = dict(src, clips=src["clips"] + [{"file_name": "Holiday Clips/gone.mp4", "in_s": 1, "out_s": 3}, {"file_name": "..\\x.mp4", "in_s": 1, "out_s": 3}, {"file_name": "Holiday Clips/" + SECRET_FILES[0], "in_s": 5, "out_s": 5.1},
                                              {"file_name": "Holiday Clips/" + SECRET_FILES[0], "in_s": "x", "out_s": 4}, "junk", {"in_s": 1}])
    cal3, _s, _c = new_cal(Path(tmp) / "c")
    l3 = cal3.ensure(PID, holes, have)
    check("v11 C2 a clip whose file is missing, outside the folder, too short, with odd numbers, or not a clip is left out; the others stay", [i["kind"] for i in l3["items"]].count("own") == 8, [i["kind"] for i in l3["items"]].count("own"))
    big_have, big = make_world(tmp, n=60)
    cal4, _s, _c = new_cal(Path(tmp) / "d")
    check(f"v11 C2 the list holds at most {C.MAX_OWN} of the person's own clips", [i["kind"] for i in cal4.ensure(PID, big, big_have)["items"]].count("own") == C.MAX_OWN, None)

# ================= C3: what the page may see =================
with tempfile.TemporaryDirectory() as tmp:
    have, src = make_world(tmp)
    pack = Path(tmp) / "pack"
    pack.mkdir()
    rows = []
    for k in (1, 2, 3, 4):
        (pack / f"pd-00{k}.mp4").write_bytes(b"pd")
        rows.append({"id": f"pd-00{k}", "file": f"pd-00{k}.mp4", "phrase": f"invented line {k}"})
    (pack / "pack.json").write_text(json.dumps(rows), encoding="utf-8")
    cal, si, clock = new_cal(tmp, gold=pack)
    cal.ensure(PID, src, have)
    v = cal.view(PID, SHA)
    blob = json.dumps(v)
    check("v11 C3 the page's view shows rows with a number, a phrase and an answer; it names no file, folder, path, row kind, pack id or time", not any(x in blob for x in (*SECRET_FILES, "Private_", "Holiday", "Users", "Ana", "repeat", "gold", "pd-0", "own", "in_s", "out_s", "~r", ".mp4", "\\\\", tmp)), [x for x in (*SECRET_FILES, "Private_", "repeat", "gold", "pd-0", "~r", ".mp4") if x in blob])
    check("v11 C3 the row ids are opaque: none looks like a clip hash, a repeat mark or a pack id", all(re.fullmatch(r"[0-9a-f]{12}", i["id"]) for i in v["items"]) and len({i["id"] for i in v["items"]}) == len(v["items"]), [i["id"] for i in v["items"]][:4])
    check("v11 C3 pack clips are mixed in (up to 3) among the person's own and the page cannot tell them apart", len(v["items"]) == 8 + 2 + 3 and {tuple(sorted(i)) for i in v["items"]} == {("answer", "id", "n", "phrase", "unplayable")}, len(v["items"]))
    check("v11 C3 a row's number counts from 1 in order", [i["n"] for i in v["items"]] == list(range(1, len(v["items"]) + 1)), None)
    check(f"v11 C3 the number of confirmed clips needed for a free render is the named constant ({C.CONFIRMS_NEEDED}), shown in the words", v["needed"] == C.CONFIRMS_NEEDED and str(C.CONFIRMS_NEEDED) in v["progress_words"] and C.progress_words(3) == f"Confirmed: 3. A free render needs {C.CONFIRMS_NEEDED} confirmed clips.", v["progress_words"])
    check("v11 C3 the opt-in starts unticked, and Send is not possible", v["opt_in"] is False and v["can_send"] is False and v["sent"] is False, v)
    af = Path(tmp) / "work" / "calibrate-answers.json"
    check("v11 C3 the list is kept in one file in the app's work folder", af.is_file(), af)
    stored = af.read_text(encoding="utf-8") if af.is_file() else ""
    check("v11 C3 the answers file holds no folder path of this computer", "Private_" not in stored and "Users" not in stored and tmp not in stored, None)

# ================= C4: an answer is one press for one row, after the clip was played =================
with tempfile.TemporaryDirectory() as tmp:
    have, src = make_world(tmp)
    cal, si, clock = new_cal(tmp)
    cal.ensure(PID, src, have)
    it = cal.view(PID, SHA)["items"][0]
    check("v11 C4 an answer for a clip that was never fetched here is refused", refused(cal.answer, PID, SHA, it["id"], "confirm") is not None and cal.view(PID, SHA)["items"][0]["answer"] is None, None)
    f = cal.clip(PID, SHA, it["id"], have)
    check("v11 C4 asking for the clip makes a small playable file in the app's own clips folder", f.is_file() and f.parent == (Path(tmp) / "work" / "calibrate-clips") and f.read_bytes().startswith(b"CUT"), f)
    check("v11 C4 an answer right after the fetch (before the clip could have played) is refused", refused(cal.answer, PID, SHA, it["id"], "confirm") is not None and cal.view(PID, SHA)["items"][0]["answer"] is None, None)
    clock.t += 1.5
    check("v11 C4 ... and still refused at 1.5 s, before the clip can have played (v18: the draft's 2 s window plus 1 s each side is a 4 s clip, less a small slack)", refused(cal.answer, PID, SHA, it["id"], "reject") is not None, None)
    clock.t += 2.0
    check("v18 C4 ... and still refused at 3.5 s (the clip is 4 s long, less 0.2 s of slack: 3.8 s)", refused(cal.answer, PID, SHA, it["id"], "reject") is not None, None)
    clock.t += 0.4
    r = cal.answer(PID, SHA, it["id"], "confirm")
    check("v11 C4 after the clip has had time to play, Confirm is saved", r == {"saved": True} and cal.view(PID, SHA)["items"][0]["answer"] == "confirm", None)
    cal.answer(PID, SHA, it["id"], "reject")
    check("v11 C4 the person can change their mind: the last press stands", cal.view(PID, SHA)["items"][0]["answer"] == "reject", None)
    odd = ["maybe", "Confirm", "CONFIRM", "yes", "", None, 1, True, ["confirm"], {"a": 1}]
    check("v11 C4 only 'confirm' and 'reject' are answers: anything else is refused and changes nothing", all(refused(cal.answer, PID, SHA, it["id"], o) for o in odd) and cal.view(PID, SHA)["items"][0]["answer"] == "reject", [o for o in odd if not refused(cal.answer, PID, SHA, it["id"], o)])
    check("v11 C4 a row that is not in the list is refused, for the clip and for the answer", refused(cal.answer, PID, SHA, "ffffffffffff", "confirm") and refused(cal.clip, PID, SHA, "ffffffffffff", have), None)
    check("v11 C4 a request with no list is refused", refused(cal.answer, PID, "ee" * 32, it["id"], "confirm") and refused(cal.clip, PID, "ee" * 32, it["id"], have), None)
    short_have, short_src = make_world(tmp, n=3)
    short_src["clips"] = [{**c, "in_s": 1.0, "out_s": 1.9} for c in short_src["clips"]]
    cs, _ss, clk = new_cal(Path(tmp) / "short")
    cs.ensure(PID, short_src, short_have)
    sid = cs.view(PID, SHA)["items"][0]["id"]
    cs.clip(PID, SHA, sid, short_have)
    clk.t += 0.5
    early = refused(cs.answer, PID, SHA, sid, "confirm")
    clk.t += 0.4
    mid = refused(cs.answer, PID, SHA, sid, "confirm")
    clk.t += 1.9
    late = refused(cs.answer, PID, SHA, sid, "confirm")
    check("v11 C4 a short clip can be answered once its own length has passed (v18: a 0.9 s draft window is a 2.9 s clip: refused at 0.5 s and at 0.9 s, taken at 2.8 s)", early is not None and mid is not None and late is None, (early, mid, late))
    it2 = cal.view(PID, SHA)["items"][1]
    check("v11 C4 playing row 1 does not let row 2 be answered", refused(cal.answer, PID, SHA, it2["id"], "confirm") is not None, None)
    cal.clip(PID, SHA, it2["id"], have)
    clock.t += 5
    cal.answer(PID, SHA, it2["id"], "confirm")
    cal_b = C.Calibrate(Path(tmp) / "work" / "calibrate-answers.json", Path(tmp) / "work" / "calibrate-clips", si, clock=clock, cutter=fake_cut)
    vb = cal_b.view(PID, SHA)
    rows_b = vb.get("items", [])
    check("v11 C4 the answers are in a file on this computer: a new start of the app still has them", [i["answer"] for i in rows_b[:2]] == ["reject", "confirm"], rows_b[:2])
    check("v11 C4 ... but 'played' is not remembered across a start: the clip must be played again", len(rows_b) > 2 and refused(cal_b.answer, PID, SHA, rows_b[2]["id"], "confirm") is not None, None)
    check("v11 C4 nothing was sent while the person answered", si.calls == [], si.calls)
    cal_b.ensure(PID, {**src, "clips": list(reversed(src["clips"]))}, have)
    check("v11 C4 a second Plan of the same request (the list asked for again) keeps the answers already given", [i["answer"] for i in cal_b.view(PID, SHA).get("items", [])[:2]] == ["reject", "confirm"], None)

# ================= C5: a clip that cannot be made =================
with tempfile.TemporaryDirectory() as tmp:
    have, src = make_world(tmp, n=6)
    cal, si, clock = new_cal(tmp, cutter=lambda *a: False)
    cal.ensure(PID, src, have)
    v = cal.view(PID, SHA)
    msg = refused(cal.clip, PID, SHA, v["items"][0]["id"], have)
    check("v11 C5 a clip that cannot be cut says so in words and the row is marked as not playable", msg == C.W_COULD_NOT_PLAY and cal.view(PID, SHA)["items"][0]["unplayable"] is True, msg)
    ok_cal, si2, clock2 = new_cal(Path(tmp) / "z")
    ok_cal.ensure(PID, src, have)
    vv = ok_cal.view(PID, SHA)
    ok_cal.set_opt_in(PID, SHA, True)
    skip = {vv["items"][0]["id"]}
    ok_cal._data["lists"][ok_cal.key(PID, SHA)]["unplayable"].append(ok_cal._data["lists"][ok_cal.key(PID, SHA)]["items"][0]["id"])
    done = answer_all(ok_cal, clock2, have, src, skip=skip)
    check("v11 C5 a row that cannot be played does not block the list: the rest answered is complete", done["complete"] is True and done["can_send"] is True, done)

# ================= C6: the opt-in and the one send =================
with tempfile.TemporaryDirectory() as tmp:
    have, src = make_world(tmp, n=8)
    cal, si, clock = new_cal(tmp)
    cal.ensure(PID, src, have)
    check("v11 C6 Send before every row is answered is refused, and sends nothing", refused(cal.send, PID, SHA) == C.W_NEED_ALL and si.calls == [], si.calls)
    done = answer_all(cal, clock, have, src, how=lambda n, it: "confirm" if n % 3 else "reject")
    check("v11 C6 with every row answered but the box not ticked, Send is refused and sends nothing (it works without the opt-in, locally)", done["complete"] and not done["can_send"] and refused(cal.send, PID, SHA) == C.W_NEED_TICK and si.calls == [], (done["can_send"], si.calls))
    check("v11 C6 the opt-in takes only a true or false", refused(cal.set_opt_in, PID, SHA, "yes") and refused(cal.set_opt_in, PID, SHA, 1) and refused(cal.set_opt_in, PID, SHA, None), None)
    cal.set_opt_in(PID, SHA, True)
    check("v11 C6 once ticked, the view says Send is possible", cal.view(PID, SHA)["can_send"] is True, None)
    cal.set_opt_in(PID, SHA, False)
    check("v11 C6 unticking again makes it impossible again", cal.view(PID, SHA)["can_send"] is False and refused(cal.send, PID, SHA) == C.W_NEED_TICK, None)
    cal.set_opt_in(PID, SHA, True)
    r = cal.send(PID, SHA)
    body = si.calls[-1][2] if si.calls else {}
    check("v11 C6 the send goes out once, as one POST to the calibrate route, with exactly the closed keys", r["result"] == "ok" and r["sent"] is True and len(si.calls) == 1 and si.calls[0][:2] == ("POST", C.CALIBRATE_ROUTE) and set(body) == set(C.REPORT_KEYS), (r, si.calls))
    v = done
    exp_conf = sum(1 for n, i in enumerate(done["items"], 1) if i["answer"] == "confirm")
    own_rows = [i for i in cal._data["lists"][cal.key(PID, SHA)]["items"] if i["kind"] == "own"]
    ans = cal._data["lists"][cal.key(PID, SHA)]["answers"]
    check("v11 C6 the counts are the person's own: confirmed, rejected and total count only their own clips (not the repeats)", body["confirmed"] == sum(1 for i in own_rows if ans[i["id"]] == "confirm") and body["rejected"] == sum(1 for i in own_rows if ans[i["id"]] == "reject") and body["total"] == 8 and body["confirmed"] + body["rejected"] == 8 and done["confirmed"] == body["confirmed"] and done["rejected"] == body["rejected"], (body, done["confirmed"], done["rejected"]))
    check("v11 C6 the repeat check is reported as two counts (how many repeats, how many agreed), nothing about which", body["repeat_total"] == 2 and 0 <= body["repeat_agree"] <= 2 and body["gold"] == [], body)
    check("v11 C6 the body holds the request's id and fingerprint, whole numbers, and the opt-in true: no text of any kind", body["opt_in"] is True and body["project_id"] == PID and body["request_sha256"] == SHA and body["schema"] == C.REPORT_SCHEMA and all(isinstance(body[k], int) and not isinstance(body[k], bool) for k in ("confirmed", "rejected", "total", "repeat_total", "repeat_agree")), body)
    blob = json.dumps(si.calls)
    check("v11 C6 nothing of the person's videos, words or folders is in what was sent", not any(x in blob for x in (PHRASE, "banana", *SECRET_FILES, "Private_", "Holiday", "Birthday", "Users", ".mp4", tmp)), [x for x in (PHRASE, *SECRET_FILES, "Holiday", ".mp4") if x in blob])
    check("v11 C6 after it was taken the list is locked: no second send, no new answer, no change of the box, no more clips", refused(cal.send, PID, SHA) and refused(cal.answer, PID, SHA, done["items"][0]["id"], "reject") and refused(cal.set_opt_in, PID, SHA, False) and refused(cal.clip, PID, SHA, done["items"][0]["id"], have) and len(si.calls) == 1, len(si.calls))
    check("v11 C6 the view then says it was sent", cal.view(PID, SHA)["sent"] is True and cal.view(PID, SHA)["can_send"] is False and cal.view(PID, SHA)["send_words"] == C.W_SENT, None)
    cal5, si5, clock5 = new_cal(Path(tmp) / "agree")
    cal5.ensure(PID, src, have)
    cal5.set_opt_in(PID, SHA, True)
    answer_all(cal5, clock5, have, src, how=lambda n, it: "confirm")
    cal5.send(PID, SHA)
    b5 = si5.calls[-1][2]
    check("v11 C6 a person who confirms every row agrees with themselves on both repeats", b5["repeat_total"] == 2 and b5["repeat_agree"] == 2 and b5["confirmed"] == 8, b5)
    cal6, si6, clock6 = new_cal(Path(tmp) / "disagree", seed=7)
    cal6.ensure(PID, src, have)
    cal6.set_opt_in(PID, SHA, True)
    first = {}
    lst6 = cal6._data["lists"][cal6.key(PID, SHA)]
    refmap = {i["id"]: i["ref"] for i in lst6["items"]}
    for n, it in enumerate(lst6["items"]):
        cal6.clip(PID, SHA, it["ref"], have)
        clock6.t += 20
        cal6.answer(PID, SHA, it["ref"], "reject" if it["kind"] == "repeat" else "confirm")
    cal6.send(PID, SHA)
    b6 = si6.calls[-1][2]
    check("v11 C6 a repeat answered the other way is a disagreement: it shows in the counts (0 of 2 agreed)", b6["repeat_total"] == 2 and b6["repeat_agree"] == 0, b6)

# ================= C7: the closed report, and its answer words =================
GOOD = {"schema": C.REPORT_SCHEMA, "project_id": PID, "request_sha256": SHA, "confirmed": 5, "rejected": 2, "total": 8, "repeat_total": 2, "repeat_agree": 1, "gold": [{"gold_id": "pd-007", "answer": "confirm"}], "opt_in": True}
check("v11 C7 a good report passes the checker", C.check_report(GOOD) == [], C.check_report(GOOD))
planted = {
    "an extra key (a phrase)": {**GOOD, "phrase": PHRASE}, "an extra key (a path)": {**GOOD, "path": "C:\\Users\\Ana\\x.mp4"}, "an extra key (file_name)": {**GOOD, "file_name": SECRET_FILES[0]},
    "an extra key (a clip time)": {**GOOD, "in_s": 3.2}, "a missing key": {k: v for k, v in GOOD.items() if k != "total"}, "a negative count": {**GOOD, "confirmed": -1}, "a float count": {**GOOD, "confirmed": 2.5},
    "a boolean count": {**GOOD, "rejected": True}, "a count over the cap": {**GOOD, "total": 201}, "a string count": {**GOOD, "total": "8"}, "more answers than clips": {**GOOD, "confirmed": 8, "rejected": 3},
    "more agreed repeats than repeats": {**GOOD, "repeat_agree": 3}, "a pack id that is a file name": {**GOOD, "gold": [{"gold_id": "clip.mp4", "answer": "confirm"}]}, "a pack id with a path": {**GOOD, "gold": [{"gold_id": "../pd-007", "answer": "confirm"}]},
    "a gold answer outside the list": {**GOOD, "gold": [{"gold_id": "pd-007", "answer": "maybe"}]}, "a gold row with an extra key": {**GOOD, "gold": [{"gold_id": "pd-007", "answer": "confirm", "text": "hi"}]},
    "too many gold rows": {**GOOD, "gold": [{"gold_id": "pd-007", "answer": "confirm"}] * 7}, "gold that is not a list": {**GOOD, "gold": "pd-007"}, "no opt-in (false)": {**GOOD, "opt_in": False}, "no opt-in (the word yes)": {**GOOD, "opt_in": "yes"},
    "a project id that is not an id": {**GOOD, "project_id": "my wedding"}, "a fingerprint that is not a hash": {**GOOD, "request_sha256": "abc"}, "another schema": {**GOOD, "schema": "x"}, "not a dict": [GOOD]}
for what, p in planted.items():
    probs = C.check_report(p)
    s2 = SignIn()
    got = C.report_calibration(s2, p)
    check(f"v11 C7 refused before anything is sent: {what}", bool(probs) and got == "app_refused" and s2.calls == [], (probs, got))
for status, obj, word in ((200, {"ok": True}, "ok"), (200, {}, "refused"), (200, {"ok": "true"}, "refused"), (403, {"error": "x"}, "refused"), (400, {}, "refused"), (429, {}, "slow_down"), (500, {}, "offline"), (0, {}, "offline"), (503, None, "offline")):
    check(f"v11 C7 the site's answer {status} {obj} is the closed word {word!r}", C.report_calibration(SignIn(status, obj if obj is not None else {}), GOOD) == word, C.report_calibration(SignIn(status, obj if obj is not None else {}), GOOD))
check("v11 C7 no internet is the closed word 'offline' and never raises", C.report_calibration(SignIn(fail=True), GOOD) == "offline", None)
check("v11 C7 every closed word has a sentence for the person", set(C.SEND_WORDS) == set(C.RESULTS), set(C.RESULTS) ^ set(C.SEND_WORDS))
with tempfile.TemporaryDirectory() as tmp:
    have, src = make_world(tmp, n=6)
    for status, obj, word in ((500, {}, "offline"), (403, {}, "refused"), (429, {}, "slow_down")):
        cal, si, clock = new_cal(Path(tmp) / str(status), si=SignIn(status, obj))
        cal.ensure(PID, src, have)
        cal.set_opt_in(PID, SHA, True)
        answer_all(cal, clock, have, src)
        r = cal.send(PID, SHA)
        check(f"v11 C7 when the site says {word}, the answers stay on this computer, the list is not locked, and the person can press Send again", r["result"] == word and r["sent"] is False and cal.view(PID, SHA)["sent"] is False and cal.view(PID, SHA)["can_send"] is True and r["words"] == C.SEND_WORDS[word], r)
    cal.si = None

# ================= C8: the pack of public-domain clips (invented here) =================
with tempfile.TemporaryDirectory() as tmp:
    have, src = make_world(tmp, n=8)
    pack = Path(tmp) / "pack"
    pack.mkdir()
    good = []
    for k in (1, 2, 3, 4, 5):
        (pack / f"pd-00{k}.mp4").write_bytes(b"pd" + bytes([k]))
        good.append({"id": f"pd-00{k}", "file": f"pd-00{k}.mp4", "phrase": f"invented line {k}"})
    junk = [{"id": "pd-9", "file": "pd-001.mp4", "phrase": "x"}, {"id": "pd-010", "file": "../evil.mp4", "phrase": "x"}, {"id": "pd-011", "file": "missing.mp4", "phrase": "x"}, {"id": "pd-012", "file": "pd-001.mp4", "phrase": ""}, "junk", {"file": "a"}]
    (Path(tmp) / "evil.mp4").write_bytes(b"x")
    (pack / "pack.json").write_text(json.dumps(good + junk), encoding="utf-8")
    cal, si, clock = new_cal(tmp, gold=pack)
    check("v11 C8 the pack's usable rows are exactly the good ones (a bad id, a path out of the pack, a missing file, no phrase, a non-row are all left out)", sorted(g["id"] for g in cal._gold_pack()) == [g["id"] for g in good], [g["id"] for g in cal._gold_pack()])
    cal.ensure(PID, src, have)
    items = cal._data["lists"][cal.key(PID, SHA)]["items"]
    check("v11 C8 a pack with rows that have a bad id, a path out of the pack, a missing file or no phrase uses only the good rows, and at most 3", sorted(i["gold_id"] for i in items if i["kind"] == "gold") == sorted(set(i["gold_id"] for i in items if i["kind"] == "gold")) and 1 <= sum(1 for i in items if i["kind"] == "gold") <= C.MAX_GOLD and all(i["gold_id"] in {g["id"] for g in good} for i in items if i["kind"] == "gold"), [i for i in items if i["kind"] == "gold"])
    cal.set_opt_in(PID, SHA, True)
    answer_all(cal, clock, have, src, how=lambda n, it: "reject")
    cal.send(PID, SHA)
    b = si.calls[-1][2]
    check("v11 C8 the send carries each pack clip's pack id and the person's answer, and nothing else about it (the site holds the key)", len(b["gold"]) == sum(1 for i in items if i["kind"] == "gold") and all(set(g) == {"gold_id", "answer"} and g["answer"] == "reject" and re.fullmatch(r"pd-[0-9]{3}", g["gold_id"]) for g in b["gold"]) and C.check_report(b) == [], b)
    check("v11 C8 the pack rows are not in the person's own counts", b["total"] == 8 and b["confirmed"] + b["rejected"] == 8, b)
    cal0, si0, clock0 = new_cal(Path(tmp) / "nopack", gold=Path(tmp) / "no-such-pack")
    cal0.ensure(PID, src, have)
    check("v11 C8 with no pack the list is only the person's own (and the repeats) and everything works", all(i["kind"] != "gold" for i in cal0._data["lists"][cal0.key(PID, SHA)]["items"]), None)
    pp = refused(cal.clip, PID, SHA, cal.view(PID, SHA)["items"][0]["id"], have)
    check("v11 C8 after the list was sent even a pack clip is no longer served", pp is not None, None)
    # a pack clip is served from the pack folder only
    cal7, si7, clock7 = new_cal(Path(tmp) / "pk", gold=pack)
    cal7.ensure(PID, src, have)
    gi = [i for i in cal7._data["lists"][cal7.key(PID, SHA)]["items"] if i["kind"] == "gold"][0]
    served = cal7.clip(PID, SHA, gi["ref"], have)
    check("v11 C8 a pack clip is served from the pack's own folder", served.parent == pack.resolve() and served.is_file(), served)

# ================= C9: nothing answers by itself; the module only talks through the sign-in =================
src_c = (Path(C.__file__)).read_text(encoding="utf-8")
check("v11 C9 the only place an answer is written is the one `answer` method, which a press calls", len(re.findall(r'\["answers"\]\[', src_c)) == 1 and len(re.findall(r"def answer\(", src_c)) == 1, re.findall(r'\["answers"\]\[', src_c))
check("v11 C9 the module opens no network of its own: no socket, urllib, http, requests or ssl import; its one outside call is the sign-in's `api`", not re.search(r"^\s*(import|from)\s+(socket|urllib|http|requests|ssl|ftplib|smtplib)", src_c, re.MULTILINE) and len(re.findall(r"\.api\(", src_c)) == 1, re.findall(r"\.api\(", src_c))
check("v11 C9 no shell: the cutter runs an argument list, never shell=True, os.system or os.startfile", not re.search(r"shell\s*=\s*True|os\.system|os\.startfile", src_c), None)
check("v11 C9 no AI, model or key is called from the module", not re.search(r"anthropic|openai|api_key|token", src_c, re.IGNORECASE), re.findall(r"anthropic|openai|api_key|token", src_c, re.IGNORECASE))

# ================= C10: the real cutter, with a stand-in ffmpeg that records its argument list =================
with tempfile.TemporaryDirectory() as tmp:
    calls = []
    real_run = subprocess.run

    def fake_run(cmd, **kw):
        calls.append((cmd, kw))
        Path(cmd[-1]).write_bytes(b"mp4")
        return subprocess.CompletedProcess(cmd, 0)
    subprocess.run = fake_run
    try:
        srcf = Path(tmp) / "a.mp4"
        srcf.write_bytes(b"x")
        dst = Path(tmp) / "out.mp4"
        ok = C.ffmpeg_cut(srcf, 10.0, 12.5, dst, ffmpeg="ffmpeg-stand-in")
        cmd, kw = calls[0]
        check("v11 C10 the cut is an argument list started without a shell, with the start and the length of the match, and the file lands whole at its name", ok and isinstance(cmd, list) and not kw.get("shell") and cmd[0] == "ffmpeg-stand-in" and "-t" in cmd and cmd[cmd.index("-t") + 1] == "2.500" and dst.is_file() and not (Path(tmp) / "out.mp4.part.mp4").exists(), (cmd, kw))
        check("v11 C10 it cuts only the match: a coarse seek a little before, then an exact one", cmd.index("-ss") < cmd.index("-i") < len(cmd) - cmd[::-1].index("-ss") - 1 and cmd[cmd.index("-ss") + 1] == "7.000", cmd)
        calls.clear()
        C.ffmpeg_cut(srcf.with_suffix(".rmvb"), 10.0, 12.0, Path(tmp) / "o2.mp4", ffmpeg="f")
        check("v11 C10 an .rmvb is read from the start (its sound is off after a coarse seek)", calls and calls[0][0].count("-ss") == 1 and calls[0][0].index("-i") < calls[0][0].index("-ss"), calls[0][0] if calls else None)
    finally:
        subprocess.run = real_run
    check("v11 C10 with no ffmpeg at all the cut says no (the row becomes not playable) and never raises", C.ffmpeg_cut(Path(tmp) / "a.mp4", 1, 2, Path(tmp) / "x.mp4", ffmpeg="no-such-program-xyz") is False, None)
    srcl = Path(tmp) / "a.mp4"
    long_calls = []
    subprocess.run = lambda cmd, **kw: (long_calls.append(cmd), Path(cmd[-1]).write_bytes(b"m"), subprocess.CompletedProcess(cmd, 0))[2]
    try:
        C.ffmpeg_cut(srcl, 5.0, 500.0, Path(tmp) / "o3.mp4", ffmpeg="f")
    finally:
        subprocess.run = real_run
    check(f"v11 C10 a span longer than {C.MAX_CLIP_S} s is cut short to that", long_calls and long_calls[0][long_calls[0].index("-t") + 1] == f"{C.MAX_CLIP_S:.3f}", long_calls)

# ================= C11: the app's own doors, over real HTTP on 127.0.0.1 =================
try:
    import desktop_maker as D
except Exception as e:  # noqa: BLE001
    D = None
    check("v11 C11 desktop_maker imports", False, repr(e))
FILM_DAY = "2026-10-09"


class FakeProc:
    def __init__(self, rc, hold=False):
        self.returncode, self.stdout, self.stderr = (None if hold else rc), io.StringIO(""), io.StringIO("")

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = -9


def arg(cmd, flag):
    return next(c[len(flag) + 1:] for c in cmd if c.startswith(flag + "="))


def make_popen(files, n_clips, hold=False):
    def popen(cmd, **kw):
        if "draft-request" in cmd and hold:
            Path(arg(cmd, "--out")).write_text(json.dumps({"schema": "ryagram.request-draft/0", "found": 1, "edit": {"clips": [{"id": "c0", "file_name": f"{NAMES[0]}/{files[0]}", "in_s": 1.0, "out_s": 3.0}]}}), encoding="utf-8")
            return FakeProc(0, hold=True)
        if "draft-request" in cmd:
            cl = [{"id": f"c{i}", "file_name": f"{NAMES[i % 2]}/{files[i % 2]}", "in_s": 1.0 + i * 5, "out_s": 3.0 + i * 5} for i in range(n_clips)]
            Path(arg(cmd, "--out")).write_text(json.dumps({"schema": "ryagram.request-draft/0", "found": n_clips, "edit": {"clips": cl}}), encoding="utf-8")
            rf = Path(arg(cmd, "--report-file"))
            rf.write_text(json.dumps({"project_id": arg(cmd, "--project"), "request_sha256": "cd" * 32, "state": "done", "matches": n_clips, "clips": n_clips, "film_seconds": 12.5, "error_code": None}) + "\n", encoding="utf-8")
            return FakeProc(0)
        if "build-edit" in cmd:
            Path(arg(cmd, "--out")).write_bytes(b"film")
            p = FakeProc(0)
            p.stdout = io.StringIO("built x.mp4 (12.5 s) from 3 clip(s); receipt beside it\n")
            return p
        raise AssertionError("unexpected command")
    return popen


class SiteSignIn(SignIn):
    def api(self, method, route, body):
        if route == RR.ROUTE:
            return 200, {"requests": [{"project_id": PID, "title": "Family", "request": {"schema": "ryagram.compilation-request/0", "phrase": PHRASE, "search": "every", "folders": NAMES, "song": False, "clean_cuts": False, "rules": []},
                                       "sha256": SHA, "updated_at": "2026-11-27T10:00:00Z"}]}
        if route == RR.REPORT_ROUTE:
            self.calls.append((method, route, json.loads(json.dumps(body))))
            return 200, {"run_id": len(self.calls)}
        return super().api(method, route, body)


def real_runner(tmp, n_clips=8, hold=False):
    si = SiteSignIn()
    airq = RR.AiRequests(si, clock=lambda: 1e9)
    airq.status(force=True)
    have, _src = make_world(tmp)
    fm = RR.FolderMap(Path(tmp) / "request-folders.json")
    for nm, d in have.items():
        fm.set(PID, nm, d)
    run = RR.RequestRunner(airq, si, fm, engine_dir=tmp, work_dir=Path(tmp) / "work", out_dir=Path(tmp) / "films", popen=make_popen(SECRET_FILES, n_clips, hold), kill=lambda p: p.kill(), poll_s=0.01,
                           probe=lambda: (0, "usage: ryagram.local draft-request [--report-file REPORT_FILE] [--project PROJECT] [--preview] [--request-sha256 HEX] request"), state_file=Path(tmp) / "request-open-run.json", page_grace_s=1e6, reap_s=0.02, today=lambda: FILM_DAY)
    return si, run, have


if D is not None:
    with tempfile.TemporaryDirectory() as tmp:
        si, run, have = real_runner(tmp)
        check("v11 C11 before any Plan the runner has no draft to list", run.calibration_source(PID) is None, None)
        run.plan(PID)
        run.join(10)
        s = run.calibration_source(PID)
        check("v11 C11 after Plan the runner hands over the draft's clips, the phrase, the site's fingerprint and the chosen folders (for this computer's use only)", s and s["sha"] == SHA and s["phrase"] == PHRASE and len(s["clips"]) == 8 and set(s["have"]) == set(NAMES), s and {k: s[k] for k in ("sha", "phrase")})
        check("v11 C11 another request's id has no draft", run.calibration_source("99999999-2222-3333-4444-555555555555") is None, None)
        with tempfile.TemporaryDirectory() as tmp2:
            si2, run2, have2 = real_runner(tmp2, hold=True)
            run2.plan(PID)
            time.sleep(0.3)
            check("v11 C11 while Plan is still running there is no draft to list", run2.status()["state"] == "planning" and run2.calibration_source(PID) is None, run2.status())
            run2.cancel()
            run2.join(10)
            check("v11 C11 a cancelled Plan leaves nothing to list", run2.calibration_source(PID) is None, run2.status())
        check("v11 C11 the draft, the folders and the phrase are not in what the site was sent", not any(x in json.dumps(si.calls) for x in (PHRASE, "Holiday", ".mp4", "Private_")), None)

        clock = Clock()
        cal = C.Calibrate(Path(tmp) / "work" / "calibrate-answers.json", Path(tmp) / "work" / "calibrate-clips", si, clock=clock, cutter=fake_cut, framer=fake_frame, seed=3)
        saved = {k: D.STATE.get(k) for k in ("runner", "calib", "port", "token", "activity", "job", "out")}
        D.STATE.update(runner=run, calib=cal, token="tok-v11", job=None, activity=D.ActivityLog(tmp, enabled=False), out=Path(tmp) / "films")
        srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
        port = srv.server_address[1]
        D.STATE["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def http_(method, path, body=None, token="tok-v11", host=None, raw=False, hdr=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            h = {"Content-Type": "application/json", **(hdr or {})}
            if token is not None:
                h["X-Maker-Token"] = token
            if host:
                h["Host"] = host
            c.request(method, path, json.dumps(body) if body is not None else None, h)
            r = c.getresponse()
            data = r.read()
            hd = dict(r.getheaders())
            c.close()
            if raw:
                return r.status, data, hd
            try:
                return r.status, json.loads(data or b"{}")
            except ValueError:
                return r.status, {}
        try:
            Q = f"?project={PID}"
            s0, v0 = http_("GET", "/api/calibrate" + Q)
            check("v11 C11 GET /api/calibrate lists the matches: rows, phrase, answers, counts, the opt-in, the words", s0 == 200 and v0.get("available") and len(v0["items"]) == 10 and v0["phrase"] == PHRASE and v0["opt_in"] is False and v0["needed"] == C.CONFIRMS_NEEDED, (s0, str(v0)[:200]))
            check("v11 C11 ... and nothing in it names a file, a folder, a path or a kind of row", not any(x in json.dumps(v0) for x in (*SECRET_FILES, "Private_", "Holiday", "Users", ".mp4", "repeat", "gold", tmp)), None)
            s1, _ = http_("GET", "/api/calibrate" + Q, token=None)
            s2, _ = http_("GET", "/api/calibrate" + Q, token="wrong")
            s3, _ = http_("GET", "/api/calibrate" + Q, host="evil.example:%d" % port)
            s4, _ = http_("GET", "/api/calibrate" + Q, host="localhost.evil.com:%d" % port)
            check("v11 C11 no token, a wrong token, or another Host: refused (403) for the list", (s1, s2, s3, s4) == (403, 403, 403, 403), (s1, s2, s3, s4))
            it0 = v0["items"][0]["id"]
            u = f"/api/calibrate-clip{Q}&item={it0}&t=tok-v11"
            c1, data, hd = http_("GET", u, token=None, raw=True)
            check("v11 C11 the clip is served with the page token in the address (a video element sends no header), as mp4 bytes, with Range", c1 == 200 and data.startswith(b"CUT") and hd.get("Content-Type") == "video/mp4" and hd.get("Accept-Ranges") == "bytes", (c1, hd))
            c2, data2, hd2 = http_("GET", u, token=None, raw=True, hdr={"Range": "bytes=0-2"})
            check("v11 C11 a Range request gets the part (206)", c2 == 206 and data2 == b"CUT", (c2, data2))
            tu = f"/api/calibrate-thumb{Q}&item={it0}&t=tok-v11"
            t1, tdata, thd = http_("GET", tu, token=None, raw=True)
            tx, _, _ = http_("GET", f"/api/calibrate-thumb{Q}&item={it0}&t=wrong", token=None, raw=True)
            th, _, _ = http_("GET", tu, token=None, host="evil.example:%d" % port, raw=True)
            tn, _, _ = http_("GET", f"/api/calibrate-thumb{Q}&item=ffffffffffff&t=tok-v11", token=None, raw=True)
            tp, _, _ = http_("GET", f"/api/calibrate-thumb?project=99999999-2222-3333-4444-555555555555&item={it0}&t=tok-v11", token=None, raw=True)
            check("v21 L1 the thumbnail door serves a small jpg with the page token, and refuses a wrong token, another Host, an unknown row or another request's id", t1 == 200 and tdata.startswith(b"JPG") and thd.get("Content-Type") == "image/jpeg" and tx == 403 and th == 403 and tn == 404 and tp == 404, (t1, thd.get("Content-Type"), tx, th, tn, tp, tdata[:120]))
            cx, _, _ = http_("GET", f"/api/calibrate-clip{Q}&item={it0}&t=wrong", token=None, raw=True)
            ch, _, _ = http_("GET", u, token=None, host="evil.example:%d" % port, raw=True)
            cn, _, _ = http_("GET", f"/api/calibrate-clip{Q}&item=ffffffffffff&t=tok-v11", token=None, raw=True)
            cp, _, _ = http_("GET", f"/api/calibrate-clip?project=99999999-2222-3333-4444-555555555555&item={it0}&t=tok-v11", token=None, raw=True)
            cb, _, _ = http_("GET", f"/api/calibrate-clip?project=not-an-id&item={it0}&t=tok-v11", token=None, raw=True)
            check("v11 C11 a wrong token, another Host, an unknown row, another request's id, or a bad id gets no clip", cx == 403 and ch == 403 and cn == 404 and cp == 404 and cb in (400, 404), (cx, ch, cn, cp, cb))
            A = "/api/calibrate-answer"
            body = {"project_id": PID, "item": it0, "answer": "confirm"}
            a0, e0 = http_("POST", A, body)
            check("v11 C11 an answer right after the clip was fetched is refused in words (400), and nothing is stored", a0 == 400 and "play" in e0.get("error", "").lower() and cal.view(PID, SHA)["items"][0]["answer"] is None, (a0, e0))
            clock.t += 10
            a1, r1 = http_("POST", A, body)
            check("v11 C11 after the clip had time to play, the press is stored and the new list comes back", a1 == 200 and r1["items"][0]["answer"] == "confirm" and r1["confirmed"] >= 1, (a1, str(r1)[:200]))
            it1 = v0["items"][1]["id"]
            t2, _, _ = http_("GET", f"/api/calibrate-thumb{Q}&item={it1}&t=tok-v11", token=None, raw=True)
            clock.t += 30
            a_t, e_t = http_("POST", "/api/calibrate-answer", {"project_id": PID, "item": it1, "answer": "confirm"})
            check("v21 L2 a thumbnail alone never starts the speed bump: with only its picture fetched (and time passed) an answer is still refused in words, and nothing is stored", t2 == 200 and a_t == 400 and "play" in e_t.get("error", "").lower() and cal.view(PID, SHA)["items"][1]["answer"] is None, (t2, a_t, e_t))
            a2, _ = http_("POST", A, body, token=None)
            a3, _ = http_("POST", A, body, token="wrong")
            a4, _ = http_("POST", A, body, host="evil.example:%d" % port)
            a5, _ = http_("GET", A)
            check("v11 C11 no token, a wrong token, another Host: refused (403); a GET answers nothing", (a2, a3, a4) == (403, 403, 403) and a5 != 200, (a2, a3, a4, a5))
            for what, b in (("an extra key (a path)", {**body, "path": "C:\\x.mp4"}), ("an extra key (text)", {**body, "text": "hello"}), ("a missing answer", {"project_id": PID, "item": it0}), ("a list of items", {"project_id": PID, "item": [it0, it0], "answer": "confirm"}),
                            ("a bulk key", {"project_id": PID, "answers": {it0: "confirm"}}), ("a wrong answer", {**body, "answer": "maybe"}), ("a bad project id", {**body, "project_id": "x"}), ("an unknown row", {**body, "item": "ffffffffffff"}), ("an item that is a number", {**body, "item": 5})):
                st_, _e = http_("POST", A, b)
                check(f"v11 C11 the answer door refuses {what} (400)", st_ == 400, (st_, _e))
            check("v11 C11 there is no door that answers many rows at once", not any(p.startswith("/api/calibrate") and p not in ("/api/calibrate", "/api/calibrate-clip", "/api/calibrate-thumb", "/api/calibrate-answer", "/api/calibrate-optin", "/api/calibrate-pad", "/api/calibrate-send") for p in re.findall(r'"(/api/calibrate[a-z-]*)"', Path(D.__file__).read_text(encoding="utf-8"))), None)
            o0, ro = http_("POST", "/api/calibrate-optin", {"project_id": PID, "on": True})
            check("v11 C11 the opt-in door takes {project_id, on} and stores it", o0 == 200 and ro["opt_in"] is True, (o0, ro))
            o1, _ = http_("POST", "/api/calibrate-optin", {"project_id": PID, "on": "yes"})
            o2, _ = http_("POST", "/api/calibrate-optin", {"project_id": PID, "on": True, "x": 1})
            check("v11 C11 ... and refuses a yes that is not a true, and an extra key", o1 == 400 and o2 == 400, (o1, o2))
            sx, ex = http_("POST", "/api/calibrate-send", {"project_id": PID})
            check("v11 C11 Send with clips not yet answered is refused in words, and sends nothing", sx == 400 and "answer every clip" in ex.get("error", "").lower() and not [c for c in si.calls if c[1] == C.CALIBRATE_ROUTE], (sx, ex))
            for i in v0["items"]:
                http_("GET", f"/api/calibrate-clip{Q}&item={i['id']}&t=tok-v11", token=None, raw=True)
            clock.t += 20
            for n, i in enumerate(v0["items"]):
                http_("POST", A, {"project_id": PID, "item": i["id"], "answer": "confirm" if n % 4 else "reject"})
            ss1, es1 = http_("POST", "/api/calibrate-send", {"project_id": PID, "extra": 1})
            ss, rs = http_("POST", "/api/calibrate-send", {"project_id": PID})
            sent_calls = [c for c in si.calls if c[1] == C.CALIBRATE_ROUTE]
            check("v11 C11 Send (a bad body refused first) goes through the app's sign-in once, with the closed body, and the answer is the closed word and the new view", ss1 == 400 and ss == 200 and rs["result"] == "ok" and rs["sent"] is True and rs["view"]["sent"] is True and len(sent_calls) == 1 and set(sent_calls[0][2]) == set(C.REPORT_KEYS), (ss1, ss, str(rs)[:200], len(sent_calls)))
            check("v11 C11 the sent body has no phrase, file name, folder or path", not any(x in json.dumps(sent_calls) for x in (PHRASE, *SECRET_FILES, "Holiday", "Private_", ".mp4", tmp)), None)
            ss2, _ = http_("POST", "/api/calibrate-send", {"project_id": PID})
            check("v11 C11 a second Send is refused and sends nothing more", ss2 == 400 and len([c for c in si.calls if c[1] == C.CALIBRATE_ROUTE]) == 1, ss2)
            run.build(PID)
            run.join(10)
            vb = http_("GET", "/api/calibrate" + Q)[1]
            check("v11 C11 after Build the same list (and its sent state) is still there", vb.get("available") and vb["sent"] is True, str(vb)[:160])
            run.plan(PID)
            run.join(10)
            vc = http_("GET", "/api/calibrate" + Q)[1]
            check("v11 C11 a second Plan of the same request does not open a new list to send again", vc.get("available") and vc["sent"] is True and len(vc["items"]) == len(v0["items"]), str(vc)[:160])
            D.STATE["runner"] = None
            sn, _en = http_("GET", "/api/calibrate" + Q)
            check("v11 C11 not signed in: a plain refusal (400), no crash", sn == 400, sn)
        finally:
            srv.shutdown()
            D.STATE.update(saved)
        check("v11 C11 the new doors are in the activity log's closed list of endpoints, and their events are counts only", all(e in D.ENDPOINTS for e in ("calibrate", "calibrate-clip", "calibrate-answer", "calibrate-optin", "calibrate-send")) and all(D.ACTIVITY_EVENTS[e] == () for e in ("calibrate_answer", "calibrate_sent", "calibrate_send_failed")), None)

# ================= C12/O: the page script, run in node =================
js = D.maker_js() if D is not None else ""
page = D.PAGE if D is not None else ""
css = D.CSS if D is not None else ""


def grab(src, marker):
    s0 = src.find(marker)
    depth, i = 0, s0
    while s0 >= 0 and i < len(src):
        depth += (src[i] == "{") - (src[i] == "}")
        i += 1
        if depth == 0 and i > s0 + 30:
            break
    return src[s0:i] if s0 >= 0 else ""


cv_src, pv_src, rb_src = grab(js, "function calibrateView(x) {") + "\n" + grab(js, "function filmPlayer(pid) {") + grab(js, "function filmLabel(run) {"), grab(js, "function progressView() {"), grab(js, "function runBlock(x) {")       # v17: runBlock builds the film card with filmPlayer
check("v11 C12 the page script has the matches card, the progress card and the request block", bool(cv_src and pv_src and rb_src), (len(cv_src), len(pv_src), len(rb_src)))
check("v11 C12 the page writes no markup (no innerHTML, no inline style) in the new code", ".innerHTML" not in js and "setAttribute('style'" not in js and ".style.cssText" not in js and "outerHTML" not in js and "insertAdjacentHTML" not in js, None)

MOCK = r"""
const handlers = {};
const mkEl = (tag, attrs, ...kids) => { const n = { tag, attrs: attrs || {}, kids: kids.flat(), textContent: '', hidden: false, value: 0, isConnected: true, listeners: {}, checked: !!(attrs && attrs.checked), play() { n.played = (n.played || 0) + 1; return Promise.resolve(); },
  addEventListener(k, f) { n.listeners[k] = f; }, replaceChildren(...k) { n.kids = k.flat().map(x => x === null ? 'null' : x); } };
  Object.defineProperty(n, 'disabled', { get() { return n.attrs.disabled; }, set(v) { n.attrs.disabled = v; } }); return n; };       // v18: a button opened in place reads the same as one drawn open
const el = mkEl;
let NOW = 0; const performance = { now: () => NOW };
const T = 'tok';
const CALLS = []; let RESP = {};
async function api(path, body) { CALLS.push([path, body || null]); const r = RESP[path.split('?')[0]]; if (typeof r === 'function') return r(path, body); if (r instanceof Error) throw r; return r; }
function words(n) { if (n == null) return ''; return typeof n === 'string' ? n : [n.textContent || '', ...(n.kids || []).map(words)].join(' '); }
function find(n, pred, out) { out = out || []; if (n && typeof n === 'object') { if (pred(n)) out.push(n); (n.kids || []).forEach(k => find(k, pred, out)); } return out; }
const tick = async () => { for (let i = 0; i < 6; i++) await new Promise(r => setImmediate(r)); };
"""
VIEW = {"available": True, "title": "Check your matches", "intro": "INTRO", "hint": "HINT", "phrase": "purple banana", "confirmed": 1, "rejected": 0, "needed": 10, "progress_words": "Confirmed: 1. A free render needs 10 confirmed clips.", "complete": False,
        "opt_in": False, "optin_words": "My answers may be used to improve Ryagram.", "optin_note": "NOTE", "sent": False, "can_send": False, "send_words": "Answer every clip to send.", "send_label": "Send my answers",
        "items": [{"n": 1, "id": "aaaaaaaaaaaa", "phrase": "purple banana", "answer": None, "unplayable": False}, {"n": 2, "id": "bbbbbbbbbbbb", "phrase": "purple banana", "answer": "confirm", "unplayable": False},
                  {"n": 3, "id": "cccccccccccc", "phrase": "purple banana", "answer": None, "unplayable": True}]}
JS_CAL = MOCK + r"""
%s
(async () => {
  const x = { project_id: 'p-1' };
  const out = {};
  RESP['/api/calibrate'] = %s;
  RESP['/api/calibrate-answer'] = (p, b) => ({ ...%s, items: %s.items.map(i => i.id === b.item ? { ...i, answer: b.answer } : i) });
  RESP['/api/calibrate-optin'] = (p, b) => ({ ...%s, opt_in: b.on });
  RESP['/api/calibrate-send'] = () => ({ result: 'ok', words: 'Sent. Thank you.', sent: true, view: { ...%s, sent: true, opt_in: true, can_send: false, send_words: 'Sent. Thank you.' } });
  const cv = calibrateView(x);
  out.hiddenAtStart = cv.node.hidden;
  cv.ensureLoaded(); cv.ensureLoaded(); await tick();
  out.loadCalls = CALLS.filter(c => c[0].startsWith('/api/calibrate?')).length;
  out.loadUrl = (CALLS[0] || [])[0];
  out.hiddenAfter = cv.node.hidden;
  const all = () => words(cv.node).replace(/\s+/g, ' ');
  out.text = all();
  const rows = find(cv.node, n => n.tag === 'li');
  out.rows = rows.length;
  const btns = (i, label) => find(rows[i], n => n.tag === 'button' && words(n).trim() === label)[0];
  out.confirmDisabledBefore = btns(0, 'Confirm').attrs.disabled === true || btns(0, 'Confirm').attrs.disabled === undefined ? btns(0, 'Confirm').attrs.disabled : btns(0, 'Confirm').attrs.disabled;
  out.rejectDisabledBefore = btns(0, 'Reject').attrs.disabled;
  out.playDisabledUnplayable = btns(2, 'Play').attrs.disabled;
  out.stateWords = rows.map(r => find(r, n => n.attrs && n.attrs.class === 'calibrate-state').map(words).join('').trim());
  // a synthetic click (isTrusted false) does nothing
  CALLS.length = 0;
  btns(0, 'Play').attrs.onclick({ isTrusted: false });
  out.syntheticPlayCalls = CALLS.length;
  const player = find(cv.node, n => n.tag === 'video')[0];
  out.srcAfterSynthetic = player.src || ''; out.syntheticPlayed = player.played || 0;
  btns(0, 'Play').attrs.onclick({ isTrusted: true });
  out.srcAfterReal = player.src || ''; out.played = player.played || 0;
  // the clip plays to its end as the browser reports it: the answer buttons open (v18: the browser's own events, a trusted play, forward time, the end)
  player.duration = 2; player.paused = false; player.currentTime = 0; NOW = 0;
  player.listeners.play({ isTrusted: true });
  for (const t of [0.5, 1, 1.5, 2]) { NOW += 500; player.currentTime = t; player.listeners.timeupdate({ isTrusted: true }); }
  player.listeners.ended({ isTrusted: true }); await tick();
  const rows2 = find(cv.node, n => n.tag === 'li');
  const b2 = (i, label) => find(rows2[i], n => n.tag === 'button' && words(n).trim() === label)[0];
  out.confirmDisabledAfter = b2(0, 'Confirm').attrs.disabled; out.otherRowStillClosed = b2(1, 'Confirm').attrs.disabled;
  CALLS.length = 0;
  b2(0, 'Confirm').attrs.onclick({ isTrusted: false }); await tick();
  out.syntheticAnswerCalls = CALLS.length;
  b2(0, 'Confirm').attrs.onclick({ isTrusted: true }); await tick();
  out.answerCalls = CALLS.slice();
  const rows3 = find(cv.node, n => n.tag === 'li');
  out.stateAfter = find(rows3[0], n => n.attrs && n.attrs.class === 'calibrate-state').map(words).join('').trim();
  // the opt-in box
  const box = find(cv.node, n => n.tag === 'input')[0];
  out.boxChecked = box.attrs.checked; out.boxType = box.attrs.type;
  CALLS.length = 0;
  box.attrs.onchange({ isTrusted: false, currentTarget: { checked: true } }); await tick();
  out.syntheticOptinCalls = CALLS.length;
  box.attrs.onchange({ isTrusted: true, currentTarget: { checked: true } }); await tick();
  out.optinCalls = CALLS.slice();
  const send = find(cv.node, n => n.tag === 'button' && words(n).trim() === 'Send my answers')[0];
  out.sendDisabled = send.attrs.disabled;
  CALLS.length = 0;
  send.attrs.onclick({ isTrusted: false }); await tick();
  out.syntheticSendCalls = CALLS.length;
  console.log(JSON.stringify(out));
})();
"""
VJ = json.dumps(VIEW)
if not (cv_src and js) or not shutil.which("node"):
    print("SKIPPED  v11 C12 the matches card run in node (no node on PATH, or the function was not found): NOT RUN, not a pass")
    cal_out = {}
else:
    with tempfile.TemporaryDirectory() as tmp:
        jf = Path(tmp) / "cal.js"
        jf.write_text(JS_CAL % (cv_src, VJ, VJ, VJ, VJ, VJ), encoding="utf-8")
        r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            cal_out = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:  # noqa: BLE001
            cal_out = {"error": (r.stdout + r.stderr)[-400:]}
    o = cal_out
    check("v11 C12 the card is hidden until it is loaded, loads once from the app (a GET with the project id) and then shows", o.get("hiddenAtStart") is True and o.get("loadCalls") == 1 and o.get("hiddenAfter") is False and "project=p-1" in o.get("loadUrl", ""), o)
    check("v11 C12 it shows the title, the intro, the hint, one row per clip with the phrase in quotes, the confirmed count words and the opt-in words", all(w in o.get("text", "") for w in ("Check your matches", "INTRO", "HINT", "Clip 1:", "\u201cpurple banana\u201d", "Clip 3:", "Confirmed: 1. A free render needs 10 confirmed clips.", "My answers may be used to improve Ryagram.", "NOTE", "Send my answers", "Answer every clip to send.")) and o.get("rows") == 3, o.get("text"))
    check("v11 C12 Confirm and Reject start closed on a clip that was not played; Play is closed for a clip that cannot be played", o.get("confirmDisabledBefore") is True and o.get("rejectDisabledBefore") is True and o.get("playDisabledUnplayable") is True, o)
    check("v11 C12 each row says Confirmed, Rejected or that it could not be played here", o.get("stateWords") == ["", "Confirmed", "Could not be played here"], o.get("stateWords"))
    check("v11 C12 a press the browser did not make (isTrusted false) on Play does nothing; a real press loads that clip from the app and plays it (v18: the player already holds the first clip not yet answered, and does not play it)", o.get("syntheticPlayCalls") == 0 and o.get("syntheticPlayed") == 0 and "item=aaaaaaaaaaaa" in o.get("srcAfterSynthetic", "") and "/api/calibrate-clip?project=p-1&item=aaaaaaaaaaaa&t=tok" in o.get("srcAfterReal", "") and o.get("played") == 1, o)
    check("v11 C12 when the clip has ended, that row's Confirm and Reject open (and no other row's)", o.get("confirmDisabledAfter") is False and o.get("otherRowStillClosed") is True, o)
    check("v11 C12 a synthetic press on Confirm sends nothing; a real one posts the project id, the row and the word, and nothing else", o.get("syntheticAnswerCalls") == 0 and o.get("answerCalls") == [["/api/calibrate-answer", {"project_id": "p-1", "item": "aaaaaaaaaaaa", "answer": "confirm"}]], o.get("answerCalls"))
    check("v11 C12 the row then says Confirmed", o.get("stateAfter") == "Confirmed", o.get("stateAfter"))
    check("v11 C12 the opt-in box is a checkbox, unticked, and a synthetic tick does nothing; a real one posts project id and true only", o.get("boxType") == "checkbox" and not o.get("boxChecked") and o.get("syntheticOptinCalls") == 0 and o.get("optinCalls") == [["/api/calibrate-optin", {"project_id": "p-1", "on": True}]], o)
    check("v11 C12 Send is closed while the view says it cannot be sent, and a press the browser did not make sends nothing", o.get("sendDisabled") is True and o.get("syntheticSendCalls") == 0, o)

# the card inside the request block: shown for a drafted/built plan, hidden otherwise
JS_BLOCK = MOCK + r"""
%s
%s
%s
const pend = []; global.setTimeout = (fn, ms) => { pend.push(fn); return 1; }; global.clearTimeout = () => {};
(async () => {
  const out = {};
  RESP['/api/calibrate'] = %s;
  RESP['/api/request-run'] = { run: %s, folders: [] };
  const box = runBlock({ project_id: 'p-1' });
  await tick();
  out.cardHidden = find(box, n => n.attrs && n.attrs.class === 'calibrate-card')[0].hidden;
  out.calibrateLoads = CALLS.filter(c => c[0].startsWith('/api/calibrate?')).length;
  out.kids = box.kids.length;
  console.log(JSON.stringify(out));
})();
"""
if rb_src and cv_src and pv_src and shutil.which("node"):
    res = {}
    with tempfile.TemporaryDirectory() as tmp:
        for k, runv in {"drafted": {"project_id": "p-1", "state": "drafted"}, "planning": {"project_id": "p-1", "state": "planning"}, "built": {"project_id": "p-1", "state": "built", "film": "x.mp4"}, "none": {"state": "none"}, "other": {"project_id": "zz", "state": "drafted"}}.items():
            jf = Path(tmp) / "blk.js"
            jf.write_text(JS_BLOCK % (pv_src, cv_src, rb_src, VJ, json.dumps(runv)), encoding="utf-8")
            r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", timeout=60)
            try:
                res[k] = json.loads(r.stdout.strip().splitlines()[-1])
            except Exception:  # noqa: BLE001
                res[k] = {"error": (r.stdout + r.stderr)[-400:]}
    check("v11 C12 once Plan has drafted, and still after Build, the request card shows the matches card (loaded once)", res["drafted"].get("cardHidden") is False and res["drafted"].get("calibrateLoads") == 1 and res["built"].get("cardHidden") is False and res["built"].get("calibrateLoads") == 1 and res["drafted"].get("kids") == 3, res)
    check("v11 C12 while planning, with no run, or for another request's run, there is no matches card and the app is not asked", all(res[k].get("cardHidden") is True and res[k].get("calibrateLoads") == 0 for k in ("planning", "none", "other")), {k: res[k] for k in ("planning", "none", "other")})
else:
    print("SKIPPED  v11 C12 the matches card inside the request block (no node, or functions not found): NOT RUN, not a pass")

# ================= O1: a ring from the press =================
JS_SPIN = MOCK + r"""
%s
%s
%s
const pend = []; global.setTimeout = (fn, ms) => { pend.push(fn); return 1; }; global.clearTimeout = () => {};
(async () => {
  const out = {};
  let release; const gate = new Promise(r => { release = r; });
  RESP['/api/request-run'] = { run: %s, folders: [] };
  RESP['/api/request-plan'] = async () => { await gate; return { started: true }; };
  RESP['/api/request-build'] = async () => { await gate; return { started: true }; };
  const box = runBlock({ project_id: 'p-1' });
  await tick();
  const pvn = box.kids[1];
  out.hiddenBefore = pvn.hidden;
  const label = %s;
  const btn = find(box, n => n.tag === 'button' && words(n).trim() === label)[0];
  btn.attrs.onclick({ isTrusted: true });
  out.hiddenAfterPress = pvn.hidden; out.head = find(pvn, n => n.tag === 'strong').map(words).join('');
  out.ring = find(pvn, n => n.attrs && n.attrs.class === 'spinner').length; out.btnDisabled = btn.disabled;
  release(); await tick();
  console.log(JSON.stringify(out));
})();
"""
if rb_src and cv_src and pv_src and shutil.which("node"):
    sp = {}
    with tempfile.TemporaryDirectory() as tmp:
        for k, (runv, label) in {"plan": ({"project_id": "p-1", "state": "none"}, "'Plan'"), "build": ({"project_id": "p-1", "state": "drafted"}, "'Build'")}.items():
            jf = Path(tmp) / "spin.js"
            jf.write_text(JS_SPIN % (pv_src, cv_src, rb_src, json.dumps(runv), label), encoding="utf-8")
            r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", timeout=60)
            try:
                sp[k] = json.loads(r.stdout.strip().splitlines()[-1])
            except Exception:  # noqa: BLE001
                sp[k] = {"error": (r.stdout + r.stderr)[-400:]}
    check("v11 O1 pressing Plan shows the ring and 'Looking through your videos on this computer...' at once, before the app has answered, and the button is closed", sp["plan"].get("hiddenBefore") is True and sp["plan"].get("hiddenAfterPress") is False and sp["plan"].get("ring") == 1 and "Looking through your videos" in sp["plan"].get("head", "") and sp["plan"].get("btnDisabled") is True, sp["plan"])
    check("v11 O1 pressing Build shows the ring and 'Building your film on this computer...' at once, and the button is closed", sp["build"].get("hiddenAfterPress") is False and sp["build"].get("ring") == 1 and "Building your film" in sp["build"].get("head", "") and sp["build"].get("btnDisabled") is True, sp["build"])
else:
    print("SKIPPED  v11 O1 the ring from the press (no node, or functions not found): NOT RUN, not a pass")

# ================= O2: the video's percent and the overall percent =================
LISTEN = {"phase": "listening", "file_index": 2, "file_count": 3, "file_name": SECRET_FILES[0], "file_percent": 40, "percent": 45, "seconds_left_estimate": 300}
BUILD = {"phase": "building", "file_index": 3, "file_count": 3, "file_name": SECRET_FILES[1], "file_percent": 100, "percent": 72, "seconds_left_estimate": 50}
MATCH = {"phase": "matching", "file_index": 3, "file_count": 3, "file_percent": 100, "percent": 95}
pl, pb, pm = RR.progress_view(RR.parse_progress_line(LISTEN), "plan"), RR.progress_view(RR.parse_progress_line(BUILD), "build"), RR.progress_view(RR.parse_progress_line(MATCH), "plan")
check("v11 O2 while listening the app hands the page this video's percent, the overall percent and the time left (the engine's file_percent, percent, seconds_left_estimate)", pl["file_pct"] == 40 and pl["overall"] == 45 and "This video: 40%" in pl["detail"] and "Overall: 45%" in pl["detail"] and "about 5 minutes left" in pl["detail"], pl)
check("v11 O2 while building there is the overall percent and the time left, and no video percent and no clip number (the engine's record has none)", pb["file_pct"] is None and pb["overall"] == 72 and "Overall: 72%" in pb["detail"] and "This video" not in pb["detail"] and "clip" not in (pb["headline"] + pb["detail"]).lower().replace("compilation", ""), pb)
check("v11 O2 while matching there is no video percent (the listening is over)", pm["file_pct"] is None and pm["overall"] == 95, pm)
check("v11 O2 a percent the engine sent out of range or as text is made right or dropped, never shown as made up", RR.progress_view(RR.parse_progress_line({"phase": "listening", "file_index": 1, "file_count": 2, "file_percent": 250, "percent": "x"}), "plan")["file_pct"] == 100 and RR.progress_view(RR.parse_progress_line({"phase": "listening", "file_index": 1, "file_count": 2, "file_percent": "x", "percent": 10}), "plan")["file_pct"] is None, None)
check("v11 O2 the file name is on this computer's page only: the numbers sent to the site are three integers", RR.site_progress(RR.parse_progress_line(LISTEN), "plan") == {"step_done": 2, "step_total": 3, "percent": 45} and SECRET_FILES[0] not in json.dumps(RR.site_progress(RR.parse_progress_line(LISTEN), "plan")), None)
JS_BARS = MOCK + r"""
%s
(async () => {
  const pv = progressView();
  const bars = find(pv.node, n => n.tag === 'progress');
  const [all, vid] = [bars.find(b => b.attrs.class === 'progress-all'), bars.find(b => b.attrs.class === 'progress-video')];
  const snap = () => ({ allHidden: all.hidden, allValue: all.value, vidHidden: vid.hidden, vidValue: vid.value, nodeHidden: pv.node.hidden });
  const out = { start: snap(), bars: bars.length, vidLabel: vid.attrs['aria-label'], allLabel: all.attrs['aria-label'] };
  pv.show({ headline: 'Listening to video 2 of 3', detail: 'This video: 40%% \u00b7 Overall: 45%%', overall: 45, file_pct: 40 }, 'fallback'); out.listening = snap();
  pv.show({ headline: 'Building', detail: 'Overall: 72%%', overall: 72, file_pct: null }, 'fallback'); out.building = snap();
  pv.show(null, 'fallback'); out.nothing = snap();
  pv.show({ headline: 'x', detail: '', overall: 0, file_pct: 0 }, 'f'); out.zero = snap();
  pv.hide(); out.hidden = snap();
  console.log(JSON.stringify(out));
})();
"""
if pv_src and shutil.which("node"):
    with tempfile.TemporaryDirectory() as tmp:
        jf = Path(tmp) / "bars.js"
        jf.write_text(JS_BARS % pv_src, encoding="utf-8")
        r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            bo = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:  # noqa: BLE001
            bo = {"error": (r.stdout + r.stderr)[-400:]}
    check("v11 O2 the progress card holds two bars, one for this video and one overall, each with its own label, the whole card closed and this video's bar closed before anything is known", bo.get("bars") == 2 and bo.get("vidLabel") == "This video" and bo.get("allLabel") == "Overall progress" and bo["start"]["nodeHidden"] is True and bo["start"]["vidHidden"] is True, bo)
    check("v11 O2 while listening both bars show their numbers (40 and 45)", bo.get("listening") == {"allHidden": False, "allValue": 45, "vidHidden": False, "vidValue": 40, "nodeHidden": False}, bo.get("listening"))
    check("v11 O2 while building only the overall bar shows (72)", bo.get("building") == {"allHidden": False, "allValue": 72, "vidHidden": True, "vidValue": 40, "nodeHidden": False}, bo.get("building"))
    check("v11 O2 before the engine has said anything the ring stays and neither bar shows (never a made-up 0); a real 0 does show", bo["nothing"]["allHidden"] is True and bo["nothing"]["vidHidden"] is True and bo["nothing"]["nodeHidden"] is False and bo["zero"]["allHidden"] is False and bo["zero"]["vidHidden"] is False, (bo.get("nothing"), bo.get("zero")))
    check("v11 O2 the card can be hidden again", bo["hidden"]["nodeHidden"] is True, bo.get("hidden"))
else:
    print("SKIPPED  v11 O2 the two bars run in node (no node, or progressView not found): NOT RUN, not a pass")
check("v11 O2 the two bars are put in order by the page's style: the ring and its words, the overall bar, this video's bar, then the words", all(x in css for x in (".progress-card>.row{order:0}", ".progress-card>.bar-label-all{order:1}", ".progress-card>.progress-all{order:2}", ".progress-card>.bar-label-video{order:3}", ".progress-card>.progress-video{order:4}", ".progress-card>.note{order:5}")), None)

# ================= O3: the hand-made section is closed =================
d0 = page.find('<details class="advanced" id="manual">')
tag_end = page.find(">", d0)
check("v11 O3 the hand-made section is one <details id=manual> with no open attribute", d0 >= 0 and "open" not in page[d0:tag_end + 1], page[d0:tag_end + 1])
opens = re.findall(r"\$\('manual'\)\.open\s*=\s*true", js)
check("v11 O3 the script opens it in exactly three places: the advanced address, the #manual address, and the 'choose another model' button", len(opens) == 3 and "get('advanced') === '1'" in js and "location.hash === '#manual'" in js and "'airq-model-pick'" in js, len(opens))
check("v11 O3 nothing else opens it: no details is opened by a loop, and no 'open' attribute is written to it", not re.search(r"querySelectorAll\('details[^)]*\)\.forEach|\.setAttribute\('open'|details\[open\]\s*=", js) and "$('manual').open = !" not in js, None)
check("v11 O3 the title says what it is for", "<summary>Make a film by hand (advanced)</summary>" in page, None)
# ================= O4: the hand-made Plan and Build show a ring and a bar =================
dj = grab(js, "function drawJob(j) {")
check("v11 O4 while the hand-made Plan or Build runs, its line has the ring (both the 'listening to file N of M' line and the plain one)", dj.count("class: 'spinner'") == 2 and "running && j.kind === 'plan' && j.progress && j.progress.of" in dj, dj.count("class: 'spinner'"))
check("v11 O4 and a bar of the files heard so far, from the files done and the files in all (no made-up number)", "100 * Math.min(g.done, g.of) / g.of" in dj and "'aria-label': 'Files heard so far'" in dj, None)

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)


# ================= L2 (v21): a thumbnail never starts the speed bump =================
with tempfile.TemporaryDirectory() as tmp:
    cal2, si2, clock2 = new_cal(tmp)
    check("v21 L2 the frame cutter is an argument list with one frame, never a shell", "-frames:v" in open(C.__file__, encoding="utf-8").read() and "shell=True" not in open(C.__file__, encoding="utf-8").read(), None)
    check("v21 L2 the thumbnail method exists", hasattr(cal2, "thumb"), None)

check("v21 P1 the progress view carries the number of videos (1 for one video), so the page shows one bar for one video and two for several; never made up when the engine gave none", RR.progress_view(RR.parse_progress_line({"phase": "listening", "file_index": 1, "file_count": 1, "file_percent": 10, "percent": 10}), "plan")["files"] == 1 and RR.progress_view(RR.parse_progress_line({"phase": "listening", "file_index": 1, "file_count": 3, "file_percent": 10, "percent": 4}), "plan")["files"] == 3 and RR.progress_view(RR.parse_progress_line({"phase": "planning", "percent": 1}), "plan")["files"] is None, None)
