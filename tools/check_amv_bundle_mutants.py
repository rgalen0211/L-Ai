"""Planted faults for tools/check_amv_bundle.py (WORKER 12-07). Each fault breaks ONE rule of the checker in a scratch copy of it; tests/test_app_amv_bundle_check.py,
pointed at that copy (CHECK_AMV_TOOL), must answer exit 1 with an indented FAIL line of its own and no traceback (a crash is not a catch). BASELINE FIRST on an
unbroken copy. The real tools/ is never edited; each fault gets its own folder under RYAGRAM_MUT_WORK, and nothing is deleted (a few small files per fault).
    RYAGRAM_MUT_WORK=<your own folder inside D:\\Ryagram-scratch\\<session>\\> py -I -B tools/check_amv_bundle_mutants.py"""
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TOOL = HERE / "check_amv_bundle.py"
TEST = ROOT / "tests" / "test_app_amv_bundle_check.py"
work = os.environ.get("RYAGRAM_MUT_WORK", "")
if not work:
    sys.exit("Set RYAGRAM_MUT_WORK to your own scratch folder inside D:\\Ryagram-scratch\\<session>\\. Nothing was run.")
WORK = Path(work).resolve()
scratch = Path(r"D:\Ryagram-scratch").resolve()
if scratch not in WORK.parents or len(WORK.relative_to(scratch).parts) < 2:
    sys.exit(f"RYAGRAM_MUT_WORK must be a folder inside D:\\Ryagram-scratch\\<session>\\, not {WORK}. Nothing was run.")
RUN = WORK / ("amvcheck-mut-" + time.strftime("%H%M%S"))

# (name, old, new): old must be in the tool exactly once (LF form)
FAULTS = [
    ("the request entry's file is not required", '"ryagram/local/amv_build.py", "ryagram/local/amv_request.py")', '"ryagram/local/amv_build.py")'),
    ("missing files are not checked", "    if missing:\n", "    if False:\n"),
    ("only amv_build is imported", 'AMV_ENTRIES = ("ryagram.local.amv_build", "ryagram.local.amv_request")', 'AMV_ENTRIES = ("ryagram.local.amv_build",)'),
    ("scipy is not named on its own when it loads", '        if "scipy" in names:\n', '        if False:\n'),
    ("asking for a missing scipy gets no sentence of its own", '        if "scipy" in tail[0]:\n', '        if False:\n'),
    ("an outside library is never counted", "        outside.add(name.split(\".\")[0])\n", "        pass\n"),
    ("the shipped libraries are not allowed", "outside = sorted(outside - shipped)", "outside = sorted(outside)"),
    ("the engine's own ryagram files count as outside", "    if f.startswith(own + os.sep):\n        continue\n", ""),
    ("a library loose in the folder is not outside", " or f.startswith(top + os.sep):\n", ":\n"),
    ("a failed import is not seen", "    if r.returncode != 0 or not r.stdout.strip():\n", "    if False:\n"),
    ("a Mac folder's Python is not found", "    return win if win.is_file() or not mac.is_file() else mac\n", "    return win\n"),
    ("a missing Python is not said", "    if not py.is_file():\n", "    if False:\n"),
    ("the Python's own standard library counts as outside", "    if f.startswith(pyhome + os.sep) and \"site-packages\" not in parts:\n", "    if False:\n"),
    ("everything under the Python's folder is skipped, site-packages too", " and \"site-packages\" not in parts:\n", ":\n"),
    ("a relative folder path is not resolved", "    root = Path(root).resolve()", "    root = Path(root)"),
    ("main answers 0 when something is wrong", "        return 1\n    print(\"The AMV maker can run", "        return 0\n    print(\"The AMV maker can run"),
]


def run(tool: Path) -> tuple:
    env = {**os.environ, "CHECK_AMV_TOOL": str(tool), "PYTHONDONTWRITEBYTECODE": "1", "RYAGRAM_NO_DIALOGS": "1"}
    env.pop("AMV_ENGINE_TREE", None)
    env.pop("AMV_BUNDLE_PYTHON", None)
    env.pop("AMV_BUNDLE_APP", None)
    r = subprocess.run([sys.executable, "-I", "-B", str(TEST)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
                       stdin=subprocess.DEVNULL, timeout=600)
    out = r.stdout + r.stderr
    fails = [ln for ln in out.splitlines() if ln.startswith("  FAIL ")]
    return r.returncode, fails, "Traceback" in out


def main() -> int:
    src = TOOL.read_bytes().decode("utf-8").replace("\r\n", "\n")
    RUN.mkdir(parents=True)
    base = RUN / "base"
    base.mkdir()
    (base / TOOL.name).write_text(src, encoding="utf-8")
    rc, fails, tb = run(base / TOOL.name)
    if rc != 0 or fails or tb:
        print(f"BASELINE FAILS (nothing proved): rc {rc}, {len(fails)} FAIL lines, traceback {tb}")
        return 2
    print("baseline: the test passes on an unbroken copy")
    missed = []
    for i, (name, old, new) in enumerate(FAULTS, 1):
        if src.count(old) != 1:
            print(f"NOT PLANTED m{i}: {name} (found {src.count(old)} times)")
            missed.append(name)
            continue
        d = RUN / f"m{i}"
        d.mkdir()
        (d / TOOL.name).write_text(src.replace(old, new), encoding="utf-8")
        rc, fails, tb = run(d / TOOL.name)
        caught = rc == 1 and bool(fails) and not tb
        print(f"{'CAUGHT' if caught else 'MISSED'} m{i}: {name}  (rc {rc}; {fails[0].strip()[:90] if fails else ('traceback' if tb else 'no FAIL line')})")
        if not caught:
            missed.append(name)
    print(f"\n{len(FAULTS) - len(missed)} of {len(FAULTS)} caught" + ("" if not missed else ": MISSED " + "; ".join(missed)))
    print("left in:", RUN)
    return 0 if not missed else 1


if __name__ == "__main__":
    sys.exit(main())
