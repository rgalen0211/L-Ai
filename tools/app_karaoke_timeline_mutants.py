"""Must-fail runner for tests/test_app_karaoke_timeline.py (the result timeline bar): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone, needs node:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/app_karaoke_timeline_mutants.py"""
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
M = "tools/maker-karaoke/"
FILES = [M + "sing.js", M + "sing.css"]
FAULTS = {
    "B01 every line is orange": (M + "sing.js", "(ln.best ? ' best' : '')", "' best'", "exactly one segment is the best line"),
    "B02 no line is orange": (M + "sing.js", "(ln.best ? ' best' : '')", "''", "exactly one segment is the best line"),
    "B03 an unheard line is not dim": (M + "sing.js", "(ln.heard ? '' : ' unheard')", "''", "a line that could not be heard is dim"),
    "B04 segments ignore the take's length": (M + "sing.js", "const left = pct(ln.from_s), width", "const left = pct(ln.from_s * 2), width", "segments sit in the take's own time"),
    "B05 pressing a segment plays the wrong line": (M + "sing.js", "onPlay(ln.from_s, ln.to_s)", "onPlay(0, null)", "pressing a segment plays exactly that line"),
    "B06 a script-made click plays": (M + "sing.js", "if (ev.isTrusted) onPlay", "if (true) onPlay", "pressing a segment plays exactly that line"),
    "B07 the playhead never moves": (M + "sing.js", "head.style.setProperty('left', pct(t).toFixed(2) + '%')", "head.style.setProperty('left', '0%')", "the playhead follows the audio"),
    "B08 a segment is not read out": (M + "sing.js", "seg.setAttribute('aria-label', words);", "", "every segment is read out"),
    "B09 a zero-length take divides by zero": (M + "sing.js", "Math.max(Number(play.total_s) || 0, 0.1)", "Number(play.total_s) || 0", "a take with no length cannot divide by zero"),
    "B10 the bar is never drawn": (M + "sing.js", "tlBar = timelineBar(r, r.play, (from, to) => playTake(from, to), t => document.createElement(t)); box.append(tlBar);", "tlBar = null;", "the page draws the bar under the best line"),
    "B11 the orange is gone from the stylesheet": (M + "sing.css", ".tl-seg.best { background: #ff8a3d; }", ".tl-seg.best { background: #8a8f98; }", "the bar has its orange best line"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    for rel in FILES:
        (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, WORK / rel)
    shutil.copy(ROOT / "tests" / "test_app_karaoke_timeline.py", WORK / "tests" / "test_app_karaoke_timeline.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_karaoke_timeline.py")], capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


fresh()
rc, out = run()
if rc != 0:
    print("BASELINE FAILS (nothing proved):\n" + out[-600:])
    sys.exit(2)
print("baseline passes")
caught = missed = 0
bad = []
for name, (rel, old, new, line) in FAULTS.items():
    fresh()
    p = WORK / rel
    s = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if s.count(old) != 1:
        print(f"BADPATTERN  {name} ({s.count(old)} matches)")
        bad.append(name)
        continue
    p.write_bytes(s.replace(old, new).encode("utf-8"))
    rc, out = run()
    if rc == 1 and ("  FAIL " + line) in out:
        print("CAUGHT     ", name)
        caught += 1
    else:
        print("MISSED     ", name, "(rc", rc, ")")
        missed += 1
shutil.rmtree(WORK, ignore_errors=True)
print(f"{caught} caught, {missed} missed, {len(bad)} badpattern")
sys.exit(1 if (missed or bad) else 0)
