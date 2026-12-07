"""A slow song never stops the save (WORKER 12-07): tools/maker_song.py validate_plan keeps a word's held_s (the seconds the engine holds the
last picture when a long note is longer than the clip can be slowed; ENGINE engine-heldnote-1207), takes an older engine's stretch over 20
(the page shows it as held), and still refuses a hold that is not a number, negative, or over 600 s. Every name and word here is invented.

    python tests/test_maker_song_held_1207.py          (needs nothing but Python; prints ok lines and exits 1 on a failure)
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import maker_song as m  # noqa: E402

ok = True


def check(c, w):
    global ok
    print(("  ok   " if c else "  FAIL ") + w)
    ok = ok and bool(c)


WORD = {"w": "glimmer", "beat_s": 2.0, "end_s": 3.5, "status": "whole", "speaker_id": "v1", "file_name": "clip-a.mp4", "src_s": 10.0, "src_e": 10.2, "stretch": 3.0}
BASE = {"schema": m.SCHEMA, "track": {"file_name": "my-song.mp3", "seconds": 40}, "cast": [{"id": "v1"}],
        "lines": [{"text": "glimmer softly", "words": [WORD, {"w": "softly", "beat_s": 4.0, "end_s": 4.5, "status": "gap"}]}]}


def plan_with(held, gap_held=None):
    p = copy.deepcopy(BASE)
    if held is not ...:
        p["lines"][0]["words"][0]["held_s"] = held
    if gap_held is not None:
        p["lines"][0]["words"][1]["held_s"] = gap_held
    return p


def refused(p):
    try:
        m.validate_plan(p)
    except m.Problem as e:
        return "holds its last picture for a time that is not valid" in str(e)
    except Exception:
        return False
    return False


def kept(p):
    try:
        return m.validate_plan(p)["lines"][0]["words"][0].get("held_s")
    except Exception as e:
        return f"raised {type(e).__name__}"


check(kept(plan_with(...)) is None, "an old plan without held_s still saves")
check(kept(plan_with(None)) is None, "held_s null saves")
check(kept(plan_with(0.8)) == 0.8, "a held note (0.8 s of a 1.5 s note) saves and keeps its hold")
check(kept(plan_with(1.5)) == 1.5, "a hold as long as the note saves")
check(kept(plan_with(600)) == 600, "a hold of 600 s saves")
check(kept(plan_with(0)) == 0, "a hold of 0 saves")
check(refused(plan_with(600.5)), "MUST-FAIL: a hold over 600 s is refused in plain words")
check(refused(plan_with(-0.1)), "MUST-FAIL: a negative hold is refused")
check(refused(plan_with("0.8")), "MUST-FAIL: a hold given as text is refused")
check(refused(plan_with(True)), "MUST-FAIL: a hold given as true is refused")
check(refused(plan_with(float("inf"))), "MUST-FAIL: an endless hold is refused")
old = plan_with(...)
old["lines"][0]["words"][0]["stretch"] = 22.0
check(kept(old) is None and not refused(old), "an older engine's stretch of 22 saves (never a stop)")
for bad in (0, -1, "x"):
    b = plan_with(...)
    b["lines"][0]["words"][0]["stretch"] = bad
    try:
        m.validate_plan(b)
        r = False
    except m.Problem as e:
        r = "stretch that is not valid" in str(e)
    except Exception:
        r = False
    check(r, f"MUST-FAIL: a stretch of {bad!r} is still refused")
check(kept(plan_with(..., gap_held=9.0)) is None, "a gap's hold is not checked (a gap shows no picture)")

sys.exit(0 if ok else 1)
