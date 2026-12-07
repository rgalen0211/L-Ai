"""Must-fail runner for tests/test_app_karaoke_phone_level.py (the phone's level meter must move or say it cannot): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone, needs node:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/app_karaoke_phone_level_mutants.py"""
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
FILES = [M + n for n in ("phone.html", "phone.js", "phone.css", "sing.js")] + ["tests/phone_level_harness.js"]
FAULTS = {
    "V01 the audio is not resumed inside the tap (iOS leaves it suspended)": (M + "phone.js", "actx = { ctx, an: null }; if (ctx.resume) ctx.resume().catch(() => {});", "actx = { ctx, an: null };", "the level bar MOVES"),
    "V02 a meter that cannot run is shown anyway": (M + "phone.js", "if (ctx.state === 'running') {", "if (true) {", "a context that cannot run"),
    "V03 a meter that cannot run still sends a level": (M + "phone.js", "report('recording', meterOn ? { lvl: 0 } : {});", "report('recording', { lvl: 0 });", "a meter that cannot run never sends a level"),
    "V04 the beat sends a level for a dead meter": (M + "phone.js", "meterOn ? { lvl: Math.round(Number($('level').value) * 100) / 100 } : {}", "{ lvl: Math.round(Number($('level').value) * 100) / 100 }", "a meter that cannot run never sends a level"),
    "V05 silence is never said": (M + "phone.js", "flatFrames === 180", "flatFrames === 999999", "about 3 s of exact silence"),
    "V06 the refusal does not say Reload first": (M + "phone.js", "const R = 'Reload this page first", "const R = 'Open the settings first", "a refused first try on iPhone Chrome"),
    "V07 the Safari path loses Reload first": (M + "phone.js", "if (ios) return R + 'in Safari", "if (ios) return 'in Safari", "on iPhone Safari it says Reload first"),
    "V08 the Reload button never shows": (M + "phone.js", "$('reload-row').hidden = !denied;", "$('reload-row').hidden = true;", "a Reload button shows after a refusal"),
    "V09 the audio context leaks after a refusal": (M + "phone.js", "cleanup(); $('rec').disabled = false;\n      const denied", "$('rec').disabled = false;\n      const denied", "a refusal closes the audio context"),
    "V10 the code is lost on reload": (M + "phone.js", "try { sessionStorage.setItem('ryagram-k-code', c); } catch (e) { /* the code just has to be typed again after a reload */ }", "", "the code is kept for the reload"),
    "V11 the waveform is never drawn": (M + "phone.js", "    drawWave(d);\n", "", "the waveform is drawn"),
    "V13 the browser word is not sent": (M + "phone.js", "Object.assign({ s, br: browserWord() }, extra || {})", "Object.assign({ s }, extra || {})", "a refusal closes the audio context"),
    "V14 iPhone Chrome is called Safari": (M + "phone.js", "/CriOS/.test(ua) ? 'chrome-ios'", "false ? 'chrome-ios'", "a refusal closes the audio context"),
    "V12 the waveform canvas is gone": (M + "phone.html", '<canvas id="wave"', '<canvas id="wavx"', "the page has the waveform"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    for rel in FILES:
        (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, WORK / rel)
    shutil.copy(ROOT / "tests" / "test_app_karaoke_phone_level.py", WORK / "tests" / "test_app_karaoke_phone_level.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_karaoke_phone_level.py")], capture_output=True, text=True, timeout=180)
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
