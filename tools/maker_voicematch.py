"""Voice Match (BETA, Ryan-only first): how alike two recordings sound. Standard library plus the engine's own ryagram.voicematch when it is there.

WHAT IT IS. The person picks ONE recording of their own voice and ONE reference clip they made or have the right to use. The app measures how alike the two voices sound
(speaker embeddings, the engine's WeSpeaker model) and how far apart their pitch sits, and says so in plain words: a band (close, somewhat alike, not much alike), how sure
it is, the pitch gap, and the stretch of the person's recording that differs most. It is an ESTIMATE of how alike two recordings sound. It never says who is speaking and
is not a test of anyone.

OFF BY DEFAULT, ITS OWN SWITCH (the maker flag --voice-match or RYAGRAM_MAKER_VOICEMATCH=1), like the song page. With the switch off no route exists and nothing shows.

WHAT IT NEVER DOES. No network. Nothing is uploaded, stored or sent: the two files stay where they are, the answer holds file NAMES only (never a path), no embedding or audio
is kept after the answer (the engine's embedding cache stores 256 numbers per window, never audio, and Voice Match gives it NO cache folder, so it keeps nothing at all).
The model file is not part of this app: without it the screen says so in one plain sentence and does nothing else.

THE BANDS ARE ROUGH. They come from FACES' own measurements on cast voices (same person about 0.5 or more on 4 s windows, different people mostly below 0.25) and have NOT been
checked against listeners (proposals/FACES-FEASIBILITY.md section 13: a rating set comes first). The screen says "Beta" and says so. All words below are FOR RYAN'S YES."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE_DIR = HERE / "maker-voicematch"
ASSETS = {"/voicematch": ("voicematch.html", "text/html; charset=utf-8"), "/voicematch.js": ("voicematch.js", "text/javascript; charset=utf-8"),
          "/voicematch.css": ("voicematch.css", "text/css; charset=utf-8")}
VM_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
SOUND_EXTS = (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".opus", ".mp4", ".mkv", ".mov", ".webm", ".m4v", ".avi")
MIN_S = 1.5                  # a clip shorter than this cannot be embedded (FACES-FEASIBILITY section 11)
LOOK_S = 60.0                # at most this much of each recording is used
WIN_S, HOP_S = 4.0, 2.0      # windows of 4 s every 2 s
BAND_CLOSE, BAND_SOME = 0.50, 0.25       # provisional, not checked against listeners
SILENT_RMS = 1e-4                        # a recording quieter than this has no sound in it
MIX_PAIR, MIX_SHARE, MIX_MIN_WIN = 0.05, 0.35, 4       # provisional: at least 4 windows, and at least 35 percent of the pairs of windows share almost nothing: more than one voice
SURE_S, SOMEWHAT_S = 8.0, 4.0            # recording length (the shorter of the two) for "fairly sure" and "somewhat sure"

# ---- the words (FOR RYAN'S YES)
W_TITLE = "Voice Match (Beta)"
W_INTRO = "Choose a recording of your own voice and one reference clip. This shows how alike the two voices sound. Both files stay on this computer."
W_RIGHTS = "Use only your own recording and a reference you made or have the right to use."
W_CAVEAT = "This is an estimate of how alike two recordings sound. It cannot tell who is speaking, and it is not a test of anyone."
W_BETA = "Beta: the bands are rough and have not been checked against listeners yet."
W_MINE, W_REF = "Your recording", "Reference clip"
W_NONE_CHOSEN = "No file chosen yet"
WHO = {"mine": "Your recording", "ref": "The reference clip"}
W_NEED_BOTH = "Neither file is chosen yet. Choose your recording and a reference clip, then press Compare."
W_NEED_MINE = "Your recording is not chosen yet. Press Choose a file next to Your recording, then press Compare."
W_NEED_REF = "The reference clip is not chosen yet. Press Choose a file next to Reference clip, then press Compare."
W_NO_MODEL = "Voice Match needs a voice model file that is not on this computer yet, so it cannot run. Nothing is wrong with your recordings. Add the model file, then press Compare again."
W_BUSY = "A comparison is already running. Wait for it to finish, then press Compare again."
W_FAILED = "The comparison stopped part way and nothing was kept. Press Compare again. If it stops again, try shorter clips."
W_BAD = "Bad request."


def w_not_sound(who):
    return "%s is not a sound or video file that Voice Match can read. Choose a file such as wav, mp3, m4a or mp4." % WHO[who]


def w_cant_open(who):
    return "%s could not be opened. It may have been moved or renamed. Choose it again." % WHO[who]


def w_unreadable(who):
    return "%s could not be read as sound. It may be damaged or have no audio track. Choose another file." % WHO[who]


def w_silent(who):
    return "%s has no sound in it. Choose a recording where the voice can be heard." % WHO[who]


def w_short(who, secs):
    return "%s is only %.1f seconds long, and Voice Match needs at least 1.5 seconds. Use a longer clip: 8 seconds or more gives a surer answer." % (WHO[who], secs)


def w_mixed(who):
    return "%s seems to have more than one voice in it, because the voice changes partway through. Use a clip with only one person speaking, then press Compare again." % WHO[who]


BAND_WORDS = {"close": "These two sound close.", "some": "These two sound somewhat alike.", "not": "These two do not sound much alike."}
SURE_WORDS = {"high": "Fairly sure.", "mid": "Somewhat sure.", "low": "Not very sure: a clip is short, so this could be off in either direction."}


class Refused(ValueError):
    """A plain sentence for the person."""


def on() -> bool:
    return bool(os.environ.get("RYAGRAM_MAKER_VOICEMATCH") == "1" or _FLAG["on"])


_FLAG = {"on": False}


def enable() -> None:
    _FLAG["on"] = True


def mmss(s: float) -> str:
    s = max(0, int(round(s)))
    return "%d:%02d" % (s // 60, s % 60)


def plain_result(raw: dict) -> dict:
    """The answer for the page from the measurements. `raw` = {similarity, dur_mine, dur_ref, f0_mine, f0_ref, windows: [(t0, t1, sim)]} (seconds, cosine, Hz).
    Words only; no path, no file name, no number longer than one decimal."""
    sim = float(raw["similarity"])
    band = "close" if sim >= BAND_CLOSE else ("some" if sim >= BAND_SOME else "not")
    shorter = min(float(raw["dur_mine"]), float(raw["dur_ref"]))
    sure = "high" if shorter >= SURE_S else ("mid" if shorter >= SOMEWHAT_S else "low")
    pitch = None
    fm, fr = raw.get("f0_mine"), raw.get("f0_ref")
    if fm and fr and fm > 0 and fr > 0:
        st = 12.0 * math.log2(fm / fr)
        if abs(st) < 1.0:
            pitch = "Your voice sits at about the same height as the reference."
        else:
            n = int(round(abs(st)))
            pitch = "Your voice sits about %d semitone%s %s than the reference." % (n, "" if n == 1 else "s", "higher" if st > 0 else "lower")
    weak = None
    wins = [w for w in (raw.get("windows") or []) if len(w) == 3]
    if len(wins) >= 3:
        w = min(wins, key=lambda x: x[2])
        if w[2] < sim - 0.10:
            weak = "The part that sounds least like the reference is from %s to %s of your recording." % (mmss(w[0]), mmss(w[1]))
    return {"band": band, "band_words": BAND_WORDS[band], "sure": sure, "sure_words": SURE_WORDS[sure], "pitch_words": pitch, "weak_words": weak,
            "caveat": W_CAVEAT, "beta": W_BETA}


# ---------------------------------------------------------------------------------------------- the engine (injectable for the tests)
def _unit(v):
    import numpy as np  # noqa: PLC0415
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else v


def _mixed(embs) -> bool:
    """More than one voice in one recording: with at least MIX_MIN_WIN windows, at least MIX_SHARE of the pairs of windows share almost nothing (cosine under MIX_PAIR). Provisional: not checked on real voices."""
    import numpy as np  # noqa: PLC0415
    if len(embs) < MIX_MIN_WIN:
        return False
    low = total = 0
    for a in range(len(embs)):
        for b in range(a + 1, len(embs)):
            total += 1
            low += 1 if float(np.dot(embs[a], embs[b])) < MIX_PAIR else 0
    return total > 0 and low / total >= MIX_SHARE


def engine_score(mine: str, ref: str, engine=None) -> dict:
    """The real measurement with the engine's own voicematch. `engine` is an object with VoiceMatch, read_audio, f0_median and SR (the tests pass a stand-in; the app imports the
    engine's). Raises Refused in words. VoiceMatch gets NO cache folder of its own choice: it is told a throw-away one that is not kept."""
    import numpy as np  # noqa: PLC0415
    if engine is None:
        try:
            from ryagram.voicematch import core, fbank, register  # noqa: PLC0415
        except Exception:  # noqa: BLE001
            raise Refused(W_NO_MODEL) from None
        engine = type("E", (), {"VoiceMatch": core.VoiceMatch, "read_audio": staticmethod(core.read_audio), "f0_median": staticmethod(register.f0_median), "SR": fbank.SR})
    sr = int(engine.SR)
    waves = {}
    for who, path in (("mine", mine), ("ref", ref)):
        try:
            w = np.asarray(engine.read_audio(path, 0.0, LOOK_S, None), dtype="float32")
        except FileNotFoundError:
            raise Refused(w_cant_open(who)) from None
        except Exception:  # noqa: BLE001
            raise Refused(w_unreadable(who)) from None
        if len(w) == 0:
            raise Refused(w_unreadable(who))
        if float(np.sqrt(np.mean(w.astype("float64") ** 2))) < SILENT_RMS:
            raise Refused(w_silent(who))
        if len(w) / sr < MIN_S:
            raise Refused(w_short(who, len(w) / sr))
        waves[who] = w
    wm, wr = waves["mine"], waves["ref"]
    dm, dr = len(wm) / sr, len(wr) / sr
    try:
        vm = engine.VoiceMatch(cache=os.path.join(os.environ.get("TEMP") or ".", "voicematch-nocache.sqlite3"))
    except TypeError:
        vm = engine.VoiceMatch()
    try:
        def windows(w):
            n, hop = int(WIN_S * sr), int(HOP_S * sr)
            if len(w) <= n:
                return [(0, len(w))]
            return [(s, s + n) for s in range(0, len(w) - n + 1, hop)]
        emb = lambda seg: _unit(np.asarray(vm.embed_wave(seg), dtype="float64"))      # noqa: E731
        try:
            em = [(a / sr, b / sr, emb(wm[a:b])) for a, b in windows(wm)]
            er = [emb(wr[a:b]) for a, b in windows(wr)]
        except Exception:  # noqa: BLE001
            raise Refused(W_NO_MODEL) from None
        if _mixed([e for _, _, e in em]):
            raise Refused(w_mixed("mine"))
        if _mixed(er):
            raise Refused(w_mixed("ref"))
        cm, cr = _unit(np.mean([e for _, _, e in em], axis=0)), _unit(np.mean(er, axis=0))
        sim = float(np.dot(cm, cr))
        wins = [(t0, t1, float(np.dot(e, cr))) for t0, t1, e in em]
        try:
            f0m, f0r = engine.f0_median(wm), engine.f0_median(wr)
        except Exception:  # noqa: BLE001
            f0m = f0r = None
    finally:
        try:
            vm.close()
        except Exception:  # noqa: BLE001
            pass
    return {"similarity": sim, "dur_mine": dm, "dur_ref": dr, "f0_mine": f0m, "f0_ref": f0r, "windows": wins}


def pick_sound_path() -> str | None:
    """The operating system's own file dialog for ONE sound or video file (its own process: tkinter must own its thread). A path on this computer, or None."""
    code = ("import tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "ft = [('Sound or video', '*.wav *.mp3 *.m4a *.flac *.ogg *.aac *.opus *.mp4 *.mkv *.mov *.webm *.m4v *.avi')]\n"
            "res = filedialog.askopenfilename(title='Choose a recording', filetypes=ft)\nimport json; print(json.dumps(res or ''))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]) or None
    except Exception:  # noqa: BLE001
        return None


class Service:
    """The two chosen files (paths are kept here and never leave this object) and the one comparison at a time."""

    def __init__(self, picker=None, scorer=None, exists=None):
        self._picker = picker or pick_sound_path
        self._exists = exists or os.path.isfile
        self._scorer = scorer or engine_score
        self._lock = threading.Lock()
        self._files = {"mine": None, "ref": None}
        self._busy = False

    def view(self) -> dict:
        return {"title": W_TITLE, "intro": W_INTRO, "rights": W_RIGHTS, "beta": W_BETA, "mine_label": W_MINE, "ref_label": W_REF,
                "mine": os.path.basename(self._files["mine"]) if self._files["mine"] else None,
                "ref": os.path.basename(self._files["ref"]) if self._files["ref"] else None,
                "none_chosen": W_NONE_CHOSEN, "busy": self._busy}

    def choose(self, which: str) -> dict:
        if which not in ("mine", "ref"):
            raise Refused(W_BAD)
        got = self._picker()
        if got and not str(got).lower().endswith(SOUND_EXTS):
            raise Refused(w_not_sound(which))
        if got:
            with self._lock:
                self._files[which] = str(got)
        return self.view()

    def compare(self) -> dict:
        with self._lock:
            if self._busy:
                raise Refused(W_BUSY)
            if not self._files["mine"] or not self._files["ref"]:
                raise Refused(W_NEED_BOTH if not (self._files["mine"] or self._files["ref"]) else (W_NEED_REF if self._files["mine"] else W_NEED_MINE))
            for who in ("mine", "ref"):
                if not self._exists(self._files[who]):
                    raise Refused(w_cant_open(who))
            self._busy = True
            mine, ref = self._files["mine"], self._files["ref"]
        try:
            try:
                raw = self._scorer(mine, ref)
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
        return {"result": plain_result(raw), **self.view()}


_SERVICE = {"s": None}


def service() -> Service:
    if _SERVICE["s"] is None:
        _SERVICE["s"] = Service()
    return _SERVICE["s"]


# ---------------------------------------------------------------------------------------------- the doors (the maker's handler calls these)
def get(path: str, query: str, send, send_json, auth, host_ok) -> bool:
    if not (path in ASSETS or path.startswith("/api/voicematch")):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    if path in ASSETS:
        if path == "/voicematch" and not auth(query_ok=True):
            return True
        if path != "/voicematch" and not host_ok():
            send_json(403, {"error": "no"})
            return True
        name, ctype = ASSETS[path]
        send(200, (PAGE_DIR / name).read_bytes(), ctype, VM_CSP)
        return True
    if not auth():
        return True
    if path == "/api/voicematch":
        send_json(200, service().view())
    else:
        send_json(404, {"error": "Not found."})
    return True


def post(path: str, body: dict, send_json) -> bool:
    if not path.startswith("/api/voicematch"):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    try:
        if path == "/api/voicematch/choose":
            if set(body) != {"which"}:
                raise Refused(W_BAD)
            send_json(200, service().choose(body["which"]))
        elif path == "/api/voicematch/compare":
            if body:
                raise Refused(W_BAD)
            send_json(200, service().compare())
        else:
            send_json(404, {"error": "Not found."})
    except Refused as e:
        send_json(400, {"error": str(e)})
    return True
