"""MUST-FAIL runner for the app's Ryagram mark (tests/test_app_icon.py, CONNECT 12-03, Ryan's walk 5 finding A1). It plants ONE fault at a time in a SCRATCH COPY of tools/ and the two tests it
needs (the real files are never touched), runs tests/test_app_icon.py FROM THAT COPY, and requires a FAIL line (rc 1, never a crash). A baseline run on an unbroken copy must pass first, and each
fault's text must occur EXACTLY once. Nothing is deleted: every copy and log stays in the scratch folder.

    py -I -B tests/app_icon_mutants.py <a NEW scratch folder on D:>       rc 0 = every fault caught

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

DM, ICO, MAB = "tools/desktop_maker.py", "tools/ryagram_icon.py", "tools/make_app_bundle.py"
M = [
    (DM, "the icon address answers nothing again", 'elif path in ("/favicon.ico", "/ryagram-mark.png"):', 'elif path == "/never-used-icon-path":'),
    (DM, "the icon is served to any host name", '            if self._host_ok():\n                self._send(200, _icon_png(), "image/png")', '            if True:\n                self._send(200, _icon_png(), "image/png")'),
    (DM, "the icon is sent with the wrong type", '_send(200, _icon_png(), "image/png")', '_send(200, _icon_png(), "image/x-icon")'),
    (DM, "the page still says Desktop maker in the tab", "<title>Ryagram</title><link rel=\"icon\"", "<title>Desktop maker</title><link rel=\"icon\""),
    (DM, "the heading has no logo", '<h1><img class="brand-mark" src="/ryagram-mark.png" alt="" width="40" height="40"> Ryagram</h1>', "<h1>Ryagram</h1>"),
    (DM, "the tab has no icon link", '<link rel="icon" type="image/png" href="/ryagram-mark.png">', ""),
    (DM, "the logo has no size rule", ".brand-mark{width:40px;height:40px;", ".brand-mark-x{width:40px;height:40px;"),
    (ICO, "the mark's bytes are cut short", "    return base64.b64decode(\"\".join(_PNG_128_B64))", "    return base64.b64decode(\"\".join(_PNG_128_B64))[:-1]"),
    (ICO, "the mark is another picture", '_PNG_128_B64 = (\n    "iVBORw0KGgo', '_PNG_128_B64 = (\n    "iVBORw0KGgp'),
    (MAB, "the new tool does not travel in the app", 'RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_icon.py",)', "RUNTIME_TOOLS = RUNTIME_TOOLS + ()"),
]


def make_copy(name):
    d = BASE / name
    (d / "tools").mkdir(parents=True)
    (d / "tests").mkdir()
    for p in (ROOT / "tools").glob("*.py"):
        shutil.copy2(p, d / "tools" / p.name)
    for t in ("test_app_icon.py", "test_app_calibrate.py"):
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
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost")
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "tests" / "test_app_icon.py")], cwd=str(d), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=900)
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
