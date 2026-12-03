"""The REAL compile-install-uninstall run of the setup exe (NEXT-CONNECT 108; the films-folder tests added by CONNECT 11-28), with the real Inno Setup compiler. Needs Inno Setup 6 already installed (a Ryan-approved
download; this script downloads nothing). It builds a small fake bundle in a throwaway folder on D:, compiles it with make_app_installer.build (real ISCC.exe, real signature check), then installs and uninstalls it
SILENTLY many times in throwaway folders and checks what CC1 asked for (23:32 and 23:44): a folder that holds someone's files is refused, a kept folder is accepted only with Ryagram's marker, the uninstaller never
touches a folder without the marker, and nothing outside the install folder is left. It briefly puts a "Ryagram" shortcut in the current user's Start menu and an entry in Windows' Apps list (both are
removed by the uninstall; the script checks they are gone).

THIS SCRIPT INSTALLS (and uninstalls) ON THIS PC. It was NOT run by CONNECT's 11-28 helper (the brief forbade any install); run it on a PC where an install is allowed, ALONE, with no Ryagram already installed.

    python tools/check-app-installer-real.py <ISCC.exe> <a NEW scratch folder on D:>

THE FILMS FOLDER (RENDERER's item 1): the setup asks where the films and the work files go (/FILESDIR=<folder> answers it for an unattended install). Each awkward name below ("My Films & Stuff", one with % ^ ! and
single quotes, one that looks like variables, accented / Japanese / emoji letters) is installed through the real setup; the settings file the setup wrote is then read by the APP's own reader (desktop_maker.chosen_folders),
which must return exactly that folder; films survive an uninstall that keeps files and go, with their marker, in one that deletes. Names the setup must REFUSE (too long, not a full name, a UNC name, '..', inside the
program folder, a films folder that already holds someone's files) are refused in the plain sentence, with nothing made and nothing registered.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_app_installer as mai              # noqa: E402
import make_app_bundle as mab                 # noqa: E402
import verify_bundle as vb                    # noqa: E402
import desktop_maker as dm                    # noqa: E402

ISCC = Path(sys.argv[1])
if len(sys.argv) < 3:
    sys.exit("Give the compiler AND a NEW scratch folder of your own on D:, e.g. python tools/check-app-installer-real.py D:/Ryagram-tools/InnoSetup/ISCC.exe D:/Ryagram-scratch/<YOU>/installer-real-1")
BASE = Path(sys.argv[2])
if BASE.exists() and any(BASE.iterdir()):
    sys.exit("Give a NEW scratch folder (nothing is deleted before the run).")
FAILS = []
APPDATA = Path(os.environ["APPDATA"])
LNK = APPDATA / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Ryagram.lnk"
UNKEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{" + mai.APP_ID + "}_is1"


def check(c, what):
    print(("  ok   " if c else "  FAIL ") + what.encode("ascii", "backslashreplace").decode("ascii"), flush=True)
    if not c:
        FAILS.append(what)


def sha(p):
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def make_bundle(root):
    b = root / "bundle"
    (b / "tools").mkdir(parents=True)
    (b / "ryagram").mkdir()
    (b / "python").mkdir()
    shutil.copy2(HERE / "verify_bundle.py", b / "tools" / "verify_bundle.py")
    (b / "tools" / "desktop_maker.py").write_text("# stand-in; the real one has chosen_folders\nprint('app')\n")
    (b / "ryagram" / "engine.py").write_text("print('engine')\n")
    (b / "python" / "python.exe").write_bytes(b"MZ" + b"0" * 5000)
    mab.write_start_files(b, has_model=True, for_setup=True, support_text="PLACEHOLDER support words")      # the real start files
    (b / "films").mkdir()
    (b / "work").mkdir()
    (b / "models").mkdir()
    sums = {}
    for p in sorted(b.rglob("*")):
        rel = p.relative_to(b).as_posix()
        if p.is_file() and (rel.split("/")[0] in ("ryagram", "tools", "recipes", "docs") or rel in ("Open Ryagram.bat", "START-HERE.txt", mab.FINDER_BAT)):
            sums[rel] = sha(p)
    large = {"python/python.exe": {"bytes": 5002, "sha256": sha(b / "python" / "python.exe")}}
    (b / "BUNDLE-MANIFEST.json").write_text(json.dumps({"schema": "ryagram.app-bundle/0", "app_head": "a" * 40, "large_files": large, "downloads_made": 0}, indent=1), encoding="utf-8")
    sums["BUNDLE-MANIFEST.json"] = sha(b / "BUNDLE-MANIFEST.json")
    (b / "SHA256SUMS.txt").write_text("".join(f"{h}  {rel}\n" for rel, h in sorted(sums.items())), encoding="utf-8", newline="\n")
    assert vb.check(b) == []
    return b


def run(args, timeout=300):
    return subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL).returncode


def install(setup, folder, log, files=None, extra=()):
    a = [setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DIR={folder}", f"/LOG={log}"]
    if files is not None:
        a.append(f"/FILESDIR={files}")
    return run([*a, *extra])


def uninstall(folder, delete):
    u = Path(folder) / "unins000.exe"
    if not u.is_file():
        return None
    rc = run([u, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DELETEFILES={'yes' if delete else 'no'}"])
    for _ in range(120):                                              # the uninstaller hands over to a temporary copy and exits first
        if not u.exists():
            break
        time.sleep(1)
    time.sleep(1)
    return rc


def listing(folder):
    f = Path(folder)
    return sorted(p.relative_to(f).as_posix() for p in f.rglob("*")) if f.exists() else None


def registered():
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNKEY))
        return True
    except OSError:
        return False


def chosen(app_dir):
    """what the APP itself makes of the file the setup wrote (the real reader, not a copy of its rule)"""
    try:
        w, o = dm.chosen_folders(Path(app_dir) / dm.SETTINGS_NAME, Path(app_dir) / "w-unused", Path(app_dir) / "o-unused", Path(app_dir))
        return str(o), str(w)
    except SystemExit as e:
        return "REFUSED: " + str(e), ""


UNI = "Filme f" + chr(0xFC) + "r " + chr(0xC5) + "sa " + chr(0x65E5) + chr(0x672C) + chr(0x8A9E) + " " + chr(0x1F600)
AWKWARD = [("amp", "My Films & Stuff"), ("sym", "50% ^ ! 'it' (x) [y] {z} ;, @ $ ` = + ~ #"), ("var", "%PATH% !TEMP! ^& ^^"), ("uni", UNI)]


def main():
    if registered() or LNK.exists():                       # CC1 00:18 LOW-C: the AppId is fixed, so a real Ryagram on this account would be removed by this test's uninstalls
        sys.exit("REFUSED: Ryagram is already installed for this Windows account (an Apps-list entry or a Start-menu shortcut exists). This test would uninstall it. Nothing was changed.")
    BASE.mkdir(parents=True, exist_ok=True)
    work = BASE / "w"
    work.mkdir()
    made = []
    try:
        print("compile with the real Inno Setup compiler")
        b = make_bundle(work)
        out = work / "setup-out"
        info = mai.build(b, ISCC, out, "7", allow_any_drive=False)
        setup = out / "Ryagram-Setup-7.exe"
        check(setup.is_file() and setup.stat().st_size > 100000 and info["sha256"] == sha(setup), f"the real compiler wrote the setup exe ({setup.stat().st_size:,} bytes) and the manifest hash matches it")
        check(not registered() and not LNK.exists(), "before the first install there is no Ryagram entry in the Apps list or the Start menu")

        print("\nT1 a fresh install, films and work files in a folder of their own")
        d1 = BASE / "inst1"
        x1 = BASE / "Ryagram files"
        made.append(d1)
        rc = install(setup, d1, BASE / "t1.log", files=x1)
        check(rc == 0, f"silent install into a new folder: exit code {rc}")
        check(all((d1 / x).is_file() for x in ("Open Ryagram.bat", "START-HERE.txt", "BUNDLE-MANIFEST.json", "tools/desktop_maker.py", "unins000.exe", dm.SETTINGS_NAME, mai.POINTER_NAME)), "the program files, the settings file and the uninstall note are there")
        check(vb.check(d1) == [], "the installed folder passes the app's own start-time self-check (every file as built; the settings file is not a listed file)")
        check(all((x1 / n / "RYAGRAM-FOLDER.txt").is_file() for n in ("films", "work")) and (d1 / "models" / "RYAGRAM-FOLDER.txt").is_file(), "the marker is in films and work (where the person chose) and in models")
        check(chosen(d1) == (str(x1 / "films"), str(x1 / "work")), f"the APP's own reader returns exactly the folder the person chose ({chosen(d1)[0][:60]})")
        check(not (d1 / "films" / "RYAGRAM-FOLDER.txt").exists(), "nothing was put in the program folder's own films folder")
        check(registered() and LNK.exists(), "Windows' Apps list and the Start menu both have Ryagram now")
        lnk_ok = False
        try:
            ps = f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{LNK}'); Write-Output ($s.TargetPath + '|' + $s.WindowStyle)"
            res = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True, timeout=60).stdout.strip()
            lnk_ok = res.lower().startswith(str(d1 / "Open Ryagram.bat").lower() + "|") and res.endswith("|7")
        except (OSError, subprocess.SubprocessError):
            pass
        check(lnk_ok, "the Start menu entry runs Open Ryagram.bat of the install folder, minimized")

        print("\nT2 uninstall, KEEPING the person's files")
        (x1 / "films" / "my film.mp4").write_bytes(b"film")
        (x1 / "work" / "cache.bin").write_bytes(b"cache")
        (d1 / "tools" / "__pycache__").mkdir()
        (d1 / "tools" / "__pycache__" / "x.pyc").write_bytes(b"pyc")                  # what running the app leaves behind
        rc = uninstall(d1, delete=False)
        left = listing(d1)
        check(left is not None and (x1 / "films" / "my film.mp4").is_file() and (x1 / "work" / "cache.bin").is_file(), f"No: the film and the work file are still there ({left})")
        check(not any(x.startswith(("python", "tools", "ryagram", "ffmpeg", "recipes", "docs")) for x in left) and "Open Ryagram.bat" not in left and "unins000.exe" not in left and dm.SETTINGS_NAME not in left and mai.POINTER_NAME not in left,
              "and every program file and folder of Ryagram is gone, including the runtime leftovers and both small files the setup wrote")
        check({"films/RYAGRAM-FOLDER.txt", "work/RYAGRAM-FOLDER.txt"} <= set(listing(x1)) and "models/RYAGRAM-FOLDER.txt" in left, "and the markers survived the uninstall")
        check(not registered() and not LNK.exists(), "the Apps list entry and the Start menu shortcut are gone")

        print("\nT3 a reinstall into that kept folder is accepted (it carries the markers), and the earlier choice is the default")
        rc = install(setup, d1, BASE / "t3.log", files=x1)
        check(rc == 0 and (d1 / "Open Ryagram.bat").is_file() and (x1 / "films" / "my film.mp4").is_file(), f"accepted, program back, the film untouched (exit {rc})")
        uninstall(d1, delete=True)

        print("\nT4 uninstall, DELETING the person's files")
        rc = install(setup, d1, BASE / "t4.log", files=x1)
        rc = uninstall(d1, delete=True)
        check(listing(d1) in (None, []) or not d1.exists(), f"Yes: the whole program folder is gone ({listing(d1)})")
        check(not (x1 / "films").exists() and not (x1 / "work").exists() and not x1.exists(), f"Yes: the marked films and work folders went, and so did 'Ryagram files' (it was empty and carries our name) ({listing(x1)})")
        check(not registered() and not LNK.exists(), "and nothing is left in the Apps list or the Start menu")

        print("\nT5 MUST-FAIL: a folder that holds someone's own files is refused and untouched")
        d2 = BASE / "inst2"
        (d2 / "docs").mkdir(parents=True)
        (d2 / "docs" / "keep.txt").write_text("mine")
        made.append(d2)
        before = listing(d2)
        rc = install(setup, d2, BASE / "t5.log", files=BASE / "f5")
        check(rc != 0, f"the install is refused (exit code {rc})")
        check("already has files in it and is not a Ryagram folder" in (BASE / "t5.log").read_text(errors="replace"), "and the log says why, in the plain sentence")
        check(listing(d2) == before and (d2 / "docs" / "keep.txt").read_text() == "mine" and not (BASE / "f5").exists(), f"and docs\\keep.txt and the folder are exactly as they were, and no films folder was made ({listing(d2)})")
        check(not registered() and not LNK.exists(), "and nothing was registered")

        print("\nT6 MUST-FAIL: a plain folder called work (no marker) does not make a folder Ryagram's")
        d3 = BASE / "inst3"
        (d3 / "work").mkdir(parents=True)
        (d3 / "work" / "sam.txt").write_text("sam")
        made.append(d3)
        before = listing(d3)
        rc = install(setup, d3, BASE / "t6.log", files=BASE / "f6")
        check(rc != 0 and listing(d3) == before, f"refused (exit {rc}) and untouched ({listing(d3)})")

        print("\nT7 control: the same folder WITH the marker inside work is accepted")
        (d3 / "work" / "RYAGRAM-FOLDER.txt").write_text("marker")
        rc = install(setup, d3, BASE / "t7.log", files=BASE / "f7")
        check(rc == 0 and (d3 / "Open Ryagram.bat").is_file() and (d3 / "work" / "sam.txt").read_text() == "sam", f"accepted (exit {rc}) and sam.txt is untouched")
        uninstall(d3, delete=True)

        print("\nT8 MUST-FAIL: Yes at uninstall deletes only folders that carry the marker (where the person chose)")
        d5 = BASE / "inst5"
        x5 = BASE / "f8" / "Ryagram files"
        made.append(d5)
        install(setup, d5, BASE / "t8.log", files=x5)
        (x5 / "films" / "f.mp4").write_bytes(b"f")
        (x5 / "work" / "sam.txt").write_text("sam")
        (x5 / "work" / "RYAGRAM-FOLDER.txt").unlink()                             # work no longer carries the marker (someone else's folder now)
        uninstall(d5, delete=True)
        check((x5 / "work" / "sam.txt").is_file() and not (x5 / "films").exists() and x5.exists(), f"Yes: films (marked) went, work (no marker) was left alone, and the folder with a stranger's file in it stayed ({listing(x5)})")

        print("\nT9 an upgrade over an earlier Ryagram folder (it holds BUNDLE-MANIFEST.json) is accepted, and keeps the films")
        d4 = BASE / "inst4"
        x4 = BASE / "f9" / "Ryagram files"
        made.append(d4)
        r1 = install(setup, d4, BASE / "t9a.log", files=x4)
        (x4 / "films" / "keep.mp4").write_bytes(b"k")
        r2 = install(setup, d4, BASE / "t9b.log")                                  # no /FILESDIR=: the earlier choice is the starting point
        check(r1 == 0 and r2 == 0 and vb.check(d4) == [], f"installing twice into the same folder works and the folder still passes its self-check (exits {r1}, {r2})")
        check(chosen(d4)[0] == str(x4 / "films") and (x4 / "films" / "keep.mp4").is_file(), f"the upgrade kept the earlier films folder and its film ({chosen(d4)[0][:70]})")
        uninstall(d4, delete=True)
        check(not registered() and not LNK.exists(), "clean again")

        print("\nT10 the awkward names, through the REAL setup (RENDERER item 1): the app's own reader must return exactly the folder; films survive Keep and go with Yes")
        for i, (key, name) in enumerate(AWKWARD):
            x = BASE / "t10" / name / "Ryagram files"
            dd = BASE / "t10-inst" / name / "Ryagram"
            made.append(dd)
            rc = install(setup, dd, BASE / f"t10-{i}.log", files=x)
            check(rc == 0, f"[{key}] the setup accepts this name (exit {rc})")
            got = chosen(dd)
            check(got == (str(x / "films"), str(x / "work")), f"[{key}] the app reads back exactly the folder chosen ({got[0][-40:]!r})")
            (x / "films" / "a film.mp4").write_bytes(b"f")
            uninstall(dd, delete=False)
            check((x / "films" / "a film.mp4").is_file() and not registered(), f"[{key}] Keep: the film stays")
            install(setup, dd, BASE / f"t10b-{i}.log", files=x)
            uninstall(dd, delete=True)
            check(not (x / "films").exists() and not (x / "work").exists() and not registered(), f"[{key}] Yes: the marked folders go")

        print("\nT11 MUST-FAIL: names the setup must refuse, in plain words, with nothing made and nothing registered")
        refusals = [
            ("a very long name", BASE / "t11" / ("y" * 130), "That folder name is too long"),
            ("a relative name", "films", "Choose a folder on a drive inside this computer"),
            ("a UNC name", "\\\\server\\share\\films", "Choose a folder on a drive inside this computer"),
            ("a name with ..", str(BASE / "t11" / "a") + "\\..\\b", "A folder name cannot use .. in it"),
            ("a drive-relative name", "D:films", "Choose a folder on a drive inside this computer"),
        ]
        for what, folder, words in refusals:
            dd = BASE / "t11-inst" / (what.replace(" ", "-")) / "Ryagram"
            made.append(dd)
            rc = install(setup, dd, BASE / f"t11-{what.replace(' ', '-')}.log", files=folder)
            log = (BASE / f"t11-{what.replace(' ', '-')}.log").read_text(errors="replace")
            check(rc != 0 and words in log and not dd.exists() and not registered() and not LNK.exists(), f"MUST-FAIL: {what}: refused (exit {rc}), the sentence is in the log, nothing made, nothing registered")
        own = BASE / "t11-own" / "Ryagram files"
        (own / "films").mkdir(parents=True)
        (own / "films" / "sam.mp4").write_bytes(b"s")
        dd = BASE / "t11-inst" / "own" / "Ryagram"
        made.append(dd)
        rc = install(setup, dd, BASE / "t11-own.log", files=own)
        check(rc != 0 and "already has files in it that are not Ryagram" in (BASE / "t11-own.log").read_text(errors="replace") and (own / "films" / "sam.mp4").is_file() and not dd.exists(),
              f"MUST-FAIL: a films folder that already holds someone's own files is refused, and the file is untouched (exit {rc})")
        dd = BASE / "t11-inst" / "inside" / "Ryagram"
        made.append(dd)
        rc = install(setup, dd, BASE / "t11-inside.log", files=dd / "tools" / "films")
        check(rc != 0 and "not inside the Ryagram program folder" in (BASE / "t11-inside.log").read_text(errors="replace") and not dd.exists(), f"MUST-FAIL: a films folder inside the program folder is refused (exit {rc})")
        long_inst = BASE / "t11-inst" / ("z" * 150) / "Ryagram"
        rc = install(setup, long_inst, BASE / "t11-longapp.log", files=BASE / "t11-ok")
        check(rc != 0 and "too long for the Ryagram program" in (BASE / "t11-longapp.log").read_text(errors="replace") and not long_inst.exists(), f"MUST-FAIL: a program folder whose name would push a file past Windows' limit is refused (exit {rc})")
        made.append(long_inst)

        print("\nT12 MUST-FAIL (WORKER C1, Ryan's walk 11-29): a folder that holds someone's own files AND a copy of BUNDLE-MANIFEST.json is NOT an earlier Ryagram folder: the setup refuses it, touches nothing, and an uninstall of another install never reaches it")
        foreign = BASE / "t12" / "Ryagram"                                          # the shape of the real fault: a library file and a leftover manifest from an old portable bundle
        foreign.mkdir(parents=True)
        (foreign / "BUNDLE-MANIFEST.json").write_text(json.dumps({"schema": "ryagram.app-bundle/0"}), encoding="utf-8")
        (foreign / "library.db").write_bytes(b"library" * 1000)
        (foreign / "templates").mkdir()
        (foreign / "templates" / "t.txt").write_text("template")
        before = {p.relative_to(foreign).as_posix(): p.read_bytes() for p in foreign.rglob("*") if p.is_file()}
        made.append(foreign)
        rc = install(setup, foreign, BASE / "t12.log", files=BASE / "f12")
        log12 = (BASE / "t12.log").read_text(errors="replace")
        check(rc != 0 and "was not made by an earlier Ryagram setup" in log12 and not registered() and not LNK.exists()
              and before == {p.relative_to(foreign).as_posix(): p.read_bytes() for p in foreign.rglob("*") if p.is_file()} and not (foreign / "Open Ryagram.bat").exists(),
              f"MUST-FAIL: a folder with a library file and a leftover BUNDLE-MANIFEST.json is refused (exit {rc}), the sentence is in the log, nothing was written into it, nothing is registered")
        other = BASE / "t12-other" / "Ryagram"
        made.append(other)
        install(setup, other, BASE / "t12b.log", files=BASE / "f12b")
        uninstall(other, delete=True)
        check(before == {p.relative_to(foreign).as_posix(): p.read_bytes() for p in foreign.rglob("*") if p.is_file()}, "MUST-FAIL: a Yes at the uninstall of another install never touches that folder")
        print("\nT14 MUST-FAIL (RENDERER 23:0x): a films folder that someone else already uses is never taken over: a Ryagram files folder holding a stranger's file keeps it byte for byte, the setup only adds its own films and work inside, an uninstall that says Yes leaves the stranger's file and the folder; and a stranger's file INSIDE films is refused (T11)")
        shared = BASE / "t14" / "Ryagram files"
        shared.mkdir(parents=True)
        (shared / "someone-elses-notes.txt").write_text("not ryagram", encoding="utf-8")
        (shared / "holiday.mp4").write_bytes(b"holiday" * 100)
        before14 = {p.name: p.read_bytes() for p in shared.iterdir() if p.is_file()}
        dd14 = BASE / "t14-inst" / "Ryagram"
        made.append(dd14)
        rc = install(setup, dd14, BASE / "t14.log", files=shared)
        check(rc == 0 and (shared / "films").is_dir() and (shared / "work").is_dir() and before14 == {p.name: p.read_bytes() for p in shared.iterdir() if p.is_file()},
              f"the setup used the folder (exit {rc}) and only ADDED films and work inside it; the stranger's two files are untouched")
        uninstall(dd14, delete=True)
        check(before14 == {p.name: p.read_bytes() for p in shared.iterdir() if p.is_file()} and shared.is_dir() and not (shared / "films").exists(),
              "a Yes at the uninstall removed only Ryagram's own films and work: the stranger's files and the folder are still there")
        print("\n(the default program folder is not tested here: a silent install with no /DIR= would use the real default on this account; the script text is checked by check-app-installer.py, and the page is for the walk)")
        print("\nT13 MUST-FAIL (WORKER 18:44 point 5): when the DEFAULT program folder already exists with someone's files in it (no manifest), a silent install with no /DIR= never uses it: it goes to the next free name and the first folder is left byte for byte alone")
        default_dir = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ryagram"
        second_dir = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Ryagram 2"
        if default_dir.exists() or second_dir.exists():
            print("  skipped: " + str(default_dir) + " or " + str(second_dir) + " already exists on this account; the test only runs where it can make them itself")
        else:
            default_dir.mkdir(parents=True)
            (default_dir / "library.db").write_bytes(b"library" * 1000)
            (default_dir / "notes.txt").write_text("someone's own file", encoding="utf-8")
            before13 = {p.relative_to(default_dir).as_posix(): p.read_bytes() for p in default_dir.rglob("*") if p.is_file()}
            made.append(second_dir)
            rc = run([setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/LOG={BASE / 't13.log'}", f"/FILESDIR={BASE / 'f13'}"])
            check(rc == 0 and (second_dir / "Open Ryagram.bat").is_file() and not (default_dir / "Open Ryagram.bat").exists()
                  and before13 == {p.relative_to(default_dir).as_posix(): p.read_bytes() for p in default_dir.rglob("*") if p.is_file()},
                  f"the install went to Ryagram 2 (exit {rc}), and the folder that already held files was never offered, written to or registered")
            uninstall(second_dir, delete=True)
            shutil.rmtree(default_dir, ignore_errors=True)                                  # the test made it, the test removes it (it holds only the two files above)

        print("\nT15 MUST-FAIL (WORKER walk 3, Ryan 12-02): while Ryagram's own python.exe is RUNNING from the program folder, an uninstall and a re-install each stop with NOTHING removed or changed (the unattended answer; the person is asked to close it in the window); after it is closed both work")
        app15 = BASE / "app15"
        made.append(app15)
        rc = install(setup, app15, BASE / "t15.log", files=BASE / "f15")
        check(rc == 0 and (app15 / "python" / "python.exe").is_file() and (app15 / "unins000.exe").is_file(), f"T15 set-up: installed ({rc})")
        before15 = {p.relative_to(app15).as_posix(): sha(p) for p in app15.rglob("*") if p.is_file()}
        proc15 = subprocess.Popen([str(app15 / "python" / "python.exe"), "-I", "-c", "import time; time.sleep(300)"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        try:
            time.sleep(2)
            rc_u = run([app15 / "unins000.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DELETEFILES=yes"])
            time.sleep(3)
            after_u = {p.relative_to(app15).as_posix(): sha(p) for p in app15.rglob("*") if p.is_file()}
            check(after_u == before15 and registered(), f"an unattended uninstall with Ryagram running stopped (exit {rc_u}) and removed nothing: every file is byte for byte as it was, and the Apps-list entry is still there")
            rc_i = install(setup, app15, BASE / "t15b.log", files=BASE / "f15")
            after_i = {p.relative_to(app15).as_posix(): sha(p) for p in app15.rglob("*") if p.is_file()}
            check(rc_i != 0 and after_i == before15, f"an unattended re-install over a running Ryagram stopped (exit {rc_i}) and changed nothing")
        finally:
            proc15.kill()
            proc15.wait()
        time.sleep(1)
        uninstall(app15, delete=True)
        check(not (app15 / "python").exists() and not registered(), "after Ryagram is closed the same uninstall works: the program folder's python is gone and the Apps-list entry is gone")

    finally:
        for d in made:
            if (d / "unins000.exe").is_file():
                uninstall(d, delete=True)
        check(not registered() and not LNK.exists(), "FINAL: nothing of the test is left in Windows' Apps list or the Start menu")
    print()
    if FAILS:
        print("FAILED: " + "; ".join(FAILS))
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
