"""Can this BUNDLE run the AMV maker? (WORKER 12-07, for the AMV mode of the merged maker page: the lean engine kit of n1g3 carried no AMV code, and
nothing had checked that the AMV code imports with the app's own Python, which ships numpy but no scipy.)

    python tools/check_amv_bundle.py <a built app folder, or a kit folder, that holds ryagram/> [<its Python>]

It asks the folder's own Python (default: python/python.exe inside the folder; a Mac folder's is python/bin/python3), in isolated mode with only that folder on
its path: (1) the AMV engine files are there, (2) the two AMV entries really import (ryagram.local.amv_build, ryagram.local.amv_request), and (3) nothing they
load comes from outside the standard library, ryagram and the libraries the bundle ships for them (numpy). scipy is named on its own: the app's Python has none.
Exit 0 = the AMV code can run from this folder; exit 1 = a plain sentence says what is wrong; 2 = usage. It writes nothing and opens no network connection.
Must-fail proof: tests/test_app_amv_bundle_check.py plants each fault in a scratch folder; tools/check_amv_bundle_mutants.py breaks this file one way at a time."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

AMV_ENTRIES = ("ryagram.local.amv_build", "ryagram.local.amv_request")
AMV_ENGINE_FILES = ("ryagram/amv/__init__.py", "ryagram/amv/npdsp.py", "ryagram/local/amv_build.py", "ryagram/local/amv_request.py")
SHIPPED_FOR_AMV = ("numpy",)                     # outside libraries the AMV code may load: the bundle copies numpy with faster-whisper's closure

_PROBE = r"""
import importlib, os, sys
root, entries, shipped = sys.argv[1], sys.argv[2].split(","), set(sys.argv[3].split(","))
sys.path.insert(0, root)
before = set(sys.modules)
for e in entries:
    importlib.import_module(e)
# A module is OUTSIDE when its file is in a site-packages folder or loose in the checked folder (not under its ryagram/); the Python's own modules
# (built in, or in its standard library, private ones such as _wmi included) are not. Judged by where the file is, not by a list of names.
top = os.path.normcase(os.path.abspath(root))
own = os.path.join(top, "ryagram")
pyhome = os.path.normcase(os.path.abspath(sys.base_prefix))
outside = set()
for name in set(sys.modules) - before:
    f = getattr(sys.modules[name], "__file__", None)
    if not f:
        continue
    f = os.path.normcase(os.path.abspath(f))
    parts = f.replace("\\", "/").split("/")
    if f.startswith(own + os.sep):
        continue
    if f.startswith(pyhome + os.sep) and "site-packages" not in parts:
        continue                                  # the Python's own standard library, even when that Python sits inside the checked folder (a built app)
    if "site-packages" in parts or "dist-packages" in parts or f.startswith(top + os.sep):
        outside.add(name.split(".")[0])
outside = sorted(outside - shipped)
print("OUTSIDE " + ",".join(outside) if outside else "READY")
"""


def default_python(root: Path) -> Path:
    win = root / "python" / "python.exe"
    mac = root / "python" / "bin" / "python3"
    return win if win.is_file() or not mac.is_file() else mac


def problems(root, python=None) -> list:
    """[] when the AMV code can run from this folder, else one plain sentence per thing that is wrong."""
    root = Path(root).resolve()                       # the probe runs with the folder as cwd, so a relative path would point nowhere
    py = Path(python) if python else default_python(root)
    missing = [f for f in AMV_ENGINE_FILES if not (root / f).is_file()]
    if missing:
        return ["The engine in this folder cannot make an AMV: it has no " + ", ".join(missing) + "."]
    if not py.is_file():
        return ["There is no Python at " + str(py) + ", so the AMV code could not be tried."]
    r = subprocess.run([str(py), "-I", "-B", "-c", _PROBE, str(root), ",".join(AMV_ENTRIES), ",".join(SHIPPED_FOR_AMV)],
                       capture_output=True, text=True, timeout=180, cwd=str(root), stdin=subprocess.DEVNULL)
    if r.returncode != 0 or not r.stdout.strip():
        tail = (r.stdout + r.stderr).strip().splitlines()[-1:] or ["no output"]
        if "scipy" in tail[0]:
            return ["The AMV code asks for scipy, which the app's Python does not have: " + tail[0][:300]]
        return ["The AMV code does not load from this folder: " + tail[0][:300]]
    last = r.stdout.strip().splitlines()[-1]
    if last.startswith("OUTSIDE "):
        names = last[len("OUTSIDE "):].split(",")
        if "scipy" in names:
            return ["The AMV code loads scipy, which the app's Python does not ship."]
        return ["The AMV code loads libraries the bundle does not ship for it: " + ", ".join(names) + "."]
    if last != "READY":
        return ["The AMV code did not say it was ready: " + last[:300]]
    return []


def main(argv) -> int:
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    got = problems(argv[1], argv[2] if len(argv) == 3 else None)
    if got:
        for g in got:
            print("FAIL " + g)
        return 1
    print("The AMV maker can run from this folder.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
