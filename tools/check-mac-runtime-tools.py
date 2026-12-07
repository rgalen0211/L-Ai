"""tools/mac_wheel_floor.py and tools/mac_runtime_manifest.py, with MUST-FAILs (WORKER 12-07; CC2's 12-07 gaps table: both run only in the
Mac runtime workflow on a Mac runner, and nothing checked them). Builds FAKE site-packages folders and a fake tarball under the base folder
given; every library name is invented. Runs on any PC: neither tool needs a Mac.

    py -I -B tools/check-mac-runtime-tools.py <scratch base folder on D:>
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mac_wheel_floor as W  # noqa: E402

if len(sys.argv) < 2:
    sys.exit("give a scratch base folder")
Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
BASE = Path(tempfile.mkdtemp(prefix="mac-runtime-tools-", dir=sys.argv[1]))
FAILS = []
NL = chr(10)


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def site(name: str, libs: dict) -> Path:
    """a fake site-packages: {library: [wheel tags]}; each gets NAME-1.0.dist-info with METADATA and WHEEL"""
    s = BASE / name / "site-packages"
    s.mkdir(parents=True)
    for lib, tags in libs.items():
        d = s / f"{lib}-1.0.dist-info"
        d.mkdir()
        (d / "METADATA").write_text(f"Metadata-Version: 2.1{NL}Name: {lib}{NL}Version: 1.0{NL}", encoding="utf-8")
        (d / "WHEEL").write_text(f"Wheel-Version: 1.0{NL}Generator: invented{NL}" + "".join(f"Tag: {t}{NL}" for t in tags), encoding="utf-8")
    return s


def cli(tool: str, *args, env=None) -> tuple:
    r = subprocess.run([sys.executable, "-I", "-B", str(HERE / tool), *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **(env or {})}, timeout=120)
    return r.returncode, r.stdout + r.stderr


print("A. the wheel floor (the oldest macOS the app supports)")
fine = site("fine", {"plainlib": ["py3-none-any"], "oldwheel": ["cp312-cp312-macosx_10_9_universal2"], "atfloor": ["cp312-cp312-macosx_11_0_arm64"],
                     "twotags": ["cp312-cp312-macosx_10_13_x86_64", "cp312-cp312-macosx_11_0_arm64"]})
check(W.too_new(fine, (11, 0)) == [], "pure-python, older and exactly-at-the-floor wheels all fit macOS 11.0")
rc, out = cli("mac_wheel_floor.py", fine, "11.0")
check(rc == 0 and "all 4 installed libraries run on macOS 11.0" in out, f"the command passes them and counts them (rc {rc})")
new = site("new", {"plainlib": ["py3-none-any"], "newlib": ["cp312-cp312-macosx_14_0_arm64"]})
check(W.too_new(new, (11, 0)) == ["newlib-1.0.dist-info: cp312-cp312-macosx_14_0_arm64"], "MUST-FAIL: a wheel built for macOS 14 is named (it would not start on an older Mac)")
rc, out = cli("mac_wheel_floor.py", new, "11.0")
check(rc == 1 and "newlib-1.0.dist-info" in out and "plainlib" not in out, f"MUST-FAIL: the command fails with that name only (rc {rc})")
minor = site("minor", {"minorlib": ["cp312-cp312-macosx_11_1_arm64"]})
check(len(W.too_new(minor, (11, 0))) == 1, "MUST-FAIL: 11.1 is newer than 11.0 (the minor number counts)")
check(W.too_new(minor, (11, 1)) == [], "  and fits a floor of 11.1")
mixed = site("mixed", {"mixlib": ["cp312-cp312-macosx_10_13_x86_64", "cp312-cp312-macosx_12_0_arm64"]})
check(len(W.too_new(mixed, (11, 0))) == 1, "MUST-FAIL: one too-new tag among good ones is still named")
twelve = site("twelve", {"tenlib": ["cp312-cp312-macosx_10_15_x86_64"]})
check(W.too_new(twelve, (11, 0)) == [], "10.15 fits 11.0 (numbers, not text: '10' is not after '11')")
tens = site("tens", {"tenminor": ["cp312-cp312-macosx_11_10_arm64"], "ninemajor": ["cp39-cp39-macosx_9_0_x86_64"]})
check(W.too_new(tens, (11, 9)) == ["tenminor-1.0.dist-info: cp312-cp312-macosx_11_10_arm64"],
      "MUST-FAIL: compared as numbers: 11.10 is newer than a floor of 11.9, and 9.0 is older (as text both would go wrong)")
empty = BASE / "empty" / "site-packages"
empty.mkdir(parents=True)
rc, out = cli("mac_wheel_floor.py", empty, "11.0")
check(rc == 1, f"MUST-FAIL: an EMPTY site-packages fails (a broken install is not 'all fit') (rc {rc})")

print("B. the runtime manifest (what the tarball holds)")
tgz = BASE / "ryagram-mac-runtime-arm64.tar.gz"
tgz.write_bytes(bytes(range(256)) * 50)
want = hashlib.sha256(tgz.read_bytes()).hexdigest()
env = {"ARCH": "arm64", "MACOS_FLOOR": "11.0", "PBS_NAME": "invented-python-build", "PBS_SHA": "0" * 64, "GITHUB_SHA": "1" * 40}
rc, out = cli("mac_runtime_manifest.py", tgz, fine, env=env)
try:
    m = json.loads(out)
except ValueError:
    m = {}
check(rc == 0 and m.get("schema") == "ryagram.mac-runtime/0", f"the manifest is JSON with its schema (rc {rc})")
check(m.get("tarball_sha256") == want and m.get("tarball") == tgz.name, "MUST-FAIL: it names the tarball and its RIGHT SHA-256")
check(m.get("libraries") == {"atfloor": "1.0", "oldwheel": "1.0", "plainlib": "1.0", "twotags": "1.0"}, "MUST-FAIL: it lists every installed library with its version, sorted")
check(list(m.get("libraries", {})) == sorted(m.get("libraries", {})), "  in name order (the same runtime always gives the same text)")
check(m.get("arch") == "arm64" and m.get("macos_floor") == "11.0" and m.get("commit") == "1" * 40 and m.get("python_build") == "invented-python-build",
      "it records the arch, the floor, the commit and the Python build it was given")
check(m.get("signed") is False and "No Ryagram code" in m.get("contains", ""), "MUST-FAIL: it says it is unsigned and holds no Ryagram code")

print()
print("FAILED:" if FAILS else "all passed")
for x in FAILS:
    print("  " + x)
sys.exit(1 if FAILS else 0)
