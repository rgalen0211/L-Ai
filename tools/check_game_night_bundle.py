"""Can this BUNDLE run Game night? (CONNECT 12-03, Ryan's walk 4: the Game night card was not clickable because the engine in the installer had no ryagram/games/one_video.py, and no check had looked.)

    python tools/check_game_night_bundle.py <a built app folder, the one that holds BUNDLE-MANIFEST.json>

It asks the BUNDLE's own Python, with the bundle's own folders only (isolated mode, nothing of this PC's Python): (1) the three engine files Game night needs are there, (2) the engine's room
server and one-video modules really import, (3) the app's own Game night card logic (tools/ryagram_gamenight.py) says "ready" for this engine folder, and (4) the room server starts as a program
and answers --help. Exit 0 = Game night can run; exit 1 = a plain sentence says what is missing. It writes nothing and opens no network connection.
Must-fail proof: tests/check_game_night_bundle_test.py plants each fault in a scratch copy."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

GAME_NIGHT_ENGINE_FILES = ("ryagram/games/one_video.py", "ryagram/games/room_server.py", "ryagram/games/join_card.html")

_PROBE = r"""
import sys
root = sys.argv[1]
sys.path.insert(0, root)
sys.path.insert(0, root + "/tools")
import ryagram.games.room_server, ryagram.games.one_video
import ryagram_gamenight as G
why = G.GameNight(root).ready("night")
if why is not None:
    print("NOTREADY " + why)
    sys.exit(3)
print("READY")
"""


def problems(root, python=None, run_help: bool = True) -> list:
    """[] when Game night can run from this bundle folder, else one plain sentence per thing that is wrong."""
    root = Path(root)
    py = Path(python) if python else root / "python" / "python.exe"
    out = []
    missing = [f for f in GAME_NIGHT_ENGINE_FILES if not (root / f).is_file()]
    if missing:
        out.append("The engine in this folder cannot run Game night: it has no " + ", ".join(missing) + ".")
        return out
    if not py.is_file():
        return ["There is no Python at " + str(py) + ", so Game night could not be tried."]
    r = subprocess.run([str(py), "-I", "-B", "-c", _PROBE, str(root)], capture_output=True, text=True, timeout=120, cwd=str(root))
    if r.returncode != 0 or "READY" not in r.stdout.split() or "NOTREADY" in r.stdout:
        tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or ["no output"]
        out.append("Game night does not load from this folder: " + tail[0][:300])
        return out
    if run_help:
        code = "import sys, runpy; sys.path.insert(0, sys.argv[1]); sys.argv = ['room_server', '--help']; runpy.run_module('ryagram.games.room_server', run_name='__main__')"
        h = subprocess.run([str(py), "-I", "-B", "-c", code, str(root)], capture_output=True, text=True, timeout=120, cwd=str(root))
        if h.returncode != 0:
            tail = (h.stdout + h.stderr).strip().splitlines()[-1:] or ["no output"]
            out.append("The Game night room server does not start from this folder: " + tail[0][:300])
    return out


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    got = problems(argv[1])
    if got:
        for g in got:
            print("FAIL " + g)
        return 1
    print("Game night can run from this folder.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
