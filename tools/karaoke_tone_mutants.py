"""Must-fail runner for tests/test_karaoke_tone.py (the game-night tone): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/karaoke_tone_mutants.py"""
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
TOOL = "tools/karaoke_tone.py"
FAULTS = {
    "T01 a roast line about the singer's looks": (TOOL, '"Close enough for the cheap seats.",', '"Close enough, and the face helps.",', "NO line holds a banned word"),
    "T02 a roast line that says you are": (TOOL, '"Decent! One more go and it shines.",', '"You are decent! One more go and it shines.",', "NO line holds a banned word"),
    "T03 a roast line about the voice": (TOOL, '"Bold choice, that line. The notes were somewhere else.",', '"Bold choice, that voice. The notes were somewhere else.",', "NO line holds a banned word"),
    "T04 a non-ASCII line": (TOOL, '"Bullseye! Right on the tune and right on the beat!",', '"Bullseye! Right on the tune \u2014 right on the beat!",', "every line is plain ASCII"),
    "T05 a band loses its lines": (TOOL, '"That line slipped by unheard. Sing it louder next time!",\n        "Nothing to score on that line. Encore, please!",', "", "each band has at least 4"),
    "T06 the great band is not loud": (TOOL, '"THAT is how it is done! Loud applause for that line!",', '"That is how it is done. Applause for that line.",', "the great band is loud praise"),
    "T07 a late line counts as great": (TOOL, "if pitch == \"a little off\" or (lag is not None and abs(lag) > ON_TIME_S):", "if pitch == \"a little off\":", "a little late, or a little off"),
    "T08 a lost tune is not rough": (TOOL, 'if pitch == "lost" or (lag is not None and abs(lag) > WELL_LATE_S):', 'if lag is not None and abs(lag) > WELL_LATE_S:', "well early or late, or lost the tune"),
    "T09 an unheard line gets a verdict": (TOOL, 'if not meta.get("heard"):\n        return "unheard"', 'if not meta.get("heard"):\n        return "rough"', "a line that could not be heard"),
    "T10 Kind is changed": (TOOL, 'if clean_tone(tone) != "roast":\n        return out', 'if clean_tone(tone) != "roast":\n        out["tone"] = "kind"\n        return out', "Kind (and any unknown tone) leaves"),
    "T11 the facts are replaced": (TOOL, 'row["tone_words"] = pick(LINES[line_band(meta)], i, seed)', 'row["words"] = pick(LINES[line_band(meta)], i, seed)', "the facts are never replaced"),
    "T12 the rotation ignores the seed": (TOOL, "return table[(n + seed) % len(table)]", "return table[n % len(table)]", "a different seed rotates"),
    "T13 the checker stops checking": (TOOL, '"you are", "you\'re", "your voice", "your body", "your face",', '', "the banned-words checker itself"),
    "T15 nothing heard is judged as a rough take": (TOOL, 'if not heard:\n        return "unheard"', 'if not heard:\n        return "rough"', "the whole take: mostly great"),
    "T16 an opening line claims round one": (TOOL, '"Game night: a great take!"', '"Game night, round one: a great take!"', "no opening line claims a round number"),
    "T17 the unheard opening judges the singing": (TOOL, '"No verdict: the microphone heard nothing to judge."', '"No verdict: a brave take, the microphone heard nothing."', "when nothing was heard the words are about the microphone"),
    "T14 the whole-take band is wrong": (TOOL, 'return "great" if great >= 0.6 else ("rough" if rough >= 0.4 else "fine")', 'return "great" if great >= 0.6 else "fine"', "the whole take"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    (WORK / "tools").mkdir(parents=True)
    shutil.copy(ROOT / TOOL, WORK / TOOL)
    shutil.copy(ROOT / "tests" / "test_karaoke_tone.py", WORK / "tests" / "test_karaoke_tone.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_karaoke_tone.py")], capture_output=True, text=True, timeout=120)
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
