"""Planted faults for the library guard in tests/test_app_game_night.py (GAMES 12-04). The real nights there start the engine's room_server with
--from-library, and the guard points RYAGRAM_LIBRARY_DIR at an empty folder in the test's own temp so a room can never see a real library.

These faults remove or weaken that guard, so every run here is made safe FIRST, by this runner, before any fault is planted:
  * the test runs with LOCALAPPDATA, APPDATA, USERPROFILE, HOME, XDG_DATA_HOME and XDG_CONFIG_HOME pointed at fresh empty folders in this runner's
    own temp, and with no RYAGRAM_LIBRARY_DIR, so the engine's pointer file (location.json) and its platform default are both inside that fake folder;
  * before anything runs, the engine's own ryagram.library lookup is asked, with exactly that environment, where it would look; if any answer
    (data_dir, library.db, location.json, home) is outside the fake folder, NOTHING is run;
  * the library this machine's normal environment points at is looked at with os.stat only (size and modified time of library.db, -wal, -shm), never
    opened, before and after every run; if it changed, the runner stops at once.
Then the unbroken test must pass, then each fault is planted alone, the test must FAIL the named check (exit 1, no Traceback), and the file is put back
byte for byte. Needs RYAGRAM_GAMES_ENGINE (an engine with ryagram/games/one_video.py); run alone, in a clean tree:

    py -I -B tests/app_game_night_libguard_mutants.py      exit 0 every fault caught; 1 a fault missed, a bad baseline or a refused safety check; 2 not run
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST = ROOT / "tests" / "test_app_game_night.py"
LIB_FILES = ("library.db", "library.db-wal", "library.db-shm")
GUARD_LINE = '    os.environ["RYAGRAM_LIBRARY_DIR"] = str(libdir)          # THE GUARD (GAMES 12-04): --from-library can only see this empty test library\n'
GATE_END = "    return ok\n\n\ndef library_after():"    # library_guard's answer: the fault makes it always say yes, so real rooms start
AFTER = '    real = GUARD["real"]\n    after = lib_stat(real) if real else None\n'
# the third fault touches the library the test thinks is real, ONLY when that is inside this runner's fake folder (it then is: checked before it runs)
TOUCH = ('    real = GUARD["real"]\n'
         '    _fake = os.environ.get("GN_LIBGUARD_FAKE_ROOT")\n'
         '    if real and _fake and inside(real, _fake):\n'
         '        real.mkdir(parents=True, exist_ok=True)\n'
         '        with open(real / "library.db-wal", "ab") as _f:\n'
         '            _f.write(b"x")\n'
         '    after = lib_stat(real) if real else None\n')

# (name, [(old, new), ...] planted together, lines the output must have, check names that must not appear at all)
FAULTS = [
    ("the RYAGRAM_LIBRARY_DIR guard line is dropped (no real night may start)", [(GUARD_LINE, "    pass\n")],
     ["FAIL  G3.0a", "NOT STARTED  the real nights"], ["G3.1 "]),
    ("the guard line is dropped AND the no-start gate is skipped, so real rooms start without it",
     [(GUARD_LINE, "    pass\n"), (GATE_END, "    return True\n\n\ndef library_after():")], ["FAIL  G3.0b every real room", "PASS  G3.1 "], []),
    ("the library the engine would use without the guard is written to during the run (the fake one)", [(AFTER, TOUCH)], ["FAIL  G3.0c"], []),
]


def probe(engine, env):
    code = ("import json; from pathlib import Path; from ryagram.library import data_dir, db_path, location_file; "
            "print(json.dumps({'data_dir': str(data_dir()), 'db': str(db_path()), 'pointer': str(location_file()), 'home': str(Path.home())}))")
    r = subprocess.run([sys.executable, "-B", "-c", code], cwd=str(engine), env=env, capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None


def inside(p, root) -> bool:
    try:
        Path(p).resolve().relative_to(Path(root).resolve())
        return True
    except (ValueError, OSError):
        return False


def stat(folder):
    out = []
    for n in LIB_FILES:
        try:
            st = os.stat(Path(folder) / n)
            out.append((n, st.st_size, st.st_mtime_ns))
        except OSError:
            out.append((n, None, None))
    return out


def main() -> int:
    engine = os.environ.get("RYAGRAM_GAMES_ENGINE") or ""
    if not engine or not (Path(engine) / "ryagram" / "games" / "one_video.py").is_file():
        print("NOT RUN: set RYAGRAM_GAMES_ENGINE to an engine with ryagram/games/one_video.py (the guard is only reached by a real night)")
        return 2
    real = probe(engine, {k: v for k, v in os.environ.items()})          # where this machine's normal environment points: stat only
    if not real:
        print("REFUSED: the engine could not say where this machine's library is, so its stat cannot be watched; nothing was run")
        return 1
    real_dir = Path(real["data_dir"])
    real_before = stat(real_dir)
    print(f"watching (os.stat only, never opened): {real_dir}")

    fake = Path(tempfile.mkdtemp(prefix="ryagram-gn-libguard-"))
    env = {k: v for k, v in os.environ.items() if k != "RYAGRAM_LIBRARY_DIR"}
    for var, sub in (("LOCALAPPDATA", "localappdata"), ("APPDATA", "appdata"), ("USERPROFILE", "home"), ("HOME", "home"),
                     ("XDG_DATA_HOME", "xdg-data"), ("XDG_CONFIG_HOME", "xdg-config")):
        (fake / sub).mkdir(exist_ok=True)
        env[var] = str(fake / sub)
    env.update(PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost", GN_LIBGUARD_FAKE_ROOT=str(fake))
    try:
        seen = probe(engine, env)
        safe = bool(seen) and all(inside(seen[k], fake) for k in ("data_dir", "db", "pointer", "home")) and not inside(real_dir, fake)
        print(f"safety: with the fault runs' environment the engine would look in {seen and seen['data_dir']} (inside the fake folder: {safe})")
        if not safe:
            print("REFUSED: without the guard the engine could still find a library outside this runner's fake folder; no fault was run")
            return 1
        original = TEST.read_bytes()
        text = original.decode("utf-8")
        crlf = "\r\n" in text
        lf = text.replace("\r\n", "\n")

        def run(label):
            r = subprocess.run([sys.executable, "-I", "-B", str(TEST)], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=env, timeout=1800)
            now = stat(real_dir)
            if now != real_before:
                print(f"ALARM after {label}: the watched library changed ({real_before} -> {now}); stopping now")
                raise SystemExit(1)
            return r.returncode, r.stdout + r.stderr

        rc, out = run("the baseline")
        if rc not in (0, 2) or "FAIL  " in out or "Traceback" in out or not all(f"PASS  G3.0{x}" in out for x in "abc"):
            print(f"BAD BASELINE (rc {rc}): the unbroken test does not pass its guard checks in the fake environment")
            print("\n".join(x for x in out.splitlines() if not x.startswith("PASS"))[-3000:])
            return 1
        print(f"baseline: test_app_game_night passes with its guard checks (rc {rc})")
        missed = []
        for name, edits, must, never in FAULTS:
            mut, bad = lf, [old for old, _ in edits if lf.count(old) != 1]
            if bad:
                print(f"RAN BADLY ({len(bad)} edit(s) not found exactly once): {name}")
                missed.append(name)
                continue
            for old, new in edits:
                mut = mut.replace(old, new, 1)
            try:
                TEST.write_bytes((mut.replace("\n", "\r\n") if crlf else mut).encode("utf-8"))
                rc, out = run(name)
            finally:
                TEST.write_bytes(original)
            caught = rc == 1 and all(m in out for m in must) and not any(("PASS  " + n) in out or ("FAIL  " + n) in out for n in never) and "Traceback" not in out
            print(("caught  " if caught else f"MISSED (rc {rc})  ") + name)
            if not caught:
                missed.append(name)
                print("\n".join(x for x in out.splitlines() if not x.startswith("PASS"))[-2000:])
        restored = TEST.read_bytes() == original
        print(f"restored byte for byte: {restored}; watched library unchanged: {stat(real_dir) == real_before}")
        print(f"{len(FAULTS) - len(missed)} of {len(FAULTS)} caught" + (f"; missed: {', '.join(missed)}" if missed else ""))
        return 0 if not missed and restored else 1
    finally:
        shutil.rmtree(fake, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
