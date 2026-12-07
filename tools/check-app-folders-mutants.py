"""MUST-FAIL runner for tools/check-app-folders.py (CONNECT 11-28). It plants ONE fault at a time in a SCRATCH COPY of tools/ (the real files are never touched), runs the check against that copy, and requires the
check to fail. A baseline run on an unbroken copy must pass first (a nonzero exit on a broken run only counts as a catch when the unbroken run was green).

    py -3.12 -B tools/check-app-folders-mutants.py <engine kit folder> <a built bundle's python folder> <a NEW scratch folder on D:>

Run it ALONE in this tree, one at a time. Nothing is deleted: each copy and each log stays in the scratch folder.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT, PYHOME, BASE = sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve()
if BASE.exists() and any(BASE.iterdir()):
    sys.exit("Give a NEW scratch folder.")
BASE.mkdir(parents=True, exist_ok=True)

# (name, file, old text, new text, which part of the check sees it)
MUTANTS = [
    ("the app ignores the settings file (films go to the default folder)", "desktop_maker.py", "    return got[1], got[0]", "    return Path(work), Path(out)", "a"),
    ("no limit on the length of the folder name", "desktop_maker.py", 'if _utf16_len(p) > FOLDER_MAX_CHARS + len("\\\\films"):', "if False:", "a"),
    ("a double quote and other forbidden letters are not refused", "desktop_maker.py", "FOLDER_BAD_CHARS = set('<>\"|?*') | {chr(i) for i in range(32)}", "FOLDER_BAD_CHARS = set()", "a"),
    ("an unusable name falls back to the default folders instead of stopping", "desktop_maker.py", "        if why:\n            raise SystemExit(why + FOLDER_FIX)\n    f_, w_", "        if why:\n            return Path(work), Path(out)\n    f_, w_", "a"),
    ("the name goes through variable expansion (%PATH% becomes something else)", "desktop_maker.py", 'f_, w_ = Path(os.path.normpath(rec["films"])), Path(os.path.normpath(rec["work"]))',
     'f_, w_ = Path(os.path.normpath(os.path.expandvars(rec["films"]))), Path(os.path.normpath(os.path.expandvars(rec["work"])))', "a"),
    ("a name ending in a dot or a space is accepted", "desktop_maker.py", 'if os.name == "nt" and any(x and (x.endswith(".") or x.endswith(" ")) for x in parts):', "if False:", "a"),
    ("a folder inside the program folders is accepted", "desktop_maker.py", 'PROGRAM_DIRS = ("python", "ffmpeg", "ryagram", "tools", "recipes", "docs", "models")', "PROGRAM_DIRS = ()", "a"),
    ("films and work may be the same folder", "desktop_maker.py", "    if f_ == w_ or f_ in w_.parents or w_ in f_.parents:", "    if False:", "a"),
    ("a relative or UNC name is accepted", "desktop_maker.py", 'if not re.match(r"^[A-Za-z]:[\\\\/]", p) or p.startswith(("\\\\\\\\", "//")):', "if False:", "a"),
    ("the start file does not turn delayed expansion off", "make_app_bundle.py", '"setlocal DisableDelayedExpansion",', '"setlocal",', "b"),
    ("the app prints a folder name with plain print() (a console that cannot show a letter crashes it)", "desktop_maker.py", 'print(text.encode(enc, "replace").decode(enc), flush=True)', "print(text, flush=True)", "b"),
    ("the start file does not pass the settings file at all", "make_app_bundle.py", "--settings \"%~dp0' + SETTINGS_NAME + '\" ", "", "b"),
]


def make_copy(name):
    d = BASE / name
    d.mkdir()
    for p in HERE.glob("*.py"):
        shutil.copy2(p, d / p.name)
    for p in HERE.glob("*.sha256"):
        shutil.copy2(p, d / p.name)
    return d


def replace_once(path: Path, old: str, new: str) -> bool:
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") // 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    if s.count(old) != 1:
        return False
    s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    return True


def run(tools: Path, only: str, tag: str):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-B", str(HERE / "check-app-folders.py"), KIT, PYHOME, str(BASE / f"run-{tag}"), "--tools", str(tools), *(["--only", only] if only else [])],
                       capture_output=True, text=True, errors="replace", env=env, timeout=900)
    (BASE / f"log-{tag}.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    fails = [l.strip() for l in r.stdout.splitlines() if l.startswith("  FAIL")]
    return r.returncode, fails


def main():
    base = make_copy("baseline")
    rc, fails = run(base, "", "baseline")
    print(f"baseline (unbroken copy): exit {rc}, {len(fails)} failures")
    if rc != 0:
        print("The unbroken copy does not pass, so no mutant can be judged. Stopped.")
        return 2
    caught = 0
    for i, (what, fn, old, new, part) in enumerate(MUTANTS):
        d = make_copy(f"m{i}")
        planted = replace_once(d / fn, old, new)
        if not planted:
            print(f"  NOT PLANTED m{i}: {what} (the text to change was not found exactly once in {fn})")
            continue
        rc, fails = run(d, part, f"m{i}")
        ok = rc != 0 and bool(fails)
        caught += ok
        print(f"  {'CAUGHT' if ok else 'MISSED'} m{i}: {what}  [part {part}; exit {rc}; {len(fails)} checks failed; first: {(fails[0][:110] if fails else '-')}]")
    print(f"mutants caught: {caught} of {len(MUTANTS)}")
    return 0 if caught == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
