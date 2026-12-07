"""Planted faults for the v15 checks of tests/test_app_beta_feedback.py (the Beta feedback control's closed set of parts: compilations_app and games). One fault at a time, on a fresh copy of tools/ and the
test file, baseline first. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED (or CRASH when the run died without a FAIL line, which is NOT a catch).
py -I -B everywhere. RYAGRAM_MUT_WORK must be your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Usage: py app_v15_mutants.py [id ...]"""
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
OUT = WORK / "mut15-results.json"
FB, DM = "tools/ryagram_feedback.py", "tools/desktop_maker.py"
TEST = "tests/test_app_beta_feedback.py"
M = []


def m(mid, f, edits, expect):
    """edits: one (old, new) pair or a list of them, all applied to the one file."""
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


LOOKALIKE = chr(0x2019)      # a curly apostrophe, written without an escape
# ---- the closed set and the part's one place
m("H01", FB, ('PARTS = ("compilations_app", "games")', 'PARTS = ("compilations_app", "games", "geo_intelligence")'), "v15 F6.1")
m("H02", FB, ('        if part not in PARTS:\n            raise ValueError(', '        if False:\n            raise ValueError('), "v15 F6.5")
m("H03", FB, ('body = {"part": part, "subject_kind"', 'body = {"part": PART, "subject_kind"'), "v15 F6.2")
m("H04", FB, ('    if part not in PARTS:\n        bad.append("The part is not one this app reports for.")\n', ""), "v15 F6.6")
m("H05", FB, ('    if p["part"] != part:\n', '    if p["part"] not in PARTS:\n'), "v15 F6.7")
m("H06", FB, ("send_feedback(self.signin, choice, cleaned, self.part)", "send_feedback(self.signin, choice, cleaned, DEFAULT_PART)"), "v15 F6.2")
m("H07", FB, ('        w = PART_WORDS[self.part]\n', '        w = PART_WORDS[DEFAULT_PART]\n'), "v15 F6.11")
m("H08", FB, ('return {"available": True, "tag": W_TAG,', 'return {"available": True, "part": self.part, "tag": W_TAG,'), "v15 F6.10")
m("H09", FB, ("    def send(self, choice, note) -> dict:", "    def send(self, choice, note, part=None) -> dict:"), "v15 F6.8")
m("H10", FB, [("class Feedback:\n", "class Feedback:\n    _sh = {}\n"), ("(self._last_sent is not None and now - self._last_sent < MIN_GAP_S)", "(Feedback._sh.get(id(self.clock)) is not None and now - Feedback._sh[id(self.clock)] < MIN_GAP_S)"),
              ("            self._last_sent = now ", "            Feedback._sh[id(self.clock)] = now ")], "v15 F6.15")      # the gap shared by every form that shares a clock (a stand-in for a gap shared across parts)
m("H11", FB, ("clock=time.time, part=DEFAULT_PART):", 'clock=time.time, part="games"):'), "v15 F6.4")
m("H12", FB, ("                self._opened = None                  # one report per opening", "                pass                                 # one report per opening"), "v15 F6.13")
m("H13", FB, ("            if now - self._opened < MIN_OPEN_S or (self._last_sent", "            if (self._last_sent"), "v15 F6.12")
m("H14", FB, ("            self._last_sent = now                    # taken before the call: two presses at once cannot both go", "            pass                    # taken before the call: two presses at once cannot both go"), "v15 F6.14")
m("H15", FB, ("# v15: the closed set of BUILDER's parts", "# v15: the closed set of BUILDER" + LOOKALIKE + "s parts"), "v15 F6.17")
m("H16", FB, ('"games": {"open_label": W_OPEN_GAMES, "heading": W_HEADING_GAMES}}', '"games": {"open_label": W_OPEN_GAMES, "heading": W_HEADING}}'), "v15 F6.11")
m("H17", FB, ('W_OPEN_GAMES = "Rate tonight or tell us what broke"', 'W_OPEN_GAMES = "Rate tonight or tell us what broke!"'), "v15 F6.11")
m("H18", FB, ("    def close(self) -> dict:\n        with self._lock:\n            self._opened = None\n        return {\"open\": False}", "    def close(self, part=None) -> dict:\n        with self._lock:\n            self._opened = None\n        return {\"open\": False}"), "v15 F6.8")
# ---- the door in the app
m("H20", DM, ('Feedback(STATE["signin"], part="compilations_app")', 'Feedback(STATE["signin"], part="games")'), "v15 F7.1")
m("H21", DM, ('Feedback(STATE["signin"], part="compilations_app")', 'Feedback(STATE["signin"])'), "v15 F7.1")
m("H22", DM, ('    if set(body) != {"choice", "note"}:\n        raise Problem("Bad request.")\n    return _fb_call(_fb().send, body["choice"], body["note"])', '    if not {"choice", "note"} <= set(body):\n        raise Problem("Bad request.")\n    return _fb_call(_fb().send, body["choice"], body["note"])'), "v15 F7.2")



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
        results[x["id"]] = {"status": status, "expect": x["expect"], "rc": rc, "n_fail": len(fails), "caught_by": caught[:2], "other_fails": [f[:90] for f in fails if f not in caught][:3], "tail": tail if status != "CAUGHT" else ""}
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
