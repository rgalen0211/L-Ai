"""Planted faults for tests/test_app_game_night_walk5.py (GAMES 12-04). First the unbroken file must pass, then each fault is planted
alone in tools/desktop_maker.py, the test must FAIL (exit 1, a FAIL line, no Traceback), and the file is put back byte for byte.

    py -I -B tests/test_app_game_night_walk5_mutants.py      (exit 0 = baseline passed and every fault was caught)
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "tools" / "desktop_maker.py"
TEST = ROOT / "tests" / "test_app_game_night_walk5.py"

BEFORE = "      kids.push(el('p', { class: 'note', id: 'gn-before' }, GN_BEFORE_WIFI + ' ' + GN_BEFORE_FIREWALL));      // GAMES 12-04 walk 5 G6, G7\r\n"
PICK = "      kids.push(btn('Pick a video and start', 'primary',"
RUN = "      if (v.phone) kids.push(el('p', { class: 'note', id: 'gn-wifi' }, GN_RUNNING_WIFI));"

FAULTS = [
    ("the before-the-night lines are dropped", lambda s: s.replace(BEFORE, "")),
    ("the before-the-night lines move below the Pick button", lambda s: s.replace(BEFORE + PICK, PICK, 1).replace(
        "    } else {\r\n      kids.push(el('p', {}, el('strong', {}, v.video)));", BEFORE + "    } else {\r\n      kids.push(el('p', {}, el('strong', {}, v.video)));", 1)),
    ("the while-running Wi-Fi line is dropped", lambda s: s.replace(RUN, "")),
    ("the mobile data words are softened", lambda s: s.replace("A phone on mobile data cannot join.", "Mobile data may work.", 1)),
    ("the firewall words lose 'private networks'", lambda s: s.replace("Allow it on private networks, like your home Wi-Fi,", "Allow it,", 1)),
    ("a broken quote in the page script", lambda s: s.replace("not on mobile data.';", "not on mobile data.;", 1)),
]


def run_test():
    r = subprocess.run([sys.executable, "-I", "-B", str(TEST)], capture_output=True, text=True, cwd=ROOT, timeout=300)
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    original = TARGET.read_bytes()
    text = original.decode("utf-8")
    rc, out = run_test()
    if rc != 0:
        print("BASELINE FAILED: the unbroken file does not pass; nothing planted\n" + out[-1500:])
        return 2
    print("BASELINE PASS")
    caught = 0
    try:
        for name, plant in FAULTS:
            broken = plant(text)
            if broken == text:
                print(f"NOT PLANTED  {name}  (the anchor was not found)")
                continue
            TARGET.write_bytes(broken.encode("utf-8"))
            rc, out = run_test()
            TARGET.write_bytes(original)
            ok = rc == 1 and "FAIL  " in out and "Traceback" not in out
            caught += ok
            print(("CAUGHT  " if ok else "MISSED  ") + name + ("" if ok else f"   rc={rc} {out[-400:]}"))
    finally:
        TARGET.write_bytes(original)
    same = TARGET.read_bytes() == original
    print(f"RESULT {caught} of {len(FAULTS)} caught; file restored byte for byte: {same}")
    return 0 if caught == len(FAULTS) and same else 1


if __name__ == "__main__":
    sys.exit(main())
