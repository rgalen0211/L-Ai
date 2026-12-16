"""Karaoke SING (BETA, Ryan-only first; WORKER worker-karaoke-solo-1204): solo play with the phone as the microphone, and coaching. Behind the same --karaoke switch.

THE FLOW. On the computer: choose your own timing file (.lrc); optionally the song's tune (FACES' melody text or a guide vocal you own). Press Use my phone: the computer
shows a home-Wi-Fi address and a code made new for each room (karaoke_phone.py). On the phone: Record. On the computer: Start. The computer counts in with beeps (karaoke_coach COUNT_HZ /
GO_HZ); at Go you press play on the song in YOUR OWN player, for example your own Spotify app, and your words scroll on the computer. Stop on the phone, Send, then Score.
Without a phone, a recording file on this computer can be chosen instead.

THE ANSWER. Timing per line always (from the count-in; with a tune, from FACES' core, which also gives pitch). Coaching always (karaoke_coach): steady or wobbly long notes,
slides, notes between two notes of the singer's own scale, fades, breaks, late or early lines; at most three tips, the best line, vibrato praised. A nudge (+/- seconds)
re-scores the same recording when the song was started a little late.

THE LYRICS RULE (in code). The words come ONLY from the file the person chooses; nothing is fetched, shipped, looked up or suggested; the words are shown on the computer's
page only (never sent to the phone room); nothing is kept: the recording is deleted when the person presses Done, picks another, or the room closes.
SPOTIFY: Ryagram does not connect to Spotify or any music service. The person plays the song in their own app. All words are FOR RYAN'S YES."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import karaoke_core as K      # noqa: E402
import karaoke_coach as C     # noqa: E402
import karaoke_phone as P     # noqa: E402
import maker_karaoke as MK    # noqa: E402
import karaoke_tone as TONE   # noqa: E402  FACES 12-06: Kind / Roast and hype

PAGE_DIR = HERE / "maker-karaoke"
ASSETS = {"/karaoke/sing": ("sing.html", "text/html; charset=utf-8"), "/karaoke/sing.js": ("sing.js", "text/javascript; charset=utf-8"),
          "/karaoke/sing.css": ("sing.css", "text/css; charset=utf-8")}
FX_JS = "/karaoke/sing-fx.js"   # GAMES 12-15: the voice-effects control of the Sing page, served only while the voice-effects switch is on
SR = 16000
NUDGE_MAX_S = 3.0
FFMPEG_TIMEOUT_S = 120

W_TITLE = "Karaoke (Beta): sing"
W_INTRO = ("Sing along to a song you play yourself, for example in your own Spotify app. Choose your timing file (.lrc). The song's tune is optional: "
           "with it, pitch is compared with the tune; without it, you still get timing and tips about your singing.")
W_SPOTIFY = "Ryagram does not connect to Spotify or any music app. You play the song yourself, in your own app, when the count says Go."
W_NEED_LRC = "The timing file is not chosen yet. Press Choose a file next to Timing file."
W_NEED_TAKE = "There is no recording yet. Send it from the phone, or choose a recording file on this computer, then press Score."
W_NO_LINES = "The timing file has no lines with times in it. Choose the song's .lrc timing file."
W_DONE = "Done. The recording was deleted."
W_MIC_SIZE = "That recording is empty or too long (about 10 minutes at most). Record again."
W_MIC_NOT_SOUND = "That is not a sound recording this app can read. Record again."
W_MIC_NAME = "Recorded on this computer"
W_NO_TAKE_TO_PLAY = "There is no recording to play. Sing first."
PLAY_TYPES = {".wav": "audio/wav", ".m4a": "audio/mp4", ".mov": "video/quicktime", ".3gp": "audio/3gpp", ".ogg": "audio/ogg", ".webm": "audio/webm",
              ".flac": "audio/flac", ".amr": "audio/amr", ".caf": "audio/x-caf", ".mp3": "audio/mpeg", ".aac": "audio/aac", ".mp4": "audio/mp4"}
W_TIMING_ONLY = "Pitch was not compared: no tune was chosen. Timing and tips only."
W_GO_FOUND = "The count-in was heard, so the timing is lined up with your song's start."
W_NEED_FFMPEG = "This recording is not a wav file, and this computer has no ffmpeg to read it. Save it as a wav file and choose it again."
W_NO_SOUND_TRACK = ("Your recording has no sound in it: it is a video recorded without the microphone. On a phone, let the browser use the "
                    "microphone in the phone's settings, then record again. Or record with the phone's voice recorder and choose that file.")
W_GUIDE = ("Play the tune quietly as a guide, on this computer only. It is not part of the score. If the phone hears it, your pitch can look closer "
           "than it was, so keep it quiet or wear headphones on the computer.")
GUIDE_GAIN = 0.05            # the guide notes' loudness on the computer (the count beeps are 0.5)
W_COACH_BETA = "Tips come from your own recording only. The limits are rough and have not been checked on real singing yet."

# PART OF THE SONG (walk 4, Ryan 12-06 10:59): score only the lines between two times, so a repeat test is about a minute. The part is cut from the timing file
# itself (part_lrc), so the words on the page, the colour wipe and the score all see only that part, with the part's start as time 0 (the count-in's Go).
PART_MIN_S = 5.0
W_PART_BAD = "Type the part as minutes and seconds, for example 1:05 to 2:05."
W_PART_ORDER = "The part must end after it starts and be at least 5 seconds long."
W_PART_EMPTY = "No line of the timing file starts inside this part. Choose other times."


def w_part_note(a: str, b: str) -> str:
    return (f"Only the lines from {a} to {b} are shown and scored. Before you press Start, set your own song to {a} and pause it; "
            "when the count says Go, press play.")


def ffmpeg_path() -> str | None:
    p = os.environ.get("FFMPEG_PATH", "")
    if p and Path(p).is_file():
        return p
    return shutil.which("ffmpeg")


def read_sound_any(path: str, which: str = "take"):
    """(samples, 16000). wav directly; anything else through ffmpeg (the app's own copy, FFMPEG_PATH), else the engine's reader, else refused in words."""
    if str(path).lower().endswith(".wav"):
        a, sr = MK.read_sound(path, which)
        return a, sr
    ff = ffmpeg_path()
    if ff:
        try:
            import ryagram_platform as RP      # noqa: PLC0415
            hide = RP.popen_group_kwargs(RP.current(), hide_window=True)
        except Exception:  # noqa: BLE001
            hide = {}
        try:
            r = subprocess.run([ff, "-nostdin", "-v", "error", "-i", str(path), "-t", str(MK.LOOK_S), "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                               capture_output=True, timeout=FFMPEG_TIMEOUT_S, **hide)
        except FileNotFoundError:
            raise MK.Refused(MK.w_cant_open(which)) from None
        except (OSError, subprocess.SubprocessError):
            raise MK.Refused(MK.w_unreadable(which)) from None
        if r.returncode != 0 or len(r.stdout) < 2:
            if P.has_sound(path, ff) is False:      # a video with no sound track: say so, not 'damaged' (Ryan's iPhone walk 12-05)
                raise MK.Refused(W_NO_SOUND_TRACK)
            raise MK.Refused(MK.w_unreadable(which))
        return np.frombuffer(r.stdout[: len(r.stdout) // 2 * 2], dtype="<i2").astype("float64") / 32768.0, SR
    try:
        return MK.read_sound(path, which)
    except MK.Refused as e:
        if str(e) == MK.w_need_wav(which):
            raise MK.Refused(W_NEED_FFMPEG) from None
        raise


def _resample(a, sr: int):
    if sr == SR:
        return np.asarray(a, dtype="float64")
    n = int(round(len(a) * SR / float(sr)))
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), np.asarray(a, dtype="float64"))


def score_take(take_path: str, lrc_text: str, target_path: str | None, nudge_s: float = 0.0, sound_reader=None, text_reader=None, part=None, tone: str = "kind") -> dict:
    """The measurement and the words. Raises MK.Refused in words. part = (a, b) seconds: only that part of the song (the take starts at its Go)."""
    sound_reader = sound_reader or read_sound_any
    text_reader = text_reader or MK.read_text
    if part:
        lrc_text = part_lrc(lrc_text, part[0], part[1])
    try:
        lines = K.parse_lrc(lrc_text)
    except K.KarError as e:
        raise MK.Refused(e.words) from None
    if not lines:
        raise MK.Refused(W_NO_LINES)
    a, sr = sound_reader(take_path, "take")
    x = _resample(a, sr)
    if len(x) == 0 or float(np.sqrt(np.mean(x * x))) < K.SILENT_RMS:
        raise MK.Refused(MK.W_TAKE_SILENT)
    go = C.find_go(x, SR)
    y = C.from_go(x, SR, go)
    if nudge_s:
        shift = int(round(abs(nudge_s) * SR))
        y = y[shift:] if nudge_s > 0 else np.concatenate([np.zeros(shift), y])
    if len(y) / SR < K.MIN_TAKE_S:
        raise MK.Refused(MK.w_short("%.1f" % (len(y) / SR)))
    contour = K.pitch_contour(y, SR)
    if sum(1 for f in contour if f is not None) < K.MIN_VOICED_FRAMES:
        share = C.bleed_share(K.contour_cents(contour), C.frame_rms(y, SR, len(contour)), lines) if go is not None else None   # needs the count-in: steady noise alone looks the same
        raise MK.Refused(C.W_NO_VOICE_LOUD if share is not None and share >= C.BLEED_SHARE else MK.W_NO_VOICE)
    rms = C.frame_rms(y, SR, len(contour))
    tune_res = None
    if target_path:
        if target_path.lower().endswith(MK.TEXT_EXTS):
            try:
                notes = K.parse_melody(text_reader(target_path, "target"))
                tgt = K.melody_contour(part_melody(notes, part[0], part[1]) if part else notes)
            except K.KarError as e:
                raise MK.Refused(e.words) from None
        else:
            ta, tsr = sound_reader(target_path, "target")
            tr = _resample(ta, tsr)
            if part:
                tr = tr[int(part[0] * SR):int(part[1] * SR)]
            tgt = K.pitch_contour(tr, SR)
        try:
            tune_res = K.score_take(contour, tgt, lines, SR, take_is_contour=True)
        except K.KarError as e:
            if e.code == "target_empty":
                raise MK.Refused(MK.W_NO_TUNE) from None
            raise MK.Refused(MK.W_FAILED) from None
    if tune_res is not None:
        lags = [ln["lag_s"] if ln["heard"] else None for ln in tune_res["lines"]]
        heard = [ln["heard"] for ln in tune_res["lines"]]
    else:
        ons = C.line_onsets(contour, lines)
        lags = [o.get("lag_s") for o in ons]
        heard = [o["heard"] for o in ons]
    co = C.coach(contour, rms, lines, lags)
    out = words(lines, lags, heard, tune_res, co, go is not None, nudge_s)
    out["play"] = play_spots(lines, lags, co.get("best"), go, nudge_s)
    out["play"].update(timeline(lines, lags, heard, co.get("best"), go, nudge_s, len(x) / SR))   # play.total_s + play.lines: the shape FACES' bar reads (12-06 11:52)
    metas = [{"heard": bool(heard[n]), "lag_s": lags[n], "pitch": (tune_res["lines"][n]["pitch"] or None) if tune_res is not None else None} for n in range(len(lines))]
    return TONE.decorate(out, TONE.clean_tone(tone), metas)        # Kind: unchanged; Roast and hype: lines ADDED beside the plain words


PLAY_PAD_S = 0.3
PLAY_MAX_LINE_S = 8.0


def play_spots(lines, lags, best, go, nudge_s: float) -> dict:
    """Where the computer plays the recording (Ryan 12-06 11:30 item 2): the song's 0:00 is at Go (+ the nudge) in the recording; the best line
    starts at its time plus how late it was sung, and ends at the next line (at most PLAY_MAX_LINE_S), with PLAY_PAD_S either side."""
    zero = (go or 0.0) + nudge_s
    spot = None
    if best:
        n = best - 1
        t = lines[n]["t"] + (lags[n] or 0.0)
        end = min(lines[n + 1]["t"] if n + 1 < len(lines) else lines[n]["t"] + LAST_LINE_S, lines[n]["t"] + PLAY_MAX_LINE_S) + (lags[n] or 0.0)
        spot = {"from_s": round(max(0.0, zero + t - PLAY_PAD_S), 2), "to_s": round(max(0.0, zero + end + PLAY_PAD_S), 2)}
    return {"best": spot}


def timeline(lines, lags, heard, best, go, nudge_s: float, total_s: float) -> dict:
    """The result timeline bar (12-06 11:47): one segment per line in the RECORDING's own time: from Go (+ the nudge) + the line's time + how late
    it was sung, to where the next line was sung (at most PLAY_MAX_LINE_S), clipped to the recording. best marks the best line. One entry per line, in order."""
    zero = nudge_s + (go or 0.0)
    segs = []
    for n, ln in enumerate(lines):
        lag = lags[n] or 0.0
        a = zero + ln["t"] + lag
        nxt = (lines[n + 1]["t"] + (lags[n + 1] or 0.0)) if n + 1 < len(lines) else (ln["t"] + LAST_LINE_S + lag)
        b = min(zero + nxt, a + PLAY_MAX_LINE_S)
        a, b = max(0.0, min(a, total_s)), max(0.0, min(b, total_s))   # a line after the take's end stays (empty at the end): lines[i] is result.lines[i]
        segs.append({"n": n + 1, "from_s": round(a, 2), "to_s": round(max(a, b), 2), "heard": bool(heard[n]), "best": best == n + 1})
    return {"total_s": round(total_s, 2), "lines": segs}


def words(lines, lags, heard, tune_res, co, go_found: bool, nudge_s: float) -> dict:
    rows = []
    for n, ln in enumerate(lines):
        head = "%s  %s" % (MK.mmss(ln["t"]), MK._short(ln["text"]))
        if not heard[n]:
            rows.append({"words": "%s: could not be heard clearly." % head})
            continue
        bits = []
        if lags[n] is not None:
            bits.append(MK._lag_words(lags[n]))
        else:
            bits.append("sung straight on from the line before")
        if tune_res is not None and tune_res["lines"][n]["pitch"]:
            bits.append(MK.PITCH_LINE[tune_res["lines"][n]["pitch"]])
        rows.append({"words": "%s: %s." % (head, ", ".join(bits))})
    timed = [v for v in lags if v is not None]
    if not timed:
        raise MK.Refused(MK.W_NO_LINE)
    mlag = float(np.median(timed))
    timing = "Timing: mostly on time." if abs(mlag) <= K.ON_TIME_S else "Timing: about %.1f seconds %s." % (abs(mlag), "late" if mlag > 0 else "early")
    out = {"timing_words": timing, "lines": rows, "tips": [t["words"] for t in co["tips"]], "steady_words": co["steady_words"], "vibrato_words": co["vibrato_words"], "bleed_words": co["bleed_words"],
           "go_words": W_GO_FOUND if go_found else C.W_GO_MISSING, "caveat": MK.W_CAVEAT, "beta": W_COACH_BETA, "nudge_s": nudge_s,
           "pitch_words": MK.PITCH_SONG[tune_res["pitch"]] if tune_res is not None and tune_res.get("pitch") else W_TIMING_ONLY}
    out["best_words"] = ("Best line: %s at %s." % (MK._short(lines[co["best"] - 1]["text"]), MK.mmss(lines[co["best"] - 1]["t"]))) if co["best"] else None
    if not out["tips"]:
        out["tips"] = ["No clear thing to work on in this take. Try a harder song, or sing it again for a steadier long note."]
    return out


# ---- the colour wipe on the computer's words (karaoke walk 12-05 item 3). Display only: the score reads the file through K.parse_lrc, which drops word tags.
LAST_LINE_S = 5.0            # a last line with no end stamp wipes over this long
WORD_TAG = K._WORDSTAMP


def _secs(stamp: str) -> float:
    mm, rest = stamp.strip("[]<>").split(":", 1)
    return int(mm) * 60 + float(rest.replace(":", "."))


def lrc_display(text: str, lines: list) -> list:
    """The parsed lines (K.parse_lrc) with, for the page's colour wipe, an end time and, when the file has word tags such as <00:12.50>, each word's start.
    end = the next line's start, a gap marker (a stamp with no words), or a closing word tag, whichever comes first; a last line with none gets LAST_LINE_S.
    words = [{t, w}] only when the tags are in order inside the line; otherwise None and the page wipes the whole line smoothly over its duration."""
    tagged, gaps = {}, []
    for raw in str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        s = raw.strip().lstrip(chr(0xFEFF))
        stamps, pos = [], 0
        while True:
            m = K._STAMP.match(s, pos)
            if not m:
                break
            stamps.append(_secs(m.group(0)))
            pos = m.end()
        if not stamps:
            continue
        rest = s[pos:]
        if not WORD_TAG.sub("", rest).strip():
            gaps.extend(stamps)
            continue
        cuts = list(WORD_TAG.finditer(rest))
        if not cuts:
            continue
        for t0 in stamps:
            words, close = [], None
            head = rest[:cuts[0].start()]
            if head.strip():
                words.append({"t": t0, "w": head})
            for i, m in enumerate(cuts):
                seg = rest[m.end(): cuts[i + 1].start() if i + 1 < len(cuts) else len(rest)]
                t = _secs(m.group(0))
                if seg.strip():
                    words.append({"t": t, "w": seg})
                elif words and i + 1 == len(cuts):
                    close = t
                elif words:
                    words[-1]["w"] += seg
            tagged[t0] = (words, close)
    out = []
    for i, ln in enumerate(lines):
        t = float(ln["t"])
        ends = [lines[i + 1]["t"]] if i + 1 < len(lines) else []
        ends += [g for g in gaps if g > t]
        words, close = tagged.get(t, (None, None))
        if close is not None and close > t:
            ends.append(close)
        end = float(min(ends)) if ends else t + LAST_LINE_S
        if words:
            ts = [w["t"] for w in words]
            joined = "".join(w["w"] for w in words).strip()
            if ts != sorted(ts) or ts[0] < t - 0.01 or ts[-1] >= end or joined != ln["text"]:
                words = None                      # tags out of order or outside the line: fall back to the smooth line wipe
            else:
                words = [{"t": float(w["t"]), "w": w["w"]} for w in words]
                words[0]["w"] = words[0]["w"].lstrip()
                words[-1]["w"] = words[-1]["w"].rstrip()
        out.append({"t": t, "text": ln["text"], "end": end, "words": words or None})
    return out


_PART_TIME = re.compile(r"^\s*(?:(\d{1,3}):)?(\d{1,2}(?:\.\d{1,3})?)\s*$")


def part_seconds(text) -> float:
    """'1:05', '1:05.5', '65' or '65.5' as seconds. Raises MK.Refused(W_PART_BAD)."""
    m = _PART_TIME.match(str(text or ""))
    if not m or (m.group(1) is not None and float(m.group(2)) >= 60):
        raise MK.Refused(W_PART_BAD)
    return int(m.group(1) or 0) * 60 + float(m.group(2))


def clock(t: float) -> str:
    t = max(0.0, float(t))
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:04.1f}".replace(".0", "") if s != int(s) else f"{int(m)}:{int(s):02d}"


def _stamp(t: float, open_: str = "[", close: str = "]") -> str:
    t = max(0.0, t)
    m, s = divmod(round(t, 2), 60)
    return f"{open_}{int(m):02d}:{s:05.2f}{close}"


def part_lrc(text: str, a: float, b: float) -> str:
    """The timing file cut to the part [a, b): every line whose stamp is inside it is kept with its stamps (and word tags) moved back by a, so the part starts at 0;
    lines outside are dropped; a gap marker at b - a ends the last kept line at the part's end. Nothing else of the file is kept."""
    out = []
    for raw in str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        s = raw.strip().lstrip(chr(0xFEFF))
        stamps, pos = [], 0
        while True:
            m = K._STAMP.match(s, pos)
            if not m:
                break
            stamps.append(_secs(m.group(0)))
            pos = m.end()
        keep = [t for t in stamps if a <= t < b]
        if not keep:
            continue
        rest = WORD_TAG.sub(lambda m: _stamp(_secs(m.group(0)) - a, "<", ">"), s[pos:])
        out.append("".join(_stamp(t - a) for t in keep) + rest)
    if out:
        out.append(_stamp(b - a))
    return "\n".join(out) + "\n"


def part_melody(notes, a: float, b: float) -> list:
    """FACES' melody notes [start, end, note] cut to the part and moved back by a."""
    return [[max(s, a) - a, min(e, b) - a, n] for s, e, n in notes if e > a and s < b]


def show_line(ln: dict) -> dict:
    return {"t": ln["t"], "text": ln["text"], "end": ln.get("end", ln["t"] + LAST_LINE_S), "words": ln.get("words")}


class SingService:
    """The chosen files (paths stay here), the phone room, and one score at a time. The words of the timing file go to the computer's page only."""

    def __init__(self, work_dir=None, picker=None, scorer=None, room_factory=None, exists=None):
        self._work = Path(work_dir) if work_dir else None
        self._picker = picker or MK.pick_path
        self._scorer = scorer or score_take
        self._room_factory = room_factory or (lambda work: P.Room(work).start())
        self._exists = exists or os.path.isfile
        self._lock = threading.Lock()
        self._lrc = None
        self._lrc_lines = []
        self._target = None
        self._guide = None
        self._take_file = None
        self._mic_file = None                 # a recording made by this computer's microphone: the app's own file, deleted on Done (a chosen file is the person's and is left alone)
        self._room = None
        self._busy = False
        self._part = None                     # (a, b) seconds, or None for the whole song
        self._fx = None                       # GAMES 12-15: the voice effects of this page (only while both switches are on)

    def work_dir(self) -> Path:
        if self._work is None:
            work = None
            for name in ("desktop_maker", "__main__"):            # the running maker's own --work-dir (the app folder's work folder)
                st = getattr(sys.modules.get(name), "STATE", None)
                if isinstance(st, dict) and st.get("work"):
                    work = Path(st["work"])
                    break
            if work is None:
                import tempfile  # noqa: PLC0415
                work = Path(tempfile.gettempdir())
            self._work = work / "karaoke"
        return self._work

    def view(self) -> dict:
        room = self._room.view() if self._room is not None else None
        return {"title": W_TITLE, "intro": W_INTRO, "spotify": W_SPOTIFY, "rights": MK.W_RIGHTS, "beta": W_COACH_BETA, "busy": self._busy,
                "names": {"lrc": os.path.basename(self._lrc) if self._lrc else None, "target": os.path.basename(self._target) if self._target else None,
                          "take": (W_MIC_NAME if (self._mic_file and self._take_file == self._mic_file) else os.path.basename(self._take_file)) if self._take_file else None},
                "none_chosen": MK.W_NONE_CHOSEN, "lines": [show_line(ln) for ln in self._shown_lines()],
                "part": ({"from": clock(self._part[0]), "to": clock(self._part[1]), "note": w_part_note(clock(self._part[0]), clock(self._part[1]))} if self._part else None),
                "count": {"count_hz": C.COUNT_HZ, "go_hz": C.GO_HZ, "beep_s": C.BEEP_S, "beeps": C.COUNT_BEEPS},
                "guide": (part_melody(self._guide, *self._part) if (self._guide and self._part) else self._guide), "guide_words": W_GUIDE, "guide_gain": GUIDE_GAIN,
                "phone": room, "has_take": bool(self._take_file or (self._room is not None and self._room.take_path)),
                **({"voicefx": self.fx().view()} if self.fx() is not None else {})}

    def _shown_lines(self) -> list:
        if not self._part or not self._lrc:
            return self._lrc_lines
        try:
            text = part_lrc(MK.read_text(self._lrc, "lrc"), *self._part)
            return lrc_display(text, K.parse_lrc(text))
        except (K.KarError, MK.Refused):
            return []

    def set_part(self, a_text, b_text) -> dict:
        """The part of the song to show and score; both empty = the whole song again."""
        if not str(a_text or "").strip() and not str(b_text or "").strip():
            with self._lock:
                self._part = None
            return self.view()
        if not self._lrc:
            raise MK.Refused(W_NEED_LRC)
        a, b = part_seconds(a_text), part_seconds(b_text)
        if not (b - a >= PART_MIN_S):
            raise MK.Refused(W_PART_ORDER)
        try:
            if not K.parse_lrc(part_lrc(MK.read_text(self._lrc, "lrc"), a, b)):
                raise MK.Refused(W_PART_EMPTY)
        except K.KarError:
            raise MK.Refused(W_PART_EMPTY) from None
        with self._lock:
            self._part = (a, b)
        return self.view()

    def choose(self, which: str) -> dict:
        if which not in ("lrc", "target", "take"):
            raise MK.Refused(MK.W_BAD)
        got = self._picker(which)
        if got:
            low = str(got).lower()
            ok = low.endswith(MK.LRC_EXTS) if which == "lrc" else (low.endswith(MK.SOUND_EXTS + MK.TEXT_EXTS) if which == "target" else low.endswith(MK.SOUND_EXTS))
            if not ok:
                raise MK.Refused(MK.w_wrong_type(which))
            if which == "lrc":
                try:
                    lrc_text = MK.read_text(str(got), "lrc")
                    lines = lrc_display(lrc_text, K.parse_lrc(lrc_text))
                except K.KarError as e:
                    raise MK.Refused(e.words) from None
                if not lines:
                    raise MK.Refused(W_NO_LINES)
                with self._lock:
                    self._lrc, self._lrc_lines = str(got), lines
                    self._part = None                 # a new timing file starts as the whole song
            elif which == "target":
                guide = None
                if low.endswith(MK.TEXT_EXTS):          # a melody text can be played as a guide; a recording is not (walk item 4)
                    try:
                        guide = [[float(a), float(b), float(m)] for a, b, m in K.parse_melody(MK.read_text(str(got), "target"))]
                    except (K.KarError, MK.Refused):
                        guide = None             # Score still says what is wrong with the file, as before
                with self._lock:
                    self._target, self._guide = str(got), guide
            else:
                with self._lock:
                    self._take_file = str(got)
                self._drop_mic()
                self._drop_fx()
        return self.view()

    def clear(self, which: str) -> dict:
        if which not in ("target", "take"):
            raise MK.Refused(MK.W_BAD)
        with self._lock:
            if which == "target":
                self._target = None
                self._guide = None
            else:
                self._take_file = None
        if which == "take":
            self._drop_mic()
            self._drop_fx()
        return self.view()

    def phone_open(self) -> dict:
        with self._lock:
            if self._room is None or self._room.state == "closed":
                try:
                    self._room = self._room_factory(self.work_dir())
                except P.Refused as e:
                    raise MK.Refused(str(e)) from None
        return self.view()

    def phone_close(self) -> dict:
        with self._lock:
            room, self._room = self._room, None
        if room is not None:
            room.close()
        return self.view()

    def done(self) -> dict:
        """The person is finished with this take: the phone's recording is deleted (a file they chose on this computer is theirs and is left alone)."""
        if self._room is not None:
            self._room.discard()
        with self._lock:
            self._take_file = None
        self._drop_mic()
        self._drop_fx()
        v = self.view()
        v["msg"] = W_DONE
        return v

    def _drop_mic(self) -> None:
        """Deletes this computer's microphone recording unless it is still the take in use."""
        with self._lock:
            old = self._mic_file if self._mic_file != self._take_file else None
            if old is not None:
                self._mic_file = None
        if old is not None:
            Path(old).unlink(missing_ok=True)

    def mic_take(self, stream, n: int, ctype: str) -> dict:
        """A recording from this computer's microphone (the Sing page records it with the count-in inside). The same limits and content check as
        the phone room: at most P.MAX_TAKE_BYTES, a sound type, and the CONTENT must be sound. It replaces any earlier take. The caller has checked
        the size BEFORE calling (nothing is read when it is wrong)."""
        base = (ctype or "").split(";", 1)[0].strip().lower()
        work = self.work_dir()
        work.mkdir(parents=True, exist_ok=True)
        part = work / ("karaoke-mic-" + os.urandom(8).hex() + ".part")
        left, head = n, b""
        with open(part, "wb") as f:
            while left > 0:
                chunk = stream.read(min(1 << 16, left))
                if not chunk:
                    break
                if len(head) < 16:
                    head += chunk[: 16 - len(head)]
                f.write(chunk)
                left -= len(chunk)
        ext = P.sniff(head) if left == 0 else None
        if left > 0 or ext is None or (base not in P.TAKE_TYPES and base not in P.LOOSE_TYPES):
            part.unlink(missing_ok=True)
            raise MK.Refused(W_MIC_SIZE if left > 0 else W_MIC_NOT_SOUND)
        got = part.with_suffix(ext)
        part.rename(got)
        with self._lock:
            if self._busy:
                busy = True
            else:
                busy = False
                self._take_file = self._mic_file = str(got)
        if busy:
            got.unlink(missing_ok=True)
            raise MK.Refused(MK.W_BUSY)
        self._drop_mic()
        self._drop_fx()
        for old in work.glob("karaoke-mic-*"):                 # any earlier microphone recording is not the take any more
            if str(old) != self._mic_file:
                old.unlink(missing_ok=True)
        return self.view()

    def current_take(self):
        """The take now in use (the phone's, this computer's microphone, or a chosen file), or None."""
        with self._lock:
            return str(self._room.take_path) if (self._room is not None and self._room.take_path) else self._take_file

    def fx(self):
        """GAMES 12-15: the voice effects for the take on this page (tools/karaoke_sing_fx.py); None unless both switches are on (the module is not imported otherwise)."""
        if not MK._fx_on():
            return None
        if self._fx is None:
            import karaoke_sing_fx as SFX  # noqa: PLC0415
            self._fx = SFX.SingFx(self.current_take, self.work_dir)
        return self._fx

    def _drop_fx(self) -> None:
        if self._fx is not None:
            self._fx.drop()

    def take_audio(self):
        """The CURRENT take (the phone's, this computer's microphone, or a chosen file) for the computer's own page to play. Never sent to the phone."""
        with self._lock:
            take = str(self._room.take_path) if (self._room is not None and self._room.take_path) else self._take_file
        if not take or not self._exists(take):
            raise MK.Refused(W_NO_TAKE_TO_PLAY)
        p = Path(take)
        return p.read_bytes(), PLAY_TYPES.get(p.suffix.lower(), "application/octet-stream")

    def score(self, nudge_s: float = 0.0, tone: str = "kind") -> dict:
        if isinstance(nudge_s, bool):
            raise MK.Refused(MK.W_BAD)
        try:
            nudge_s = float(nudge_s)
        except (TypeError, ValueError):
            raise MK.Refused(MK.W_BAD) from None
        if not (-NUDGE_MAX_S <= nudge_s <= NUDGE_MAX_S) or nudge_s != nudge_s:
            raise MK.Refused(MK.W_BAD)
        with self._lock:
            if self._busy:
                raise MK.Refused(MK.W_BUSY)
            if not self._lrc:
                raise MK.Refused(W_NEED_LRC)
            take = str(self._room.take_path) if (self._room is not None and self._room.take_path) else self._take_file
            if not take:
                raise MK.Refused(W_NEED_TAKE)
            for which, p in (("lrc", self._lrc), ("take", take)) + ((("target", self._target),) if self._target else ()):
                if not self._exists(p):
                    raise MK.Refused(MK.w_cant_open(which))
            self._busy = True
            lrc, target, part = self._lrc, self._target, self._part
        try:
            try:
                kw = {}
                if part:
                    kw["part"] = part
                if TONE.clean_tone(tone) != "kind":
                    kw["tone"] = TONE.clean_tone(tone)
                res = self._scorer(take, MK.read_text(lrc, "lrc"), target, nudge_s, **kw)
            except MK.Refused:
                raise
            except Exception:  # noqa: BLE001
                raise MK.Refused(MK.W_FAILED) from None
        finally:
            with self._lock:
                self._busy = False
        return {"result": res, **self.view()}


_SERVICE = {"s": None}


def service() -> SingService:
    if _SERVICE["s"] is None:
        _SERVICE["s"] = SingService()
        import atexit  # noqa: PLC0415
        atexit.register(close_all)              # the app closing also closes the room and deletes the phone's recording
    return _SERVICE["s"]


def handles(path: str) -> bool:
    return path in ASSETS or path == FX_JS or path.startswith("/api/karaoke/sing")


def get(path: str, query: str, send, send_json, auth, host_ok) -> bool:
    if not handles(path):
        return False
    if path == FX_JS:
        if not MK._fx_on() or not host_ok():
            send_json(404, {"error": "Not found."})
            return True
        send(200, (PAGE_DIR / "sing-fx.js").read_bytes(), "text/javascript; charset=utf-8", MK.KAR_CSP)
        return True
    if path in ASSETS:
        if path == "/karaoke/sing" and not auth(query_ok=True):
            return True
        if path != "/karaoke/sing" and not host_ok():
            send_json(403, {"error": "no"})
            return True
        name, ctype = ASSETS[path]
        send(200, (PAGE_DIR / name).read_bytes(), ctype, MK.KAR_CSP)
        return True
    if not auth():
        return True
    if path == "/api/karaoke/sing":
        send_json(200, service().view())
    elif path == "/api/karaoke/sing/take-audio":
        try:
            body, ctype = service().take_audio()
        except MK.Refused as e:
            send_json(400, {"error": str(e)})
            return True
        send(200, body, ctype, MK.KAR_CSP)
    elif path == "/api/karaoke/sing/fx-audio" and service().fx() is not None:
        try:
            body, ctype = service().fx().audio()
        except MK.Refused as e:
            send_json(400, {"error": str(e)})
            return True
        send(200, body, ctype, MK.KAR_CSP)
    else:
        send_json(404, {"error": "Not found."})
    return True


def post(path: str, body: dict, send_json) -> bool:
    if not path.startswith("/api/karaoke/sing"):
        return False
    s = service()
    try:
        if path == "/api/karaoke/sing/choose" and set(body) == {"which"}:
            send_json(200, s.choose(body["which"]))
        elif path == "/api/karaoke/sing/clear" and set(body) == {"which"}:
            send_json(200, s.clear(body["which"]))
        elif path == "/api/karaoke/sing/phone" and set(body) == {"open"} and isinstance(body["open"], bool):
            send_json(200, s.phone_open() if body["open"] else s.phone_close())
        elif path == "/api/karaoke/sing/score" and set(body) <= {"nudge_s", "tone"} and isinstance(body.get("tone", "kind"), str) and len(body.get("tone", "")) <= 12:
            send_json(200, s.score(body.get("nudge_s", 0.0), body.get("tone", "kind")))
        elif path == "/api/karaoke/sing/done" and not body:
            send_json(200, s.done())
        elif path == "/api/karaoke/sing/voicefx" and s.fx() is not None:
            r = s.fx().make(body)
            send_json(200, {**r, **s.view()})
        elif path == "/api/karaoke/sing/part" and set(body) == {"from", "to"} and all(isinstance(body[k], str) and len(body[k]) <= 12 for k in ("from", "to")):
            send_json(200, s.set_part(body["from"], body["to"]))
        elif path in ("/api/karaoke/sing/choose", "/api/karaoke/sing/clear", "/api/karaoke/sing/phone", "/api/karaoke/sing/score", "/api/karaoke/sing/done", "/api/karaoke/sing/part"):
            raise MK.Refused(MK.W_BAD)
        else:
            send_json(404, {"error": "Not found."})
    except MK.Refused as e:
        send_json(400, {"error": str(e)})
    return True


def close_all() -> None:
    """The app is closing: the room closes and the phone's recording is deleted."""
    s = _SERVICE["s"]
    if s is not None:
        s.phone_close()
        with s._lock:
            mic, s._mic_file = s._mic_file, None
            if s._take_file == mic:
                s._take_file = None
        if mic:
            Path(mic).unlink(missing_ok=True)
        if s._fx is not None:
            s._fx.drop()
            import karaoke_sing_fx as SFX  # noqa: PLC0415
            SFX.sweep(s.work_dir())


def post_take(n: int, ctype: str, stream, send_json, close) -> None:
    """POST /api/karaoke/sing/take: the raw recording from this computer's microphone. The maker has checked its token. A wrong size is refused
    BEFORE anything is read (and the connection is closed after the words)."""
    if n <= 0 or n > P.MAX_TAKE_BYTES:
        close()
        send_json(400, {"error": W_MIC_SIZE})
        return
    try:
        send_json(200, service().mic_take(stream, n, ctype))
    except MK.Refused as e:
        send_json(400, {"error": str(e)})
