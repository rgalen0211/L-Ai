"""Planted faults for tests/test_app_folder_pick.py (FACES 12-07: the app's folder pickers; from inside the folder with the Folder box empty the open folder is taken). One fault at a time, on a fresh scratch
copy of tools/ and the test, BASELINE FIRST on an unplanted copy. A fault is CAUGHT when a FAIL line of the test contains the text named for it; otherwise MISSED. A run that died with no FAIL line is a CRASH and a
fault whose target text is gone is BADPATTERN (stale: re-aim it); neither is a catch. Nothing is deleted: every run makes its own folder under RYAGRAM_MUT_WORK (a folder of your own inside D:\\Ryagram-scratch\\<session>\\).
py -I -B everywhere; the real dialog is never shown (the test guards subprocess). Usage: py -I -B tools/app_folder_pick_mutants.py [id ...]   (exit 0 only when the baseline is green and every fault is CAUGHT)"""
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
OUT = WORK / f"folderpick-mut-results-{STAMP}.json"
FPM, DM, MS, ME, MAB = "tools/ryagram_folder_pick.py", "tools/desktop_maker.py", "tools/maker_song.py", "tools/maker_edit.py", "tools/make_app_bundle.py"
TEST = "tests/test_app_folder_pick.py"
M = []


def m(mid, f, edits, expect):
    M.append(dict(id=mid, file=f, edits=edits if isinstance(edits, list) else [edits], expect=expect))


m("F01", FPM, ('for key in ("result", "current"):', 'for key in ("result",):'), "from inside the folder (box empty)")                  # the open-folder fallback removed
m("F02", FPM, ("return str(p) if p.is_dir() else None", "return str(p)"), "a FILE is not a folder")                                       # a non-directory is accepted
m("F03", FPM, ("            if got:\n                return got\n        raise NothingChosen(NOTHING_WORDS)\n", "            if got:\n                return got\n        return None\n"), "both paths empty")   # the message dropped
m("F04", FPM, ("        raw = tk(title)\n", "        raw = None\n"), "the Tk fallback is used")                                         # the Tk fallback removed
m("F05", FPM, ("    if got:\n        return got\n    raise NothingChosen(NOTHING_WORDS)\n\n\n# ----", "    if got:\n        return got\n    return None\n\n\n# ----"), "the Tk fallback also answers empty")
m("F06", MS, ('    return FP.pick_folder("Choose a folder of videos")', '    return __import__("tkinter.filedialog").filedialog.askdirectory(title="Choose a folder of videos") or None'), "no other tools/ program makes a folder dialog")
m("F07", MAB, ('("ryagram_folder_pick.py",)', "()"), "make_app_bundle.RUNTIME_TOOLS lists")                                                # the module missing from RUNTIME_TOOLS
m("F08", FPM, ('    if isinstance(out, dict) and out.get("status") == "cancel":\n        return None\n', '    if isinstance(out, dict) and out.get("status") == "cancel":\n        raise NothingChosen(NOTHING_WORDS)\n'), "a plain cancel is nothing and stays silent")
m("F09", FPM, ("        if not os.path.isabs(s) or not Path(s).is_absolute():\n            return None\n", "        pass\n"), "RELATIVE path")
m("F10", FPM, ("    s = raw.strip()\n", "    s = raw\n"), "spaces around the answer")
m("F11", FPM, ("V_GETFOLDER, V_SETTITLE, V_GETRESULT, V_CLOSE = 3, 9, 10, 12, 13, 17, 20, 23", "V_GETFOLDER, V_SETTITLE, V_GETRESULT, V_CLOSE = 3, 9, 10, 12, 14, 17, 20, 23"), "GetFolder")   # a wrong vtable slot
m("F12", FPM, ("= 3, 9, 10, 12, 13, 17, 20, 23", "= 3, 10, 9, 12, 13, 17, 20, 23"), "GetOptions works")
m("F13", DM, ('        return {"folder": None, "message": str(e)}', '        return {"folder": None}'), "/api/pick-folder: nothing usable")
m("F14", DM, (" else if (r.message) { folderNotes[s.id] = r.message; drawSlots(); }", ""), "the maker page shows the message")
m("F15", DM, ('    except FP.NothingChosen as e:\n        raise Problem(str(e)) from None\n    if not got:\n        return {"chosen": False}', '    except FP.NothingChosen:\n        return {"chosen": False}\n    if not got:\n        return {"chosen": False}'), "AI card folder choice: nothing usable")
m("F16", MS, ("    except FP.NothingChosen as e:\n        raise Problem(str(e)) from None\n", "    except FP.NothingChosen:\n        return {}\n"), "song page: nothing usable")
m("F17", DM, ("            except FP.NothingChosen as e:\n                raise Problem(str(e)) from None\n", "            except FP.NothingChosen:\n                got = None\n"), "data folder: nothing usable")
m("F18", ME, ("    except FP.NothingChosen as e:\n        raise Problem(str(e)) from None\n", "    except FP.NothingChosen:\n        return {}\n"), "pictures: nothing usable")
m("F19", DM, ('    return FP.pick_folder("Choose a folder of videos")', '    return FP.pick_folder("")'), "titled")
m("F20", FPM, ("title=sys.argv[1]", "title='Choose a folder of videos'"), "Tk fallback program takes the title")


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
    fails = [ln[7:] for ln in r.stdout.splitlines() if ln.startswith("  FAIL ")]
    return r.returncode, fails, (r.stdout + r.stderr)[-600:], sum(1 for ln in r.stdout.splitlines() if ln.startswith("  ok ")), "SKIPPED" in r.stdout


def fresh(name: str) -> Path:
    d = WORK / f"{name}-{STAMP}"
    (d / "tests").mkdir(parents=True)
    shutil.copytree(SRC / "tools", d / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(SRC / TEST, d / TEST)
    return d


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ids = sys.argv[1:]
    results = {}
    d = fresh("base")
    t = time.time()
    rc, fails, tail, npass, skipped = run(d)
    results["baseline"] = {"rc": rc, "ok_lines": npass, "fails": fails, "skipped": skipped, "secs": round(time.time() - t)}
    print("BASELINE", results["baseline"], flush=True)
    OUT.write_text(json.dumps(results, indent=1))
    if rc != 0:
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
            results[x["id"]] = {"status": "BADPATTERN", "detail": str(e)}
            print(x["id"], "BADPATTERN", e, flush=True)
            continue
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
