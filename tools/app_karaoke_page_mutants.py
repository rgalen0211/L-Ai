"""Must-fail runner for tests/test_app_karaoke_page.py (the Karaoke first page's layout): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/app_karaoke_page_mutants.py"""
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
H, C = "tools/maker-karaoke/karaoke.html", "tools/maker-karaoke/karaoke.css"
SING = '<section class="kar-hero" aria-label="Sing"><a id="kar-sing" class="button primary" href="#">Sing along with your phone as the microphone, with tips</a></section>'
FAULTS = {
    "P01 the Sing card is gone from the top": (H, SING, "", "the Sing card comes right after the intro"),
    "P02 the Sing link loses its hero card": (H, 'class="kar-hero"', 'class="kar-heroless"', "the Sing link sits inside its own hero card"),
    "P03 Back is a bare link again": (H, 'id="kar-back" class="button secondary"', 'id="kar-back"', "Back is a styled button"),
    "P04 the hero rule is gone from the stylesheet": (C, ".kar-hero { margin", ".kar-heroless { margin", "the stylesheet styles the hero card"),
    "P05 the house style is no longer loaded first": (C, '@import url("/maker.css");', "", "the maker's house style is still loaded first"),
    "P06 the notes move above the result": (H, '<section id="kar-result"', '<p id="kar-rights" class="note"></p><section id="kar-result"', "the rights and Beta notes are small print"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    for rel in (H, C):
        (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, WORK / rel)
    shutil.copy(ROOT / "tests" / "test_app_karaoke_page.py", WORK / "tests" / "test_app_karaoke_page.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_karaoke_page.py")], capture_output=True, text=True, timeout=120)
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
    s = p.read_bytes().decode("utf-8")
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
