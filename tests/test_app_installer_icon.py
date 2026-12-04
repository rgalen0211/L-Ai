"""Walk 5 finding A1b (CONNECT 12-04): the setup carries the Ryagram icon: the setup file's own icon, the Start menu shortcut's and the Apps list entry's. The icon is the site's icon file byte for byte
(favicon.ico, SHA-256 pinned), installed next to the program and NOT part of the bundle (so the bundle's file list and manifest do not change). The compiler is a stand-in here (as in
tools/check-app-installer.py, whose helpers this uses), so this proves the builder's rules and the script it writes; that Windows draws the icon is a separate look at a real setup.
Must-fails: tests/app_installer_icon_mutants.py.

    py -I -B tests/test_app_installer_icon.py <NEW empty scratch folder on D:>
"""
from __future__ import annotations

import hashlib
import importlib.util
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent / "tools"
sys.path.insert(0, str(TOOLS))
if len(sys.argv) < 2:
    sys.exit("give a NEW empty scratch folder on D: as the one argument")
FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "   <- " + str(detail)[:300]))
    if not ok:
        FAILS.append(name)


spec = importlib.util.spec_from_file_location("cai", TOOLS / "check-app-installer.py")
cai = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cai)
mai = cai.mai

SITE_ICON = HERE.parent / "brand" / "Ryagram.ico"
PINS = __import__("json").loads((HERE.parent / "brand" / "PINS.json").read_text(encoding="utf-8"))
check("N1 the builder's pin is the one in brand/PINS.json and it is the hash of brand/Ryagram.ico (the ONE place the logo lives)", SITE_ICON.is_file() and len(mai.ICON_SHA256) == 64 and mai.ICON_SHA256 == PINS["ico_sha256"] == hashlib.sha256(SITE_ICON.read_bytes()).hexdigest(), mai.ICON_SHA256)

root = cai.fresh("w")
b = cai.make_bundle(root)
stub = cai.make_stub(root)
before = {p.relative_to(b).as_posix(): cai.sha(p) for p in b.rglob("*") if p.is_file()}
info, err, out = cai.attempt(root, "o1", bundle=b, iscc=stub)
check("N2 a good build still makes the setup", bool(info) and not err, err)
iss = (out / "app.iss").read_text(encoding="ascii") if (out / "app.iss").is_file() else ""
setup_icon = re.search(r"^SetupIconFile=(.*)$", iss, re.M)
check("N3 the script gives the setup file its own icon, from the copy beside the script", bool(setup_icon) and setup_icon.group(1) == str(out).replace("/", "\\") + "\\Ryagram.ico", setup_icon and setup_icon.group(1))
check("N4 the Apps list entry shows the icon from the installed copy", "UninstallDisplayIcon={app}\\Ryagram.ico" in iss, None)
files = re.findall(r"^\[Files\]\r?\n((?:(?!\[).+\r?\n)+)", iss, re.M)
check("N5 the icon is installed into the program folder as its own line (not from the bundle)", bool(files) and f'Source: "{str(out).replace("/", chr(92))}\\Ryagram.ico"; DestDir: "{{app}}"; Flags: ignoreversion' in files[0], files[:1])
shortcut = [l for l in iss.splitlines() if l.startswith('Name: "{autoprograms}\\Ryagram"')]
check("N6 the one Start menu entry names the icon and still runs Open Ryagram.bat, minimized", len(shortcut) == 1 and 'IconFilename: "{app}\\Ryagram.ico"' in shortcut[0] and 'Filename: "{app}\\Open Ryagram.bat"' in shortcut[0] and "runminimized" in shortcut[0], shortcut)
check("N7 the copy beside the script is the logo icon (brand/Ryagram.ico), byte for byte", (out / "Ryagram.ico").is_file() and (out / "Ryagram.ico").read_bytes() == SITE_ICON.read_bytes(), None)
check("N8 the bundle is not changed by it (no icon in it, every file as before)", before == {p.relative_to(b).as_posix(): cai.sha(p) for p in b.rglob("*") if p.is_file()} and not (b / "Ryagram.ico").exists(), None)
check("N9 the script still has no [Registry], no tasks, no auto-start and no download code", not re.search(r"^\[(Registry|UninstallRun|Tasks|InstallDelete)\]", iss, re.M) and not re.search(r"(?i)startup|runonce|autostart|service|fileassoc|ChangesAssociations|DownloadTemporaryFile|wininet|http", iss), None)

# a wrong or missing icon file: no setup is built, nothing is left behind
bad = root / "not-the-icon.ico"
bad.write_bytes(SITE_ICON.read_bytes() + b"x")
i2, e2, o2 = cai.attempt(root, "o2", bundle=b, iscc=stub, icon_source=bad)
check("N10 an icon file that is not the pinned one is refused with a plain sentence, and no folder is left", i2 is None and e2 and "icon" in e2.lower() and not o2.exists(), (i2, e2, o2.exists()))
i3, e3, o3 = cai.attempt(root, "o3", bundle=b, iscc=stub, icon_source=root / "absent.ico")
check("N11 a missing icon file is refused the same way", i3 is None and e3 and "icon" in e3.lower() and not o3.exists(), (i3, e3))

shutil.rmtree(root, ignore_errors=True)
print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
