"""Karaoke VOICE EFFECTS (BETA, Ryan-only first; FACES 12-09): add an effect to a recording and save the result as a NEW file next to it.
Standard library plus numpy (the engine's voice_fx module needs nothing else). Behind its OWN switch (the maker flag --karaoke-voicefx or RYAGRAM_MAKER_KARAOKE_VOICEFX=1), and only while
the Karaoke switch is on too. With the switch off no route exists, the control does not show, and the script of the control is not served.

THE EFFECTS (the engine's ryagram.local.voice_fx, ENGINE R13, commit f9721b3c): tune it (autotune to a key and scale), echo, room reverb, chipmunk, deep voice. All on this computer; no network,
no download, no paid service.

THE HOOKUP. run_effect() below is the ONE place the engine is called, in this process (the engine function is plain numpy and bounded by a time limit; there is no command line for it). The engine's
file is loaded from a folder named by RYAGRAM_VOICEFX_ENGINE (an engine checkout or a read-only copy of one), or else the maker's own engine folder; never a fixed path. The answer the page gets is
words only: this module builds every sentence itself. The engine's own sentences and fields (they hold file names) are never passed on; an engine refusal is turned into one of the app's own sentences.

WHAT IT WRITES. One new .wav next to the chosen recording, named like "<recording name> - echo.wav" ("(2)", "(3)" ... when that name is taken). It never overwrites and never changes the recording.
The answer shows that file NAME only, never a folder. Nothing else is kept.

WHAT IS NOT PROVEN. The engine was tested on an invented sung take only. Nothing here has been tried on real singing or a real microphone recording. The screen says Beta and says so.
All words below are FOR RYAN'S YES."""
from __future__ import annotations

import importlib.util
import inspect
import os
import sys
import threading
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from maker_karaoke import Refused  # noqa: E402  the same plain-sentence error the Karaoke doors already answer with a 400

ENV_ENGINE = "RYAGRAM_VOICEFX_ENGINE"
ENGINE_FILE = ("ryagram", "local", "voice_fx.py")
ENGINE_SCHEMA = "ryagram.voice-fx/0"
MAX_SECONDS = 120.0
MAX_NAMES = 99
SILENT_PEAK = 0.001            # a take whose loudest sample is under this (about -60 dB) is silence (same figure as ENGINE's request entry)
MAX_PEEK_BYTES = 200 * 1024 * 1024
ENGINE_ARGS = ("in_wav", "out_wav", "effect", "max_seconds")

# the app's effect ids -> (engine effect, label for the page, tag in the new file's name, does the effect add a tail)
EFFECTS = {
    "tune": ("pitch_correct", "Tune it", "tuned", False),
    "echo": ("echo", "Echo", "echo", True),
    "reverb": ("reverb", "Room reverb", "reverb", True),
    "chipmunk": ("chipmunk", "Chipmunk", "chipmunk", False),
    "deep": ("deep", "Deep voice", "deep", False),
}
KEYS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
SCALES = {"major": "Major", "minor": "Minor", "chromatic": "Any note"}
DEFAULT_KEY, DEFAULT_SCALE = "C", "major"

# ---- the words (FOR RYAN'S YES)
W_TITLE = "Voice effects (Beta)"
W_INTRO = "Add an effect to your recording. The result is saved as a new wav file next to your recording. Your recording itself is not changed."
W_BETA = "Beta: this was tried on invented test sounds only, not on real singing yet."
W_KEY = "Key of the song"
W_SCALE = "Scale"
W_BUTTON = "Make a copy with the effect"
W_MY_VOICE = "This recording is my own voice, or I have the singer's OK to change it."   # LEGAL: Ryan/lawyer (the whole sentence; keep it minimal)
W_EFFECT = "Effect"
W_BAD = "Bad request."
W_NEED_TAKE = "Your recording is not chosen yet. Press Choose a file next to Your recording, then try again."
W_NEED_EFFECT = "Choose an effect first."
W_NEED_WAV = "Voice effects need a wav recording. Save or convert your recording as a wav file, choose it again, then try again."
W_NEED_VOICE = "Tick the box that says this recording is your own voice, or that you have the singer's OK. Then try again."   # LEGAL: Ryan/lawyer
W_SILENT = "Your recording is silent, so there is nothing to change. Record again with the sound on, then try again."
W_OLD = "Voice effects cannot run here: the effects part on this computer is a different (older) version than this app needs. Update it, then try again."
W_BUSY = "An effect is already being made. Wait for it to finish."
W_FAILED = "The effect stopped part way and nothing was kept. Try again. If it stops again, try a shorter recording."
W_NOT_HERE = "Voice effects are not available on this computer yet: the effects part is not installed."
W_CANT_OPEN = "Your recording could not be opened. It may have been moved or renamed. Choose it again."
W_TOO_SHORT = "Your recording is too short for an effect. Record at least a second or two, then try again."
W_TOO_LONG = "Your recording is too long for an effect (about 10 minutes at most). Choose a shorter one."
W_BAD_RATE = "This recording's sound quality is not one the effects can handle. Save it as an ordinary wav file and choose it again."
W_NO_VOICE = "No steady singing voice could be found in this recording, so there is nothing to tune. Try another effect, or record again."
W_SLOW = "That effect took too long on this computer, so it was stopped and nothing was made. Try a shorter recording."
W_MEMORY = "This computer ran short of memory for that recording. Nothing was made. Try a shorter recording."
W_NO_NAME = "There are already many copies with that effect next to your recording. Move or delete some, then try again."
W_NO_SAVE = "The new file could not be saved next to your recording. Nothing was made."
W_TURNED_DOWN = "The effect would have been too loud, so the whole recording was turned down a little."
W_TAIL = "The new file is a little longer than your recording, because the effect rings on after the end."


def w_done(name):
    return "Done. The new file %s is saved next to your recording." % name


# ---------------------------------------------------------------------------------------------- the engine door (the ONE adapter)
_ENGINE = {}


def engine_dir():
    d = os.environ.get(ENV_ENGINE, "")
    if not d:
        dm = sys.modules.get("desktop_maker")
        d = str(getattr(dm, "STATE", {}).get("engine") or "") if dm is not None else ""
    return d or None


def load_engine(folder):
    """The engine's voice_fx module, loaded from its own file in FOLDER (never from a fixed path). Raises Refused when it is not there."""
    if not folder:
        raise Refused(W_NOT_HERE)
    f = Path(folder).joinpath(*ENGINE_FILE)
    key = str(f)
    if key in _ENGINE:
        return _ENGINE[key]
    if not f.is_file():
        raise Refused(W_NOT_HERE)
    try:
        spec = importlib.util.spec_from_file_location("ryagram_voice_fx_beta", str(f))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception:  # noqa: BLE001
        raise Refused(W_NOT_HERE) from None
    if not engine_is_current(mod):
        raise Refused(W_OLD)
    _ENGINE[key] = mod
    return mod


def engine_is_current(mod) -> bool:
    """The module is the version this app was built for: the schema string, an apply door, and a signature that takes the four named arguments and the keyword settings."""
    fn = getattr(mod, "apply", None)
    if getattr(mod, "SCHEMA", None) != ENGINE_SCHEMA or not callable(fn):
        return False
    try:
        ps = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return all(n in ps for n in ENGINE_ARGS) and any(p.kind is inspect.Parameter.VAR_KEYWORD for p in ps.values())


def without_names(engine_text, names) -> str:
    """The engine's text with every file name and path in NAMES taken out, so a file called 'too short demo.wav' cannot read as a refusal word."""
    t = str(engine_text or "")
    for n in sorted({str(x) for x in names if x}, key=len, reverse=True):
        for v in {n, n.replace("\\", "/"), n.replace("/", "\\")}:
            t = t.replace(v, " ").replace(v.lower(), " ")
    return t


def refusal_words(engine_text, names=()) -> str:
    """One of the app's own sentences for an engine refusal. The engine's text holds file names; they are taken out before any word is matched, and never passed on."""
    t = without_names(engine_text, names).lower()
    if "no steady singing voice" in t:
        return W_NO_VOICE
    if "too short" in t:
        return W_TOO_SHORT
    if "longer than 10 minutes" in t or "too big" in t:
        return W_TOO_LONG
    if "sample rate" in t:
        return W_BAD_RATE
    if "wav" in t and ("compressed" in t or "16-bit" in t or "not a wav" in t or "choose a wav" in t):
        return W_NEED_WAV
    if "took too long" in t:
        return W_SLOW
    if "memory" in t:
        return W_MEMORY
    if "could not be found" in t or "could not be read" in t:
        return W_CANT_OPEN
    if "already there" in t:
        return W_NO_NAME
    if "could not be saved" in t or "folder for the result" in t:
        return W_NO_SAVE
    return W_FAILED


def check_settings(effect_id, key, scale):
    """The settings the page may send, checked here before the engine sees them. key and scale belong to Tune it only."""
    if effect_id not in EFFECTS:
        raise Refused(W_NEED_EFFECT)
    if effect_id != "tune":
        if key is not None or scale is not None:
            raise Refused(W_BAD)
        return {}
    key = DEFAULT_KEY if key is None else key
    scale = DEFAULT_SCALE if scale is None else scale
    if key not in KEYS or scale not in SCALES:
        raise Refused(W_BAD)
    return {"key": key, "scale": scale}


def free_name(take_path, tag):
    """A new .wav path next to the recording, named '<name> - <tag>.wav', or '<name> - <tag> (2).wav' and so on. Never one that exists."""
    p = Path(take_path)
    for n in range(1, MAX_NAMES + 1):
        cand = p.with_name("%s - %s%s.wav" % (p.stem, tag, "" if n == 1 else " (%d)" % n))
        if not cand.exists():
            return cand
    raise Refused(W_NO_NAME)


def take_peak(path):
    """The loudest sample (0..1) of a plain 16-bit wav, or None when it cannot be read that way (the engine then decides what to say)."""
    try:
        if os.path.getsize(path) > MAX_PEEK_BYTES:
            return None
        peak = 0
        with wave.open(str(path), "rb") as w:
            if w.getcomptype() != "NONE" or w.getsampwidth() != 2:
                return None
            while True:
                raw = w.readframes(65536)
                if not raw:
                    break
                x = np.frombuffer(raw[: len(raw) - len(raw) % 2], dtype="<i2")
                if x.size:
                    peak = max(peak, int(np.abs(x.astype(np.int32)).max()))
        return peak / 32768.0
    except (wave.Error, EOFError, OSError, RuntimeError, ValueError):   # a broken header can raise any of these
        return None


def drop(path) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def run_effect(take_path, effect_id, key=None, scale=None, my_voice=False, folder=None, loader=None) -> dict:
    """The ONE call into the engine. Returns {"words": [sentences], "file": new file NAME}; raises Refused with a sentence. loader(folder) -> module is the door the tests replace.
    my_voice must be True (the person's tick for THIS take); without it nothing is read and the engine is not called."""
    if my_voice is not True:
        raise Refused(W_NEED_VOICE)
    params = check_settings(effect_id, key, scale)
    if not str(take_path).lower().endswith(".wav"):
        raise Refused(W_NEED_WAV)
    if not os.path.isfile(take_path):
        raise Refused(W_CANT_OPEN)
    eng, _label, tag, tail = EFFECTS[effect_id]
    mod = (loader or load_engine)(folder if folder is not None else engine_dir())
    out = free_name(take_path, tag)
    tmp = out.with_name("%s.part%d.wav" % (out.stem, os.getpid()))       # written here first, moved to its real name only when whole
    peak = take_peak(take_path)
    if peak is not None and peak < SILENT_PEAK:
        raise Refused(W_SILENT)
    try:
        ans = mod.apply(str(take_path), str(tmp), eng, max_seconds=MAX_SECONDS, **params)
    except MemoryError:
        drop(tmp)
        raise Refused(W_MEMORY) from None
    except Exception:  # noqa: BLE001
        drop(tmp)
        raise Refused(W_FAILED) from None
    if not isinstance(ans, dict) or ans.get("ok") is not True:
        drop(tmp)
        raise Refused(refusal_words(ans.get("error") if isinstance(ans, dict) else None, (take_path, str(tmp), str(out), Path(take_path).name, tmp.name, out.name)))
    if not tmp.is_file():
        raise Refused(W_FAILED)
    made = take_peak(tmp)
    if made is not None and made < SILENT_PEAK:
        drop(tmp)
        raise Refused(W_SILENT)
    try:
        if out.exists():
            raise OSError("name taken")
        os.rename(tmp, out)
    except OSError:
        drop(tmp)
        raise Refused(W_NO_SAVE) from None
    words = [w_done(out.name)]
    if tail:
        words.append(W_TAIL)
    gain = ans.get("gain_applied")
    if isinstance(gain, (int, float)) and not isinstance(gain, bool) and gain < 1.0:
        words.append(W_TURNED_DOWN)
    return {"words": words, "file": out.name}


# ---------------------------------------------------------------------------------------------- the service the Karaoke doors call
class VoiceFx:
    """One effect at a time on the recording chosen on the Karaoke page. Nothing is kept but the busy flag."""

    def __init__(self, take_getter, runner=None):
        self._take = take_getter
        self._run = runner or run_effect
        self._lock = threading.Lock()
        self._busy = False

    def view(self) -> dict:
        return {"title": W_TITLE, "intro": W_INTRO, "beta": W_BETA, "effect_label": W_EFFECT, "key_label": W_KEY, "scale_label": W_SCALE, "button": W_BUTTON, "my_voice_label": W_MY_VOICE,
                "effects": [{"id": k, "label": v[1]} for k, v in EFFECTS.items()], "keys": list(KEYS),
                "scales": [{"id": k, "label": v} for k, v in SCALES.items()], "default_key": DEFAULT_KEY, "default_scale": DEFAULT_SCALE, "busy": self._busy}

    def make(self, body: dict) -> dict:
        if not isinstance(body, dict) or "effect" not in body or not set(body) <= {"effect", "key", "scale", "my_voice"}:
            raise Refused(W_BAD)
        eid, key, scale = body["effect"], body.get("key"), body.get("scale")
        for v in (eid, key, scale):
            if v is not None and not isinstance(v, str):
                raise Refused(W_BAD)
        if body.get("my_voice") is not True:
            raise Refused(W_NEED_VOICE)
        take = self._take()
        if not take:
            raise Refused(W_NEED_TAKE)
        with self._lock:
            if self._busy:
                raise Refused(W_BUSY)
            self._busy = True
        try:
            try:
                res = self._run(take, eid, key, scale, my_voice=True)
            except Refused:
                raise
            except Exception:  # noqa: BLE001
                raise Refused(W_FAILED) from None
        finally:
            with self._lock:
                self._busy = False
        return {"result": {"words": list(res["words"]), "file": res["file"]}}

