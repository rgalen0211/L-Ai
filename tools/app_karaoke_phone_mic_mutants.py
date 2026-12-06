"""Must-fail runner for tests/test_app_karaoke_phone_mic.py (the phone page is a microphone only): each planted fault breaks ONE thing in a scratch COPY and the test must FAIL on its own line.
Baseline first; a pattern that is absent or occurs twice is BADPATTERN (exit 1); a crash is not a catch. One runner at a time, alone:
  RYAGRAM_MUT_WORK=<a scratch folder on D:> py -I -B tools/app_karaoke_phone_mic_mutants.py"""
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
    "M01 the camera file chooser comes back": (M + "phone.html", '<button type="button" id="rec">', '<input type="file" accept="audio/*" capture="user"><button type="button" id="rec">', "the phone page has no file chooser"),
    "M02 the page asks for video too": (M + "phone.js", "getUserMedia({ audio: {", "getUserMedia({ video: true, audio: {", "the page asks the phone for audio only"),
    "M03 the video-track check is gone": (M + "phone.js", "if (stream.getVideoTracks().length) {", "if (false) {", "if a video track still arrives"),
    "M04 the recorder is not started": (M + "phone.js", "rec.start();", "", "Start recording and Stop buttons"),
    "M05 the voice is played back through the phone": (M + "phone.js", "connect(an);", "connect(an); an.connect(ctx.destination);", "a level bar shows the voice"),
    "M06 the microphone is never released": (M + "phone.js", "stream.getTracks().forEach(t => t.stop());", "", "the microphone is released"),
    "M07 Send posts a file that no longer exists": (M + "phone.js", "body: blob", "body: file", "the code box and Send still post"),
    "M08 a refusal tells nothing": (M + "phone.js", "The microphone is not allowed.", "Error.", "refusals are said in plain words"),
    "M09 the Android taps are missing": (M + "sing.html", "Proceed to the address (unsafe)", "Proceed", "the computer's phone panel gives the exact"),
    "M10 the why-safe line is gone": (M + "sing.html", "nothing leaves your home network", "it is fine", "the panel says in one line why it is safe"),
    "M11 the steps still say Record": (M + "sing.html", "Press Start recording on the phone first.", "Press Record on the phone first.", "the phone steps on the computer match"),
    "M12 the file-chooser style trick returns": (M + "phone.css", "meter#level {", "input#take { position: absolute; }\nmeter#level {", "the stylesheet no longer carries"),
    "M13 an inline style is used": (M + "phone.html", '<meter id="level"', '<meter style="width:5rem" id="level"', "nothing needs inline styles"),
    "M14 noise suppression is left on": (M + "phone.js", "noiseSuppression: false", "noiseSuppression: true", "the raw sound is asked for"),
    "M15 the screen is not kept awake": (M + "phone.js", "navigator.wakeLock.request('screen')", "Promise.resolve({})", "the screen is kept awake"),
    "M16 a second tap is allowed again": (M + "phone.js", "if ($('rec').disabled) return;", "", "a second tap while the phone is asking"),
    "M17 an early cut-off is silent": (M + "phone.js", "t.onended = ", "t.onxended = ", "a microphone cut off before Stop"),
}


def fresh():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "tests").mkdir(parents=True)
    for rel in FILES:
        (WORK / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, WORK / rel)
    shutil.copy(ROOT / "tests" / "test_app_karaoke_phone_mic.py", WORK / "tests" / "test_app_karaoke_phone_mic.py")


def run():
    r = subprocess.run([sys.executable, "-I", "-B", str(WORK / "tests" / "test_app_karaoke_phone_mic.py")], capture_output=True, text=True, timeout=120)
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
