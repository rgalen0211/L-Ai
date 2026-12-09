"""Must-fail runner for tests/test_app_karaoke_phone_page.py (the Karaoke phone page's look): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/app_karaoke_phone_page_mutants.py"""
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
MARK = ".app-page-mutants-work"   # written on the first run; a folder that has other content and no mark is never emptied
WORK = WORK.resolve()
if WORK == ROOT or WORK in ROOT.parents or ROOT in WORK.parents:
    print("NOT RUN: RYAGRAM_MUT_WORK must be its own scratch folder, not the repo, a parent of it, or inside it. Nothing was proved.")
    sys.exit(2)
if WORK.exists() and any(WORK.iterdir()) and not (WORK / MARK).exists():
    print("NOT RUN: RYAGRAM_MUT_WORK exists, is not empty and has no mark from this runner; point it at a new or empty folder. Nothing was proved.")
    sys.exit(2)
H, C, M = "tools/maker-karaoke/phone.html", "tools/maker-karaoke/phone.css", "tools/desktop_maker.py"
FAULTS = {
    "P01 a house token drifts from /maker.css": (C, "--accent:#ff8a3d;", "--accent:#0d7a64;", "the page's colour, spacing and surface tokens equal"),
    "P02 the brand name stops pointing at the orange": (C, "--brand:var(--accent);", "--brand:#0d7a64;", "the page's own --brand names point"),
    "P03 the old dark switch comes back": (C, "*{box-sizing:border-box}", "@media (prefers-color-scheme: dark) { body { background: #111; } }\r\n*{box-sizing:border-box}", "the old white-and-black light-and-dark look is gone"),
    "P04 the stylesheet imports another file": (C, "*{box-sizing:border-box}", "@import url(\"/maker.css\");\r\n*{box-sizing:border-box}", "the stylesheet stays self-contained"),
    "P05 buttons are square again": (C, "border-radius: 999px; box-shadow: var(--shadow-1); cursor", "border-radius: 8px; box-shadow: var(--shadow-1); cursor", "buttons are pills"),
    "P06 Start loses the orange": (C, "button#rec, button#send { background-color: #ff8a3c", "button#rec, button#send { background-color: #0d7a64", "buttons are pills and Start/Send is the house orange"),
    "P07 a button shrinks under 44 px": (C, ".button, button { display: inline-block; max-width: 100%; min-height: 44px;", ".button, button { display: inline-block; max-width: 100%; min-height: 30px;", "the buttons and the code field are at least 44 px tall"),
    "P08 the code field loses its 44 px": (C, "input#code { max-width: 100%; min-height: 44px;", "input#code { max-width: 100%; min-height: 20px;", "the buttons and the code field are at least 44 px tall"),
    "P09 the meter is a fixed width": (C, "width: min(12rem, 100%)", "width: 12rem", "nothing forces a sideways scroll"),
    "P10 hidden controls show again": (C, "[hidden] { display: none !important; }", "", "nothing forces a sideways scroll"),
    "P11 the text size is in pixels": (C, "font: 600 1rem/1.2 var(--sans)", "font: 600 16px/1.2 var(--sans)", "text sizes are in rem"),
    "P12 a token is used but never defined": (C, "padding: var(--s4); color", "padding: var(--s-gone); color", "every token the stylesheet uses is defined in it"),
    "P13 a page id is gone": (H, 'id="send"', 'id="send-it"', "the page still has its ids"),
    "P14 a non-ASCII character in the stylesheet": (C, "no words are set here.", "no words are set here \u2014", "the page and its stylesheet stay ASCII"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    (WORK / MARK).write_text("mark", encoding="ascii")
    for rel in (H, C):
        (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, WORK / rel)
    (WORK / M).write_bytes((ROOT / M).read_bytes())
    shutil.copy(ROOT / "tests" / "test_app_karaoke_phone_page.py", WORK / "tests" / "test_app_karaoke_phone_page.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_karaoke_phone_page.py")], capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


fresh()
rc, out = run()
if rc != 0:
    print("BASELINE FAILS (nothing proved):\n" + out[-600:])
    shutil.rmtree(WORK, ignore_errors=True)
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
