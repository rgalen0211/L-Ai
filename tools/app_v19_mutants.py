"""Planted faults for the v19 checks of tests/test_app_hole_pass.py (the second listen to quiet stretches: the two local hole numbers never reach the site, the words, the switch, the bars). One fault at a
time, on a fresh copy of tools/ and the test file, baseline first. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED (or CRASH when the run died without a FAIL line,
which is NOT a catch). py -I -B everywhere. RYAGRAM_MUT_WORK must be your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Usage: py app_v19_mutants.py [id ...]"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
_work = os.environ.get("RYAGRAM_MUT_WORK", "")
if not _work:
    sys.exit("Set RYAGRAM_MUT_WORK to your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Nothing was run.")
WORK = Path(_work).resolve()
_scratch = Path(r"D:\Ryagram-scratch").resolve()
if _scratch not in WORK.parents or len(WORK.relative_to(_scratch).parts) < 2 or WORK.is_symlink():
    sys.exit(f"RYAGRAM_MUT_WORK must be a folder inside D:\\Ryagram-scratch\\<session>\\, not {WORK}. Nothing was run.")
OUT = WORK / "mut19-results.json"
RQ, DM = "tools/ryagram_requests.py", "tools/desktop_maker.py"
TEST = "tests/test_app_hole_pass.py"
M = []


def m(mid, f, edits, expect):
    """edits: one (old, new) pair or a list of them, all applied to the one file."""
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


# ---- the two local numbers never reach the site (closed list of three keys)
m("L01", RQ, ('    return clean_progress({"step_done": i, "step_total": n, "percent": view.get("percent")})', '    return {**clean_progress({"step_done": i, "step_total": n, "percent": view.get("percent")}), "hole_done": view.get("hole_done"), "hole_total": view.get("hole_total")}'), "H2 the site's progress numbers are the same with the two hole numbers present")
m("L02", RQ, ('    if pct is not None:\n        out["percent"] = pct\n    return out', '    if pct is not None:\n        out["percent"] = pct\n    for k in ("hole_done", "hole_total"):\n        if nums.get(k) is not None:\n            out[k] = nums[k]\n    return out'), "H2 clean_progress (what the reporter keeps) drops the hole numbers")
m("L03", RQ, [('    return clean_progress({"step_done": i, "step_total": n, "percent": view.get("percent")})', '    return {**clean_progress({"step_done": i, "step_total": n, "percent": view.get("percent")}), "hole_done": view.get("hole_done"), "hole_total": view.get("hole_total")}'),
              ('    if pct is not None:\n        out["percent"] = pct\n    return out', '    if pct is not None:\n        out["percent"] = pct\n    for k in ("hole_done", "hole_total"):\n        if nums.get(k) is not None:\n            out[k] = nums[k]\n    return out'),
              ('"error_code", "step_done", "step_total", "percent")', '"error_code", "step_done", "step_total", "percent", "hole_done", "hole_total")')], "H5 no report body, in any call, holds the text 'hole'")
m("L04", RQ, ('"error_code", "step_done", "step_total", "percent")', '"error_code", "step_done", "step_total", "percent", "hole_done", "hole_total")'), "H2 the report keys are the ten they were")
m("L05", RQ, ('            if k not in REPORT_KEYS:\n                return "app_refused"\n', '            if False:\n                return "app_refused"\n'), "H2 a report body that carries a hole key is refused")
# ---- reading the pair
m("L10", RQ, ('if out["phase"] == "listening" and all(type(x) is int for x in (hd, ht))', 'if all(type(x) is int for x in (hd, ht))'), "H1 a hole pair on a line that is not a listening line")
m("L11", RQ, ('all(type(x) is int for x in (hd, ht))', 'all(isinstance(x, (int, float)) for x in (hd, ht))'), "H1 a lone number, done not below total")
m("L12", RQ, ('0 <= hd < ht <= HOLE_CAP', '0 <= hd <= ht <= HOLE_CAP'), "H1 a lone number, done not below total")
m("L13", RQ, ('0 <= hd < ht <= HOLE_CAP', '0 <= hd < ht'), "H1 a lone number, done not below total")
m("L14", RQ, ('        out["hole_done"], out["hole_total"] = hd, ht\n', '        out["hole_done"], out["hole_total"] = hd, ht\n        out.pop("percent", None)\n'), "H4 with hole keys: the overall percent never goes down")
m("L15", RQ, ('        out["hole_done"], out["hole_total"] = hd, ht\n', '        out["hole_done"], out["hole_total"] = hd, ht\n        out["percent"] = hd\n'), "H4 with hole keys: the overall percent never goes down")
m("L16", RQ, ('        out["hole_done"], out["hole_total"] = hd, ht\n', '        out["hole_done"], out["hole_total"] = hd, ht\n        out.pop("file_percent", None)\n'), "H4 with hole keys: inside one video its own bar")
m("L17", RQ, ('        out["hole_done"], out["hole_total"] = hd, ht\n', '        out["hole_done"], out["hole_total"] = hd, ht\n        out["file_percent"] = 100 - hd\n'), "H4 with hole keys: inside one video its own bar")
m("L18", RQ, ('        out["hole_done"], out["hole_total"] = hd, ht\n', '        out["hole_done"], out["hole_total"] = hd, ht\n        out["file_index"] = 3\n'), "H3 the headline is the one it always was")
# ---- the words
m("W01", RQ, [('if kind != "build" and phase == "listening" and view.get("hole_total"):', 'if kind != "build" and phase == "listening":'), ("of {view['hole_total']}\")", "of {view.get('hole_total', 0)}\")")], "H3 without the hole numbers the progress words are exactly the old words")
m("W02", RQ, ('HOLE_INTRO = "Listening can take longer, because Ryagram', 'HOLE_INTRO = "Listening can take about 40 percent longer, because Ryagram'), "H3 the sentence for a first Plan")
m("W03", RQ, ('HOLE_NOW = "Listening again to the quiet stretches of this video"', 'HOLE_NOW = "Second pass over the holes of this video"'), "H3 the checkbox words are plain")
m("W04", RQ, ('        bits.append(f"{HOLE_NOW}: {view.get(\'hole_done\', 0)} of {view[\'hole_total\']}")', '        bits.append(f"{HOLE_NOW}: {view.get(\'hole_total\')} of {view[\'hole_total\']}")'), "H4 with hole keys: every scripted line reached the page")
# ---- the switch and the command line
m("S01", RQ, ('    if no_hole_pass is True:\n        cmd.append(HOLE_FLAG)', '    if False:\n        cmd.append(HOLE_FLAG)'), "H6 switched off, the command carries the plain option")
m("S02", RQ, ('    if no_hole_pass is True:\n        cmd.append(HOLE_FLAG)', '    if True:\n        cmd.append(HOLE_FLAG)'), "H6 by default the Plan command has no hole option")
m("S03", RQ, ('    if no_hole_pass is True:\n        cmd.append(HOLE_FLAG)', '    if no_hole_pass:\n        cmd.append(HOLE_FLAG)'), "H6 only a real True turns the option on")
m("S04", RQ, ('off = (not self.settings.hole_pass) and self._can_flag("draft-request", HOLE_FLAG)', 'off = not self.settings.hole_pass'), "H6 an older engine, switched OFF")
m("S05", RQ, ('off = (not self.settings.hole_pass) and self._can_flag("draft-request", HOLE_FLAG)', 'off = (not self.settings.hole_pass) and (HOLE_FLAG in self._help.get("draft-request", ""))'), "H6 an engine whose help only mentions it")
m("S06", RQ, ('    return cmd + ["--", str(edit_file)]', '    cmd.append(HOLE_FLAG)\n    return cmd + ["--", str(edit_file)]'), "H6 a Build never gets it")
m("S07", RQ, ('off = (not self.settings.hole_pass) and self._can_flag("draft-request", HOLE_FLAG)', 'off = False'), "H6 an engine that lists it, switched OFF")
m("S08", RQ, ('off = (not self.settings.hole_pass) and self._can_flag("draft-request", HOLE_FLAG)', 'off = self.settings.hole_pass and self._can_flag("draft-request", HOLE_FLAG)'), "H6 an engine that lists it, switched ON")
m("S09", RQ, ('HOLE_FLAG = "--no-hole-pass"                    #', 'HOLE_FLAG = "--no-hole-passes"                  #'), "H9 the real engine's own help for draft-request lists --no-hole-pass")
# ---- the settings file
m("F01", RQ, ('                    HELD.replace(tmp, self.path)', '                    pass'), "H7 switching it off writes one small file")
m("F02", RQ, ('        self._hole = True\n        try:\n            data = json.loads(self.path.read_text(encoding="utf-8")) if self.path and self.path.is_file() else {}\n            if isinstance(data, dict) and data.get("schema") == self.SCHEMA', '        self._hole = False\n        try:\n            data = json.loads(self.path.read_text(encoding="utf-8")) if self.path and self.path.is_file() else {}\n            if isinstance(data, dict) and data.get("schema") == self.SCHEMA'), "H7 with no settings file the second listen is on")
m("F03", RQ, ('        except Exception:  # noqa: BLE001\n            self._hole = True\n\n    @property', '        except Exception:  # noqa: BLE001\n            self._hole = False\n\n    @property'), "H7 a settings file that is damaged")
m("F04", RQ, ('data.get("hole_pass") is False', 'not data.get("hole_pass")'), "H7 a settings file that is with a zero")
m("F05", RQ, ('isinstance(data, dict) and data.get("schema") == self.SCHEMA and data.get("hole_pass") is False', 'isinstance(data, dict) and data.get("hole_pass") is False'), "H7 a settings file that is of another schema")
m("F06", RQ, ('            self._hole = bool(on)\n            if self.path:', '            self._hole = bool(on)\n            if False:'), "H7 switching it off writes one small file")
m("F07", DM, ('settings=_rq.RequestSettings(Path(STATE["work"]) / _rq.SETTINGS_NAME), local=STATE["local"])', 'settings=None, local=STATE["local"])'), "H7 the settings file's name is the one the app's start writes")
# ---- the door, the status, the card
m("D02", DM, ('if set(body) != {"on"} or not isinstance(body["on"], bool):', 'if "on" not in body or not isinstance(body["on"], bool):'), "H8 the door takes exactly one key")
m("D03", DM, ('"run": r.status(), "hole": r.hole_pass_view()}', '"run": r.status()}'), "H8 the card's status holds the second-listen choice")
m("D04", RQ, ('"note": HOLE_INTRO if on else ""}', '"note": HOLE_INTRO}'), "H8 the door switches it off, says so")
m("D05", RQ, ('        if not can:\n            return {"available": False}', '        if False:\n            return {"available": False}'), "H8 an engine without the option")
m("D06", DM, ('"request-cancel", "request-hole-pass", "request-open-folder",', '"request-cancel", "request-open-folder",'), "H8 the door is one of the page's own routes")
m("D07", DM, ("disabled: busy, onchange: async ev => { if (!ev.isTrusted) return; const bx", "disabled: busy, onchange: async ev => { const bx"), "H8 the checkbox is a person's press only")
m("D08", DM, ("el('input', { type: 'checkbox', checked: !!hole.on, disabled: busy,", "el('input', { type: 'checkbox', checked: !!hole.on, disabled: false,"), "H8 the checkbox is a person's press only")
m("D09", DM, ("api('/api/request-hole-pass', { on: bx.checked })", "api('/api/request-hole-pass', { on: !bx.checked })"), "H8 the press posts exactly one key")
m("D10", DM, ("const hole = r.hole && r.hole.available ? r.hole : null;", "const hole = r.hole ? r.hole : null;"), "H8 the page draws the checkbox only when")
m("D11", RQ, ('        on = self.settings.hole_pass\n        return {"available": True', '        on = True\n        return {"available": True'), "H8 the door switches it off, says so")
m("D12", RQ, ('        if on is not True and on is not False:\n            raise RunRefused("Bad request.")\n        self.settings.set_hole_pass(on)', '        self.settings.set_hole_pass(on)'), "H8 the runner itself takes only a real true or false")


def apply(path: Path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        assert s.count(old) == 1, (path.name, s.count(old), old[:70])
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def run(d: Path):
    env = dict(os.environ, TEMP=str(d / "tmp"), TMP=str(d / "tmp"), TMPDIR=str(d / "tmp"), NO_PROXY="127.0.0.1,localhost", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    (d / "tmp").mkdir(exist_ok=True)
    r = subprocess.run(["py", "-I", "-B", str(d / TEST)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300, cwd=str(d))
    fails = [ln[6:].split("  <-")[0] for ln in r.stdout.splitlines() if ln.startswith("FAIL  ")]
    return r.returncode, fails, (r.stdout + r.stderr)[-600:], sum(1 for ln in r.stdout.splitlines() if ln.startswith("PASS")), "SKIPPED" in r.stdout


def fresh(name: str) -> Path:
    d = WORK / name
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
    (d / "tests").mkdir(parents=True)
    shutil.copytree(SRC / "tools", d / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / TEST, d / TEST)
    return d


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:]
    results = json.loads(OUT.read_text()) if OUT.exists() else {}
    if "baseline" not in results or not ids:
        d = fresh("base")
        t = time.time()
        rc, fails, tail, npass, skipped = run(d)
        results["baseline"] = {"rc": rc, "pass": npass, "fails": fails, "skipped": skipped, "secs": round(time.time() - t)}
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
            apply(d / x["file"], x["edits"])
            rc, fails, tail, npass, _sk = run(d)
        except subprocess.TimeoutExpired:
            rc, fails, tail, npass = -1, [], "timeout", 0
        except AssertionError as e:
            results[x["id"]] = {"status": "BADPATTERN", "detail": str(e)}
            print(x["id"], "BADPATTERN", e, flush=True)
            shutil.rmtree(d, ignore_errors=True)
            continue
        caught = [f for f in fails if x["expect"] in f]
        status = "CAUGHT" if caught else ("CRASH" if rc != 0 and not fails else "MISSED")
        results[x["id"]] = {"status": status, "expect": x["expect"], "rc": rc, "n_fail": len(fails), "caught_by": caught[:2], "other_fails": [f[:90] for f in fails if f not in caught][:3], "tail": tail[-200:] if status != "CAUGHT" else ""}
        print(x["id"], status, "|", x["expect"][:60], "| fails:", len(fails), flush=True)
        shutil.rmtree(d, ignore_errors=True)
        OUT.write_text(json.dumps(results, indent=1))
    OUT.write_text(json.dumps(results, indent=1))
    n = sum(1 for x in M if (not ids or x["id"] in ids))
    c = sum(1 for x in M if (not ids or x["id"] in ids) and results.get(x["id"], {}).get("status") == "CAUGHT")
    print(f"CAUGHT {c} of {n}", flush=True)
    bad = [i for i, r in results.items() if r.get("status") == "BADPATTERN" and (not ids or i in ids)]
    if bad:                                     # a fault whose target line is gone proves nothing: it must fail the run, not pass
        print("BADPATTERN (stale fault, re-aim it):", ", ".join(bad), flush=True)
        sys.exit(1)


main()
