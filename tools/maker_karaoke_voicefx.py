"""Karaoke VOICE EFFECTS (BETA, Ryan-only first; FACES 12-09, switched to ENGINE's request entry 12-09 r3): add an effect to a recording and save the result as a NEW file next to it.
Standard library plus numpy. Behind its OWN switch (the maker flag --karaoke-voicefx or RYAGRAM_MAKER_KARAOKE_VOICEFX=1), and only while the Karaoke switch is on too. With the switch off no route
exists, the control does not show, and the script of the control is not served.

THE EFFECTS (ENGINE's request entry ryagram.local.voice_fx_request, ENGINE commit 477ecc82): tune it (autotune to a key and scale), echo, room reverb, chipmunk, deep voice. All on this computer; no
network, no download, no paid service.

THE HOOKUP. run_effect() below is the ONE place the engine is called, in this process: the entry's run() takes plain JSON (what list, or what apply with take, effect, settings, out, my_voice) and
answers plain JSON. The entry's file is loaded from a folder named by RYAGRAM_VOICEFX_ENGINE (an engine checkout or a read-only copy of one), or else the maker's own engine folder; never a fixed path.
The page draws its settings controls from the entry's own list answer (every setting of every effect: name, number or choice, starting value, range or choices). The answer the page gets is words only:
this module builds every sentence itself. The engine's own sentences are never passed on; an engine refusal is turned into one of the app's own sentences.

WHAT IT WRITES. One new .wav next to the chosen recording, named like "<recording name> - echo.wav" ("(2)", "(3)" ... when that name is taken). It never overwrites and never changes the recording.
The entry refuses an out file in the take's own folder, so the engine writes into a new empty staging folder of this app's own (under the computer's temp folder); the finished file is then copied next to the
recording under a temporary name and moved to its real name only when whole. The staging file and folder are removed. The answer shows that file NAME only, never a folder.

WHAT IS NOT PROVEN. The engine was tested on an invented sung take only. Nothing here has been tried on real singing or a real microphone recording. The screen says Beta and says so.
All words below are FOR RYAN'S YES."""
from __future__ import annotations

import hashlib
import importlib.util
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import types
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from maker_karaoke import Refused  # noqa: E402  the same plain-sentence error the Karaoke doors already answer with a 400

ENV_ENGINE = "RYAGRAM_VOICEFX_ENGINE"
ENGINE_FILE = ("ryagram", "local", "voice_fx_request.py")      # ENGINE's request entry (commit 477ecc82 and later)
OLD_ENGINE_FILE = ("ryagram", "local", "voice_fx.py")          # the older engine: it has the effects but not the request entry
REQUEST_SCHEMA = "ryagram.voicefx-request/0"
ANSWER_SCHEMA = "ryagram.voicefx-answer/0"
MAX_NAMES = 99
CLEAN_TRIES = 5      # how often the removal of the staging folder is tried (bounded)
CLEAN_WAIT = 0.05    # seconds between those tries
SILENT_PEAK = 0.001            # a take whose loudest sample is under this (about -60 dB) is silence (same figure as ENGINE's request entry)
MAX_PEEK_BYTES = 200 * 1024 * 1024
MAX_MEANS = 200
MAX_CHOICES = 16

# the app's effect ids -> (engine effect, label for the page, tag in the new file's name, does the effect add a tail)
EFFECTS = {
    "tune": ("pitch_correct", "Tune it", "tuned", False),
    "echo": ("echo", "Echo", "echo", True),
    "reverb": ("reverb", "Room reverb", "reverb", True),
    "chipmunk": ("chipmunk", "Chipmunk", "chipmunk", False),
    "deep": ("deep", "Deep voice", "deep", False),
}
SCALES = {"major": "Major", "minor": "Minor", "chromatic": "Any note"}      # the words for the scale choices the engine lists; any other choice shows its own name
# the words for each setting's label (a setting the engine adds later shows its name with the underscores taken out)
SETTING_LABELS = {"key": "Key of the song", "scale": "Scale", "strength": "Strength", "speed_ms": "Speed (thousandths of a second)", "room": "Room size", "wet": "Loudness of the effect",
                  "delay_ms": "Time between repeats (thousandths of a second)", "feedback": "Length of the trail", "semitones": "Notes"}

# ---- the words (FOR RYAN'S YES)
W_TITLE = "Voice effects (Beta)"
W_INTRO = "Add an effect to your recording. The result is saved as a new wav file next to your recording. Your recording itself is not changed."
W_BETA = "Beta: this was tried on invented test sounds only, not on real singing yet."
W_SETTINGS = "Settings"
W_BUTTON = "Make a copy with the effect"
W_MY_VOICE = "This recording is my own voice, or I have the singer's OK to change it."   # LEGAL: Ryan/lawyer (the whole sentence; keep it minimal)
W_EFFECT = "Effect"
W_BAD = "Bad request."
W_SETTING = "One of the settings was not accepted. Put it back to its starting value and try again."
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
W_BAD_CHOICE = "That choice is not one this setting has. Pick one from the list and try again."
W_TAIL = "The new file is a little longer than your recording, because the effect rings on after the end."


def w_done(name):
    return "Done. The new file %s is saved next to your recording." % name


def w_range_note(lo, hi, default):
    return "From %s to %s. Starting value %s." % (num(lo), num(hi), num(default))


def w_bad_number(label, lo, hi):
    return "The setting %s must be a number from %s to %s. Change it and try again." % (label, num(lo), num(hi))


def w_used(parts):
    return "Settings used: %s." % ", ".join(parts)


def num(v):
    return "%g" % float(v)


# ---------------------------------------------------------------------------------------------- the engine door (the ONE adapter)
_ENGINE = {}


def engine_dir():
    d = os.environ.get(ENV_ENGINE, "")
    if not d:
        dm = sys.modules.get("desktop_maker")
        d = str(getattr(dm, "STATE", {}).get("engine") or "") if dm is not None else ""
    return d or None


def load_engine(folder):
    """The engine's request entry (voice_fx_request), loaded from its own file in FOLDER (never from a fixed path). It reads its neighbours (voice_fx, held_replace) with relative imports,
    so it is loaded as a submodule of a bare stand-in package that points at its folder. Raises Refused: 'not installed' when neither the entry nor the older engine file is there,
    'older version' when the entry is missing or does not answer the way this app needs."""
    if not folder:
        raise Refused(W_NOT_HERE)
    base = Path(folder)
    f = base.joinpath(*ENGINE_FILE)
    key = str(f)
    if key in _ENGINE:
        return _ENGINE[key]
    if not f.is_file():
        raise Refused(W_OLD if base.joinpath(*OLD_ENGINE_FILE).is_file() else W_NOT_HERE)
    pkg = "ryagram_voicefx_beta_" + hashlib.sha1(key.encode("utf-8", "replace")).hexdigest()[:10]
    name = pkg + ".voice_fx_request"
    try:
        stand_in = types.ModuleType(pkg)
        stand_in.__path__ = [str(f.parent)]
        sys.modules[pkg] = stand_in
        spec = importlib.util.spec_from_file_location(name, str(f))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    except Exception:  # noqa: BLE001
        sys.modules.pop(name, None)
        sys.modules.pop(pkg, None)
        raise Refused(W_NOT_HERE) from None
    if engine_list(mod) is None:
        raise Refused(W_OLD)
    _ENGINE[key] = mod
    return mod


def clean_text(v, cap):
    """A short ASCII sentence from the engine's list, or '' when it is not one (a path, a long text, a non-string)."""
    if not isinstance(v, str) or not v.isascii() or len(v) > cap or re.search(r"[A-Za-z]:[\\/]|[\\/]", v):
        return ""
    return v.strip()


def real_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def parse_setting(e):
    """One setting of the engine's list answer as the app uses it, or None when it is not in the shape this app was built for."""
    if not isinstance(e, dict) or not isinstance(e.get("name"), str) or not re.fullmatch(r"[a-z][a-z_]{0,23}", e["name"]):
        return None
    n = e["name"]
    means = clean_text(e.get("means"), MAX_MEANS)
    label = SETTING_LABELS.get(n) or n.replace("_", " ").capitalize()
    if e.get("kind") == "number":
        if not all(real_number(e.get(k)) for k in ("default", "min", "max")) or not e["min"] <= e["default"] <= e["max"]:
            return None
        return {"name": n, "label": label, "kind": "number", "default": float(e["default"]), "min": float(e["min"]), "max": float(e["max"]), "means": means,
                "note": w_range_note(e["min"], e["max"], e["default"])}
    if e.get("kind") == "choice":
        ch = e.get("choices")
        if not isinstance(ch, list) or not 1 <= len(ch) <= MAX_CHOICES or not all(isinstance(c, str) and re.fullmatch(r"[A-Za-z0-9#_ -]{1,16}", c) for c in ch) or e.get("default") not in ch:
            return None
        return {"name": n, "label": label, "kind": "choice", "default": e["default"], "means": means, "note": "",
                "choices": [{"id": c, "label": SCALES.get(c, c) if n == "scale" else c} for c in ch]}
    return None


def engine_list(mod):
    """Ask the entry what it can do: {app effect id: [settings]} when it answers in the shape this app needs (every effect with its list of settings), else None (an older entry)."""
    fn = getattr(mod, "run", None)
    if getattr(mod, "REQUEST_SCHEMA", None) != REQUEST_SCHEMA or getattr(mod, "ANSWER_SCHEMA", None) != ANSWER_SCHEMA or not callable(fn):
        return None
    try:
        ans = fn({"schema": REQUEST_SCHEMA, "what": "list"})
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(ans, dict) or ans.get("ok") is not True or not isinstance(ans.get("effects"), list):
        return None
    by = {e.get("name"): e for e in ans["effects"] if isinstance(e, dict)}
    out = {}
    for eid, (eng, _l, _t, _tail) in EFFECTS.items():
        e = by.get(eng)
        if not isinstance(e, dict) or not isinstance(e.get("settings"), list) or not e["settings"]:
            return None
        parsed = [parse_setting(x) for x in e["settings"]]
        if any(x is None for x in parsed) or len({x["name"] for x in parsed}) != len(parsed):
            return None
        out[eid] = parsed
    return out


def without_names(engine_text, names) -> str:
    """The engine's text with every file name and path in NAMES taken out, so a file called 'too short demo.wav' cannot read as a refusal word."""
    t = str(engine_text or "")
    for n in sorted({str(x) for x in names if x}, key=len, reverse=True):
        for v in {n, n.replace("\\", "/"), n.replace("/", "\\")}:
            t = t.replace(v, " ").replace(v.lower(), " ")
    return t


def refusal_words(engine_text, names=()) -> str:
    """One of the app's own sentences for an engine refusal. The engine's text is read with file names taken out first, and never passed on."""
    t = without_names(engine_text, names).lower()
    if "no steady singing voice" in t:
        return W_NO_VOICE
    if "is silent" in t:
        return W_SILENT
    if "voice is yours" in t:
        return W_NEED_VOICE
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
    if "could not be saved" in t or "folder for the result" in t or "folder for the new recording" in t or "already exists" in t or "different folder" in t:
        return W_NO_SAVE
    if "setting" in t:
        return W_SETTING
    return W_FAILED


def check_settings(effect_id, given, spec):
    """The settings the page may send, checked here against the engine's own list (SPEC: that effect's settings) before the engine sees them. Returns the dict to send: only what the person gave."""
    if effect_id not in EFFECTS:
        raise Refused(W_NEED_EFFECT)
    if given is None:
        return {}
    if not isinstance(given, dict):
        raise Refused(W_BAD)
    by = {x["name"]: x for x in spec}
    out = {}
    for k, v in given.items():
        x = by.get(k) if isinstance(k, str) else None
        if x is None:
            raise Refused(W_BAD)
        if x["kind"] == "choice":
            if not isinstance(v, str) or v not in [c["id"] for c in x["choices"]]:
                raise Refused(W_BAD_CHOICE)
            out[k] = v
        else:
            if not real_number(v) or not x["min"] <= float(v) <= x["max"]:
                raise Refused(w_bad_number(x["label"], x["min"], x["max"]))
            out[k] = float(v)
    return out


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


def copy_new(src, out):
    """Copies src next to out under '<out name>.part<pid>.wav' (or '-2', '-3' ... when that name is taken) and returns the path it made. The file is made with exclusive creation: a file that was already there is never opened, replaced or removed."""
    for n in range(1, MAX_NAMES + 1):
        cand = out.with_name("%s.part%d%s.wav" % (out.stem, os.getpid(), "" if n == 1 else "-%d" % n))
        try:
            f = open(cand, "xb")
        except FileExistsError:
            continue
        try:
            with f, open(src, "rb") as s:
                shutil.copyfileobj(s, f)
        except OSError:
            drop(cand)
            raise
        return cand
    raise OSError("no free temporary name")


def clean_stage(stage, made_file):
    """Removes the staged file and then the staging folder; tries a few times (bounded), never raises. If the folder still cannot be removed an empty folder may remain in the temp folder; the file never does."""
    for n in range(CLEAN_TRIES):
        drop(made_file)
        try:
            os.rmdir(stage)
            return
        except OSError:
            if n + 1 < CLEAN_TRIES:
                time.sleep(CLEAN_WAIT)


def used_words(echo, spec):
    """'Key D, Scale Minor, ...' from the entry's echo of the settings it really used (only settings this app knows from the list); [] when there is nothing to say."""
    if not isinstance(echo, dict):
        return []
    parts = []
    for x in spec:
        v = echo.get(x["name"])
        if x["kind"] == "choice":
            lab = {c["id"]: c["label"] for c in x["choices"]}.get(v) if isinstance(v, str) else None
        else:
            lab = num(v) if real_number(v) else None
        if lab is not None:
            parts.append("%s %s" % (x["label"], lab))
    return parts


def run_effect(take_path, effect_id, settings=None, my_voice=False, folder=None, loader=None) -> dict:
    """The ONE call into the engine. Returns {"words": [sentences], "file": new file NAME}; raises Refused with a sentence. loader(folder) -> module is the door the tests replace.
    my_voice must be True (the person's tick for THIS take); without it nothing is read and the engine is not called. SETTINGS: the effect's own named settings (or None for all starting values)."""
    if my_voice is not True:
        raise Refused(W_NEED_VOICE)
    if effect_id not in EFFECTS:
        raise Refused(W_NEED_EFFECT)
    if not str(take_path).lower().endswith(".wav"):
        raise Refused(W_NEED_WAV)
    if not os.path.isfile(take_path):
        raise Refused(W_CANT_OPEN)
    eng, _label, tag, tail = EFFECTS[effect_id]
    mod = (loader or load_engine)(folder if folder is not None else engine_dir())
    lst = engine_list(mod)
    if lst is None:
        raise Refused(W_OLD)
    params = check_settings(effect_id, settings, lst[effect_id])
    out = free_name(take_path, tag)
    peak = take_peak(take_path)
    if peak is not None and peak < SILENT_PEAK:
        raise Refused(W_SILENT)
    try:
        stage = Path(tempfile.mkdtemp(prefix="ryagram-vfx-"))        # the entry refuses an out file in the take's own folder: it writes here, the app moves the result
    except OSError:
        raise Refused(W_NO_SAVE) from None
    made_file = stage / "effect.wav"
    part = None                                                       # written next to the new file under a temporary name first, moved to its real name only when whole
    try:
        try:
            ans = mod.run({"schema": REQUEST_SCHEMA, "what": "apply", "take": str(take_path), "effect": eng, "settings": params, "out": str(made_file), "my_voice": True})
        except MemoryError:
            raise Refused(W_MEMORY) from None
        except Exception:  # noqa: BLE001
            raise Refused(W_FAILED) from None
        if not isinstance(ans, dict) or ans.get("ok") is not True:
            raise Refused(refusal_words(ans.get("error") if isinstance(ans, dict) else None, (take_path, str(made_file), str(out), Path(take_path).name, made_file.name, out.name)))
        if not made_file.is_file():
            raise Refused(W_FAILED)
        made = take_peak(made_file)
        if made is not None and made < SILENT_PEAK:
            raise Refused(W_SILENT)
        try:
            part = copy_new(made_file, out)
            if out.exists():
                raise OSError("name taken")
            os.rename(part, out)
        except OSError:
            if part is not None:
                drop(part)
            raise Refused(W_NO_SAVE) from None
    finally:
        clean_stage(stage, made_file)
    words = [w_done(out.name)]
    used = used_words(ans.get("settings"), lst[effect_id])
    if used:
        words.append(w_used(used))
    if tail:
        words.append(W_TAIL)
    warns = ans.get("warnings")
    if isinstance(warns, list) and any(isinstance(w, str) and "turned down" in w for w in warns):
        words.append(W_TURNED_DOWN)
    return {"words": words, "file": out.name}


# ---------------------------------------------------------------------------------------------- the service the Karaoke doors call
class VoiceFx:
    """One effect at a time on the recording chosen on the Karaoke page. Nothing is kept but the busy flag."""

    def __init__(self, take_getter, runner=None, loader=None):
        self._take = take_getter
        self._run = runner or run_effect
        self._load = loader or load_engine
        self._lock = threading.Lock()
        self._busy = False

    def _effects(self):
        """(effects for the page, the sentence for why there are none). The settings come from the engine's own list answer."""
        try:
            lst = engine_list(self._load(engine_dir()))
        except Refused as e:
            return [], str(e)
        if lst is None:
            return [], W_OLD
        return [{"id": k, "label": v[1], "settings": lst[k]} for k, v in EFFECTS.items()], ""

    def view(self) -> dict:
        effects, why = self._effects()
        v = {"title": W_TITLE, "intro": W_INTRO, "beta": W_BETA, "effect_label": W_EFFECT, "settings_label": W_SETTINGS, "button": W_BUTTON, "my_voice_label": W_MY_VOICE,
             "effects": effects, "busy": self._busy}
        if why:
            v["unavailable"] = why
        return v

    def make(self, body: dict) -> dict:
        if not isinstance(body, dict) or "effect" not in body or not set(body) <= {"effect", "settings", "my_voice"}:
            raise Refused(W_BAD)
        eid, settings = body["effect"], body.get("settings")
        if not isinstance(eid, str) or (settings is not None and not isinstance(settings, dict)):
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
                res = self._run(take, eid, settings, my_voice=True)
            except Refused:
                raise
            except Exception:  # noqa: BLE001
                raise Refused(W_FAILED) from None
        finally:
            with self._lock:
                self._busy = False
        return {"result": {"words": list(res["words"]), "file": res["file"]}}
