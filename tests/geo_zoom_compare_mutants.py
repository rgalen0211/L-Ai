"""Must-fail proof for the compare tests in tests/zoom-map.test.mjs (GEO 12-04: a picked county beside its state and the total of the shipped states).
Each mutant plants ONE fault in assets/app-zoom-map.js, runs only the compare tests (--test-name-pattern "^compare"), and expects them to FAIL; the file is then
restored byte for byte (read and written in binary, so its own CRLF line endings stay). A baseline on the unbroken file must PASS first, and every mutant's text
must occur EXACTLY once (0 or 2+ = a broken mutant, reported loudly). One runner at a time, alone in the tree; git status after. Run from the repo root:
    py -I -B tests/geo_zoom_compare_mutants.py
"""
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "assets" / "app-zoom-map.js"
TEST = "tests/zoom-map.test.mjs"
PATTERN = "^compare"
MIN_TESTS = 6          # the compare tests; fewer means the pattern or the file changed and the proof would be hollow
MUTANTS = [
    ("(a) the state column shows the county's figures", "h('td', {}, cell(s.pop, i))", "h('td', {}, cell(c.pop, i))"),
    ("(b) the share is computed against the nation, not the state", "share(c.pop[i], s.pop[i])", "share(c.pop[i], nation[i])"),
    ("(c) the sum of the contiguous states and DC is called United States", "const nationName = WORDS.nation(", "const nationName = 'United States' || WORDS.nation("),
    ("(d) the change runs from the wrong first year (2021)", "const cmpChange = (pops) => change(pops, state.yi);", "const cmpChange = (pops) => change(pops.slice(1), state.yi - 1);"),
    ("(e) Stop comparing leaves compare mode on", "onclick: () => setCompare(false)", "onclick: () => setCompare(true)"),
]


def run():
    env = dict(os.environ, NO_PROXY="127.0.0.1,localhost")
    r = subprocess.run(["node", "--test", f"--test-name-pattern={PATTERN}", TEST], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=600)
    out = r.stdout + r.stderr
    p = re.search(r"^\S* ?pass (\d+)", out, re.M)
    return r.returncode, int(p.group(1)) if p else 0, out[-800:]


def main():
    original = TARGET.read_bytes()
    digest = hashlib.sha256(original).hexdigest()
    rc, passed, tail = run()
    if rc or passed < MIN_TESTS:
        print(f"BASELINE FAILS or runs too few tests (rc={rc}, passed={passed}; nothing proved)\n{tail}")
        return 2
    print(f"baseline passes ({passed} compare tests)")
    missed = 0
    try:
        for name, old, new in MUTANTS:
            n = original.count(old.encode("utf-8"))
            if n != 1:
                print(f"BROKEN MUTANT (text found {n} times, need 1): {name}")
                missed += 1
                continue
            planted = original.replace(old.encode("utf-8"), new.encode("utf-8"))
            assert planted != original
            TARGET.write_bytes(planted)
            try:
                rc, _, _ = run()
            finally:
                TARGET.write_bytes(original)
            print(("CAUGHT  " if rc else "MISSED  ") + name)
            missed += 0 if rc else 1
    finally:
        TARGET.write_bytes(original)
    if hashlib.sha256(TARGET.read_bytes()).hexdigest() != digest:
        print("RESTORE FAILED: assets/app-zoom-map.js differs from the file before the run")
        return 3
    caught = len(MUTANTS) - missed
    print(f"{caught}/{len(MUTANTS)} mutants caught" + ("" if not missed else f"; {missed} not caught"))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(main())
