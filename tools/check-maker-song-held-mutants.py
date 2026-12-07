"""Fault runner for the held-note rule of the song page (WORKER 12-07): tools/maker-song/song-model.js, tools/maker-song/song.js and
tools/maker_song.py keep a word's held_s and refuse a bad one. Each fault breaks ONE part of that rule, and tests/maker-song-held.test.mjs or
tests/test_maker_song_held_1207.py must FAIL a check of its own (node: exit 1 with a failed test; Python: exit 1 with a 'FAIL ' line and no
traceback; a crash does not count). A baseline first; each file's own bytes are put back after each fault (CRLF kept). It edits the real
files for a moment, so run it ALONE in this tree.

    py -I -B tools/check-maker-song-held-mutants.py
"""
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
JS = HERE / "maker-song" / "song-model.js"
PAGE = HERE / "maker-song" / "song.js"
PY = HERE / "maker_song.py"
NODE_TEST = ROOT / "tests" / "maker-song-held.test.mjs"
PY_TEST = ROOT / "tests" / "test_maker_song_held_1207.py"

# (file, name, old, new): old must be in the file exactly once (LF form)
MUTANTS = [
    (JS, "a hold over 600 s passes", " && v <= HELD_MAX_S);", ");"),
    (JS, "a negative hold passes", "(num(v) && v >= 0 && v <=", "(num(v) && v <="),
    (JS, "a hold that is not a number passes", "(num(v) && v >= 0 && v <=", "(v >= 0 && v <="),
    (JS, "the hold is dropped from the word", "const heldOf = v => (num(v) && v > 0 ? r3(v) : null);", "const heldOf = v => null;"),
    (JS, "the word's hold is not checked", "    if (!heldOk(w.held_s)) fail(`The word \"${w.w}\" holds its last picture for a time that is not valid.`);\n", ""),
    (JS, "the engine's note is dropped", "    out.held_note = out.held_s ? noteOf(w.held_note, 200) : null;\n", "    out.held_note = null;\n"),
    (JS, "a note is kept on a word that holds nothing", "    out.held_note = out.held_s ? noteOf(w.held_note, 200) : null;\n", "    out.held_note = noteOf(w.held_note, 200);\n"),
    (JS, "a note of any kind is kept", "(typeof v === 'string' && v.trim() && v.length <= max ? v.trim() : null)", "(v === undefined ? null : v)"),
    (JS, "an older engine's stretch over 20 stops the page again", "    if (!num(w.stretch) || !(w.stretch > 0)) fail(", "    if (!num(w.stretch) || !(w.stretch > 0) || w.stretch > 20) fail("),
    (JS, "an older engine's long stretch is not shown as held", "      if (rest > (out.held_s || 0)) {", "      if (false) {"),
    (JS, "the plan's own limit is ignored", "const lim = maxStretch || STRETCH_HIGH,", "const lim = STRETCH_HIGH,"),
    (JS, "an older engine's long stretch is not slowed to the limit", "      out.stretch = lim;\n", ""),
    (JS, "a stretch of 0 passes", "    if (!num(w.stretch) || !(w.stretch > 0)) fail(", "    if (!num(w.stretch) || !(w.stretch >= 0)) fail("),
    (JS, "the plan's limit sentence is dropped", "    if (limitNote !== null) plan.stretch_limit_note = limitNote;\n", ""),
    (JS, "the plan's limit sentence is not said", "(plan.stretch_limit_note ||", "(null ||"),
    (JS, "the plan's limit is dropped", "    if (maxStretch !== null) plan.max_stretch = maxStretch;\n", ""),
    (JS, "the flag ignores the engine's note", "f.push(w.held_note || `Held", "f.push(`Held"),
    (JS, "the summary ignores the engine's note", "held.push(w.held_note || `", "held.push(`"),
    (JS, "the summary does not name the held words", "        if (w.held_s) held.push(", "        if (false) held.push("),
    (JS, "a swap does not bring in the other take's hold", "stretch: a.stretch, held_s: a.held_s, held_note:", "stretch: a.stretch, held_s: null, held_note:"),
    (JS, "a swap does not bring in the other take's note", "held_note: a.held_note, offset_ms: a.offset_ms, pieces:", "held_note: null, offset_ms: a.offset_ms, pieces:"),
    (JS, "a swap loses the old take's hold", "stretch: w.stretch, held_s: w.held_s, held_note:", "stretch: w.stretch, held_s: null, held_note:"),
    (JS, "another take's hold is not checked", "      if (!heldOk(a.held_s)) fail(`Another take of", "      if (false) fail(`Another take of"),
    (JS, "another take's hold is dropped", "stretch: r3(a.stretch), held_s: heldOf(a.held_s), held_note:", "stretch: r3(a.stretch), held_s: null, held_note:"),
    (PAGE, "the word view does not say the hold", "        ...(w.held_s ? [h('dt', {}, 'Held'),", "        ...(false ? [h('dt', {}, 'Hold'),"),
    (PAGE, "the word view ignores the engine's note", "h('dd', {}, w.held_note || `The last picture is held", "h('dd', {}, `The last picture is held"),
    (PY, "Python: a hold over 600 s saves", ' <= HELD_MAX_S):', "):"),
    (PY, "Python: a negative hold saves", 'and 0 <= w["held_s"] <=', 'and w["held_s"] <='),
    (PY, "Python: a hold given as true saves", '(_num(w["held_s"]) and 0 <=', '(isinstance(w["held_s"], (int, float)) and 0 <='),
    (PY, "Python: the hold is not checked", '            if w.get("held_s") is not None and not (', '            if False and not ('),
    (PY, "Python: an older engine's stretch over 20 stops the save again", '0 < w["stretch"]):', '0 < w["stretch"] <= 20):'),
    (PY, "Python: a stretch of 0 saves", '0 < w["stretch"]):', '0 <= w["stretch"]):'),
]


def run_node() -> tuple:
    r = subprocess.run(["node", "--test", str(NODE_TEST)], cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300)
    out = r.stdout + r.stderr
    m = re.search(r"^\S* ?fail (\d+)", out, re.M)
    return r.returncode, int(m.group(1)) if m else -1, out


def run_py() -> tuple:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "RYAGRAM_NO_DIALOGS": "1"}
    r = subprocess.run([sys.executable, "-I", "-B", str(PY_TEST)], cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=300)
    return r.returncode, r.stdout + r.stderr


def verdict() -> tuple:
    """(caught, why)"""
    nrc, nfail, nout = run_node()
    prc, pout = run_py()
    pfails = [ln for ln in pout.splitlines() if ln.startswith("  FAIL ")]
    if "Traceback" in pout:
        return False, "the Python check crashed"
    if nrc == 1 and nfail > 0:
        return True, f"node: {nfail} failed test(s)"
    if prc == 1 and pfails:
        return True, "python: " + pfails[0].strip()[:90]
    return False, f"node rc {nrc} ({nfail} failed), python rc {prc} ({len(pfails)} FAIL lines)"


def main() -> int:
    nrc, nfail, nout = run_node()
    prc, pout = run_py()
    if nrc != 0 or nfail != 0 or prc != 0 or "Traceback" in pout:
        print(f"REFUSING: the checks do not pass on the unbroken files (node rc {nrc}, {nfail} failed; python rc {prc})")
        print((nout + pout)[-2000:])
        return 2
    print("baseline: both held-note checks pass")
    missed = []
    for n, (path, name, old, new) in enumerate(MUTANTS, 1):
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        lf = text.replace("\r\n", "\n")
        if lf.count(old) != 1:
            print(f"NOT PLANTED m{n}: {name} (the text was found {lf.count(old)} times in {path.name}, wanted once)")
            missed.append(name)
            continue
        mut = lf.replace(old, new)
        try:
            path.write_bytes((mut.replace("\n", "\r\n") if crlf else mut).encode("utf-8"))
            caught, why = verdict()
        finally:
            path.write_bytes(raw)
        print(f"{'CAUGHT ' if caught else 'MISSED '} m{n}: {name}  ({why})")
        if not caught:
            missed.append(name)
    print()
    print(f"{len(MUTANTS) - len(missed)} of {len(MUTANTS)} caught" + ("" if not missed else ": MISSED " + "; ".join(missed)))
    return 0 if not missed else 1


if __name__ == "__main__":
    sys.exit(main())
