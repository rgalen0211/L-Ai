"""The song page's side of the desktop maker (NEXT-CONNECT 111b; contract: docs/maker-song-host-contract.md, WEB's screens in tools/maker-song/).

Off unless the maker is started with --song. The routes (all behind the maker's token, 127.0.0.1 only, nothing leaves this computer):

    GET  /song.js, /song-model.js, /song.css             the song board, mounted inside the compilation page (FACES 12-07: the old /song page is retired; desktop_maker answers /song with a redirect to song mode)
    GET  /api/song                                       the saved song plan (song.json in the films folder) or null
    POST /api/song                                       save the page's plan (validated again here; names only, never a path)
    POST /api/song/videos | /track | /guide              the operating system's file dialog; only NAMES go back to the page
    POST /api/song/build                                 plan the song with ENGINE's own `plan --json` (no film is written); answers with the plan the screens read
    POST /api/song/hear                                  the person's own take of a word, or a line's takes on their beats (not stretched, no music); null when it cannot
    GET  /api/song/audio?id=                             the sound that hear named (needs the token header)
    POST /api/song/render                                the film: ENGINE's `build --approve-plan <the id of the plan the person looked at>`; one at a time

A song film is built only for a plan that was made here and looked at: render checks that the plan on the screen is the plan the engine made (same words, same clips) and passes ITS id to the
engine, which refuses a changed plan again. There is no batch path and nothing is published. Stdlib only; ENGINE's code runs in its own process, as it does for the main page.
Words built from sounds (item 112) are OFF unless the maker is started with --song-forge, and then only when the engine has the alignment model: the engine says so in a plain sentence and never
downloads anything itself."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

import ryagram_folder_pick as FP                 # FACES 12-07: the one folder dialog
import ryagram_words_cache as WC                  # FACES 12-07: where the saved-words folder is (never C:), and the environment of each engine run
import ryagram_held as HELD                      # WORKER 12-06: saved files wait while Windows holds them (the n1g2 song build)
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
PAGE_DIR = HERE / "maker-song"
ASSETS = {"/song.js": ("song.js", "text/javascript; charset=utf-8"), "/song-model.js": ("song-model.js", "text/javascript; charset=utf-8"),
          "/song.css": ("song.css", "text/css; charset=utf-8")}
SONG_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'none'")
VIDEO_EXTS = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v")
AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".opus")
SCHEMA = "ryagram.song-plan/0"
MAX_VIDEOS = 300
MAX_LISTED = 5000                 # names the page may list (folders count each used video)
MAX_LINES = 64
MAX_WORDS_LINE = 40
MAX_PLAN_BYTES = 400_000
STATUSES = ("whole", "syllables", "phonemes", "gap")
HELD_MAX_S = 600                                           # the most a held note's last picture may be held (ENGINE 12-07)
KEEP_AUDIO = 40
NONE_SAID = "None of your words are in your videos. Choose other videos or change the words."
_PATHISH = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|(?:^|[\s\"'(])/(?:[\w.-]+/)+[\w.-]+)")
_EXT = r"(?:mp4|mkv|mov|avi|webm|m4v|mp3|wav|m4a|flac|ogg|aac|opus|json|txt)"
_QUOTED = re.compile(r"(['\"])(?:[A-Za-z]:[\\/]|\\\\|/)[^'\"\r\n]*\1")     # WORKER 12-06: a quoted path is ONE file, spaces and all ("a file filesa file" before)
_WINPATH = re.compile(r"[A-Za-z]:[\\/][^'\"\r\n]*?\." + _EXT + r"\b(?:\.[\w-]+)*|[A-Za-z]:[\\/][^\s'\"]*|\\\\[^\s'\"]+", re.I)   # a drive path up to its extension (and a temp suffix after it), else up to a space or quote; or a share
_POSPATH = re.compile(r"(?:(?<=^)|(?<=[\s\"'(]))/(?:[\w .-]+/)+[\w.-]+")
_dm = None                                                       # the desktop_maker module that serves this (set by attach)


class Problem(ValueError):
    """A sentence for the person (the maker turns it into a 400 with {"error": sentence})."""


def attach(dm) -> None:
    """Called by the maker with its own module (it runs as a script, so importing it again would make a second copy with its own STATE)."""
    global _dm
    _dm = dm
    dm.STATE.setdefault("song", {"videos": {}, "folders": {}, "track": None, "guide": None, "plan": None, "audio": {}, "busy": False, "files": None})


def S() -> dict:
    return _dm.STATE["song"]


def on() -> bool:
    return bool(_dm and _dm.STATE.get("song_on"))


# ----------------------------------------------------------------------------------------------------- words in plain sentences
def plain(text: str, kind: str) -> str:
    """The sentence for the person from what the engine said (rc 2 and the others). Never a path, a slot id or a command-line flag."""
    t = (text or "").strip()
    if HELD.held_words(t):                                 # WORKER 12-06: a file Windows held (often antivirus), from this engine or an older one: plain words, no error text
        return HELD.HELD_WORDS
    t = re.sub(r"^(refused|cannot build|blocked|error):\s*", "", t, flags=re.I)
    low = t.lower()
    if "has no file" in low:
        return "Choose your song." if "music" in low else "Choose at least one video."
    if "takes video files" in low:
        return "One of those files is not a video. Choose videos in the videos step."
    if "not a sound file" in low:
        return "That is not a sound file. Choose your song as mp3, wav, m4a, flac or ogg."
    if "takes exactly one file" in low:
        return "Choose one song."
    if "used whole" in low:
        return "A song is used whole."
    if "has no words to place" in low:
        return "Paste your words first."
    if low.startswith("no words could be heard in the vocal") or low.startswith("almost none of your words"):
        return t.split("\n")[0][:300]
    if "plan changed" in low or "changed since you looked" in low:
        return "The plan changed since you looked at it (different files, words or settings). Press Plan again, look at it, then press Make my film."
    if "only from a plan you have looked at" in low:
        return "Plan your song and look at it first, then press Make my film."
    if "rubberband" in low:
        return "This computer cannot do this yet."
    if "could not be read" in low:
        return "A file could not be read. Check that it still opens in another program."
    if "could not be made" in low or "could not be cut" in low or "could not be joined" in low or "could not be put together" in low:
        return "The film could not be made. Nothing was kept."
    if kind == "network":
        return "Blocked: the build tried to use the network, which it must not. Nothing was kept."
    t = _POSPATH.sub("a file", _WINPATH.sub("a file", _QUOTED.sub(lambda m: m.group(1) + "a file" + m.group(1), t)))
    t = re.sub(r"--[a-z-]+(?:[ =]\S+)?", "", t)
    t = " ".join(t.split())
    return (t[:240] or "Something unexpected went wrong. Nothing was kept as a film.")


# ----------------------------------------------------------------------------------------------------- files
def _ffmpeg() -> str:
    import shutil
    exe = shutil.which("ffmpeg")
    if not exe:
        raise Problem("ffmpeg is not on this computer's PATH, and the song is cut with it.")
    return exe


def audio_seconds(path: Path) -> float:
    """The length of a sound file, from ffmpeg's own report; Problem when it is not a sound this computer can read."""
    r = subprocess.run([_ffmpeg(), "-hide_banner", "-nostdin", "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    if not m or "Audio:" not in r.stderr:
        raise Problem("That file is not a sound this computer can read. Choose your song as mp3, wav, m4a, flac or ogg.")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def pick_audio_file() -> str | None:
    """The operating system's own file dialog for one sound file (own process: tkinter must own its thread). The check replaces only this function."""
    code = ("import tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "ft = [('Sound files', '*.mp3 *.wav *.m4a *.flac *.ogg *.aac *.opus')]\n"
            "res = filedialog.askopenfilename(title='Choose a sound file', filetypes=ft)\nimport json; print(json.dumps(res or ''))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]) or None
    except Exception:  # noqa: BLE001
        return None


def safe_name(name) -> bool:
    return isinstance(name, str) and 0 < len(name) <= 200 and not re.search(r"[\\/:\x00-\x1f]", name) and name not in (".", "..")


def safe_rel(name) -> bool:
    """A video name as the page keeps it: a bare file name, or a FOLDER-RELATIVE one (my-clips/Season 2/a.mp4). Never a drive, a leading slash, a backslash or '..'."""
    if not isinstance(name, str) or not 0 < len(name) <= 400 or re.search(r"[\\:\x00-\x1f]", name) or name.startswith("/"):
        return False
    return all(seg not in ("", ".", "..") for seg in name.split("/"))


def pick_folder_dialog() -> str | None:
    """The operating system's own dialog for ONE folder of videos (tools/ryagram_folder_pick.py makes it; with the Folder box empty it takes the folder that is open). None for a cancel; FP.NothingChosen when nothing usable came back. The check replaces only this function."""
    return FP.pick_folder("Choose a folder of videos")


def pick_folder() -> dict:
    """ONE folder of the person's videos. The engine's own rules say which videos in it are used (any depth, a fixed order, at most its cap), so what the page lists is what the film uses. The
    answer holds the folder's NAME and FOLDER-RELATIVE video names, never a path."""
    try:
        got = pick_folder_dialog()
    except FP.NothingChosen as e:
        raise Problem(str(e)) from None
    if not got:
        return {}
    folder = Path(got)
    E = _dm.STATE["E"]
    if not folder.is_dir():
        raise Problem("That is not a folder.")
    if not hasattr(E, "expand_folder"):
        raise Problem("This copy of Ryagram cannot read a whole folder yet. Choose the videos one by one.")
    try:
        binds, info = E.expand_folder("footage-1", folder)
    except E.Refused as e:
        raise Problem(plain(str(e), "other")) from None
    have = S()["folders"].get(folder.name)
    if have is not None and have != folder:
        raise Problem(f"A different folder is already called {folder.name}. Rename one of them, then choose it again.")
    _dm.remember_dirs([folder / "x"])
    S()["folders"][folder.name] = folder
    S().setdefault("seen", {})[folder.name] = FP.folder_state(folder, binds, info)      # what it held when chosen: Plan and Build say what changed since
    out = []
    for b in binds:
        rel = folder.name + "/" + b.path.relative_to(folder.resolve()).as_posix()
        S()["videos"][rel] = b.path
        S().setdefault("bare", {}).setdefault(b.path.name, b.path)
        out.append({"file_name": rel})
    return {"folder": {"name": folder.name, "found": info["found"], "used": info["used"]}, "videos": out}


def pick_videos() -> dict:
    got = _dm.pick_files(True)
    _dm.remember_dirs(got)
    out = []
    for p in got:
        path = Path(p)
        if path.suffix.lower() not in VIDEO_EXTS or not path.is_file():
            raise Problem(f"{path.name} is not a video this program reads (mp4, mkv, mov, avi, webm or m4v).")
        have = S()["videos"].get(path.name)
        if have is not None and have != path:
            raise Problem(f"A different video is already called {path.name}. Rename one of them, then choose it again.")
        if len(S()["videos"]) >= MAX_VIDEOS and path.name not in S()["videos"]:
            raise Problem(f"A song film uses at most {MAX_VIDEOS} videos.")
        S()["videos"][path.name] = path
        S().setdefault("bare", {}).setdefault(path.name, path)
        out.append({"file_name": path.name})
    return {"videos": out}


def pick_sound(kind: str) -> dict:
    got = pick_audio_file()
    if not got:
        return {}                                                # the dialog was closed: nothing chosen, nothing said
    path = Path(got)
    if path.suffix.lower() not in AUDIO_EXTS or not path.is_file():
        raise Problem("That is not a sound file. Choose your song as mp3, wav, m4a, flac or ogg.")
    secs = audio_seconds(path)
    S()[kind] = path
    _dm.remember_dirs([path])
    return {"track": {"file_name": path.name, "seconds": round(secs, 3)}} if kind == "track" else {"guide": {"file_name": path.name}}


# ----------------------------------------------------------------------------------------------------- the saved plan
def _walk_strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _walk_strings(k)
            yield from _walk_strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _walk_strings(v)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate_plan(plan) -> dict:
    """The page's plan, checked again here before it is written: the right schema, names and never paths, words in order, a built word is ONE person's pieces. Returns the plan."""
    if not isinstance(plan, dict) or plan.get("schema") != SCHEMA:
        raise Problem("That is not a song plan this program wrote.")
    if len(json.dumps(plan)) > MAX_PLAN_BYTES:
        raise Problem("That song plan is too large to save.")
    for s in _walk_strings(plan):
        if _PATHISH.search(s) and len(s) < 300 and not s.startswith("http"):
            raise Problem("A song plan holds file names only, never a place on this computer.")
    track, cast, lines = plan.get("track"), plan.get("cast"), plan.get("lines")
    if not isinstance(track, dict) or not safe_name(track.get("file_name")) or not _num(track.get("seconds")) or track["seconds"] <= 0:
        raise Problem("The song plan has no music.")
    if plan.get("guide") is not None and not (isinstance(plan["guide"], dict) and safe_name(plan["guide"].get("file_name"))):
        raise Problem("The singing track in the song plan is not valid.")
    if not isinstance(cast, list) or not isinstance(lines, list) or not lines or len(lines) > MAX_LINES:
        raise Problem("The song plan has no lines, or too many.")
    ids = set()
    for c in cast:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,60}", c["id"]):
            raise Problem("A voice in the song plan is not valid.")
        ids.add(c["id"])
    for li, line in enumerate(lines, 1):
        if not isinstance(line, dict) or not isinstance(line.get("text"), str) or not isinstance(line.get("words"), list) or not line["words"]:
            raise Problem(f"Line {li} of the song plan has no words.")
        last = -1.0
        for w in line["words"]:
            if not isinstance(w, dict) or not isinstance(w.get("w"), str) or not w["w"].strip() or len(w["w"]) > 60:
                raise Problem(f"A word in line {li} is not valid.")
            if not (_num(w.get("beat_s")) and _num(w.get("end_s")) and w["beat_s"] >= 0 and w["end_s"] > w["beat_s"] and w["end_s"] <= track["seconds"] + 0.5):
                raise Problem(f"The word “{w['w']}” has a beat outside the music.")
            if w["beat_s"] < last - 1e-9:
                raise Problem(f"The words of line {li} are not in order.")
            last = w["beat_s"]
            if w.get("status") not in STATUSES:
                raise Problem(f"The word “{w['w']}” must be said as it is, built from sounds, or a gap.")
            if w["status"] == "gap":
                continue
            if w.get("speaker_id") not in ids or not safe_name(w.get("file_name")):
                raise Problem(f"The word “{w['w']}” must name its voice and its video by name only.")
            if not (_num(w.get("src_s")) and _num(w.get("src_e")) and w["src_e"] > w["src_s"] >= 0 and _num(w.get("stretch")) and 0 < w["stretch"]):
                raise Problem(f"The word “{w['w']}” has a source time or a stretch that is not valid.")
            # WORKER 12-07 (a slow-song walk; ENGINE engine-heldnote-1207): a long note on a short clip is slowed to the limit and its last
            # picture held for held_s seconds (0 to 600). The stretch has no top here: the page has already shown an older engine's long one as held.
            if w.get("held_s") is not None and not (_num(w["held_s"]) and 0 <= w["held_s"] <= HELD_MAX_S):
                raise Problem(f"The word \"{w['w']}\" holds its last picture for a time that is not valid.")
            if w["status"] != "whole":
                pcs = w.get("pieces")
                if not isinstance(pcs, list) or len(pcs) < 2:
                    raise Problem(f"The word “{w['w']}” is built from sounds, so it needs its pieces.")
                if any(not isinstance(p, dict) or p.get("speaker_id") != w["speaker_id"] for p in pcs):
                    raise Problem(f"The word “{w['w']}” mixes two people. A word is built from one person's sounds only.")
    return plan


def song_json() -> Path:
    return _dm.STATE["out"] / "song.json"


def load() -> dict:
    f = song_json()
    if not f.is_file():
        return {"plan": None}
    try:
        return {"plan": validate_plan(json.loads(f.read_text(encoding="utf-8")))}
    except (OSError, ValueError):
        return {"plan": None}


def save(body: dict) -> dict:
    plan = validate_plan(body.get("plan"))
    f = song_json()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + f".{os.getpid()}.{threading.get_ident()}.tmp")      # WORKER 12-06: a temp file of its own, so two saves at once never share one
    tmp.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    try:
        HELD.replace(tmp, f)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    return {"saved": True}


# ----------------------------------------------------------------------------------------------------- the engine
def _speed_cap(req: dict | None):
    """The page's optional 'max speed-up' (ENGINE 52's song key speed_cap): None when it was not asked for, else a number from 1 to 6. Anything else is refused in the person's words, never passed on."""
    if req is None or req.get("speed_cap") is None:
        return None
    v = req["speed_cap"]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not (1 <= v <= 6):
        raise Problem("The most a word may be sped up must be a number from 1 to 6.")
    return float(v)


def _recipe(lines: list[str], has_guide: bool, speed_cap: float | None = None) -> dict:
    """The song recipe for these words: one slot of videos, the song, and the singing on its own when there is one. The settings are the engine's plain defaults (a clip at least 0.3 s, the
    picture holds 0.5 s, the music 6 dB under the voices, a word stretched at most 3x or squeezed to 0.5x). The engine checks it again with its own closed schema."""
    slots = [{"id": "footage-1", "label": "Your videos", "accepts": "video", "multiple": True}, {"id": "music", "label": "Your song", "accepts": "audio", "multiple": False}]
    song = {"lines": list(lines), "music_slot": "music", "min_clip_s": 0.3, "burst_s": 0.5, "music_db": -6, "min_stretch": 0.5, "max_stretch": 3.0}
    if speed_cap is not None:
        song["speed_cap"] = speed_cap                      # ENGINE 52: prefer a take that needs no more than this speed-up; unset leaves the recipe exactly as it was
    if has_guide:
        slots.append({"id": "guide", "label": "The singing on its own", "accepts": "audio", "multiple": False})
        song["guide_slot"] = "guide"
    rec = {"schema": "ryagram.recipe/0", "name": "Sing a line to your music", "slots": slots, "find": {"op": "song", "text": " ".join(lines), "unit": "words", "slots": ["footage-1"]},
           "select": {"min_length": 1, "max_length": 1, "min_seconds": 0.1, "max_seconds": 2.0}, "arrange": {"order": "text", "join": "cut", "crossfade_ms": 0},
           "effects": {"padding": {"lead_ms": 60, "trail_ms": 80}}, "render": {"preset": "720p30", "crf": 23}, "song": song}
    try:
        _dm.STATE["R"].validate_recipe(rec)
    except Exception:  # noqa: BLE001
        if speed_cap is not None:
            raise Problem("This copy of Ryagram does not know the speed limit yet. Leave it blank, or update Ryagram.") from None
        raise Problem("This copy of Ryagram cannot make song films yet.") from None
    return rec


def _door_problems() -> list[str]:
    dm = _dm
    out = []
    model = dm.default_model()
    if model not in dm.offered_models():
        out.append("Pick one of the choices in the listening list on the main page first.")
    mroot = os.environ.get("RYAGRAM_MODEL_DIR")
    if model in dm.offered_models() and mroot and model not in dm.models_present(mroot):
        out.append(dm.missing_model_sentence(model))
    if dm.faster_whisper_missing():
        out.append('The speech add-on is not installed on this PC. Type this in a PowerShell window, then press Plan again:  python -m pip install faster-whisper "av<19"')
    return out


def _rescan(fname: str, folder: Path):
    """FACES 12-07 (Ryan's n1g3 walk: a 6th file was added and the page still said 5): a chosen folder is read AGAIN with the engine's own expand_folder (the call the picker makes) every time Plan or Build starts,
    so what is used is what is there now. None when it holds what it held when it was chosen; else {name, found, used, note, videos} for the page. A folder that is empty now is refused in the engine's words."""
    E = _dm.STATE["E"]
    if not hasattr(E, "expand_folder"):
        return None
    try:
        binds, info = E.expand_folder("footage-1", folder)
    except E.Refused as e:
        raise Problem(plain(str(e), "other")) from None
    now = FP.folder_state(folder, binds, info)
    root, names = folder.resolve(), []
    for b in binds:
        rel = fname + "/" + b.path.relative_to(root).as_posix()
        S()["videos"][rel] = b.path
        S().setdefault("bare", {}).setdefault(b.path.name, b.path)
        names.append({"file_name": rel})
    note = FP.rescan_note(fname, S().setdefault("seen", {}).get(fname), now)
    return {"name": fname, "found": now["found"], "used": now["used"], "note": note, "videos": names} if note else None


def _in_live_folder(name: str) -> bool:
    """A folder-relative video name whose folder is chosen here and still a folder (a whole folder that is gone keeps the old refusal)."""
    f = S()["folders"].get(name.split("/", 1)[0]) if "/" in name else None
    return f is not None and f.is_dir()


def _check_request(req: dict, notes: list | None = None):
    """(lines, [video paths], track path, guide path or None) from the page's build request; a Problem names what is wrong in the person's words."""
    lines = req.get("lines")
    if not isinstance(lines, list) or not lines or not all(isinstance(x, str) for x in lines):
        raise Problem("Paste your words first.")
    lines = [" ".join(x.split()) for x in lines if " ".join(x.split())]
    if not lines or len(lines) > MAX_LINES or any(len(x.split()) > MAX_WORDS_LINE for x in lines):
        raise Problem(f"Use between 1 and {MAX_LINES} lines of at most {MAX_WORDS_LINE} words.")
    vids = req.get("videos")
    if not isinstance(vids, list) or not vids:
        raise Problem("Choose at least one video.")
    if len(vids) > MAX_LISTED:
        raise Problem(f"That is too many videos for one song. Choose fewer folders.")
    paths, seen, in_folder = [], set(), set()
    for v in vids:
        name = v.get("file_name") if isinstance(v, dict) else None
        if not safe_rel(name) or name in seen:
            raise Problem("The list of videos is not valid. Choose them again.")
        seen.add(name)
        p = S()["videos"].get(name)
        if p is None or (not p.is_file() and not _in_live_folder(name)):      # a video of a chosen folder that is still there but is gone itself is said by the rescan below, not refused
            raise Problem(f"{name} is no longer where it was. Choose your videos again.")
        if "/" in name:
            in_folder.add(name.split("/", 1)[0])
        else:
            paths.append(p)                                 # a video chosen on its own
    asked = req.get("folders") or []
    if not isinstance(asked, list) or len(asked) > 50:
        raise Problem("The list of folders is not valid. Choose them again.")
    for f in asked:
        fname = f.get("name") if isinstance(f, dict) else None
        folder = S()["folders"].get(fname) if isinstance(fname, str) else None
        if folder is None or not folder.is_dir():
            raise Problem(f"The folder {fname if isinstance(fname, str) and safe_name(fname) else 'you chose'} is no longer where it was. Choose it again.")
        in_folder.add(fname)
    for fname in sorted(in_folder):
        folder = S()["folders"].get(fname)
        if folder is None or not folder.is_dir():
            raise Problem("A video is listed from a folder that is not chosen here. Choose the folder again.")
        changed = _rescan(fname, folder)
        if changed and notes is not None:
            notes.append(changed)
        paths.append(folder)                                # the engine reads the whole folder, in its own fixed order, up to its cap
    tr = req.get("track")
    track = S().get("track")
    if not isinstance(tr, dict) or track is None or tr.get("file_name") != track.name or not track.is_file():
        raise Problem("Choose your music first.")
    g = req.get("guide")
    guide = None
    if g is not None:
        guide = S().get("guide")
        if not isinstance(g, dict) or guide is None or g.get("file_name") != guide.name or not guide.is_file():
            raise Problem("Choose the singing track again.")
    return lines, paths, track, guide


def _run(args: list[str], what: str) -> tuple[int, str, str]:
    room = _dm.clip_room_problem()                  # NEXT-WORKER 76: a site film on the graphics card and too little room for both
    if room:
        raise Problem(room)
    env = WC.child_env(_dm.STATE["engine"], _dm.STATE.get("work"))      # FACES 12-07: the one saved-words folder for every engine run
    proc = subprocess.Popen([sys.executable, "-m", "ryagram.local"] + args, cwd=str(_dm.STATE["engine"]), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", **_dm._plat().popen_group_kwargs())
    S()["proc"] = proc
    try:
        out, err = proc.communicate()
    finally:
        S()["proc"] = None
    return proc.returncode, out, err


def _claim() -> None:
    with _dm.LOCK:
        job = _dm.STATE.get("job")
        if (job and job["proc"].poll() is None) or S()["busy"] or _dm._amv_running():
            raise Problem("Something is already running here. Wait for it to finish.")
        S()["busy"] = True


def _release() -> None:
    S()["busy"] = False


def _forge(req: dict | None = None) -> bool:
    """Words built from sounds: only when the maker was started with --song-forge AND the page asks for them (Build asks; 'Make it without the words built from sounds' does not)."""
    asked = True if req is None or "forge" not in req else req.get("forge") is True
    return bool(_dm.STATE.get("song_forge")) and asked


def build(req: dict) -> dict:
    notes: list = []
    lines, vids, track, guide = _check_request(req, notes)
    want_id = req.get("plan_id")
    if want_id is not None and not (isinstance(want_id, str) and re.fullmatch(r"[0-9a-f]{16}", want_id)):
        raise Problem("The plan on the screen is not valid. Press Plan again.")
    forge = _forge(req)
    cap = _speed_cap(req)
    problems = _door_problems()
    if problems:
        raise Problem("Fix this first: " + " ".join(problems[:2]))
    _claim()
    try:
        key = hashlib.sha1(json.dumps([lines, [str(p) for p in vids], str(track), str(guide) if guide else None, forge] + ([cap] if cap is not None else [])).encode("utf-8")).hexdigest()[:10]
        work = _dm.STATE["work"] / "song" / key
        work.mkdir(parents=True, exist_ok=True)
        rf = work / "song-recipe.json"
        rf.write_text(json.dumps(_recipe(lines, guide is not None, cap), indent=1), encoding="utf-8")
        args = ["plan", str(rf), "--work-dir", str(work / "w"), "--model", _dm.default_model(), "--json"] + sum([["--bind", f"footage-1={p}"] for p in vids], [])
        args += ["--bind", f"music={track}"] + (["--bind", f"guide={guide}"] if guide else []) + (["--forge"] if forge else [])
        rc, out, err = _run(args, "plan")
        if rc not in (0, 3):
            raise Problem(plain(err.strip().splitlines()[-1] if err.strip() else "", "network" if rc == 4 else "other"))
        try:
            ans = json.loads(out)
        except ValueError:
            raise Problem("The engine did not give a plan. Nothing was kept.") from None
        if rc == 3 or not ans.get("ok"):
            raise Problem(NONE_SAID)
        view = ans.get("view")
        if not view:
            raise Problem("This copy of Ryagram cannot make song films yet.")
        if want_id is not None and ans.get("plan_id") != want_id:
            raise Problem("The plan changed since you looked at it (different files, words or settings). Press Plan again, look at it, then press Make my film.")
        S().update(plan=ans, key=key, work=work, recipe=rf, binds=[(p, "footage-1") for p in vids], built_music=track, built_guide=guide, forge=forge)
        out = {"plan": view, "refreshed": notes} if notes else {"plan": view}
        heard = WC.heard_notes(ans)                      # FACES 12-07: videos the engine says it already heard; an optional field, none = nothing shown
        if heard:
            out["heard"] = heard
        return out
    finally:
        _release()


# ----------------------------------------------------------------------------------------------------- hearing
def _remember_audio(path: Path) -> str:
    aid = secrets.token_hex(8)
    a = S()["audio"]
    a[aid] = path
    while len(a) > KEEP_AUDIO:
        old = next(iter(a))
        a.pop(old).unlink(missing_ok=True)
    return aid


def _rows_of(ans: dict, n: int) -> list[dict]:
    return [r for r in ans["rows"] if r["line"] == n]


# What the person is told when a preview cannot play: one plain sentence each, never a path. (For the owner's yes.)
PREVIEW_CANNOT_WORDS = "This video cannot be played for a preview here; Make the film uses the real audio."
PREVIEW_NO_PLAN_WORDS = "Plan the song first, then press Hear again."
PREVIEW_NO_CLIP_WORDS = "No clip says this word, so there is nothing to hear."
PREVIEW_NO_LINE_WORDS = "No word of this line has a clip, so there is nothing to hear."
PREVIEW_MOVED_WORDS = "A video for this preview is no longer where it was. Choose your videos again."
PREVIEW_OTHER_TAKES_WORDS = "Other takes cannot be heard here yet."


def _why(sentence: str) -> dict:
    return {"why": sentence}


def _clip_path(clip) -> Path | None:
    p = S()["videos"].get(clip) or S().get("bare", {}).get(clip)      # a video found through a folder is kept under its folder-relative name AND its own file name (the engine names a clip by the file name)
    return p if p is not None and p.is_file() else None


def hear(req: dict) -> dict | None:
    """{"url": ...} for a sound; {"why": one plain sentence} when it cannot be made; None only for a request that is not valid at all."""
    kind, n, i = req.get("kind"), req.get("n"), req.get("i")
    if kind not in ("word", "line", "alt") or not isinstance(n, int) or isinstance(n, bool) or n < 1:
        return None
    ans = S().get("plan")
    if not ans:
        return _why(PREVIEW_NO_PLAN_WORDS)
    if kind == "alt":
        return _why(PREVIEW_OTHER_TAKES_WORDS)
    rows = _rows_of(ans, n)
    if not rows:
        return None
    hdir = S()["work"] / "hear"
    hdir.mkdir(parents=True, exist_ok=True)
    out = hdir / (secrets.token_hex(6) + ".wav")
    ff = _ffmpeg()
    if kind == "word":
        if not isinstance(i, int) or isinstance(i, bool) or not 0 <= i < len(rows):
            return None
        r = rows[i]
        if r["state"] != "placed":
            return _why(PREVIEW_NO_CLIP_WORDS)
        if r.get("preview") and ans.get("preview_dir"):
            src = Path(ans["preview_dir"]) / Path(r["preview"]).name
            if src.is_file():
                import shutil
                shutil.copyfile(src, out)
                return {"url": "/api/song/audio?id=" + _remember_audio(out)}
        path = _clip_path(r["clip"])
        if path is None:
            return _why(PREVIEW_MOVED_WORDS)
        a, b = max(0, r["src_start_ms"] - 20) / 1000.0, (r["src_end_ms"] + 20) / 1000.0
        cmd = [ff, "-v", "error", "-nostdin", "-y", "-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(path), "-vn", "-ac", "2", "-ar", "44100", str(out)]
    else:
        placed = [r for r in rows if r["state"] == "placed"]
        if not placed:
            return _why(PREVIEW_NO_LINE_WORDS)
        t0 = rows[0]["sung_start_ms"]
        cmd = [ff, "-v", "error", "-nostdin", "-y"]
        chains, labels = [], []
        for k, r in enumerate(placed):
            path = _clip_path(r["clip"])
            if path is None:
                return _why(PREVIEW_MOVED_WORDS)
            a, b = max(0, r["src_start_ms"] - 20) / 1000.0, (r["src_end_ms"] + 20) / 1000.0
            cmd += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(path)]
            delay = max(0, r["sung_start_ms"] - t0)
            chains.append(f"[{k}:a]aformat=sample_rates=44100:channel_layouts=stereo,adelay={delay}|{delay}[a{k}]")
            labels.append(f"[a{k}]")
        graph = ";".join(chains) + ";" + "".join(labels) + f"amix=inputs={len(placed)}:normalize=0:dropout_transition=0,alimiter=limit=0.95[o]"
        cmd += ["-filter_complex", graph, "-map", "[o]", "-ac", "2", "-ar", "44100", str(out)]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=300)
        bad = bool(p.returncode)
    except (subprocess.TimeoutExpired, OSError):
        bad = True                                                  # not logged: the activity log takes only its fixed fields, and ffmpeg's own text holds a file name
    if bad or not out.is_file() or out.stat().st_size < 100:
        out.unlink(missing_ok=True)
        return _why(PREVIEW_CANNOT_WORDS)
    return {"url": "/api/song/audio?id=" + _remember_audio(out)}


def audio_file(query: str) -> Path | None:
    aid = (parse_qs(query).get("id") or [""])[0]
    p = S()["audio"].get(aid)
    return p if p is not None and p.is_file() else None


# ----------------------------------------------------------------------------------------------------- the film
def _same_plan(page: dict, view: dict) -> bool:
    """The plan on the screen is the plan the engine made: the same words, each said by the same clip at the same seconds, the same gaps. (The screens add nothing the build could not do.)"""
    def sig(p):
        return [[(w["w"], w["status"], w.get("file_name"), w.get("src_s"), w.get("src_e")) for w in ln["words"] if not w.get("quiet")] for ln in p["lines"]]
    return sig(page) == sig(view)                               # the page's own plan has no id (its model keeps only what it shows); the engine's id is the one passed on


def render(body: dict) -> dict:
    if _dm.blur_refusal():
        raise Problem(_dm.blur_refusal())
    ans = S().get("plan")
    plan = validate_plan(body.get("plan"))
    if not ans:
        raise Problem("Plan your song and look at it first, then press Make my film.")
    if any(w.get("quiet") and w["status"] != "gap" for ln in plan["lines"] for w in ln["words"]):
        raise Problem("Only a gap can be left quiet. Press Plan again.")
    if plan.get("plan_id") is not None and plan["plan_id"] != ans["plan_id"]:
        raise Problem("The plan on the screen is not the one that was built here. Press Plan again, look at it, then press Make my film.")
    if not _same_plan(plan, ans["view"]):
        raise Problem("The plan on the screen is not the one that was built here. Press Plan again, look at it, then press Make my film.")
    for p, _slot in S()["binds"]:
        if not p.exists():
            raise Problem(f"{p.name} is no longer where it was. Choose your videos again and press Plan again.")
    _claim()
    try:
        out_dir = _dm.STATE["out"]
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"song-{time.strftime('%Y%m%d-%H%M%S')}.mp4"
        args = ["build", str(S()["recipe"]), "--work-dir", str(S()["work"] / "w"), "--model", _dm.default_model(), "--out", str(out), "--approve-plan", ans["plan_id"]]
        args += sum([["--bind", f"{slot}={p}"] for p, slot in S()["binds"]], []) + ["--bind", f"music={S()['built_music']}"] + (["--bind", f"guide={S()['built_guide']}"] if S().get("built_guide") else [])
        args += ["--forge"] if S().get("forge") else []
        rc, so, err = _run(args, "build")
        if rc != 0:
            for f in (out, out.with_suffix(".receipt.json")):
                f.unlink(missing_ok=True)
            raise Problem(NONE_SAID if rc == 3 else plain(err.strip().splitlines()[-1] if err.strip() else "", "network" if rc == 4 else "other"))
        rp = out.with_suffix(".receipt.json")
        try:
            rcpt = json.loads(rp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rcpt = {}
        _dm.STATE["last_film"] = str(out)                           # the maker's own Open the folder shows this one
        S()["film"] = out                                           # and the page's own player gets this one (film_file)
        return {"message": film_ready_message(out.name, out_dir.name, rcpt), "film": out.name, "path": str(out)}
    finally:
        _release()


FILM_GONE_WORDS = "That film is not there any more."
FILM_PLAY_MAX = 700_000_000                                   # bytes: a bigger film is not read into the page; it is still opened from its folder


FILM_CHUNK = 1 << 20                                          # bytes per read when the film is copied to the page: the whole film is never held in memory at once


def copy_chunks(fh, write, size: int, chunk: int = FILM_CHUNK) -> None:
    """Copy exactly `size` bytes from the open file to `write`, one chunk at a time."""
    left = size
    while left > 0:
        buf = fh.read(min(chunk, left))
        if not buf:
            break
        write(buf)
        left -= len(buf)


def film_file() -> Path | None:
    """The film this page just made, and only that one: a real .mp4 that is still inside the maker's films folder (resolved, so a link that leads out is out)."""
    f = S().get("film")
    try:
        if f is not None and f.is_file() and f.suffix.lower() == ".mp4" and f.resolve().is_relative_to(Path(_dm.STATE["out"]).resolve()):
            return f
    except (OSError, ValueError, RuntimeError, KeyError):
        pass
    return None


def film_ready_message(film_name: str, folder_name: str, rcpt: dict) -> str:
    """What the page says when the film is made. 'The word furthest from its beat' is only the words that WERE measured, so the words that ran on from the word before (the build cannot measure
    them: BUILDER's songjoined, receipt rows with joined_to_previous and no measured offset) are counted and named next to it: 'complete' is never read as 'every word measured on the beat'."""
    rcpt = rcpt if isinstance(rcpt, dict) else {}
    worst = (rcpt.get("offsets") or {}).get("max_abs_ms")
    built = len(rcpt.get("built_from_sounds") or [])
    joined = sum(1 for w in (rcpt.get("words") or []) if isinstance(w, dict) and w.get("joined_to_previous") and w.get("measured_offset_ms") is None)
    msg = f"Your film is ready: {film_name}, in {folder_name}."
    if worst is not None:
        msg += f" Measured on the finished film, the word furthest from its beat is {worst} ms off."
    if joined:
        msg += f" {joined} {'word ran' if joined == 1 else 'words ran'} together with the word before and {'was' if joined == 1 else 'were'} not measured."
    if built:
        msg += f" {built} {'word is' if built == 1 else 'words are'} built from sounds, and the receipt says so."
    return msg


# ----------------------------------------------------------------------------------------------------- routes
def get(path: str, query: str, send, send_json, auth, host_ok, send_file=None) -> bool:
    """True when this module answered. `send(code, body, ctype, csp=None)`, `send_json(code, obj)`, `auth(query_ok=)` -> bool (it has already sent the refusal when False)."""
    if not (path in ASSETS or path.startswith("/api/song")):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    if path in ASSETS:
        if not host_ok():
            send_json(403, {"error": "no"})
            return True
        name, ctype = ASSETS[path]
        send(200, (PAGE_DIR / name).read_bytes(), ctype, SONG_CSP)
        return True
    if not auth():
        return True
    if path == "/api/song":
        send_json(200, load())
    elif path == "/api/song/audio":
        f = audio_file(query)
        if f is None:
            send_json(404, {"error": "That sound is not there any more."})
        else:
            send(200, f.read_bytes(), "audio/wav", SONG_CSP)
    elif path == "/api/song/film":
        f = film_file()
        if f is None or f.stat().st_size > FILM_PLAY_MAX:
            send_json(404, {"error": FILM_GONE_WORDS})
        else:
            if send_file is not None:
                send_file(200, f, "video/mp4", SONG_CSP)
            else:
                parts = []
                with open(f, "rb") as fh:
                    copy_chunks(fh, parts.append, f.stat().st_size)
                send(200, b"".join(parts), "video/mp4", SONG_CSP)
    else:
        send_json(404, {"error": "Not found."})
    return True


def post(path: str, body: dict, send_json) -> bool:
    if not path.startswith("/api/song"):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    try:
        if path == "/api/song":
            send_json(200, save(body))
        elif path == "/api/song/videos":
            send_json(200, pick_videos())
        elif path == "/api/song/folder":
            send_json(200, pick_folder())
        elif path in ("/api/song/track", "/api/song/guide"):
            send_json(200, pick_sound(path.rpartition("/")[2]))
        elif path == "/api/song/build":
            send_json(200, build(body))
        elif path == "/api/song/hear":
            send_json(200, hear(body))
        elif path == "/api/song/render":
            send_json(200, render(body))
        else:
            send_json(404, {"error": "Not found."})
    except Problem as e:
        send_json(400, {"error": str(e)})
    return True
