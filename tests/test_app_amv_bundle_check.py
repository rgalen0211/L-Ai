"""tools/check_amv_bundle.py (WORKER 12-07): does it pass a folder whose AMV code imports with only the standard library and numpy, and refuse, in a plain
sentence, each way that can go wrong? Invented folders only, in a new temporary folder; nothing is downloaded, no dialog, no network.

  A  the checker itself on invented engine folders (this PC's Python stands in for the bundle's; numpy must be installed here, as it is for the bundle builder)
  B  OPTIONAL, real: AMV_ENGINE_TREE=<a Ryagram tree or kit with the AMV code> and AMV_BUNDLE_PYTHON=<a built bundle's python.exe>; and/or
     AMV_BUNDLE_APP=<a built app folder: ryagram/ and python/ side by side>; each said NOT RUN when unset

    py -I -B tests/test_app_amv_bundle_check.py          (CHECK_AMV_TOOL=<a copy of the tool> tests that copy instead: the fault runner uses it)
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = Path(os.environ.get("CHECK_AMV_TOOL") or ROOT / "tools" / "check_amv_bundle.py")
spec = importlib.util.spec_from_file_location("check_amv_bundle_under_test", TOOL)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)



def P(*a):
    """problems(), but a crash inside it is an answer the checks below can see (a FAIL line), not a traceback that stops the test."""
    try:
        return C.problems(*a)
    except Exception as e:  # noqa: BLE001
        return [f"CRASHED {type(e).__name__}: {str(e)[:120]}"]


GOOD = {
    "ryagram/__init__.py": "",
    "ryagram/amv/__init__.py": "",
    "ryagram/amv/npdsp.py": "import numpy as np\n\ndef ramp(n):\n    return np.arange(n)\n",
    "ryagram/local/__init__.py": "",
    "ryagram/local/amv_build.py": "import json, math\nfrom ryagram.amv import npdsp\n",
    "ryagram/local/amv_request.py": "from ryagram.local import amv_build\n",
}


def folder(tmp: Path, name: str, changes: dict | None = None, drop: tuple = ()) -> Path:
    d = tmp / name
    files = dict(GOOD, **(changes or {}))
    for rel, text in files.items():
        if rel in drop:
            continue
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return d


tmp = Path(tempfile.mkdtemp(prefix="amv-bundle-check-"))
PY = sys.executable

print("A  the checker on invented engine folders")
try:
    import numpy  # noqa: F401
    have_numpy = True
except ImportError:
    have_numpy = False
check(have_numpy, "this PC's Python has numpy (the bundle builder copies it from here), so the good folder can pass")

got = P(folder(tmp, "good"), PY)
check(got == [], f"a folder whose AMV code needs only the standard library and numpy passes ({got})")
check(C.main(["x", str(tmp / "good"), PY]) == 0, "main() answers 0 for it")

got = P(folder(tmp, "no-request", drop=("ryagram/local/amv_request.py",)), PY)
check(len(got) == 1 and "cannot make an AMV" in got[0] and "ryagram/local/amv_request.py" in got[0], f"MUST-FAIL: a folder without amv_request.py is named in a sentence ({got})")
got = P(folder(tmp, "no-amv", drop=("ryagram/amv/__init__.py", "ryagram/amv/npdsp.py")), PY)
check(len(got) == 1 and "ryagram/amv/__init__.py" in got[0] and "ryagram/amv/npdsp.py" in got[0], f"MUST-FAIL: a lean kit cut without the AMV package names both files ({got})")
check(C.main(["x", str(tmp / "no-amv"), PY]) == 1, "main() answers 1 for it")

got = P(folder(tmp, "broken", {"ryagram/local/amv_build.py": "import json\ndef (:\n"}), PY)
check(len(got) == 1 and got[0].startswith("The AMV code does not load from this folder: "), f"MUST-FAIL: AMV code that cannot be imported is refused in words ({got})")

got = P(folder(tmp, "broken-request", {"ryagram/local/amv_request.py": "from ryagram.local import amv_build\nraise ImportError('the request entry is broken')\n"}), PY)
check(len(got) == 1 and "the request entry is broken" in got[0], f"MUST-FAIL: the second entry (amv_request) is imported too, not only amv_build ({got})")

fake_scipy = {"scipy/__init__.py": "", "ryagram/amv/npdsp.py": "import numpy as np\nimport scipy\n"}
got = P(folder(tmp, "scipy-there", fake_scipy), PY)
check(got == ["The AMV code loads scipy, which the app's Python does not ship."], f"MUST-FAIL: AMV code that loads scipy is named, even where a scipy can be found ({got})")
got = P(folder(tmp, "scipy-missing", {"ryagram/amv/npdsp.py": "import numpy as np\nimport scipy_not_on_this_pc_1207 as scipy\nfrom scipy import signal\n"}), PY)
check(len(got) == 1 and got[0].startswith("The AMV code asks for scipy, which the app's Python does not have"), f"MUST-FAIL: AMV code that asks for a scipy that is not there says so in its own sentence ({got})")

other = {"handyextras/__init__.py": "", "ryagram/local/amv_build.py": "import json\nimport handyextras\nfrom ryagram.amv import npdsp\n"}
got = P(folder(tmp, "other-lib", other), PY)
check(len(got) == 1 and "does not ship for it: handyextras" in got[0], f"MUST-FAIL: any other outside library the AMV code loads is named ({got})")

got = P(folder(tmp, "good2"), tmp / "nowhere" / "python.exe")
check(len(got) == 1 and got[0].startswith("There is no Python at "), f"MUST-FAIL: a folder without its Python says so ({got})")
win = folder(tmp, "win-default")
check(C.default_python(win) == win / "python" / "python.exe", "with no Python inside, the Windows place is named (the sentence then says it is missing)")
mac = folder(tmp, "mac-default")
(mac / "python" / "bin").mkdir(parents=True)
(mac / "python" / "bin" / "python3").write_text("", encoding="utf-8")
check(C.default_python(mac) == mac / "python" / "bin" / "python3", "a Mac folder's own Python is found at python/bin/python3")
check(C.main(["x"]) == 2, "main() with no folder answers 2 (usage)")

here = os.getcwd()
try:
    os.chdir(tmp)
    got = P("good", PY)
finally:
    os.chdir(here)
check(got == [], f"a folder named by a relative path is found (the probe runs inside the folder) ({got})")

# A built app: the Python and its standard library sit INSIDE the checked folder (python/Lib). A junction python/ -> this PC's Python makes that shape
# without copying a Python; the test unlinks its own junction at the end (os.rmdir removes the link only, never what it points at).
links = []
if os.name == "nt":
    sitepkg = {"ryagram/local/amv_build.py": "import json\nimport pip\nfrom ryagram.amv import npdsp\n"}
    for name, extra in (("app-shaped", None), ("app-shaped-extra", other), ("app-shaped-sitepkg", sitepkg)):
        app = folder(tmp, name, extra)
        link = app / "python"
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), sys.base_prefix], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if r.returncode == 0 and link.is_junction():
            links.append(link)
    try:
        if len(links) == 3:
            got = P(tmp / "app-shaped")
            check(got == [], f"a built-app-shaped folder (its own Python inside, found by default) passes: that Python's standard library is not outside ({got})")
            got = P(tmp / "app-shaped-extra")
            check(len(got) == 1 and "does not ship for it: handyextras" in got[0],
                  f"MUST-FAIL: in a built-app-shaped folder a library loose beside ryagram/ is still named ({got})")
            got = P(tmp / "app-shaped-sitepkg")
            check(len(got) == 1 and "does not ship for it: pip" in got[0],
                  f"MUST-FAIL: in a built-app-shaped folder a library from that Python's own site-packages (pip) is still named ({got})")
        else:
            check(False, "could not make the app-shaped folders (mklink /J)")
    finally:
        for link in links:
            if link.is_junction():
                os.rmdir(link)
else:
    print("  NOT RUN  the app-shaped folder (it is made with a Windows junction)")

print("B  OPTIONAL, real engine code with a real bundle Python")
tree, bpy = os.environ.get("AMV_ENGINE_TREE", ""), os.environ.get("AMV_BUNDLE_PYTHON", "")
if tree and bpy:
    got = P(tree, bpy)
    check(got == [], f"the real AMV code imports with that bundle's Python, numpy only, no scipy ({got})")
else:
    print("  NOT RUN  part B: set AMV_ENGINE_TREE and AMV_BUNDLE_PYTHON to run it")
app = os.environ.get("AMV_BUNDLE_APP", "")
if app:
    got = P(app)
    check(got == [], f"a real built app folder runs the AMV code with its own Python ({got})")
else:
    print("  NOT RUN  part B app: set AMV_BUNDLE_APP to a built app folder to run it")

print("RESULT:", "PASS" if not FAILS else f"FAIL ({len(FAILS)})")
print("left for the owner's tidy:", tmp)
sys.exit(1 if FAILS else 0)
