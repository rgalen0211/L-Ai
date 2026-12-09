"""Must-fail runner for tests/test_app_voicematch_page.py (the Voice Match page's look): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/app_voicematch_page_mutants.py"""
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
H, C, J, M = "tools/maker-voicematch/voicematch.html", "tools/maker-voicematch/voicematch.css", "tools/maker-voicematch/voicematch.js", "tools/desktop_maker.py"
K = "tools/maker-karaoke/karaoke.html"
FAULTS = {
    "V01 the title loses its page name": (H, "<title>Voice Match &middot; Ryagram</title>", "<title>Ryagram</title>", "the title is 'Voice Match"),
    "V02 the house style is no longer loaded first": (C, '@import url("/maker.css");', "", "the maker's house style is loaded first"),
    "V03 the old white page comes back": (C, ".msg {", "body { background: #fff; }\r\n.msg {", "the old plain look"),
    "V04 the page restyles bare buttons again": (C, ".msg {", "button { padding: 0.45rem 0.9rem; }\r\n.msg {", "the page no longer restyles body, main or bare buttons"),
    "V05 Compare loses the primary button class": (H, 'id="vm-go" class="button primary"', 'id="vm-go" class="primary"', "the two Choose buttons and Back are secondary"),
    "V06 Back is a bare link again": (H, 'id="vm-back" class="button secondary"', 'id="vm-back"', "the two Choose buttons and Back are secondary"),
    "V07 a token the page uses is not in /maker.css": (C, "var(--radius-sm, 12px)", "var(--radius-vm-gone, 12px)", "every token the page uses is defined in /maker.css"),
    "V08 a script id is gone from the page": (H, 'id="vm-msg"', 'id="vm-message"', "every id the script reaches"),
    "V09 a non-ASCII character in the stylesheet": (C, "No words are set here.", "No words are set here \u2014", "the page and its stylesheet stay ASCII"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    (WORK / MARK).write_text("mark", encoding="ascii")
    for rel in (H, C, J, K):
        (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, WORK / rel)
    (WORK / M).write_bytes((ROOT / M).read_bytes())
    shutil.copy(ROOT / "tests" / "test_app_voicematch_page.py", WORK / "tests" / "test_app_voicematch_page.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_voicematch_page.py")], capture_output=True, text=True, timeout=120)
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
