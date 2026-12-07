"""Must-fail runner for tests/test_app_karaoke_tone_page.py (the tone switch on the Sing page): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/app_karaoke_tone_page_mutants.py"""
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
FILES = [M + "sing.html", M + "sing.js", M + "sing.css"]
FAULTS = {
    "G01 the roast box starts ticked": (M + "sing.html", 'id="tone-roast">', 'id="tone-roast" checked>', "Kind is the default"),
    "G02 Kind is no longer set by the page": (M + "sing.js", "$('tone-kind').checked = true;", "", "Kind is the default"),
    "G03 the choice is not kept": (M + "sing.js", "localStorage.setItem(TONE_KEY, tone());", "", "the choice is kept in this browser only"),
    "G04 Kind sends the tone word too": (M + "sing.js", "tone() === 'roast' ? { nudge_s: nudge, tone: 'roast' } : { nudge_s: nudge }", "{ nudge_s: nudge, tone: tone() }", "Kind sends exactly what it always sent"),
    "G05 the roast line replaces the plain words": (M + "sing.js", "box.append(p(l.words, 'line')); if (l.tone_words)", "if (!l.tone_words) box.append(p(l.words, 'line')); if (l.tone_words)", "each roast line is shown BESIDE"),
    "G06 the closing line is lost": (M + "sing.js", "if (r.tone_close) box.append(p(r.tone_close, 'tone-line'));", "", "the opening line comes first"),
    "G07 the opening line is lost": (M + "sing.js", "...(r.tone_open ? [p(r.tone_open, 'tone-line')] : []), ", "", "the opening line comes first"),
    "G08 roast text goes in as HTML": (M + "sing.js", "e.textContent = text", "e.innerHTML = text", "everything on the page is set as plain text"),
    "G09 the switch is gone": (M + "sing.html", 'id="tone-roast"', 'id="tone-rost"', "the page has the two-way switch"),
    "G10 the roast lines have no look": (M + "sing.css", ".tone-line {", ".tone-lin {", "the roast lines have their own look"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    for rel in FILES:
        (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, WORK / rel)
    shutil.copy(ROOT / "tests" / "test_app_karaoke_tone_page.py", WORK / "tests" / "test_app_karaoke_tone_page.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_karaoke_tone_page.py")], capture_output=True, text=True, timeout=120)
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
