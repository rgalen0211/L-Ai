"""Planted faults for the v20 checks (F8) of tests/test_app_beta_feedback.py (the email refusal sentence: the server's NEW words, word for word, one constant, the old one gone). One fault at a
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
OUT = WORK / "mut20-results.json"
FB, DM = "tools/ryagram_feedback.py", "tools/desktop_maker.py"
TEST = "tests/test_app_beta_feedback.py"
FX = os.environ.get("RYAGRAM_MUT_FIXTURE_GOOD", "")      # a plain file holding BUILDER's NEW sentence as a p_problem line (for the fault that needs the real-file check to run)
M = []


def m(mid, f, edits, expect, env=None):
    """edits: one (old, new) pair or a list of them, all applied to the one file."""
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect, env=env or {}))


NEW = "Leave out email addresses: we already know which account sent this."
OLD = "Leave out email addresses: we know who sent it."
SE = 'S_EMAIL = "' + NEW + '"'
m("E01", FB, (SE, 'S_EMAIL = "' + OLD + '"'), "F8.1")
m("E02", FB, ('we already know which account sent this."   #', 'we already know which account sent this!"   #'), "F8.1")
m("E03", FB, ("return S_EMAIL", "return S_PLACE"), "F8.3")
m("E04", FB, ("return S_EMAIL", 'return "' + OLD + '"'), "F8.3")
m("E05", FB, ('and "www." not in m.lower()', 'and "www." not in m.lower() and "account" not in m'), "F8.2")
m("E06", FB, ('W_BAD = "Bad request."', 'W_BAD = "Bad request."\nS_EMAIL2 = "' + NEW + '"'), "F8.5")
# v21: Game night added a second copy of the box (gameNightFeedbackView) with the same hintFor lines, so "return v.hint_email;" appears twice: these two faults are anchored on the start of the app box (feedbackView) to hit it only
HF = "  function feedbackView() {\n    const node = el('div', { class: 'feedback-card', role: 'group', 'aria-label': 'Tell us what broke or rate this' });\n    node.hidden = true;\n    let v = null, loaded = false, open = false, choice = '', note = '', msg = '', busy = false;\n    async function call(path, body) { try { const r = await api(path, body || {}); return r; } catch (e) { msg = e.message; return null; } }\n    function hintFor() {\n      if (note.length > v.note_max) return v.hint_long;\n      if (/[^\\s@]+@[^\\s@]+/.test(note)) "
m("E07", DM, (HF + "return v.hint_email;", HF + 'return "' + OLD + '";'), "F8.4")
m("E08", FB, ('"hint_email": S_EMAIL', '"hint_email": "' + OLD + '"'), "F8.3")
m("E09", DM, (HF + "return v.hint_email;", HF + 'return "' + NEW + '";'), "F8.5")
m("E11", TEST, ('    return Path(os.environ.get("RYAGRAM_BUILDER_REPO") or Path(__file__).resolve().parents[1])',
                r'    return Path(os.environ.get("RYAGRAM_BUILDER_REPO") or r"C:\Users\Ryan\Documents\GitHub\L-Ai")'), "F8.8")   # WORKER 12-04: the OLD fixed default
m("E12", TEST, ('    return Path(os.environ.get("RYAGRAM_BUILDER_REPO") or Path(__file__).resolve().parents[1])',
                '    return Path(__file__).resolve().parents[1]'), "F8.8")   # WORKER 12-04: the override is dropped
m("E10", FB, ('we already know which account sent this."   #', 'we already know which account sent this ."   #'), "F8.7", {"RYAGRAM_BUILDER_MIGRATION_FILE": "@FX"})


def apply(path: Path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        assert s.count(old) == 1, (path.name, s.count(old), old[:70])
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def run(d: Path, extra=None):
    env = dict(os.environ, **(extra or {}), TEMP=str(d / "tmp"), TMP=str(d / "tmp"), TMPDIR=str(d / "tmp"), NO_PROXY="127.0.0.1,localhost", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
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
            rc, fails, tail, npass, _sk = run(d, {k: (FX if v == "@FX" else v) for k, v in x["env"].items()})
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
