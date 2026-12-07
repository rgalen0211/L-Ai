"""Must-fail runner for tests/test_app_karaoke_phone_live.py (the phone says what it is doing; the computer shows it and gates Start): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/app_karaoke_phone_live_mutants.py"""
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
FILES = [M + n for n in ("phone.html", "phone.js", "phone.css", "sing.html", "sing.js")]
FAULTS = {
    "L01 a silent phone still counts as recording": (M + "sing.js", "quiet = typeof live.age_s === 'number' && live.age_s > 5", "quiet = false", "recording but silent for over 5 s"),
    "L02 Start is allowed while the phone has only joined": (M + "sing.js", "r.text = s === 'allowed' ?", "r.canStart = true; r.text = s === 'allowed' ?", "phone joined, not recording"),
    "L03 a blocked microphone is not an alarm": (M + "sing.js", "r.alert = true; r.why = 'Start waits: the phone\\'s microphone is blocked.';", "r.why = 'Start waits: the phone\\'s microphone is blocked.';", "microphone blocked: said in words"),
    "L04 an early stop is just a stop": (M + "sing.js", "if (live.why === 'early')", "if (false)", "a recording that stopped early IS an alarm"),
    "L05 the level can pass the bar": (M + "sing.js", "Math.max(0, Math.min(1, live.lvl))", "live.lvl", "a level above 1"),
    "L06 Start no longer waits on the phone": (M + "sing.js", "|| (open && !pv.canStart);", ";", "the computer page shows the level and the reason"),
    "L07 the mid-song alert is gone": (M + "sing.js", "if (run && pv.alert) say(pv.text);", "", "a phone that goes quiet during the song is said at once"),
    "L08 the computer asks only every 2 s": (M + "sing.js", "), 1000);      // the phone's state", "), 2000);      // the phone's state", "the computer asks the room once a second"),
    "L09 the phone never says recording": (M + "phone.js", "report('allowed'); report('recording', meterOn ? { lvl: 0 } : {});", "report('allowed');", "the phone reports 'recording'"),
    "L10 the phone stops sending the code": (M + "phone.js", "'X-Ryagram-Code': c, 'Content-Type': 'application/json'", "'Content-Type': 'application/json'", "reports go to /k/status with the code"),
    "L11 a blocked phone does not say why": (M + "phone.js", "report('blocked', { why: denied ? 'denied' : 'nomic' });", "report('blocked');", "the phone says why it is blocked"),
    "L12 the iPhone Chrome path is missing": (M + "phone.js", "Settings, then Chrome, then turn Microphone on", "Settings", "the blocked words give the exact iPhone paths"),
    "L13 the Safari path is missing": (M + "phone.js", "Website Settings, then Microphone, then Allow", "Website Settings", "the blocked words give the exact iPhone paths"),
    "L14 the reason line is gone from the computer page": (M + "sing.html", 'id="start-why"', 'id="start-whx"', "the computer page shows the level and the reason"),
    "L16 a missing level is drawn as a flat bar": (M + "sing.js", "typeof live.lvl === 'number' && isFinite(live.lvl)", "true", "a phone whose level meter cannot run"),
    "L17 the browser is never named": (M + "sing.js", "nm = NAME[live.br];", "nm = '';", "a blocked phone that says its browser"),
    "L18 any browser word is shown as given": (M + "sing.js", "nm = NAME[live.br];", "nm = live.br;", "a blocked phone that says its browser"),
    "L15 the phone never reports sent": (M + "phone.js", "if (r.ok) report('sent');", "", "the phone reports 'sent'"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    for rel in FILES:
        (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, WORK / rel)
    shutil.copy(ROOT / "tests" / "test_app_karaoke_phone_live.py", WORK / "tests" / "test_app_karaoke_phone_live.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_karaoke_phone_live.py")], capture_output=True, text=True, timeout=120)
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
