"""Planted faults for tests/test_app_look.py (FACES 12-08: the desktop app's house tokens and the styled 403 / 404 page). One fault at a time, on a fresh scratch copy of tools/ and the test, BASELINE FIRST
on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died with no FAIL line is a CRASH and a fault whose target text is gone is
BADPATTERN (stale: re-aim it); neither is a catch. Each run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside D:\\Ryagram-scratch\\<session>\\) and removes THAT folder (and only that one,
made by this run) right after its result is recorded, so at most one copy exists at a time. The removal goes through the house safe-delete helper when RYAGRAM_SAFE_DELETE names it (a .ps1 path; the session is
the folder under D:\\Ryagram-scratch), otherwise shutil.rmtree on the run's own folder. py -I -B everywhere; the real dialog is never shown (the test guards tkinter and subprocess). The test reads a read-only
engine folder (MERGED_PAGE_ENGINE, no default: set it to a read-only copy of the engine, e.g. the CONNECT one).
Usage: py -I -B tools/app_look_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
STAMP = time.strftime("%H%M%S")
OUT = WORK / f"look-mut-results-{STAMP}.json"
DM, SH = "tools/desktop_maker.py", "tools/maker_app_shell.py"
TEST = "tests/test_app_look.py"
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


m("L01", DM, ("--bg:#14141a;--bg-2:#10121a;", "--bg:#0b0c11;--bg-2:#10121a;"), "/maker.css carries --bg:#14141a;")
m("L02", DM, ("h1{font:800 var(--t-h1)/1.1 var(--sans);", "h1{font:800 var(--t-h1)/1.1 var(--serif);"), "h1 is system sans 800")
m("L03", DM, ("            self._send(code, error_page_html(say).encode(\"utf-8\")", "            self._send(code, error_page_html(say + \" \" + self.path).encode(\"utf-8\")"), "the 403 page for a wrong token repeats no part of the address")
m("L04", DM, ("and not urlparse(self.path).path.startswith(\"/api/\")", ""), "an /api/ address stays JSON")
m("L05", SH, ("background:var(--header-bg);-webkit-backdrop-filter", "background:rgba(11,12,17,.92);-webkit-backdrop-filter"), "the old values")
m("L06", DM, ("--link:#8fb6ea;", "--link:#9cc0f2;"), "/maker.css carries --link:#8fb6ea;")
m("L07", DM, ("(self.headers.get(\"Accept\") or \"\").lower() and", "(self.headers.get(\"Accept\") or \"\").lower() or True and"), "a wrong token with Accept */* (a fetch): the JSON answer")


def fresh(name: str) -> Path:
    d = WORK / f"{name}-{STAMP}"
    (d / "tests").mkdir(parents=True)
    shutil.copytree(SRC / "tools", d / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / TEST, d / TEST)
    return d


def apply(path: Path, edits):
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") // 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        assert n == 1, f"the text to change was found {n} times in {path.name}: {old[:60]!r}"
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def run(d: Path):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost", RYAGRAM_NO_DIALOGS="1")
    r = subprocess.run([sys.executable, "-I", "-B", str(d / TEST)], cwd=str(d), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900)
    lines = r.stdout.splitlines()
    fails = [l.strip() for l in lines if l.strip().startswith("FAIL")]
    npass = sum(1 for l in lines if l.strip().startswith("ok"))
    skipped = "DID NOT RUN" in r.stdout
    return r.returncode, fails, (r.stdout + r.stderr)[-400:], npass, skipped


def drop(d: Path):
    if not (d.parent == WORK and d.name.endswith("-" + STAMP)):          # only a folder this run made, straight under the scratch work folder
        return
    helper = os.environ.get("RYAGRAM_SAFE_DELETE", "")
    if helper:
        session = d.resolve().relative_to(_scratch).parts[0]
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", helper, session, str(d)], capture_output=True, text=True)
    else:
        shutil.rmtree(d, ignore_errors=True)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:]
    results = {}
    d = fresh("base")
    t = time.time()
    rc, fails, tail, npass, skipped = run(d)
    drop(d)
    results["baseline"] = {"rc": rc, "ok_lines": npass, "fails": fails, "did_not_run": skipped, "secs": round(time.time() - t)}
    print("BASELINE", results["baseline"], flush=True)
    OUT.write_text(json.dumps(results, indent=1))
    if rc != 0 or skipped:
        print("baseline is not green: no fault is run (exit 2 = NOT RUN, never a pass)")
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
            drop(d)
            results[x["id"]] = {"status": "BADPATTERN", "detail": str(e)}
            print(x["id"], "BADPATTERN", e, flush=True)
            continue
        drop(d)
        caught = [f for f in fails if x["expect"] in f]
        status = "CAUGHT" if caught else ("CRASH" if rc != 0 and not fails else "MISSED")
        results[x["id"]] = {"status": status, "expect": x["expect"], "rc": rc, "n_fail": len(fails), "caught_by": caught[:2], "other_fails": [f[:90] for f in fails if f not in caught][:3], "tail": tail[-200:] if status != "CAUGHT" else ""}
        print(x["id"], status, "|", x["expect"][:60], "| fails:", len(fails), flush=True)
        OUT.write_text(json.dumps(results, indent=1))
    n = sum(1 for x in M if (not ids or x["id"] in ids))
    c = sum(1 for x in M if (not ids or x["id"] in ids) and results.get(x["id"], {}).get("status") == "CAUGHT")
    print(f"CAUGHT {c} of {n}", flush=True)
    if c != n:
        sys.exit(1)


main()
