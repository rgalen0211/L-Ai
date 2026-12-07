"""Karaoke coaching (BETA, Ryan-only first; WORKER worker-karaoke-solo-1204 on FACES' core). Pure numpy, no model, no network, nothing kept.

THREE THINGS, all from the person's OWN recording (no song audio, no lyrics source, nothing from any music service):
  1. THE COUNT-IN.  The PC plays three short beeps (COUNT_HZ, one a second) and a higher Go beep (GO_HZ) at the song's 0:00. The phone records them with the singing, so
     the take can be lined up with the timing file without any shared clock. find_go() finds that pattern (at least two count beeps a second apart, then Go). Not found:
     the take is used as it is and the result says timing is rough.
  2. TIMING WITH NO TUNE.  Each line's start is where a sung run begins nearest the timing file's time (line_onsets()). With a tune, FACES' core does timing and pitch.
  3. SELF-COACHING.  What can be said about singing with no song data: whether long notes were STEADY (wobble), whether they SLID (drift), whether they sat on a note of
     the singer's OWN scale (key-free: the grid is lined up with the singer's own held notes, so a whole song a little sharp is not punished), whether a line FADED at the
     end, and whether there was a BREAK inside a line. coach() turns that into at most three tips in plain words, and the best line.

EVERY NUMBER BELOW IS PROVISIONAL: chosen on synthetic tones only, NOT checked on real singing. The screen says so. All words are FOR RYAN'S YES."""
from __future__ import annotations

import math

import numpy as np

import karaoke_core as K

# ---- the count-in (the PC page plays exactly these; karaoke-solo.js reads them from the view)
COUNT_HZ, GO_HZ = 880.0, 1320.0
BEEP_S = 0.15
COUNT_BEEPS = 3                  # at -3, -2 and -1 seconds; Go at 0
GO_HOP_S = 0.01
TONE_SHARE = 0.5                 # a frame is a beep when this share of its energy is at the beep's frequency
TONE_RMS_MIN = 0.002
GO_MIN_S, COUNT_MIN_S = 0.06, 0.06
COUNT_GAP_S, COUNT_SLACK_S = 1.0, 0.12
COUNT_NEEDED = 2                 # of the three count beeps, this many must be heard before Go
AFTER_GO_SKIP_S = 0.25           # the Go beep itself is not singing

# ---- timing with no tune
ONSET_BEFORE_S, ONSET_AFTER_S = 1.0, 1.5      # a line's start is looked for this long before and after its time
ONSET_GAP_S = 0.15                            # a run counts as a NEW start after at least this much unvoiced

# ---- self-coaching (PROVISIONAL)
HOLD_MIN_S = 0.40                # a held note: at least this long ...
NOTE_JUMP_CENTS = 120.0          # ... with no jump bigger than this between neighbouring frames (a new note)
WOBBLE_CENTS = 35.0              # standard deviation above this: 'wobbled'
DRIFT_CENTS = 45.0               # end minus start above this: 'slid'
OFF_GRID_CENTS = 30.0            # mean distance from the singer's own scale above this: 'between two notes' (needs GRID_MIN_NOTES held notes in the take)
GRID_MIN_NOTES = 4
FADE_SHARE = 0.45                # the last third of a line's voiced frames this much quieter than the first third: 'faded'
GAP_MIN_S, GAP_MAX_S = 0.35, 1.5 # an unvoiced stretch inside a line this long: 'a break'
LATE_TIP_S = 0.35
MAX_TIPS = 3
VIBRATO_HZ = (4.5, 7.5)          # a REGULAR swing at this rate is vibrato (a skill), not a wobble
VIBRATO_CORR = 0.5               # how regular: the autocorrelation peak inside that rate

W_GO_MISSING = ("The count-in beeps were not heard in the recording, so the timing is rough. Next time, press Record on the phone first, "
                "then Start on the computer, and keep the phone where it can hear the computer.")


BLEED_SHARE = 0.35               # the quiet part of the take (the intro, else where nobody sings) this loud next to the singing: the song is in the recording
BLEED_INTRO_MIN_S = 1.0          # an intro at least this long (Go to the first line) is the quiet reference; else the unvoiced frames are
W_BLEED = ("The song was loud in your recording, so these tips may be off. Next time play the song a little quieter, keep the phone near you "
           "and away from the speaker, or use headphones.")
W_NO_VOICE_LOUD = ("No singing could be heard over the song in your recording: the song was loud next to your voice. Play the song a little "
                   "quieter, keep the phone near you and away from the speaker, or use headphones, then record again and press Score.")


def bleed_share(cents: np.ndarray, rms: np.ndarray, lrc) -> float | None:
    """How loud the take is where the singer is quiet, next to where they sing (median loudness). None: not enough of either to say.
    When the song drowns the voice, the pitch tracker finds almost no singing: then the loudness across the lyric lines is the 'sung' side,
    and only an intro can be the quiet side (there are no trustworthy unvoiced frames)."""
    n = min(len(rms), len(cents))
    if n == 0 or not lrc:
        return None
    rms, voiced = rms[:n], ~np.isnan(cents[:n])
    a = int(round(AFTER_GO_SKIP_S / K.HOP_S))
    b = min(n, int(round((lrc[0]["t"] - 0.3) / K.HOP_S)))
    intro = rms[a:b] if b - a >= int(round(BLEED_INTRO_MIN_S / K.HOP_S)) else None
    if int(voiced.sum()) >= 20:
        sung_part = rms[voiced]
        quiet = intro if intro is not None else rms[~voiced]
    else:
        l0 = int(round(lrc[0]["t"] / K.HOP_S))
        l1 = min(n, int(round((lrc[-1]["t"] + K.LAST_LINE_S) / K.HOP_S)))
        sung_part = rms[l0:l1]
        quiet = intro
    if quiet is None or len(quiet) < int(round(1.0 / K.HOP_S)) or len(sung_part) < 20:
        return None
    sung = float(np.median(sung_part))
    if sung <= 0:
        return None
    return float(np.median(quiet)) / sung


def _wobble(seg: np.ndarray) -> float:
    """The spread of a held note around its own straight line (cents): a slide is 'drift', not wobble."""
    t = np.arange(len(seg), dtype="float64")
    a, b = np.polyfit(t, seg, 1)
    return float(np.std(seg - (a * t + b)))


def _vibrato(seg: np.ndarray) -> bool:
    """True when the held note's swing is regular at a singer's vibrato rate (the detrended curve's autocorrelation peaks inside VIBRATO_HZ)."""
    t = np.arange(len(seg), dtype="float64")
    a, b = np.polyfit(t, seg, 1)
    d = seg - (a * t + b)
    if len(d) < 16 or float(np.std(d)) < 1e-6:
        return False
    d = d - d.mean()
    ac = np.correlate(d, d, "full")[len(d) - 1:] / float(np.dot(d, d))
    lo, hi = int(math.floor(1.0 / VIBRATO_HZ[1] / K.HOP_S)), int(math.ceil(1.0 / VIBRATO_HZ[0] / K.HOP_S))
    hi = min(hi, len(ac) - 1)
    return hi > lo and float(np.max(ac[lo:hi + 1])) >= VIBRATO_CORR


def _tone_runs(x: np.ndarray, sr: int, hz: float, upto: int | None = None) -> list:
    """(start_s, length_s) of the runs where `hz` holds most of the energy (one projection per 20 ms window, 10 ms apart)."""
    hop = max(1, int(round(GO_HOP_S * sr)))
    win = hop * 2
    end = len(x) if upto is None else min(len(x), upto)
    n = max(0, (end - win) // hop)
    if n == 0:
        return []
    idx = np.arange(n)[:, None] * hop + np.arange(win)[None, :]
    frames = x[idx]
    ph = np.exp(-2j * np.pi * hz * np.arange(win) / sr)
    power = np.abs(frames @ ph) ** 2
    energy = np.sum(frames * frames, axis=1)
    share = np.where(energy > 1e-12, 2.0 * power / (win * np.maximum(energy, 1e-12)), 0.0)
    rms = np.sqrt(energy / win)
    flags = list((rms >= TONE_RMS_MIN) & (share >= TONE_SHARE))
    runs, start = [], None
    for k, on in enumerate(flags + [False]):
        if on and start is None:
            start = k
        elif not on and start is not None:
            runs.append((start * GO_HOP_S, (k - start) * GO_HOP_S))
            start = None
    return runs


def find_go(samples, sr: int, look_s: float = 120.0):
    """The time (s) in the recording where the Go beep starts, or None. It must follow at least COUNT_NEEDED count beeps one second apart: a high note sung by chance is
    not a Go."""
    x = np.asarray(samples, dtype="float64").ravel()
    upto = int(look_s * sr)
    gos = [s for s, n in _tone_runs(x, sr, GO_HZ, upto) if n >= GO_MIN_S]
    if not gos:
        return None
    counts = [s for s, n in _tone_runs(x, sr, COUNT_HZ, upto) if n >= COUNT_MIN_S]
    for g in gos:
        heard = 0
        for b in range(1, COUNT_BEEPS + 1):
            want = g - b * COUNT_GAP_S
            if any(abs(c - want) <= COUNT_SLACK_S for c in counts):
                heard += 1
        if heard >= COUNT_NEEDED:
            return g
    return None


def from_go(samples, sr: int, go_s):
    """The recording from the song's 0:00 on (the Go beep itself silenced). Without a Go: the recording as it is."""
    x = np.asarray(samples, dtype="float64").ravel()
    if go_s is None:
        return x
    y = x[int(round(go_s * sr)):].copy()
    y[: int(round(AFTER_GO_SKIP_S * sr))] = 0.0
    return y


def frame_rms(samples, sr: int, n_frames: int) -> np.ndarray:
    x = np.asarray(samples, dtype="float64").ravel()
    hop = max(1, int(round(K.HOP_S * sr)))
    out = np.zeros(n_frames)
    for k in range(n_frames):
        f = x[k * hop:(k + 1) * hop]
        out[k] = math.sqrt(float(np.dot(f, f)) / len(f)) if len(f) else 0.0
    return out


def _runs(mask) -> list:
    """(start, end) frame index pairs of the True runs."""
    out, s = [], None
    for k, v in enumerate(list(mask) + [False]):
        if v and s is None:
            s = k
        elif not v and s is not None:
            out.append((s, k))
            s = None
    return out


def line_onsets(contour, lrc) -> list:
    """For each line: {'lag_s': float} where a sung run starts nearest the line's time, {'joined': True} when the singing ran straight through the line's time, or
    {'heard': False}."""
    voiced = np.array([f is not None for f in contour])
    gap = int(round(ONSET_GAP_S / K.HOP_S))
    starts = []
    for s, e in _runs(voiced):
        if s == 0 or not voiced[max(0, s - gap):s].any():
            starts.append(s)
    out = []
    for ln in lrc:
        t = ln["t"]
        lo, hi = int(round((t - ONSET_BEFORE_S) / K.HOP_S)), int(round((t + ONSET_AFTER_S) / K.HOP_S))
        cand = [s for s in starts if lo <= s <= hi]
        if cand:
            best = min(cand, key=lambda s: abs(s * K.HOP_S - t))
            out.append({"heard": True, "lag_s": best * K.HOP_S - t})
        else:
            f = int(round(t / K.HOP_S))
            joined = 0 <= f < len(voiced) and bool(voiced[f])
            out.append({"heard": joined, "joined": joined})
    return out


def _smooth(c: np.ndarray, k: int = 5) -> np.ndarray:
    pad = k // 2
    cp = np.concatenate([np.full(pad, c[0]), c, np.full(pad, c[-1])])
    return np.array([np.median(cp[i:i + k]) for i in range(len(c))])


def held_notes(cents: np.ndarray, f0: int, f1: int) -> list:
    """Held notes between frames f0 and f1: {start, end, median, wobble, drift} in frames and cents. A sung run is split only where the (lightly smoothed) pitch JUMPS by
    more than NOTE_JUMP_CENTS from one frame to the next, so a wide wobble stays one note and is measured, not cut into pieces too short to count."""
    need = int(round(HOLD_MIN_S / K.HOP_S))
    notes = []
    for s, e in _runs(~np.isnan(cents[f0:f1])):
        s, e = s + f0, e + f0
        if e - s < need:
            continue
        sm = _smooth(cents[s:e])
        cuts = [0] + [i for i in range(1, len(sm)) if abs(sm[i] - sm[i - 1]) > NOTE_JUMP_CENTS] + [len(sm)]
        for a, b in zip(cuts, cuts[1:]):
            if b - a < need:
                continue
            seg = cents[s + a:s + b]
            third = max(1, (b - a) // 3)
            notes.append({"start": s + a, "end": s + b, "median": float(np.median(seg)), "wobble": _wobble(seg), "vibrato": _vibrato(seg),
                          "drift": float(np.median(seg[-third:]) - np.median(seg[:third]))})
    return notes


def _grid_offset(medians) -> float:
    """Where the singer's own scale sits (cents 0..100): the circular mean of the held notes' medians on a 100-cent circle."""
    ang = [2.0 * math.pi * (m % 100.0) / 100.0 for m in medians]
    a = math.atan2(sum(math.sin(v) for v in ang), sum(math.cos(v) for v in ang))
    return (a / (2.0 * math.pi) * 100.0) % 100.0


def _off_grid(m: float, g: float) -> float:
    d = (m - g) % 100.0
    return min(d, 100.0 - d)


def coach(contour, rms, lrc, lags=None) -> dict:
    """Self-coaching for one take (the contour from the song's 0:00). `lags`: per line, the lag found (s) or None; the line windows move with it.
    Returns {lines: [{n, steady, wobble, drift, off_grid, faded, breaks, held}], tips: [{n, kind, words, weight}], best: n or None, steady_words}."""
    cents = K.contour_cents(contour)
    n_fr = len(cents)
    rows, all_notes = [], []
    for n, ln in enumerate(lrc):
        lag = (lags[n] if lags and lags[n] is not None else 0.0)
        t0 = ln["t"] + lag
        t1 = (lrc[n + 1]["t"] + (lags[n + 1] if lags and n + 1 < len(lags) and lags[n + 1] is not None else lag)) if n + 1 < len(lrc) else t0 + K.LAST_LINE_S
        f0, f1 = max(0, int(round(t0 / K.HOP_S))), min(n_fr, int(round(t1 / K.HOP_S)))
        row = {"n": n + 1, "vibrato": False, "held": 0, "wobble": None, "drift": None, "off_grid": None, "faded": False, "breaks": 0, "voiced": 0}
        if f1 <= f0:
            rows.append(row)
            continue
        v = ~np.isnan(cents[f0:f1])
        row["voiced"] = int(v.sum())
        notes = held_notes(cents, f0, f1)
        row["held"] = len(notes)
        if notes:
            longest = max(notes, key=lambda x: x["end"] - x["start"])
            shaky = [x["wobble"] for x in notes if not x["vibrato"]]
            row["wobble"] = max(shaky) if shaky else 0.0
            row["vibrato"] = any(x["vibrato"] and x["wobble"] > WOBBLE_CENTS for x in notes)
            row["drift"] = longest["drift"]
            row["_medians"] = [x["median"] for x in notes if abs(x["drift"]) <= DRIFT_CENTS]      # a sliding note has no one pitch to place on the scale
            all_notes += row["_medians"]
        idx = np.nonzero(v)[0]
        if len(idx) >= 12:
            third = len(idx) // 3
            first, last = rms[f0 + idx[:third]], rms[f0 + idx[-third:]]
            if float(np.mean(first)) > 0 and float(np.mean(last)) < FADE_SHARE * float(np.mean(first)):
                row["faded"] = True
            span = v[idx[0]:idx[-1] + 1]
            row["breaks"] = sum(1 for s, e in _runs(~span) if GAP_MIN_S <= (e - s) * K.HOP_S <= GAP_MAX_S)
        rows.append(row)
    if len(all_notes) >= GRID_MIN_NOTES:
        g = _grid_offset(all_notes)
        for r in rows:
            if r.get("_medians"):
                r["off_grid"] = float(np.mean([_off_grid(m, g) for m in r["_medians"]]))
    for r in rows:
        r.pop("_medians", None)
    tips = []
    for r, ln in zip(rows, lrc):
        n = r["n"]
        if r["wobble"] is not None and r["wobble"] > WOBBLE_CENTS:
            tips.append({"n": n, "kind": "wobble", "weight": r["wobble"] / WOBBLE_CENTS,
                         "words": f"Line {n}: a long note wobbled. Take a breath before it and keep the air steady through it."})
        if r["drift"] is not None and abs(r["drift"]) > DRIFT_CENTS:
            tips.append({"n": n, "kind": "drift", "weight": abs(r["drift"]) / DRIFT_CENTS,
                         "words": f"Line {n}: the long note slid {'down' if r['drift'] < 0 else 'up'} as you held it. Hold the note where it started."})
        if r["off_grid"] is not None and r["off_grid"] > OFF_GRID_CENTS:
            tips.append({"n": n, "kind": "between", "weight": r["off_grid"] / OFF_GRID_CENTS,
                         "words": f"Line {n}: the held notes sat between two notes. Listen to the song on that line and match the note before you hold it."})
        if r["faded"]:
            tips.append({"n": n, "kind": "fade", "weight": 1.2, "words": f"Line {n} faded at the end. Save some breath for the last word."})
        if r["breaks"]:
            tips.append({"n": n, "kind": "break", "weight": 1.0,
                         "words": f"Line {n} had a break in the middle. If that was a breath, try taking it just before the line."})
        lag = lags[n - 1] if lags else None
        if lag is not None and abs(lag) > LATE_TIP_S:
            tips.append({"n": n, "kind": "late" if lag > 0 else "early", "weight": abs(lag) / LATE_TIP_S,
                         "words": f"Line {n} came in {abs(lag):.1f} seconds {'late' if lag > 0 else 'early'}. Count yourself in on the line before."})
    tips.sort(key=lambda t: (-t["weight"], t["n"]))
    chosen, seen = [], set()
    for t in tips:
        if (t["n"], t["kind"]) in seen or sum(1 for c in chosen if c["n"] == t["n"]) >= 2:
            continue
        chosen.append(t)
        seen.add((t["n"], t["kind"]))
        if len(chosen) >= MAX_TIPS:
            break
    sung = [r for r in rows if r["voiced"] >= 8 and r["held"]]

    def badness(r):
        lag = abs(lags[r["n"] - 1]) if lags and lags[r["n"] - 1] is not None else 0.0
        return (r["wobble"] or 0.0) + abs(r["drift"] or 0.0) + (r["off_grid"] or 0.0) + (30.0 if r["faded"] else 0.0) + 20.0 * r["breaks"] + 60.0 * lag
    best = min(sung, key=lambda r: (badness(r), r["n"]))["n"] if sung else None
    wob = [r["wobble"] for r in rows if r["wobble"] is not None]
    steady = None
    if wob:
        mw = float(np.median(wob))
        steady = ("Your long notes were steady." if mw <= WOBBLE_CENTS * 0.6 else
                  "Your long notes were mostly steady." if mw <= WOBBLE_CENTS else "Your long notes wobbled quite a lot.")
    vib = [r["n"] for r in rows if r["vibrato"]]
    vib_words = ("Nice vibrato on line %s." % ", ".join(str(n) for n in vib[:3])) if vib else None
    share = bleed_share(cents, np.asarray(rms, dtype=float), lrc)
    return {"lines": rows, "tips": chosen, "best": best, "steady_words": steady, "vibrato_words": vib_words,
            "bleed": share, "bleed_words": W_BLEED if share is not None and share >= BLEED_SHARE else None}
