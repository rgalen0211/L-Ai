"""Karaoke core (BETA, Ryan-only first): how close a sung take was to a song's tune and timing. Pure numpy, no model, no network, nothing kept.

WHAT IT MEASURES. Pitch (a contour: one pitch per 25 ms, or none where nothing is sung) and timing (when each line of the person's own timing file was started). It does NOT
say who is singing and it is NOT speaker identity: no voice print, no embedding is made.

HOW. The take's contour and the target's contour (a melody file, or the contour of a guide vocal) are lined up with a banded DTW (so small slips in timing are forgiven but a
slip of seconds is not). The pitch is compared KEY-FREE: the median offset in cents between the two is removed first, so singing the same tune higher or lower is not punished;
a single frame an octave away is folded back. Each line of the timing file gets a timing word, a pitch word and a confidence word.

EVERY NUMBER BELOW IS PROVISIONAL: chosen on synthetic tones only, NOT checked on real singing. The screen says so. All words are FOR RYAN'S YES."""
from __future__ import annotations

import math
import re

import numpy as np

# ---- constants (PROVISIONAL: synthetic tones only, not checked on real singing)
HOP_S = 0.025                    # one pitch per 25 ms
WIN_S = 0.030                    # YIN integration window
F_MIN, F_MAX = 60.0, 900.0       # the range looked at (Hz)
YIN_THRESH = 0.15                # a dip this low in the normalised difference is a voiced frame
FRAME_RMS_MIN = 0.003            # a frame quieter than this is silence
SILENT_RMS = 1e-4                # a whole recording quieter than this has no sound in it
MIN_TAKE_S = 1.5                 # a take shorter than this is not scored
MIN_VOICED_FRAMES = 8            # fewer voiced frames (0.2 s) than this: no voiced sound found
BAND_S = 2.0                     # DTW band: the take may slip against the tune by up to this many seconds either way
STEP_COST = 5.0                  # a small cost for every stretching step so the straight path is preferred (cents)
MISMATCH_COST = 400.0            # one frame voiced in one contour and silent in the other (cents)
ON_CENTS, OFF_CENTS = 50.0, 150.0           # median absolute error: up to 50 'on', up to 150 'a little off', more 'lost'
ON_TIME_S, LATE_S = 0.25, 0.60              # a line start within 0.25 s 'on time'; within 0.6 s 'a little'; beyond that 'well'
LINE_MIN_FRAMES = 8              # a line needs this many matched voiced frames (0.2 s) to be judged
LINE_HIGH_S, LINE_MID_S = 1.5, 0.6          # matched voiced seconds for 'fairly sure' and 'somewhat sure'
LAST_LINE_S = 8.0                # the last line of the timing file is looked at for this long
MAX_LRC_LINES = 2000
MAX_NOTES = 20000


class KarError(ValueError):
    """A plain sentence for the person (words) with a short code the app maps to its own sentence."""

    def __init__(self, code: str, words: str = ""):
        super().__init__(words or code)
        self.code = code
        self.words = words or code


# ---- the words of the two file readers (FOR RYAN'S YES)
W_LRC_EMPTY = "The timing file has no timed lines in it. Choose a timing file (.lrc) whose lines start with a time such as [00:12.50]."
W_LRC_ORDER = "In the timing file, line %d does not start after the line before it. Fix the order of the times in the file, or choose another timing file."
W_MEL_BAD = "Line %d of the melody file is not three numbers (start seconds, end seconds, note number). Fix that line, or choose another melody file."
W_MEL_EMPTY = "The melody file has no notes in it. Choose a melody file with one note on each line: start seconds, end seconds, note number."


# ---------------------------------------------------------------------------------------------- the timing file
_STAMP = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")
_WORDSTAMP = re.compile(r"<\d{1,3}:\d{2}(?:[.:]\d{1,3})?>")


def parse_lrc(text: str) -> list:
    """The timed lines of an .lrc file as [{t: seconds, text: str}, ...] in time order. Several stamps on one line repeat the line. Tags such as [ar:...] are ignored, and so is a
    stamp with no words after it (a gap marker). Raises KarError(words) when no line has words or when the times do not strictly increase."""
    entries = []           # (t, text, file line number, stamps on that line)
    for n, raw in enumerate(str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n"), start=1):
        s = raw.strip().lstrip(chr(0xFEFF))
        stamps = []
        pos = 0
        while True:
            m = _STAMP.match(s, pos)
            if not m:
                break
            frac = m.group(3)
            t = int(m.group(1)) * 60 + int(m.group(2)) + (int(frac) / (10 ** len(frac)) if frac else 0.0)
            stamps.append(t)
            pos = m.end()
        if not stamps:
            continue
        words = _WORDSTAMP.sub("", s[pos:]).strip()
        if not words:
            continue
        for t in stamps:
            entries.append((t, words, n, len(stamps)))
    if not entries:
        raise KarError("lrc_empty", W_LRC_EMPTY)
    if len(entries) > MAX_LRC_LINES:
        raise KarError("lrc_empty", W_LRC_EMPTY)
    multi = any(e[3] > 1 for e in entries)
    if multi:
        entries.sort(key=lambda e: e[0])
    for k in range(1, len(entries)):
        if entries[k][0] <= entries[k - 1][0]:
            raise KarError("lrc_order", W_LRC_ORDER % entries[k][2])
    return [{"t": float(t), "text": words} for t, words, _n, _c in entries]


# ---------------------------------------------------------------------------------------------- pitch
def hz_to_cents(hz: float, ref: float = 440.0) -> float:
    """Cents above ref (1200 per octave)."""
    return 1200.0 * math.log2(float(hz) / ref)


def midi_to_hz(note: float) -> float:
    return 440.0 * 2.0 ** ((float(note) - 69.0) / 12.0)


def pitch_contour(samples, sr: int) -> list:
    """One pitch in Hz per 25 ms frame (frame k is centred at k * 0.025 s), None where the frame is silent or has no steady pitch. YIN style: the cumulative-mean-normalised
    difference function, first dip under YIN_THRESH, parabolic refinement. Voice range 60 to 900 Hz."""
    x = np.asarray(samples, dtype="float64").ravel()
    sr = int(sr)
    hop = max(1, int(round(HOP_S * sr)))
    w = max(8, int(round(WIN_S * sr)))
    tmax = int(sr / F_MIN)
    tmin = max(2, int(sr / F_MAX))
    total = w + tmax + 2
    n_frames = len(x) // hop
    out = [None] * n_frames
    if n_frames == 0:
        return out
    pad = total // 2
    xp = np.concatenate([np.zeros(pad), x, np.zeros(total)])
    nfft = 1
    while nfft < total * 2:
        nfft *= 2
    for k in range(n_frames):
        seg = xp[k * hop: k * hop + total]
        a = seg[:w]
        e0 = float(np.dot(a, a))
        if math.sqrt(e0 / w) < FRAME_RMS_MIN:
            continue
        cs = np.concatenate([[0.0], np.cumsum(seg * seg)])
        etau = cs[w: w + tmax + 1] - cs[0: tmax + 1]               # energy of seg[tau: tau + w]
        r = np.fft.irfft(np.conj(np.fft.rfft(a, nfft)) * np.fft.rfft(seg, nfft), nfft)[: tmax + 1]
        d = e0 + etau - 2.0 * r
        d[0] = 0.0
        run = np.cumsum(d[1:])
        cm = np.ones(tmax + 1)
        cm[1:] = d[1:] * np.arange(1, tmax + 1) / np.maximum(run, 1e-12)
        tau = 0
        t = tmin
        while t < tmax:
            if cm[t] < YIN_THRESH:
                while t + 1 < tmax and cm[t + 1] < cm[t]:
                    t += 1
                tau = t
                break
            t += 1
        if tau == 0:
            continue
        if 1 <= tau < tmax:
            s0, s1, s2 = cm[tau - 1], cm[tau], cm[tau + 1]
            den = s0 - 2.0 * s1 + s2
            better = tau + 0.5 * (s0 - s2) / den if abs(den) > 1e-12 else float(tau)
        else:
            better = float(tau)
        if better > 0:
            out[k] = float(sr / better)
    return out


def contour_cents(contour) -> np.ndarray:
    """A contour (Hz or None per frame) as cents above 440 Hz, nan where there is no pitch."""
    return np.array([np.nan if f is None else hz_to_cents(f) for f in contour], dtype="float64")


# ---------------------------------------------------------------------------------------------- the target melody
def parse_melody(text: str) -> list:
    """A melody as text: one note per line, start seconds, end seconds, note number (69 is the A above middle C); comma, tab or space between; a line starting with # is a comment.
    Returns [(start_s, end_s, midi)]. Raises KarError(words)."""
    notes = []
    header = False
    for n, raw in enumerate(str(text).replace("\r\n", "\n").replace("\r", "\n").split("\n"), start=1):
        s = raw.strip().lstrip(chr(0xFEFF))
        if not s or s.startswith("#"):
            continue
        parts = [p for p in re.split(r"[,\t; ]+", s) if p]
        try:
            if len(parts) != 3:
                raise ValueError
            a, b, m = float(parts[0]), float(parts[1]), float(parts[2])
            if not (0 <= a < b < 36000 and 0 <= m <= 127):
                raise ValueError
        except ValueError:
            if len(parts) == 3 and not notes and not header and not re.match(r"^[\d.+-]", parts[0]):
                header = True
                continue                                   # one header row such as start,end,note
            raise KarError("mel_bad", W_MEL_BAD % n) from None
        notes.append((a, b, m))
        if len(notes) > MAX_NOTES:
            raise KarError("mel_bad", W_MEL_BAD % n)
    if not notes:
        raise KarError("mel_empty", W_MEL_EMPTY)
    return notes


def melody_contour(notes) -> list:
    """The contour (Hz or None per 25 ms frame) a melody asks for. A frame belongs to the note that covers its centre time."""
    end = max(b for _a, b, _m in notes)
    n = int(end / HOP_S) + 1
    out = [None] * n
    for a, b, m in notes:
        hz = midi_to_hz(m)
        for k in range(int(math.ceil(a / HOP_S)), min(n, int(b / HOP_S) + 1)):
            if a <= k * HOP_S < b:
                out[k] = hz
    return out


# ---------------------------------------------------------------------------------------------- aligning and scoring
def _fold(c):
    """Cents folded into [-600, 600): an octave (or two) away counts as no error at all."""
    return (np.asarray(c, dtype="float64") + 600.0) % 1200.0 - 600.0


def dtw_path(a: np.ndarray, b: np.ndarray, band: int, step: float = STEP_COST, miss: float = MISMATCH_COST) -> list:
    """Banded DTW between two cents contours of equal length (nan = no pitch). Cell cost: |folded cents difference| when both have pitch, 0 when neither, `miss` when one has.
    The path stays within `band` frames of the straight diagonal; non-diagonal steps cost `step`. Returns [(i, j)] from (0, 0) to the end."""
    n = len(a)
    width = 2 * band + 1
    inf = float("inf")
    prev = None
    ptr = np.zeros((n, width), dtype="uint8")
    al = [None if v != v else float(v) for v in a]
    bl = [None if v != v else float(v) for v in b]
    for i in range(n):
        lo = i - band
        row = [inf] * width
        for k in range(width):
            j = lo + k
            if j < 0 or j >= n:
                continue
            ai, bj = al[i], bl[j]
            if ai is not None and bj is not None:
                c = abs((ai - bj + 600.0) % 1200.0 - 600.0)
            elif ai is not None or bj is not None:
                c = miss
            else:
                c = 0.0
            if i == 0 and j == 0:
                row[k] = c
                continue
            best, which = inf, 0
            if prev is not None:
                # up-left (i-1, j-1) sits at index k in the previous row's frame (its lo is lo-1), up (i-1, j) at k+1
                if prev[k] < best:
                    best, which = prev[k], 0
                if k + 1 < width and prev[k + 1] + step < best:
                    best, which = prev[k + 1] + step, 1
            if k - 1 >= 0 and row[k - 1] + step < best:
                best, which = row[k - 1] + step, 2
            if best < inf:
                row[k] = best + c
                ptr[i, k] = which
        prev = row
    i, j = n - 1, n - 1
    k = j - (i - band)
    path = [(i, j)]
    while (i, j) != (0, 0):
        w = ptr[i, k]
        if w == 0:
            i, j = i - 1, j - 1
        elif w == 1:
            i, j = i - 1, j
        else:
            j = j - 1
        k = j - (i - band)
        path.append((i, j))
        if k < 0 or k >= width:
            break
    path.reverse()
    return path


def _word_pitch(cents: float) -> str:
    return "on" if cents <= ON_CENTS else ("a little off" if cents <= OFF_CENTS else "lost")


def _sure(frames: int) -> str:
    s = frames * HOP_S
    return "high" if s >= LINE_HIGH_S else ("mid" if s >= LINE_MID_S else "low")


def score_take(take, target, lrc, sr: int = 16000, take_is_contour: bool = False) -> dict:
    """Score a take against a target.
    take:   audio samples (floats), or with take_is_contour a contour list (Hz or None per 25 ms).
    target: a contour list (Hz or None per 25 ms), from melody_contour(...) or pitch_contour(guide audio).
    lrc:    parse_lrc(...) result.
    Returns {lines: [{t, text, heard, pitch, pitch_cents, timing, lag_s, sure}], pitch, timing, offset_cents, best, retry, sure, voiced_s, silent: bool}.
    Raises KarError(code): take_silent, take_short, take_no_voice, target_empty."""
    if take_is_contour:
        tk = list(take)
        dur = len(tk) * HOP_S
        rms = 1.0
    else:
        x = np.asarray(take, dtype="float64").ravel()
        dur = len(x) / float(sr)
        rms = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
        tk = None
    if rms < SILENT_RMS:
        raise KarError("take_silent")
    if dur < MIN_TAKE_S:
        raise KarError("take_short", "%.1f" % dur)
    if tk is None:
        tk = pitch_contour(x, sr)
    tc = contour_cents(tk)
    gc = contour_cents(target)
    if int(np.sum(~np.isnan(tc))) < MIN_VOICED_FRAMES:
        raise KarError("take_no_voice")
    if int(np.sum(~np.isnan(gc))) < MIN_VOICED_FRAMES:
        raise KarError("target_empty")
    size = max(len(tc), len(gc))
    tc = np.concatenate([tc, np.full(size - len(tc), np.nan)])
    gc = np.concatenate([gc, np.full(size - len(gc), np.nan)])
    # key-free: remove the median offset (the first pass from the whole contours), line up, then take the offset again from the lined-up voiced pairs
    off = float(np.nanmedian(tc) - np.nanmedian(gc))
    band = max(1, int(round(BAND_S / HOP_S)))
    path = dtw_path(gc, tc - off, band)
    pairs = [(i, j) for i, j in path if not (np.isnan(tc[j]) or np.isnan(gc[i]))]            # i = target frame, j = take frame
    if pairs:
        err0 = _fold(np.array([tc[j] - gc[i] - off for i, j in pairs]))
        off += float(np.median(err0))
    by_target = {}
    for i, j in pairs:
        by_target.setdefault(i, []).append(j)
    starts = [ln["t"] for ln in lrc]
    lines = []
    for n, ln in enumerate(lrc):
        t0 = ln["t"]
        t1 = lrc[n + 1]["t"] if n + 1 < len(lrc) else t0 + LAST_LINE_S
        f0, f1 = int(round(t0 / HOP_S)), int(round(t1 / HOP_S))
        errs, first, used = [], None, set()          # used: the distinct frames of the TAKE this line was matched to (the alignment can lean many tune frames on a few sung ones)
        for i in range(f0, min(f1, size)):
            if i in by_target:
                if first is None:
                    first = (i, min(by_target[i]))
                for j in by_target[i]:
                    used.add(j)
                    errs.append(abs(float(_fold(tc[j] - gc[i] - off))))
        row = {"t": t0, "text": ln["text"], "heard": False, "pitch": None, "pitch_cents": None, "timing": None, "lag_s": None, "sure": "low"}
        if len(used) >= LINE_MIN_FRAMES and first is not None:
            med = float(np.median(errs))
            lag = (first[1] - first[0]) * HOP_S
            row.update(heard=True, pitch=_word_pitch(med), pitch_cents=med, lag_s=lag, sure=_sure(len(used)),
                       timing="on time" if abs(lag) <= ON_TIME_S else ("late" if lag > 0 else "early"))
        lines.append(row)
    heard = [r for r in lines if r["heard"]]
    voiced_s = float(np.sum(~np.isnan(tc))) * HOP_S
    res = {"lines": lines, "offset_cents": off, "voiced_s": voiced_s, "silent": False, "pitch": None, "timing": None, "best": None, "retry": None, "sure": "low", "lag_s": None}
    if not heard:
        return res
    med_all = float(np.median([r["pitch_cents"] for r in heard]))
    res["pitch"] = _word_pitch(med_all)
    lags = [r["lag_s"] for r in heard]
    mlag = float(np.median(lags))
    res["lag_s"] = mlag
    res["timing"] = "on time" if abs(mlag) <= ON_TIME_S else ("late" if mlag > 0 else "early")
    res["timing_spread"] = float(np.max(lags) - np.min(lags))
    res["best"] = min(heard, key=lambda r: (r["pitch_cents"] + 100.0 * abs(r["lag_s"]), r["t"]))
    worst = max(heard, key=lambda r: (r["pitch_cents"] + 100.0 * abs(r["lag_s"]), -r["t"]))
    res["retry"] = worst if worst is not res["best"] else None
    res["sure"] = _sure(sum(1 for _ in pairs))
    return res
