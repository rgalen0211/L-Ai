"""MUST-FAIL runner for tests/test_brand_swap.py (CONNECT 12-04). ONE fault at a time in a SCRATCH COPY of tools/, brand/ and the tests (the real files are never touched); each must give a FAIL line (rc 1, not a crash).
A baseline on the unbroken copy must pass first; each fault's text must occur exactly once. Run it ALONE in this tree.

    py -I -B tests/brand_swap_mutants.py <a NEW scratch folder on D:>       rc 0 = every fault caught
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
BS = "tools/brand_swap.py"
M = [
    (BS, "a dry run also writes into the checkout", '    if not apply:\n', '    (ROOT / "brand").mkdir(exist_ok=True)\n    (ROOT / "brand" / "PINS.json").write_bytes((out / "PINS.json").read_bytes())\n    if not apply:\n'),
    (BS, "a logo that is not square is accepted", '    if img.width != img.height:\n', '    if False:\n'),
    (BS, "a logo that is too small is accepted", '    if img.width < MIN_SIDE:\n', '    if False:\n'),
    (BS, "the pins are not applied", '("PINS.json", ROOT / "brand" / "PINS.json"), ', ''),
    (BS, "the app page's mark is not applied", ', ("ryagram_icon.py", ROOT / "tools" / "ryagram_icon.py")', ''),
    (BS, "the icon loses its 256 px frame", 'SIZES = (16, 24, 32, 48, 64, 128, 256)', 'SIZES = (16, 24, 32, 48, 64, 128)'),
    (BS, "the pin is the hash of another file", '"ico_sha256": hashlib.sha256(ico).hexdigest()', '"ico_sha256": hashlib.sha256(ico + b"x").hexdigest()'),
    (BS, "a result folder with files in it is used", '    if out.exists() and any(out.iterdir()):\n', '    if False:\n'),
]


def make_copy(name):
    d = BASE / name
    (d / "tools").mkdir(parents=True)
    (d / "tests").mkdir()
    for p in (ROOT / "tools").glob("*.py"):
        shutil.copy2(p, d / "tools" / p.name)
    for t in ("test_app_icon.py", "test_app_calibrate.py", "test_app_installer_icon.py", "test_brand_swap.py"):
        shutil.copy2(ROOT / "tests" / t, d / "tests" / t)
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
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost", TEMP=str(BASE), TMP=str(BASE))
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "tests" / "test_brand_swap.py"), str(d / "work")], cwd=str(d), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=1800)
    (BASE / f"log-{tag}.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    return r.returncode, [l.strip() for l in r.stdout.splitlines() if l.startswith("FAIL")], "Traceback" in r.stderr


def main() -> int:
    rc, fails, _ = run(make_copy("base"), "base")
    print(f"baseline (unbroken copy): rc {rc}, {len(fails)} failures")
    if rc != 0:
        print("The unbroken copy does not pass, so no fault can be judged. Stopped.")
        return 2
    caught = 0
    for i, (fn, what, old, new) in enumerate(M):
        d = make_copy(f"m{i}")
        n = replace_once(d / fn, old, new)
        if n != 1:
            print(f"  BROKEN m{i}: {what} (text found {n} times, need 1)")
            continue
        rc, fails, crashed = run(d, f"m{i}")
        hit = rc == 1 and bool(fails) and not crashed
        caught += hit
        print(f"  {'CAUGHT' if hit else 'MISSED'} m{i}: {what}  [rc {rc}; {len(fails)} failed; first: {fails[0][:90] if fails else ('crashed' if crashed else 'none')}]")
    print(f"faults caught: {caught} of {len(M)}")
    return 0 if caught == len(M) else 1


if __name__ == "__main__":
    sys.exit(main())
