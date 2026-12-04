"""Where the films and work files go: awkward folder names (CONNECT 11-28, RENDERER's item 1). NO SETUP IS RUN and nothing is installed: the app's folder reader is called directly (A), and the REAL start file
Open Ryagram.bat, the REAL tools and the REAL engine kit are staged in a scratch folder and started the way a person starts it (B). Windows only.

    py -3.12 -B tools/check-app-folders.py <engine kit folder (holds ryagram/ and recipes/)> <a built bundle's python folder> <a NEW scratch folder on D:> [--tools <a copy of tools/>] [--only a|b]

THE CONTRACT, per name: the app must START with exactly that folder (the films end up there, the session log is written there, no half of a line is run, nothing is made anywhere else), or it must REFUSE in one plain
sentence before anything starts. The names: "My Films & Stuff"; one with % ^ ! and single quotes, brackets, braces and more; one that LOOKS like variables (%PATH%, !TEMP!); one with accented, Japanese and emoji letters;
one with a double quote (Windows allows none: refused); a very long one; a trailing dot or space; a relative, a UNC and a drive-relative name; '..'; a folder inside the program folders; the same folder for films and work;
a damaged settings file. The same awkward names are also used for the folder the PROGRAM is installed in (the start file reads its own folder as %~dp0), and with delayed expansion forced ON (cmd /V:ON, a setting some PCs have).
NEGATIVE CONTROL (the test must be able to fail): the design the plan first had, the setup pasting the folder into the start file's line, is staged too, and the check REQUIRES it to break for "My Films & Stuff".
The Pascal in the setup (tools/make_app_installer.py) is NOT run here: it needs an install. This check mirrors its escaping rule (pascal_json) and proves the contract on the app's side.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("kit")
ap.add_argument("python_home")
ap.add_argument("base")
ap.add_argument("--tools", default=str(HERE))
ap.add_argument("--only", default="")
ARGS = ap.parse_args()
TOOLS = Path(ARGS.tools).resolve()
sys.path.insert(0, str(TOOLS))
import desktop_maker as dm            # noqa: E402
import make_app_bundle as mab         # noqa: E402
import verify_bundle as vb            # noqa: E402

KIT, PYHOME, BASE = Path(ARGS.kit).resolve(), Path(ARGS.python_home).resolve(), Path(ARGS.base).resolve()
if BASE.exists() and any(BASE.iterdir()):
    sys.exit("Give a NEW scratch folder (this check never deletes anything, so it never reuses one).")
BASE.mkdir(parents=True, exist_ok=True)
FAILS = []
N = {"ok": 0}


def check(c, what):
    print(("  ok   " if c else "  FAIL ") + what.encode("ascii", "backslashreplace").decode("ascii"), flush=True)
    if c:
        N["ok"] += 1
    else:
        FAILS.append(what)


def letters(*codes):
    return "".join(chr(c) for c in codes)


# the awkward names (built from code points, so this file is plain ASCII)
UNI = "Filme f" + letters(0xFC) + "r " + letters(0xC5) + "sa " + letters(0x65E5, 0x672C, 0x8A9E) + " " + letters(0x1F600)
NAMES_OK = [
    ("amp", "My Films & Stuff"),
    ("sym", "50% ^ ! 'it' (x) [y] {z} ;, @ $ ` = + ~ #"),
    ("var", "%PATH% !TEMP! ^& ^^"),
    ("uni", UNI),
]
INSTALL_NAMES = [
    ("plain", "Ryagram"),
    ("amp", "A & B ^ 100% !x! (y) 'q'\\Ryagram"),
    ("uni", UNI + "\\Ryagram"),
]


def pascal_json(films: str, work: str) -> str:
    """what JsonQuote in the setup's Inno script writes (a mirror of its rule, not the script itself): a backslash and a quote escaped, every UTF-16 unit outside 32..126 as \\uXXXX, ASCII only"""
    def q(s):
        b = s.encode("utf-16-le")
        out = []
        for i in range(0, len(b), 2):
            c = b[i] | (b[i + 1] << 8)
            out.append("\\\\" if c == 92 else '\\"' if c == 34 else "\\u%04x" % c if (c < 32 or c > 126) else chr(c))
        return "".join(out)
    return '{"schema":"' + dm.SETTINGS_SCHEMA + '","films":"' + q(films) + '","work":"' + q(work) + '"}\r\n'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def refuse_words(fn):
    """(None, message) when fn() stops the app with SystemExit, else (result, None)"""
    try:
        return fn(), None
    except SystemExit as e:
        return None, str(e.code if e.code is not None else "")


def plain_sentence(msg):
    return bool(msg) and msg.endswith(".") and "Traceback" not in msg and "Errno" not in msg and dm.FOLDER_FIX.strip() in msg and len(msg) < 400


# ------------------------------------------------------------------------------------------------ A. the app's reader, called directly
def part_a():
    print("A. the app's own reader (desktop_maker.chosen_folders), awkward folder names")
    root = BASE / "a"
    app_root = root / "app"
    app_root.mkdir(parents=True)
    dflt_w, dflt_o = root / "default-work", root / "default-films"
    settings = app_root / dm.SETTINGS_NAME

    def put(x, films=None, work=None):
        settings.write_bytes(pascal_json(films if films is not None else x + "\\films", work if work is not None else x + "\\work").encode("ascii"))

    for key, name in NAMES_OK:
        x = str(root / name)
        put(x)
        res, msg = refuse_words(lambda: dm.chosen_folders(settings, dflt_w, dflt_o, app_root))
        w, o = res if res else (None, None)
        ok = msg is None and str(o) == os.path.normpath(x + "\\films") and str(w) == os.path.normpath(x + "\\work") and o.is_dir() and w.is_dir()
        check(ok, f"{key}: the app uses exactly the folder named {name.encode('ascii', 'backslashreplace').decode()[:50]!r} (films and work made there; got {msg or o})")
        (o / "probe.txt").write_text("x")
        check((o / "probe.txt").is_file() and not dflt_o.exists() and not dflt_w.exists(), f"{key}: a file can be saved there, and the default folders were not touched")
        check(sorted(os.listdir(root / name)) == ["films", "work"] + (["probe.txt"] if False else []) or sorted(os.listdir(root / name)) == ["films", "work"],
              f"{key}: nothing but films and work was made inside it, and no other folder was made beside it ({sorted(p for p in os.listdir(root) if p not in ('app',))[:6]})")
    check(sorted(os.listdir(root)) == sorted(["app"] + [n for _k, n in NAMES_OK]), "no variable such as %PATH% or !TEMP! was expanded into a different folder name")
    # the boundary: the folder the person picks may be 120 letters, not 121
    for n_, ok_want in ((120, True), (121, False)):
        x = str(root / "b") + "\\" + "x" * (n_ - len(str(root / "b")) - 1)
        assert len(x) == n_
        put(x)
        res, msg = refuse_words(lambda: dm.chosen_folders(settings, dflt_w, dflt_o, app_root))
        w, o = res if res else (None, None)
        check((msg is None) == ok_want and (msg is None or "too long a name" in msg), f"a folder name of {n_} letters is {'used' if ok_want else 'refused in words'} ({(msg or 'used')[:70]})")
    # refusals: one plain sentence, and nothing made
    refusals = [
        ("a double quote in the name", {"films": str(root / 'He said "hi"') + "\\films", "work": str(root / "w1")}, "character that Windows does not allow"),
        ("a very long path (230 letters)", {"films": str(root) + "\\" + "y" * 230 + "\\films", "work": str(root / "w2")}, "too long a name"),
        ("a name ending in a dot", {"films": str(root / "dot.") + "\\films", "work": str(root / "w3")}, "end in a dot or a space"),
        ("a folder ending in a space", {"films": str(root / "space ") + "\\films", "work": str(root / "w4")}, "end in a dot or a space"),
        ("a relative name", {"films": "films", "work": "work"}, "not a full folder name on a drive"),
        ("a UNC name", {"films": "\\\\server\\share\\films", "work": "\\\\server\\share\\work"}, "not a full folder name on a drive"),
        ("a drive-relative name", {"films": "D:films", "work": "D:work"}, "not a full folder name on a drive"),
        ("a .. in the name", {"films": str(root / "q") + "\\..\\films", "work": str(root / "w5")}, "may not use .."),
        ("a folder inside the program folders (tools)", {"films": str(app_root / "tools" / "films"), "work": str(root / "w6")}, "inside one of Ryagram's own program folders"),
        ("a folder inside the program's python folder", {"films": str(root / "w7"), "work": str(app_root / "python" / "lib" / "work")}, "inside one of Ryagram's own program folders"),
        ("the same folder for films and work", {"films": str(root / "same"), "work": str(root / "same")}, "two different folders"),
        ("work inside films", {"films": str(root / "nest"), "work": str(root / "nest" / "work")}, "two different folders"),
        ("a control letter in the name", {"films": str(root / "bell") + chr(7) + "\\films", "work": str(root / "w8")}, "character that Windows does not allow"),
        ("a colon after the drive", {"films": str(root) + "\\c:o\\films", "work": str(root / "w9")}, "character that Windows does not allow"),
        ("an empty name", {"films": "", "work": str(root / "w10")}, "No folder is named"),
    ]
    for what, rec, want in refusals:
        settings.write_bytes(pascal_json(rec["films"], rec["work"]).encode("ascii"))
        before = sorted(os.listdir(root))
        _r, msg = refuse_words(lambda: dm.chosen_folders(settings, dflt_w, dflt_o, app_root))
        check(msg is not None and want in msg and plain_sentence(msg), f"MUST-FAIL: {what}: stopped in plain words ({(msg or 'NOT REFUSED')[:90]!r})")
        check(sorted(os.listdir(root)) == before, f"MUST-FAIL: {what}: nothing was made for it")
    # an unwritable place: the parent of the chosen folder is a FILE
    (root / "afile").write_text("x")
    settings.write_bytes(pascal_json(str(root / "afile" / "sub") + "\\films", str(root / "afile" / "sub") + "\\work").encode("ascii"))
    _r, msg = refuse_words(lambda: dm.chosen_folders(settings, dflt_w, dflt_o, app_root))
    check(msg is not None and "cannot save into" in msg and plain_sentence(msg), f"MUST-FAIL: a place nothing can be saved to: stopped in plain words ({(msg or 'NOT REFUSED')[:90]!r})")
    # a damaged record
    for what, raw in (("not JSON at all", b"{{{ nope"), ("an empty file", b""), ("the wrong schema", b'{"schema":"other/1","films":"D:\\\\a","work":"D:\\\\b"}'),
                      ("films missing", ('{"schema":"%s","work":"D:\\\\b"}' % dm.SETTINGS_SCHEMA).encode()), ("films not a string", ('{"schema":"%s","films":5,"work":"D:\\\\b"}' % dm.SETTINGS_SCHEMA).encode()),
                      ("a list", b"[1,2]"), ("not UTF-8", b"\xff\xfe\x00\x01")):
        settings.write_bytes(raw)
        _r, msg = refuse_words(lambda: dm.chosen_folders(settings, dflt_w, dflt_o, app_root))
        check(msg is not None and "cannot read where your films and work files should go" in msg and plain_sentence(msg), f"MUST-FAIL: a damaged settings file ({what}): stopped in plain words, no fall-back to another folder")
    # no settings file at all: a portable folder keeps working as before
    settings.unlink() if False else None
    nofile = app_root / "NO-SUCH-SETTINGS.json"
    got = dm.chosen_folders(nofile, dflt_w, dflt_o, app_root)
    check(got == (dflt_w, dflt_o) and not dflt_w.exists(), "with no settings file (a portable folder) the two folders it was given are used, unchanged")
    # the two sources of the file's name agree, and the bundle builder's start file names it
    check(dm.SETTINGS_NAME == mab.SETTINGS_NAME, "the app and the bundle builder name the settings file the same")
    bat = (root / "bat-probe")
    bat.mkdir()
    mab.write_start_files(bat, has_model=True)
    text = (bat / "Open Ryagram.bat").read_text(encoding="ascii")
    line = next(l for l in text.splitlines() if "desktop_maker.py" in l)
    check(f'--settings "%~dp0{dm.SETTINGS_NAME}"' in line and "setlocal DisableDelayedExpansion" in text.splitlines(), "the start file names only the settings file's name inside its own folder, and turns delayed expansion off")


# ------------------------------------------------------------------------------------------------ B. the real start file
def link_or_copy(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


PYCOPY = []


def pycopy():
    """the standard library and DLLs of the bundle's Python, hard-linked ONCE into the scratch folder: Python writes compiled files for its own first modules before any switch can stop it, and those must never land in the
    bundle's own folder (a built bundle stays free of .pyc). Only the bundle's site-packages is read in place, and the shim switches writing off before anything in it is imported."""
    if not PYCOPY:
        d = BASE / "pyhome"
        link_tree(PYHOME / "Lib", d / "Lib", skip={"site-packages", "test", "tests", "idlelib", "turtledemo", "lib2to3", "ensurepip"})
        link_tree(PYHOME / "DLLs", d / "DLLs")
        PYCOPY.append(d)
    return PYCOPY[0]


def link_tree(src, dst, skip=()):
    for dp, dn, fn in os.walk(src):
        dn[:] = [d for d in dn if d != "__pycache__" and not (Path(dp) == Path(src) and d in skip)]
        rel = Path(dp).relative_to(src)
        (Path(dst) / rel).mkdir(parents=True, exist_ok=True)
        for f in fn:
            if not f.endswith(".pyc"):
                link_or_copy(Path(dp) / f, Path(dst) / rel / f)


def stage(install: Path, record: str | None, old_design_films: str | None = None):
    """a small installed copy: the real tools, the real engine kit, the real start files, the shim Python (the bundle's own Python home), a manifest the start-time self-check accepts, and the settings file"""
    (install / "tools").mkdir(parents=True)
    for t in mab.RUNTIME_TOOLS:
        link_or_copy(TOOLS / t, install / "tools" / t)
    link_tree(KIT / "ryagram", install / "ryagram")
    link_tree(KIT / "recipes", install / "recipes")
    py = install / "python"
    py.mkdir()
    for f in ("python.exe", "python312.dll", "python3.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        link_or_copy(PYHOME / f, py / f)
    (py / "python._pth").write_text("\n".join([str(pycopy() / "Lib"), str(pycopy() / "DLLs"), str(PYHOME / "Lib" / "site-packages"), ".", "import site", ""]), encoding="ascii")
    (py / "sitecustomize.py").write_text("import sys\nsys.dont_write_bytecode = True\n", encoding="ascii")
    mab.write_start_files(install, has_model=True, for_setup=True, support_text="PLACEHOLDER")
    if old_design_films is not None:                                          # the plan's first design: the folder pasted into the start file's line, as a naive setup would (NEGATIVE CONTROL)
        bat = install / "Open Ryagram.bat"
        t = bat.read_text(encoding="ascii")
        bat.write_bytes(t.replace(f' --settings "%~dp0{dm.SETTINGS_NAME}"', " --out-dir " + old_design_films).encode("ascii", "replace"))
    sums = {}
    for rel in vb.app_files(install):
        sums[rel] = sha(install / rel)
    for rel in ("Open Ryagram.bat", "START-HERE.txt", mab.FINDER_BAT):
        sums[rel] = sha(install / rel)
    (install / "BUNDLE-MANIFEST.json").write_text(json.dumps({"schema": "ryagram.app-bundle/0", "large_files": {}, "downloads_made": 0}), encoding="utf-8")
    sums["BUNDLE-MANIFEST.json"] = sha(install / "BUNDLE-MANIFEST.json")
    (install / "SHA256SUMS.txt").write_text("".join(f"{h}  {rel}\n" for rel, h in sorted(sums.items())), encoding="utf-8", newline="\n")
    if record is not None:
        (install / dm.SETTINGS_NAME).write_bytes(record.encode("ascii"))
    assert vb.check(install) == [], vb.check(install)


def run_bat(install: Path, delayed=False, wait=75):
    """start Open Ryagram.bat the way Windows does (not through a shell line that we build): returns (url or None, output, exit code or None)"""
    bat = install / "Open Ryagram.bat"
    env = dict(os.environ, MAKER_EXTRA="--port 0", MAKER_NO_OPEN="1", NO_PROXY="127.0.0.1,localhost")
    for k in ("PYTHONHOME", "PYTHONPATH"):
        env.pop(k, None)
    cmd = ["cmd.exe", "/d", "/v:on", "/c", "call", str(bat)] if delayed else [str(bat)]
    p = subprocess.Popen(cmd, cwd=str(install.parent), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    lines, url, t0 = [], None, time.time()
    import threading
    got = []

    def reader():
        for raw in iter(p.stdout.readline, b""):
            got.append(raw.decode("utf-8", "replace"))

    th = threading.Thread(target=reader, daemon=True)
    th.start()
    while time.time() - t0 < wait:
        text = "".join(got)
        m = re.search(r"http://127\.0\.0\.1:\d+/\?t=\S+", text)
        if m:
            url = m.group(0)
            time.sleep(1.0)
            break
        if p.poll() is not None:
            time.sleep(0.5)
            break
        time.sleep(0.2)
    rc = p.poll()
    if rc is None:                                                            # our own process tree, by its PID (never by name)
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            pass
    th.join(5)
    return url, "".join(got), rc


BAD_OUTPUT = ("is not recognized", "cannot find", "was unexpected at", "syntax of the command is incorrect", "Traceback", "The system cannot")


def part_b():
    print("\nB. the REAL start file, REAL tools and engine kit, started from awkward folders (the app must start with the chosen folder, or refuse in words; never run half a line)")
    root = BASE / "b"
    cases = []
    for ik, iname in INSTALL_NAMES:
        cases.append((f"install={ik} films=plain", iname, "Films", False))
    for fk, fname in NAMES_OK:
        cases.append((f"install=plain films={fk}", "Ryagram", fname, False))
    cases.append(("install=amp films=amp", INSTALL_NAMES[1][1], NAMES_OK[0][1], False))
    cases.append(("install=uni films=uni", INSTALL_NAMES[2][1], NAMES_OK[3][1], False))
    cases.append(("delayed expansion ON, install with ! and %", "wow!x!y 100%z\\Ryagram", NAMES_OK[2][1], True))
    for i, (what, iname, fname, delayed) in enumerate(cases):
        case = root / f"c{i}"
        x = case / fname
        install = case / iname
        stage(install, pascal_json(str(x) + "\\films", str(x) + "\\work"))
        url, out, rc = run_bat(install, delayed)
        films, work = x / "films", x / "work"
        log = films / dm.ACTIVITY_NAME
        started = url is not None
        check(started, f"[{what}] the app STARTS (prints its address)" + ("" if started else f"; output: {out[-300:]!r}"))
        check(log.is_file() and work.is_dir(), f"[{what}] it uses the chosen folder: the session log is in films, the work folder exists")
        check(not any(b in out for b in BAD_OUTPUT), f"[{what}] no half of a line was run (no 'not recognized', 'cannot find', 'unexpected at' in what the window said)" + "".join(f" [{b!r} in {out[max(0, out.find(b) - 80):out.find(b) + 120]!r}]" for b in BAD_OUTPUT if b in out))
        want = sorted([Path(fname).parts[0]] if "\\" not in fname else [Path(fname).parts[0]])
        check(sorted(os.listdir(case)) == sorted({Path(iname).parts[0], Path(fname).parts[0]}), f"[{what}] nothing else was made beside them ({sorted(os.listdir(case))[:4]})")
        check("Your films are saved in:" in out and "Work files" in out, f"[{what}] the window says where the films and the work files are (the first-start line)")
    # refusals through the real start file: stopped in words, no address, nothing started
    bad = [
        ("a double quote", 'He said "hi"', "character that Windows does not allow"),
        ("a very long path", "y" * 220, "too long a name"),
        ("a trailing dot", "dotty.", "end in a dot or a space"),
    ]
    for i, (what, fname, want) in enumerate(bad):
        case = root / f"r{i}"
        x = str(case / fname)
        install = case / "Ryagram"
        stage(install, pascal_json(x + "\\films", x + "\\work"))
        url, out, rc = run_bat(install)
        check(url is None and want in out and rc not in (None, 0) or (url is None and want in out), f"MUST-FAIL [{what}] through the real start file: it stops, in plain words ({out.strip().splitlines()[-3:][:1]})")
        check(not any(b in out for b in BAD_OUTPUT) and not Path(x).exists() and not Path(x + "\\films").exists(), f"MUST-FAIL [{what}]: no half line, and no folder was made for it")
    # NEGATIVE CONTROL: the plan's first design (the folder pasted into the line) must BREAK for the awkward names, or this whole check could not fail
    for fk, fname in (NAMES_OK[0], NAMES_OK[2]):
        case = root / f"old-{fk}"
        x = case / fname
        install = case / "Ryagram"
        stage(install, None, old_design_films=str(x / "films"))
        url, out, rc = run_bat(install)
        used = (x / "films" / dm.ACTIVITY_NAME).is_file()
        stray = [p for p in os.listdir(case) if p not in ("Ryagram", fname)]
        check(not (url and used and not any(b in out for b in BAD_OUTPUT) and not stray), f"NEGATIVE CONTROL [{fk}]: pasting the folder into the start file's line BREAKS (started={bool(url)}, used the folder={used}, stray={stray[:2]}, "
                                                                                           f"complaint={[b for b in BAD_OUTPUT if b in out][:2]}): so these tests can fail")


def main():
    if not ARGS.only or ARGS.only == "a":
        part_a()
    if not ARGS.only or ARGS.only == "b":
        part_b()
    print(f"\n{N['ok']} checks passed")
    if FAILS:
        print("FAILED: " + "; ".join(FAILS))
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
