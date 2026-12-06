"""The macOS TEST build path of the app folder builder (WORKER mac-build-1204), with MUST-FAILs. Runs on Windows with SMALL FAKE inputs in a throwaway folder: a stand-in
python-build-standalone tree (bin/python3, lib/python3.12 with tkinter and one library already installed, as the Mac build runner leaves it), a stand-in ffmpeg, a tiny kit and a
temporary git repo. No download, no network, nothing real is run. What only a Mac can show (the start file double-clicked, Gatekeeper, the real Keychain) is the build runner's job.

    py -I -B tools/check-app-bundle-mac.py <scratch base folder on D:>

  A  a good macOS build: the runtime with its own libraries, ffmpeg without .exe, no .bat anywhere, the two .command start files (LF, bash, self-check first), Mac words in
     START-HERE.txt, a manifest that says macos and unsigned, and the self-check says "as built"
  B  the zip keeps the run permission on the start files, Python and ffmpeg, and only on them
  C  it REFUSES: the word-builder switches, a runtime without the library asked for, a runtime without _tkinter, a Windows Python given as a Mac one, an ffmpeg folder with only .exe files
  D  the Windows build from the same inputs still writes .bat files and no .command (the default is unchanged)
"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_app_bundle as mab                 # noqa: E402
import mac_launcher as ml                     # noqa: E402
import verify_bundle as vb                    # noqa: E402
from check_game_night_bundle import GAME_NIGHT_ENGINE_FILES   # noqa: E402

if len(sys.argv) < 2:
    sys.exit("give a scratch base folder")
BASE = Path(sys.argv[1])
FAILS = []
# The two configure lines a real evermeet Mac ffmpeg carries (12-05): FFmpeg's own, and libvpx's (--target=), plus the version string.
FF_OWN = b"--prefix=/opt/ffmpeg --extra-version=tessus --enable-gpl --enable-libx264 --enable-version3 --disable-ffplay"
FF_INSIDE = b"\0" + FF_OWN + b"\0--prefix=/Users/Shared/ffmpeg/sw --target=x86_64-darwin13-gcc --enable-static\0" + b"\x009.1-tessus\0"


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def git(repo, *a):
    env = dict(os.environ, GIT_AUTHOR_NAME="check", GIT_AUTHOR_EMAIL="check@example.invalid", GIT_COMMITTER_NAME="check", GIT_COMMITTER_EMAIL="check@example.invalid")
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, env=env)


def fresh(name):
    p = BASE / name
    if p.exists():
        shutil.rmtree(p)
    p.mkdir(parents=True)
    return p


def world(name, tk=True, lib=True):
    root = fresh(name)
    repo = root / "app-repo"
    (repo / "tools").mkdir(parents=True)
    for t in mab.RUNTIME_TOOLS:
        (repo / "tools" / t).write_text(f"# stand-in {t}\n", encoding="utf-8")
    for d in mab.RUNTIME_PAGE_DIRS:
        (repo / "tools" / d).mkdir()
        (repo / "tools" / d / "page.html").write_text("<!-- stand-in -->\n", encoding="utf-8")
    shutil.copy2(HERE / "verify_bundle.py", repo / "tools" / "verify_bundle.py")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")
    kit = root / "kit"
    (kit / "ryagram" / "local").mkdir(parents=True)
    (kit / "ryagram" / "__init__.py").write_text("# engine\n", encoding="utf-8")
    (kit / "ryagram" / "games").mkdir()
    for g in GAME_NIGHT_ENGINE_FILES:          # n1e line (CONNECT 12-03): the builder refuses a kit that cannot run Game night
        (kit / g).write_text("# stand-in " + g + chr(10), encoding="utf-8")
    (kit / "recipes").mkdir()
    (kit / "recipes" / "sam-first.json").write_text("{}", encoding="utf-8")
    (kit / "KIT-MANIFEST.json").write_text(json.dumps({"made_by": "stand-in"}), encoding="utf-8")
    py = root / "pyhome-mac"
    std = py / "lib" / "python3.12"
    for d in ("bin", "include/python3.12", "share/man", "lib/pkgconfig", "lib/python3.12/tkinter", "lib/python3.12/lib-dynload", "lib/python3.12/test",
              "lib/python3.12/config-3.12-darwin", "lib/python3.12/site-packages"):
        (py / d).mkdir(parents=True, exist_ok=True)
    (py / "bin" / "python3").write_bytes(b"\xcf\xfa\xed\xfe stand-in Mach-O")
    (py / "lib" / "libpython3.12.dylib").write_bytes(b"dylib")
    (std / "tkinter" / "__init__.py").write_text("# tk\n", encoding="utf-8")
    if tk:
        (std / "lib-dynload" / "_tkinter.cpython-312-darwin.so").write_bytes(b"so")
    (std / "test" / "test_big.py").write_text("x" * 10, encoding="utf-8")
    (std / "config-3.12-darwin" / "libpython3.12.a").write_bytes(b"a" * 100)
    (std / "LICENSE.txt").write_text("PSF stand-in licence\n", encoding="utf-8")
    if lib:
        sp = std / "site-packages"
        (sp / "fakelib").mkdir()
        (sp / "fakelib" / "__init__.py").write_text("# fake library installed for macOS\n", encoding="utf-8")
        di = sp / "fakelib-1.0.dist-info"
        di.mkdir()
        (di / "METADATA").write_text("Metadata-Version: 2.1\nName: fakelib\nVersion: 1.0\nLicense: MIT\n", encoding="utf-8")
        (di / "RECORD").write_text("fakelib/__init__.py,,\nfakelib-1.0.dist-info/METADATA,,\n", encoding="utf-8")
    ff = root / "ffmpeg"
    ff.mkdir()
    (ff / "ffmpeg").write_bytes(os.urandom(600_000) + FF_INSIDE + os.urandom(600_000))   # what a real Mac ffmpeg keeps inside (version, configure line)
    (ff / "ffprobe").write_bytes(os.urandom(1_100_000))
    return {"root": root, "repo": repo, "kit": kit, "py": py, "ff": ff, "out": root / "out" / "bundle"}


def args(w, **over):
    d = dict(out=str(w["out"]), kit=str(w["kit"]), ffmpeg_dir=str(w["ff"]), python_home=str(w["py"]), model_dir=None, app_repo=str(w["repo"]), libraries=["fakelib"], zip=False,
             allow_any_drive=True, platform="macos")
    d.update(over)
    return type("A", (), d)


def refused(w, fragment, **over):
    try:
        mab.build(args(w, **over))
        return False, "no refusal"
    except mab.Refused as e:
        return fragment.lower() in str(e).lower(), str(e)[:300]


# ================================================================================================== A
print("A. a good macOS build")
w = world("a")
HOUSE = "D:/" + "Ryagram-" + "scratch/CONNECT/x"                     # built in pieces: no fixed scratch path in this file's code
USERDIR = "C:" + chr(92) + "Users" + chr(92) + "Ryan" + chr(92) + "Ryagram-logs" + chr(92) + "status"
(w["kit"] / "ryagram" / "geo").mkdir()
(w["kit"] / "ryagram" / "geo" / "f.json").write_text(json.dumps({"copied_from": HOUSE + "/results.json"}), encoding="utf-8")
(w["kit"] / "ryagram" / "__init__.py").write_text("# engine; notes in " + USERDIR.replace(chr(92), chr(92) * 2) + "\n", encoding="utf-8")
SRC_SHA = hashlib.sha256(b"an invented signed download").hexdigest()      # invented: stands for the gpg-checked download hash
r = mab.build(args(w, zip=True, ffmpeg_source_sha256=["ffmpeg-9.1.zip=" + SRC_SHA.upper()]))
out = w["out"]
left = [p.relative_to(out).as_posix() for p in mab.list_files(out) if p.suffix in (".py", ".json", ".md", ".txt", ".command")
        and Path(p.relative_to(out).as_posix()).parts[0] != "python" and mab.INTERNAL_PATH.search(p.read_text(encoding="utf-8", errors="replace"))]
check(not left and {"ryagram/geo/f.json", "ryagram/__init__.py"} <= set(r["internal_paths_neutralised"]),
      f"MUST-FAIL: house folder names planted in the kit are rewritten in a Mac build too (n1e rewrite; left {left}, rewrote {sorted(r['internal_paths_neutralised'])})")
notice = (out / "docs" / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
check("ffmpeg version 9.1-tessus (read from inside the program file" in notice and "GNU General Public License version 3" in notice
      and not any("ffmpeg -version could not be read" in p for p in r["notices"]["problems"]),
      "MUST-FAIL: the Mac ffmpeg this PC cannot run still gets its version and GPL v3 licence in the notice, read from inside the file (row 13)")
check("FFmpeg (ffmpeg/ffmpeg and ffmpeg/ffprobe)" in notice and "ffmpeg.exe" not in notice and "Libraries in python/lib/python3.12/site-packages" in notice
      and "Python (python/)" in notice, "MUST-FAIL: the Mac notice names the Mac folder's own paths (no .exe, no Lib" + chr(92) + "site-packages)")
nn = mab.mac_notice_names(out, out / "python" / "lib" / "python3.13" / "site-packages", out / "python" / "lib" / "python3.13" / "LICENSE.txt")
check(nn["site"] == "python/lib/python3.13/site-packages" and nn["python_licence"] == "python/lib/python3.13/LICENSE.txt",
      "MUST-FAIL: the Mac notice names the runtime's REAL folder (a python3.13 runtime is named 3.13, never a fixed 3.12; RENDERER 01:47)")
tmpf = w["root"] / "ff-probe.bin"
tmpf.write_bytes(b"x" + FF_OWN + b"\0" + FF_OWN.replace(b"tessus", b"other") + b"\0 9.1-tessus\0")
check(mab.ffmpeg_version_inside(tmpf) == "", "MUST-FAIL: two different FFmpeg configure lines in one file: nothing is guessed (the notice says it could not be read)")
tmpf.write_bytes(os.urandom(50_000))
check(mab.ffmpeg_version_inside(tmpf) == "", "MUST-FAIL: a file with no configure line gives nothing")
std = out / "python" / "lib" / "python3.12"
check((out / "python" / "bin" / "python3").is_file() and (std / "tkinter" / "__init__.py").is_file() and (std / "lib-dynload" / "_tkinter.cpython-312-darwin.so").is_file(),
      "its own macOS Python is inside, with tkinter and _tkinter")
check((std / "site-packages" / "fakelib" / "__init__.py").is_file() and (std / "site-packages" / "fakelib-1.0.dist-info" / "METADATA").is_file(),
      "the runtime's own libraries (installed for macOS on the runner) travel with it")
check(not (out / "python" / "include").exists() and not (out / "python" / "share").exists() and not (std / "test").exists() and not (std / "config-3.12-darwin").exists(),
      "headers, man pages, the test suite and the static library are left out")
check(sorted(p.name for p in (out / "ffmpeg").iterdir()) == ["ffmpeg", "ffprobe"], "ffmpeg and ffprobe, no .exe")
bats = [p for p in out.rglob("*.bat")]
check(not bats, "no .bat file anywhere in a Mac folder")
cmd = out / ml.COMMAND_NAME
fcmd = out / ml.FINDER_COMMAND
craw, fraw = cmd.read_bytes(), fcmd.read_bytes()
check(b"\r" not in craw and b"\r" not in fraw, "both start files have LF endings only (bash refuses CRLF)")
check(craw.startswith(b"#!/bin/bash\n") and fraw.startswith(b"#!/bin/bash\n"), "both start files are bash scripts")
ct, ft = craw.decode("ascii"), fraw.decode("ascii")
check(ct.index("verify_bundle.py") < ct.index("desktop_maker.py"), "the app's start file runs the self-check BEFORE the app")
check("verify_bundle.py" in ft and ft.index("verify_bundle.py") < ft.index("open_phrase_finder.py") and "desktop_maker.py" not in ft,
      "the phrase finder's start file: the same self-check, then the phrase finder, never the app")
check('RYAGRAM_LIBRARY_DIR="$HERE/work/library"' in ft and '"$@"' in ft, "the phrase finder keeps its index in work/library and passes its arguments on")
bash = shutil.which("bash")
if bash:
    for p in (cmd, fcmd):
        rc = subprocess.run([bash, "-n", str(p)], capture_output=True, text=True).returncode
        check(rc == 0, f"bash -n accepts {p.name}")
else:
    check(False, "bash -n: NOT RUN (no bash on this PC)")
st = (out / "START-HERE.txt").read_text(encoding="ascii")
check("Open Anyway" in st and "Privacy & Security" in st and "Keychain" in st and ".command" in st, "START-HERE.txt says how to open an unsigned app on a Mac")
check(".bat" not in st and "Run anyway" not in st and "Windows" not in st, "START-HERE.txt has no Windows words")
check("incoming network connections" in st, "START-HERE.txt says what the network question is and that the app works without it")
m = json.loads((out / "BUNDLE-MANIFEST.json").read_text(encoding="utf-8"))
check(m.get("platform") == "macos" and m.get("signed") is False, "the manifest says macos, unsigned")
check(set(m["ffmpeg_sha256"]) == {"ffmpeg", "ffprobe"}, "ffmpeg's hashes are recorded under the Mac names")
check(m["libraries"].get("fakelib") == "1.0", "the manifest names the runtime's libraries with their versions")
notices = (out / "docs" / "THIRD-PARTY-NOTICES.txt").read_text(encoding="utf-8")
check("fakelib" in notices and "PSF stand-in licence" in notices, "the notices list the Mac runtime's libraries and Python's licence (from lib/python3.12)")
check(vb.check(out) == [], "the self-check says the folder is as built")
sl = (out / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
nrt = sum(1 for k in m["large_files"] if k.startswith("python/"))
check(sl and sl[-1].startswith(mab.SUMS_PIN_PREFIX) and "BUNDLE-MANIFEST.json large_files" in sl[-1] and "ffmpeg/ffmpeg and ffmpeg/ffprobe" in sl[-1]
      and f"the python runtime ({nrt} files)" in sl[-1] and f"ffmpeg-9.1.zip sha256 {SRC_SHA}" in sl[-1],
      f"row 12: the Mac sums file ENDS with one line saying where the runtime ({nrt} files) and ffmpeg are pinned, and names the signed download")
check(all(len(x) > 66 and x[64:66] == "  " for x in sl[:-1]) and nrt > 0, "every other sums line is <hash>  <path>, as the self-check reads it")
check(m.get("ffmpeg_source") == {"ffmpeg-9.1.zip": SRC_SHA}, "the manifest records the signed download and its hash (lower case)")

# ================================================================================================== B
print("B. the zip keeps the run permission")
z = zipfile.ZipFile(r["zip"])
modes = {i.filename.split("/", 1)[1]: (i.external_attr >> 16) & 0o777 for i in z.infolist() if "/" in i.filename}
z.close()
for rel in (ml.COMMAND_NAME, ml.FINDER_COMMAND, "python/bin/python3", "ffmpeg/ffmpeg", "ffmpeg/ffprobe"):
    check(modes.get(rel) == 0o755, f"{rel} is executable in the zip")
check(modes.get("tools/desktop_maker.py") == 0o644 and modes.get("START-HERE.txt") == 0o644, "an ordinary file is not executable")
check(all(stat.S_ISREG(0o100000 | v) for v in modes.values()), "every entry has a mode")
import scan_built_zip as sbz                  # noqa: E402  WORKER 12-05 (CC1 02:07): the read-only scan of the BUILT zip, second line after the in-build scan
scanned = sbz.scan(r["zip"])
check(scanned["findings"] == {} and scanned["info"]["ours"] > 0,
      f"the built Mac zip scans CLEAN with tools/scan_built_zip.py (house paths planted in the kit included; findings {sorted(scanned['findings'])})")

# ================================================================================================== C
print("C. refusals")
for flag in ("forge_bat", "word_builder"):
    ok, msg = refused(world("c-" + flag), "word-builder", **{flag: True})
    check(ok, f"MUST-FAIL: --{flag.replace('_', '-')} is refused for a Mac test build ({msg[:80]})")
for n, bad in enumerate(("ffmpeg-9.1.zip", "ffmpeg-9.1.zip=" + "a" * 63, "../x.zip=" + "a" * 64)):
    ok, msg = refused(world(f"c-src{n}"), "NAME=SHA256", ffmpeg_source_sha256=[bad])
    check(ok, f"MUST-FAIL: --ffmpeg-source-sha256 {bad[:20]!r}... is refused ({msg[:70]})")
ok, msg = refused(world("c-lib", lib=False), "has no 'fakelib'")
check(ok, f"MUST-FAIL: a runtime without the library asked for ({msg[:80]})")
ok, msg = refused(world("c-tk", tk=False), "no _tkinter")
check(ok, f"MUST-FAIL: a runtime without _tkinter ({msg[:80]})")
wwin = world("c-winpy")
shutil.rmtree(wwin["py"] / "lib")
(wwin["py"] / "python.exe").write_bytes(b"MZ")
ok, msg = refused(wwin, "lib/python3.N")
check(ok, f"MUST-FAIL: a Windows Python given as the Mac one ({msg[:80]})")
wexe = world("c-exe")
for e in ("ffmpeg", "ffprobe"):
    (wexe["ff"] / e).rename(wexe["ff"] / (e + ".exe"))
ok, msg = refused(wexe, "has no ffmpeg")
check(ok, f"MUST-FAIL: an ffmpeg folder with only .exe files ({msg[:80]})")
for k in ("c-forge_bat", "c-word_builder", "c-lib", "c-tk", "c-winpy", "c-exe"):
    check(not (BASE / k / "out" / "bundle").exists() or not any((BASE / k / "out" / "bundle").iterdir()), f"{k}: nothing left behind")

# ================================================================================================== D
print("D. the Windows default is unchanged")
mab_src = (HERE / "make_app_bundle.py").read_text(encoding="ascii")
check('ap.add_argument("--platform", choices=PLATFORMS, default="windows"' in mab_src, "--platform defaults to windows")
wd = fresh("d")
mab.write_start_files(wd, has_model=False)
names = sorted(p.name for p in wd.iterdir())
check(names == ["Open Ryagram.bat", "Open phrase finder.bat", "START-HERE.txt"], f"the Windows start files are the same three ({names})")
check(b"\r\n" in (wd / "Open Ryagram.bat").read_bytes() and b"Run anyway" in (wd / "START-HERE.txt").read_bytes(), "the .bat is CRLF and START-HERE.txt keeps its Windows words")

print("N. no build paths in a shipped bundle, Mac layout (CC1 12-05 08:47)")
import check_build_paths_common as BPC      # noqa: E402
wn = world("nbp")
(wn["kit"] / "docs").mkdir(exist_ok=True)
(wn["kit"] / "docs" / "nbp.md").write_bytes(("from /Users/inventedmac/Movies and C:" + chr(92) + "Users" + chr(92) + "Inventedperson" + chr(92) + "x\n").encode())
try:
    rn = mab.build(args(wn, zip=True))
except mab.Refused as e:
    check(False, "the Mac build with ANY user folder planted in the kit succeeds (the rewrite covers it): REFUSED " + str(e)[:200])
    raise SystemExit(1)
on = wn["out"]
check("inventedmac" not in (on / "docs" / "nbp.md").read_text(encoding="utf-8"), "the Mac build rewrites a Mac-shaped user folder (/Users/<anyone>) too")
check(vb.check(on) == [], "the Mac folder still passes its own self-check")
BPC.run(mab, check, on, BASE, "Mac")
sz = sbz.scan(rn["zip"])
check(sz["findings"] == {}, f"the built Mac zip still scans clean ({sorted(sz['findings'])})")

print()
if FAILS:
    print(f"{len(FAILS)} FAILED")
    sys.exit(1)
print("all passed")
