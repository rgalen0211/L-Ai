"""The AMV side of the desktop maker (FACES 12-07, S1: the third mode, "Make an AMV", Beta). Off unless the maker is started with --amv.

The routes (all behind the maker's token, 127.0.0.1 only, nothing leaves this computer):

    GET  /amv.js, /amv-model.js, /amv.css      the AMV board, mounted inside the compilation page (mode strip, third choice)
    GET  /api/amv/status                       where things stand: the names chosen, the tick, the plan, the progress, the film (names only, never a path)
    GET  /api/amv/film                         the film this page made, and only that one, in chunks, from inside the films folder
    POST /api/amv/song | /folder               the operating system's file dialog; only NAMES go back to the page (nothing is opened or read)
    POST /api/amv/tempo                        the song's tempo, typed by the person (40 to 250 beats a minute), for the Look and the Make; null clears it
    POST /api/amv/rights                       the person's tick: they have the right to use this music and these videos
    POST /api/amv/plan                         "Look first": the engine plans, no film is made; refused until the tick is on
    POST /api/amv/build                        "Make it": only the plan that was shown (its id), refused if anything changed
    POST /api/amv/cancel                       "Stop": a flag file the engine looks at between clips
    POST /api/amv/open-folder                  shows the film in the computer's own file window

The engine is called through ONE small adapter, engine_call(): `python -m ryagram.local.amv_request plan|build REQUEST.json` and `cancel FLAG`, each in its own process. Whatever comes back that is not
the JSON answer (text, an exception, a traceback) becomes one plain refusal sentence; no engine text and no path is ever shown. The song, the folder and the film go to the engine only as the paths the
person chose here and the films folder (the same rule as the song film). Stdlib only."""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import ryagram_folder_pick as FP                 # the one folder dialog
import ryagram_words_cache as WC                  # the environment of each engine run

HERE = Path(__file__).resolve().parent
PAGE_DIR = HERE / "maker-amv"
ASSETS = {"/amv.js": ("amv.js", "text/javascript; charset=utf-8"), "/amv-model.js": ("amv-model.js", "text/javascript; charset=utf-8"),
          "/amv.css": ("amv.css", "text/css; charset=utf-8")}
AMV_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; base-uri 'none'; form-action 'none'; "
           "frame-ancestors 'none'")
AUDIO_EXTS = (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".opus")
ENGINE_CMD: list | None = None                   # the adapter's command; None = the engine's own module (a check puts a stand-in script here)
ENGINE_TIMEOUT_S = 6 * 3600
FILM_PLAY_MAX = 700_000_000                      # bytes: a bigger film is not read into the page; it is still opened from its folder
FILM_CHUNK = 1 << 20
_dm = None                                       # the desktop_maker module that serves this (set by attach)

# What the person is told. Every sentence is a constant (the owner's yes is asked for each: tools list in the words paper).
WORDS = {
    "no_answer": "The AMV maker did not give an answer. Nothing was made.",
    "plan_failed": "The AMV could not be planned. Nothing was made.",
    "build_failed": "The film could not be made. Nothing was kept.",
    "network": "The plan tried to use the network, which it must not. Nothing was kept.",
    "bad_plan": "The AMV maker gave a plan this page cannot read. Nothing was made.",
    "need_song": "Choose your music first.",
    "need_folder": "Choose the folder of your videos first.",
    "need_rights": "Tick the box first: you need the right to use this music and these videos.",
    "need_plan": "Press Look first and read the plan before you press Make it.",
    "plan_changed": "The plan changed since you looked at it. Press Look first again, read it, then press Make it.",
    "not_that_plan": "That is not the plan you were shown. Press Look first again.",
    "busy": "Something is already running here. Wait for it to finish.",
    "not_sound": "That is not a sound file. Choose your music as mp3, wav, m4a, flac or ogg.",
    "not_folder": "That is not a folder.",
    "moved": "Your music or your videos are no longer where they were. Choose them again.",
    "bad_request": "Bad request.",
    "outside": "Ryagram only uses the files and folders you chose here, and its own films folder.",
    "nothing_running": "Nothing is running.",
    "stop_failed": "Stop could not be asked for. Wait for it to finish.",
    "stopped": "Stopped. Nothing was kept.",
    "gone": "That film is not there any more.",
    "no_film": "Make a film first.",
    "unwritable": "The AMV could not write its files on this computer. Nothing was made.",
    "no_folder": "No folder was chosen. Press Choose the folder of your videos and select the folder again.",     # the AMV page's own refusal (FP.NOTHING_WORDS points at a folder list this page does not have)
    "cannot_stop": "The film is being made now and cannot be stopped. Wait for it to finish.",
    "late_film": "Stop came too late, the film was finished: here it is.",
    # why a run failed, when the engine gave no plain sentence of its own (FACES 12-09: the page says what it KNOWS, never a guessed cause)
    "end_start": "The AMV maker could not be started on this computer.",
    "end_timeout": "The AMV maker took too long and was stopped.",
    "end_silent": "The AMV maker ended without an answer (exit code {code}).",
    "end_text": "The AMV maker answered with something this page cannot read.",
    "end_unknown": "The AMV maker answered something this page does not know.",
    "no_reason": "The AMV maker did not say why.",
    "reason_hidden": "The AMV maker gave a reason that cannot be shown here.",
    "where_none": "It stopped before the first video was read.",
    "where_clip": "It stopped while reading clip {k} of {n}.",
    "beat_refused": "Ryagram could not find a steady beat in this song, so the AMV could not be planned. Nothing was made.",
    "tempo_ask": "If you know the song's tempo, type it below and press Look first again.",
    "tempo_again": "You can try a different tempo, or choose another song.",
    "tempo_bad": "Type a number from 40 to 250.",
    "folder_empty": "Your folder is empty.",
    "folder_none": "Your folder has {total} files, and none of them looks like a video (its subfolders were looked at too).",
    "folder_none_one": "Your folder has 1 file, and it does not look like a video (its subfolders were looked at too).",
    "folder_some": "Your folder has {n} files that look like videos (its subfolders were looked at too).",
    "folder_one": "Your folder has 1 file that looks like a video (its subfolders were looked at too).",
}
VIDEO_EXTS = (".mkv", ".mp4", ".avi", ".mov", ".webm", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg", ".ts", ".m2ts", ".mts", ".rmvb", ".rm", ".ogv", ".3gp", ".vob")
TEMPO_MIN, TEMPO_MAX = 40.0, 250.0                       # the engine's own range (amv_request: a tempo outside 40 to 250 is refused)
FOLDER_LOOK_MAX = 20000                                  # names looked at at most: a bigger folder is not described (no guess)
STAGE_WORDS = {"footage": "Reading your videos"}          # the one stage the engine reports today (ENGINE 8626f905: {"stage": "footage", "clip": k, "of": n, "name": file name}); k counts from 0
STAGE_DEFAULT = "Working on it"
STAGE_START = "Getting ready"                            # nothing written yet: the progress file may not exist before the first clip
STAGE_MAKING = "Making your film"                        # said ONLY when the engine says it (stage making: {"stage": "making", "done": k, "of": n}, ENGINE ef7d5aee)
STAGE_UNSURE = "Working on it, still reading or making. This can take a while."     # the last clip was announced a long time ago and nothing newer came: the page cannot tell reading from making
LAST_CLIP_GUESS_S = 1800.0                               # a guess: one clip of a long episode takes about 20 minutes on a CPU (the engine's own paper), so 30 minutes of quiet after the LAST clip was announced
                                                         # is the point where the page stops saying "Reading clip n of n" and says it is not sure. It never says Making from a quiet file.
REFUSAL_LIMIT = 600                                      # the engine's Not enough picture refusal names each kind that is short (about 380 characters with three); other sentences keep the 300 limit
METRIC_KEYS = ("cuts", "planned_ms", "song_ms", "shots_used", "shots_total", "clips_read", "clips_left_out")
_PATHY = re.compile(r"[A-Za-z]:[\\/]|\\\\|(?:^|[\s\"'(=])~?/[\w.-]+/|(?:^|\s)\.\.?[\\/]|Traceback|\bFile \"|\bline \d+\b|\.py\b|\b\w+(?:Error|Exception)\b|--[a-z]|\bryagram[._]|[{}\[\]]|[\x00-\x08\x0b-\x1f]")
_ID = re.compile(r"[0-9A-Za-z_-]{6,80}")


class Problem(ValueError):
    """A sentence for the person (the maker turns it into a 400 with {"error": sentence})."""


class Vague(Problem):
    """A failure the page can only describe by what it knows: `lead` says what is known, `tail` the outcome. The job adds where it stopped (or what the folder holds) between them; str() is lead + tail alone."""

    def __init__(self, lead: str, tail: str):
        super().__init__(lead + " " + tail)
        self.lead, self.tail = lead, tail


def attach(dm) -> None:
    """Called by the maker with its own module (it runs as a script, so importing it again would make a second copy with its own STATE)."""
    global _dm
    _dm = dm
    dm.STATE.setdefault("amv", fresh_state())


def fresh_state() -> dict:
    return {"song": None, "folder": None, "rights": False, "state": "idle", "plan": None, "plan_sig": None, "film": None, "message": "", "busy": False, "proc": None, "stop_asked": False,
            "work": None, "progress_file": None, "cancel_flag": None, "bpm": None, "tempo_box": False, "tempo_hint": None}


def S() -> dict:
    return _dm.STATE["amv"]


def on() -> bool:
    return bool(_dm and _dm.STATE.get("amv_on"))


# ----------------------------------------------------------------------------------------------------- words that come back
def _own_words(t: str) -> str:
    """The engine says "the show folder"; this page says "your folder" (the folder of your videos): the page's words for what the engine's sentence means."""
    t = re.sub(r"\b[Tt]he show folder\b", lambda m: "Your folder" if m.group(0)[0] == "T" else "your folder", t)
    return re.sub(r"\bshow folder\b", "folder", t)


def clean_text(x, limit: int = 300) -> str | None:
    """A sentence from the engine, only when it is plain: text, not too long, and no path, no program words, no brackets. Anything else is None and is never shown."""
    if not isinstance(x, str):
        return None
    t = " ".join(x.split())
    if not t or len(t) > limit or _PATHY.search(t):
        return None
    return _own_words(t)


def refusal(ans, fallback: str) -> str:
    """The sentence for a refusal: the engine's own sentence when it is plain, else the fixed one. Never raw text."""
    t = clean_text(ans.get("error"), REFUSAL_LIMIT) if isinstance(ans, dict) else None
    return t or fallback


class BeatProblem(Problem):
    """The engine could not find the song's beat: a plain sentence for the person, and the tempo the engine guessed (a hint only; None when its sentence has none)."""

    def __init__(self, text: str, hint):
        super().__init__(text)
        self.hint = hint


BEAT_START = "The song could not be read for its beat"
_BEST = re.compile(r"\bbest (\d{1,3}(?:\.\d{1,2})?) BPM grid\b")


def valid_tempo(v):
    """A tempo the engine takes: a real number (not true/false, not text) from 40 to 250 beats a minute; None for anything else."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
        return None
    return float(v) if TEMPO_MIN <= v <= TEMPO_MAX else None


def beat_problem(raw, tempo_given=False):
    """The engine's refusal for a song whose beat it cannot find (its sentence starts The song could not be read for its beat), said in the page's own words: the engine's text is NOT shown (it holds
    percent and confidence numbers and names a command-line switch). The tempo the engine guessed is read from it (best N BPM grid) for a hint. None when this is not that refusal."""
    if not isinstance(raw, str):
        return None
    t = " ".join(raw.split())
    if not t.startswith(BEAT_START):
        return None
    hint = _BEST.search(t)
    hint = valid_tempo(float(hint.group(1))) if hint else None
    return BeatProblem(WORDS["beat_refused"] + " " + (WORDS["tempo_again"] if tempo_given else WORDS["tempo_ask"]), hint)


def _without_advice(raw):
    """An engine sentence that is plain except for its LAST sentences, which name a command-line switch (like give it with --bpm): those are dropped and the rest is kept (when the rest is plain). Else None."""
    if not isinstance(raw, str):
        return None
    parts = re.split(r"(?<=[.!?])\s+", " ".join(raw.split()))
    kept = list(parts)
    while kept and re.search(r"--[a-z]", kept[-1]):
        kept.pop()
    return clean_text(" ".join(kept), REFUSAL_LIMIT) if kept and len(kept) < len(parts) else None


def refusal_problem(ans, lead: str, tail: str) -> Problem:
    """A refusal as a Problem: the engine's plain sentence when it has one; else what is KNOWN (it gave no reason, or one that cannot be shown), never a guessed cause."""
    beat = beat_problem(ans.get("error"), S()["bpm"] is not None) if isinstance(ans, dict) else None
    if beat is not None:
        return beat
    t = clean_text(ans.get("error"), REFUSAL_LIMIT) if isinstance(ans, dict) else None
    t = t or _without_advice(ans.get("error") if isinstance(ans, dict) else None)
    if t:
        return Problem(t)
    said = isinstance(ans, dict) and ans.get("error") not in (None, "", [])
    return Vague(lead + " " + WORDS["reason_hidden" if said else "no_reason"], tail)


def _strings(seq, limit: int = 12) -> list:
    out = []
    for x in seq if isinstance(seq, list) else []:
        if isinstance(x, dict):
            x = x.get("label") or x.get("name") or x.get("text")
        t = clean_text(x)
        if t:
            out.append(t)
        if len(out) >= limit:
            break
    return out


def _count(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and 0 <= v < 1e12 else None


_FX_WORDS = (("freeze_flash", "Freeze frame and flash on {n} hit", "Freeze frame and flash on {n} hits"), ("punch_in_zoom", "Punch-in zoom on {n} hit", "Punch-in zoom on {n} hits"),
             ("speed_ramp", "Speed ramp on {n} shot", "Speed ramp on {n} shots"), ("impact_shots", "{n} impact shot", "{n} impact shots"))
_FX_FLAGS = (("real_ending", "A real ending"), ("crossfades", "Crossfades"))


def _effects(fx) -> list:
    """The engine's effects are a dict of COUNTS (freeze_flash, punch_in_zoom, speed_ramp, impact_shots) and two on/off flags (real_ending, crossfades): each one that is on is named in plain words."""
    out = []
    if not isinstance(fx, dict):
        return out
    for key, one, many in _FX_WORDS:
        n = _count(fx.get(key))
        if n:
            out.append((one if n == 1 else many).format(n=n))
    for key, words in _FX_FLAGS:
        if fx.get(key) is True or _count(fx.get(key)):
            out.append(words)
    return out


def _parts(parts) -> dict:
    """The engine's parts are dicts with a `label` (often None) and a `kind` (loud or calm): the page gets the two counts and the labels that are plain text."""
    loud = calm = 0
    labels = []
    for x in parts if isinstance(parts, list) else []:
        if not isinstance(x, dict):
            continue
        loud += x.get("kind") == "loud"
        calm += x.get("kind") == "calm"
        t = clean_text(x.get("label"), 40)
        if t and len(labels) < 12:
            labels.append(t)
    return {"loud": loud, "calm": calm, "labels": labels}


def _beats(b):
    """beats_per_cut is a dict (histogram, min, max, mean): only min and max are kept, and only when they make sense."""
    if not isinstance(b, dict):
        return None
    lo, hi = _count(b.get("min")), _count(b.get("max"))
    return {"min": lo, "max": hi} if lo is not None and hi is not None and 1 <= hi < 1000 and lo <= hi else None


def plan_view(ans) -> dict:
    """What the page shows of the engine's plan answer (the REAL keys of ENGINE 8626f905: amv_request._answer_plan). A Problem (a plain sentence) when it is a refusal or not a plan we can read.
    The engine's own `summary` (five lines, with the plan id in it) is never shown: the page builds its plain summary from the metrics. Any key that is missing is left out quietly."""
    if not isinstance(ans, dict):
        raise Problem(WORDS["no_answer"])
    if "ok" not in ans:
        raise Vague(WORDS["end_unknown"], "Nothing was made.")
    if ans.get("ok") is not True:
        raise refusal_problem(ans, "The AMV could not be planned.", "Nothing was made.")
    pid = ans.get("plan_id")
    if not isinstance(pid, str) or not _ID.fullmatch(pid):
        raise Problem(WORDS["bad_plan"])
    if _count(ans.get("network_attempts")):
        raise Problem(WORDS["network"])
    mt = ans.get("metrics") if isinstance(ans.get("metrics"), dict) else {}
    sf = clean_text(ans.get("shortfall"))
    view = {"plan_id": pid, "metrics": {k: _count(mt.get(k)) for k in METRIC_KEYS if _count(mt.get(k)) is not None},
            "shortfall": sf, "short": ans.get("short") is True,
            "effects": _effects(ans.get("effects")), "parts": _parts(ans.get("parts")), "warnings": [w for w in _strings(ans.get("warnings")) if w != sf],
            "beats_per_cut": _beats(ans.get("beats_per_cut")), "buildable": ans.get("buildable") is not False}
    if not view["metrics"].get("cuts"):
        raise Problem(WORDS["bad_plan"])
    return view


# ----------------------------------------------------------------------------------------------------- the one adapter
def engine_call(kind: str, arg: Path) -> dict | None:
    """The ONE place the engine is called: `python -m ryagram.local.amv_request plan|build REQUEST.json` or `cancel FLAG`, in its own process. The answer is the JSON object on its last line, or None
    for anything else (no output, text, a traceback, a crash): the caller turns None into a plain sentence and shows nothing the engine said."""
    base = list(ENGINE_CMD) if ENGINE_CMD else [sys.executable, "-m", "ryagram.local.amv_request"]
    env = WC.child_env(_dm.STATE["engine"], _dm.STATE.get("work"))
    if kind != "cancel":
        S()["end"] = None                                    # how the engine ended when it gave no answer: (what, exit code); the job turns it into words
    try:
        proc = subprocess.Popen(base + [kind, str(arg)], cwd=str(_dm.STATE["engine"]), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                                **_dm._plat().popen_group_kwargs())
    except OSError:
        _ended(kind, ("start", None), "")
        return None
    if kind != "cancel":
        S()["proc"] = proc
    try:
        out, _err = proc.communicate(timeout=ENGINE_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        _dm._plat().kill_tree(proc)                          # the engine AND what it started, by PID, like every other engine run here (never by name)
        try:
            proc.communicate(timeout=10)
        except (subprocess.TimeoutExpired, OSError, ValueError):
            pass
        _ended(kind, ("timeout", None), "")
        return None
    finally:
        if kind != "cancel":
            S()["proc"] = None
    lines = [ln for ln in (out or "").strip().splitlines() if ln.strip()]
    try:
        ans = json.loads(lines[-1]) if lines else None
    except ValueError:
        _ended(kind, ("text", proc.returncode), _err)
        return None
    if isinstance(ans, dict):
        return ans
    _ended(kind, ("silent" if ans is None else "text", proc.returncode), _err)
    return None


def _ended(kind: str, how: tuple, err) -> None:
    """Keeps how the engine ended (for the words) and writes what it said on its error channel to a log inside the app's own work folder (never shown on the page): the way to find the real cause afterwards."""
    if kind == "cancel":
        return
    S()["end"] = how
    try:
        work = S().get("work")
        if work is not None and Path(work).is_dir():
            body = f"{kind}: {how[0]}, exit code {how[1]}\n" + (err or "")[-4000:]
            (Path(work) / "engine-last.log").write_text(body, encoding="utf-8", errors="replace")
    except OSError:
        pass


def end_words() -> str:
    """The sentence for an engine that gave no answer, from how it ended (known), nothing else."""
    how = S().get("end") or ("silent", None)
    if how[0] == "start":
        return WORDS["end_start"]
    if how[0] == "timeout":
        return WORDS["end_timeout"]
    if how[0] == "text":
        return WORDS["end_text"]
    return WORDS["end_silent"].format(code=how[1] if isinstance(how[1], int) else "unknown")


def where_words(kind: str) -> str:
    """Where the run had got to, from the engine's own progress file (it may be gone or half written): the clip it was reading, or making. Empty when the file says something this page does not know."""
    pf = S().get("progress_file")
    raw = None
    try:
        raw = json.loads(Path(pf).read_text(encoding="utf-8")) if pf is not None else None
    except (OSError, ValueError):
        raw = None
    if not isinstance(raw, dict):
        return WORDS["where_none"]
    n, k = _count(raw.get("of")), _count(raw.get("clip"))
    stage = str(raw.get("stage"))
    if stage in STAGE_WORDS and n and k is not None:
        return WORDS["where_clip"].format(k=min(k + 1, n), n=n)
    return ""


def folder_words() -> str:
    """What the chosen folder holds, by file NAMES only (no file is opened), when the run gave no clip at all: the page's own count, never a cause."""
    folder = S().get("folder")
    total = vids = 0
    try:
        for _root, dirs, files in os.walk(folder, followlinks=False):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files:
                if f.startswith("."):
                    continue
                total += 1
                vids += f.lower().endswith(VIDEO_EXTS)
                if total > FOLDER_LOOK_MAX:
                    return ""
    except (OSError, TypeError):
        return ""
    if not total:
        return WORDS["folder_empty"]
    if vids:
        return WORDS["folder_one"] if vids == 1 else WORDS["folder_some"].format(n=vids)
    return WORDS["folder_none_one"] if total == 1 else WORDS["folder_none"].format(total=total)


def fail_words(e: "Problem", kind: str) -> str:
    """The sentence for a failure. A plain sentence of the engine's (or a fixed one of the page) is said as it is; a Vague one gets where the run stopped, or else what the folder holds, between what is known and the outcome."""
    if not isinstance(e, Vague):
        return str(e)
    mid = where_words(kind)
    if not mid or mid == WORDS["where_none"]:
        mid = " ".join(x for x in (mid, folder_words()) if x)
    return " ".join(x for x in (e.lead, mid, e.tail) if x)


# ----------------------------------------------------------------------------------------------------- what the engine may be given
def _inside(path, roots) -> bool:
    try:
        p = Path(path).resolve()
        return any(p == Path(r).resolve() or p.is_relative_to(Path(r).resolve()) for r in roots if r is not None)
    except (OSError, ValueError, RuntimeError, TypeError):
        return False


def guard_request(req: dict, out_ok: bool = False) -> None:
    """Every path that goes to the engine is one the person chose here (the song, the folder) or one of this app's own (its work folder, its films folder). Anything else is refused and nothing starts."""
    st = S()
    work = _dm.STATE["work"] / "amv"
    ok = (_inside(req.get("song"), [st["song"]]) and _inside(req.get("folder"), [st["folder"]]) and all(_inside(req.get(k), [work]) for k in ("plan_dir", "progress_file", "cancel_flag") if k in req)
          and (not out_ok or _inside(req.get("out"), [_dm.STATE["out"]])) and ("out" not in req or out_ok))
    if not ok or ("bpm" in req and valid_tempo(req["bpm"]) is None):
        raise Problem(WORDS["outside"])


def _signature():
    st = S()
    try:
        s = st["song"].stat()
        return (str(st["song"]), str(st["folder"]), s.st_size, s.st_mtime_ns, st["bpm"])      # the tempo is part of what was looked at: a Make with another tempo is a changed plan
    except OSError:
        return None


def _door() -> None:
    st = S()
    if st["song"] is None:
        raise Problem(WORDS["need_song"])
    if st["folder"] is None:
        raise Problem(WORDS["need_folder"])
    if not st["rights"]:
        raise Problem(WORDS["need_rights"])                  # nothing is read, planned or made before the tick
    if not st["song"].is_file() or not st["folder"].is_dir():
        raise Problem(WORDS["moved"])


def _claim() -> None:
    with _dm.LOCK:
        job = _dm.STATE.get("job")
        if (job and job["proc"].poll() is None) or S()["busy"]:
            raise Problem(WORDS["busy"])
        try:
            ms = _dm._song_mod()
            sp = ms.S().get("proc") if ms is not None else None
        except Exception:                                    # noqa: BLE001  no song maker here
            ms, sp = None, None
        if (sp is not None and sp.poll() is None) or (ms is not None and ms.S().get("busy")):
            raise Problem(WORDS["busy"])
        room = _dm.clip_room_problem()
        if room:
            raise Problem(room)
        S()["busy"] = True


def _release() -> None:
    S()["busy"] = False


def _clear_cancel() -> None:
    """The engine never clears its own stop flag (amv_request.clear_cancel is for the caller): it is deleted when a run ends and before the next one starts, so a Stop never stops the next run at once."""
    flag = S().get("cancel_flag")
    if flag is not None:
        try:
            Path(flag).unlink(missing_ok=True)
        except OSError:
            pass


def _own_files() -> None:
    st = S()
    st["work"] = _dm.STATE["work"] / "amv"
    st["work"].mkdir(parents=True, exist_ok=True)
    st["progress_file"] = st["work"] / "progress.json"
    st["cancel_flag"] = st["work"] / "cancel.flag"
    st["progress_file"].unlink(missing_ok=True)
    _clear_cancel()
    (st["work"] / "plan").mkdir(parents=True, exist_ok=True)
    st["stop_asked"] = False


def _base_request() -> dict:
    st = S()
    req = {"song": str(st["song"]), "folder": str(st["folder"]), "my_song": True, "plan_dir": str(st["work"] / "plan"), "progress_file": str(st["progress_file"]), "cancel_flag": str(st["cancel_flag"])}
    if st["bpm"] is not None:
        req["bpm"] = st["bpm"]                               # the tempo the person typed, for the Look and the Make alike (it is part of the plan id)
    return req


# ----------------------------------------------------------------------------------------------------- choosing
def pick_audio_file() -> str | None:
    """The operating system's own file dialog for one sound file (own process: tkinter must own its thread). The check replaces only this function."""
    code = ("import tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
            "ft = [('Sound files', '*.mp3 *.wav *.m4a *.flac *.ogg *.aac *.opus')]\n"
            "res = filedialog.askopenfilename(title='Choose your music', filetypes=ft)\nimport json; print(json.dumps(res or ''))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]) or None
    except Exception:  # noqa: BLE001
        return None


def pick_folder_dialog() -> str | None:
    """The operating system's own dialog for ONE folder of videos. None for a cancel; FP.NothingChosen when nothing usable came back. The check replaces only this function."""
    return FP.pick_folder("Choose the folder of your videos")


def _reset_plan() -> None:
    st = S()
    st["rights"] = False                                     # a new choice needs a new tick
    st["plan"], st["plan_sig"], st["film"] = None, None, None
    st["state"], st["message"] = "idle", ""


def pick_song() -> dict:
    if S()["busy"]:
        raise Problem(WORDS["busy"])
    got = pick_audio_file()
    if not got:
        return status()                                      # the dialog was closed: nothing chosen, nothing said
    path = Path(got)
    if path.suffix.lower() not in AUDIO_EXTS or not path.is_file():
        raise Problem(WORDS["not_sound"])
    _reset_plan()
    S()["bpm"], S()["tempo_box"], S()["tempo_hint"] = None, False, None      # a new song: its own tempo, not the last one's
    S()["song"] = path.resolve()
    _dm.remember_dirs([path])
    return status()


def pick_folder() -> dict:
    if S()["busy"]:
        raise Problem(WORDS["busy"])
    try:
        got = pick_folder_dialog()
    except FP.NothingChosen:
        raise Problem(WORDS["no_folder"]) from None             # this page's own words, not the compilation page's (FP.NOTHING_WORDS is unchanged)
    if not got:
        return status()
    folder = Path(got)
    if not folder.is_dir():
        raise Problem(WORDS["not_folder"])
    _reset_plan()
    S()["folder"] = folder.resolve()
    _dm.remember_dirs([folder / "x"])
    return status()


def set_rights(body: dict) -> dict:
    if set(body) - {"ok"} or not isinstance(body.get("ok"), bool):
        raise Problem(WORDS["bad_request"])
    st = S()
    if st["busy"]:
        raise Problem(WORDS["busy"])
    if body["ok"] and (st["song"] is None or st["folder"] is None):
        raise Problem(WORDS["need_song"] if st["song"] is None else WORDS["need_folder"])
    st["rights"] = body["ok"]
    if not body["ok"]:
        st["plan"], st["plan_sig"] = None, None
        st["state"] = "idle"
    return status()


def set_tempo(body: dict) -> dict:
    """The tempo box: the song's beats a minute, typed by the person (a number from 40 to 250), or null to clear it. A changed tempo drops the plan that was shown: Look first again."""
    if set(body) != {"bpm"}:
        raise Problem(WORDS["bad_request"])
    st = S()
    if st["busy"]:
        raise Problem(WORDS["busy"])
    if st["song"] is None:
        raise Problem(WORDS["need_song"])
    v = body["bpm"]
    new = None if v is None else valid_tempo(v)
    if v is not None and new is None:
        raise Problem(WORDS["tempo_bad"])
    if new != st["bpm"]:
        st["bpm"] = new
        st["plan"], st["plan_sig"], st["film"] = None, None, None
        st["state"], st["message"] = "idle", ""
    return status()


# ----------------------------------------------------------------------------------------------------- plan and build (background jobs; the page polls status)
def _done(**kw) -> None:
    st = S()
    st.update(kw)
    _clear_cancel()
    _release()


def start_plan(body: dict) -> dict:
    if body:
        raise Problem(WORDS["bad_request"])
    _door()
    _claim()
    try:
        _own_files()
        req = _base_request()
        guard_request(req)
        sig = _signature()
        rf = S()["work"] / "request-plan.json"
        rf.write_text(json.dumps(req), encoding="utf-8")
    except OSError:
        _release()
        raise Problem(WORDS["unwritable"]) from None
    except Problem:
        _release()
        raise
    S()["state"], S()["message"], S()["plan"], S()["film"] = "planning", "", None, None
    threading.Thread(target=_plan_job, args=(rf, sig), daemon=True).start()
    return status()


def _plan_job(rf: Path, sig) -> None:
    try:
        ans = engine_call("plan", rf)
        if ans is None:
            raise Vague(end_words(), "Nothing was made.")
        if ans.get("cancelled") is True:                     # a stop ends as an ANSWER with the cancelled flag (ok false): the flag is read, never the words
            _done(plan=None, plan_sig=None, state="cancelled", message=WORDS["stopped"])
            return
        view = plan_view(ans)
        view["tempo_given"] = S()["bpm"]
        _done(plan=view, plan_sig=sig, state="planned", message="")
    except BeatProblem as e:
        _done(plan=None, plan_sig=None, state="failed", message=str(e), tempo_box=True, tempo_hint=e.hint)
    except Problem as e:
        _done(plan=None, plan_sig=None, state="failed", message=fail_words(e, "plan"))
    except Exception:  # noqa: BLE001  never an exception text for the person
        _done(plan=None, plan_sig=None, state="failed", message=fail_words(Vague("The AMV could not be planned.", "Nothing was made."), "plan"))


def start_build(body: dict) -> dict:
    if set(body) - {"plan_id"} or not isinstance(body.get("plan_id"), str):
        raise Problem(WORDS["bad_request"])
    st = S()
    _door()
    shown = st["plan"]
    if shown is None or st["state"] not in ("planned", "done", "failed", "cancelled") or not shown.get("buildable"):
        raise Problem(WORDS["need_plan"])
    if body["plan_id"] != shown["plan_id"]:
        raise Problem(WORDS["not_that_plan"])
    if st["plan_sig"] != _signature():
        raise Problem(WORDS["plan_changed"])
    _claim()
    try:
        _own_files()
        out_dir = _dm.STATE["out"]
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"amv-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}.mp4"
        req = _base_request()
        req.update(plan_id=shown["plan_id"], out=str(out))
        guard_request(req, out_ok=True)
        rf = st["work"] / "request-build.json"
        rf.write_text(json.dumps(req), encoding="utf-8")
    except OSError:
        _release()
        raise Problem(WORDS["unwritable"]) from None
    except Problem:
        _release()
        raise
    st["state"], st["message"], st["film"] = "building", "", None
    threading.Thread(target=_build_job, args=(rf, out), daemon=True).start()
    return status()


def _drop_partial(out: Path) -> None:
    for f in (out, out.with_suffix(".receipt.json")):
        try:
            if _inside(f, [_dm.STATE["out"]]) and f.is_file():
                f.unlink()
        except OSError:
            pass


def _build_job(rf: Path, out: Path) -> None:
    st = S()
    try:
        ans = engine_call("build", rf)
        if ans is None:
            _drop_partial(out)
            raise Vague(end_words(), "Nothing was kept.") if not st["stop_asked"] else Problem(WORDS["stopped"])
        if ans.get("cancelled") is True:
            _drop_partial(out)
            _done(state="cancelled", message=WORDS["stopped"])
            return
        if ans.get("ok") is not True:
            _drop_partial(out)
            raise refusal_problem(ans, "The film could not be made.", "Nothing was kept.")
        if _count(ans.get("network_attempts")):
            _drop_partial(out)
            raise Problem(WORDS["network"])
        try:
            name = ans.get("film")                           # the engine answers the film's file NAME only; it is joined to the films folder here, and it must be the film asked for
            if name is not None and name != out.name:
                raise ValueError("another film")
            made = _dm.film_inside(Path(_dm.STATE["out"]) / out.name, _dm.STATE["out"])
        except Exception:  # noqa: BLE001  the film is not there, or not inside the films folder
            _drop_partial(out)
            raise Problem(WORDS["build_failed"]) from None
        _dm.STATE["last_film"] = str(made)
        if st["stop_asked"]:                                 # a Stop was pressed and the film was finished anyway: say so, never a plain ready
            _done(state="done", film=made, message=f"{WORDS['late_film']} {made.name}, in {made.parent.name}.")
        else:
            _done(state="done", film=made, message=f"Your film is ready: {made.name}, in {made.parent.name}.")
    except Problem as e:
        _done(state="failed", message=fail_words(e, "build"))
    except Exception:  # noqa: BLE001
        _drop_partial(out)
        _done(state="failed", message=fail_words(Vague("The film could not be made.", "Nothing was kept."), "build"))


def cancel(body: dict) -> dict:
    if body:
        raise Problem(WORDS["bad_request"])
    st = S()
    if not st["busy"] or st["cancel_flag"] is None:
        raise Problem(WORDS["nothing_running"])
    flag = Path(st["cancel_flag"])
    if not _inside(flag, [_dm.STATE["work"] / "amv"]):
        raise Problem(WORDS["outside"])
    if st["state"] == "building":                            # the engine looks at the flag only between clips and once before the cuts: from the making stage on, a Stop does nothing
        phase = (progress() or {}).get("phase")
        if phase == "making":
            raise Problem(WORDS["cannot_stop"])
    st["stop_asked"] = True
    ans = engine_call("cancel", flag)
    if not (isinstance(ans, dict) and ans.get("ok") is True):
        st["stop_asked"] = False                             # the flag was not set: nothing was asked
        raise Problem(WORDS["stop_failed"])
    return status()


def progress() -> dict | None:
    st = S()
    if not st["busy"] or st["progress_file"] is None:
        return None
    pf, raw, age = Path(st["progress_file"]), None, None
    try:
        age = max(0.0, time.time() - pf.stat().st_mtime)
        raw = json.loads(pf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = None
    if not isinstance(raw, dict):                            # before the first clip the file may not exist yet
        return {"phase": "start", "stage": STAGE_START, "clip": None, "of": None, "name": ""}
    name = raw.get("name")
    name = re.sub(r"[\x00-\x1f]", "", str(name).replace("\\", "/").rsplit("/", 1)[-1])[:80] if isinstance(name, str) else ""
    n, k = _count(raw.get("of")), _count(raw.get("clip"))
    stage_raw = str(raw.get("stage"))
    if stage_raw == "making" and st["state"] == "building":  # the engine says it (ENGINE ef7d5aee: {"stage": "making", "done": k, "of": n}): the only thing that is called making
        done = _count(raw.get("done"))
        return {"phase": "making", "stage": STAGE_MAKING, "clip": None, "of": n, "done": min(done, n) if (done is not None and n) else None, "name": ""}
    clip = min(k + 1, n) if (k is not None and n) else None       # the engine counts clips from 0 and writes it BEFORE it reads that clip
    phase = "reading" if stage_raw in STAGE_WORDS else "working"
    last = k is not None and bool(n) and k + 1 >= n          # only once the LAST clip has been announced can the film be being made: one long clip earlier on also leaves the file unchanged for minutes
    if phase == "reading" and st["state"] == "building" and age is not None and age >= LAST_CLIP_GUESS_S and last:
        phase = "unsure"                                     # a very long quiet after the last clip: still reading or already making, the page cannot tell
    stage = {"reading": STAGE_WORDS.get(stage_raw), "unsure": STAGE_UNSURE, "working": STAGE_DEFAULT}[phase]
    return {"phase": phase, "stage": stage, "clip": clip, "of": n, "name": name}


def status() -> dict:
    """What the page draws. Names only: the song and the folder by their own name, the film by its name; the one path in it is the film's, which the page prints (the person's own films folder)."""
    st = S()
    film, busy, state, asked = st["film"], bool(st["busy"]), st["state"], bool(st["stop_asked"])      # read once, together: a run that ends while the answer is built must not give busy true with stopping false
    return {"state": state, "busy": busy, "song": st["song"].name if st["song"] else None, "folder": st["folder"].name if st["folder"] else None, "rights": bool(st["rights"]),
            "plan": st["plan"], "progress": progress(), "message": st["message"], "stopping": asked and busy,
            "film": film.name if film else None, "path": str(film) if film else None,
            "tempo": {"show": bool(st["tempo_box"] or st["bpm"] is not None), "bpm": st["bpm"], "hint": st["tempo_hint"]}}


def open_folder(body: dict) -> dict:
    if body:
        raise Problem(WORDS["bad_request"])
    f = film_file()
    if f is None:
        raise Problem(WORDS["no_film"])
    _dm.open_in_folder(f)
    return {"opened": True}


# ----------------------------------------------------------------------------------------------------- the film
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


# ----------------------------------------------------------------------------------------------------- routes
def get(path: str, query: str, send, send_json, auth, host_ok, send_file=None) -> bool:
    """True when this module answered. `send(code, body, ctype, csp=None)`, `send_json(code, obj)`, `auth(query_ok=)` -> bool (it has already sent the refusal when False)."""
    if not (path in ASSETS or path.startswith("/api/amv")):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    if path in ASSETS:
        if not host_ok():
            send_json(403, {"error": "no"})
            return True
        name, ctype = ASSETS[path]
        send(200, (PAGE_DIR / name).read_bytes(), ctype, AMV_CSP)
        return True
    if not auth():
        return True
    if path == "/api/amv/status":
        send_json(200, status())
    elif path == "/api/amv/film":
        f = film_file()
        if f is None or f.stat().st_size > FILM_PLAY_MAX:
            send_json(404, {"error": WORDS["gone"]})
        elif send_file is not None:
            send_file(200, f, "video/mp4", AMV_CSP)
        else:
            parts = []
            with open(f, "rb") as fh:
                copy_chunks(fh, parts.append, f.stat().st_size)
            send(200, b"".join(parts), "video/mp4", AMV_CSP)
    else:
        send_json(404, {"error": "Not found."})
    return True


def post(path: str, body: dict, send_json) -> bool:
    if not path.startswith("/api/amv"):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    try:
        if path in ("/api/amv/song", "/api/amv/folder"):
            if body:
                raise Problem(WORDS["bad_request"])
            send_json(200, pick_song() if path.endswith("song") else pick_folder())
        elif path == "/api/amv/rights":
            send_json(200, set_rights(body))
        elif path == "/api/amv/tempo":
            send_json(200, set_tempo(body))
        elif path == "/api/amv/plan":
            send_json(200, start_plan(body))
        elif path == "/api/amv/build":
            send_json(200, start_build(body))
        elif path == "/api/amv/cancel":
            send_json(200, cancel(body))
        elif path == "/api/amv/open-folder":
            send_json(200, open_folder(body))
        else:
            send_json(404, {"error": "Not found."})
    except Problem as e:
        send_json(400, {"error": str(e)})
    return True
