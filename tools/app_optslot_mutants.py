"""Must-fail runner for tests/test_app_optslot.py (the desktop maker honours an optional recipe slot): each planted fault breaks ONE thing in a scratch COPY of the tools and the test, and the test must then FAIL on its own line.
Baseline (unbroken copy) must PASS first; a pattern that is absent or occurs twice is BADPATTERN and the run exits 1; a crash is not a catch. Run one runner at a time, alone:
  RYAGRAM_ENGINE=<checkout with the optional-slot recipe format> RYAGRAM_MUT_WORK=D:/Ryagram-scratch/FACES/mut-optslot py -I -B tools/app_optslot_mutants.py"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("RYAGRAM_MUT_WORK", ""))
ENGINE = os.environ.get("RYAGRAM_ENGINE", "")
if not ENGINE or not WORK.parts:
    print("NOT RUN: set RYAGRAM_ENGINE and RYAGRAM_MUT_WORK (a scratch folder on D:). Nothing was proved.")
    sys.exit(2)
DM = "tools/desktop_maker.py"
FAULTS = {
    "O01 the recipe list drops the optional flag": (DM, '"optional": bool(s.get("optional", False)), ', '', "the recipe list says which slots are optional"),
    "O02 an optional slot is treated as required": (DM, '(not s.get("optional") or (none_filled and s is rec["slots"][0]))', 'True', "an optional slot left empty is not 'has no file yet'"),
    "O03 a required slot may stay empty too": (DM, 'if not items and (not s.get("optional") or (none_filled and s is rec["slots"][0])):', 'if not items and False:', "a REQUIRED slot left empty still says it has no file yet"),
    "O04 all-optional with no file names nothing": (DM, ' or (none_filled and s is rec["slots"][0])', '', "when EVERY slot is optional and none has a file"),
    "O05 the page stops naming an optional slot": (DM, "s.optional ? s.label + ' (optional)' : s.label", "s.label", "the page names an optional slot"),
    "O06 the page stops saying an empty optional slot is skipped": (DM, "Nothing chosen: this one is skipped.", "No file chosen yet.", "the page says an empty optional slot is skipped"),
}


def fresh():
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "tests").mkdir(parents=True)
    shutil.copytree(ROOT / "tools", WORK / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / "tests" / "test_app_optslot.py", WORK / "tests" / "test_app_optslot.py")


def run():
    env = dict(os.environ, RYAGRAM_ENGINE=ENGINE, TEMP=str(WORK.parent / "temp"), TMP=str(WORK.parent / "temp"))
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_optslot.py")], capture_output=True, text=True, env=env, timeout=300)
    return r.returncode, r.stdout + r.stderr


(WORK.parent / "temp").mkdir(parents=True, exist_ok=True)
fresh()
rc, out = run()
if rc != 0:
    print("BASELINE FAILS (nothing proved):\n" + out[-800:])
    sys.exit(2)
print("baseline passes")
caught = missed = 0
bad = []
for name, (f, old, new, line) in FAULTS.items():
    fresh()
    p = WORK / f
    s = p.read_bytes().decode("utf-8")
    n = s.count(old)
    if n != 1:
        print(f"BADPATTERN  {name} ({n} matches)")
        bad.append(name)
        continue
    p.write_bytes(s.replace(old, new).encode("utf-8"))
    rc, out = run()
    own = ("  FAIL " + line) in out
    if rc == 1 and own:
        print("CAUGHT     ", name)
        caught += 1
    else:
        print("MISSED     ", name, "(rc", rc, "own line failed:", own, ")")
        missed += 1
shutil.rmtree(WORK, ignore_errors=True)
print(f"{caught} caught, {missed} missed, {len(bad)} badpattern")
sys.exit(1 if (missed or bad) else 0)
