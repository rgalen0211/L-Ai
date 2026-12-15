"""Karaoke SING voice effects (Beta, GAMES 12-15): an effect or autotune on the Sing page's take, kept on this computer, played back with the same buttons
(Play my best line, Play my whole take, the line bar). What is proven here: the switches (off = no route, no view, no script), the consent tick, the take never written to,
the effect kept ONLY in the app's own work folder and deleted on Done / a new take / clear / app close, a stale effect never played for a new phone take, the page script
(ASCII, no HTML strings, trusted clicks only), and the tone staying a computer-page (host) choice. Most checks stub the engine; the F-real checks run ENGINE's request entry
(RYAGRAM_VOICEFX_ENGINE, a read-only copy, ENGINE 477ecc82) on INVENTED tones and say SKIPPED without it. No real singing, no real microphone. No dialog can open.
    RYAGRAM_VOICEFX_ENGINE=<read-only engine copy> py -I -B tests/test_app_karaoke_sing_fx.py"""
import os
import re
import subprocess
import sys
import tempfile
import types
import wave
from pathlib import Path

os.environ["RYAGRAM_NO_DIALOGS"] = "1"
_tk = types.ModuleType("tkinter")
_tk.Tk = lambda *a, **k: (_ for _ in ()).throw(AssertionError("a real dialog"))
sys.modules["tkinter"] = _tk

import numpy as np  # noqa: E402

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
ENGINE = os.environ.get("RYAGRAM_VOICEFX_ENGINE", "")
for _k in ("RYAGRAM_MAKER_KARAOKE", "RYAGRAM_MAKER_KARAOKE_VOICEFX"):
    os.environ.pop(_k, None)
import maker_karaoke as MK  # noqa: E402
import karaoke_sing as KS  # noqa: E402

ok = True
counts = {"ok": 0, "fail": 0}


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)
    counts["ok" if cond else "fail"] += 1


tmp = tempfile.TemporaryDirectory(prefix="singfx-")
T = Path(tmp.name)
MINE = T / "mine"          # the person's own folder (a chosen take lives here)
WORK = T / "work"          # the app's work folder
MINE.mkdir()


def tone_wav(path, secs=3.0, hz=220.0, sr=44100, amp=0.3):
    t = np.arange(int(secs * sr)) / sr
    x = amp * np.sin(2 * np.pi * hz * t) * (1 + 0.02 * np.sin(2 * np.pi * 5 * t))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    return path


def listing(folder):
    return sorted(str(p.relative_to(folder)) for p in Path(folder).rglob("*"))


class Resp:
    def __init__(self):
        self.code, self.body, self.ctype = None, None, None

    def send(self, code, body, ctype, csp=None):
        self.code, self.body, self.ctype = code, body, ctype

    def send_json(self, code, obj):
        self.code, self.body = code, obj


def do_get(path):
    r = Resp()
    KS.get(path, "", r.send, r.send_json, lambda query_ok=False: True, lambda: True)
    return r


def do_post(path, body):
    r = Resp()
    MK.post(path, body, r.send_json)
    return r


def fake_runner(made):
    """A stand-in for FACES' run_effect: writes '<name> - echo.wav' next to the file it is given (what the real one does) and records the call."""
    def run(take, eid, settings, my_voice=False):
        made.append((take, eid, settings, my_voice))
        out = Path(take).with_name(Path(take).stem + " - " + eid + ".wav")
        tone_wav(out, secs=3.2, hz=330.0)
        return {"words": ["Made %s next to your recording." % out.name, "Settings used: Key C."], "file": out.name}
    return run


picked = {}
svc = KS.SingService(work_dir=WORK, picker=lambda which: picked.get(which))
KS._SERVICE["s"] = svc

# ---------------------------------------------------------------------------------------------- A  the switches
print("A  switches")
MK.enable()
r = do_get("/api/karaoke/sing")
check(r.code == 200 and "voicefx" not in r.body, "A1 Karaoke on, voice effects off: the Sing view has no voicefx")
check(do_get("/karaoke/sing-fx.js").code == 404, "A2 voice effects off: the page's effects script is not served")
check(do_post("/api/karaoke/sing/voicefx", {"effect": "echo", "my_voice": True}).code == 404, "A3 voice effects off: no effect route")
check(do_get("/api/karaoke/sing/fx-audio").code == 404, "A4 voice effects off: no effect-audio route")
check("karaoke_sing_fx" not in sys.modules, "A5 voice effects off: the module is not even imported")
MK._FLAG["on"] = False
MK.enable_voicefx()
check(not MK._fx_on() and do_get("/karaoke/sing-fx.js").code == 404 if KS.handles("/karaoke/sing-fx.js") else False,
      "A6 the voice-effects switch alone (Karaoke off) serves nothing")
MK.enable()
check(MK._fx_on(), "A7 both switches on")
r = do_get("/karaoke/sing-fx.js")
check(r.code == 200 and r.ctype.startswith("text/javascript") and b"/api/karaoke/sing/voicefx" in r.body, "A8 both on: the effects script is served")

# ---------------------------------------------------------------------------------------------- B  the service with a stand-in engine
print("B  service (stand-in engine)")
import karaoke_sing_fx as SFX  # noqa: E402
made = []
fx = svc.fx()
fx._run = fake_runner(made)
take = tone_wav(MINE / "my take.wav")
before = take.read_bytes()
mine_before = listing(MINE)


def make(body):
    return do_post("/api/karaoke/sing/voicefx", body)


r = make({"effect": "echo", "my_voice": True})
check(r.code == 400 and r.body["error"] == SFX.W_NEED_TAKE and not made, "B1 no take yet: refused in words, the engine is not called")
picked["take"] = str(take)
svc.choose("take")
r = make({"effect": "echo"})
check(r.code == 400 and "Tick the box" in r.body["error"] and not made, "B2 the consent tick missing: refused, the engine is not called")
r = make({"effect": "echo", "my_voice": "yes"})
check(r.code == 400 and "Tick the box" in r.body["error"] and not made, "B3 my_voice must be exactly true")
r = make({"effect": "echo", "my_voice": True, "path": "C:/x.wav"})
check(r.code == 400 and r.body["error"] == "Bad request." and not made, "B4 an unknown field is refused")
r = make({"effect": "robot", "my_voice": True})
check(r.code == 400 and r.body["error"] == "Choose an effect first." and not made, "B5 an effect that is not on the list is refused")
r = make({"effect": "tune", "my_voice": True, "settings": {"key": "C"}})
check(r.code == 200 and len(made) == 1 and made[0][1] == "tune" and made[0][2] == {"key": "C"} and made[0][3] is True, "B6 Tune it: the engine is called once with the settings and the tick")
check(made[0][0] != str(take) and Path(made[0][0]).parent.parent == WORK and Path(made[0][0]).parent.name.startswith("karaoke-fx-"),
      "B7 the engine is given a COPY of the take inside the app's own work folder, never the person's file")
check(take.read_bytes() == before and listing(MINE) == mine_before, "B8 the person's take and folder are unchanged: nothing written next to it")
fxdirs = list(WORK.glob("karaoke-fx-*"))
check(len(fxdirs) == 1 and [p.name for p in fxdirs[0].iterdir()] == ["take - tune.wav"], "B9 only the effect is kept (the copy of the take is removed)")
check(r.body["result"]["words"][0] == SFX.W_DONE and "next to your recording" not in " ".join(r.body["result"]["words"]),
      "B10 the words do not claim a file next to the recording (FACES' first sentence is replaced)")
check(r.body["voicefx"]["has_fx"] is True and r.body["voicefx"]["fx_label"] == "Tune it", "B11 the view says an effect is ready, and which")
check(not any(str(WORK) in str(w) or str(T) in str(w) for w in r.body["result"]["words"]) and "file" not in r.body["result"], "B12 no path or file name in the answer")
a = do_get("/api/karaoke/sing/fx-audio")
check(a.code == 200 and a.ctype == "audio/wav" and a.body[:4] == b"RIFF", "B13 the effect plays from fx-audio as a wav")
t = do_get("/api/karaoke/sing/take-audio")
check(t.code == 200 and t.body == before, "B14 the take as sung still plays from take-audio, unchanged")
r = make({"effect": "echo", "my_voice": True})
check(r.code == 200 and len(list(WORK.glob("karaoke-fx-*"))) == 1 and list(WORK.glob("karaoke-fx-*"))[0] != fxdirs[0],
      "B15 a second effect replaces the first (one effect per take; the old folder is deleted)")
# busy
fx._busy = True
r = make({"effect": "echo", "my_voice": True})
check(r.code == 400 and "already being made" in r.body["error"], "B16 one effect at a time")
fx._busy = False
# an engine that fails: nothing kept
n_before = len(list(WORK.glob("karaoke-fx-*")))
fx._run = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom C:/secret"))
r = make({"effect": "echo", "my_voice": True})
check(r.code == 400 and "secret" not in r.body["error"] and r.body["error"] == "The effect stopped part way and nothing was kept. Try again. If it stops again, try a shorter recording.",
      "B17 an engine crash is said in the app's words only")
check(len(list(WORK.glob("karaoke-fx-*"))) == 0 and do_get("/api/karaoke/sing/fx-audio").code == 400,
      "B18 after a failed effect no folder is left and no old effect plays (n_before=%d)" % n_before)
fx._run = fake_runner(made)

# ---------------------------------------------------------------------------------------------- C  forgetting
print("C  forgetting")


def has_fx():
    return bool(list(WORK.glob("karaoke-fx-*")))


make({"effect": "echo", "my_voice": True})
check(has_fx(), "C0 an effect is ready")
svc.done()
check(not has_fx() and do_get("/api/karaoke/sing/fx-audio").code == 400 and take.exists(),
      "C1 Done deletes the effect (the person's chosen take is left alone)")
svc.choose("take")
make({"effect": "echo", "my_voice": True})
take2 = tone_wav(MINE / "other take.wav")
picked["take"] = str(take2)
svc.choose("take")
check(not has_fx() and do_get("/api/karaoke/sing/fx-audio").code == 400, "C2 choosing another take deletes the effect")
make({"effect": "echo", "my_voice": True})
svc.clear("take")
check(not has_fx(), "C3 clearing the take deletes the effect")
svc.choose("take")
make({"effect": "echo", "my_voice": True})


class FakeRoom:
    def __init__(self, p):
        self.take_path, self.state = p, "received"

    def view(self):
        return None

    def close(self):
        self.state = "closed"

    def discard(self):
        self.take_path = None


ph1 = tone_wav(WORK / "phone-1.wav")
svc._room = FakeRoom(ph1)                       # the phone's recording is now the take: the effect was of another take
r = do_get("/api/karaoke/sing")
check(r.body["voicefx"]["has_fx"] is False and not has_fx() and do_get("/api/karaoke/sing/fx-audio").code == 400,
      "C4 a new phone recording: the old effect is deleted and never played for it")
make({"effect": "echo", "my_voice": True})
check(has_fx() and made[-1][0] != str(ph1), "C5 an effect on the phone's take is made from a copy")
svc._room.take_path = tone_wav(WORK / "phone-2.wav")
check(do_get("/api/karaoke/sing/fx-audio").code == 400 and not has_fx(), "C6 the phone sends again: the effect of the first phone take is deleted")
svc._room = None
svc.choose("take")
make({"effect": "echo", "my_voice": True})
(WORK / "karaoke-fx-leftover").mkdir()
KS.close_all()
check(not has_fx(), "C7 the app closing deletes the effect and any left-over effect folder")

# ---------------------------------------------------------------------------------------------- D  a phone recording that is not a wav (the app's own ffmpeg)
print("D  phone recording not a wav")
ff = KS.ffmpeg_path()
if not ff:
    print("  SKIPPED D1-D3 (no ffmpeg on this computer): NOT RUN, not a pass")
else:
    ogg = MINE / "phone take.ogg"
    subprocess.run([ff, "-nostdin", "-v", "error", "-y", "-i", str(tone_wav(T / "src.wav")), "-c:a", "libopus", str(ogg)], check=True)
    picked["take"] = str(ogg)
    svc.choose("take")
    r = make({"effect": "chipmunk", "my_voice": True})
    src = Path(made[-1][0])
    check(r.code == 200 and src.suffix == ".wav" and src.parent.parent == WORK, "D1 an ogg take is read with the app's ffmpeg into a wav copy in the work folder (%s)" % r.body.get("error"))
    check(listing(MINE).count("phone take.ogg") == 1 and not any(n.endswith(".wav") and n.startswith("phone take") for n in listing(MINE)), "D2 nothing is written next to it")
    fx._ffmpeg = lambda: None
    r = make({"effect": "chipmunk", "my_voice": True})
    check(r.code == 400 and r.body["error"] == SFX.W_NEED_FFMPEG, "D3 without ffmpeg a non-wav take is refused in words")
    fx._ffmpeg = None
    svc.done()

# ---------------------------------------------------------------------------------------------- E  the page
print("E  page")
tools = ROOT / "tools"
sjs = (tools / "maker-karaoke" / "sing.js").read_text(encoding="ascii")
fjs = (tools / "maker-karaoke" / "sing-fx.js").read_text(encoding="ascii")
check("b.textContent = 'Play my best line'" in sjs and "playTake(r.play.best.from_s, r.play.best.to_s)" in sjs, "E1 the best line has 'Play my best line'")
check("fetch(PLAY_URL[playSrc]" in sjs and "fx: '/api/karaoke/sing/fx-audio'" in sjs and "take: '/api/karaoke/sing/take-audio'" in sjs,
      "E2 the same play buttons play the take as sung or the effect copy")
check("sc.src = 'sing-fx.js'" in sjs and "if (v.voicefx && !fxLoaded)" in sjs, "E3 the effects script is loaded only when the view carries voicefx")
check("if (playSrc === 'fx' && !(v.voicefx && v.voicefx.has_fx)) { playSrc = 'take'; forgetTake(); }" in sjs, "E4 when the effect is gone the page plays the take as sung again")
check("innerHTML" not in fjs and "insertAdjacentHTML" not in fjs and "eval(" not in fjs, "E5 the effects script builds the page without HTML strings")
check(fjs.count("ev.isTrusted") >= 2 and "my_voice: $('fx-myvoice').checked === true" in fjs, "E6 trusted clicks only; the tick is sent as it is")
check("'/api/karaoke/sing/voicefx'" in fjs and "fetch(" in fjs and "location.href" not in fjs and "http" not in fjs.replace("'Something went wrong.'", ""),
      "E7 the effects script talks only to this app")
check("$('fx-myvoice').checked = false" in fjs, "E8 a new take starts with the tick off")
for name in ("sing-fx.js", "sing.js", "sing.css", "sing.html"):
    b = (tools / "maker-karaoke" / name).read_bytes()
    check(all(c < 128 for c in b), "E9 %s is ASCII" % name)
phone = "".join((tools / "maker-karaoke" / f).read_text(encoding="ascii") for f in ("phone.html", "phone.js"))
check("voicefx" not in phone and "fx-audio" not in phone and "tone" not in phone.lower().replace("stone", ""), "E10 the phone page has no effect and no tone: it stays the microphone")
html = (tools / "maker-karaoke" / "sing.html").read_text(encoding="ascii")
check('id="tone-kind"' in html and 'id="tone-roast"' in html, "E11 the roast/hype tone is chosen on the computer's page (the host's)")
csp = MK.KAR_CSP
check("media-src blob:" in csp and "script-src 'self'" in csp, "E12 the page plays from blobs and loads only its own scripts")
meta = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html).group(1)
check("media-src blob:" in meta and "default-src 'none'" in meta, "E13 the page's own meta policy also lets it play from blobs (without it Play never sounds: both policies apply)")

# ---------------------------------------------------------------------------------------------- F  the REAL engine on invented tones
print("F  real engine")
if not ENGINE or not Path(ENGINE, "ryagram", "local", "voice_fx_request.py").is_file():
    print("  SKIPPED F1-F6 the real-engine checks (set RYAGRAM_VOICEFX_ENGINE): NOT RUN, not a pass")
else:
    fx._run = None
    take3 = tone_wav(MINE / "sung.wav", secs=4.0, hz=233.0)       # a little sharp of A3: something for Tune it to move
    b3 = take3.read_bytes()
    picked["take"] = str(take3)
    svc.choose("take")
    v = do_get("/api/karaoke/sing").body["voicefx"]
    check([e["id"] for e in v["effects"]] == ["tune", "echo", "reverb", "chipmunk", "deep"] and "unavailable" not in v, "F1 the real entry lists the five effects")
    res = {}
    for eid in ("tune", "echo", "reverb", "chipmunk", "deep"):
        r = make({"effect": eid, "my_voice": True})
        a = do_get("/api/karaoke/sing/fx-audio")
        res[eid] = (r.code, a.code, len(a.body) if a.code == 200 else 0, r.body.get("error"))
    check(all(c == 200 and ac == 200 and n > 44 for c, ac, n, _ in res.values()), "F2 every effect is made and plays (%s)" % res)
    check(take3.read_bytes() == b3 and listing(MINE).count("sung.wav") == 1 and not any(" - " in n for n in listing(MINE)), "F3 the take is unchanged and nothing is next to it")
    r = make({"effect": "tune", "my_voice": True, "settings": {"key": "A", "scale": "major"}})
    a = do_get("/api/karaoke/sing/fx-audio")
    import io  # noqa: E402
    with wave.open(io.BytesIO(a.body)) as w:
        sr, n = w.getframerate(), w.getnframes()
        y = np.frombuffer(w.readframes(n), dtype="<i2").astype(float)
    with wave.open(str(take3)) as w:
        n0, sr0 = w.getnframes(), w.getframerate()
    seg = y[int(1.0 * sr): int(3.0 * sr)]
    f = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    peak = np.argmax(f) * sr / len(seg)
    check(abs(n / sr - n0 / sr0) < 0.05, "F4 the tuned copy has the take's own length, so the best line's times hold (%.2f s vs %.2f s)" % (n / sr, n0 / sr0))
    check(abs(peak - 220.0) < 4.0, "F5 Tune it moved the invented 233 Hz tone to A (220 Hz) in A major (peak %.1f Hz)" % peak)
    r = make({"effect": "echo", "my_voice": False})
    check(r.code == 400 and "Tick the box" in r.body["error"], "F6 the real path also refuses without the tick")
    svc.done()
    check(not list(WORK.glob("karaoke-fx-*")), "F7 Done removes the real effect")

# ---------------------------------------------------------------------------------------------- G  the switch off AFTER an effect was made (the service object already exists)
print("G  switch off later")
fx._run = fake_runner(made)
picked["take"] = str(take)
svc.choose("take")
r = make({"effect": "echo", "my_voice": True})
check(r.code == 200 and svc._fx is not None, "G0 an effect is ready")
MK._FX_SWITCH["on"] = False
check(do_get("/api/karaoke/sing/fx-audio").code == 404 and make({"effect": "echo", "my_voice": True}).code == 404 and "voicefx" not in do_get("/api/karaoke/sing").body
      and do_get("/karaoke/sing-fx.js").code == 404, "G1 with the voice-effects switch off, no effect route, no effect audio, no view and no script, even after one was made")
svc.done()

print("\n%d ok, %d failed" % (counts["ok"], counts["fail"]))
print("ALL OK" if ok else "SOME CHECKS FAILED")
tmp.cleanup()
sys.exit(0 if ok else 1)
