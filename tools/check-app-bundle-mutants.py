"""MUST-FAIL runner for the 11-28 changes to tools/make_app_bundle.py and tools/make_app_installer.py (CONNECT). It plants ONE fault at a time in a SCRATCH COPY of tools/ (the real files are never touched), runs the
matching check (check-app-bundle.py or check-app-installer.py) FROM THAT COPY, and requires it to fail. A baseline run on an unbroken copy must pass first.

    py -3.12 -B tools/check-app-bundle-mutants.py <a NEW scratch folder on D:>

Run it ALONE in this tree. Each log stays in the scratch folder. FACES 12-07: by default each copy of tools/ and each run folder is REMOVED (only folders this runner made inside the scratch folder)
right after its result is printed, because every copy is a full tools/ copy and a run once left 2.2 GB on D:; pass --keep-copies as a second argument to keep them for a look.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(sys.argv[1]).resolve()
KEEP = "--keep-copies" in sys.argv[2:]
if BASE.exists() and any(BASE.iterdir()):
    sys.exit("Give a NEW scratch folder.")
BASE.mkdir(parents=True, exist_ok=True)

B, I = "check-app-bundle.py", "check-app-installer.py"
MUTANTS = [
    ("the GPU lock tool travels with every build", B, "make_app_bundle.py", "        drop |= set(GPU_LOCK_TOOLS)", "        pass"),
    ("a build with no page switch drops the song module again", B, "make_app_bundle.py", "    drop = set()\n    # FACES 12-07: maker_song.py ALWAYS travels", '    drop = set() if (song or edit or live) else {"maker_song.py"}\n    # FACES 12-07: maker_song.py ALWAYS travels'),
    ("every page folder always travels", B, "make_app_bundle.py", 'if on)\n    return tuple(t for t in RUNTIME_TOOLS if t not in drop), pages', 'if True)\n    return tuple(t for t in RUNTIME_TOOLS if t not in drop), pages'),
    ("the live editor's modules travel without --live", B, "make_app_bundle.py", '        drop |= {"maker_live.py", "maker_live_sync.py"}', "        pass"),
    ("the rewrite of the house's folder names does nothing", B, "make_app_bundle.py", "new, n = INTERNAL_PATH.subn(INTERNAL_PLACEHOLDER, text)", "new, n = text, 0"),
    ("the leak scan no longer names the house's folders", B, "make_app_bundle.py", "patterns = SECRET_PATTERNS + ([HOUSE_PATTERN] if house else [])", "patterns = SECRET_PATTERNS"),
    ("the secret scan before the rewrite is skipped (the rewrite hides RYAN-ONLY)", B, "make_app_bundle.py", "early = leak_scan(out, house=False)", "early = []"),
    ("the rewrite makes a placeholder that breaks a python string", B, "make_app_bundle.py", 'INTERNAL_PLACEHOLDER = "(internal folder)"', 'INTERNAL_PLACEHOLDER = "(the builder\'s folder)"'),
    ("the engine manifest does not record the kit's own hashes", B, "make_app_bundle.py", 'rec["bundle_filter"] = {', 'rec["bundle_filter_unused"] = {'),
    ("python and json files are left out of the rewrite and the report", B, "make_app_bundle.py", 'FILTER_SUFFIX = {".py", ".json", ".md"', 'FILTER_SUFFIX = {".md"'),
    ("the setup wraps a bundle whose start file does not read the folder settings", I, "make_app_installer.py", "    if require_settings:\n        check_reads_settings(bundle)", "    if False:\n        check_reads_settings(bundle)"),
    ("the first start also runs in an unattended install", I, "make_app_installer.py", "Flags: postinstall nowait skipifsilent shellexec runminimized", "Flags: postinstall nowait shellexec runminimized"),
    ("the uninstaller deletes a folder without looking for the marker", I, "make_app_installer.py", "  if FileExists(AddBackslash(Base) + Name + '\\RYAGRAM-FOLDER.txt') then", "  if True then"),
    ("the films folder is not checked at the install step", I, "make_app_installer.py", "  if Result = '' then\n    Result := FilesFolderProblem(FilesDir);", "  if Result = '' then\n    Result := '';"),
    ("the folder name is written without escaping non-ASCII letters", I, "make_app_installer.py", "else if (C < 32) or (C > 126) then", "else if (C < 32) then"),
    ("the setup's longest films folder differs from the app's", I, "make_app_installer.py", "FILES_FOLDER_MAX = 120 ", "FILES_FOLDER_MAX = 130 "),
    ("the films folder survives uninstall without the never-uninstall flag", I, "make_app_installer.py", 'Name: "{code:FilesFolder}\\films"; Flags: uninsneveruninstall', 'Name: "{code:FilesFolder}\\films"'),
    ("the builder no longer refuses a kit that cannot run Game night (setup i2c, Ryan's walk 4)", B, "make_app_bundle.py", "        gone = [f for f in GAME_NIGHT_ENGINE_FILES if not (kit / f).is_file()]\n        if gone:", "        gone = [f for f in GAME_NIGHT_ENGINE_FILES if not (kit / f).is_file()]\n        if False:"),   # WORKER 12-07: re-aimed, the AMV gate added two more 'if gone:' lines
    ("the Game night engine file list forgets one_video.py", B, "check_game_night_bundle.py", 'GAME_NIGHT_ENGINE_FILES = ("ryagram/games/one_video.py", ', "GAME_NIGHT_ENGINE_FILES = ("),
    ("the Game night check on a built bundle does not look for the engine files", B, "check_game_night_bundle.py", "    if missing:", "    if False:"),
    ("the Game night check on a built bundle does not try to load the engine", B, "check_game_night_bundle.py", '    if r.returncode != 0 or "READY" not in r.stdout.split() or "NOTREADY" in r.stdout:', "    if False:"),
    ('an --amv build never runs the AMV import check (WORKER 12-07)', B, 'make_app_bundle.py', '        if "maker-amv" in pages_:\n            # WORKER 12-07: the AMV page needs', '        if False:\n            # WORKER 12-07: the AMV page needs'),
    ('an --amv build whose AMV code does not load is not refused', B, 'make_app_bundle.py', '                if why:\n                    raise Refused("The built app cannot make an AMV', '                if False:\n                    raise Refused("The built app cannot make an AMV'),
    ('a bundle Python that cannot start crashes the build instead of a sentence', B, 'make_app_bundle.py', '    except OSError as e:\n        return [f"the bundle', '    except ValueError as e:\n        return [f"the bundle'),
    ("a hung AMV import stops the build with a traceback (CC2 12-08)", B, "make_app_bundle.py", "    except subprocess.SubprocessError as e:", "    except ValueError as e:"),
    ("the AMV import check runs the build PC's Python, not the bundle's own", B, 'make_app_bundle.py', 'amv_import_problems(out, getattr(a, "amv_check_python", None))', 'amv_import_problems(out, sys.executable)'),
]


def make_copy(name):
    d = BASE / name
    d.mkdir()
    for p in list(HERE.glob("*.py")) + list(HERE.glob("*.sha256")):
        shutil.copy2(p, d / p.name)
    if (HERE / "model-licences").is_dir():
        shutil.copytree(HERE / "model-licences", d / "model-licences")
    # make_app_installer.py reads the logo and its pin from <its own folder>/../brand, i.e. BASE/brand: copy it once, else an unbroken copy fails (found by WORKER 12-06 22:15)
    if (HERE.parent / "brand").is_dir() and not (BASE / "brand").exists():
        shutil.copytree(HERE.parent / "brand", BASE / "brand")
    return d


def drop(*paths: Path) -> None:
    """Remove folders THIS runner made, only when they sit inside the scratch folder (never anything else), unless --keep-copies was given."""
    if KEEP:
        return
    for raw in paths:
        if Path(raw).is_symlink():            # tested BEFORE resolve(), which would already have followed the link
            continue
        p = Path(raw).resolve()
        if p.is_dir() and BASE in p.parents:
            shutil.rmtree(p, ignore_errors=True)


def replace_once(path: Path, old: str, new: str) -> bool:
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") // 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    if s.count(old) != 1:
        return False
    path.write_bytes((s.replace(old, new).replace("\n", "\r\n") if crlf else s.replace(old, new)).encode("utf-8"))
    return True


def run(d: Path, check: str, tag: str):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-B", str(d / check), str(BASE / f"run-{tag}")], capture_output=True, text=True, errors="replace", env=env, timeout=1200)
    (BASE / f"log-{tag}.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    fails = [l.strip() for l in r.stdout.splitlines() if l.startswith("  FAIL")]
    return r.returncode, fails, (r.stderr.strip().splitlines() or [""])[-1]


def main():
    ok = True
    for check in (B, I):
        d = make_copy("base-" + check[:-3])
        rc, fails, _e = run(d, check, "base-" + check[:-3])
        print(f"baseline {check} (unbroken copy): exit {rc}, {len(fails)} failures")
        drop(d, BASE / ("run-base-" + check[:-3]))
        ok = ok and rc == 0
    if not ok:
        print("An unbroken copy does not pass, so no mutant can be judged. Stopped.")
        return 2
    caught = 0
    for i, (what, check, fn, old, new) in enumerate(MUTANTS):
        d = make_copy(f"m{i}")
        if not replace_once(d / fn, old, new):
            print(f"  NOT PLANTED m{i}: {what} (the text to change was not found exactly once in {fn})")
            drop(d)
            continue
        rc, fails, err = run(d, check, f"m{i}")
        drop(d, BASE / f"run-m{i}")
        hit = rc != 0
        caught += hit
        print(f"  {'CAUGHT' if hit else 'MISSED'} m{i}: {what}  [{check}; exit {rc}; {len(fails)} checks failed; first: {(fails[0][:100] if fails else err[:100])}]")
    print(f"mutants caught: {caught} of {len(MUTANTS)}")
    return 0 if caught == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
