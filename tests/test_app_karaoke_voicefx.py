"""Karaoke VOICE EFFECTS (Beta, FACES 12-09): the hookup of the engine's voice_fx (ENGINE R13, commit f9721b3c) into the Karaoke page, behind its OWN switch that is OFF by default.
What is proven here: the switch (off = no route, no control view, no script), the one adapter, plain-words-only answers (no engine sentence, no path), the new file written next to the recording and
never over anything, every refusal in the app's own words, and the page script and styles. The engine itself is a STUB in most checks; the checks that run the REAL engine need
RYAGRAM_VOICEFX_ENGINE (a read-only copy of a checkout holding ryagram/local/voice_fx.py) and say SKIPPED when it is not set. NOTHING here is real singing and no real microphone recording:
every sound is an invented tone made in code. No dialog can open (the guard below). Run:
    RYAGRAM_VOICEFX_ENGINE=<read-only engine copy> py -I -B tests/test_app_karaoke_voicefx.py          Must-fail: tools/app_karaoke_voicefx_mutants.py"""
# ---- no real dialog, ever: a stub tkinter, and a process guard that refuses any file or folder dialog (FACES house guard)
import os as _os0
import subprocess as _sp0
import sys as _sys0
import types as _types0
_os0.environ["RYAGRAM_NO_DIALOGS"] = "1"
_tk0 = _types0.ModuleType("tkinter")
TK_HITS0 = []
_tk0.Tk = lambda *a, **k: TK_HITS0.append(1)
_sys0.modules["tkinter"] = _tk0
_real_run0 = _sp0.run


def _no_dialog_run0(cmd, *a, **k):
    text = " ".join(map(str, cmd)) if isinstance(cmd, (list, tuple)) else str(cmd)
    if "filedialog" in text or "askdirectory" in text or "askopenfilename" in text:
        raise AssertionError("a check tried to open a real file or folder dialog: stub every picker it can reach")
    return _real_run0(cmd, *a, **k)


_sp0.run = _no_dialog_run0
# ---- end guard
import hashlib  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import threading  # noqa: E402
import wave  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
ENGINE_ENV0 = _os0.environ.get("RYAGRAM_VOICEFX_ENGINE", "")
for _k in ("RYAGRAM_MAKER_KARAOKE", "RYAGRAM_MAKER_KARAOKE_VOICEFX"):
    _os0.environ.pop(_k, None)
import maker_karaoke as KM  # noqa: E402
import maker_karaoke_voicefx as VFX  # noqa: E402

ok = True


def check(cond, what):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)


tmp = tempfile.TemporaryDirectory(prefix="vfx-")
T = Path(tmp.name)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_wav(p, y, sr=22050):
    pcm = np.clip(np.round(np.asarray(y) * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def sung(sr=22050):
    """an INVENTED take: four tones (C4 E4 G4 E4) with a little vibrato, a little off; not a voice"""
    segs = []
    for f, c in ((261.63, 35.0), (329.63, -30.0), (392.0, 40.0), (329.63, -25.0)):
        t = np.arange(int(sr * 0.5)) / sr
        inst = f * 2.0 ** ((c + 15.0 * np.sin(2 * np.pi * 5.5 * t)) / 1200.0)
        ph = 2 * np.pi * np.cumsum(inst) / sr
        env = np.minimum(1.0, np.minimum(t / 0.03, (0.5 - t) / 0.05))
        segs.append(0.3 * (np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph)) * env)
        segs.append(np.zeros(int(sr * 0.06)))
    return np.concatenate(segs)


class Fake:
    """a stand-in engine module with the engine's door and answer shape; it writes a tiny file where it is told and records every call"""
    SCHEMA = VFX.ENGINE_SCHEMA

    def __init__(self, answer=None, boom=None):
        self.calls = []
        self.answer = answer
        self.boom = boom

    def apply(self, in_wav, out_wav, effect, max_seconds=None, **params):
        self.calls.append((in_wav, out_wav, effect, max_seconds, params))
        if self.boom:
            raise self.boom
        if self.answer is not None:
            return dict(self.answer)
        with open(out_wav, "xb") as f:
            f.write(b"RIFFfake")
        return {"schema": self.SCHEMA, "ok": True, "effect": effect, "params": params, "out": Path(out_wav).name, "gain_applied": 1.0, "warnings": [], "network_attempts": 0}


def refusal(text):
    return {"schema": VFX.ENGINE_SCHEMA, "ok": False, "effect": "echo", "error": text, "warnings": [text]}


def make_take(name="my take.wav"):
    p = T / name
    p.write_bytes(b"RIFF....WAVEinvented")
    return p


def RUNFX(*a, **k):
    """run_effect with the person's tick given (the consent checks below call VFX.run_effect themselves)"""
    k.setdefault("my_voice", True)
    return VFX.run_effect(*a, **k)


def attempt(fn, *a, **k):
    try:
        return fn(*a, **k), None
    except VFX.Refused as e:
        return None, str(e)


# ---------------------------------------------------------------------------------------------- A  the switch, off by default
sent = []
js_sent = []
j = lambda c, b: sent.append((c, b))                                            # noqa: E731
sendp = lambda c, b, t, csp=None: js_sent.append((c, t))                        # noqa: E731
KM._FLAG["on"] = True
check(KM._fx_on() is False, "A1 the voice-effects switch is OFF by default (even with Karaoke on)")
check("voicefx" not in KM.service().view(), "A2 with the switch off the Karaoke view has no voice-effects part")
KM.get(KM.FX_JS, "", sendp, j, lambda **k: True, lambda: True)
KM.post("/api/karaoke/voicefx", {"effect": "echo"}, j)
check(sent == [(404, {"error": "Not found."}), (404, {"error": "Not found."})] and js_sent == [], "A3 with the switch off the control's script and its route are 404 and nothing is served")
KM._FX_SWITCH["on"] = True
KM._FLAG["on"] = False
sent.clear()
KM.post("/api/karaoke/voicefx", {"effect": "echo"}, j)
check(KM._fx_on() is False and sent == [(404, {"error": "Not found."})], "A4 the voice-effects switch alone does nothing: Karaoke itself must be on too")
KM._FLAG["on"] = True
check(KM._fx_on() is True and "voicefx" in KM.service().view(), "A5 with both switches on the Karaoke view carries the voice-effects part")
js_sent.clear()
KM.get(KM.FX_JS, "", sendp, j, lambda **k: True, lambda: True)
check(len(js_sent) == 1 and js_sent[0][0] == 200 and js_sent[0][1].startswith("text/javascript"), "A6 with both switches on the control's script is served as javascript")
sent.clear()
KM.get(KM.FX_JS, "", sendp, j, lambda **k: True, lambda: False)
check(sent == [(404, {"error": "Not found."})], "A7 the control's script is refused for a wrong host like the other page files")
dsrc = (ROOT / "tools" / "desktop_maker.py").read_text(encoding="utf-8")
help_out = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "desktop_maker.py"), "--help"], capture_output=True, text=True, timeout=120).stdout
check('"--karaoke-voicefx"' in dsrc and "--karaoke-voicefx" in help_out and "RYAGRAM_MAKER_KARAOKE_VOICEFX" in dsrc and "maker_karaoke.enable_voicefx()" in dsrc, "A8 the maker has the flag --karaoke-voicefx and its environment switch, read only inside the Karaoke block")
KM._FX_SWITCH["on"] = False
KM._FLAG["on"] = False

# ---------------------------------------------------------------------------------------------- B  the view and the words
KM._FLAG["on"] = True
KM._FX_SWITCH["on"] = True
v = KM.service().view()["voicefx"]
check([e["id"] for e in v["effects"]] == ["tune", "echo", "reverb", "chipmunk", "deep"] and v["default_key"] == "C" and v["default_scale"] == "major" and len(v["keys"]) == 12, "B1 the view offers the five effects, twelve keys and a default key and scale")
words = [getattr(VFX, n) for n in dir(VFX) if n.startswith("W_") and isinstance(getattr(VFX, n), str)] + [e["label"] for e in v["effects"]] + [s["label"] for s in v["scales"]] + [VFX.w_done("a.wav")]
check(all(w.isascii() and "!" not in w and not re.search(r":[/\\]", w) and "Ryan" not in w for w in words), "B2 every fixed sentence is plain ASCII, with no exclamation mark, no path and no name")
check(json.dumps(v).isascii(), "B3 the view is plain ASCII")

# ---------------------------------------------------------------------------------------------- C  the one adapter, with a stand-in engine
take = make_take()
before = sha(take)
fk = Fake()
loader = lambda folder: fk                                                      # noqa: E731
res, err = attempt(RUNFX, str(take), "echo", folder="ENGINE", loader=loader)
out1 = T / "my take - echo.wav"
check(err is None and res == {"words": [VFX.w_done("my take - echo.wav"), VFX.W_TAIL], "file": "my take - echo.wav"} and out1.is_file(), "C1 echo: the engine is called once, a new file lands next to the recording, the answer is two sentences and a file name")
check(len(fk.calls) == 1 and fk.calls[0][0] == str(take) and Path(fk.calls[0][1]).parent == T and fk.calls[0][1].endswith(".wav") and ".part" in Path(fk.calls[0][1]).name and fk.calls[0][1] != str(out1) and fk.calls[0][2] == "echo" and fk.calls[0][3] == 120.0 and fk.calls[0][4] == {}, "C2 the engine got the recording, a temporary name next to the new one (not the new name itself), the engine's own effect name, the time limit and no extra settings")
check(sha(take) == before, "C3 the recording itself is byte for byte unchanged")
res2, err2 = attempt(RUNFX, str(take), "echo", folder="ENGINE", loader=loader)
check(err2 is None and res2["file"] == "my take - echo (2).wav" and (T / "my take - echo (2).wav").is_file() and out1.is_file(), "C4 a second copy with the same effect gets a (2) name; the first is not touched")
names = {}
for eid in ("tune", "reverb", "chipmunk", "deep"):
    fk2 = Fake()
    r_, e_ = attempt(RUNFX, str(take), eid, folder="ENGINE", loader=lambda f, fk2=fk2: fk2)
    names[eid] = (fk2.calls[0][2] if fk2.calls else None, r_["file"] if r_ else e_)
check(names == {"tune": ("pitch_correct", "my take - tuned.wav"), "reverb": ("reverb", "my take - reverb.wav"), "chipmunk": ("chipmunk", "my take - chipmunk.wav"), "deep": ("deep", "my take - deep.wav")}, "C5 every effect id maps to the engine's effect and its own file name")
fk3 = Fake()
r_, e_ = attempt(RUNFX, str(take), "tune", key="G", scale="minor", folder="ENGINE", loader=lambda f: fk3)
check(e_ is None and fk3.calls[0][4] == {"key": "G", "scale": "minor"} and r_["words"] == [VFX.w_done("my take - tuned (2).wav")], "C6 Tune it passes the chosen key and scale and nothing else")
bad = [attempt(RUNFX, str(take), "tune", key="H", scale="major", folder="E", loader=loader)[1], attempt(RUNFX, str(take), "tune", key="C", scale="dorian", folder="E", loader=loader)[1],
       attempt(RUNFX, str(take), "echo", key="C", folder="E", loader=loader)[1], attempt(RUNFX, str(take), "wobble", folder="E", loader=loader)[1]]
check(bad == [VFX.W_BAD, VFX.W_BAD, VFX.W_BAD, VFX.W_NEED_EFFECT], "C7 an unknown key, scale or effect, or a key sent with an effect that has none, is refused before the engine")
fk4 = Fake()
mp3 = T / "song.mp3"
mp3.write_bytes(b"x")
gone = T / "gone.wav"
_, e_mp3 = attempt(RUNFX, str(mp3), "echo", folder="E", loader=lambda f: fk4)
_, e_gone = attempt(RUNFX, str(gone), "echo", folder="E", loader=lambda f: fk4)
check(e_mp3 == VFX.W_NEED_WAV and e_gone == VFX.W_CANT_OPEN and fk4.calls == [], "C8 a recording that is not a wav, or is gone, is refused in words and the engine is never called")
fk5 = Fake(answer={"schema": VFX.ENGINE_SCHEMA, "ok": True, "effect": "deep", "out": "x.wav", "gain_applied": 0.62, "warnings": ["ENGINE SENTENCE"]})
t2 = make_take("loud.wav")
(T / "loud - deep.wav").write_bytes(b"RIFFfake")
r_, e_ = attempt(RUNFX, str(t2), "deep", folder="E", loader=lambda f: fk5)
check(e_ is not None and e_ == VFX.W_FAILED, "C9 an answer that says ok but whose file is not there is a plain failure, never a success")
(T / "loud - deep.wav").unlink()
fk6 = Fake(answer={"schema": VFX.ENGINE_SCHEMA, "ok": True, "effect": "deep", "gain_applied": 0.62, "warnings": ["ENGINE SENTENCE"]})


class FakeW(Fake):
    def apply(self, in_wav, out_wav, effect, max_seconds=120.0, **params):
        Path(out_wav).write_bytes(b"RIFFfake")
        return super().apply.__func__(self, in_wav, out_wav + ".x", effect, max_seconds, **params) if False else {"schema": self.SCHEMA, "ok": True, "gain_applied": 0.62, "warnings": ["ENGINE SENTENCE"], "out": "C:/secret/folder/x.wav"}


r_, e_ = attempt(RUNFX, str(t2), "deep", folder="E", loader=lambda f: FakeW())
check(e_ is None and r_["words"] == [VFX.w_done("loud - deep.wav"), VFX.W_TURNED_DOWN] and "ENGINE" not in json.dumps(r_) and "secret" not in json.dumps(r_), "C10 a turned-down take says so in the app's own words; the engine's warning text and its out field are never passed on")

# ---------------------------------------------------------------------------------------------- D  every engine refusal in the app's own words
R = {"Choose a WAV recording (a .wav file). Nothing was changed.": VFX.W_NEED_WAV,
     "C:\\private\\x.wav could not be found. Nothing was changed.": VFX.W_CANT_OPEN,
     "x.wav is too big for voice effects (over 200 MB). Nothing was changed.": VFX.W_TOO_LONG,
     "x.wav is a compressed WAV; save it as plain 16-bit WAV. Nothing was changed.": VFX.W_NEED_WAV,
     "x.wav must be a 16-bit WAV, mono or stereo. Nothing was changed.": VFX.W_NEED_WAV,
     "x.wav has a sample rate this tool does not handle (7000 Hz; 8000 to 48000 only). Nothing was changed.": VFX.W_BAD_RATE,
     "x.wav is too short for an effect (under 0.2 seconds). Nothing was changed.": VFX.W_TOO_SHORT,
     "x.wav is longer than 10 minutes, the most this tool handles. Nothing was changed.": VFX.W_TOO_LONG,
     "x.wav is already there. Choose a new name; nothing is overwritten.": VFX.W_NO_NAME,
     "No steady singing voice was found in this recording, so there is nothing to tune. Nothing was made.": VFX.W_NO_VOICE,
     "The recording is too short to find a voice in. Nothing was made.": VFX.W_TOO_SHORT,
     "That effect took too long on this computer, so it was stopped. Nothing was made.": VFX.W_SLOW,
     "This computer ran short of memory for that recording. Nothing was made.": VFX.W_MEMORY,
     "The result could not be saved on this computer. Nothing was made.": VFX.W_NO_SAVE,
     "The folder for the result is not there. Nothing was changed.": VFX.W_NO_SAVE,
     "something the engine never said before": VFX.W_FAILED}
got = {}
leak = False
for text, want in R.items():
    t3 = make_take("refuse.wav")
    r_, e_ = attempt(RUNFX, str(t3), "echo", folder="E", loader=lambda f, text=text: Fake(answer=refusal(text)))
    got[text] = e_
    leak = leak or any(piece in (e_ or "") for piece in ("private", "x.wav", "Nothing was changed", "engine never"))
check(all(got[t] == w for t, w in R.items()) and not leak and not list(T.glob("refuse - *")), "D1 every engine refusal becomes one of the app's own sentences; no engine sentence, file name or folder comes through; no file is left")
_, e_ = attempt(RUNFX, str(make_take("m1.wav")), "echo", folder="E", loader=lambda f: Fake(boom=MemoryError()))
_, e2_ = attempt(RUNFX, str(make_take("m2.wav")), "echo", folder="E", loader=lambda f: Fake(boom=RuntimeError("C:\\secret\\trace")))
_, e3_ = attempt(RUNFX, str(make_take("m3.wav")), "echo", folder="E", loader=lambda f: Fake(answer="not a dict"))
check((e_, e2_, e3_) == (VFX.W_MEMORY, VFX.W_FAILED, VFX.W_FAILED), "D2 an engine crash, running out of memory, or an answer in the wrong shape is a plain sentence with no trace")

# ---------------------------------------------------------------------------------------------- E  finding the engine (never a fixed path)
_, e_ = attempt(VFX.load_engine, None)
_, e2_ = attempt(VFX.load_engine, str(T / "no-engine-here"))
odd = T / "odd" / "ryagram" / "local"
odd.mkdir(parents=True)
(odd / "voice_fx.py").write_text('SCHEMA = "something.else/0"\ndef apply(*a, **k):\n    return {}\n', encoding="ascii")
_, e3_ = attempt(VFX.load_engine, str(T / "odd"))
check(e_ == VFX.W_NOT_HERE and e2_ == VFX.W_NOT_HERE and e3_ == VFX.W_OLD, "E1 no engine folder or an empty one is 'not installed' in words; a file with the wrong schema is the 'older version' sentence")
good = T / "good" / "ryagram" / "local"
good.mkdir(parents=True)
(good / "voice_fx.py").write_text('SCHEMA = "ryagram.voice-fx/0"\ndef apply(in_wav, out_wav, effect, max_seconds=120.0, **params):\n    return {"ok": True}\n', encoding="ascii")
m_ = VFX.load_engine(str(T / "good"))
check(m_.apply(1, 2, 3) == {"ok": True} and VFX.load_engine(str(T / "good")) is m_, "E2 an engine file with the right schema and an apply door is loaded from the named folder, once")
_os0.environ[VFX.ENV_ENGINE] = "SOME-FOLDER"
check(VFX.engine_dir() == "SOME-FOLDER", "E3 the engine folder is read from RYAGRAM_VOICEFX_ENGINE")
_os0.environ.pop(VFX.ENV_ENGINE, None)
src = (ROOT / "tools" / "maker_karaoke_voicefx.py").read_text(encoding="utf-8")
check(not re.search(r"[A-Za-z]:[\\/]|Ryagram-scratch|/Users/", src), "E4 the module names no fixed drive, scratch or user folder")

# ---------------------------------------------------------------------------------------------- F  the service and the doors
class Svc:
    def __init__(self, take_path):
        self.t = take_path


box = {"take": None}
calls = []
fx = VFX.VoiceFx(lambda: box["take"], runner=lambda take, eid, key, scale, my_voice=None: (calls.append((take, eid, key, scale, my_voice)) or {"words": ["Done."], "file": "a.wav"}))
_, e_ = attempt(fx.make, {"effect": "echo", "my_voice": True})
check(e_ == VFX.W_NEED_TAKE and calls == [], "F1 no recording chosen: the sentence says so and nothing runs")
box["take"] = "SOME-TAKE.wav"
r_, e_ = attempt(fx.make, {"effect": "tune", "key": "D", "scale": "major", "my_voice": True})
check(e_ is None and r_ == {"result": {"words": ["Done."], "file": "a.wav"}} and calls == [("SOME-TAKE.wav", "tune", "D", "major", True)], "F2 the chosen recording and the page's choices go to the one adapter; the answer is words and a file name")
bodies = [{}, {"effect": "echo", "path": "x"}, {"effect": 5}, {"effect": "tune", "key": 3}, [], "x"]
check(all(attempt(fx.make, b)[1] == VFX.W_BAD for b in bodies), "F3 an empty body, an extra key, or a wrong type is refused ('Bad request.')")
gate = threading.Event()
go = threading.Event()


def slow(take, eid, key, scale, my_voice=None):
    go.set()
    gate.wait(5)
    return {"words": ["Done."], "file": "a.wav"}


fx2 = VFX.VoiceFx(lambda: "T.wav", runner=slow)
th = threading.Thread(target=lambda: fx2.make({"effect": "echo", "my_voice": True}))
th.start()
go.wait(5)
_, e_ = attempt(fx2.make, {"effect": "echo", "my_voice": True})
busy_seen = fx2.view()["busy"]
gate.set()
th.join(5)
check(e_ == VFX.W_BUSY and busy_seen is True and fx2.view()["busy"] is False, "F4 a second press while one effect is being made is refused in words, and the busy flag clears afterwards")
fx3 = VFX.VoiceFx(lambda: "T.wav", runner=lambda *a, **k: (_ for _ in ()).throw(RuntimeError("C:\\secret")))
_, e_ = attempt(fx3.make, {"effect": "echo", "my_voice": True})
check(e_ == VFX.W_FAILED and fx3.view()["busy"] is False, "F5 an unexpected crash inside a run is a plain sentence and the busy flag clears")
# through the Karaoke doors, with a picker stub (nothing opens)
svc = KM.Service(picker=lambda w: str(T / "door take.wav") if w == "take" else None, exists=lambda p: True)
KM._SERVICE["s"] = svc
KM._FX["s"] = (VFX, VFX.VoiceFx(lambda: svc.chosen("take"), runner=lambda take, eid, key, scale, my_voice=None: {"words": ["Done. " + eid], "file": "door take - " + eid + ".wav"}))
KM._FLAG["on"] = True
KM._FX_SWITCH["on"] = True
sent.clear()
KM.post("/api/karaoke/voicefx", {"effect": "echo", "my_voice": True}, j)
svc.choose("take")
KM.post("/api/karaoke/voicefx", {"effect": "echo", "my_voice": True}, j)
KM.post("/api/karaoke/voicefx", {"effect": "echo", "my_voice": True, "zzz": 1}, j)
check(sent == [(400, {"error": VFX.W_NEED_TAKE}), (200, {"result": {"words": ["Done. echo"], "file": "door take - echo.wav"}}), (400, {"error": VFX.W_BAD})] and str(T) not in json.dumps(sent), "F6 through the Karaoke doors: a refusal is a 400 with the sentence, a success is a 200 with words and a file name, and no folder path appears")
check(json.dumps(svc.view()).count(str(T)) == 0 and svc.view()["voicefx"]["effects"][0]["id"] == "tune", "F7 the Karaoke view still holds names only, never a path")
KM._SERVICE["s"] = None
KM._FX["s"] = None
KM._FLAG["on"] = False
KM._FX_SWITCH["on"] = False


# ---------------------------------------------------------------------------------------------- I  consent: the person's own tick, per take (same name and meaning as ENGINE's request entry: my_voice)
tk = make_take("consent take.wav")
fkc = Fake()
outs = []
for mv in (False, None, "true", 1, 0):
    kw = {} if mv is None else {"my_voice": mv}
    outs.append(attempt(VFX.run_effect, str(tk), "echo", folder="E", loader=lambda f: fkc, **kw)[1])
check(outs == [VFX.W_NEED_VOICE] * 5 and fkc.calls == [] and not list(T.glob("consent take - *")), "I1 run_effect without my_voice true (missing, false, the word true, 1, 0) refuses in words: no engine call, no file")
fxc = VFX.VoiceFx(lambda: str(tk), runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("the runner must not be reached")))
outs2 = [attempt(fxc.make, b)[1] for b in ({"effect": "echo"}, {"effect": "echo", "my_voice": False}, {"effect": "echo", "my_voice": "true"}, {"effect": "echo", "my_voice": 1}, {"effect": "tune", "key": "C", "scale": "major", "my_voice": None})]
check(outs2 == [VFX.W_NEED_VOICE] * 5 and fxc.view()["busy"] is False, "I2 the service refuses a request without my_voice true before the take is looked at or anything runs")
got_kw = []
fxd = VFX.VoiceFx(lambda: str(tk), runner=lambda take, eid, key, scale, my_voice=None: (got_kw.append(my_voice) or {"words": ["Done."], "file": "a.wav"}))
r_, e_ = attempt(fxd.make, {"effect": "echo", "my_voice": True})
r2_, e2_ = attempt(fxd.make, {"effect": "echo"})
check(e_ is None and got_kw == [True] and e2_ == VFX.W_NEED_VOICE, "I3 the tick is asked for again on every request: a second request without it is refused after one that had it")
check(fxd.view().get("my_voice_label") == VFX.W_MY_VOICE and VFX.W_MY_VOICE.isascii() and "LEGAL: Ryan/lawyer" in src, "I4 the view carries the label for the tick; the legal-sounding sentences are marked for the owner and the lawyer")

# ---------------------------------------------------------------------------------------------- J  a refusal word inside a file name is not a refusal
for nm, text, want in (("too short demo.wav", "too short demo.wav has a sample rate this tool does not handle (7000 Hz; 8000 to 48000 only). Nothing was changed.", VFX.W_BAD_RATE),
                       ("memory notes.wav", "memory notes.wav could not be read. Nothing was changed.", VFX.W_CANT_OPEN),
                       ("too short demo.wav", "too short demo.wav is too short for an effect (under 0.2 seconds). Nothing was changed.", VFX.W_TOO_SHORT),
                       ("no steady singing voice.wav", "no steady singing voice.wav is a compressed WAV; save it as plain 16-bit WAV. Nothing was changed.", VFX.W_NEED_WAV)):
    tj = make_take(nm)
    _, e_ = attempt(RUNFX, str(tj), "echo", folder="E", loader=lambda f, text=text: Fake(answer=refusal(text)))
    check(e_ == want, "J1 a take named '%s' is told %r only for what the engine really said (%s)" % (nm, want[:24], "ok" if e_ == want else e_))
tj = make_take("too short demo.wav")
tmp_name_text = lambda tmp_path: "%s is longer than 10 minutes, the most this tool handles. Nothing was changed." % tmp_path
class FakeNamed(Fake):
    def apply(self, in_wav, out_wav, effect, max_seconds=None, **params):
        return refusal("%s: could not be saved (%s)." % (out_wav, Path(out_wav).name))
_, e_ = attempt(RUNFX, str(tj), "echo", folder="E", loader=lambda f: FakeNamed())
check(e_ == VFX.W_NO_SAVE, "J2 the engine's text with the full temporary path and name in it is read with those taken out")
check(VFX.without_names("C:\\a b\\x y.wav is too short", ["C:\\a b\\x y.wav", "x y.wav"]).strip() == "is too short" and VFX.without_names("C:/a b/x y.wav is long", ["C:\\a b\\x y.wav"]).strip() == "is long", "J3 without_names removes a path in either slash style and a bare name, spaces and all")

# ---------------------------------------------------------------------------------------------- K  an older engine is told apart from a missing one
def engine_file(sub, text):
    d = T / sub / "ryagram" / "local"
    d.mkdir(parents=True)
    (d / "voice_fx.py").write_text(text, encoding="ascii")
    return str(T / sub)
old1 = engine_file("old1", 'SCHEMA = "ryagram.voice-fx/0"\n')                                                                  # module present, no apply
old2 = engine_file("old2", 'SCHEMA = "ryagram.voice-fx/0"\ndef apply(in_wav, out_wav, effect):\n    return {}\n')                  # signature differs: no time limit, no settings
old3 = engine_file("old3", 'SCHEMA = "ryagram.voice-fx/0"\ndef apply(in_wav, out_wav, effect, max_seconds=1.0):\n    return {}\n')   # no keyword settings
old4 = engine_file("old4", 'SCHEMA = "ryagram.voice-fx/1"\ndef apply(in_wav, out_wav, effect, max_seconds=1.0, **p):\n    return {}\n')  # another schema
brk = engine_file("brk", "def broken(:\n")
res_k = [attempt(VFX.load_engine, f)[1] for f in (old1, old2, old3, old4, brk, str(T / "nothing-here"))]
check(res_k == [VFX.W_OLD] * 4 + [VFX.W_NOT_HERE] * 2 and VFX.W_OLD != VFX.W_NOT_HERE and "older" in VFX.W_OLD and "not installed" in VFX.W_NOT_HERE and "not installed" not in VFX.W_OLD, "K1 an engine that is there but has no apply, another signature or another schema says 'older version'; a missing or unloadable one says 'not installed'")
_, e_ = attempt(RUNFX, str(make_take("old take.wav")), "echo", folder=old2)
check(e_ == VFX.W_OLD, "K2 through run_effect an older engine gives the older-version sentence and nothing is written")

# ---------------------------------------------------------------------------------------------- L  written under a temporary name then moved; a silent take refused
def tone_take(name, amp=0.3):
    p = T / name
    write_wav(p, amp * np.sin(2 * np.pi * 220.0 * np.arange(22050) / 22050.0))
    return p
class FakeRealOut(Fake):
    """writes a real wav (loudness AMP) where it is told, like the engine"""
    def __init__(self, amp=0.3, also=None, **k):
        super().__init__(**k)
        self.amp, self.also = amp, also
    def apply(self, in_wav, out_wav, effect, max_seconds=None, **params):
        self.calls.append((in_wav, out_wav, effect, max_seconds, params))
        write_wav(out_wav, self.amp * np.sin(2 * np.pi * 330.0 * np.arange(22050) / 22050.0))
        if self.also:
            Path(self.also).write_bytes(b"RIFFsomeone-else")
        return {"schema": self.SCHEMA, "ok": True, "gain_applied": 1.0}
tl = tone_take("moved take.wav")
fl = FakeRealOut()
r_, e_ = attempt(RUNFX, str(tl), "chipmunk", folder="E", loader=lambda f: fl)
seen_tmp = Path(fl.calls[0][1])
check(e_ is None and (T / "moved take - chipmunk.wav").is_file() and not seen_tmp.exists() and seen_tmp.name != "moved take - chipmunk.wav" and ".part" in seen_tmp.name and not list(T.glob("moved take*.part*")),
      "L1 the engine writes a temporary name, the finished file is moved to its real name, and no temporary file is left")
fl2 = FakeRealOut(also=T / "moved take - echo.wav")
_, e_ = attempt(RUNFX, str(tl), "echo", folder="E", loader=lambda f: fl2)
check(e_ == VFX.W_NO_SAVE and not list(T.glob("moved take*.part*")) and (T / "moved take - echo.wav").read_bytes() == b"RIFFsomeone-else", "L2 if the real name got taken while the effect was made, nothing is overwritten, the temporary file is removed and the sentence says it could not be saved")
class FakeHalf(Fake):
    def apply(self, in_wav, out_wav, effect, max_seconds=None, **params):
        Path(out_wav).write_bytes(b"RIFFhalf")
        raise RuntimeError("killed part way")
_, e_ = attempt(RUNFX, str(tl), "deep", folder="E", loader=lambda f: FakeHalf())
check(e_ == VFX.W_FAILED and not list(T.glob("moved take - deep*")) and not list(T.glob("moved take*.part*")), "L3 an engine that stops part way leaves no half file, under the real name or the temporary one")
quiet = T / "quiet take.wav"
write_wav(quiet, np.zeros(22050))
fl3 = FakeRealOut()
_, e_ = attempt(RUNFX, str(quiet), "echo", folder="E", loader=lambda f: fl3)
check(e_ == VFX.W_SILENT and fl3.calls == [] and not list(T.glob("quiet take - *")), "L4 a silent take is refused in words before the engine is called, and no file is made")
fl4 = FakeRealOut(amp=0.0)
_, e_ = attempt(RUNFX, str(tl), "reverb", folder="E", loader=lambda f: fl4)
check(e_ == VFX.W_SILENT and not list(T.glob("moved take - reverb*")) and not list(T.glob("moved take*.part*")), "L5 a result that came out silent is refused in words and not kept")
pk = [VFX.take_peak(str(tl)), VFX.take_peak(str(quiet)), VFX.take_peak(str(make_take("junk.wav"))), VFX.take_peak(str(T / "no such.wav"))]
check(abs(pk[0] - 0.3) < 0.001 and pk[1] == 0.0 and pk[2] is None and pk[3] is None, "L6 the loudness read of a take: right for a real wav, None for a file that is not a wav or is gone (the engine then decides)")

# ---------------------------------------------------------------------------------------------- G  the page script and styles
tools = ROOT / "tools"
fxjs = (tools / "maker-karaoke" / "voicefx.js").read_text(encoding="utf-8")
kjs = (tools / "maker-karaoke" / "karaoke.js").read_text(encoding="utf-8")
css = (tools / "maker-karaoke" / "karaoke.css").read_text(encoding="utf-8").replace("\r\n", "\n")
check("v.voicefx && !$('kar-fx-js')" in kjs and "/karaoke-voicefx.js" in kjs and kjs.count("ev.isTrusted") == 2, "G1 the Karaoke script loads the control's script only when the app's view holds a voice-effects part")
check("kar-fx-myvoice" in fxjs and "type: 'checkbox'" in fxjs and "body.my_voice = $('kar-fx-myvoice').checked === true" in fxjs and "'kar-take-chosen'" in fxjs and "c.checked = false" in fxjs and "checked: " not in fxjs and "'checked'" not in fxjs and "dispatchEvent(new Event('kar-take-chosen'))" in kjs and ".kar-fx-own" in css,
      "G8 the page has the tick: it starts unticked, goes with every request as my_voice, and is unticked each time a take is chosen")
check(fxjs.count("ev.isTrusted") == 1 and "innerHTML" not in fxjs and "http://" not in fxjs and "https://" not in fxjs and "XMLHttpRequest" not in fxjs and "WebSocket" not in fxjs and "getUserMedia" not in fxjs and "fetch(path" in fxjs and "textContent" in fxjs,
      "G2 the control acts only on a press a person made, puts words in with textContent only, and contacts only this app")
check("if (!v.voicefx || $('kar-fx')) return;" in fxjs and "'/api/karaoke/voicefx'" in fxjs, "G3 the control builds itself only when the view holds a voice-effects part, and posts to the one route")
rules = re.findall(r"(?m)^(\.kar-fx[^{]*)\{([^}]*)\}", css)
bare = [sel for sel, body in rules if re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", re.sub(r"var\([^)]*\)", "", body))]
check(len(rules) >= 5 and not bare and any("var(--s4" in body and "var(--radius" in body and "var(--line" in body for sel, body in rules) and css.count("@import") == 1 and css.startswith('@import url("/maker.css");'),
      "G4 the control's styles use only the house tokens (any colour is only the fallback inside var()), and the house style is still loaded first")
check("min-height: 44px" in css[css.find(".kar-fx select"):] and "[hidden]" in css[css.find(".kar-fx [hidden]"):], "G5 the control's choice box is at least 44 px tall and hidden parts stay hidden")
check(all(p.read_bytes().isascii() for p in (tools / "maker_karaoke_voicefx.py", tools / "maker-karaoke" / "voicefx.js", tools / "maker-karaoke" / "karaoke.css", Path(__file__))), "G6 the new module, script, styles and this test are ASCII only")
check(not re.search(r"^\s*(import|from)\s+(urllib|http|socket|requests|ssl|ftplib|smtplib|subprocess)", src, re.M) and src.count(".apply(") == 1 and not re.search(r"open\([^)]*['\"][wa]b?['\"]|write_bytes|write_text", src),
      "G7 the module imports no network library and starts no process, calls the engine in exactly one place, and writes no file itself (the engine writes the one new file)")

# ---------------------------------------------------------------------------------------------- H  the REAL engine on INVENTED sounds (needs RYAGRAM_VOICEFX_ENGINE)
eng = ENGINE_ENV0
if not eng or not (Path(eng).joinpath(*VFX.ENGINE_FILE)).is_file():
    print("  SKIPPED H1-H3 the real-engine checks (set RYAGRAM_VOICEFX_ENGINE to a read-only copy holding ryagram/local/voice_fx.py): NOT RUN, not a pass")
else:
    _os0.environ[VFX.ENV_ENGINE] = eng       # the adapter finds the engine the way the app does: from this variable
    y = sung()
    rt = T / "invented take.wav"
    write_wav(rt, y)
    h0 = sha(rt)
    made = {}
    for eid in ("echo", "chipmunk", "deep", "tune"):
        r_, e_ = attempt(RUNFX, str(rt), eid)
        made[eid] = (r_, e_)
    def dur(p):
        with wave.open(str(p), "rb") as w:
            return w.getnframes() / w.getframerate(), w.getnchannels(), w.getsampwidth()
    oks = all(made[e][1] is None and (T / made[e][0]["file"]).is_file() for e in made)
    check(oks, "H1 the real engine makes a new wav for echo, chipmunk, deep and Tune it from an invented sung take (%s)" % {e: made[e][1] for e in made if made[e][1]})
    if oks:
        d_in = len(y) / 22050.0
        d = {e: dur(T / made[e][0]["file"]) for e in made}
        check(d["echo"][0] > d_in + 0.2 and abs(d["chipmunk"][0] - d_in) < 0.05 and abs(d["deep"][0] - d_in) < 0.05 and abs(d["tune"][0] - d_in) < 0.05 and all(x[1:] == (1, 2) for x in d.values()),
              "H2 echo is longer than the take; the pitch effects keep its length; every result is a 16-bit mono wav")
        check(sha(rt) == h0 and json.dumps(made["echo"][0]).count(str(T)) == 0 and "network" not in json.dumps(made), "H3 the invented take is unchanged, and the answers hold words and file names only")
    words_only = T / "words only.wav"
    words_only.write_bytes(b"just some words, not sound")
    _, e_ = attempt(RUNFX, str(words_only), "echo")
    check(e_ == VFX.W_NEED_WAV, "H4 a file named .wav that is not a wav is refused in the app's own words by the real engine's check (%s)" % e_)
    _, e6_ = attempt(RUNFX, str(make_take("header only.wav")), "echo")
    check(e6_ == VFX.W_FAILED and not list(T.glob("header only - *")), "H6 a wav header with nothing behind it makes the real engine RAISE (a gap in the engine: it promises never to); the adapter turns it into the plain failure sentence and leaves no file")
    noisy = T / "noise only.wav"
    write_wav(noisy, 0.05 * np.random.RandomState(1).standard_normal(22050 * 2))
    _, e_ = attempt(RUNFX, str(noisy), "tune")
    check(e_ == VFX.W_NO_VOICE, "H5 tuning invented noise is refused in words: no steady singing voice (%s)" % e_)
    silent = T / "silent.wav"
    write_wav(silent, np.zeros(22050 * 2))
    _, e_ = attempt(RUNFX, str(silent), "tune")
    check(e_ == VFX.W_SILENT and not list(T.glob("silent - *")), "H7 a silent take is refused in words before the engine, and no file is left (%s)" % e_)

tmp.cleanup()
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
