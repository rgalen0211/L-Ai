"""The logo swap tool (tools/brand_swap.py, CONNECT 12-04): one square PNG becomes the setup icon, the pins and the app page's mark, in one step, and a wrong file is refused.
Everything runs in a scratch copy of tools/, brand/ and the two icon tests (the real files are never touched), with an INVENTED logo drawn here. Needs Pillow.

    py -I -B tests/test_brand_swap.py <NEW empty scratch folder on D:>
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if len(sys.argv) < 2:
    sys.exit("give a NEW empty scratch folder on D: as the one argument")
BASE = Path(sys.argv[1]).resolve()
if not str(BASE).upper().startswith("D:") or (BASE.exists() and any(BASE.iterdir())):
    sys.exit("Give a NEW empty scratch folder on D:.")
BASE.mkdir(parents=True, exist_ok=True)
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   <- " + str(detail)[:300]))
    if not ok:
        FAILS.append(name)


try:
    from PIL import Image, ImageDraw
except ImportError:
    print("SKIPPED  Pillow is not installed: the swap tool's checks are NOT RUN here (rc 2: not a pass)")
    sys.exit(2)

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost", TEMP=str(BASE), TMP=str(BASE))


def tree(name):
    d = BASE / name
    (d / "tools").mkdir(parents=True)
    (d / "tests").mkdir()
    for p in (ROOT / "tools").glob("*.py"):
        shutil.copy2(p, d / "tools" / p.name)
    for t in ("test_app_icon.py", "test_app_calibrate.py", "test_app_installer_icon.py"):
        shutil.copy2(ROOT / "tests" / t, d / "tests" / t)
    shutil.copytree(ROOT / "brand", d / "brand")
    return d


def swap(d, *args):
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "tools" / "brand_swap.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, timeout=300)
    return r.returncode, r.stdout + r.stderr


def logo(path, size=512, color=(30, 120, 200, 255)):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.ellipse((size // 8, size // 8, size - size // 8, size - size // 8), fill=color)
    dr.rectangle((size // 3, size // 3, size - size // 3, size - size // 3), fill=(255, 255, 255, 255))
    img.save(path)
    return path


def snap(d):
    return {p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in (d / "brand").rglob("*") if p.is_file()} | {"tools/ryagram_icon.py": hashlib.sha256((d / "tools" / "ryagram_icon.py").read_bytes()).hexdigest()}


good = logo(BASE / "logo.png")
d = tree("t1")
before = snap(d)
rc, out = swap(d, good, BASE / "out1")
check("S1 a dry run succeeds and writes the three files into the NEW folder only", rc == 0 and all((BASE / "out1" / n).is_file() for n in ("Ryagram.ico", "PINS.json", "ryagram_icon.py")) and "DRY RUN" in out, (rc, out[-200:]))
check("S2 a dry run changes nothing in the checkout (brand/ and tools/ryagram_icon.py as before)", snap(d) == before, None)
ico = (BASE / "out1" / "Ryagram.ico").read_bytes()
n = struct.unpack("<H", ico[4:6])[0]
frames = {}
for i in range(n):
    w, h, _, _, _, _, size, off = struct.unpack("<BBBBHHII", ico[6 + 16 * i:22 + 16 * i])
    frames[w or 256] = ico[off:off + size]
check("S3 the icon has the seven sizes, every frame a PNG of its own size", sorted(frames) == [16, 24, 32, 48, 64, 128, 256] and all(f[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", f[16:24]) == (k, k) for k, f in frames.items()), sorted(frames))
pins = json.loads((BASE / "out1" / "PINS.json").read_text(encoding="utf-8"))
check("S4 the pins are the hashes of the new icon and of its 128 px frame, and differ from today's", pins["ico_sha256"] == hashlib.sha256(ico).hexdigest() and pins["png128_sha256"] == hashlib.sha256(frames[128]).hexdigest() and pins["ico_sha256"] != json.loads((ROOT / "brand" / "PINS.json").read_text(encoding="utf-8"))["ico_sha256"], pins)

# refusals: nothing is written
for name, make, words in (
    ("a logo that is not square", lambda p: Image.new("RGBA", (512, 300)).save(p), "square"),
    ("a logo that is too small", lambda p: Image.new("RGBA", (64, 64)).save(p), "at least"),
    ("a file that is not a PNG", lambda p: Image.new("RGB", (512, 512)).save(p, "JPEG"), "PNG"),
    ("a file that is not a picture", lambda p: p.write_bytes(b"not a picture at all"), "could not be read"),
):
    src = BASE / ("bad-" + name.replace(" ", "-") + ".png")
    make(src)
    o = BASE / ("o-" + name.replace(" ", "-"))
    rc, out = swap(d, src, o)
    check("S5 %s is refused in plain words and nothing is written" % name, rc == 1 and "REFUSED" in out and words in out and not o.exists(), (rc, out[-160:]))
(BASE / "taken").mkdir()
(BASE / "taken" / "x.txt").write_text("x")
rc, out = swap(d, good, BASE / "taken")
check("S6 a result folder that is not new and empty is refused", rc == 2 and not (BASE / "taken" / "Ryagram.ico").exists(), (rc, out[-120:]))

# apply, in the copy: the tests that pin the logo pass with the NEW logo and the new pins
a = tree("t2")
rc, out = swap(a, logo(BASE / "logo2.png", color=(200, 60, 60, 255)), BASE / "out2", "--apply")
check("S7 --apply writes brand/Ryagram.ico, brand/PINS.json and tools/ryagram_icon.py", rc == 0 and "APPLIED" in out and snap(a) != snap(d), (rc, out[-200:]))
newpins = json.loads((a / "brand" / "PINS.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(a / "tools"))
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("ri_new", a / "tools" / "ryagram_icon.py")
ri = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ri)
check("S8 the app page's mark is now the new icon's 128 px frame, byte for byte, and its own hash constant says so", hashlib.sha256(ri.png()).hexdigest() == ri.PNG_128_SHA256 == newpins["png128_sha256"] and ri.PNG_128_SHA256 != json.loads((ROOT / "brand" / "PINS.json").read_text(encoding="utf-8"))["png128_sha256"], None)
r = subprocess.run([sys.executable, "-I", "-B", str(a / "tests" / "test_app_icon.py"), str(BASE / "w1")], capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, cwd=str(a), timeout=300)
check("S9 tests/test_app_icon.py passes on the swapped copy (page mark, pins, byte compare with the icon)", r.returncode == 0 and "all checks passed" in r.stdout, r.stdout[-300:] + r.stderr[-200:])
r = subprocess.run([sys.executable, "-I", "-B", str(a / "tests" / "test_app_installer_icon.py"), str(BASE / "w2")], capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, cwd=str(a), timeout=600)
check("S10 tests/test_app_installer_icon.py passes on the swapped copy (the builder takes the new icon with the new pin)", r.returncode == 0 and "all checks passed" in r.stdout, r.stdout[-300:] + r.stderr[-200:])

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
