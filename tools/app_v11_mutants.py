"""Planted faults for tests/test_app_calibrate.py (v11). One fault at a time, on a fresh copy of tools/ and the test file, baseline first. A fault is CAUGHT when a FAIL line of the test contains
the text named for it; otherwise MISSED (or CRASH when the run died without a FAIL line). py -I -B everywhere. Usage: py mut11.py [id ...]"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Paths (BUILDER 11-28, FACES 18:05): the code under test is THIS repo's tools/ and tests/test_app_calibrate.py, copied fresh for every fault, so the tree itself is never changed.
# The copies go in RYAGRAM_MUT_WORK, which must be YOUR OWN scratch folder inside D:\Ryagram-scratch\<session>\ (each fault's copy is deleted after its run, so the folder is checked first).
SRC = Path(__file__).resolve().parents[1]
_work = os.environ.get("RYAGRAM_MUT_WORK", "")
if not _work:
    sys.exit("Set RYAGRAM_MUT_WORK to your own scratch folder, e.g. D:\\Ryagram-" + "scratch\\CC1\\temp\\v11-mut. Nothing was run.")
WORK = Path(_work).resolve()
_scratch = Path(r"D:\Ryagram-scratch").resolve()
if _scratch not in WORK.parents or len(WORK.relative_to(_scratch).parts) < 2 or WORK.is_symlink():
    sys.exit(f"RYAGRAM_MUT_WORK must be a folder inside D:\\Ryagram-scratch\\<session>\\, not {WORK}. Nothing was run.")
OUT = WORK / "mut-results.json"
CAL, REQ, DM = "tools/ryagram_calibrate.py", "tools/ryagram_requests.py", "tools/desktop_maker.py"
M = []


def m(mid, f, old, new, expect):
    M.append(dict(id=mid, file=f, old=old, new=new, expect=expect))


# ---- the matches list and its answers (ryagram_calibrate.py)
m("C01", CAL, "if t0 is None or self.clock() - t0 < need:", "if False:", "C4 an answer for a clip that was never fetched")
m("C02", CAL, "if t0 is None or self.clock() - t0 < need:", "if t0 is None:", "C4 an answer right after the fetch")
m("C03", CAL, 'need = MIN_LISTEN_S if it["kind"] == "gold" else max(MIN_CLIP_S, min(win[1] - win[0], MAX_CLIP_S) - LISTEN_SLACK_S)', "need = MIN_LISTEN_S", "C4 ... and still refused at 1.5 s")
# C03b (a floor of 1.5 s instead of 0.3 s for a clip shorter than 1.5 s) cannot differ since v18: every own clip is padded to at least 2.3 s, so it is no longer planted (equivalent mutant)
m("C04", CAL, "        if answer not in ANSWERS:\n            raise Refused(\"Bad request.\")\n        k = self.key(project_id, sha)\n        with self._lock:\n            lst = self._data[\"lists\"].get(k)\n            if not lst:\n                raise Refused(\"Press Plan on this request first, so the matches are listed.\")\n            it = self._item(lst, iid)\n            if lst[\"sent\"]:",
  "        if False:\n            raise Refused(\"Bad request.\")\n        k = self.key(project_id, sha)\n        with self._lock:\n            lst = self._data[\"lists\"].get(k)\n            if not lst:\n                raise Refused(\"Press Plan on this request first, so the matches are listed.\")\n            it = self._item(lst, iid)\n            if lst[\"sent\"]:", "C4 only 'confirm' and 'reject'")
m("C05", CAL, '"opt_in": False, "sent": False, "pad": CLIP_PAD_S}', '"opt_in": True, "sent": False, "pad": CLIP_PAD_S}', "C3 the opt-in starts unticked")
m("C06", CAL, '            if not lst["opt_in"]:\n                raise Refused(W_NEED_TICK)\n            body = self.payload', "            body = self.payload", "C6 with every row answered but the box not ticked")
m("C07", CAL, "            if not self._complete(lst):\n                raise Refused(W_NEED_ALL)\n            if not lst[\"opt_in\"]", "            if not lst[\"opt_in\"]", "C6 Send before every row is answered")
m("C08", CAL, '            with self._lock:\n                lst["sent"] = True\n                self._save()', '            with self._lock:\n                lst["sent"] = False\n                self._save()', "C6 after it was taken the list is locked")
m("C09", CAL, 'own = [i for i in self._own(lst) if i["id"] not in bad]\n        reps', 'own = [i for i in lst["items"] if i["kind"] != "gold" and i["id"] not in bad]\n        reps', "C6 the counts are the person's own")
m("C10", CAL, 'if not isinstance(p, dict) or set(p) != set(REPORT_KEYS):', 'if not isinstance(p, dict):', "C7 refused before anything is sent: an extra key (a phrase)")
m("C11", CAL, '    if p["opt_in"] is not True:\n        bad.append("Nothing is sent without the opt-in.")\n', "", "C7 refused before anything is sent: no opt-in (false)")
m("C12", CAL, 'GOLD_ID = re.compile(r"^pd-[0-9]{3}$")', 'GOLD_ID = re.compile(r".*")', "C7 refused before anything is sent: a pack id that is a file name")
m("C13", CAL, '"repeat_agree": sum(1 for i in reps if ans[i["id"]] == ans[i["of"]])', '"repeat_agree": len(reps)', "C6 a repeat answered the other way")
m("C14", CAL, '"items": [{"n": n, "id": i["ref"], "phrase": i.get("phrase") or lst["phrase"], "answer": ans.get(i["id"]), "unplayable": i["id"] in bad}', '"items": [{"n": n, "id": i["ref"], "kind": i["kind"], "phrase": i.get("phrase") or lst["phrase"], "answer": ans.get(i["id"]), "unplayable": i["id"] in bad}', "C3 the page's view shows rows")
m("C15", CAL, '"items": [{"n": n, "id": i["ref"], "phrase"', '"items": [{"n": n, "id": i["id"], "phrase"', "C3 the row ids are opaque")
m("C16", CAL, "        if f.is_relative_to(r) and f.is_file() and f.suffix.lower() in VIDEO_EXTS:", "        if f.is_file() and f.suffix.lower() in VIDEO_EXTS:", "C1 a folder link that leads outside")
m("C17", CAL, '                        if it["id"] not in lst["unplayable"]:\n                            lst["unplayable"].append(it["id"])\n                            self._save()\n', "", "C5 a clip that cannot be cut")
m("C18", CAL, '                return got\n', "", "C4 a second Plan of the same request")
m("C19", CAL, "for g in rng.sample(pack, min(MAX_GOLD, len(pack))):", "for g in rng.sample(pack, len(pack)):", "C8 a pack with rows that have a bad id")
m("C20", CAL, "                if f.is_file() and f.is_relative_to(self.gold_dir.resolve()):\n                    out.append", "                if f.is_file():\n                    out.append", "C8 the pack's usable rows are exactly the good ones")
m("C21", CAL, "                if len(own) >= MAX_OWN:\n                    break", "                if False:\n                    break", "C2 the list holds at most")
m("C22", CAL, "items.index(own[i]) + 3", "items.index(own[i]) - 1", "C2 over 24 different draws")
m("C23", CAL, 'if iid in seen or resolve_source(c.get("file_name"), have) is None:', "if iid in seen:", "C2 a clip whose file is missing")
m("C24", CAL, "        os.replace(tmp, self.path)", "        pass", "C3 the list is kept in one file")
m("C25", CAL, '        if res == "ok":\n            with self._lock:', '        if True:\n            with self._lock:', "C7 when the site says offline")
m("C26", CAL, 'if status == 200 and isinstance(obj, dict) and obj.get("ok") is True:', 'if status == 200 and isinstance(obj, dict):', "C7 the site's answer 200 {} is the closed word")
m("C27", CAL, "(status <= 0 or status >= 500)", "(status <= 0)", "C7 the site's answer 500 {} is the closed word")
m("C28", CAL, "dur = max(MIN_CLIP_S, min(end - start, MAX_CLIP_S))", "dur = max(MIN_CLIP_S, end - start)", "C10 a span longer than")
m("C29", CAL, 'pre = 0.0 if src.suffix.lower() == ".rmvb" else min(3.0, max(0.0, start))', "pre = min(3.0, max(0.0, start))", "C10 an .rmvb is read from the start")
m("C30", CAL, "import shutil\n", "import shutil\nimport socket\n", "C9 the module opens no network")
m("C31", CAL, '            ans, bad = lst["answers"], set(lst["unplayable"])\n            own = self._own(lst)', '            ans, bad = lst["answers"], set(lst["unplayable"])\n            for _i in lst["items"]:\n                lst["answers"][_i["id"]] = "confirm"\n            own = self._own(lst)', "C9 the only place an answer is written")
m("C32", CAL, '            self._heard.setdefault((k, it["id"]), self.clock())', '            self._heard[(k, it["id"])] = self.clock() - 1000', "C4 an answer right after the fetch")
m("C33", CAL, '"confirmed": conf, "rejected": rej,', '"confirmed": conf + 1, "rejected": rej,', "C6 the counts are the person's own")
# ---- the app's doors (desktop_maker.py)
m("D01", DM, 'if set(body) != {"project_id", "item", "answer"} or not isinstance(body.get("item"), str):', 'if not isinstance(body.get("item"), str):', "C11 the answer door refuses an extra key (a path)")
m("D02", DM, "        elif path == \"/api/calibrate-clip\":\n            if self._auth(query_ok=True):", "        elif path == \"/api/calibrate-clip\":\n            if True:", "C11 a wrong token, another Host, an unknown row")
m("D03", DM, 'if set(body) != {"project_id"}:\n        raise Problem("Bad request.")\n    pid = _run_project(body)\n    src = _calib_src(pid)\n    res = ', 'if False:\n        raise Problem("Bad request.")\n    pid = _run_project(body)\n    src = _calib_src(pid)\n    res = ', "C11 Send (a bad body refused first)")
m("D04", DM, 'if set(body) != {"project_id", "on"}:', "if False:", "C11 ... and refuses a yes that is not a true, and an extra key")
m("D05", DM, '"calibrate-optin", "calibrate-pad", "calibrate-send", "feedback", "feedback-open"', '"calibrate-optin", "calibrate-pad", "feedback", "feedback-open"', "C11 the new doors are in the activity log's closed list")
m("D06", DM, '"calibrate_answer": (), "calibrate_sent": ()', '"calibrate_answer": ("count",), "calibrate_sent": ()', "C11 the new doors are in the activity log's closed list")
# m("D07", DM, "    src = _runner().calibration_source(pid)\n    if not src:\n        return {\"available\": False}\n    c = _calib()", "    src = _runner().calibration_source(pid) or {\"sha\": \"\", \"have\": {}, \"phrase\": \"\", \"clips\": []}\n    c = _calib()", "C11 not signed in")
m("D08", DM, '    _calib_call(_calib().answer, pid, src["sha"], body["item"], body["answer"])\n    act("calibrate_answer")\n    return calibrate_view(pid)', '    act("calibrate_answer")\n    return calibrate_view(pid)', "C11 after the clip had time to play, the press is stored")
# ---- the page script (desktop_maker.py)
m("J01", DM, "onclick: ev => { if (!ev.isTrusted) return; playClip(it); } }, thumb(it)", "onclick: ev => { playClip(it); } }, thumb(it)", "C12 a press the browser did not make")
m("J02", DM, "onclick: ev => { if (!ev.isTrusted) return; answer(it, a); } }, label)", "onclick: ev => { answer(it, a); } }, label)", "C12 a synthetic press on Confirm sends nothing")
m("J03", DM, "onchange: ev => { if (!ev.isTrusted) return; optin(ev.currentTarget.checked); } })", "onchange: ev => { optin(ev.currentTarget.checked); } })", "C12 the opt-in box is a checkbox")
m("J04", DM, "onclick: ev => { if (!ev.isTrusted) return; send(); } }, v.send_label)", "onclick: ev => { send(); } }, v.send_label)", "C12 Send is closed while the view says")
m("J05", DM, "'data-answer': a, disabled: !ok,", "'data-answer': a, disabled: false,", "C12 Confirm and Reject start closed")
m("J06", DM, "function unlock(id) { if (id && !heard.has(id)) { heard.add(id); openButtons(id); } }", "function unlock(id) { }", "C12 when the clip has ended")
m("J07", DM, "type: 'checkbox', checked: !!v.opt_in,", "type: 'checkbox', checked: true,", "C12 the opt-in box is a checkbox")
m("J08", DM, "{ item: it.id, answer: a });", "{ item: it.id, answer: a, text: it.phrase });", "C12 a synthetic press on Confirm sends nothing")
m("J09", DM, "cal.ensureLoaded(); else cal.hide();", "cal.ensureLoaded(); else cal.ensureLoaded();", "C12 while planning, with no run")
m("J10", DM, "async function load(force) { if (loaded && !force) return; loaded = true; let r = null; try { r = await api(url('/api/calibrate'))", "async function load(force) { if (false) return; loaded = true; let r = null; try { r = await api(url('/api/calibrate'))", "C12 the card is hidden until it is loaded, loads once")
m("J11", DM, "pv.show(null, 'Looking through your videos on this computer...');\n        try { await api('/api/request-plan'", "try { await api('/api/request-plan'", "O1 pressing Plan shows the ring")
m("J12", DM, "build.disabled = true; pv.show(null, 'Building your film on this computer...'); try", "build.disabled = true; try", "O1 pressing Build shows the ring")
m("J13", DM, "plan.disabled = true;", "", "O1 pressing Plan shows the ring")
m("J14", DM, "vbar.hidden = !vknown || one; lVid.hidden = !vknown || one; if (vknown) vbar.value = p.file_pct;", "vbar.hidden = true; lVid.hidden = true;", "O2 while listening both bars show")
m("J15", DM, "bar.hidden = !known; lAll.hidden = !known; if (known) bar.value = p.overall;\n        vbar", "bar.hidden = false; lAll.hidden = false; bar.value = known ? p.overall : 0;\n        vbar", "O2 before the engine has said anything")
m("J16", DM, '<details class="advanced" id="manual">', '<details class="advanced" id="manual" open>', "O3 the hand-made section is one")
m("J17", DM, "if (location.hash === '#manual') $('manual').open = true;", "$('manual').open = true;", "O3 the script opens it in exactly three places")
m("J18", DM, "    else if (running) parts.push(el('p', {}, el('span', { class: 'spinner', 'aria-hidden': 'true' }), ` ${what}", "    else if (running) parts.push(el('p', {}, ` ${what}", "O4 while the hand-made Plan or Build runs")
m("J19", DM, "100 * Math.min(g.done, g.of) / g.of", "100 * g.done / 2", "O4 and a bar of the files heard so far")
# m("J20", DM, "disabled: busy, onclick: async () => { plan.disabled = true;", "disabled: busy, onclick: async () => { ", "O1 pressing Plan shows the ring")
m("J21", DM, ".progress-card>.progress-video{order:4}", ".progress-card>.progress-video{order:9}", "O2 the two bars are put in order")
# ---- the runner and progress view (ryagram_requests.py)
m("R01", REQ, '"file_pct": view.get("file_percent") if kind != "build" and phase == "listening" else None}', '"file_pct": None}', "O2 while listening the app hands the page")
m("R02", REQ, '"file_pct": view.get("file_percent") if kind != "build" and phase == "listening" else None}', '"file_pct": view.get("file_percent")}', "O2 while building there is the overall percent")
m("R03", REQ, 'if not j or j["project_id"] != project_id or j["state"] not in ("drafted", "building", "built") or not j.get("draft"):', 'if not j or j["project_id"] != project_id or not j.get("draft"):', "C11 while Plan is still running there is no draft to list")
m("R04", REQ, 'if not j or j["project_id"] != project_id or j["state"] not in ("drafted", "building", "built") or not j.get("draft"):', 'if not j or j["state"] not in ("drafted", "building", "built") or not j.get("draft"):', "C11 another request's id has no draft")
m("R05", REQ, 'return {"sha": j["sha"], "phrase": j.get("phrase") or "", "clips": clips, "have": self.folders.get(project_id), "baked": _pad.baked(edit)}', 'return {"sha": j["sha"], "phrase": j.get("phrase") or "", "clips": clips, "have": {}, "baked": _pad.baked(edit)}', "C11 after Plan the runner hands over")
m("R06", REQ, 'if seconds < 60', 'if seconds < 60', "O2")   # placeholder replaced below (kept out of the run)
M[:] = [x for x in M if x["id"] not in ("C34", "R06")]


def apply(path: Path, old: str, new: str):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    assert s.count(old) == 1, (path.name, s.count(old), old[:70])
    s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def run(d: Path):
    env = dict(os.environ, TEMP=str(d / "tmp"), TMP=str(d / "tmp"), TMPDIR=str(d / "tmp"), NO_PROXY="127.0.0.1,localhost", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    (d / "tmp").mkdir(exist_ok=True)
    r = subprocess.run(["py", "-I", "-B", str(d / "tests" / "test_app_calibrate.py")], capture_output=True, text=True, encoding="utf-8", env=env, timeout=600, cwd=str(d))
    fails = [ln[6:].split("  <-")[0] for ln in r.stdout.splitlines() if ln.startswith("FAIL  ")]
    return r.returncode, fails, (r.stdout + r.stderr)[-600:], sum(1 for ln in r.stdout.splitlines() if ln.startswith("PASS"))


def fresh(name: str) -> Path:
    d = WORK / name
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    (d / "tests").mkdir(parents=True)
    shutil.copytree(SRC / "tools", d / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / "tests" / "test_app_calibrate.py", d / "tests" / "test_app_calibrate.py")
    return d


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:]
    results = json.loads(OUT.read_text()) if OUT.exists() else {}
    if "baseline" not in results or not ids:
        d = fresh("base")
        t = time.time()
        rc, fails, tail, npass = run(d)
        results["baseline"] = {"rc": rc, "pass": npass, "fails": fails, "secs": round(time.time() - t)}
        print("BASELINE", results["baseline"], flush=True)
        shutil.rmtree(d, ignore_errors=True)
        OUT.write_text(json.dumps(results, indent=1))
        if rc != 0:
            print("baseline is not green: no fault is run (exit 2 = NOT RUN, never a pass)")      # CONNECT 12-05 (WORKER 07:44): this used to return, so rc 0 read as a pass
            sys.exit(2)
    for x in M:
        if ids and x["id"] not in ids:
            continue
        d = fresh(x["id"])
        try:
            apply(d / x["file"], x["old"], x["new"])
            rc, fails, tail, npass = run(d)
        except subprocess.TimeoutExpired:
            rc, fails, tail, npass = -1, [], "timeout", 0
        except AssertionError as e:
            results[x["id"]] = {"status": "BADPATTERN", "detail": str(e)}
            print(x["id"], "BADPATTERN", e, flush=True)
            shutil.rmtree(d, ignore_errors=True)
            continue
        caught = [f for f in fails if x["expect"] in f]
        status = "CAUGHT" if caught else ("CRASH" if rc != 0 and not fails else "MISSED")
        results[x["id"]] = {"status": status, "expect": x["expect"], "rc": rc, "n_fail": len(fails), "caught_by": caught[:2], "other_fails": [f[:90] for f in fails if f not in caught][:3], "tail": tail if status != "CAUGHT" else ""}
        print(x["id"], status, "|", x["expect"][:60], "| fails:", len(fails), flush=True)
        shutil.rmtree(d, ignore_errors=True)
        OUT.write_text(json.dumps(results, indent=1))
    OUT.write_text(json.dumps(results, indent=1))
    bad = [i for i, r in results.items() if r.get("status") == "BADPATTERN" and (not ids or i in ids)]
    if bad:                                     # a fault whose target line is gone proves nothing: it must fail the run, not pass
        print("BADPATTERN (stale fault, re-aim it):", ", ".join(bad), flush=True)
        sys.exit(1)


main()
