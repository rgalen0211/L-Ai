"""One saved-words folder for every engine run (FACES 12-07, Ryan: a video is heard once ever, shared by every song, compilation, game and AMV run).

The engine (RYAGRAM_WORDS_CACHE, Ryagram engine-globalwords-1207) keeps ONE library of saved words in the folder the variable names. This file decides where that folder is and builds the environment of
every engine child process. The folder is <the chosen work folder>/saved-words (C: is allowed while ALLOW_C_DRIVE is True; False brings back the old never-C: rule), and never inside a folder of the person's videos. When no folder is allowed the variable is
NOT set and nothing changes from how the app behaved before. Nothing here makes a folder or reads a file: the engine makes it.

    words_folder(work_base, video_folders=())  ->  (folder text or None, reason code)
    child_env(engine_dir, work_base, video_folders=(), base=None)  ->  the environment dict for a spawn
    heard_notes(plan_answer)  ->  [{"name": ..., "note": HEARD_NOTE}]  (an optional field of the engine's plan answer; missing or odd = [])
"""
from __future__ import annotations

import ntpath
import os
import posixpath
import re

ENV_NAME = "RYAGRAM_WORDS_CACHE"
FOLDER_NAME = "saved-words"
#: The policy (the owner decides, see RYAN-APPROVALS): the saved words are small (about 0.4 MB an hour of talk) and most laptops have only a C: drive, so the app's own saved words may live on C:.
#: False puts the old refusal back (never C:, no variable, no sentence). One word to flip.
ALLOW_C_DRIVE = True
#: NEW customer-facing sentence (needs Ryan's yes): shown beside a video the engine says it already heard.
HEARD_NOTE = "Already heard."
MAX_HEARD = 400
_DRIVE = re.compile(r"^[A-Za-z]:[\\/]")


def _is_windows_path(p: str) -> bool:
    return bool(_DRIVE.match(p))


def _norm(p: str) -> str:
    return (ntpath.normcase(ntpath.normpath(p)) if _is_windows_path(p) else posixpath.normpath(p))


def _inside(child: str, parent: str) -> bool:
    c, p = _norm(child), _norm(parent)
    sep = "\\" if _is_windows_path(child) else "/"
    return c == p or c.startswith(p.rstrip(sep) + sep)


def words_folder(work_base, video_folders=()) -> tuple:
    """(folder, reason). folder is '<work_base>/saved-words' as text, or None with the reason: 'no-base' (nothing chosen), 'not-local' (not a full folder name on a local drive), 'on-c' (the storage
    rule: never C:), 'inside-videos' (the base is inside one of the person's video folders). reason is 'ok' when there is a folder."""
    p = str(work_base) if isinstance(work_base, (str, os.PathLike)) else ""
    p = os.fspath(p) if p else ""
    if not p.strip():
        return None, "no-base"
    if p.startswith(("\\\\", "//")) or not (_is_windows_path(p) or posixpath.isabs(p)):
        return None, "not-local"
    if not ALLOW_C_DRIVE and _is_windows_path(p) and p[0].upper() == "C":
        return None, "on-c"
    for v in video_folders or ():
        v = str(v) if isinstance(v, (str, os.PathLike)) else ""
        if v and _is_windows_path(v) == _is_windows_path(p) and _inside(p, v):
            return None, "inside-videos"
    sep = "/" if ("/" in p and chr(92) not in p) else (chr(92) if _is_windows_path(p) else "/")
    return p.rstrip("\\/") + sep + FOLDER_NAME, "ok"


def child_env(engine_dir, work_base, video_folders=(), base=None) -> dict:
    """The environment of an engine child process: what every spawn site always set, plus RYAGRAM_WORDS_CACHE when words_folder gives a folder. base defaults to os.environ NOW (never at import)."""
    env = dict(os.environ if base is None else base, PYTHONPATH=str(engine_dir), PYTHONIOENCODING="utf-8", NO_PROXY="127.0.0.1,localhost")
    folder, _why = words_folder(work_base, video_folders)
    if folder:
        env[ENV_NAME] = folder
    return env


def heard_notes(ans) -> list:
    """The engine's OPTIONAL 'heard_videos' (a list of video names it already heard) as [{name, note}]. Anything else, or no field, gives []; it never raises."""
    try:
        got = ans.get("heard_videos") if isinstance(ans, dict) else None
        if not isinstance(got, list):
            return []
        out, seen = [], set()
        for n in got:
            if isinstance(n, str) and n.strip() and n not in seen and len(n) <= 260 and all(ord(c) >= 32 for c in n):
                seen.add(n)
                out.append({"name": n, "note": HEARD_NOTE})
            if len(out) >= MAX_HEARD:
                break
        return out
    except Exception:  # noqa: BLE001  a note is never worth an error
        return []
