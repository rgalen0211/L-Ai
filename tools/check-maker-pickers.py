"""The maker's file dialogs each run a small program with `python -c` (tkinter must own its own process). If that program does
not compile, the dialog never opens and the button seems to do nothing: "Use a recipe from a file" did exactly that from 10-27
until 12-05 (a backslash and an n where a newline was meant; found on Ryan's Mac test). This check calls every picker with
subprocess.run swapped for a recorder, so NO dialog opens and nothing runs, and compiles each program it was given.
A must-fail plants the old backslash-n program and sees the check go red. Stdlib only, no browser, no network.

    python tools/check-maker-pickers.py
"""
import importlib.util
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("desktop_maker", ROOT / "tools" / "desktop_maker.py")
dm = importlib.util.module_from_spec(spec)
sys.modules["desktop_maker"] = dm
spec.loader.exec_module(dm)

FAILS = []


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILS.append(what)


def programs(fn, *args):
    """Call a picker with subprocess.run recorded, not run. Returns every program it handed to `python -c`."""
    got = []

    def fake_run(cmd, *a, **k):
        if isinstance(cmd, list) and len(cmd) >= 3 and cmd[1] == "-c":
            got.append(cmd[2])
        return types.SimpleNamespace(returncode=0, stdout=json.dumps("") + "\n", stderr="")

    real = dm.subprocess.run
    dm.subprocess.run = fake_run
    try:
        fn(*args)
    finally:
        dm.subprocess.run = real
    return got


def compiles(code):
    try:
        compile(code, "<python -c>", "exec")
        return True
    except SyntaxError:
        return False


PICKERS = [("pick_images", ()), ("pick_recipe_file", ()), ("pick_files", (True,)), ("pick_files", (False,)), ("pick_folder_path", ())]
print("A. every file dialog's program compiles (no dialog is opened)")
for name, args in PICKERS:
    fn = getattr(dm, name, None)
    if fn is None:
        check(False, f"{name} exists in desktop_maker.py")
        continue
    progs = programs(fn, *args)
    check(len(progs) == 1 and compiles(progs[0]) and "filedialog" in progs[0], f"{name}{args}: one program, it compiles and opens a file dialog")

print("B. MUST-FAIL: the 10-27 recipe-picker program is caught")
old = ("import tkinter as tk" + chr(92) + "nfrom tkinter import filedialog" + chr(92) + "nr = tk.Tk(); r.withdraw()" + chr(92) + "n"
       "res = filedialog.askopenfilename(title='Choose a recipe file')" + chr(92) + "nimport json; print(json.dumps(res or ''))")
check(not compiles(old), "MUST-FAIL: a program joined with a backslash and an n does not compile, so this check would go red on it")
dm_old = lambda: (dm.subprocess.run([sys.executable, "-c", old], capture_output=True), "")[1]  # noqa: E731
progs = programs(dm_old)
check(len(progs) == 1 and not compiles(progs[0]), "MUST-FAIL: the recorder sees the planted program, and it does not compile")

print()
print(f"FAILED: {len(FAILS)}" if FAILS else "RESULT: PASS")
for f in FAILS:
    print("  -", f)
sys.exit(1 if FAILS else 0)
