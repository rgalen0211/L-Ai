"""MUST-FAIL runner for the setup's icon (tests/test_app_installer_icon.py, CONNECT 12-04, Ryan's walk 5 finding A1b). It plants ONE fault at a time in a SCRATCH COPY of tools/, the site icon and the
test it needs (the real files are never touched), runs tests/test_app_installer_icon.py FROM THAT COPY, and requires a FAIL line (rc 1, never a crash). A baseline run on an unbroken copy must pass first,
and each fault's text must occur EXACTLY once. Nothing is deleted: every copy and log stays in the scratch folder.

    py -I -B tests/app_installer_icon_mutants.py <a NEW scratch folder on D:>       rc 0 = every fault caught

Run it ALONE in this tree (one runner at a time).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
if BASE is None or (BASE.exists() and any(BASE.iterdir())) or not str(BASE).upper().startswith("D:"):
    sys.exit("Give a NEW scratch folder on D:.")
BASE.mkdir(parents=True, exist_ok=True)

MAI = "tools/make_app_installer.py"
ICOCOPY = "        (out / ICON_NAME).write_bytes(icon.read_bytes())\n"
M = [
    (MAI, "the setup file has no icon of its own", "SetupIconFile=__OUT_DIR__\\__ICON__\n", ""),
    (MAI, "the Apps list entry has no icon", "UninstallDisplayIcon={app}\\__ICON__\n", ""),
    (MAI, "the icon is not installed next to the program", 'Source: "__OUT_DIR__\\__ICON__"; DestDir: "{app}"; Flags: ignoreversion\n', ""),
    (MAI, "the Start menu shortcut has no icon", 'IconFilename: "{app}\\__ICON__"; ', ""),
    (MAI, "the icon's name is never filled into the script", '         .replace("__ICON__", ICON_NAME)\n', ""),
    ("brand/PINS.json", "the pinned hash is another file's", '"ico_sha256": "24a3e60f5c9dc59cea8fba3814492b66a7e2377435aedb20066f88abf8864b8d"', '"ico_sha256": "24a3e60f5c9dc59cea8fba3814492b66a7e2377435aedb20066f88abf8864b8e"'),
    (MAI, "any icon file is accepted (no hash check)", " or verify_bundle.sha256_file(icon) != ICON_SHA256:", ":"),
    (MAI, "the icon is not copied beside the script", ICOCOPY, ""),
    (MAI, "the icon is also put into the bundle", ICOCOPY, ICOCOPY + "        (bundle / ICON_NAME).write_bytes(icon.read_bytes())\n"),
    (MAI, "a run line that starts a download appears in the script", "[Run]\n", '[Run]\nFilename: "http://example.invalid/x.exe"\n'),
]


def make_copy(name):
    d = BASE / name
    (d / "tools").mkdir(parents=True)
    (d / "tests").mkdir()
    for p in (ROOT / "tools").glob("*.py"):
        shutil.copy2(p, d / "tools" / p.name)
    shutil.copy2(ROOT / "tests" / "test_app_installer_icon.py", d / "tests" / "test_app_installer_icon.py")
    shutil.copytree(ROOT / "brand", d / "brand")
    return d


def replace_once(path: Path, old: str, new: str) -> int:
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") // 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    n = s.count(old)
    if n != 1:
        return n
    path.write_bytes((s.replace(old, new).replace("\n", "\r\n") if crlf else s.replace(old, new)).encode("utf-8"))
    return 1


def run(d: Path, tag: str):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost")
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "tests" / "test_app_installer_icon.py"), str(d / "ci")], cwd=str(d), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900)
    (BASE / f"log-{tag}.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    fails = [l.strip() for l in r.stdout.splitlines() if l.startswith("FAIL")]
    return r.returncode, fails, ("Traceback" in r.stderr)


def main() -> int:
    d = make_copy("base")
    rc, fails, crashed = run(d, "base")
    print(f"baseline (unbroken copy): rc {rc}, {len(fails)} failures")
    if rc != 0:
        print("The unbroken copy does not pass, so no fault can be judged. Stopped.")
        return 2
    caught = 0
    for i, (fn, what, old, new) in enumerate(M):
        d = make_copy(f"m{i}")
        n = replace_once(d / fn, old, new)
        if n != 1:
            print(f"  BROKEN m{i}: {what} (the text to change was found {n} times in {fn}, need 1)")
            continue
        rc, fails, crashed = run(d, f"m{i}")
        hit = rc == 1 and bool(fails) and not crashed
        caught += hit
        print(f"  {'CAUGHT' if hit else 'MISSED'} m{i}: {what}  [rc {rc}; {len(fails)} failed; first: {fails[0][:90] if fails else ('crashed' if crashed else 'none')}]")
    print(f"faults caught: {caught} of {len(M)}")
    return 0 if caught == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
