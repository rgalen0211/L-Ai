"""Karaoke VOICE EFFECTS (Beta, FACES 12-09): the hookup of ENGINE's request entry voice_fx_request (ENGINE commit 477ecc82) into the Karaoke page, behind its OWN switch that is OFF by default.
What is proven here: the switch (off = no route, no control view, no script), the one adapter, plain-words-only answers (no engine sentence, no path), the new file written next to the recording and
never over anything, every refusal in the app's own words, and the page script and styles. The engine itself is a STUB in most checks; the checks that run the REAL engine need
RYAGRAM_VOICEFX_ENGINE (a read-only copy of a checkout holding ryagram/local/voice_fx_request.py, ENGINE 477ecc82 or later) and say SKIPPED when it is not set. NOTHING here is real singing and no real microphone recording:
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
import os  # noqa: E402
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


LIST_ANSWER = {"schema": VFX.ANSWER_SCHEMA, "ok": True, "what": "list", "warnings": [], "network_attempts": 0, "summary": "Five voice effects.", "effects": []}
_NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_ST = {"pitch_correct": [("key", "C", _NOTES, None, "the key of your song"), ("scale", "major", ["major", "minor", "chromatic"], None, "which notes of the key count"),
                         ("strength", 0.8, 0.0, 1.0, "how far each note is pulled onto the key"), ("speed_ms", 30.0, 0.0, 400.0, "how fast the pull happens")],
       "reverb": [("room", 0.5, 0.0, 1.0, "room size"), ("wet", 0.3, 0.0, 1.0, "how loud the effect is")],
       "echo": [("delay_ms", 300.0, 50.0, 1000.0, "time between repeats"), ("feedback", 0.35, 0.0, 0.8, "how much each repeat feeds the next"), ("wet", 0.4, 0.0, 1.0, "how loud the repeats are")],
       "chipmunk": [("semitones", 5.0, 1.0, 12.0, "how many notes higher")], "deep": [("semitones", 5.0, 1.0, 12.0, "how many notes lower")]}
for _n, _l in _ST.items():
    LIST_ANSWER["effects"].append({"name": _n, "label": _n, "what": "x", "settings": [
        ({"name": a, "kind": "choice", "default": b, "choices": list(c), "means": e} if isinstance(c, list) else {"name": a, "kind": "number", "default": b, "min": c, "max": d, "means": e}) for a, b, c, d, e in _l]})
DEFAULTS = {e["name"]: {x["name"]: x["default"] for x in e["settings"]} for e in LIST_ANSWER["effects"]}


class Fake:
    """a stand-in for ENGINE's request entry (voice_fx_request): the same door (run), the same answer shape, and the same rule that the out file may not be in the take's folder.
    It writes a tiny file where it is told and records every apply request"""
    REQUEST_SCHEMA = VFX.REQUEST_SCHEMA
    ANSWER_SCHEMA = VFX.ANSWER_SCHEMA

    def __init__(self, answer=None, boom=None, list_answer=None):
        self.calls = []
        self.answer = answer
        self.boom = boom
        self.list_answer = list_answer

    def run(self, req):
        if req.get("what") == "list":
            return dict(self.list_answer if self.list_answer is not None else LIST_ANSWER)
        self.calls.append(dict(req))
        if self.boom:
            raise self.boom
        t_dir, o_dir = Path(req["take"]).resolve().parent, Path(req["out"]).resolve().parent
        if o_dir == t_dir or t_dir in o_dir.parents:
            return refusal("Save the new recording in a different folder from the take, so the take is never in the way. Nothing was read.")
        if self.answer is not None:
            return dict(self.answer)
        with open(req["out"], "xb") as f:
            f.write(b"RIFFfake")
        used = dict(DEFAULTS[req["effect"]])
        used.update(req.get("settings") or {})
        return {"schema": self.ANSWER_SCHEMA, "ok": True, "what": "apply", "effect": req["effect"], "settings": used, "out": Path(req["out"]).name, "warnings": [], "network_attempts": 0}


class FakeW(Fake):
    def run(self, req):
        if req.get("what") == "list":
            return super().run(req)
        Path(req["out"]).write_bytes(b"RIFFfake")
        return {"schema": self.ANSWER_SCHEMA, "ok": True, "what": "apply", "warnings": ["The effect would have been too loud, so the whole recording was turned down a little.", "ENGINE SENTENCE"], "out": "C:/secret/folder/x.wav"}


def refusal(text):
    return {"schema": VFX.ANSWER_SCHEMA, "ok": False, "what": "apply", "error": text, "warnings": [text], "summary": text, "network_attempts": 0}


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
vsvc = VFX.VoiceFx(lambda: None, loader=lambda folder: Fake())
v = vsvc.view()
tune_set = v["effects"][0]["settings"]
check([e["id"] for e in v["effects"]] == ["tune", "echo", "reverb", "chipmunk", "deep"] and "unavailable" not in v and v["effects"][0]["label"] == "Tune it", "B1 the view offers the five effects, each with its own settings drawn from the engine's list answer")
check([x["name"] for x in tune_set] == ["key", "scale", "strength", "speed_ms"] and tune_set[0]["kind"] == "choice" and len(tune_set[0]["choices"]) == 12 and tune_set[0]["default"] == "C"
      and [c["label"] for c in tune_set[1]["choices"]] == ["Major", "Minor", "Any note"] and tune_set[2]["kind"] == "number" and (tune_set[2]["min"], tune_set[2]["max"], tune_set[2]["default"]) == (0.0, 1.0, 0.8)
      and tune_set[2]["note"] == "From 0 to 1. Starting value 0.8." and [x["name"] for x in v["effects"][1]["settings"]] == ["delay_ms", "feedback", "wet"] and [x["name"] for x in v["effects"][3]["settings"]] == ["semitones"],
      "B4 Tune it keeps its key and scale as choices and adds strength and speed as numbers with their range and starting value; echo has delay, feedback and wet; chipmunk has one setting")
words = [getattr(VFX, n) for n in dir(VFX) if n.startswith("W_") and isinstance(getattr(VFX, n), str)] + [e["label"] for e in v["effects"]] + list(VFX.SCALES.values()) + list(VFX.SETTING_LABELS.values()) \
    + [VFX.w_done("a.wav"), VFX.w_range_note(0, 1, 0.8), VFX.w_bad_number("Wet", 0, 1), VFX.w_used(["Key D"])] + [x["note"] for e in v["effects"] for x in e["settings"]]
check(all(w.isascii() and "!" not in w and not re.search(r":[/\\]", w) and "Ryan" not in w for w in words), "B2 every fixed sentence is plain ASCII, with no exclamation mark, no path and no name")
check(json.dumps(v).isascii(), "B3 the view is plain ASCII")
_vn = VFX.VoiceFx(lambda: None, loader=lambda folder: (_ for _ in ()).throw(VFX.Refused(VFX.W_NOT_HERE))).view()
_vo = VFX.VoiceFx(lambda: None, loader=lambda folder: Fake(list_answer={"ok": True, "effects": [{"name": "echo", "settings": []}]})).view()
check(_vn["effects"] == [] and _vn["unavailable"] == VFX.W_NOT_HERE and _vo["effects"] == [] and _vo["unavailable"] == VFX.W_OLD, "B5 with no engine the view has no effects and says 'not installed'; an engine whose list lacks the settings says 'older version'")
odd_list = Fake(list_answer=dict(LIST_ANSWER, effects=[dict(e, settings=[dict(x, means="C:\\secret\\x") if x["name"] == "wet" else x for x in e["settings"]]) for e in LIST_ANSWER["effects"]]))
_vm = VFX.VoiceFx(lambda: None, loader=lambda folder: odd_list).view()
check(all(x["means"] == "" for e in _vm["effects"] for x in e["settings"] if x["name"] == "wet") and "secret" not in json.dumps(_vm), "B6 an engine text that holds a path is not passed to the page")

# ---------------------------------------------------------------------------------------------- C  the one adapter, with a stand-in engine
take = make_take()
before = sha(take)
fk = Fake()
loader = lambda folder: fk                                                      # noqa: E731
res, err = attempt(RUNFX, str(take), "echo", folder="ENGINE", loader=loader)
out1 = T / "my take - echo.wav"
check(err is None and res == {"words": [VFX.w_done("my take - echo.wav"), "Settings used: Time between repeats (thousandths of a second) 300, Length of the trail 0.35, Loudness of the effect 0.4.", VFX.W_TAIL], "file": "my take - echo.wav"} and out1.is_file(),
      "C1 echo: the engine is called once, a new file lands next to the recording, the answer is the done sentence, the settings really used, and a file name")
c0 = fk.calls[0] if fk.calls else {}
check(len(fk.calls) == 1 and c0.get("what") == "apply" and c0.get("schema") == VFX.REQUEST_SCHEMA and c0.get("take") == str(take) and c0.get("effect") == "echo" and c0.get("settings") == {} and c0.get("my_voice") is True
      and set(c0) == {"schema", "what", "take", "effect", "settings", "out", "my_voice"} and str(c0.get("out", "")).endswith(".wav") and Path(c0["out"]).parent != T and T not in Path(c0["out"]).parents and not Path(c0["out"]).parent.exists(),
      "C2 the engine got what apply with the recording, its own effect name, the settings, my_voice true, and a staging out file OUTSIDE the recording's folder (the entry refuses the same folder); the staging folder is gone afterwards")
check(sha(take) == before and not list(T.glob("*.part*")), "C3 the recording itself is byte for byte unchanged, and no temporary file is left next to it")
res2, err2 = attempt(RUNFX, str(take), "echo", folder="ENGINE", loader=loader)
check(err2 is None and res2["file"] == "my take - echo (2).wav" and (T / "my take - echo (2).wav").is_file() and out1.is_file(), "C4 a second copy with the same effect gets a (2) name; the first is not touched")
names = {}
for eid in ("tune", "reverb", "chipmunk", "deep"):
    fk2 = Fake()
    r_, e_ = attempt(RUNFX, str(take), eid, folder="ENGINE", loader=lambda f, fk2=fk2: fk2)
    names[eid] = (fk2.calls[0]["effect"] if fk2.calls else None, r_["file"] if r_ else e_)
check(names == {"tune": ("pitch_correct", "my take - tuned.wav"), "reverb": ("reverb", "my take - reverb.wav"), "chipmunk": ("chipmunk", "my take - chipmunk.wav"), "deep": ("deep", "my take - deep.wav")}, "C5 every effect id maps to the engine's effect and its own file name")
fk3 = Fake()
r_, e_ = attempt(RUNFX, str(take), "tune", settings={"key": "G", "scale": "minor", "strength": 1, "speed_ms": 10}, folder="ENGINE", loader=lambda f: fk3)
check(e_ is None and fk3.calls[0]["settings"] == {"key": "G", "scale": "minor", "strength": 1.0, "speed_ms": 10.0} and r_["words"][0] == VFX.w_done("my take - tuned (2).wav")
      and r_["words"][1] == "Settings used: Key of the song G, Scale Minor, Strength 1, Speed (thousandths of a second) 10.", "C6 Tune it passes the chosen key, scale, strength and speed, and the answer says the settings the engine really used")
fk3b = Fake()
r_, e_ = attempt(RUNFX, str(take), "tune", settings={"key": "D"}, folder="ENGINE", loader=lambda f: fk3b)
check(e_ is None and fk3b.calls[0]["settings"] == {"key": "D"}, "C6b only the settings the person gave are sent; the engine fills the rest with its starting values")
W = "Loudness of the effect"
bad = [attempt(RUNFX, str(take), "tune", settings={"key": "H"}, folder="E", loader=lambda f: fk3)[1], attempt(RUNFX, str(take), "tune", settings={"scale": "dorian"}, folder="E", loader=lambda f: fk3)[1],
       attempt(RUNFX, str(take), "echo", settings={"key": "C"}, folder="E", loader=lambda f: fk3)[1], attempt(RUNFX, str(take), "wobble", folder="E", loader=lambda f: fk3)[1],
       attempt(RUNFX, str(take), "reverb", settings={"wet": 2}, folder="E", loader=lambda f: fk3)[1], attempt(RUNFX, str(take), "reverb", settings={"wet": "loud"}, folder="E", loader=lambda f: fk3)[1],
       attempt(RUNFX, str(take), "reverb", settings={"wet": True}, folder="E", loader=lambda f: fk3)[1], attempt(RUNFX, str(take), "reverb", settings={"wet": float("nan")}, folder="E", loader=lambda f: fk3)[1],
       attempt(RUNFX, str(take), "reverb", settings=["wet"], folder="E", loader=lambda f: fk3)[1], attempt(RUNFX, str(take), "tune", settings={"key": 3}, folder="E", loader=lambda f: fk3)[1]]
check(bad == [VFX.W_BAD_CHOICE, VFX.W_BAD_CHOICE, VFX.W_BAD, VFX.W_NEED_EFFECT, VFX.w_bad_number(W, 0, 1), VFX.w_bad_number(W, 0, 1), VFX.w_bad_number(W, 0, 1), VFX.w_bad_number(W, 0, 1), VFX.W_BAD, VFX.W_BAD_CHOICE] and len(fk3.calls) == 1,
      "C7 an unknown choice, a setting the effect does not have, an unknown effect, a number out of range or not a number, or a wrong type is refused in the app's own words before the engine")
fk4 = Fake()
mp3 = T / "song.mp3"
mp3.write_bytes(b"x")
gone = T / "gone.wav"
_, e_mp3 = attempt(RUNFX, str(mp3), "echo", folder="E", loader=lambda f: fk4)
_, e_gone = attempt(RUNFX, str(gone), "echo", folder="E", loader=lambda f: fk4)
check(e_mp3 == VFX.W_NEED_WAV and e_gone == VFX.W_CANT_OPEN and fk4.calls == [], "C8 a recording that is not a wav, or is gone, is refused in words and the engine is never called")
t2 = make_take("loud.wav")
fk5 = Fake(answer={"schema": VFX.ANSWER_SCHEMA, "ok": True, "what": "apply", "effect": "deep", "settings": {}, "warnings": ["ENGINE SENTENCE"], "out": "x.wav"})
r_, e_ = attempt(RUNFX, str(t2), "deep", folder="E", loader=lambda f: fk5)
check(e_ is not None and e_ == VFX.W_FAILED and not list(T.glob("loud - deep*")), "C9 an answer that says ok but whose file is not there is a plain failure, never a success")
r_, e_ = attempt(RUNFX, str(t2), "deep", folder="E", loader=lambda f: FakeW())
check(e_ is None and r_["words"] == [VFX.w_done("loud - deep.wav"), VFX.W_TURNED_DOWN] and "ENGINE" not in json.dumps(r_) and "secret" not in json.dumps(r_), "C10 a turned-down take says so in the app's own words; the engine's warning text and its out field are never passed on")

# ---------------------------------------------------------------------------------------------- D  every engine refusal in the app's own words
R = {"Choose a WAV recording (a .wav file) for the take. Nothing was changed.": VFX.W_NEED_WAV,
     "The recording could not be found. Nothing was changed.": VFX.W_CANT_OPEN,
     "C:\\private\\x.wav could not be found. Nothing was changed.": VFX.W_CANT_OPEN,
     "x.wav is too big for voice effects (over 200 MB). Nothing was changed.": VFX.W_TOO_LONG,
     "The recording is not one this tool reads. It reads 16-bit WAV files, mono or stereo (24-bit and float WAVs are not read). Nothing was changed.": VFX.W_NEED_WAV,
     "The recording is not a WAV recording this tool can read. It reads 16-bit WAV files, mono or stereo (24-bit and float WAVs are not read). Nothing was changed.": VFX.W_NEED_WAV,
     "x.wav is a compressed WAV; save it as plain 16-bit WAV. Nothing was changed.": VFX.W_NEED_WAV,
     "The recording has a sample rate this tool does not handle (8000 to 48000 Hz only). Nothing was changed.": VFX.W_BAD_RATE,
     "The recording is too short for an effect (under 0.2 seconds). Nothing was changed.": VFX.W_TOO_SHORT,
     "The recording is longer than 10 minutes, which is too long for a voice effect. Nothing was changed.": VFX.W_TOO_LONG,
     "The recording is silent, so there is nothing to change. Nothing was made.": VFX.W_SILENT,
     "Tick that the voice is yours, or that you have the right to change it. Nothing was read.": VFX.W_NEED_VOICE,
     "The setting wet must be between 0 and 1. Nothing was changed.": VFX.W_SETTING,
     "That effect has no setting called zzz. Its settings are: wet. Nothing was read.": VFX.W_SETTING,
     "A recording with that name already exists, so nothing was made. Choose a new name; nothing is overwritten.": VFX.W_NO_SAVE,
     "Save the new recording in a different folder from the take, so the take is never in the way. Nothing was read.": VFX.W_NO_SAVE,
     "The folder for the new recording is not there. Nothing was read.": VFX.W_NO_SAVE,
     "x.wav is already there. Choose a new name; nothing is overwritten.": VFX.W_NO_NAME,
     "No steady singing voice was found in this recording, so there is nothing to tune. Nothing was made.": VFX.W_NO_VOICE,
     "The recording is too short to find a voice in. Nothing was made.": VFX.W_TOO_SHORT,
     "That effect took too long on this computer, so it was stopped. Nothing was made.": VFX.W_SLOW,
     "This computer ran short of memory for that recording. Nothing was made.": VFX.W_MEMORY,
     "The result could not be saved on this computer. Nothing was made.": VFX.W_NO_SAVE,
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
def entry_text(extra="", list_answer=None, schemas=True):
    la = LIST_ANSWER if list_answer is None else list_answer
    head = ('REQUEST_SCHEMA = "ryagram.voicefx-request/0"\nANSWER_SCHEMA = "ryagram.voicefx-answer/0"\n' if schemas else 'REQUEST_SCHEMA = "something.else/0"\nANSWER_SCHEMA = "something.else/1"\n')
    return head + extra + "import json\nLIST = json.loads(%r)\ndef run(req):\n    return LIST if req.get('what') == 'list' else {'ok': False}\n" % json.dumps(la)
def engine_dir_with(sub, text, name="voice_fx_request.py", extra_files=None):
    d = T / sub / "ryagram" / "local"
    d.mkdir(parents=True)
    (d / name).write_text(text, encoding="ascii")
    for n, t in (extra_files or {}).items():
        (d / n).write_text(t, encoding="ascii")
    return str(T / sub)
_, e_ = attempt(VFX.load_engine, None)
_, e2_ = attempt(VFX.load_engine, str(T / "no-engine-here"))
odd_dir = engine_dir_with("odd", entry_text(schemas=False))
_, e3_ = attempt(VFX.load_engine, odd_dir)
check(e_ == VFX.W_NOT_HERE and e2_ == VFX.W_NOT_HERE and e3_ == VFX.W_OLD, "E1 no engine folder or an empty one is 'not installed' in words; an entry with the wrong schema is the 'older version' sentence")
good_dir = engine_dir_with("good", entry_text("from . import neighbour\n"), extra_files={"neighbour.py": "X = 1\n"})
m_ = VFX.load_engine(good_dir)
check(m_.run({"what": "list"}) == LIST_ANSWER and VFX.load_engine(good_dir) is m_ and m_.neighbour.X == 1, "E2 an entry file with the right schemas is loaded from the named folder by its path, once, and can read its neighbour files like the real one does")
_os0.environ[VFX.ENV_ENGINE] = "SOME-FOLDER"
check(VFX.engine_dir() == "SOME-FOLDER", "E3 the engine folder is read from RYAGRAM_VOICEFX_ENGINE")
_os0.environ.pop(VFX.ENV_ENGINE, None)
src = (ROOT / "tools" / "maker_karaoke_voicefx.py").read_text(encoding="utf-8")
check(not re.search(r"[A-Za-z]:[\\/]|Ryagram-scratch|/Users/", src), "E4 the module names no fixed drive, scratch or user folder")

# ---------------------------------------------------------------------------------------------- F  the service and the doors
box = {"take": None}
calls = []
fx = VFX.VoiceFx(lambda: box["take"], runner=lambda take, eid, settings, my_voice=None: (calls.append((take, eid, settings, my_voice)) or {"words": ["Done."], "file": "a.wav"}))
_, e_ = attempt(fx.make, {"effect": "echo", "my_voice": True})
check(e_ == VFX.W_NEED_TAKE and calls == [], "F1 no recording chosen: the sentence says so and nothing runs")
box["take"] = "SOME-TAKE.wav"
r_, e_ = attempt(fx.make, {"effect": "tune", "settings": {"key": "D", "scale": "major"}, "my_voice": True})
check(e_ is None and r_ == {"result": {"words": ["Done."], "file": "a.wav"}} and calls == [("SOME-TAKE.wav", "tune", {"key": "D", "scale": "major"}, True)], "F2 the chosen recording and the page's settings go to the one adapter; the answer is words and a file name")
bodies = [{}, {"effect": "echo", "path": "x"}, {"effect": 5}, {"effect": "tune", "key": "D"}, {"effect": "echo", "settings": 5}, [], "x"]
check(all(attempt(fx.make, b)[1] == VFX.W_BAD for b in bodies), "F3 an empty body, an extra key (also the old key and scale), or a wrong type is refused ('Bad request.')")
gate = threading.Event()
go = threading.Event()


def slow(take, eid, settings, my_voice=None):
    go.set()
    gate.wait(5)
    return {"words": ["Done."], "file": "a.wav"}


fx2 = VFX.VoiceFx(lambda: "T.wav", runner=slow, loader=lambda f: Fake())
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
KM._FX["s"] = (VFX, VFX.VoiceFx(lambda: svc.chosen("take"), runner=lambda take, eid, settings, my_voice=None: {"words": ["Done. " + eid], "file": "door take - " + eid + ".wav"}, loader=lambda f: Fake()))
KM._FLAG["on"] = True
KM._FX_SWITCH["on"] = True
sent.clear()
KM.post("/api/karaoke/voicefx", {"effect": "echo", "my_voice": True}, j)
svc.choose("take")
KM.post("/api/karaoke/voicefx", {"effect": "echo", "my_voice": True}, j)
KM.post("/api/karaoke/voicefx", {"effect": "echo", "my_voice": True, "zzz": 1}, j)
check(sent == [(400, {"error": VFX.W_NEED_TAKE}), (200, {"result": {"words": ["Done. echo"], "file": "door take - echo.wav"}}), (400, {"error": VFX.W_BAD})] and str(T) not in json.dumps(sent), "F6 through the Karaoke doors: a refusal is a 400 with the sentence, a success is a 200 with words and a file name, and no folder path appears")
check(json.dumps(svc.view()).count(str(T)) == 0 and svc.view()["voicefx"]["effects"][0]["id"] == "tune", "F7 the Karaoke view still holds names only, never a path, and its voice-effects part carries the effects drawn from the engine's list")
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
outs2 = [attempt(fxc.make, b)[1] for b in ({"effect": "echo"}, {"effect": "echo", "my_voice": False}, {"effect": "echo", "my_voice": "true"}, {"effect": "echo", "my_voice": 1}, {"effect": "tune", "settings": {"key": "C"}, "my_voice": None})]
check(outs2 == [VFX.W_NEED_VOICE] * 5 and fxc.view()["busy"] is False, "I2 the service refuses a request without my_voice true before the take is looked at or anything runs")
got_kw = []
fxd = VFX.VoiceFx(lambda: str(tk), runner=lambda take, eid, settings, my_voice=None: (got_kw.append(my_voice) or {"words": ["Done."], "file": "a.wav"}), loader=lambda f: Fake())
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
class FakeNamed(Fake):
    def run(self, req):
        if req.get("what") == "list":
            return super().run(req)
        return refusal("%s: could not be saved (%s)." % (req["out"], Path(req["out"]).name))
_, e_ = attempt(RUNFX, str(tj), "echo", folder="E", loader=lambda f: FakeNamed())
check(e_ == VFX.W_NO_SAVE, "J2 the engine's text with the full staging path and name in it is read with those taken out")
check(VFX.without_names("C:\\a b\\x y.wav is too short", ["C:\\a b\\x y.wav", "x y.wav"]).strip() == "is too short" and VFX.without_names("C:/a b/x y.wav is long", ["C:\\a b\\x y.wav"]).strip() == "is long", "J3 without_names removes a path in either slash style and a bare name, spaces and all")

# ---------------------------------------------------------------------------------------------- K  an older engine is told apart from a missing one
old1 = engine_dir_with("old1", 'REQUEST_SCHEMA = "ryagram.voicefx-request/0"\nANSWER_SCHEMA = "ryagram.voicefx-answer/0"\n')                                   # entry present, no run
no_settings = dict(LIST_ANSWER, effects=[{k: v for k, v in e.items() if k != "settings"} for e in LIST_ANSWER["effects"]])                                       # the entry as it was at 149eb7b3: a list without settings
old2 = engine_dir_with("old2", entry_text(list_answer=no_settings))
old3 = engine_dir_with("old3", entry_text(schemas=False))                                                                                                       # another schema
old4 = engine_dir_with("old4", entry_text(list_answer={"ok": False}))                                                                                           # the list is refused
old5 = engine_dir_with("old5", "x = 1\n", name="voice_fx.py")                                                                                                   # the older engine: voice_fx only, no request entry
old6 = engine_dir_with("old6", entry_text(list_answer=dict(LIST_ANSWER, effects=[dict(e, settings=[dict(x, kind="slider") for x in e["settings"]]) for e in LIST_ANSWER["effects"]])))   # a kind this app does not know
brk = engine_dir_with("brk", "def broken(:\n")
res_k = [attempt(VFX.load_engine, f)[1] for f in (old1, old2, old3, old4, old5, old6, brk, str(T / "nothing-here"))]
check(res_k == [VFX.W_OLD] * 6 + [VFX.W_NOT_HERE] * 2 and VFX.W_OLD != VFX.W_NOT_HERE and "older" in VFX.W_OLD and "not installed" in VFX.W_NOT_HERE and "not installed" not in VFX.W_OLD,
      "K1 an engine without the request entry, an entry with another schema, a list without settings or with an unknown kind says 'older version'; a missing or unloadable one says 'not installed'")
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
    def run(self, req):
        if req.get("what") == "list":
            return super().run(req)
        self.calls.append(req)
        write_wav(req["out"], self.amp * np.sin(2 * np.pi * 330.0 * np.arange(22050) / 22050.0))
        if self.also:
            Path(self.also).write_bytes(b"RIFFsomeone-else")
        return {"schema": self.ANSWER_SCHEMA, "ok": True, "what": "apply", "settings": {}, "warnings": []}
tl = tone_take("moved take.wav")
fl = FakeRealOut()
r_, e_ = attempt(RUNFX, str(tl), "chipmunk", folder="E", loader=lambda f: fl)
seen_out = Path(fl.calls[0]["out"])
check(e_ is None and (T / "moved take - chipmunk.wav").is_file() and not seen_out.exists() and not seen_out.parent.exists() and seen_out.parent != T and not list(T.glob("moved take*.part*")) and VFX.take_peak(str(T / "moved take - chipmunk.wav")) > 0.2,
      "L1 the engine writes into a staging folder, the finished file is copied next to the recording under a temporary name and moved to its real name, and no temporary file or staging folder is left")
fl2 = FakeRealOut(also=T / "moved take - echo.wav")
_, e_ = attempt(RUNFX, str(tl), "echo", folder="E", loader=lambda f: fl2)
check(e_ == VFX.W_NO_SAVE and not list(T.glob("moved take*.part*")) and (T / "moved take - echo.wav").read_bytes() == b"RIFFsomeone-else", "L2 if the real name got taken while the effect was made, nothing is overwritten, the temporary file is removed and the sentence says it could not be saved")
# L6 (r4) an unrelated file with exactly the temporary name is never replaced or removed
tp = tone_take("part take.wav")
unrelated = T / ("part take - echo.part%d.wav" % os.getpid())
unrelated.write_bytes(b"RIFFnot-made-by-the-app")
u_sha = sha(unrelated)
_, e_ = attempt(RUNFX, str(tp), "echo", folder="E", loader=lambda f: FakeRealOut())
check(e_ is None and (T / "part take - echo.wav").is_file() and unrelated.is_file() and sha(unrelated) == u_sha and VFX.take_peak(str(T / "part take - echo.wav")) > 0.2 and sorted(p.name for p in T.glob("part take*.part*")) == [unrelated.name],
      "L6 an unrelated file with exactly the temporary name stays byte for byte as it was, the effect still works under another temporary name, and no temporary file of the app is left")
unrelated2 = T / ("part take - echo (2).part%d.wav" % os.getpid())
unrelated2.write_bytes(b"RIFFalso-not-made-by-the-app")
u2_sha = sha(unrelated2)
_, e_ = attempt(RUNFX, str(tp), "echo", folder="E", loader=lambda f: FakeRealOut(also=T / "part take - echo (2).wav"))
check(e_ == VFX.W_NO_SAVE and (T / "part take - echo (2).wav").read_bytes() == b"RIFFsomeone-else" and unrelated2.is_file() and sha(unrelated2) == u2_sha and sorted(p.name for p in T.glob("part take*.part*")) == sorted([unrelated.name, unrelated2.name]),
      "L6b when the real name gets taken and an unrelated file has exactly the temporary name, only the app's own temporary file is removed: the unrelated file stays byte for byte")
def attempt_any(fn, *a, **k):
    try:
        return fn(*a, **k), None
    except Exception as e:  # noqa: BLE001
        return None, "%s: %s" % (type(e).__name__, e)
# L7 (r4) a staging folder that cannot be removed: retried a few times, never raises, the staged file is still removed
_real_rmdir, _stage_seen = VFX.os.rmdir, []
def _flaky(n_fail):
    left = [n_fail]
    def f(p, *a, **k):
        _stage_seen.append(p)
        if left[0] > 0:
            left[0] -= 1
            raise PermissionError("in use")
        return _real_rmdir(p, *a, **k)
    return f
VFX.CLEAN_WAIT = 0
try:
    VFX.os.rmdir = _flaky(2)
    fr = FakeRealOut()
    _, e_ = attempt_any(RUNFX, str(tp), "deep", folder="E", loader=lambda f: fr)
    st1 = Path(fr.calls[0]["out"]).parent
    check(e_ is None and (T / "part take - deep.wav").is_file() and not st1.exists() and len(_stage_seen) == 3, "L7 a staging folder that fails to go twice is removed on a later try (%d tries)" % len(_stage_seen))
    VFX.os.rmdir = _flaky(10 ** 6)
    _stage_seen.clear()
    fr2 = FakeRealOut()
    _, e_ = attempt_any(RUNFX, str(tp), "chipmunk", folder="E", loader=lambda f: fr2)
    st2 = Path(fr2.calls[0]["out"]).parent
    check(e_ is None and (T / "part take - chipmunk.wav").is_file() and st2.is_dir() and not (st2 / "effect.wav").exists() and 1 < len(_stage_seen) <= 5,
          "L8 a staging folder that can never be removed: no error and no new words for the person, the staged file is gone, the tries are bounded (%d); an empty folder may remain" % len(_stage_seen))
finally:
    VFX.os.rmdir = _real_rmdir
    VFX.CLEAN_WAIT = 0.05
if locals().get("st2") is not None and st2.is_dir() and not list(st2.iterdir()):
    _real_rmdir(st2)                                                    # this check's own empty folder, removed by the check itself
class FakeHalf(Fake):
    def run(self, req):
        if req.get("what") == "list":
            return super().run(req)
        Path(req["out"]).write_bytes(b"RIFFhalf")
        raise RuntimeError("killed part way")
fh = FakeHalf()
_, e_ = attempt(RUNFX, str(tl), "deep", folder="E", loader=lambda f: fh)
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
fl5 = FakeRealOut()
tdir = T / "sub folder"
tdir.mkdir()
write_wav(tdir / "inner take.wav", 0.3 * np.sin(2 * np.pi * 220.0 * np.arange(22050) / 22050.0))
r_, e_ = attempt(RUNFX, str(tdir / "inner take.wav"), "echo", folder="E", loader=lambda f: fl5)
check(e_ is None and (tdir / "inner take - echo.wav").is_file() and not (T / "inner take - echo.wav").exists(), "L7 the copy lands next to the recording wherever the recording is, not in the staging folder or the top folder")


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
check("type: 'number'" in fxjs and "min: String(x.min)" in fxjs and "max: String(x.max)" in fxjs and "x.kind === 'choice'" in fxjs and "x.choices.forEach" in fxjs and "data-name" in fxjs and "'C#'" not in fxjs and "'tune'" not in fxjs and "'speed_ms'" not in fxjs and "body.settings = set" in fxjs and "x.note" in fxjs,
      "G9 the settings controls are drawn from the view (number boxes with range and starting value, choices as a list), with no setting or key written into the script")
check("if (!v.voicefx || $('kar-fx')) return;" in fxjs and "'/api/karaoke/voicefx'" in fxjs, "G3 the control builds itself only when the view holds a voice-effects part, and posts to the one route")
rules = re.findall(r"(?m)^(\.kar-fx[^{]*)\{([^}]*)\}", css)
bare = [sel for sel, body in rules if re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", re.sub(r"var\([^)]*\)", "", body))]
check(len(rules) >= 5 and not bare and any("var(--s4" in body and "var(--radius" in body and "var(--line" in body for sel, body in rules) and css.count("@import") == 1 and css.startswith('@import url("/maker.css");'),
      "G4 the control's styles use only the house tokens (any colour is only the fallback inside var()), and the house style is still loaded first")
check("min-height: 44px" in css[css.find(".kar-fx select"):] and 'input[type="number"]' in css[css.find(".kar-fx select"):] and "[hidden]" in css[css.find(".kar-fx [hidden]"):], "G5 the control's choice box is at least 44 px tall and hidden parts stay hidden")
check(all(p.read_bytes().isascii() for p in (tools / "maker_karaoke_voicefx.py", tools / "maker-karaoke" / "voicefx.js", tools / "maker-karaoke" / "karaoke.css", Path(__file__))), "G6 the new module, script, styles and this test are ASCII only")
check(not re.search(r"^\s*(import|from)\s+(urllib|http|socket|requests|ssl|ftplib|smtplib|subprocess)", src, re.M) and src.count("mod.run(") == 1 and src.count(".apply(") == 0 and src.count("shutil.copyfileobj(") == 1 and src.count("shutil.copyfile(") == 0 and not re.search(r"open\([^)]*['\"][wa]b?['\"]|write_bytes|write_text", src),
      "G7 the module imports no network library and starts no process, calls the engine's apply in exactly one place, and writes the one new file only by copying the engine's staged result")

# ---------------------------------------------------------------------------------------------- H  the REAL engine on INVENTED sounds (needs RYAGRAM_VOICEFX_ENGINE)
eng = ENGINE_ENV0
if not eng or not (Path(eng).joinpath(*VFX.ENGINE_FILE)).is_file():
    print("  SKIPPED H1-H12 the real-engine checks (set RYAGRAM_VOICEFX_ENGINE to a read-only copy holding ryagram/local/voice_fx_request.py): NOT RUN, not a pass")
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
    check(oks, "H1 the real engine makes a new wav for echo, chipmunk, deep and Tune it from an invented sung take, found by its entry file (%s)" % {e: made[e][1] for e in made if made[e][1]})
    if oks:
        d_in = len(y) / 22050.0
        d = {e: dur(T / made[e][0]["file"]) for e in made}
        check(d["echo"][0] > d_in + 0.2 and abs(d["chipmunk"][0] - d_in) < 0.05 and abs(d["deep"][0] - d_in) < 0.05 and abs(d["tune"][0] - d_in) < 0.05 and all(x[1:] == (1, 2) for x in d.values()),
              "H2 echo is longer than the take; the pitch effects keep its length; every result is a 16-bit mono wav")
        check(sha(rt) == h0 and json.dumps(made["echo"][0]).count(str(T)) == 0 and "network" not in json.dumps(made), "H3 the invented take is unchanged, and the answers hold words and file names only")
        check(sorted(p.name for p in T.glob("invented take*")) == sorted(["invented take.wav", "invented take - echo.wav", "invented take - chipmunk.wav", "invented take - deep.wav", "invented take - tuned.wav"]),
              "H3b the new files sit next to the take under the app's own names, and nothing else (no temporary file) is left there")
    words_only = T / "words only.wav"
    words_only.write_bytes(b"just some words, not sound")
    _, e_ = attempt(RUNFX, str(words_only), "echo")
    check(e_ == VFX.W_NEED_WAV, "H4 a file named .wav that is not a wav is refused in the app's own words by the real engine's check (%s)" % e_)
    _, e6_ = attempt(RUNFX, str(make_take("header only.wav")), "echo")
    check(e6_ == VFX.W_FAILED and not list(T.glob("header only - *")), "H6 a wav header with nothing behind it makes the real entry RAISE a RuntimeError (the same gap as in voice_fx: ENGINE 477ecc82 catches only wave.Error and EOFError); the adapter turns it into the plain failure sentence and leaves no file (%s)" % e6_)
    noisy = T / "noise only.wav"
    write_wav(noisy, 0.05 * np.random.RandomState(1).standard_normal(22050 * 2))
    _, e_ = attempt(RUNFX, str(noisy), "tune")
    check(e_ == VFX.W_NO_VOICE, "H5 tuning invented noise is refused in words: no steady singing voice (%s)" % e_)
    silent = T / "silent.wav"
    write_wav(silent, np.zeros(22050 * 2))
    _, e_ = attempt(RUNFX, str(silent), "tune")
    check(e_ == VFX.W_SILENT and not list(T.glob("silent - *")), "H7 a silent take is refused in words before the engine, and no file is left (%s)" % e_)
    # the page's list: drawn from the real entry
    rv = VFX.VoiceFx(lambda: None).view()
    rset = {e["id"]: [x["name"] for x in e["settings"]] for e in rv["effects"]}
    check(rset == {"tune": ["key", "scale", "strength", "speed_ms"], "echo": ["delay_ms", "feedback", "wet"], "reverb": ["room", "wet"], "chipmunk": ["semitones"], "deep": ["semitones"]} and "unavailable" not in rv
          and [c["id"] for c in rv["effects"][0]["settings"][0]["choices"]] == ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"] and all(x["means"] and (x["note"] or x["kind"] == "choice") for e in rv["effects"] for x in e["settings"]) and json.dumps(rv).isascii(),
          "H8 the real entry's list answer gives the page every effect with all its settings (names, choices, ranges, starting values, meanings)")
    # settings through the real entry: the answer says what was really used
    r_, e_ = attempt(RUNFX, str(rt), "tune", settings={"key": "C", "scale": "major", "strength": 1.0, "speed_ms": 5})
    check(e_ is None and r_["words"][1] == "Settings used: Key of the song C, Scale Major, Strength 1, Speed (thousandths of a second) 5." and r_["file"] == "invented take - tuned (2).wav", "H9 Tune it with its own settings through the real entry: the settings really used are said in words (%s)" % (e_ or r_["words"][1]))
    r_, e_ = attempt(RUNFX, str(rt), "echo", settings={"delay_ms": 120, "feedback": 0.2, "wet": 0.5})
    check(e_ is None and r_["words"][1].startswith("Settings used: Time between repeats (thousandths of a second) 120,"), "H10 echo with its own delay, feedback and wet through the real entry (%s)" % (e_ or r_["words"][1]))
    _, e_ = attempt(RUNFX, str(rt), "chipmunk", settings={"semitones": 40})
    check(e_ == VFX.w_bad_number("Notes", 1, 12) and not list(T.glob("invented take - chipmunk (2)*")), "H11 a setting out of the list's range is refused in the app's own words before the real entry")
    # no file name in any sentence the person reads, even when the take's name holds a refusal word
    tn = T / "too short demo.wav"
    tn.write_bytes(b"not a wav at all")
    _, e_ = attempt(RUNFX, str(tn), "echo")
    check(e_ == VFX.W_NEED_WAV and "demo" not in e_, "H12 a take named 'too short demo.wav' that is not a wav is told it is not a wav, not that it is too short (%s)" % e_)
    # the real entry does refuse an out file in the take's own folder: this is why the app stages (proved against the real entry, not the stand-in)
    _mod = VFX.load_engine(eng)
    _ans = _mod.run({"what": "apply", "take": str(rt), "effect": "echo", "out": str(T / "direct echo.wav"), "my_voice": True})
    check(_ans["ok"] is False and "different folder" in _ans["error"] and not (T / "direct echo.wav").exists(), "H13 the real entry refuses an out file in the take's own folder, so the app stages the result in a folder of its own and moves it (%s)" % _ans.get("error"))

tmp.cleanup()
print("RESULT: " + ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
