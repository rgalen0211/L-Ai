"""Karaoke (BETA, Ryan-only first): how close a sung recording was to a song's tune and timing. Standard library plus numpy; the maths is tools/karaoke_core.py.

WHAT IT IS. The person picks THREE files of their own: their recording, the song's timing file (.lrc), and the song's tune (a small melody text file, or a recording of the
guide vocal). The app says, in plain words, how close the pitch and the timing were, line by line, the best line and the line to try again. It is an ESTIMATE of how close the
singing was to the song's tune and timing. It never says who is singing (it is NOT speaker identity: no voice print is made) and it is not a judgment of anyone.

OFF BY DEFAULT, ITS OWN SWITCH (the maker flag --karaoke or RYAGRAM_MAKER_KARAOKE=1), like Voice Match. With the switch off no route exists and nothing shows.

WHAT IT NEVER DOES. No network. Nothing is uploaded, stored or sent: the files stay where they are, the answer holds file NAMES only (never a path), no audio, contour or history
is kept after the answer. No song, no lyrics and no melody ships with the app. No vocal separation, no live microphone, no phone yet.

THE LIMITS ARE ROUGH. Every threshold is provisional, chosen on synthetic tones, and has NOT been checked on real singing. The screen says "Beta" and says so. All words below are FOR RYAN'S YES."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import karaoke_core as K  # noqa: E402

PAGE_DIR = HERE / "maker-karaoke"
ASSETS = {"/karaoke": ("karaoke.html", "text/html; charset=utf-8"), "/karaoke.js": ("karaoke.js", "text/javascript; charset=utf-8"),
          "/karaoke.css": ("karaoke.css", "text/css; charset=utf-8")}
KAR_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; media-src blob:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
SOUND_EXTS = (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".opus", ".mp4", ".mkv", ".mov", ".webm", ".m4v", ".avi")
TEXT_EXTS = (".txt", ".csv", ".tsv", ".mel")
LRC_EXTS = (".lrc",)
FX_JS = "/karaoke-voicefx.js"     # FACES 12-09: the voice-effects control's script (served only while that switch is on)
LOOK_S = 360.0                 # at most this much of a recording is used
MAX_TEXT_BYTES = 2_000_000
WHICH = ("take", "lrc", "target")
LABELS = {"take": "Your recording", "lrc": "Timing file", "target": "The song's tune"}

# ---- the words (FOR RYAN'S YES)
W_TITLE = "Karaoke (Beta)"
W_INTRO = ("Choose your recording, the song's timing file (.lrc), and the song's tune: a small melody text file, or a recording of the guide vocal. "
           "This shows how close your pitch and timing were. All three files stay on this computer.")
W_RIGHTS = "Use only a song, a timing file and a recording that you made or have the right to use."
W_CAVEAT = "This is an estimate of how close your singing was to the song's tune and timing. It is not a judgment of you."
W_BETA = "Beta: the limits for on the tune and on time are rough and have not been checked on real singing yet."
W_NONE_CHOSEN = "No file chosen yet"
W_NEED_ALL = "No file is chosen yet. Choose your recording, the timing file and the song's tune, then press Score."
W_NEED = {"take": "Your recording is not chosen yet. Press Choose a file next to Your recording, then press Score.",
          "lrc": "The timing file is not chosen yet. Press Choose a file next to Timing file, then press Score.",
          "target": "The song's tune is not chosen yet. Press Choose a file next to The song's tune, then press Score."}
W_BUSY = "A score is already being worked out. Wait for it to finish, then press Score again."
W_FAILED = "The scoring stopped part way and nothing was kept. Press Score again. If it stops again, try a shorter recording."
W_BAD = "Bad request."
W_NO_TUNE = ("No tune could be found in the song's tune file, so there is nothing to compare with. Choose a melody text file with notes in it, "
             "or a guide vocal recording where the singing is clear.")
W_NO_VOICE = ("No voiced sound could be found in your recording: it may be only speech, humming too quiet to follow, or background noise. "
              "Record again closer to the microphone and sing the song, then press Score.")
W_TAKE_SILENT = "Your recording has no sound in it. Record again with the microphone on, then press Score."
W_NO_LINE = ("None of the lines in the timing file could be heard clearly enough to score. Check that the timing file belongs to this song, "
             "and that the recording starts near the start of the song, then press Score again.")
SURE_WORDS = {"high": "Fairly sure.", "mid": "Somewhat sure.", "low": "Not very sure: not much of it could be heard, so this could be off in either direction."}


def w_wrong_type(which):
    if which == "take":
        return "Your recording is not a sound or video file that Karaoke can read. Choose a file such as wav, mp3, m4a or mp4."
    if which == "lrc":
        return "The timing file is not an .lrc file. Choose the song's timing file, which ends in .lrc."
    return "The song's tune is not a melody text file or a sound file. Choose a text file (.txt or .csv) of notes, or a recording such as wav or mp3."


def w_cant_open(which):
    return "%s could not be opened. It may have been moved or renamed. Choose it again." % LABELS[which]


def w_unreadable(which):
    if which == "lrc":
        return "The timing file could not be read as text. It may be damaged or too large. Choose another timing file."
    if which == "target":
        return "The song's tune file could not be read. It may be damaged or have no audio track. Choose another file."
    return "Your recording could not be read as sound. It may be damaged or have no audio track. Choose another file."


def w_need_wav(which):
    return "%s is not a wav file, and this computer cannot read other kinds yet. Save or convert it as a wav file, choose it again, then press Score." % LABELS[which]


def w_short(secs):
    return "Your recording is only %s seconds long, and Karaoke needs at least 1.5 seconds. Record the whole song, or at least a line, then press Score." % secs


class Refused(ValueError):
    """A plain sentence for the person."""


_FLAG = {"on": False}


def on() -> bool:
    return bool(os.environ.get("RYAGRAM_MAKER_KARAOKE") == "1" or _FLAG["on"])


def enable() -> None:
    _FLAG["on"] = True


def mmss(s: float) -> str:
    s = max(0, int(round(s)))
    return "%d:%02d" % (s // 60, s % 60)


# ---------------------------------------------------------------------------------------------- the plain-word answer
def _lag_words(lag: float) -> str:
    return "on time" if abs(lag) <= K.ON_TIME_S else ("%.1f seconds %s" % (abs(lag), "late" if lag > 0 else "early"))


PITCH_LINE = {"on": "on the tune", "a little off": "a little off the tune", "lost": "lost the tune"}
PITCH_SONG = {"on": "Pitch: mostly on the tune.", "a little off": "Pitch: a little off the tune in places.", "lost": "Pitch: lost the tune for much of the song."}


def _short(text: str) -> str:
    t = " ".join(str(text).split())
    return t if len(t) <= 60 else t[:57] + "..."


def plain_result(raw: dict) -> dict:
    """The answer for the page from core.score_take's measurements. Words only: no path, no file name, no number beyond one decimal."""
    lines = []
    for ln in raw["lines"]:
        head = "%s  %s" % (mmss(ln["t"]), _short(ln["text"]))
        if not ln["heard"]:
            lines.append({"words": "%s: could not be heard clearly." % head})
        else:
            tail = "" if ln["sure"] != "low" else " (not very sure)"
            lines.append({"words": "%s: %s, %s%s." % (head, _lag_words(ln["lag_s"]), PITCH_LINE[ln["pitch"]], tail)})
    if raw["pitch"] is None:
        raise Refused(W_NO_LINE)
    if raw["timing"] == "on time":
        timing = "Timing: mostly on time."
    else:
        timing = "Timing: about %.1f seconds %s." % (abs(raw["lag_s"]), raw["timing"])
    if raw.get("timing_spread", 0.0) > 2 * K.LATE_S:
        timing += " It also drifted: some lines were well ahead of others."
    out = {"pitch_words": PITCH_SONG[raw["pitch"]], "timing_words": timing, "sure_words": SURE_WORDS[raw["sure"]], "lines": lines, "caveat": W_CAVEAT, "beta": W_BETA}
    best, retry = raw["best"], raw["retry"]
    out["best_words"] = "Best line: %s at %s." % (_short(best["text"]), mmss(best["t"]))
    out["retry_words"] = None
    if retry is not None and (retry["pitch"] != "on" or retry["timing"] != "on time"):
        out["retry_words"] = "Line to try again: %s at %s." % (_short(retry["text"]), mmss(retry["t"]))
    off = raw["offset_cents"]
    out["key_words"] = None
    if abs(off) >= 100.0:
        n = int(round(abs(off) / 100.0))
        out["key_words"] = "You sang about %d semitone%s %s than the tune. That is fine: the pitch is compared without it." % (n, "" if n == 1 else "s", "higher" if off > 0 else "lower")
    return out


# ---------------------------------------------------------------------------------------------- reading the files (injectable for the tests)
def _read_wav(path: str):
    with wave.open(path, "rb") as w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(min(n, int(LOOK_S * sr)))
    if sw == 2:
        a = np.frombuffer(raw, dtype="<i2").astype("float64") / 32768.0
    elif sw == 1:
        a = (np.frombuffer(raw, dtype="u1").astype("float64") - 128.0) / 128.0
    elif sw == 4:
        a = np.frombuffer(raw, dtype="<i4").astype("float64") / 2147483648.0
    else:
        raise ValueError("width")
    if ch > 1:
        a = a[: len(a) // ch * ch].reshape(-1, ch).mean(axis=1)
    return a, int(sr)


def read_sound(path: str, which: str):
    """(samples, sample rate). wav is read here; other kinds through the engine's reader when it is there. Raises Refused."""
    try:
        if path.lower().endswith(".wav"):
            a, sr = _read_wav(path)
        else:
            try:
                from ryagram.voicematch import core, fbank  # noqa: PLC0415
            except Exception:  # noqa: BLE001
                raise Refused(w_need_wav(which)) from None
            a, sr = np.asarray(core.read_audio(path, 0.0, LOOK_S, None), dtype="float64"), int(fbank.SR)
    except Refused:
        raise
    except FileNotFoundError:
        raise Refused(w_cant_open(which)) from None
    except Exception:  # noqa: BLE001
        raise Refused(w_unreadable(which)) from None
    if len(a) == 0:
        raise Refused(w_unreadable(which))
    return a, sr


def read_text(path: str, which: str) -> str:
    try:
        if os.path.getsize(path) > MAX_TEXT_BYTES:
            raise Refused(w_unreadable(which))
        with open(path, "rb") as f:
            return f.read().decode("utf-8-sig", errors="replace")
    except Refused:
        raise
    except FileNotFoundError:
        raise Refused(w_cant_open(which)) from None
    except Exception:  # noqa: BLE001
        raise Refused(w_unreadable(which)) from None


def score_files(take: str, lrc: str, target: str, sound_reader=None, text_reader=None) -> dict:
    """The real measurement. sound_reader(path, which) -> (samples, sr) and text_reader(path, which) -> str are the doors the tests replace. Raises Refused in words."""
    sound_reader = sound_reader or read_sound
    text_reader = text_reader or read_text
    try:
        lines = K.parse_lrc(text_reader(lrc, "lrc"))
    except K.KarError as e:
        raise Refused(e.words) from None
    if target.lower().endswith(TEXT_EXTS):
        try:
            tgt = K.melody_contour(K.parse_melody(text_reader(target, "target")))
        except K.KarError as e:
            raise Refused(e.words) from None
    else:
        a, sr = sound_reader(target, "target")
        tgt = K.pitch_contour(a, sr)
    x, sr = sound_reader(take, "take")
    try:
        return K.score_take(x, tgt, lines, sr)
    except K.KarError as e:
        if e.code == "take_silent":
            raise Refused(W_TAKE_SILENT) from None
        if e.code == "take_short":
            raise Refused(w_short(e.words)) from None
        if e.code == "take_no_voice":
            raise Refused(W_NO_VOICE) from None
        if e.code == "target_empty":
            raise Refused(W_NO_TUNE) from None
        raise Refused(W_FAILED) from None


def pick_path(which: str) -> str | None:
    """The operating system's own file dialog for ONE file (its own process: tkinter must own its thread). A path on this computer, or None."""
    kinds = {"take": ("Choose your recording", "('Sound or video', '*.wav *.mp3 *.m4a *.flac *.ogg *.aac *.opus *.mp4 *.mkv *.mov *.webm *.m4v *.avi')"),
             "lrc": ("Choose the timing file", "('Timing file', '*.lrc')"),
             "target": ("Choose the song's tune", "('Melody text or sound', '*.txt *.csv *.tsv *.mel *.wav *.mp3 *.m4a *.flac *.ogg *.aac *.opus *.mp4 *.mkv *.mov *.webm *.m4v *.avi')")}
    title, ft = kinds[which]
    code = ("import tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "ft = [%s]\nres = filedialog.askopenfilename(title=%r, filetypes=ft)\nimport json; print(json.dumps(res or ''))" % (ft, title))
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]) or None
    except Exception:  # noqa: BLE001
        return None


class Service:
    """The three chosen files (paths are kept here and never leave this object) and the one score at a time. Nothing else is kept: no audio, no contour, no result."""

    def __init__(self, picker=None, scorer=None, exists=None):
        self._picker = picker or pick_path
        self._exists = exists or os.path.isfile
        self._scorer = scorer or score_files
        self._lock = threading.Lock()
        self._files = {k: None for k in WHICH}
        self._busy = False

    def view(self) -> dict:
        v = {"title": W_TITLE, "intro": W_INTRO, "rights": W_RIGHTS, "beta": W_BETA, "labels": dict(LABELS), "none_chosen": W_NONE_CHOSEN, "busy": self._busy,
             "names": {k: (os.path.basename(self._files[k]) if self._files[k] else None) for k in WHICH}}
        if _fx_on():
            v["voicefx"] = _fx().view()                      # FACES 12-09: present only while the voice-effects switch is on
        return v

    def chosen(self, which: str):
        """The path chosen for WHICH (kept in this object; it never leaves it except into the voice-effects adapter), or None."""
        with self._lock:
            return self._files.get(which)

    def choose(self, which: str) -> dict:
        if which not in WHICH:
            raise Refused(W_BAD)
        got = self._picker(which)
        if got:
            low = str(got).lower()
            ok = low.endswith(SOUND_EXTS) if which == "take" else (low.endswith(LRC_EXTS) if which == "lrc" else low.endswith(SOUND_EXTS + TEXT_EXTS))
            if not ok:
                raise Refused(w_wrong_type(which))
            with self._lock:
                self._files[which] = str(got)
        return self.view()

    def score(self) -> dict:
        with self._lock:
            if self._busy:
                raise Refused(W_BUSY)
            if not any(self._files.values()):
                raise Refused(W_NEED_ALL)
            for k in WHICH:
                if not self._files[k]:
                    raise Refused(W_NEED[k])
            for k in WHICH:
                if not self._exists(self._files[k]):
                    raise Refused(w_cant_open(k))
            self._busy = True
            f = dict(self._files)
        try:
            try:
                raw = self._scorer(f["take"], f["lrc"], f["target"])
                res = plain_result(raw)
            except Refused:
                raise
            except Exception:  # noqa: BLE001
                raise Refused(W_FAILED) from None
        except BaseException:
            with self._lock:
                self._busy = False
            raise
        with self._lock:
            self._busy = False
        return {"result": res, **self.view()}


_SERVICE = {"s": None}
_FX = {"s": None}


def _fx_on() -> bool:
    """True only while the Karaoke switch AND the voice-effects switch (tools/maker_karaoke_voicefx.py) are both on. The module is not even imported otherwise."""
    if not (os.environ.get("RYAGRAM_MAKER_KARAOKE_VOICEFX") == "1" or _FX_SWITCH["on"]):
        return False
    return on()


_FX_SWITCH = {"on": False}


def enable_voicefx() -> None:
    _FX_SWITCH["on"] = True


def _fx():
    if _FX["s"] is None:
        import maker_karaoke_voicefx as VFX  # noqa: PLC0415
        _FX["s"] = (VFX, VFX.VoiceFx(lambda: service().chosen("take")))
    return _FX["s"][1]


LINE_PREFIXES = ("/karaoke/line", "/api/karaoke/line")
_LINE_SWITCH = {"on": False}


def _line_on() -> bool:
    """GAMES 12-15: True only while the Karaoke switch AND the Voice Match game switch (tools/karaoke_line.py) are both on. The module is not imported otherwise."""
    if not (os.environ.get("RYAGRAM_MAKER_KARAOKE_LINE") == "1" or _LINE_SWITCH["on"]):
        return False
    return on()


def enable_line() -> None:
    _LINE_SWITCH["on"] = True


def service() -> Service:
    if _SERVICE["s"] is None:
        _SERVICE["s"] = Service()
    return _SERVICE["s"]


# ---------------------------------------------------------------------------------------------- the doors (the maker's handler calls these)
def get(path: str, query: str, send, send_json, auth, host_ok) -> bool:
    if not (path in ASSETS or path.startswith(("/api/karaoke", "/karaoke/")) or path == FX_JS):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    if path == FX_JS:                                        # FACES 12-09: the voice-effects control's script exists only while its own switch is on
        if not _fx_on() or not host_ok():
            send_json(404, {"error": "Not found."})
            return True
        send(200, (PAGE_DIR / "voicefx.js").read_bytes(), "text/javascript; charset=utf-8", KAR_CSP)
        return True
    if path.startswith(LINE_PREFIXES):                       # GAMES 12-15: the Voice Match game exists only while its own switch is on too
        if not _line_on():
            send_json(404, {"error": "Not found."})
            return True
        import karaoke_line  # noqa: PLC0415
        if not karaoke_line.get(path, query, send, send_json, auth, host_ok):
            send_json(404, {"error": "Not found."})
        return True
    import karaoke_sing  # noqa: PLC0415  WORKER worker-karaoke-solo-1204: Sing (solo, phone as microphone, coaching), behind the same switch
    if karaoke_sing.handles(path):
        return karaoke_sing.get(path, query, send, send_json, auth, host_ok)
    if path not in ASSETS and not path.startswith("/api/karaoke"):
        send_json(404, {"error": "Not found."})
        return True
    if path in ASSETS:
        if path == "/karaoke" and not auth(query_ok=True):
            return True
        if path != "/karaoke" and not host_ok():
            send_json(403, {"error": "no"})
            return True
        name, ctype = ASSETS[path]
        send(200, (PAGE_DIR / name).read_bytes(), ctype, KAR_CSP)
        return True
    if not auth():
        return True
    if path == "/api/karaoke":
        send_json(200, service().view())
    else:
        send_json(404, {"error": "Not found."})
    return True


def post_take(n: int, ctype: str, stream, send_json, close) -> None:
    """The Sing page's own microphone recording (a raw body, not JSON): karaoke_sing.post_take, behind the same switch."""
    if not on():
        close()
        send_json(404, {"error": "Not found."})
        return
    import karaoke_sing  # noqa: PLC0415
    karaoke_sing.post_take(n, ctype, stream, send_json, close)


def post(path: str, body: dict, send_json) -> bool:
    if not path.startswith("/api/karaoke"):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    if path.startswith("/api/karaoke/line"):
        if not _line_on():
            send_json(404, {"error": "Not found."})
            return True
        import karaoke_line  # noqa: PLC0415
        return karaoke_line.post(path, body, send_json)
    import karaoke_sing  # noqa: PLC0415
    if path.startswith("/api/karaoke/sing"):
        return karaoke_sing.post(path, body, send_json)
    try:
        if path == "/api/karaoke/voicefx":
            if not _fx_on():
                send_json(404, {"error": "Not found."})
            else:
                send_json(200, _fx().make(body))
        elif path == "/api/karaoke/choose":
            if set(body) != {"which"}:
                raise Refused(W_BAD)
            send_json(200, service().choose(body["which"]))
        elif path == "/api/karaoke/score":
            if body:
                raise Refused(W_BAD)
            send_json(200, service().score())
        else:
            send_json(404, {"error": "Not found."})
    except Refused as e:
        send_json(400, {"error": str(e)})
    return True
