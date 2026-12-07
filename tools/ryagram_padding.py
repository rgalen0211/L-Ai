"""Overall clip padding for a draft (CONNECT 12-03, Ryan's walk 4 finding 3): the 'Start earlier' and 'End later' choice of the Check-each-match step.

The draft's edit list already holds, for each video clip, the window the cutter will take of its file: in_s and out_s with the recipe's padding BAKED IN (effects.padding, 120 ms before and 160 ms after
unless the draft says otherwise), and the words said in it (each with its start and end in the file). A choice of two numbers moves every clip's window by the DIFFERENCE from the baked padding, so:
  * the default (0.12 s and 0.16 s) changes nothing: the same windows, byte for byte, as a Build without this choice;
  * a clip never starts before 0 or after its first matched word begins, and never ends before its last matched word ends or after its file ends (when the length is known);
  * nothing is planned again: this reads the draft's edit and returns another edit.
Pure functions, no files, no network, no engine. Must-fails: tests/test_app_padding.py and tests/app_padding_mutants.py.
"""
from __future__ import annotations

import copy
import math

MIN_S = 0.0
MAX_S = 3.0
STEP_S = 0.01
DEFAULT_LEAD_MS = 120                       # the engine's own defaults (ryagram/library/padding.py), the numbers every draft is written with (from_request.recipe_for)
DEFAULT_TRAIL_MS = 160
DEFAULT_LEAD_S = DEFAULT_LEAD_MS / 1000.0
DEFAULT_TRAIL_S = DEFAULT_TRAIL_MS / 1000.0
MIN_CLIP_S = 0.3                            # a window is never made shorter than this (the engine's own floor for a clip)


class PaddingError(ValueError):
    """a plain-words reason"""


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def clean(v):
    """A slider value as seconds on the 0.01 grid, or None when it is not a number from 0 to 3."""
    n = _num(v)
    if n is None or n < MIN_S - 1e-9 or n > MAX_S + 1e-9:
        return None
    return round(min(MAX_S, max(MIN_S, n)), 2)


def choice(lead, trail):
    """(lead_s, trail_s) from two values, or a PaddingError in one sentence."""
    a, b = clean(lead), clean(trail)
    if a is None or b is None:
        raise PaddingError("Each padding is a number of seconds from 0 to 3.")
    return a, b


def baked(edit) -> tuple:
    """The padding the draft's windows already carry, in seconds: (before, after). Today's 0.12 and 0.16 when the draft says nothing."""
    p = ((edit.get("effects") or {}).get("padding") if isinstance(edit, dict) else None)
    out = []
    for k, d in (("lead_ms", DEFAULT_LEAD_MS), ("trail_ms", DEFAULT_TRAIL_MS)):
        v = _num(p.get(k)) if isinstance(p, dict) else None
        out.append((v if v is not None and v >= 0 else d) / 1000.0)
    return out[0], out[1]


def is_video(c) -> bool:
    return isinstance(c, dict) and not isinstance(c.get("slide"), dict) and not str(c.get("id", "")).startswith("card-") and _num(c.get("in_s")) is not None and _num(c.get("out_s")) is not None


def _span(c):
    """(first word's start, last word's end) of a clip's matched words in the file, or None."""
    ws = [w for w in (c.get("words") or []) if isinstance(w, dict) and _num(w.get("s")) is not None and _num(w.get("e")) is not None]
    return (min(float(w["s"]) for w in ws), max(float(w["e"]) for w in ws)) if ws else None


def window(c, lead_s, trail_s, baked_lead_s, baked_trail_s, file_s=None) -> tuple:
    """The (in_s, out_s) one clip is cut with when the person chose `lead_s` before and `trail_s` after. `c` is the draft's clip (its baked window and words)."""
    a, b = float(c["in_s"]), float(c["out_s"])
    na = a + (baked_lead_s - lead_s)               # more padding before = start earlier = a smaller in_s
    nb = b + (trail_s - baked_trail_s)
    sp = _span(c)
    if sp:
        na = min(na, sp[0])                        # the matched words always stay inside, even when the draft's window was cut short at the start of its file
        nb = max(nb, sp[1])
    na = max(0.0, na)
    if file_s is not None and nb > file_s and file_s - na >= MIN_CLIP_S:
        nb = file_s
    if nb - na < MIN_CLIP_S:
        return round(a, 3), round(b, 3)             # too short to be a clip: keep the draft's own
    return round(na, 3), round(nb, 3)


def is_default(lead_s, trail_s, edit=None) -> bool:
    bl, bt = baked(edit or {})
    return abs(lead_s - bl) < 1e-6 and abs(trail_s - bt) < 1e-6


def apply(edit, lead_s, trail_s, probe=None) -> dict:
    """A copy of the draft's edit list with every video clip moved to the chosen padding, and effects.padding saying so. `probe(file_name)` may return a file's length in seconds (or None) to stop a clip
    at the end of its file. A choice equal to what the draft carries returns an equal copy."""
    lead_s, trail_s = choice(lead_s, trail_s)
    out = copy.deepcopy(edit)
    bl, bt = baked(out)
    if is_default(lead_s, trail_s, out):
        return out
    lens = {}
    for c in out.get("clips") or []:
        if not is_video(c):
            continue
        fl = None
        if probe is not None and float(c["out_s"]) + (trail_s - bt) > float(c["out_s"]):       # only a longer end can run past the file
            name = c.get("file_name")
            if name not in lens:
                try:
                    lens[name] = probe(name)
                except Exception:  # noqa: BLE001 -- a probe that fails means the end is not clamped, never a refusal
                    lens[name] = None
            fl = lens[name]
        c["in_s"], c["out_s"] = window(c, lead_s, trail_s, bl, bt, fl)
    eff = out.setdefault("effects", {}) if isinstance(out.get("effects", {}), dict) else {}
    eff["padding"] = {**(eff.get("padding") if isinstance(eff.get("padding"), dict) else {}), "lead_ms": int(round(lead_s * 1000)), "trail_ms": int(round(trail_s * 1000))}
    out["effects"] = eff
    return out


def seconds(edit) -> float:
    """The video clips' total length in seconds (what the film is, before joins)."""
    return round(sum(float(c["out_s"]) - float(c["in_s"]) for c in (edit.get("clips") or []) if is_video(c)), 3)
