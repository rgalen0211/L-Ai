"""Planted faults for the v14 checks of tests/test_app_compilation_report.py (the Open-the-folder command in an installed app, and the preview line in plain words). One fault at a time, on a fresh
copy of tools/ and the test file, baseline first. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED (or CRASH when the run died without a FAIL line).
py -I -B everywhere. RYAGRAM_MUT_WORK must be your own scratch folder inside D:\\Ryagram-scratch\\<session>\\; RYAGRAM_ENGINE_DIR is passed on as the test expects it. Usage: py app_v14_mutants.py [id ...]"""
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
OUT = WORK / "mut14-results.json"
PLAT, REQ, DM = "tools/ryagram_platform.py", "tools/ryagram_requests.py", "tools/desktop_maker.py"
TEST = "tests/test_app_compilation_report.py"
M = []


def m(mid, f, old, new, expect):
    M.append(dict(id=mid, file=f, old=old, new=new, expect=expect))


# ---- F1: the Open-the-folder command
m("G01", PLAT, 'return ["explorer", "/select,", path.replace("/", chr(92))]', 'return ["explorer", "/select," + path.replace("/", chr(92))]', "v14 1 a path with a space")
m("G02", PLAT, 'return ["explorer", "/select,", path.replace("/", chr(92))]', 'return ["explorer", "/select,", path]', "v14 1 a path written with forward slashes")
m("G03", DM, "    except OSError:\n        raise Problem(\"This computer would not open the folder window.", "    except KeyError:\n        raise Problem(\"This computer would not open the folder window.", "v14 3 when the window cannot be started")
m("G04", DM, 'raise Problem("Ryagram only shows the films it made, in its own films folder.")\n    return f\n', 'raise Problem("Ryagram only shows the films it made, in its own films folder.")\n    return Path(film)\n', "v14 3 a relative films folder")
m("G05", DM, '    s = str(shown)\n    open_in_folder(', '    s = str(shown)\n    s = str(Path.home() / "Documents" / "x.mp4")\n    open_in_folder(', "v14 2 the command is explorer")
m("G06", DM, 'raise Problem("That film is not on this computer any more.") from None', "return Path(out_dir)", "v14 3 the films folder is gone")
# ---- F2: the preview line in words
m("G07", REQ, 'places = ("the 1 place" if total == 1 else f"all {total} places") if n == total else f"{n} of the {total} places"', 'places = f"{n} of the {total} places"', "v14 4 the line Ryan saw")
m("G08", REQ, 'f"{secs} of the {secs_total}"', 'f"{secs_total} of the {secs}"', "v14 4 the engine's preview line in plain words")
m("G09", REQ, "    line = showing_line([line])\n    m = _SHOWING_PARTS.fullmatch(line) if line else None", "    m = _SHOWING_PARTS.search(line) if isinstance(line, str) else None", "v14 4 a line of any other shape")
m("G10", REQ, '"shown": showing_words(showing) if p else ""}', '"shown": (showing_line([showing]) or "") if p else ""}', "(v14)")
m("G11", REQ, 'time_ = f"all {secs_total}" if secs == secs_total else f"{secs} of the {secs_total}"', 'time_ = f"{secs} of the {secs_total}"', "v14 4 one place")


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
    r = subprocess.run(["py", "-I", "-B", str(d / TEST)], capture_output=True, text=True, encoding="utf-8", env=env, timeout=900, cwd=str(d))
    fails = [ln[6:].split("  <-")[0] for ln in r.stdout.splitlines() if ln.startswith("FAIL  ")]
    return r.returncode, fails, (r.stdout + r.stderr)[-600:], sum(1 for ln in r.stdout.splitlines() if ln.startswith("PASS"))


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
