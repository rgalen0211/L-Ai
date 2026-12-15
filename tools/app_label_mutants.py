"""Fault runner for tests/test_label_calibrate.py (FACES 12-15): plants ONE fault per fresh copy of tools/ryagram_label_calibrate.py and the test; the test must then print a FAIL line that begins with the named
text (a crash, a timeout, a fault that did not apply, or a FAIL on some other line is NOT a catch). The unbroken copy must pass first. Offline, no browser. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a new or empty scratch folder on D:> py -I -B tools/app_label_mutants.py        exit 0 only when every fault is caught"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("RYAGRAM_MUT_WORK", ""))
if not WORK.parts:
    print("NOT RUN: set RYAGRAM_MUT_WORK to a scratch folder on D:. Nothing was proved.")
    sys.exit(2)
MARK = ".app-label-mutants-work"
WORK = WORK.resolve()
if WORK == ROOT or WORK in ROOT.parents or ROOT in WORK.parents:
    print("NOT RUN: RYAGRAM_MUT_WORK must be its own scratch folder, not the repo, a parent of it, or inside it. Nothing was proved.")
    sys.exit(2)
if WORK.exists() and any(WORK.iterdir()) and not (WORK / MARK).exists():
    print("NOT RUN: RYAGRAM_MUT_WORK exists, is not empty and has no mark from this runner; point it at a new or empty folder. Nothing was proved.")
    sys.exit(2)
M = "tools/ryagram_label_calibrate.py"
# name: (old text, new text, the FAIL line must begin with this)
FAULTS = {
    "M01 the switch is on unless it says 0": ('.get(SWITCH_ENV) == "1"', '.get(SWITCH_ENV) != "0"', "L1 off by default"),
    "M02 scoring ignores the switch": ("    _need_on(env)\n    now = time.time() if now is None else now\n    items = rnd", "    now = time.time() if now is None else now\n    items = rnd", "L1 scoring a round is refused"),
    "M03 a bank with one answer is fine": ('"heard" in ans and "wrong" in ans and', '"heard" in ans and', "L2 a bank with only Correct answers"),
    "M04 a bank can be tiny": ("len(bank) >= ROUND_CHECKS * 2", "len(bank) >= 1", "L2 a bank that is too small"),
    "M05 the page's view carries the answer": ('("token", "n", "clip", "prompt")', '("token", "n", "clip", "prompt", "_answer")', "L3 the page's view holds only"),
    "M06 the order is not mixed": ("    rng.shuffle(items)\n    out = []", "    out = []", "L3 the check clips are not sitting together"),
    "M07 no check needs to be right": ("if right < math.ceil(CHECK_PASS * len(checks)):", "if False:", "L4 a round whose checks are wrong"),
    "M08 check clips are staged as labels": ('        if i["_check"]:\n            continue\n        staged.append', "        staged.append", "L4 check clips earn nothing"),
    "M09 a speed bump of nothing": ("if float(played.get(i[\"token\"], 0) or 0) < need:", "if False:", "L5 a clip ticked before"),
    "M10 a missing tick is accepted": ("if set(ticks) != {i[\"token\"] for i in items} or", "if", "L5 a missing tick"),
    "M11 failed rounds never pause": ("if sum(1 for r in recent if not r[\"ok\"]) >= STRIKES_TO_PAUSE:", "if False:", "L6 three failed rounds"),
    "M12 the pause never ends": ("if now < led.get(\"paused_until\", 0):", "if led.get(\"paused_until\", 0):", "L6 the pause ends"),
    "M13 check clips are shown again": ("fresh = [b for b in bank if b[\"id\"] not in seen]", "fresh = list(bank)", "L7 the second round's check clips"),
    "M14 a cap per account": ('led["labels"] = int(led.get("labels", 0)) + len(keys)', 'led["labels"] = min(100, int(led.get("labels", 0)) + len(keys))', "L8 forty passing rounds"),
    "M15 one person is enough": ("AGREE_NEEDED = 2 ", "AGREE_NEEDED = 1 ", "L9 one checked person alone"),
    "M16 a dispute goes into the set": ("if len(answers) > 1:", "if False:", "L9 two checked people who disagree"),
    "M17 the page clip stays in the set row": ('if k2 not in ("clip", "len_s")', 'if k2 not in ("len_s",)', "L9 a set row keeps"),
    "M18 a speaker-only answer sets the phrase label": ('row["speaker_label"] = lab', 'row["label"] = lab', "L10 a speaker-only clip"),
    "M19 the page has Mark all": ('<div id="bar"><button id="save"', '<div id="bar"><button>Mark all correct</button> <button id="save"', "L11 the page has a Correct and a Wrong"),
    "M20 the ticks open before play": ("value=heard disabled>", "value=heard>", "L11 the ticks stay off"),
}


def run(tag, old, new):
    d = WORK / tag
    if d.exists():
        shutil.rmtree(d)
    (d / "tools").mkdir(parents=True)
    (d / "tests").mkdir()
    shutil.copy(ROOT / "tests/test_label_calibrate.py", d / "tests")
    src = (ROOT / M).read_text(encoding="utf-8")
    if old is not None:
        if src.count(old) != 1:
            return "NOT APPLIED"
        src = src.replace(old, new)
    (d / M).write_text(src, encoding="utf-8", newline="\n")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", TEMP=str(WORK), TMP=str(WORK))
    try:
        r = subprocess.run([sys.executable, "-I", "-B", str(d / "tests/test_label_calibrate.py")], capture_output=True, text=True, encoding="utf-8", timeout=300, env=env)
    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    shutil.rmtree(d, ignore_errors=True)
    return r.stdout


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / MARK).write_text("x", encoding="ascii")
    base = run("base", None, None)
    if "ALL PASS" not in base:
        print("BASELINE FAILED: the unbroken copy does not pass; nothing proved.\n" + base[-600:])
        return 1
    print("baseline: ALL PASS")
    bad = []
    for name, (old, new, begins) in FAULTS.items():
        out = run("f", old, new)
        fails = [ln[6:] for ln in out.splitlines() if ln.startswith("FAIL  ")]
        caught = any(f.startswith(begins) for f in fails)
        print(("CAUGHT  " if caught else "MISSED  ") + name + ("" if caught else f"   (wanted a FAIL starting '{begins}'; got {fails[:2] or out[:80]!r})"))
        if not caught:
            bad.append(name)
    print(f"{len(FAULTS) - len(bad)} of {len(FAULTS)} faults caught" + ("" if not bad else "; MISSED: " + ", ".join(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
