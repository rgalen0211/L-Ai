"""Builds the r9 portable app folder (install option A, NEXT-CONNECT 105): one folder with its own Python (tkinter included), the libraries, ffmpeg, the engine, the app, a start file, a
manifest and a start-time self-check. Standard library only. NOTHING IS DOWNLOADED: every input is a folder that already exists on this PC. If one is missing, the script says which and what it
would need, and stops (that is a Ryan row, not something this script fetches). It ships nothing: --zip only writes a zip next to the folder, and Ryan decides who gets it.

    python tools/make_app_bundle.py --out D:/Ryagram-bundles/app-N --kit <a built kit folder: ryagram/ recipes/ docs/ KIT-MANIFEST.json> --ffmpeg-dir <folder with ffmpeg.exe and ffprobe.exe>
                                    [--python-home <a normal Python 3.12 install; default: the python running this script>] [--model-dir <a folder holding the listening model>] [--zip]

It REFUSES to run when: the app repo is not a clean git checkout (so a bundle names an exact head); --out is not on D: (the storage rule; --allow-any-drive overrides in tests only) or already has files;
there is not enough free space; any input is missing; or the leak scan finds a token, a key, a personal address, Ryan's private folder name or a file that must never travel (an account cache, an
activity log, a switch file, a database dump, a .git folder).
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import importlib.metadata as md
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from verify_bundle import sha256_file, APP_DIRS, SKIP_NAMES, SKIP_SUFFIX           # noqa: E402
from check_game_night_bundle import GAME_NIGHT_ENGINE_FILES                       # noqa: E402  CONNECT 12-03: the engine files the Game night card needs
import mac_launcher                                                                  # noqa: E402  WORKER mac-build-1204: the macOS start files and the zip that keeps them startable

PLATFORMS = ("windows", "macos")         # WORKER mac-build-1204: the folder a build is FOR. windows is the default and its path is the one that was here before.
FFMPEG_EXES = {"windows": ("ffmpeg.exe", "ffprobe.exe"), "macos": ("ffmpeg", "ffprobe")}

LARGE_BYTES = 1_000_000
# THE FACE FINDER (Ryan 2026-10-28 08:55, relayed by CC1): ONLY the YuNet detection model ships, pinned by its SHA-256 here, in the self-check (verify_bundle.py) and in the maker. A different file, or any of
# the recognition / landmark models that sit beside it in FACES' folder, is refused by name and by hash: nothing about WHO a face is ever ships.
YUNET_FILE, YUNET_BYTES = "models/yunet.onnx", 232_589
YUNET_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
FORBIDDEN_MODEL_WORDS = ("sface", "blaze", "landmark", "arcface", "facenet", "recogni")
RUNTIME_TOOLS = ("desktop_maker.py", "maker_edit.py", "maker_live.py", "maker_live_sync.py", "maker_song.py", "ryagram_signin.py", "ryagram_node.py", "ryagram_links.py", "ryagram_requests.py", "maker_fetch.py", "verify_bundle.py", "model_download.py")
RUNTIME_TOOLS = RUNTIME_TOOLS + ("maker_checklist.py",)                    # NEXT-CONNECT 171: desktop_maker and ryagram_requests import it (Q331); without it the packaged app stops at start
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_platform.py",)                   # NEXT-CONNECT 166: the few Windows / macOS / Linux differences; desktop_maker and the site-film renderer import it
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_node_render.py", "ryagram_node_job.py", "gpu_lock.py")      # NEXT-RENDERER 44: the site-film renderer, its child step and the GPU lock tool a tester PC needs
RUNTIME_TOOLS = RUNTIME_TOOLS + ("gpu_room.py",)                            # NEXT-WORKER 76: the renderer and the maker import it (room on the graphics card for both films)
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_calibrate.py", "ryagram_feedback.py")   # CONNECT 11-29: desktop_maker imports both INSIDE functions (calibrate answers, the Beta report), so a start-time check never sees them; without them those two buttons die with No module named
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_icon.py",)          # CONNECT 12-03 (walk 5 A1): the page serves the Ryagram mark from it
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_local_requests.py",)       # CONNECT 12-03 (walk 5 A6): ryagram_requests, ryagram_calibrate and desktop_maker import it (the New compilation box); without it the packaged app stops at start
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_padding.py",)       # CONNECT 12-03: ryagram_calibrate and ryagram_requests import it (the clip padding sliders); without it the Check-each-match card and Build stop
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_gamenight.py",)   # GAMES 11-29 (GEO 16:34): desktop_maker imports it INSIDE a function (the Game night card), so it must travel
RUNTIME_TOOLS = RUNTIME_TOOLS + ("open_phrase_finder.py",)                    # BUILDER 11-22: Open phrase finder.bat runs it (FACES' first-run page)
RUNTIME_TOOLS = RUNTIME_TOOLS + ("node_settings.py",)                         # NEXT-CONNECT 171: the app writes its own site-film settings at first start
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_held.py",)          # WORKER 12-06: maker_song, maker_edit, maker_live and ryagram_requests import it (saved files wait while Windows holds them)
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_folder_pick.py",)          # FACES 12-07: desktop_maker, maker_song and maker_edit import it (the one folder dialog; with the Folder box empty it takes the open folder)
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_words_cache.py",)          # FACES 12-07: every engine spawn imports it (the one saved-words folder; the already-heard note)
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_own_transcript.py",)       # BUILDER 12-18: desktop_maker imports it (the 'A transcript you already have' card); CC1 1217 found it missing
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_batch.py",)                # BUILDER 12-18: desktop_maker imports it (the Auto-build card)
RUNTIME_TOOLS = RUNTIME_TOOLS + ("ryagram_song_requests.py",)          # FACES 12-06: the song request card; desktop_maker imports it INSIDE functions, so without it the packaged app fails on a saved song request
RUNTIME_TOOLS = RUNTIME_TOOLS + ("maker_app_shell.py",)          # the app's top bar, Home tiles and shell stylesheet; desktop_maker imports it INSIDE a function, so without it the packaged app shows no page
RUNTIME_PAGE_DIRS = ("maker-edit", "maker-live", "maker-song")          # the edit and song pages (html, js, css); a test fixture beside them is left out
KARAOKE_TOOLS = ("maker_karaoke.py", "karaoke_core.py", "karaoke_coach.py", "karaoke_phone.py", "karaoke_tls.py",
                 "maker_karaoke_voicefx.py", "karaoke_sing_fx.py", "karaoke_line.py", "karaoke_sing.py", "karaoke_tone.py")   # karaoke_line: the Voice Match game (GAMES 12-15, off unless --karaoke-line); voice effects (FACES 12-09, GAMES 12-15; off unless --karaoke-voicefx, imported inside a function); karaoke_tls: the HTTPS room; karaoke_tone: Kind / Roast and hype (WORKER 12-06)
RUNTIME_TOOLS = RUNTIME_TOOLS + KARAOKE_TOOLS   # WORKER 12-04: Karaoke (Beta, off unless --karaoke); desktop_maker imports it INSIDE a function, so a start-time check never sees it
VOICEMATCH_TOOLS = ("maker_voicematch.py",)
RUNTIME_TOOLS = RUNTIME_TOOLS + VOICEMATCH_TOOLS   # CONNECT 12-04: Voice Match (Beta, off unless --voice-match); desktop_maker imports it INSIDE a function, so a start-time check never sees it
RUNTIME_PAGE_DIRS = RUNTIME_PAGE_DIRS + ("maker-voicematch",)           # CONNECT 12-04: the Voice Match page (html, js, css only)
RUNTIME_PAGE_DIRS = RUNTIME_PAGE_DIRS + ("maker-karaoke",)              # WORKER 12-04: the Karaoke, Sing and phone pages (html, js, css only; no song, lyric or melody)
AMV_TOOLS = ("maker_amv.py",)
RUNTIME_TOOLS = RUNTIME_TOOLS + AMV_TOOLS       # WORKER 12-06 (Ryan 20:13, ENGINE 20:23): Make an AMV (Beta), off unless --amv; desktop_maker imports it only when the switch is on
RUNTIME_PAGE_DIRS = RUNTIME_PAGE_DIRS + ("maker-amv",)                  # WORKER 12-06: the AMV page (html, js, css only)
SHARE_FILES = ("share-model.js", "share.js", "share.css")                # FACES 12-09: what a build whose app serves the Share box must carry (the app answers 404 for a missing one and the button does nothing)
ALWAYS_PAGE_DIRS = ("maker-share",)                                      # FACES 12-09: the Share box (js, css) on every finished film: no switch, so it travels in every build whose app has it (an older app has no such folder and needs none)
AMV_ENGINE_FILES = ("ryagram/amv/song.py", "ryagram/amv/cutter.py", "ryagram/local/amv_build.py")   # WORKER 12-06: a kit without these cannot make an AMV (the lean kit of n1g2 had none of them)
AMV_ENTRY = "ryagram/local/amv_build.py"


def amv_import_problems(out: Path, python=None) -> list:
    """WORKER 12-07: the built folder's own Python imports the AMV entries (tools/check_amv_bundle.py, CC2 GREEN 3b5ee7b3); [] when it can make an AMV,
    else plain sentences. kit_import_gaps reads Ryagram's own imports only; this also sees numpy, scipy and any other library the bundle does not ship."""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("check_amv_bundle", Path(__file__).resolve().parent / "check_amv_bundle.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        return mod.problems(out, python)
    except OSError as e:
        return [f"the bundle's own Python did not start ({type(e).__name__}), so the AMV code could not be tried."]
    except subprocess.SubprocessError as e:          # CC2 12-08: a hung import ends at the checker's time limit
        return [f"the bundle's own Python did not finish loading the AMV code in time ({type(e).__name__}), so it could not be tried."]


def kit_import_gaps(kit: Path, entry: str) -> list:
    """WORKER 12-06: every Ryagram module reached from `entry` by its imports (at the top or inside a function) that the kit does not hold, as
    kit paths, sorted. An import inside a try that catches ImportError is optional and not followed. A missing entry is itself the gap. The
    files are only read and parsed, never run."""
    import ast  # noqa: PLC0415

    def is_file(rel):
        return (kit / rel).is_file()

    def guarded(tree):
        out = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Try) and any(h.type is not None and any(isinstance(x, ast.Name) and x.id in ("ImportError", "ModuleNotFoundError")
                                                                       for x in ([h.type] + list(getattr(h.type, "elts", []))))
                                              for h in n.handlers):
                for b in n.body:
                    out.update(id(x) for x in ast.walk(b))
        return out

    gaps, seen, todo = set(), set(), [entry]
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        seen.add(rel)
        if not is_file(rel):
            gaps.add(rel)
            continue
        try:
            tree = ast.parse((kit / rel).read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        skip = guarded(tree)
        here = rel.split("/")[:-1]
        for n in ast.walk(tree):
            if id(n) in skip:
                continue
            pairs = []
            if isinstance(n, ast.ImportFrom):
                mod = n.module or ""
                if n.level:
                    base = here[: len(here) - (n.level - 1)] if n.level > 1 else list(here)
                elif mod == "ryagram" or mod.startswith("ryagram."):
                    base = []
                else:
                    continue
                parts = base + [m for m in mod.split(".") if m]
                pairs = [(parts, a.name) for a in n.names]
            elif isinstance(n, ast.Import):
                pairs = [(a.name.split("."), None) for a in n.names if a.name.startswith("ryagram.")]
            for parts, name in pairs:
                pkg, mod_file = "/".join(parts) + "/__init__.py", "/".join(parts) + ".py"
                if name and name != "*" and is_file("/".join(parts + [name]) + ".py"):
                    todo.append("/".join(parts + [name]) + ".py")
                    if is_file(pkg):
                        todo.append(pkg)
                    continue
                if name and name != "*" and is_file("/".join(parts + [name]) + "/__init__.py"):
                    todo.append("/".join(parts + [name]) + "/__init__.py")
                    continue
                if is_file(mod_file):
                    todo.append(mod_file)
                elif is_file(pkg):
                    todo.append(pkg)
                    if name and name != "*" and name not in (kit / pkg).read_text(encoding="utf-8", errors="replace"):
                        gaps.add("/".join(parts + [name]) + ".py")     # a submodule the package neither holds nor names
                else:
                    gaps.add(mod_file if isinstance(n, ast.Import) or n.module or not name or name == "*" else "/".join(parts + [name]) + ".py")
    return sorted(gaps)


GPU_LOCK_TOOLS = ("gpu_lock.py",)           # CONNECT 11-28: only a build that makes site films (--node-auto / --node-job-kit) carries the GPU lock tool; the compilations app never calls it (nothing imports it) and its file names the house's folders


def shipped(maker_extra: str, node: bool) -> tuple:
    """(tools, page folders) a build carries. RUNTIME_TOOLS and RUNTIME_PAGE_DIRS are the most it can ever hold (what every tester build carried). CONNECT 11-28 (RENDERER 13:2x, CC1 13:08): a build whose start file
    does not switch a page on does not carry that page's folder or its modules (the app imports them only when their switch is on): song = the maker-song page folder (the module maker_song.py always travels, see below); edit = maker_edit (which imports maker_song); live = maker_live and
    maker_live_sync (which import the editor). The GPU lock tool travels only with a site-film node."""
    sw = set((maker_extra or "").split())
    song, edit, live = bool(sw & {"--song", "--song-forge"}), "--edit" in sw, "--live" in sw
    drop = set()
    # FACES 12-07: maker_song.py ALWAYS travels: ryagram_song_requests (the song request card on the compilation page, always shipped) imports it at its top, so a build with no page switch would fail on a saved song request without it.
    # Only the song PAGE folder (maker-song: the board's script and style) still waits for the switch.
    if not (edit or live):
        drop |= {"maker_edit.py"}
    if not live:
        drop |= {"maker_live.py", "maker_live_sync.py"}
    if not node:
        drop |= set(GPU_LOCK_TOOLS)
    kar = "--karaoke" in sw                                           # WORKER 12-04: Karaoke travels only in a build whose start file switches it on
    if not kar:
        drop |= set(KARAOKE_TOOLS)
    vm = "--voice-match" in sw                                        # CONNECT 12-04: Voice Match travels only in a build whose start file switches it on
    if not (vm or kar):                                               # GAMES 12-15: the Voice Match game (inside Karaoke) scores with maker_voicematch, so it travels with Karaoke too
        drop |= set(VOICEMATCH_TOOLS)
    amv = "--amv" in sw                                               # WORKER 12-06: Make an AMV travels only in a build whose start file switches it on
    if not amv:
        drop |= set(AMV_TOOLS)
    pages = tuple(d for d, on in (("maker-edit", edit or live), ("maker-live", live), ("maker-song", song), ("maker-karaoke", kar), ("maker-voicematch", vm), ("maker-amv", amv)) if on)
    return tuple(t for t in RUNTIME_TOOLS if t not in drop), pages


# CONNECT 11-28: what a stranger's copy must not carry from the house. Folder names of this PC's own work areas are neutralised in the copied text files (python, json, markdown, text) of the app, the engine and the engine's
# manifest; the files themselves are the branches' and are never edited. Anything of the kind left after that stops the build.
# WORKER 12-05 (CC1 08:47): ANY user folder, not only Ryan's; invented example names (C:/Users/someone/clip.mp4 in a docstring) stay
EXAMPLE_USERS = ("someone", "you", "yourname", "username", "user", "name", "example", "public", "default", "me")
SESSION_FOLDERS = ("CC1", "CC2", "WORKER", "CONNECT", "ENGINE", "RENDERER", "GAMES", "FACES", "BUILDER", "GEO", "WEB", "CODEX")
_PATH_START = r"[\s\"'(=,;\[<>`]"      # what may stand right before a path that starts with no drive
_USER = (r"(?:(?:(?<=[A-Za-z]:[\\/])|(?<=[A-Za-z]:[\\/]{2}))(?i:users)"      # after a drive root: any case (c:/users/<name>)
         r"|(?:(?<=" + _PATH_START + r"[\\/])|(?<=/)(?<![\s\S]{2})|(?<=" + _PATH_START + r")|(?<![\s\S]))Users)"      # no drive: capital U only
         r"[\\/]{1,2}(?!(?i:" + "|".join(EXAMPLE_USERS) + r")(?![A-Za-z0-9._-]))[A-Za-z0-9._-]+")
INTERNAL_PATH = re.compile(r"(?:[A-Za-z]:[\\/]{1,2}|/)?(?:" + _USER + r"|Ryagram-scratch|Ryagram-logs|Ryagram-tools|Ryagram-output[\\/]{1,2}(?:" + "|".join(SESSION_FOLDERS) + r")(?=[\\/]))(?:[\\/]{1,2}[^\s\"'<>|,;)\]{}]*)*")
# ^ RENDERER/WORKER 12-05: a path stops at { too (an f-string path once became f"(internal folder)}.mp4", a SyntaxError); a session
#   folder under Ryagram-output is ours, but plain Ryagram-output is a runtime default in the engine (jobs, cost ledger): a bare
#   D:/Ryagram-output/... with no session folder after it is neither rewritten nor refused, ON PURPOSE (CC1 12-05 10:54).
#   The user folder matches in any case (c:/users/<name>): Windows paths ignore case (CC1 12-05 10:54), but only where a path
#   STARTS (after a drive root, or a / or nothing at a path start), never inside a web address such as https://host/v1/users/x
#   (CC1 12-05 12:27: that URL was refused and rewritten). Lower case only right after a drive root: with no drive, Users needs
#   its capital U, so prose such as "for users/admins" is left alone (RENDERER 12-05 12:38). A UNC path
#   (\\server\share\Users\<name>) is not covered, on purpose: no house machine or tool writes one.
INTERNAL_PLACEHOLDER = "(internal folder)"
FILTER_SUFFIX = {".py", ".json", ".md", ".txt", ".js", ".html", ".css", ".bat", ".yaml", ".yml", ".isl"}
CUSTOMER_WORDS = (("Ryan", re.compile(rb"\bRyan\b")), ("INTERNAL", re.compile(rb"\bINTERNAL\b")), ("DRAFT FOR RYAN", re.compile(rb"DRAFT FOR RYAN")), ("tell Ryan", re.compile(rb"tell Ryan", re.I)))


BUILD_PATH_RULES = (
    ("a house folder (Ryagram-scratch, -logs or -tools)", re.compile(r"Ryagram-(?:scratch|logs|tools)", re.I)),
    ("a user folder", re.compile(_USER)),
    ("a session folder", re.compile(r"[\\/](?:" + "|".join(SESSION_FOLDERS) + r")[\\/]")),
)
NOT_OURS = ("python", "ffmpeg", "models", "work", "films")
GUARD_SUFFIX = FILTER_SUFFIX | {".command", ".sh", ".ps1"}


def build_path_lines(root: Path, *, everything: bool = False) -> list:
    """WORKER 12-05 (CC1 08:47): every line of OUR shipped text files (everything outside python/, ffmpeg/, models/, work/, films/) that
    names a house folder, a user folder (any name but the invented examples) or a session folder: 'file line N: what', never the
    line itself (the line may hold the very name). everything=True reads every text file (a kit folder before the build's rewrite)."""
    found = []
    for p in list_files(root):
        rel = p.relative_to(root).as_posix()
        if not everything and Path(rel).parts[0] in NOT_OURS:
            continue
        if p.suffix.lower() not in GUARD_SUFFIX and "." in p.name:
            continue
        try:
            lines = p.read_bytes().decode("utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for i, line in enumerate(lines, 1):
            for what, pat in BUILD_PATH_RULES:
                if pat.search(line):
                    found.append(f"{rel} line {i}: {what}")
    return found


def clean_made_by(out: Path, kit: Path = None) -> None:
    """ENGINE-MANIFEST.json made_by: the kit script's FILE NAME and the kit heads only, never the folder it ran from (WORKER 12-05)."""
    em = out / "ENGINE-MANIFEST.json"
    if not em.is_file():
        return
    rec = json.loads(em.read_text(encoding="utf-8"))
    if not isinstance(rec, dict) or "made_by" not in rec:
        return
    src = rec.get("made_by")
    if kit is not None and (Path(kit) / "KIT-MANIFEST.json").is_file():     # the kit's own record: the copy here was already rewritten
        src = json.loads((Path(kit) / "KIT-MANIFEST.json").read_text(encoding="utf-8")).get("made_by", src)
    names = re.findall(r"[A-Za-z0-9_.-]+\.py", str(src))
    heads = sorted((rec.get("ryagram_commits") or {}).keys()) if isinstance(rec.get("ryagram_commits"), dict) else []
    rec["made_by"] = (names[0] if names else "the kit script") + (" (kit " + ", ".join(heads) + ")" if heads else "")
    em.write_text(json.dumps(rec, indent=1), encoding="utf-8")


def rewrite_text(rel: str, text: str):
    """(new text, how many) for ONE file: a .py must still compile and a .json still load, or the BUILD is refused naming the file
    and line, never the text (RENDERER 12-05 10:38: an f-string path once turned into a SyntaxError that stopped a real build)."""
    new, n = INTERNAL_PATH.subn(INTERNAL_PLACEHOLDER, text)
    if n:
        suf = Path(rel).suffix.lower()
        try:
            if suf == ".py":
                compile(new, rel, "exec")
            elif suf == ".json":
                json.loads(new)
        except (SyntaxError, ValueError) as e:
            line = getattr(e, "lineno", None)
            raise Refused(f"The rewrite of internal folder names would break {rel}" + (f" line {line}" if line else "")
                          + "; fix that line at its source (the engine branch)") from None
    return new, n


def neutralise_internal_paths(out: Path) -> dict:
    """Rewrites the internal folder names in OUR copied text files; returns {relative file: how many}. A python file is compiled afterwards, so a rewrite can never break it. The engine manifest keeps the kit's own
    hash for each changed engine file next to the new one ("bundle_filter"), so nothing is claimed that is not true."""
    changed = {}
    for p in list_files(out):
        rel = p.relative_to(out).as_posix()
        if Path(rel).parts[0] not in ("tools", "ryagram", "recipes", "docs") and rel != "ENGINE-MANIFEST.json":
            continue
        if p.suffix.lower() not in FILTER_SUFFIX:
            continue
        raw = p.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        new, n = rewrite_text(rel, text)
        if n:
            p.write_bytes(new.encode("utf-8"))
            changed[rel] = (n, hashlib.sha256(raw).hexdigest())
    em = out / "ENGINE-MANIFEST.json"
    if em.is_file() and any(r.startswith("ryagram/") for r in changed):
        rec = json.loads(em.read_text(encoding="utf-8"))
        rec["bundle_filter"] = {"what": "internal folder names of the builder's computer were replaced in these engine files; kit_sha256 is the kit's own hash of each, sha256 is what this folder holds",
                                "files": {r: {"kit_sha256": h, "sha256": sha256_file(out / r)} for r, (n, h) in sorted(changed.items()) if r.startswith("ryagram/")}}
        em.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return {r: n for r, (n, _h) in changed.items()}


def customer_words(out: Path) -> dict:
    """{word: {file: count}} over every text file of ours (python and json included, not only html and js): a REPORT, not a refusal (developer comments in the engine name Ryan); the one thing that is
    refused is an internal folder name left over after the rewrite (see leak_scan)."""
    found = {w: {} for w, _p in CUSTOMER_WORDS}
    for p in list_files(out):
        rel = p.relative_to(out).as_posix()
        if Path(rel).parts[0] not in ("tools", "ryagram", "recipes", "docs") and rel not in ("START-HERE.txt", "Open Ryagram.bat") or p.suffix.lower() not in FILTER_SUFFIX:
            continue
        data = p.read_bytes()
        for w, pat in CUSTOMER_WORDS:
            k = len(pat.findall(data))
            if k:
                found[w][rel] = k
    return found
FORBIDDEN_NAMES ={"ryagram-account.json", "ryagram-node.json", "maker-activity-log.jsonl", "maker-activity-log.off", "library.db", "words-cache"}
FORBIDDEN_DIRS = {".git", "node_modules", "RYAN-ONLY", "faces", "my-answers"}
FORBIDDEN_SUFFIX = {".dump", ".log", ".env", ".pem", ".key", ".pfx", ".sqlite", ".db"}
SECRET_PATTERNS = [
    (re.compile(rb"rgn_[A-Za-z0-9_-]{43}"), "a node token"),
    (re.compile(rb"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]*"), "a signed token (JWT)"),
    (re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "a private key"),
    (re.compile(rb"RYAN-ONLY"), "the name of Ryan's private folder"),
    (re.compile(rb"galenryan"), "Ryan's personal address"),
]
HOUSE_PATTERN = (re.compile(rb"Ryagram-scratch|Ryagram-logs|Ryagram-tools|Users[\\/]{1,2}Ryan"), "a folder name of the house's own computer")      # refused too, but only AFTER the rewrite had its turn (so a secret is never hidden by it)
# python install pieces the app never needs (the docs, the tests, the build tools); tcl and tkinter STAY (the file picker is a tkinter dialog)
PY_DROP_DIRS = {"Doc", "Tools", "include", "libs", "Scripts", "test", "tests", "idlelib", "turtledemo", "lib2to3", "ensurepip", "__pycache__", "site-packages"}
LIB_DROP_DIRS = {"test", "idlelib", "turtledemo", "lib2to3", "ensurepip", "__pycache__", "site-packages"}


class Refused(Exception):
    pass


def git(repo: Path, *args) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.stdout.strip()


def require_clean(repo: Path) -> dict:
    head = git(repo, "rev-parse", "HEAD")
    if not head:
        raise Refused(f"{repo} is not a git checkout, so the bundle could not name an exact head.")
    if git(repo, "status", "--porcelain", "--untracked-files=no"):
        raise Refused(f"{repo} has uncommitted changes. Commit or stash them, so the bundle names an exact head.")
    return {"head": head, "branch": git(repo, "rev-parse", "--abbrev-ref", "HEAD")}


def requirement_closure(roots) -> dict:
    """{distribution name: version} for the roots and everything they need, read from the INSTALLED metadata (nothing is looked up online; extras are not followed)."""
    seen = {}

    def walk(name):
        key = re.sub(r"[-_.]+", "-", name).lower()
        if key in seen:
            return
        try:
            d = md.distribution(name)
        except md.PackageNotFoundError:
            raise Refused(f"The library '{name}' is not installed on this PC, so it cannot be copied. (Ryan row: it would have to be installed first.)")
        seen[key] = d.version
        for r in d.requires or []:
            try:
                from packaging.requirements import Requirement          # installed beside pip/huggingface_hub; needed to read "only on Python < 3.11" style conditions
            except ImportError:
                raise Refused("The 'packaging' library is not installed on this PC, and it is needed to read which libraries apply to this Python. (Ryan row: it would have to be installed first.)") from None
            req = Requirement(r)
            if req.marker is not None and not req.marker.evaluate({"extra": ""}):
                continue                                                # a library only for another Python, another system, or an optional extra
            walk(req.name)
    for r in roots:
        walk(r)
    return seen


def copy_distribution(name: str, dst_site: Path) -> int:
    """Copies every file of one installed distribution that lives under its site-packages (its RECORD says which), nothing else. Returns the number of files."""
    d = md.distribution(name)
    base = Path(str(d.locate_file("")))
    n = 0
    for f in d.files or []:
        parts = Path(str(f)).parts
        if ".." in parts or "__pycache__" in parts or str(f).endswith(".pyc"):
            continue
        src = base / f
        if not src.is_file():
            continue
        tgt = dst_site / f
        tgt.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, tgt)
        n += 1
    return n


def copy_python(home: Path, dst: Path) -> None:
    for need in ("python.exe", "DLLs", "Lib", "tcl"):
        if not (home / need).exists():
            raise Refused(f"{home} is not a full Python install (no {need}); tkinter would be missing and the file picker would not open.")
    if not (home / "Lib" / "tkinter").is_dir():
        raise Refused("That Python has no tkinter (the python.org embeddable zip does not), so the file picker would not open.")

    def ignore(d, names):
        dp = Path(d)
        drop = set(PY_DROP_DIRS if dp == home else LIB_DROP_DIRS if dp == home / "Lib" else {"__pycache__"})
        return [n for n in names if n in drop or n.endswith(".pyc")]
    shutil.copytree(home, dst, ignore=ignore)
    (dst / "Lib" / "site-packages").mkdir(parents=True, exist_ok=True)


MAC_PY_DROP_TOP = {"include", "share", "__pycache__"}


def mac_stdlib(home: Path) -> Path:
    """lib/python3.N inside a python-build-standalone macOS install (the one folder that matches)."""
    found = sorted(p for p in (home / "lib").glob("python3.*") if p.is_dir())
    if len(found) != 1:
        raise Refused(f"{home} is not a macOS Python install of the expected shape (lib/python3.N: found {len(found)}).")
    return found[0]


def copy_python_mac(home: Path, dst: Path) -> Path:
    """WORKER mac-build-1204: a relocatable macOS Python (python-build-standalone 'install_only'): bin/python3, lib/python3.N with tkinter. Returns the bundle's site-packages."""
    std = mac_stdlib(home)
    for need in (home / "bin" / "python3", std / "tkinter", std / "lib-dynload"):
        if not need.exists():
            raise Refused(f"{home} is not a full macOS Python install (no {need.relative_to(home).as_posix()}); the app or its file picker would not start.")
    if not list((std / "lib-dynload").glob("_tkinter*.so")):
        raise Refused("That macOS Python has no _tkinter, so the file picker would not open.")

    def ignore(d, names):
        dp = Path(d)
        drop = MAC_PY_DROP_TOP if dp == home else (LIB_DROP_DIRS - {"site-packages"}) if dp == std else {"__pycache__"}      # the runtime's OWN libraries travel (installed for macOS on the runner)
        return [n for n in names if n in drop or n.endswith(".pyc") or (dp == std and n.startswith("config-3."))]
    shutil.copytree(home, dst, ignore=ignore)                     # links are copied as the files they name: a zip keeps no links
    site = dst / std.relative_to(home) / "site-packages"
    site.mkdir(parents=True, exist_ok=True)
    return site


def mac_closure(home: Path, roots) -> dict:
    """{distribution name: version} of the libraries ALREADY installed in the macOS runtime (pip ran there, for macOS). The PC that packs it cannot read them as its own,
    so they are read from the runtime's metadata; every library asked for must be among them."""
    site = mac_stdlib(home) / "site-packages"
    have = {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d.version for d in md.distributions(path=[str(site)])}
    for r in roots:
        if re.sub(r"[-_.]+", "-", r).lower() not in have:
            raise Refused(f"The macOS runtime has no '{r}' installed, so the app would not start. (It is installed on the build runner, for macOS.)")
    return dict(sorted(have.items()))


def list_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(n for n in dirnames if n not in SKIP_NAMES)
        for fn in sorted(filenames):
            if Path(fn).suffix in SKIP_SUFFIX:
                continue
            yield Path(dirpath) / fn


def leak_scan(root: Path, house: bool = True) -> list:
    """Names everywhere; contents of the app's own text files (small, ours). The libraries and ffmpeg are scanned by name only. house=False leaves out the folder names of the house's own computer (the build runs
    that scan once BEFORE the rewrite of those names, so the rewrite can never hide a secret that sits in the same text)."""
    patterns = SECRET_PATTERNS + ([HOUSE_PATTERN] if house else [])
    found = []
    for p in list_files(root):
        rel = p.relative_to(root).as_posix()
        parts = set(Path(rel).parts)
        if parts & FORBIDDEN_DIRS:
            found.append(f"{rel}: a folder that must never travel ({sorted(parts & FORBIDDEN_DIRS)[0]})")
            continue
        ours = Path(rel).parts[0] in APP_DIRS or rel in ("START-HERE.txt", "Open Ryagram.bat", FORGE_BAT, FINDER_BAT, mac_launcher.COMMAND_NAME, mac_launcher.FINDER_COMMAND, "ENGINE-MANIFEST.json")
        # the file-type rule is for OUR folders; a library may legitimately ship a .pem (certifi's public CA list) or a .db, so libraries are held to the NAME rule only
        low_name = p.name.lower()      # CONNECT 12-05 (WORKER 02:19): Path('.env').suffix is EMPTY in python, so a bare dot-file (.env, .key, .pem, .env.local) slipped past the suffix rule; the whole name is held to it too
        if p.name in FORBIDDEN_NAMES or (ours and (p.suffix.lower() in FORBIDDEN_SUFFIX or low_name in FORBIDDEN_SUFFIX or low_name.startswith(".env."))):
            found.append(f"{rel}: a file that must never travel")
            continue
        if ours:
            data = p.read_bytes()
            for pat, what in patterns:
                if pat.search(data):
                    found.append(f"{rel}: contains {what}")
    return found


MAKER_EXTRA_ALLOWED = ("--song", "--song-forge", "--edit", "--live", "--data", "--karaoke", "--amv")      # the only page switches a build may bake into the start file (--amv: WORKER 12-06)


def check_maker_extra(extra: str) -> str:
    words = extra.split()
    bad = [w for w in words if w not in MAKER_EXTRA_ALLOWED]
    if bad:
        raise Refused(f"--maker-extra may only hold {', '.join(MAKER_EXTRA_ALLOWED)}; got {' '.join(bad)}.")
    return " ".join(words)


# NEXT-CONNECT 163 (tester sign-in): the released app showed no Sign in card because its start file passed no --site. A build may now bake in the site's node address and the host the site sends the person to
# for approving this computer. OFF unless asked for; both are checked whole against a fixed shape here, so nothing but a Ryagram node address and a plain host name can ride into the start file.
SIGNIN_SITE_SHAPE = re.compile(r"^https://[a-z0-9]{20}[.]supabase[.]co/functions/v1/node$")
SIGNIN_HOST_SHAPE = re.compile(r"^(?=.{4,100}$)[a-z0-9]([a-z0-9-]*[a-z0-9])?([.][a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")


DEFAULT_APPROVAL_HOSTS = ("ryagram.com", "uselai.com")


def check_signin(site: str, approval_hosts, node_auto: bool = False, node_allow_c: bool = False) -> str:
    """The text the start file adds to the app line, or "" when no sign-in is asked for."""
    site = (site or "").strip()
    hosts = [h.strip() for h in (approval_hosts or []) if h and h.strip()]
    if node_auto and not site:
        raise Refused("--node-auto needs --signin-site (a computer makes its own site films only for a signed-in person).")
    if node_allow_c and not node_auto:
        raise Refused("--node-allow-c needs --node-auto (and Ryan's word: it lets the app's own folder be on C:).")
    if not site and not hosts:
        return ""
    if not site:
        raise Refused("--signin-approval-host needs --signin-site.")
    if not SIGNIN_SITE_SHAPE.fullmatch(site):
        raise Refused("--signin-site must be a Ryagram node address like https://<20 letters or digits>.supabase.co/functions/v1/node (nothing else, no spaces, no query).")
    if not hosts:
        hosts = list(DEFAULT_APPROVAL_HOSTS)   # DOMAIN SWITCH 12-04: no host named = BOTH of ours, ryagram.com first (ryagram.com primary, uselai.com still accepted)
    for h in hosts:
        if not SIGNIN_HOST_SHAPE.fullmatch(h):
            raise Refused(f"--signin-approval-host must be a plain lower-case host name like uselai.com; got {h!r}.")
    return f'--site "{site}" ' + " ".join(f"--approval-host {h}" for h in hosts) + (" --node-auto" if node_auto else "") + (" --node-allow-c" if node_allow_c else "")


# NEXT-CONNECT 164 (tester candidate): the engine's NODE-JOB closure (ENGINE 44: tools/export_render_kit.py --node-job) is the few house-worker modules the render job on a person's own PC imports (config, contract, engine,
# runner, schema, and restricted, which runner reads lazily). The normal kit carries none of ryagram/worker. --node-job-kit merges that closure into the bundle, and ONLY that: every file is checked against the
# closure's own MANIFEST.sha256, nothing outside ryagram/ may ride along, a file also in the kit must be identical, and a house-worker module that is not on the list (queue, uploads, safesheet, liveness,
# progress, worker) is refused by name.
NODE_JOB_SEQUENCE_FILE = re.compile(r"[A-Za-z0-9_]+[.]py")                       # the render driver the node job starts (python -m ryagram.sequence): the kit has its core, the closure adds the few modules the job runner reaches
NODE_JOB_WORKER_FILES = ("__init__.py", "config.py", "contract.py", "engine.py", "runner.py", "schema.py", "restricted.py")


def check_node_job_kit(node_kit: Path, kit: Path) -> list:
    """The files (relative paths under the kit folder) to add to the bundle's ryagram folder, or a Refused."""
    mf = node_kit / "MANIFEST.sha256"
    if not mf.is_file():
        raise Refused(f"--node-job-kit {node_kit} has no MANIFEST.sha256 (it should be made by tools/export_render_kit.py --node-job).")
    listed = {}
    for line in mf.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        m = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not m:
            raise Refused(f"--node-job-kit: a line of MANIFEST.sha256 is not 'sha256  path': {line[:80]!r}")
        listed[m.group(2)] = m.group(1)
    on_disk = {p.relative_to(node_kit).as_posix() for p in node_kit.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.name != "MANIFEST.sha256"}
    if on_disk != set(listed):
        raise Refused("--node-job-kit: the files in the folder are not the files in its MANIFEST.sha256 (extra: " + ", ".join(sorted(on_disk - set(listed))[:5]) + "; missing: " + ", ".join(sorted(set(listed) - on_disk)[:5]) + ").")
    add = []
    for rel, want in sorted(listed.items()):
        parts = rel.split("/")
        if parts[0] != "ryagram" or ".." in parts or rel.startswith("/") or ":" in rel:
            raise Refused(f"--node-job-kit: {rel} is outside the ryagram folder.")
        if sha256_file(node_kit / rel) != want:
            raise Refused(f"--node-job-kit: {rel} is not the file its MANIFEST.sha256 names.")
        twin = kit / rel
        if twin.is_file():                                          # already in the app: it must be the same file
            if sha256_file(twin) != want:
                raise Refused(f"--node-job-kit: {rel} is also in the kit with other content (the two were cut from different engine heads).")
        elif parts[:2] == ["ryagram", "worker"]:                    # a NEW house-worker module: only the five the film job reads
            if len(parts) != 3 or parts[2] not in NODE_JOB_WORKER_FILES:
                raise Refused(f"--node-job-kit: {rel} is a house-worker module the film job on a person's own PC must not carry (only {', '.join(NODE_JOB_WORKER_FILES)}).")
            add.append(rel)
        elif parts[:2] == ["ryagram", "sequence"] and len(parts) == 3 and NODE_JOB_SEQUENCE_FILE.fullmatch(parts[2]):
            add.append(rel)
        else:
            raise Refused(f"--node-job-kit: {rel} is not in the kit and is not a node-job module; only ryagram/worker files and the engine's own ryagram/sequence modules may be added.")
    if not any(r == "ryagram/worker/config.py" for r in listed):
        raise Refused("--node-job-kit has no ryagram/worker/config.py (the settings reader the film job needs).")
    return add


WORD_BUILDER_BAT = "Get word builder.bat"            # --word-builder (NEXT-CONNECT 136, one zip): the add-on's start file at the root; its script travels inside tools\
WORD_BUILDER_PY = "get_word_builder.py"


def write_word_builder(out: Path, app_repo: Path) -> None:
    """The word-builder add-on INSIDE the bundle: the .bat at the root, the script in tools\\ (so the start-time self-check watches both). The 378 MB model is NOT part of this: the .bat fetches it on a YES."""
    import make_forge_addon as mfa
    src = app_repo / "tools" / WORD_BUILDER_PY
    if not src.is_file():
        raise Refused(f"--word-builder needs tools/{WORD_BUILDER_PY} in the app repo (the add-on's script); it is not there.")
    shutil.copy2(src, out / "tools" / WORD_BUILDER_PY)
    (out / WORD_BUILDER_BAT).write_bytes(mfa.bat_text("tools\\" + WORD_BUILDER_PY).encode("ascii"))


FORGE_BAT = "Open Ryagram (fill missing words).bat"
FINDER_BAT = "Open phrase finder.bat"         # BUILDER 11-22: the phrase finder's first-run page, from the same folder and the same self-check
FORGE_EXTRA = "--song --song-forge"           # the second start file; the first one never passes --song-forge


def recipes_only(folder, names) -> list:
    """BUILDER 11-22: the kit's recipes travel without their developer notes (*.md: README-FIRST-RUN.md is Python, winget, INTERNAL;
    TALKING-READING-HOWTO.md is the house AMV runbook) and without __pycache__. Anything else is copied, so a file that must never travel
    still reaches the leak scan and refuses the build (check-app-bundle's recipes/x.log), never silently dropped."""
    return [n for n in names if n == "__pycache__" or (n.lower().endswith(".md") and Path(folder, n).is_file())]


def finder_bat_text(app_bat: str) -> str:
    """the phrase finder's start file, made from the app's own GENERATED start file: every line up to and including the self-check, then
    the library folder inside the app's work folder and tools\\open_phrase_finder.py (BUILDER 11-22)"""
    lines = app_bat.split("\r\n")
    end = next(i for i, ln in enumerate(lines) if ln == ")")                # the end of the self-check's 'if errorlevel 1 ( ... )'
    head = [ln.replace("title Ryagram", "title Ryagram phrase finder") for ln in lines[:end + 1]]
    if not head[1].startswith("rem "):                                        # CONNECT 11-22 LOW: never overwrite a line that is not the remark
        raise Refused("The app's start file changed shape (its second line is not the remark); the phrase finder's start file was not made.")
    head[1] = "rem Starts the phrase finder from THIS folder, with this folder's own Python. Nothing is installed; its index is kept in work\\library here."
    return "\r\n".join(head + ['set "RYAGRAM_LIBRARY_DIR=%~dp0work\\library"',
                               '"%~dp0python\\python.exe" -I "%~dp0tools\\open_phrase_finder.py" %*',
                               "if errorlevel 1 pause", ""])


SETTINGS_NAME = "RYAGRAM-SETTINGS.json"       # written next to the start file by the Windows setup (tools/make_app_installer.py); the app itself reads it (desktop_maker.chosen_folders). Not a listed file: the self-check never sees it.


def start_here_for_setup(has_model: bool, face_model: bool, word_builder: bool, support_text: str, help_url: str = "") -> str:
    """DRAFT WORDS FOR RYAN'S YES (CONNECT 11-28): the START-HERE.txt of a folder the Windows SETUP put on the person's computer. Nothing about unpacking a zip, no promise about what is or is not known of the file,
    nothing about Windows' warning (that is read BEFORE the setup runs, on the download page). Plain ASCII."""
    t = ("RYAGRAM\r\n\r\nThis folder holds Ryagram's program, put here by the Ryagram setup. Please leave the files in it as they are: Ryagram checks them every time it starts.\r\n\r\n"
         "1. To open Ryagram, choose  Ryagram  in the Windows Start menu (or double-click  Open Ryagram.bat  in this folder). It checks that every program file is as it was built, then opens the app in your browser. A small black window (it looks like a Command Prompt) stays open while Ryagram runs; close it to stop Ryagram.\r\n"
         "2. The first time, the page shows a short code. Approve the code on uselai.com while you are signed in there. No password is typed into the app.\r\n")
    n = 3
    if not has_model:
        t += f"{n}. The first time, press  Download the listening model  on the page (Balanced, about 464 MB, once). It is saved in the folder called models inside this folder, not in Downloads. It is the only other step that uses the internet, and every file is checked before it is kept.\r\n"
        n += 1
    if face_model:
        t += "   Blur faces I haven't named  (a switch on the main page, off until you switch it on) uses one small file, models\\yunet.onnx, that only finds where faces are. It never says who anyone is. The Start check makes sure it is the exact file this folder was built with.\r\n"
    t += (f"{n}. Your films and your work files are in the folder you chose in the setup. Each time Ryagram starts, the black window says where. Ryagram changes nothing outside that folder, this folder and the sign-in Windows keeps for you.\r\n"
          f"{n + 1}. Ryagram never updates itself and never fetches new program code. To update, run a newer Ryagram setup file from the page you got this one from: it replaces the program files in this folder and keeps your films and work files.\r\n"
          f"{n + 2}. To remove Ryagram, use Windows' list of installed apps (Settings, then Apps) and choose Ryagram. It shows two tick boxes: Delete the films I made (not ticked) and Delete Ryagram's work files and the listening model (ticked). Anything you leave unticked is kept.\r\n"
          "   The licences of the software written by others that this folder contains are in docs\\THIRD-PARTY-NOTICES.txt.\r\n" +
          (f"{n + 3}. Questions? See the Help page on the Ryagram website: {help_url}\r\n" if help_url else
           f"{n + 3}. If something goes wrong, write to: " + (support_text or "the person or company that gave you this app") + ".\r\n"))
    if word_builder:
        t += "   Optional, to let Ryagram build a word nobody said from your own sounds: open  Get word builder.bat  once. It says the size (about 378 MB), and downloads only after you type YES; every file is checked before it is kept.\r\n"
    t += ("To find a phrase in your own videos: double-click  Open phrase finder.bat  in this folder. It checks the folder the same way, then "
          "opens the phrase finder in your browser. It uses the same listening model as the app.\r\n")
    return t


def write_start_files(out: Path, has_model: bool, maker_extra: str = "", forge_bat: bool = False, word_builder: bool = False, face_model: bool = False, signin: str = "", for_setup: bool = False, support_text: str = "", help_url: str = "") -> None:
    # The file is called "Open Ryagram.bat" and not "Start ...": from a command line, cmd /c "Start X.bat" runs cmd's own START command instead of the file.
    def bat_text(extra: str) -> str:
      return "\r\n".join([
        "@echo off",
        "rem Starts the Ryagram desktop app from THIS folder, with this folder's own Python. Nothing is installed; nothing outside this folder is changed except the sign-in kept in Windows.",
        "setlocal DisableDelayedExpansion",                # a ! in a folder name is then only a letter, whatever this computer's settings say (CONNECT 11-28)
        "title Ryagram",
        'cd /d "%~dp0"',
        'set "PATH=%~dp0python;%~dp0ffmpeg;%PATH%"',
        'set "FFMPEG_PATH=%~dp0ffmpeg\\ffmpeg.exe"',
        'set "FFPROBE_PATH=%~dp0ffmpeg\\ffprobe.exe"',
        'set "RYAGRAM_MODEL_DIR=%~dp0models"',
        'set "PYTHONNOUSERSITE=1"',
        'set "PYTHONDONTWRITEBYTECODE=1"',
        '"%~dp0python\\python.exe" -I "%~dp0tools\\verify_bundle.py" "%~dp0."',
        "if errorlevel 1 (",
        "  echo.",
        "  echo Do not go on. Close this window and send what is written above to the person or company that gave you this app.",
        "  pause",
        "  exit /b 1",
        ")",
        *(['if not defined MAKER_EXTRA set "MAKER_EXTRA=' + extra + '"'] if extra else []),
        'set "OPEN=--open"',
        'if defined MAKER_NO_OPEN set "OPEN="',
        '"%~dp0python\\python.exe" -I "%~dp0tools\\desktop_maker.py" --work-dir "%~dp0work" --out-dir "%~dp0films" --settings "%~dp0' + SETTINGS_NAME + '" ' + (signin + " " if signin else "") + '%OPEN% %MAKER_EXTRA%',
        "if errorlevel 1 pause",
        "",
      ])

    (out / "Open Ryagram.bat").write_bytes(bat_text(maker_extra).encode("ascii"))
    if forge_bat:
        (out / FORGE_BAT).write_bytes(bat_text(FORGE_EXTRA).encode("ascii"))
    (out / FINDER_BAT).write_bytes(finder_bat_text(bat_text("")).encode("ascii"))
    txt = ("RYAGRAM\r\n\r\n1. Double-click  Open Ryagram.bat  in this folder. It checks that every file is as it was built, then opens the app in your browser.\r\n"
           "2. If Windows says it protected your PC: press More info, and press Run anyway ONLY if the file name matches the one you were given with this app. If anyone else ever asks you to press Run anyway, say no.\r\n"
           "3. Films are saved in the  films  folder here. Nothing outside this folder is changed, except the sign-in Windows keeps for you.\r\n"
           "   The licences of the software written by others that this folder contains are in docs\\THIRD-PARTY-NOTICES.txt.\r\n"
           + ("" if has_model else "4. The first time, press  Download the listening model  on the page (Balanced, about 464 MB, once). It is the only step that uses the internet, and every file is checked before it is kept.\r\n")
           + ("" if not face_model else "   Blur faces I haven't named  (a switch on the main page, off until you switch it on) uses one small file, models\\yunet.onnx, that only finds where faces are. It never says who anyone is. The Start check makes sure it is the exact file this folder was built with.\r\n")
           + ("" if not word_builder else "   Optional, to let Ryagram build a word nobody said from your own sounds: open  Get word builder.bat  once. It says the size (about 378 MB), and downloads only after you type YES; every file is checked before it is kept. Then use  " + FORGE_BAT + "  (if this folder has it).\r\n"))
    txt += ("To find a phrase in your own videos: double-click  Open phrase finder.bat  in this folder. It checks the folder the same way, then "
            "opens the phrase finder in your browser. It uses the same listening model as the app.\r\n")
    if for_setup:
        txt = start_here_for_setup(has_model, face_model, word_builder, support_text, help_url)
    (out / "START-HERE.txt").write_bytes(txt.encode("ascii"))


def write_start_files_mac(out: Path, has_model: bool, maker_extra: str = "", face_model: bool = False, signin: str = "") -> None:
    """WORKER mac-build-1204: the macOS twins of the .bat files (mac_launcher, same steps, LF endings) and START-HERE.txt in Mac words. A TEST build: unsigned."""
    app = mac_launcher.write_command_file(out, maker_extra, signin)
    (out / mac_launcher.FINDER_COMMAND).write_bytes(mac_launcher.finder_command_text(app.read_text(encoding="ascii")).encode("ascii"))
    txt = ("RYAGRAM (test build for a Mac)\n\n"
           "1. Right-click (or Control-click)  Open Ryagram.command  in this folder and choose Open. It checks that every file is as it was built, then opens the app in your browser.\n"
           "2. This test build is not signed by Apple. If your Mac says it cannot be opened: on macOS 13 or newer open System Settings, Privacy & Security, scroll down; on macOS 11 or 12 open System Preferences, Security & Privacy, General. Press Open Anyway next to the file name. "
           "Do that ONLY for the file name you were given with this app.\n"
           "3. Films are saved in the  films  folder here. Nothing outside this folder is changed, except the sign-in your Mac keeps for you in its Keychain.\n"
           "   The licences of the software written by others that this folder contains are in docs/THIRD-PARTY-NOTICES.txt.\n"
           + ("" if has_model else "4. The first time, press  Download the listening model  on the page (Balanced, about 464 MB, once). It is the only step that uses the internet, and every file is checked before it is kept.\n")
           + ("" if not face_model else "   Blur faces I haven't named  (a switch on the main page, off until you switch it on) uses one small file, models/yunet.onnx, that only finds where faces are. It never says who anyone is.\n")
           + "If your Mac asks whether Python may accept incoming network connections: you can say Deny: the app works without it. Only the phone as a karaoke microphone (a Beta that is off unless it was switched on for you) needs Allow.\n"
           + "To find a phrase in your own videos: open  Open phrase finder.command  the same way. It uses the same listening model as the app.\n")
    (out / "START-HERE.txt").write_bytes(txt.encode("ascii"))


def ffmpeg_version_text(ffd: Path, exe: str = "ffmpeg.exe") -> str:
    """'ffmpeg -version' of the build being packed (a program already on this PC, run once; nothing is fetched). Empty when it cannot be run."""
    try:
        r = subprocess.run([str(ffd / exe), "-version"], capture_output=True, text=True, timeout=30)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")
SOURCE_NAME = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def check_ffmpeg_source(items) -> dict:
    """--ffmpeg-source-sha256 NAME=SHA256 (repeatable) -> {name: sha256}; refused unless every item is a plain file name and a 64-hex hash."""
    out = {}
    for it in items or []:
        name, _, h = str(it).partition("=")
        if not SOURCE_NAME.match(name) or not SHA256_HEX.match(h.lower()):
            raise Refused(f"--ffmpeg-source-sha256 wants NAME=SHA256 (a file name and 64 hex digits); got {name[:40]!r}.")
        out[name] = h.lower()
    return out


SUMS_PIN_PREFIX = "# Not listed above: "


def sums_pin_line(large: dict, exes, ffmpeg_source: dict) -> str:
    """The last line of a SHA256SUMS.txt (every platform since CC1 12-05 08:47): where everything NOT listed above is pinned. verify_bundle.read_sums skips any line that is not
    <64 hex><two spaces><path>, so this line is words only for a person (and for tools/scan_built_zip.py, which requires it on a Mac zip)."""
    runtime = sum(1 for r in large if r.startswith("python/"))
    src = "; signed downloads " + ", ".join(f"{n} sha256 {h}" for n, h in sorted(ffmpeg_source.items())) if ffmpeg_source else ""
    return (SUMS_PIN_PREFIX + f"the python runtime ({runtime} files), " + " and ".join(f"ffmpeg/{e}" for e in exes)
            + " and every other file of 1 MB or more are pinned by size and SHA-256 in BUNDLE-MANIFEST.json large_files (size checked at every start,"
            + " SHA-256 with --deep); the two ffmpeg programs also in ffmpeg_sha256" + src + ".\n")


def sums_coverage(out: Path) -> dict:
    """{'uncovered': [shipped files in neither SHA256SUMS.txt nor BUNDLE-MANIFEST.json large_files], 'pin_ok': the sums file ends with the
    'Not listed above' line naming BUNDLE-MANIFEST.json and has no other words line}. The sums lines are read the way
    verify_bundle.read_sums reads them (<64 hex><two spaces><path>). work/ and films/ are the user's own, not shipped files."""
    out = Path(out)
    sums, words = set(), []
    sf = out / "SHA256SUMS.txt"
    for line in (sf.read_text(encoding="utf-8").splitlines() if sf.is_file() else []):
        if len(line) > 66 and line[64:66] == "  " and SHA256_HEX.match(line[:64]):
            sums.add(line[66:])
        elif line.strip():
            words.append(line)
    try:
        large = json.loads((out / "BUNDLE-MANIFEST.json").read_text(encoding="utf-8")).get("large_files", {})
    except (OSError, ValueError, AttributeError):
        large = {}
    uncovered = []
    for f in list_files(out):
        rel = f.relative_to(out).as_posix()
        if rel == "SHA256SUMS.txt" or Path(rel).parts[0] in ("work", "films"):
            continue
        if rel not in sums and rel not in large:
            uncovered.append(rel)
    pin_ok = len(words) == 1 and words[0].startswith(SUMS_PIN_PREFIX) and "BUNDLE-MANIFEST.json" in words[0]
    return {"uncovered": sorted(uncovered), "pin_ok": pin_ok}


def ffmpeg_version_inside(prog: Path) -> str:
    """For an ffmpeg this PC cannot run (a Mac program on the Windows build PC; WORKER 12-05, NEXT-INSTALLER-FIXES row 13): the version and the
    configure line FFmpeg keeps inside its own program file, in the shape of 'ffmpeg -version'. FFmpeg's own configure line is the one that
    names --extra-version or --enable-gpl/--enable-version3 and no --target= (a library built into it, such as libvpx, keeps its own line).
    Empty when the file does not show exactly ONE such line: then the notice says the version could not be read, as before."""
    try:
        data = prog.read_bytes()
    except OSError:
        return ""
    lines = {m.group(0).decode("ascii") for m in re.finditer(rb"--prefix=[ -~]{10,4000}", data)}
    own = sorted(c for c in lines if "--target=" not in c and ("--extra-version=" in c or "--enable-gpl" in c or "--enable-version3" in c))
    if len(own) != 1:
        return ""
    cfg = own[0]
    extra = re.search(r"--extra-version=(\S+)", cfg)
    ver = None
    if extra:
        found = {m.group(1).decode("ascii") for m in re.finditer(rb"(?<![0-9.])([0-9]+(?:\.[0-9]+)+-" + re.escape(extra.group(1).encode()) + rb")(?![0-9A-Za-z])", data)}
        ver = found.pop() if len(found) == 1 else None
    return (f"ffmpeg version {ver or '(not found in the file)'} (read from inside the program file: this PC cannot run it)\n"
            f"configuration: {cfg}\n")


def check_face_model(path: Path) -> None:
    """Refuses anything but the pinned YuNet file (name, size and SHA-256)."""
    if not path.is_file():
        raise Refused(f"--face-model {path} is not a file.")
    low = path.name.lower()
    if any(w in low for w in FORBIDDEN_MODEL_WORDS):
        raise Refused(f"{path.name} is a face recognition or landmark model. Only the YuNet detection file ships; nothing that says who a face is.")
    if path.stat().st_size != YUNET_BYTES or sha256_file(path) != YUNET_SHA256:
        raise Refused(f"{path.name} is not the YuNet file this build is pinned to (expected {YUNET_BYTES} bytes, SHA-256 {YUNET_SHA256}).")


def mac_notice_names(out: Path, site: Path, py_lic: Path) -> dict:
    """The Mac notice names the folder's REAL runtime paths (RENDERER 01:47: never a fixed python3.N, so a runtime bump stays right)."""
    import third_party_notices as tpn
    n = dict(tpn.MAC_NAMES)
    try:
        n["site"] = site.relative_to(out).as_posix()
        n["python_licence"] = py_lic.relative_to(out).as_posix()
    except ValueError:
        pass
    return n


def write_notices(a, out: Path, ffd: Path, site: Path | None = None, exe: str = "ffmpeg.exe") -> dict:
    """docs/THIRD-PARTY-NOTICES.txt inside the folder (NEXT-CONNECT 133; CC1 20:01). With --public the build is REFUSED when something a public download needs is missing."""
    import third_party_notices as tpn
    supp = getattr(a, "licence_supplements", "") or ""
    site = site or out / "python" / "Lib" / "site-packages"               # WORKER mac-build-1204: a macOS folder keeps them in python/lib/python3.N/site-packages
    libs = tpn.libraries(site, Path(supp) if supp else None)
    py_lic = out / "python" / "LICENSE.txt"
    if not py_lic.is_file() and site.parent.name.startswith("python3."):
        py_lic = site.parent / "LICENSE.txt"                                 # python-build-standalone keeps it beside the standard library
    python_licence = py_lic.read_text(encoding="utf-8", errors="replace") if py_lic.is_file() else ""
    vt = ffmpeg_version_text(ffd) if exe == "ffmpeg.exe" else ffmpeg_version_text(ffd, exe)      # the Windows call exactly as before
    if not vt and exe != "ffmpeg.exe":
        vt = ffmpeg_version_inside(ffd / exe)                              # a Mac ffmpeg cannot run here: read what it says about itself
    ff = tpn.ffmpeg_facts(vt) if vt else None
    lic_file = Path(getattr(a, "ffmpeg_license", "") or ffd.parent / "LICENSE")
    readme_file = Path(getattr(a, "ffmpeg_readme", "") or ffd.parent / "README.txt")
    ff_lic = lic_file.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") if lic_file.is_file() else ""
    ff_readme = readme_file.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") if readme_file.is_file() else ""
    contact = getattr(a, "notices_contact", "") or ""
    models = []
    if getattr(a, "face_model", ""):
        mdir = Path(getattr(a, "model_licences", "") or Path(a.app_repo) / "tools" / "model-licences")
        models = tpn.model_rows(mdir, ["yunet"])
        for mo in models:
            if mo.get("sha256") != YUNET_SHA256:
                mo["text"], mo["problem"] = "", "its record does not carry the pinned SHA-256"
    problems = tpn.public_problems(libs, ff, ff_lic, ff_readme, contact, models)
    if ff is None:
        problems.insert(0, "ffmpeg -version could not be read, so its licence cannot be stated.")
    if getattr(a, "public", False) and problems:
        raise Refused("A PUBLIC build needs more before it can be made:\n  " + "\n  ".join(problems))
    (out / "docs").mkdir(exist_ok=True)
    (out / "docs" / "THIRD-PARTY-NOTICES.txt").write_text(tpn.render(libs, python_licence, ff, ff_lic, ff_readme, contact, models, names=None if exe == "ffmpeg.exe" else mac_notice_names(out, site, py_lic)), encoding="utf-8", newline="\n")
    return {"libraries": len(libs), "public": bool(getattr(a, "public", False)), "problems": problems}


SUPPORT_OK = re.compile(r"^[A-Za-z0-9 .,@:/_\-]{1,120}$")      # the maker's own rule (desktop_maker.SUPPORT_OK): nothing a .bat or a page reads specially


HELP_URL_OK = re.compile(r"^https://[a-z0-9]([a-z0-9.-]{0,60}[a-z0-9])?\.[a-z]{2,}(/[A-Za-z0-9._/-]{0,60})?$")


def check_help_url(url: str) -> str:
    """Ryan 11-29: the contacts are the website's Help page, never an email address (the domain will change, so the address of the page is a build argument, not a constant): a plain https address, nothing a .bat or a page reads specially"""
    if not url:
        return ""
    if not HELP_URL_OK.match(url):
        raise Refused("--help-url must be a plain https address of the website's Help page, like https://example.com/help/ (letters, digits, dots, dashes and slashes only).")
    return url


def check_support(text: str) -> str:
    """BUILDER 11-21: who a customer contacts when something goes wrong, baked into the start file as --support; '' leaves the maker's default"""
    if not text:
        return ""
    if not SUPPORT_OK.match(text):
        raise Refused("--support-contact may use letters, digits, spaces and . , @ : / _ - only (it is written into the start file and shown on the page).")
    return f'--support "{text}"'


def build(a) -> dict:
    out, kit, ffd = Path(a.out), Path(a.kit), Path(a.ffmpeg_dir)
    platform = getattr(a, "platform", "windows") or "windows"
    if platform not in PLATFORMS:
        raise Refused(f"--platform must be one of {', '.join(PLATFORMS)}.")
    if platform == "macos" and (getattr(a, "forge_bat", False) or getattr(a, "word_builder", False)):
        raise Refused("The Mac test build has no word-builder add-on yet: leave out --forge-bat and --word-builder.")
    exes = FFMPEG_EXES[platform]
    ffmpeg_source = check_ffmpeg_source(getattr(a, "ffmpeg_source_sha256", None))
    app_repo = Path(a.app_repo)
    pyhome = Path(a.python_home)
    model = Path(a.model_dir) if a.model_dir else None
    face_model = Path(a.face_model) if getattr(a, "face_model", "") else None
    if face_model:
        check_face_model(face_model)
    maker_extra = check_maker_extra(getattr(a, "maker_extra", "") or "")
    support = check_support(getattr(a, "support_contact", "") or "")
    signin = check_signin(getattr(a, "signin_site", "") or "", getattr(a, "signin_approval_host", None) or [], bool(getattr(a, "node_auto", False)), bool(getattr(a, "node_allow_c", False)))
    node_kit = Path(a.node_job_kit) if getattr(a, "node_job_kit", "") else None
    node_add = check_node_job_kit(node_kit, kit) if node_kit else []
    if os.name == "nt" and not a.allow_any_drive and not re.match(r"^[dD]:", str(out.resolve())):      # the storage rule is this PC's; a macOS build runner has no D:
        raise Refused(f"--out must be on D: (the storage rule), not {out}.")
    if out.exists() and any(out.iterdir()):
        raise Refused(f"{out} already has files. A bundle is built into a new, empty folder (a rebuild never overwrites an earlier one).")
    heads = {"app": require_clean(app_repo)}
    for need in ("ryagram", "recipes"):
        if not (kit / need).is_dir():
            raise Refused(f"The kit folder {kit} has no {need} folder (it should be a built kit: ryagram, recipes, docs, KIT-MANIFEST.json).")
    if not (kit / "KIT-MANIFEST.json").is_file():
        raise Refused(f"The kit folder {kit} has no KIT-MANIFEST.json, so the engine heads inside it are not recorded.")
    for exe in exes:
        if not (ffd / exe).is_file():
            raise Refused(f"{ffd} has no {exe}. (Ryan row: ffmpeg would have to be downloaded; this script downloads nothing.)")
    if model and not model.is_dir():
        raise Refused(f"--model-dir {model} does not exist.")
    tools_, pages_ = shipped(maker_extra, bool(node_kit or getattr(a, "node_auto", False)))
    for t in tools_:
        if not (app_repo / "tools" / t).is_file():
            raise Refused(f"The app repo has no tools/{t}.")
    for d in pages_:
        if not (app_repo / "tools" / d).is_dir():
            raise Refused(f"The app repo has no tools/{d} folder (the page the app serves).")
    serves_share = "SHARE_ASSETS" in (app_repo / "tools" / "desktop_maker.py").read_text(encoding="utf-8", errors="replace")
    if serves_share:
        miss = [f for f in SHARE_FILES if not (app_repo / "tools" / "maker-share" / f).is_file()]
        if miss:
            raise Refused(f"The app repo's tools/desktop_maker.py serves the Share box but tools/maker-share has no {', '.join(miss)}. Build from an app head that has them.")
    if "maker-amv" in pages_:
        # WORKER 12-06: the start file passes --amv to the app, so an app that does not know the switch would stop at start; and the AMV page needs the AMV engine in the kit
        if 'add_argument("--amv"' not in (app_repo / "tools" / "desktop_maker.py").read_text(encoding="utf-8", errors="replace"):
            raise Refused("The app repo's tools/desktop_maker.py has no --amv switch, so a start file with --amv would stop the app at start. Build from an app head that has the AMV page.")
        gone = [f for f in AMV_ENGINE_FILES if not (kit / f).is_file()]
        if gone:
            raise Refused(f"The kit folder {kit} cannot make an AMV, which this app's AMV page needs: it has no {', '.join(gone)}. Add the AMV files to the lean list (make_engine_kit --extra-entry) and cut the kit again.")
        gone = kit_import_gaps(kit, AMV_ENTRY)
        if gone:
            raise Refused(f"The kit folder {kit} cannot make an AMV, which this app's AMV page needs: the AMV engine imports files the kit does not hold: {', '.join(gone)}. "
                          "Add ryagram.local.amv_build to the lean list (make_engine_kit --extra-entry) and cut the kit again.")
    if "ryagram_gamenight.py" in tools_:
        # CONNECT 12-03 (Ryan's walk 4): the app carries the Game night card, so the engine in the kit must be able to run it. Setup i2c shipped a kit cut before the one-video night and with the games
        # folder left out of the lean list, and nothing said so; the card then told a customer to find a branch. The build refuses instead.
        gone = [f for f in GAME_NIGHT_ENGINE_FILES if not (kit / f).is_file()]
        if gone:
            raise Refused(f"The kit folder {kit} cannot run Game night, which this app's Game night card needs: it has no {', '.join(gone)}. Cut the kit from an engine commit that has ryagram/games/one_video.py "
                          "(Ryagram games-one-video-1128 or later) and add the entries ryagram.games.room_server and ryagram.games.one_video to the lean list (make_engine_kit --extra-entry), then build again.")
    closure = mac_closure(pyhome, a.libraries) if platform == "macos" else requirement_closure(a.libraries)
    need = sum(f.stat().st_size for f in list_files(pyhome)) + sum((ffd / e).stat().st_size for e in exes) + 400_000_000
    probe = out
    while not probe.exists():                      # measure the drive the folder will live on BEFORE making anything
        probe = probe.parent
    free = shutil.disk_usage(probe).free
    if free < 2 * need:
        raise Refused(f"Not enough free space: about {2 * need // 1_000_000} MB needed, {free // 1_000_000} MB free.")
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        if platform == "macos":
            site = copy_python_mac(pyhome, out / "python")
        else:
            copy_python(pyhome, out / "python")
            site = out / "python" / "Lib" / "site-packages"
        n_files = 0
        for name in ([] if platform == "macos" else sorted(closure)):          # macOS: the runtime's libraries came with it
            n_files += copy_distribution(name, site)
        (out / "ffmpeg").mkdir()
        for e in exes:
            shutil.copy2(ffd / e, out / "ffmpeg" / e)
        shutil.copytree(kit / "ryagram", out / "ryagram", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for rel in node_add:
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(node_kit / rel, out / rel)
        shutil.copytree(kit / "recipes", out / "recipes", ignore=recipes_only)
        if (kit / "docs").is_dir():
            shutil.copytree(kit / "docs", out / "docs")
        shutil.copy2(kit / "KIT-MANIFEST.json", out / "ENGINE-MANIFEST.json")
        (out / "tools").mkdir()
        for t in tools_:
            shutil.copy2(app_repo / "tools" / t, out / "tools" / t)
        for d in pages_ + tuple(x for x in ALWAYS_PAGE_DIRS if (app_repo / "tools" / x).is_dir()):
            shutil.copytree(app_repo / "tools" / d, out / "tools" / d, ignore=shutil.ignore_patterns("fixture.js"))
        if serves_share and not all((out / "tools" / "maker-share" / f).is_file() for f in SHARE_FILES):
            raise Refused("The built app would serve the Share box without tools/maker-share/" + ", ".join(SHARE_FILES) + ". Nothing was kept.")
        (out / "models").mkdir()
        if model:
            shutil.copytree(model, out / "models" / model.name)
        if face_model:
            shutil.copy2(face_model, out / YUNET_FILE)
        (out / "work").mkdir()
        (out / "films").mkdir()
        word_builder = bool(getattr(a, "word_builder", False))
        signin = " ".join(x for x in (signin, support) if x)        # the support words ride in the same slot of the start file
        if platform == "macos":
            write_start_files_mac(out, has_model=bool(model), maker_extra=maker_extra, face_model=bool(face_model), signin=signin)
        else:
            write_start_files(out, has_model=bool(model), maker_extra=maker_extra, forge_bat=bool(getattr(a, "forge_bat", False)), word_builder=word_builder, face_model=bool(face_model), signin=signin,
                              for_setup=bool(getattr(a, "for_setup", False)), support_text=getattr(a, "support_contact", "") or "", help_url=check_help_url(getattr(a, "help_url", "") or ""))
        if word_builder:
            write_word_builder(out, app_repo)
        early = leak_scan(out, house=False)
        if early:
            raise Refused("The leak scan stopped the build:\n  " + "\n  ".join(early[:20]))
        neutralised = neutralise_internal_paths(out)
        clean_made_by(out, kit)
        notices = write_notices(a, out, ffd, site, exes[0])
        leaks = leak_scan(out)
        words = customer_words(out)
        if leaks:
            raise Refused("The leak scan stopped the build:\n  " + "\n  ".join(leaks[:20]))
        bpl = build_path_lines(out)
        if bpl:
            raise Refused("A build path is left in a file this bundle ships (file and line; fix it at its source):\n  " + "\n  ".join(bpl[:20]))
        amv_check = None
        if "maker-amv" in pages_:
            # WORKER 12-07: the AMV page needs the AMV code to load with THIS folder's Python (it ships numpy, no scipy). A Mac folder's Python cannot run on the PC
            # that builds it, so there the check is said as not run and is left to the Mac walk.
            if platform == "macos":
                amv_check = "not run: a Mac build's Python cannot run here; run tools/check_amv_bundle.py on the Mac"
            else:
                why = amv_import_problems(out, getattr(a, "amv_check_python", None))   # None = the bundle's own Python; tests whose python.exe is a stand-in name a real one
                if why:
                    raise Refused("The built app cannot make an AMV, which this app's AMV page needs: " + why[0])
                amv_check = "passed: the AMV code loads with the bundle's own Python"
        # the manifest: small files by hash (SHA256SUMS.txt), big files by size AND hash (the start check uses the size; --deep the hash)
        sums, large = {}, {}
        for p in list_files(out):
            rel = p.relative_to(out).as_posix()
            if rel in ("SHA256SUMS.txt", "BUNDLE-MANIFEST.json"):
                continue
            top = Path(rel).parts[0]
            if top in ("work", "films"):
                continue
            size = p.stat().st_size
            if size >= LARGE_BYTES or top in ("python", "ffmpeg", "models"):
                large[rel] = {"bytes": size, "sha256": sha256_file(p)}
            else:
                sums[rel] = sha256_file(p)
        manifest = {
            "schema": "ryagram.app-bundle/0", "built_at": time.strftime("%Y-%m-%d %H:%M"), "built_by": "tools/make_app_bundle.py",
            "app_head": heads["app"]["head"], "app_branch": heads["app"]["branch"], "engine_manifest": "ENGINE-MANIFEST.json (the kit's own record of the engine heads)",
            "python": sys.version.split()[0] if Path(a.python_home).resolve() == Path(sys.base_prefix).resolve() else "see python/",
            "libraries": closure, "ffmpeg_sha256": {e: large[f"ffmpeg/{e}"]["sha256"] for e in exes},
            **({"ffmpeg_source": ffmpeg_source} if ffmpeg_source else {}),
            "model": model.name if model else None, "face_model": ({"file": YUNET_FILE, "bytes": YUNET_BYTES, "sha256": YUNET_SHA256, "what": "YuNet face DETECTOR (MIT); finds faces, never says who"} if face_model else None), "large_files": large, "large_file_count": len(large), "app_file_count": len(sums),
            **({"platform": "macos", "signed": False} if platform == "macos" else {}),
            "downloads_made": 0, "note": "Nothing was downloaded to build this folder; every part was copied from this PC. verify_bundle.py checks it at every start.",
        }
        (out / "BUNDLE-MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
        sums["BUNDLE-MANIFEST.json"] = sha256_file(out / "BUNDLE-MANIFEST.json")
        pin_line = sums_pin_line(large, exes, ffmpeg_source)      # WORKER 12-05 row 12 (Mac), CC1 08:47 (every platform): the sums file says where the rest is pinned
        (out / "SHA256SUMS.txt").write_text("".join(f"{h}  {rel}\n" for rel, h in sorted(sums.items())) + pin_line, encoding="utf-8", newline="\n")
    except Exception:
        shutil.rmtree(out, ignore_errors=True)                      # a half-built folder is never left lying about
        raise
    result = {"out": str(out), "seconds": round(time.time() - t0, 1), "files_copied_from_libraries": n_files, "large_files": len(large), "bytes": sum(f.stat().st_size for f in list_files(out)), "notices": notices,
              "internal_paths_neutralised": neutralised, "customer_words": {w: {"files": len(f), "hits": sum(f.values()), "where": sorted(f, key=lambda r: -f[r])[:8]} for w, f in words.items()},
              "tools_shipped": len(tools_), "page_folders_shipped": list(pages_), **({"amv_import_check": amv_check} if amv_check else {})}
    if a.zip:
        zp = out.with_name(out.name + ".zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in list_files(out):
                if platform == "macos":
                    mac_launcher.add_to_zip(z, p, Path(out.name) / p.relative_to(out))      # the start files, Python and ffmpeg keep their run permission
                else:
                    z.write(p, Path(out.name) / p.relative_to(out))
        result.update(zip=str(zp), zip_name=zp.name, zip_bytes=zp.stat().st_size, zip_sha256=sha256_file(zp))
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--kit", required=True)
    ap.add_argument("--ffmpeg-dir", required=True)
    ap.add_argument("--python-home", default=sys.base_prefix)
    ap.add_argument("--model-dir")
    ap.add_argument("--face-model", default="", help="the YuNet face-finder file (pinned by name, size and SHA-256; any other file is refused)")
    ap.add_argument("--model-licences", default="", help="the folder with the licence record of bundled model files (default: tools/model-licences in the app repo)")
    ap.add_argument("--app-repo", default=str(HERE.parent))
    ap.add_argument("--libraries", nargs="*", default=["faster-whisper"], help="the libraries to copy, with everything they need (default: faster-whisper)")
    ap.add_argument("--zip", action="store_true")
    ap.add_argument("--public", action="store_true", help="a build that will be offered for download by anyone: refused unless ffmpeg's licence and README are present, a source-request contact is given (--notices-contact) and every library carries a licence text")
    ap.add_argument("--licence-supplements", default="", help="a folder of licence texts (<package name>.txt) for packages that ship none; a person puts each project's own text there")
    ap.add_argument("--notices-contact", default="", help="where a person can ask for the source of the GPL parts (wording is Ryan's and the attorney's)")
    ap.add_argument("--ffmpeg-license", default="", help="the ffmpeg build's licence text (default: LICENSE next to its bin folder)")
    ap.add_argument("--ffmpeg-source-sha256", action="append", default=[], metavar="NAME=SHA256",
                    help="the SIGNED download each ffmpeg program came from and its sha256 (e.g. ffmpeg-9.1.zip=<64 hex>), recorded in the manifest and named in a Mac sums file; repeat per file")
    ap.add_argument("--ffmpeg-readme", default="", help="the ffmpeg build's README (default: README.txt next to its bin folder)")
    ap.add_argument("--forge-bat", action="store_true", help="also write the second start file, which starts the song page WITH --song-forge (words built from the person's own sounds); the normal start file never passes it")
    ap.add_argument("--word-builder", action="store_true", help="put the word-builder add-on INSIDE the folder (one zip): Get word builder.bat at the root, tools\\get_word_builder.py; the 378 MB model is still fetched later, on a YES, by that file")
    ap.add_argument("--help-url", default="", help="the https address of the website's Help page, named in START-HERE of a setup build (Ryan 11-29: no email address is hard-coded; the domain will change)")
    ap.add_argument("--support-contact", default="", help="who a customer contacts when something goes wrong, shown by the app (plain characters; "
                                                       "default: the person or company that gave you this app)")
    ap.add_argument("--maker-extra", default="", help="page switches the start file turns on unless the tester sets MAKER_EXTRA himself; only --song --song-forge --edit are allowed (for example \"--song --song-forge\")")
    ap.add_argument("--signin-site", default="", help="tester builds: the Ryagram node address (https://<project>.supabase.co/functions/v1/node) the start file passes as --site, so the app shows its Sign in card; off unless given")
    ap.add_argument("--signin-approval-host", action="append", default=[], help="with --signin-site: the host the site sends the person to for approving this computer (repeat for more), for example ryagram.com. Not given = ryagram.com and uselai.com, both")
    ap.add_argument("--node-auto", action="store_true", help="tester builds, needs --signin-site: the start file passes --node-auto, so the app writes its own site-film settings at first start (tools/node_settings.py) and a signed-in PC that is ready can make its own films; off unless given")
    ap.add_argument("--node-allow-c", action="store_true", help="with --node-auto, ONLY with Ryan's word: a tester who has just a C: drive may run the app from there (the app's own folder only; everything else on C: stays refused); off unless given")
    ap.add_argument("--node-job-kit", default="", help="the engine's node-job closure folder (python tools/export_render_kit.py --node-job --out <folder>): its ryagram/worker modules are merged into the bundle; anything else in it is refused")
    ap.add_argument("--for-setup", action="store_true", help="the folder will be wrapped by the Windows setup (tools/make_app_installer.py): START-HERE.txt is then written for an installed copy (no zip, films where the person chose in the setup); every other file is the same")
    ap.add_argument("--allow-any-drive", action="store_true", help="tests only")
    ap.add_argument("--platform", choices=PLATFORMS, default="windows", help="the computer the folder is FOR (default windows). macos: an unsigned TEST build, run by a macOS Python on a Mac build runner")
    a = ap.parse_args(argv)
    try:
        r = build(a)
    except Refused as e:
        print("REFUSED: " + str(e))
        return 2
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
