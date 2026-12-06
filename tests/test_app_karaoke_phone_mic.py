"""The Karaoke PHONE page is a microphone only (Ryan 12-06): audio-only getUserMedia + MediaRecorder, no file chooser that can open the camera, a level bar, the code box and Send kept,
and the computer's phone panel says the exact taps for the one-time "not private" page and why it is safe. Reads phone.html/js/css and sing.html only; talks to nothing. ASCII only.
Run:  py -I -B tests/test_app_karaoke_phone_mic.py        Must-fail: tools/app_karaoke_phone_mic_mutants.py"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent
D = ROOT / "tools" / "maker-karaoke"
rd = lambda n: (D / n).read_text(encoding="ascii").replace("\r\n", "\n")
ph, js, css, sing = rd("phone.html"), rd("phone.js"), rd("phone.css"), rd("sing.html")
ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


check(not re.search(r'type\s*=\s*"?file', ph, re.I) and "capture" not in ph.lower() and "capture" not in js.lower() and "accept=" not in ph, "the phone page has no file chooser and no camera capture")
check("getUserMedia({ audio: {" in js and "video:" not in js and "facingMode" not in js, "the page asks the phone for audio only")
check("noiseSuppression: false" in js and "autoGainControl: false" in js and "echoCancellation: false" in js, "the raw sound is asked for, so the count-in beeps are not thinned")
check("navigator.wakeLock.request('screen')" in js and "lock.release()" in js and "Keep this screen on" in ph, "the screen is kept awake while recording, released after, and the page says to keep it on")
check(js.index("$('rec').disabled = true;") < js.index("await navigator.mediaDevices.getUserMedia") and "if ($('rec').disabled) return;" in js, "a second tap while the phone is asking does not open a second microphone")
check("t.onended" in js and "W_EARLY" in js and "stopping = true" in js, "a microphone cut off before Stop says the recording stopped early")
check("getVideoTracks().length" in js and js.index("getVideoTracks().length") < js.index("new MediaRecorder"), "if a video track still arrives, it is stopped before anything is recorded")
check("new MediaRecorder(stream)" in js and "rec.start()" in js and "rec.stop()" in js and 'id="rec"' in ph and 'id="stop"' in ph, "Start recording and Stop buttons drive a MediaRecorder")
check('id="level"' in ph and "getByteTimeDomainData" in js and "createMediaStreamSource(stream).connect(an)" in js and "destination" not in js, "a level bar shows the voice and is not played back through the phone")
check("style=" not in ph and "setAttribute('style'" not in js and ".style." not in js, "nothing needs inline styles (the page policy forbids them)")
check("getTracks().forEach(t => t.stop())" in js, "the microphone is released when the recording stops")
check("'X-Ryagram-Code': code()" in js and "'/k/take'" in js and "body: blob" in js and 'id="code"' in ph and 'id="send"' in ph, "the code box and Send still post the recording to the room")
check("NotAllowedError" in js and "The microphone is not allowed. In the phone" in js and "never uses the camera" in js.lower(), "refusals are said in plain words and never offer the camera")
check(all(w in sing for w in ("Show Details", "visit this website", "Visit Website", "Advanced", "Proceed", "(unsafe)", "not private", "never the camera")), "the computer's phone panel gives the exact 'not private' taps for iPhone Safari, iPhone Chrome and Android Chrome")
check("your own computer" in sing and "nothing leaves your home network" in sing, "the panel says in one line why it is safe")
check("Press Start recording on the phone first" in sing and "Press Record on the phone" not in sing, "the phone steps on the computer match the new buttons")
check(re.search(r"input#take|#take\b", css) is None and "meter#level" in css, "the stylesheet no longer carries the file-chooser trick")
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
