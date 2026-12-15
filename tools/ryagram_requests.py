"""WHAT YOUR AI ASKED FOR (NEXT-CONNECT 131b; Ryan's go in CC1's window 2026-10-26 ~18:09, part 2). Standard library only.

A person connects their own AI to Ryagram (the connector). The AI may WRITE DOWN a request for a compilation (a phrase, folder names, switches, a note) on one of the person's projects. This
module lets the desktop app, signed in as THIS computer, READ those requests and show them, so the person can do the work here on their own computer from their own videos.

WHAT IT NEVER DOES: the READING half starts nothing (no job, no plan, no build); the RUN half (RequestRunner, below) starts a plan or a build ONLY when the person presses it; it uploads nothing (there is no upload, signed address or file in this module, and the one call it makes is the read
POST /node/compilation-requests); it sends no video, sound or path anywhere; it writes no file; it shows only plain text cut to fixed lengths (never markup, never a path or address). The site
answers only with THIS person's requests (the computer's token resolves the person; no argument names an owner). The finished compilation stays on this computer: nothing here hosts it.

A request the person wrote in the app (ryagram_local_requests, id shaped by is_local) runs through the same RequestRunner but is never reported: no report, heartbeat or close for it is sent, and report_run refuses one."""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from pathlib import Path

import ryagram_held as HELD                      # WORKER 12-06: saved files wait while Windows holds them (the n1g2 song build)
import ryagram_words_cache as WC                  # FACES 12-07: where the saved-words folder is (never C:), and the environment of each engine run

import maker_checklist as _mc          # the guided-footage checklist (NEXT-CONNECT 161): the item key and the folder-name rule live there
import ryagram_local_requests as _lr    # CONNECT 12-03 (walk 5 A6): requests written in the app; their ids, and the rule that nothing about them is reported
import ryagram_padding as _pad         # CONNECT 12-03 (Ryan's walk 4 finding 3): the overall clip padding chosen on the Check-each-match step

ROUTE = "/node/compilation-requests"
MIN_GAP_SECONDS = 30            # the page may ask as often as it likes; the site is asked at most this often
MAX_ITEMS = 20
MODES = ("phrase", "song")
SEARCHES = ("every", "words")
_TAGS = re.compile(r"[<>]")
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)
_LINKISH = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://|\bwww\.|\b[A-Za-z0-9-]+\.(com|org|net|gov|edu|io|co|us|uk)\b", re.IGNORECASE)
MAX_CHECKLIST = 12
MAX_FOLDERS = 8                 # the engine's cap (ryagram.local.from_request.MAX_FOLDERS): the site allows 10, the engine 8, so the app stops at the engine's number and says so in words
_ITEM_ID = re.compile(r"^[a-z0-9_-]{1,20}$")      # the site's own checklist id rule
_SHA = re.compile(r"^[0-9a-f]{64}$")
_PATHISH = re.compile(r"([A-Za-z]:[\\/])|(^|\s)/(Users|home|mnt|var|etc)/|\\\\|https?://|file://", re.IGNORECASE)


def _text(v, limit: int) -> str:
    if not isinstance(v, str):
        return ""
    s = _TAGS.sub("", re.sub(r"[\x00-\x1f\x7f]+", " ", v)).strip()
    return s[:limit]


def _item(it, pid: str, index: int) -> dict | None:
    """One checklist item as the page shows it: plain, cut-down text only. An item with no words, with a link or a place in its words, or with a folder that is not a plain NAME is dropped; in the optional texts a link or place is blanked."""
    if not isinstance(it, dict):
        return None
    what = _text(it.get("what"), 200)
    if not what or _PATHISH.search(what) or _LINKISH.search(what):
        return None
    where = _text(it.get("from"), 200)
    must = _text(it.get("must_contain"), 200)
    if _PATHISH.search(where) or _LINKISH.search(where):
        where = ""
    if _PATHISH.search(must) or _LINKISH.search(must):
        must = ""
    folder = it.get("folder")
    folder = folder.strip() if isinstance(folder, str) else ""
    if not _mc.NAME.match(folder) or folder in (".", ".."):
        return None
    count = it.get("count")
    count = count if isinstance(count, int) and not isinstance(count, bool) and 1 <= count <= 20 else 1
    iid = it.get("id") if isinstance(it.get("id"), str) and _ITEM_ID.match(it.get("id")) else f"c{index + 1}"
    d = {"id": iid, "what": what, "from": where, "must_contain": must, "folder": folder, "count": count}
    d["key"] = _mc.item_key(pid, d)
    return d


def _clean(row) -> dict | None:
    """One request as the page shows it: only plain, cut-down text. A row that is not an object, or has no phrase, is dropped."""
    if not isinstance(row, dict):
        return None
    req = row.get("request")
    if not isinstance(req, dict):
        return None
    phrase = _text(req.get("phrase"), 300)
    if not phrase:
        return None
    note = _text(req.get("note"), 500)
    mode = req.get("mode") if req.get("mode") in MODES else "phrase"
    search = req.get("search") if req.get("search") in SEARCHES else "every"
    pid = row.get("project_id")
    pid = pid if isinstance(pid, str) and _UUID.match(pid) and not _lr.is_local(pid) else ""      # a local-looking id from the site is never believed: it could stand for a request made here
    raw_list = req.get("checklist") if isinstance(req.get("checklist"), list) else []
    checklist = [c for c in (_item(x, pid, i) for i, x in enumerate(raw_list[:MAX_CHECKLIST])) if c]
    names = [f.strip() for f in (req.get("folders") if isinstance(req.get("folders"), list) else [])[:MAX_FOLDERS] if isinstance(f, str)]
    names = [n for n in names if _mc.NAME.match(n) and n not in (".", "..") and not n.startswith("-") and not _PATHISH.search(n) and not _LINKISH.search(n)]      # a name never starts with '-': it must not be able to read as an option
    sha = row.get("sha256") if isinstance(row.get("sha256"), str) and _SHA.match(row.get("sha256")) else ""
    out = {"title": _text(row.get("title"), 200), "phrase": phrase, "mode": mode, "search": search, "note": "" if _PATHISH.search(note) else note,
           "updated_at": _text(row.get("updated_at"), 40), "project_id": pid, "folders": names, "sha256": sha}
    if checklist:
        out["checklist"] = checklist
    if is_series(req):
        out["series"] = series_card(req.get("series"))     # AUTOPILOT 12-13: read BEFORE anything treats the phrase slot as words to look for (it is only a label here)
    if req.get("song") is True or req.get("mode") == "song":
        out["song"] = True              # FACES 12-06: a SONG request gets the song card (ryagram_song_requests), never the compilation card
    return out


class AiRequests:
    def __init__(self, signin, *, clock=time.time):
        self.signin = signin
        self.clock = clock
        self._lock = threading.Lock()
        self._last = 0.0
        self._items: list = []
        self._raw: dict = {}            # project_id -> (the request with its CLEANED folder names, the site's fingerprint); read by RequestRunner only, never shown or sent
        self._over_cap: set = set()     # of those, the ones that named more than MAX_FOLDERS folders (said in their own words)
        self._ok = False                # the last read of the list reached the site and was understood
        self._dropped: set = set()      # project ids whose request had a folder name the name rule or the 8-folder cap removed: not runnable (it would run a different request than the one written)
        self._message = ""

    def status(self, force: bool = False) -> dict:
        """{"on": False} when this computer is not signed in (no card, nothing asked). Otherwise the requests last read (at most every MIN_GAP_SECONDS) and a plain message when the read failed."""
        try:
            signed_in = self.signin.status().get("state") == "signed_in"
        except Exception:  # noqa: BLE001
            signed_in = False
        if not signed_in:
            with self._lock:
                self._items, self._message, self._last, self._raw, self._dropped, self._over_cap, self._ok = [], "", 0.0, {}, set(), set(), False
            return {"on": False}
        with self._lock:
            now = self.clock()
            if force or self._last == 0.0 or now - self._last >= MIN_GAP_SECONDS:
                self._last = now
                self._refresh()
            return {"on": True, "requests": list(self._items), "message": self._message}

    def _refresh(self) -> None:
        self._ok = False
        try:
            status, obj = self.signin.api("POST", ROUTE, {})
        except Exception as e:  # noqa: BLE001  (a removed computer, no internet, a server error: the card keeps what it had and says so in words)
            self._message = _text(str(e), 200) or "Could not read what your AI asked for just now."
            return
        if status != 200 or not isinstance(obj, dict) or not isinstance(obj.get("requests"), list):
            self._message = "Could not read what your AI asked for just now."
            return
        items = [c for c in (_clean(r) for r in obj["requests"][:MAX_ITEMS]) if c]
        self._items, self._message, self._ok = items, "", True
        raw, dropped, over = {}, set(), set()
        for r in obj["requests"][:MAX_ITEMS]:
            c = _clean(r)
            if not (c and c["project_id"] and c["sha256"] and isinstance(r.get("request"), dict)):
                continue
            asked = r["request"].get("folders")
            if not isinstance(asked, list) or len(asked) != len(c["folders"]):
                dropped.add(c["project_id"])
                if isinstance(asked, list) and len([f for f in asked if isinstance(f, str)]) > MAX_FOLDERS:
                    over.add(c["project_id"])
            raw[c["project_id"]] = ({**r["request"], "folders": list(c["folders"])}, c["sha256"])      # the cleaned names, so the name rule and the cap apply to what is run
        self._raw, self._dropped, self._over_cap = raw, dropped, over

    def request_for(self, project_id: str):
        """(request, sha256) for a project as last read, or None (not listed, or this computer is signed out). The site's own fingerprint is the one reports must carry. The request's folders
        are the CLEANED names (the same ones the page shows)."""
        with self._lock:
            return self._raw.get(project_id)

    def recheck(self, project_id: str, sha: str) -> str:
        """Ask the site again (not rate-limited: one call, when the person presses Plan) and say whether it still holds THIS request for the project: "current", "changed" (another request, or none,
        is held now) or "unknown" (the site could not be reached or understood, or this computer is signed out: the cached request is all there is)."""
        try:
            self.status(force=True)
        except Exception:  # noqa: BLE001
            return "unknown"
        with self._lock:
            if not self._ok:
                return "unknown"
            got = self._raw.get(project_id)
            return "current" if got and got[1] == sha else "changed"

    def folders_over_cap(self, project_id: str) -> bool:
        """True when the request named more than MAX_FOLDERS folders (said in its own words; the closed code stays request_invalid)."""
        with self._lock:
            return project_id in self._over_cap

    def folders_dropped(self, project_id: str) -> bool:
        """True when cleaning removed a folder name from this request (a bad name, or more than MAX_FOLDERS): it is not run, because the run would not be the request that was written."""
        with self._lock:
            return project_id in self._dropped


# ---------------------------------------------------------------------------------------------------- the run half (gap G1)
REPORT_ROUTE = "/node/compilation-report"
#: What the site's route takes, exactly (router.ts REPORT_KEYS). The engine's report key is `project_id` too (renamed on the engine side, v2): it is sent as it is, nothing is translated.
REPORT_KEYS = ("project_id", "request_sha256", "state", "matches", "clips", "film_seconds", "error_code", "step_done", "step_total", "percent", "hits_confirmed")
#: AUTOPILOT 12-13: hits_confirmed (true or false) is sent ONLY by a word counter run (a plain compilation's report is unchanged). The site's route takes it once BUILDER's column and route change are in
#: (CONNECT 12-13 paper); until then only a word counter's report is refused, and a word counter request cannot be saved on the site before CONNECT's series migration is applied either.
REPORT_STATES = ("planning", "matching", "building", "done", "failed", "cancelled")
FINAL_STATES = ("done", "failed", "cancelled")
#: The closed list of eleven (ryagram.local.compilation_report.ERROR_CODES), each with the person's words and the next step (FACES-COMPILATION-WORDS-1127).
ERROR_WORDS = {
    "request_invalid": ("The request could not be read.", "Save it again, or ask your AI to write it again."),
    "song_request": ("Compilations do not make songs.", "Take out the song and save again."),
    "folder_not_chosen": ("A folder in your request is not chosen on your computer yet.", "Open the Ryagram app and choose where that folder is."),
    "folder_missing": ("A folder you chose is not there any more.", "Open the Ryagram app and choose it again."),
    "folder_empty": ("A folder you chose has no videos in it.", "Choose the folder that holds your videos."),
    "folders_overlap": ("Two of your folders hold the same videos.", "Choose folders that do not overlap."),
    "no_speech": ("No speech was found in your videos.", "Try videos where people talk."),
    "not_said": ("Your videos do not say these words.", "Try other words, or add more folders."),
    "edit_failed": ("The matches could not be turned into a film.", "Try again; if it happens twice, tell us."),
    "build_failed": ("The film could not be built. Nothing left your computer.", "Try again in the Ryagram app."),
    "crash": ("Something went wrong on your computer. Nothing left it.", "Close the app, open it and try again."),
}
ERROR_CODES = tuple(ERROR_WORDS)
CAP_WORDS = (f"This request names more than {MAX_FOLDERS} folders; one compilation holds at most {MAX_FOLDERS}.", "Ask your AI for fewer folders, or for several compilations.")
CANCELLED_WORDS = ("Stopped: you stopped it on this computer. Nothing was kept.", "Press Plan to start again.")


def words_for(code) -> tuple:
    """(words, next step) for a closed code; anything else is the crash words, never the code itself."""
    return ERROR_WORDS.get(code) or ERROR_WORDS["crash"]


#: What report_run answers: a small closed list. `ok` the site took it; `not_current` (404) the site no longer holds this request as the project's current one; `busy` (409) another run is open there;
#: `not_open` (403) compilations are not open for this account; `refused` anything else the site or this module said no to (a bad report is not sent at all); `offline` no answer (no internet, signed out,
#: removed, a server error). Only `offline` is worth trying again. `app_refused`: this module's own check said no (a key, a state, a code, a count, a string it will not send): the site never saw it.
REPORT_RESULTS = ("ok", "not_current", "busy", "not_open", "not_running", "moved_past", "too_many", "too_many_tries", "too_many_runs", "slow_down", "refused", "app_refused", "offline")
RATE_LIMITED = ("too_many", "too_many_tries", "too_many_runs", "slow_down")        # 429: the site says wait; a heartbeat is tried again later, not given up on
SERVER_REFUSALS = ("not_current", "busy", "not_open", "not_running", "moved_past", *RATE_LIMITED, "refused")      # the site saw the report and said no
_SITE_CODES = {c: c for c in SERVER_REFUSALS if c != "refused"}
SITE_WORDS = {
    "not_current": "Ryagram no longer holds this request as the current one, so it was not told how far this got. Your film is not affected.",
    "busy": "Ryagram thinks another compilation is still running, so it was not told how far this got. Your film is not affected.",
    "not_open": "Compilations are not open for this account on Ryagram yet, so it was not told how far this got. Your film is not affected.",
    "not_running": "Ryagram says this run is no longer open there, so it was not told how far this got. Your film is not affected. Start again with Plan.",
    "moved_past": "An earlier run for this request is still open. Start again with Plan.",
    "too_many": "You have reached the limit of 30 builds in 24 hours. Try again later.",
    "too_many_tries": "Too many tries in a short time. Wait, then try again.",
    "too_many_runs": "Too many runs in 24 hours. Try again later.",
    "slow_down": "Ryagram asked this computer to slow down, so it was not told how far this got. Your film is not affected. Wait a little and try again later.",
    "refused": "Ryagram did not take the update on how far this got. Your film is not affected.",
}
NOT_STARTED_WORDS = "Nothing was started on this computer."        # a Plan or Build the site refused when it was opened: the engine is not run, and the refusal's own words follow it
APP_WORDS = "The app could not send the update. Your film is not affected."        # the app's own check refused the report: the site never saw it
COUNT_CAP = 100000          # the most a count of matches or clips is sent as (the site's own cap)
SECONDS_CAP = 86400         # the most a film length is sent as, in seconds
RETRY_TRIES = 3             # a report is sent up to 3 times when there is no answer (no internet, a server error), with a short wait between
RETRY_WAITS = (2.0, 6.0)    # seconds to wait after the first and after the second try
HEARTBEAT_RETRY_S = 60      # after a heartbeat the site did not take, the next one is tried no sooner than this (the last ACCEPTED report still sets the 10-minute count)
_nap = time.sleep           # the wait between tries; a test injects its own (RunReporter / RequestRunner `sleep=`), so nothing sleeps for real

# ---- PROGRESS (Ryan, 11-27 23:06): the engine's --progress-file, read here, shown on this computer, and told to the site as THREE WHOLE NUMBERS ONLY
#: The engine (Ryagram faces-compilations-progress-1127, compilation_progress.py) writes one JSON line per update to --progress-file of draft-request: {"phase", "file_index", "file_count", "file_name",
#: "file_percent", "percent", "seconds_left_estimate"}; phase is one of planning, listening, matching, building, done, failed, cancelled. Every key is optional here and any other key is ignored.
#: build-edit takes --progress-file too (Ryagram faces-compilations-buildprogress-1128): its lines are the same shape (file_index/file_count there are 0, not the last video's) plus clip_done (clips finished) and clip_total
#: (clips in the film), whole numbers, counts only. An older engine's build lines have no clip keys, and then a build shows no clip count, as before. The FILE NAME is shown on this computer's own page and nowhere else: nothing below ever puts it in a report.
PROGRESS_NAME = "progress.jsonl"                 # in the run's work folder
PROGRESS_FLAG = "--progress-file"                # the app passes it only when the engine's own help lists it (an older engine would refuse the whole command)
PROGRESS_KEYS = ("step_done", "step_total", "percent")      # BUILDER 23:12: the only progress keys the site's route takes; whole numbers, no strings, no decimals
HOLE_FLAG = "--no-hole-pass"                    # v19: the engine's own switch for the second listen to quiet stretches (draft-request); passed only when the person has switched it off AND the engine's help lists it
HOLE_CAP = 1000                                 # the engine writes two local whole numbers, 0 <= done < total <= 1000, only while a video's second pass runs. LOCAL ONLY: never a key of the site's report
SETTINGS_NAME = "request-settings.json"         # v19: the app's own small settings file for Plan (in the work folder, next to request-folders.json); today it holds one yes or no
HOLE_LABEL = "Also listen again to the quiet stretches in my videos"
HOLE_INTRO = "Listening can take longer, because Ryagram also listens again to the quiet stretches in your videos."
HOLE_NOW = "Listening again to the quiet stretches of this video"
AUTO_LABEL = "Build automatically when the plan is ready"        # FACES 12-06: the per-request switch (compilations only; a song film is built only on the person's own press of Build)
AUTO_NOTE = "This will build as soon as the plan is ready."
AUTO_REFUSED = "This build waits for your own press of Build."
AUTO_SONG = "A song film is only built when you press Build on its plan."
AUTO_GONE = "That request is not on this computer's list any more. Wait a moment for the list to refresh, then try again."
AUTO_CAP = 500                                                      # requests whose switch is remembered (a plain id each, kept on this computer only)
STEP_CAP = 1000             # step_total 0 to 1000; step_done 0 to step_total and only together with step_total (a lone step_done is a 400 on the site)
PROGRESS_GAP_S = 10         # BUILDER rule 3: at most one report every 10 seconds per build
ETA_CAP_S = 86400
_PHASES = ("planning", "listening", "matching", "building", "done", "failed", "cancelled")
_END_PHASES = ("done", "failed", "cancelled")


def _whole(v, hi):
    """A whole number from 0 to hi (a larger or smaller one is made right, not dropped), or None for anything that is not a finite number (a string, a bool, nan)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or (isinstance(v, float) and not math.isfinite(v)):
        return None
    return int(round(min(max(v, 0), hi)))


def _local_name(v) -> str:
    """A file NAME for this computer's own page: the last part of whatever the engine wrote, as plain cut-down text. Never sent anywhere."""
    if not isinstance(v, str):
        return ""
    return _text(re.split(r"[\\/]", v)[-1], 120)


def parse_progress_line(line):
    """One line of the engine's progress file as the local view, or None when it holds nothing this app reads. Tolerates missing keys, wrong types and out-of-range numbers."""
    if isinstance(line, (str, bytes)):
        try:
            line = json.loads(line)
        except ValueError:
            return None
    if not isinstance(line, dict):
        return None
    out = {}
    for k, hi in (("file_index", STEP_CAP), ("file_count", STEP_CAP), ("file_percent", 100), ("percent", 100), ("seconds_left_estimate", ETA_CAP_S), ("clip_done", STEP_CAP), ("clip_total", STEP_CAP)):
        got = _whole(line.get(k), hi)
        if got is not None:
            out[k] = got
    if "clip_done" in out and out.get("clip_total") is None:
        del out["clip_done"]                                    # a clip count only as a pair (a lone one cannot be said as "N of M")
    elif "clip_done" in out:
        out["clip_done"] = min(out["clip_done"], out["clip_total"])      # never more clips done than the film has
    elif "clip_total" in out:
        del out["clip_total"]
    name = _local_name(line.get("file_name"))
    if name:
        out["file_name"] = name
    phase = line.get("phase")
    out["phase"] = phase if phase in _PHASES else ""
    hd, ht = line.get("hole_done"), line.get("hole_total")          # v19: LOCAL ONLY, a pair of whole numbers while a video's second listen runs; anything else (a lone one, a float, a bool, out of range, not listening) is not read
    if out["phase"] == "listening" and all(type(x) is int for x in (hd, ht)) and 0 <= hd < ht <= HOLE_CAP:
        out["hole_done"], out["hole_total"] = hd, ht
    return out if len(out) > 1 or out["phase"] else None


def clean_progress(nums) -> dict:
    """The site's three progress numbers from whatever is given: whole numbers in range, step_done only with step_total, nothing else."""
    out = {}
    if not isinstance(nums, dict):
        return out
    total = _whole(nums.get("step_total"), STEP_CAP)
    if total is not None:
        out["step_total"] = total
        done = _whole(nums.get("step_done"), total)
        if done is not None:
            out["step_done"] = done
    pct = _whole(nums.get("percent"), 100)
    if pct is not None:
        out["percent"] = pct
    return out


def site_progress(view, kind) -> dict:
    """What the SITE is told, from the local view: in a plan the step is a video (file_index of file_count; while matching, all of them, as the engine's own report numbers say), percent is the overall
    estimate. In a build the step is a CLIP (clip_done of clip_total, from the engine's build-edit progress file), and an older engine's build line with no clip numbers gives the percent only. An end phase
    (done, failed, cancelled) gets nothing. Three integers, never a name."""
    if not view or view.get("phase") in _END_PHASES:
        return {}
    if kind == "build":
        if view.get("phase") != "building":
            return {}
        return clean_progress({"step_done": view.get("clip_done"), "step_total": view.get("clip_total"), "percent": view.get("percent")})
    n = view.get("file_count")
    i = n if view.get("phase") == "matching" and n else view.get("file_index")
    return clean_progress({"step_done": i, "step_total": n, "percent": view.get("percent")})


def _minutes_words(eta_s) -> str:
    if eta_s < 60:
        return "less than a minute left (an estimate)"
    m = max(1, round(eta_s / 60))
    return f"about {m} minute{'' if m == 1 else 's'} left (an estimate)"


def progress_view(view, kind):
    """What THIS computer's page shows while a plan or build runs: the words (with the file name), the percents, a rough time left. None when the engine has said nothing yet, or has ended (done, failed,
    cancelled: the card shows the result then). A build says 'Cutting clip N of M' only from the engine's own clip_done and clip_total; no clip number is ever made up (an older engine's line has none)."""
    if not view or view.get("phase") in _END_PHASES:
        return None
    n, i, phase = view.get("file_count"), view.get("file_index"), view.get("phase")
    if kind == "build":
        cd, ct = view.get("clip_done"), view.get("clip_total")
        if ct and cd is not None and cd < ct:               # the clip being cut is the next one to finish (clips are cut side by side, so this is approximate)
            head = f"Cutting clip {cd + 1} of {ct}"
        else:
            head = "Building your film on this computer"       # no clip count (older engine), or every clip is cut and the film is being put together
    elif phase == "matching":
        head = "Finding your words in what it heard"
    elif phase == "planning" or not n:
        head = "Listening to your videos"
    else:
        head = f"Listening to video {min(max(i or 1, 1), n)} of {n}" + (": " + view["file_name"] if view.get("file_name") else "")
    bits = []
    if kind != "build" and phase == "listening" and view.get("file_percent") is not None:
        bits.append(f"This video: {view['file_percent']}%")
    if kind != "build" and phase == "listening" and view.get("hole_total"):          # v19: only while that video's second listen runs (the engine's line has the pair only then)
        bits.append(f"{HOLE_NOW}: {view.get('hole_done', 0)} of {view['hole_total']}")
    if view.get("percent") is not None:
        bits.append(f"Overall: {view['percent']}%")
    if view.get("seconds_left_estimate") is not None:
        bits.append(_minutes_words(view["seconds_left_estimate"]))
    return {"headline": head, "files": n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None, "detail": " \u00b7 ".join(bits), "overall": view.get("percent"), "file_pct": view.get("file_percent") if kind != "build" and phase == "listening" else None}


def help_lists_flag(text, flag) -> bool:
    """Does an engine's --help text list this option (as an option, in the usage line or at the start of an option line), not merely mention it inside another option's words?"""
    return bool(re.search(r"(?:\[|^ {0,4})" + re.escape(flag) + r"(?=[\s=\]]|$)", str(text), re.MULTILINE))


def clean_count(v):
    """A count of matches or clips as the site takes it: a whole number from 0 to COUNT_CAP, or None (not a number, negative, not finite): never a float, and never more than the cap."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or (isinstance(v, float) and not math.isfinite(v)) or v < 0:
        return None
    return int(min(v, COUNT_CAP))


def clean_seconds(v):
    """A film length in seconds, from 0 to SECONDS_CAP, or None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or (isinstance(v, float) and not math.isfinite(v)) or v < 0:
        return None
    return min(v, SECONDS_CAP) if isinstance(v, int) else round(min(v, float(SECONDS_CAP)), 2)


def _clean_counts(counts) -> dict:
    out = {}
    for k, fn in (("matches", clean_count), ("clips", clean_count), ("film_seconds", clean_seconds)):
        got = fn(counts.get(k))
        if got is not None:
            out[k] = got
    return out


def report_run(signin, payload, *, sha256=None) -> str:
    """Tell the site how far a run is. `payload` is the engine's report (project_id, state, counts, closed error code), sent with the keys it has. `sha256` is the SITE's own
    fingerprint of the request (the row's `sha256`): it replaces the payload's, because the engine hashes the request with Python's JSON and the site with the database's text, and the site
    compares the two. Returns one word of REPORT_RESULTS (`ok` only when the site took it: 200 and a run_id); never raises, so a failed report cannot stop a build. A payload with any key the route
    does not take, a state or error code off the closed lists, a count off its range, or a string that looks like a path or an address is NOT sent (`app_refused`: the site never saw it)."""
    try:
        if not isinstance(payload, dict):
            return "app_refused"
        body = {}
        for k, v in payload.items():
            if k not in REPORT_KEYS:
                return "app_refused"
            if v is not None:
                body[k] = v
        if sha256 is not None:
            body["request_sha256"] = sha256
        if _lr.is_local(body.get("project_id")):
            return "app_refused"                                # a request written in this app is never reported: nothing about it leaves this computer
        if not (isinstance(body.get("project_id"), str) and _UUID.match(body["project_id"]) and isinstance(body.get("request_sha256"), str) and _SHA.match(body["request_sha256"])):
            return "app_refused"
        if body.get("state") not in REPORT_STATES or ("error_code" in body and body["error_code"] not in ERROR_CODES):
            return "app_refused"
        for k in ("matches", "clips"):
            if k in body and (isinstance(body[k], bool) or not isinstance(body[k], int) or body[k] < 0 or body[k] > COUNT_CAP):
                return "app_refused"
        if "hits_confirmed" in body and not isinstance(body["hits_confirmed"], bool):
            return "app_refused"                                # a real yes or no only
        if "film_seconds" in body and (isinstance(body["film_seconds"], bool) or not isinstance(body["film_seconds"], (int, float)) or not 0 <= body["film_seconds"] <= SECONDS_CAP):
            return "app_refused"
        if any(k in body for k in PROGRESS_KEYS):                # BUILDER's four rules: whole numbers, in range, step_done only with step_total, and only with a running state
            if body["state"] in FINAL_STATES or any(isinstance(body[k], bool) or not isinstance(body[k], int) for k in PROGRESS_KEYS if k in body):
                return "app_refused"
            if "step_total" in body and not 0 <= body["step_total"] <= STEP_CAP:
                return "app_refused"
            if "step_done" in body and ("step_total" not in body or not 0 <= body["step_done"] <= body["step_total"]):
                return "app_refused"
            if "percent" in body and not 0 <= body["percent"] <= 100:
                return "app_refused"
        if any(isinstance(v, str) and (_PATHISH.search(v) or _LINKISH.search(v)) for v in body.values()):
            return "app_refused"
        status, obj = signin.api("POST", REPORT_ROUTE, body)
        if status == 200 and isinstance(obj, dict) and isinstance(obj.get("run_id"), int) and not isinstance(obj.get("run_id"), bool):
            return "ok"
        if isinstance(status, int) and not isinstance(status, bool) and (status <= 0 or status >= 500):
            return "offline"                            # no answer, or the server is down: the same as having no internet
        code = obj.get("error") if isinstance(obj, dict) else None
        if status == 429 and not (isinstance(code, str) and code in RATE_LIMITED):
            return "slow_down"                          # a 429 with a code this app does not know still means: wait
        return _SITE_CODES.get(code, "refused") if isinstance(code, str) else "refused"
    except Exception:  # noqa: BLE001  (offline, signed out, removed: the film matters more than the progress line)
        return "offline"


def report_with_retry(signin, payload, *, sha256=None, sleep=None, tries=RETRY_TRIES, waits=RETRY_WAITS) -> str:
    """report_run, tried up to `tries` times while there is NO answer (`offline`), with a short wait between (`sleep`, injected by tests). Any answer ends it. A FINAL report (done, failed, cancelled) that
    the site answers `not_running` on a LATER try was taken on an earlier one whose answer was lost: that is `ok` (already delivered). Never raises."""
    nap = sleep or _nap
    final = isinstance(payload, dict) and payload.get("state") in FINAL_STATES
    res = "offline"
    for i in range(max(1, tries)):
        res = report_run(signin, payload, sha256=sha256)
        if res == "not_running" and i > 0 and final:
            return "ok"
        if res != "offline":
            return res
        if i < tries - 1:
            try:
                nap(waits[min(i, len(waits) - 1)] if waits else 0)
            except Exception:  # noqa: BLE001
                pass
    return res


class RunReporter:
    """The reports of ONE run, in order, never after a final one. `step` sends through report_run and counts a failure instead of raising."""

    def __init__(self, signin, project_id: str, sha256: str, *, send=None, on_final=None, clock=time.time, sleep=None, on_open=None):
        self.signin, self.project_id, self.sha = signin, project_id, sha256
        self.local = _lr.is_local(project_id)       # a request written in this app: its steps are kept here for the page and NOTHING is sent (no report, no heartbeat, no repeat of a final)
        self.on_open = on_open                      # called when the site first takes a report of this run (the open-run file is written then, whenever that is)
        self.clock = clock
        self._sleep = sleep
        self.last_result = None                     # one word of REPORT_RESULTS for the last report (not a heartbeat)
        self.last_refusal = None                    # the last server refusal (a word of SERVER_REFUSALS), for the person's words
        self.last_at = clock()                      # when the site last TOOK a report of this run (the run's start until then): the heartbeat and the 100-minute window both count from here; an offline or refused send does not move it
        self.last_try = clock()                     # when the site was last asked at all (a heartbeat the site did not take is not tried again at once)
        self.open_lost = False                      # the last try to open the run (`planning`) got no answer at all
        self.opened = False                         # the site has taken a report of this run, so it holds the run open: a run it never heard of is opened again with `planning` before anything else is said
        self.beats: list = []                       # the heartbeats sent (their results), kept apart from `sent`
        self.beats_off = False                      # the site refused a heartbeat: no more are sent, and nothing is said
        self._lock = threading.Lock()               # reports of one run go out one at a time, in the order they were asked, whichever thread asks
        self.on_final = on_final                    # called with True/False (was the final report taken) after the final report
        self.ok_last = False
        self._send = send or (lambda p: report_with_retry(signin, p, sha256=sha256, sleep=self._sleep))       # each report: up to 3 tries when there is no answer
        self._send_once = send or (lambda p: report_run(signin, p, sha256=sha256))                            # a heartbeat is one try: the next one is the retry
        self.sent: list = []
        self.failures = 0
        self.final = False
        self.final_lost = False                     # a final report went out and got no answer at all: it is sent again before the next run begins
        self.older = None                           # an OLDER run's reporter whose final report is still not answered (the runner sends it again before anything else, and keeps it until the site has answered it)
        self.open_refused = None                    # the site refused the OPENING report (a word of SERVER_REFUSALS): the run never began, nothing more is sent, and this first refusal stays the one shown
        self.started = False
        self.counts = {"matches": None, "clips": None, "film_seconds": None}
        self.hits_confirmed = None                  # AUTOPILOT 12-13: a word counter run's yes or no (has a person ticked every hit); None = not a word counter, nothing sent
        self.progress = {}                          # the three whole numbers the site may be told while the run is going (clean_progress); never a name
        self.progress_off = False                   # the site answered 400 to a report that carried them (an older route): they are not sent again for this run
        self._progress_sent = {}                    # the numbers the site last TOOK

    @staticmethod
    def _word(r) -> str:
        """The result of one send as a word of REPORT_RESULTS (an injected sender may answer True or False)."""
        if r is True:
            return "ok"
        if isinstance(r, str) and r in REPORT_RESULTS:
            return r
        return "offline"

    def step(self, state: str, error_code=None, **counts) -> bool:
        with self._lock:
            if self.final:
                return False
            if not self.opened and state != "planning" and (self.open_lost or not self.started):
                self._do("planning", None, {})          # the opening report was lost (no answer): open the run first, or the site answers not_running to everything after it and the run is dead
                if self.final:
                    return False
            return self._do(state, error_code, counts)

    def _opened(self) -> None:
        first, self.opened, self.open_lost = not self.opened, True, False
        if first and self.on_open:
            try:
                self.on_open()
            except Exception:  # noqa: BLE001
                pass

    def _do(self, state: str, error_code, counts) -> bool:
        for k, v in _clean_counts(counts).items():
            self.counts[k] = v                          # whole numbers within the caps, never a float: one odd number must not drop the whole report
        if isinstance(counts.get("hits_confirmed"), bool):
            self.hits_confirmed = counts["hits_confirmed"]      # AUTOPILOT 12-13: a word counter run only; never set, it is never sent
        p = {"project_id": self.project_id, "request_sha256": self.sha, "state": state, "error_code": error_code, **self.counts}
        if self.hits_confirmed is not None:
            p["hits_confirmed"] = self.hits_confirmed
        if self.local:
            self.sent.append(p)                         # kept in memory (the runner reads the last one); never handed to a sender
            self.started = True
            self.final = state in FINAL_STATES
            return True
        if self.progress and not self.progress_off and state not in FINAL_STATES:      # BUILDER rule 2: only with a running state
            p.update(self.progress)
        res, p = self._deliver(p)
        ok = res == "ok"
        if ok:
            self._progress_sent = {k: p[k] for k in PROGRESS_KEYS if k in p}
        self.last_result, self.last_try = res, self.clock()
        if state == "planning" and not self.opened:
            self.open_lost = res == "offline"
        if ok:
            self.last_at = self.last_try                          # only a report the site TOOK moves the time
            self._opened()
        if res in SERVER_REFUSALS:
            self.last_refusal = res
        if not ok:
            self.failures += 1
        self.sent.append(p)
        self.started = True
        self.final = state in FINAL_STATES
        if self.final:
            self.final_lost = res == "offline"
        if state == "planning" and not self.opened and res in SERVER_REFUSALS:
            self.open_refused, self.final = res, True   # the site said no to the opening: no report after it (they would only be answered not_running, hiding this reason)
            return ok
        if self.final and self.on_final:
            try:
                self.on_final(res != "offline")         # a server refusal is an answer: nothing to try again later; only an offline final report is kept for the next start
            except Exception:  # noqa: BLE001
                pass
        return ok

    def resend_final(self) -> bool:
        """A final report (done, failed, cancelled) that got no answer is sent again (up to 3 tries), once, before the next run begins: until the site has it, it holds the old run open and answers the next
        Plan `moved_past`. Returns whether it is delivered now (any answer counts; `offline` keeps it to try again). Nothing is sent when no final was lost."""
        with self._lock:
            if self.local or not (self.final and self.final_lost and self.sent):
                return not self.final_lost
            try:
                res = self._word(self._send(dict(self.sent[-1])))
            except Exception:  # noqa: BLE001
                res = "offline"
            self.final_lost = res == "offline"
            if self.on_final:
                try:
                    self.on_final(res != "offline")     # the open-run file goes only once the site has answered
                except Exception:  # noqa: BLE001
                    pass
            return not self.final_lost

    def heartbeat(self, interval_s: float) -> bool:
        """Say the run is still going: the last non-final state is sent again (with the counts so far) when `interval_s` have passed since the site was last asked, so the site's 2 hour stale rule
        never trips on a long build. The site takes an equal-state repeat today; if it ever refuses one, heartbeats stop for this run, silently: no failure is counted and nothing is shown. An
        offline heartbeat is simply tried again after the next interval. Returns whether one was sent."""
        with self._lock:
            now = self.clock()
            if self.local or self.final or self.beats_off or not self.sent or now - self.last_at < interval_s or now - self.last_try < min(interval_s, HEARTBEAT_RETRY_S):
                return False
            p = {**self.sent[-1], **{k: v for k, v in self.counts.items() if v is not None}}
            p = {k: v for k, v in p.items() if k not in PROGRESS_KEYS}
            if not self.opened and self.open_lost:
                p = {**p, "state": "planning", "error_code": None}      # the site never heard the opening report: this one opens the run
            if self.progress and not self.progress_off and p.get("state") not in FINAL_STATES:
                p.update(self.progress)                                 # the numbers as they stand now (rule 3: a report in the same state also updates them)
            res, p = self._deliver(p, once=True)
            self.last_try = self.clock()
            if res == "ok":
                self.last_at = self.last_try                            # the 10 minutes (and the 100-minute window) count from the last report the site TOOK
                self._progress_sent = {k: p[k] for k in PROGRESS_KEYS if k in p}
                self._opened()
            self.beats.append(res)
            if res in SERVER_REFUSALS and res not in RATE_LIMITED:
                self.beats_off = True                                   # a 429 says wait: the next heartbeat is tried; any other refusal ends them
            return True

    def _deliver(self, p, once: bool = False):
        """Send one report; when the site answers 400 to one that carries the progress numbers (an older route that does not know them: BUILDER rule 4), send it again without them and leave them
        out for the rest of this run. Returns (the result word, the report as finally sent)."""
        send = self._send_once if once else self._send
        try:
            res = self._word(send(p))
        except Exception:  # noqa: BLE001
            res = "offline"
        if res == "refused" and not self.progress_off and any(k in p for k in PROGRESS_KEYS):
            self.progress_off = True
            p = {k: v for k, v in p.items() if k not in PROGRESS_KEYS}
            try:
                res = self._word(send(p))
            except Exception:  # noqa: BLE001
                res = "offline"
        return res, p

    def set_progress(self, nums) -> None:
        """The numbers as the engine last said them (whole numbers, in range); the next report carries them."""
        self.progress = clean_progress(nums)

    def clear_progress(self) -> None:
        self.progress = {}

    def progress_due(self) -> bool:
        """The numbers have changed since the site last took them, and the run is still going."""
        return bool(self.progress) and not self.progress_off and not self.final and bool(self.sent) and self.progress != self._progress_sent

    def forward(self, line, *, hold_done: bool = True) -> None:
        """One line of the engine's --report-file. Only state, counts and a closed code are read from it. With hold_done the engine's `done` of a PLAN (the draft is made, the film is not) is kept back:
        the site hears `done` only when the film is built."""
        if not isinstance(line, dict) or line.get("state") not in REPORT_STATES:
            return
        st = line["state"]
        counts = _clean_counts(line)                    # whole numbers within the caps; a float or an over-large number is made right, not allowed to drop the report
        if st == "done" and hold_done:
            self.counts.update(counts)
            return
        code = line.get("error_code") if st == "failed" else None
        self.step(st, error_code=(code if code in ERROR_CODES else "crash") if st == "failed" else None, **counts)

    def fail(self, code: str) -> None:
        self.step("failed", error_code=code if code in ERROR_CODES else "crash")           # step opens the run first (planning) when the site never took an opening report

    def cancel(self) -> None:
        if self.started and not self.final:
            self.step("cancelled")


REMEMBERED_KEY = "*names"     # in request-folders.json next to the project ids: {folder name: the folder last chosen for it}. A project id from the site never starts with "*".


class FolderMap:
    """Which real folder on THIS computer each folder NAME of a request means: {project_id: {name: path}}. It lives in one file here and goes nowhere: no function of this module sends it."""

    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self._lock = threading.Lock()
        self._map: dict = {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8")) if self.path and self.path.is_file() else {}
            if isinstance(data, dict):
                self._map = {str(k): {str(n): str(v) for n, v in m.items()} for k, m in data.items() if isinstance(m, dict)}
        except Exception:  # noqa: BLE001
            self._map = {}

    def set(self, project_id: str, name: str, folder) -> None:
        with self._lock:
            self._map.setdefault(project_id, {})[name] = str(folder)
            self._map.setdefault(REMEMBERED_KEY, {})[name] = str(folder)       # walk 5 A3: the next request with the same folder name starts with this folder
            if self.path:
                try:
                    self.path.parent.mkdir(parents=True, exist_ok=True)
                    self.path.write_text(json.dumps(self._map, indent=1, ensure_ascii=False), encoding="utf-8")
                except OSError:
                    pass                                # kept for this session; the next press asks again

    def get(self, project_id: str) -> dict:
        """The folders for ONE request: what the person chose for it, plus (walk 5 A3) the folder they chose last time for any name of the same spelling, while that folder is still there. The request's own choice always wins."""
        with self._lock:
            out = {n: v for n, v in self._map.get(REMEMBERED_KEY, {}).items() if os.path.isdir(v)}
            out.update(self._map.get(project_id, {}))
            return out

    def chosen(self, project_id: str, names) -> dict:
        """{name: True/False} for the page: has the person chosen a folder for this name? (never the path)"""
        have = self.get(project_id)
        return {n: n in have for n in names}


class RequestSettings:
    """The few choices the person makes for Plan, kept in one small file in the work folder (like FolderMap's): today only whether quiet stretches are listened to again. Stays on this computer: no
    function of this module sends it. A missing, damaged or odd file means the default (on)."""
    SCHEMA = "ryagram.app-request-settings/0"

    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self._lock = threading.Lock()
        self._hole = True
        self._auto: list = []                          # FACES 12-06: ids of the requests whose "Build automatically when the plan is ready" is on (off unless listed); kept here, never sent
        try:
            data = json.loads(self.path.read_text(encoding="utf-8")) if self.path and self.path.is_file() else {}
            if isinstance(data, dict) and data.get("schema") == self.SCHEMA and data.get("hole_pass") is False:
                self._hole = False
            if isinstance(data, dict) and data.get("schema") == self.SCHEMA and isinstance(data.get("auto_build"), list):
                self._auto = [x for x in data["auto_build"] if isinstance(x, str) and re.fullmatch(r"[0-9A-Za-z_-]{1,64}", x)][-AUTO_CAP:]
        except Exception:  # noqa: BLE001
            self._hole = True
            self._auto = []

    @property
    def hole_pass(self) -> bool:
        with self._lock:
            return self._hole

    def set_hole_pass(self, on: bool) -> None:
        with self._lock:
            self._hole = bool(on)
            self._save()

    def auto_build(self, project_id) -> bool:
        with self._lock:
            return project_id in self._auto

    def set_auto_build(self, project_id: str, on: bool) -> None:
        with self._lock:
            have = [x for x in self._auto if x != project_id]
            self._auto = (have + [project_id])[-AUTO_CAP:] if on else have
            self._save()

    def _save(self) -> None:
        if self.path:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_name(self.path.name + ".tmp")
                body = {"schema": self.SCHEMA, "hole_pass": self._hole}
                if self._auto:
                    body["auto_build"] = list(self._auto)
                tmp.write_text(json.dumps(body, indent=1), encoding="utf-8")
                HELD.replace(tmp, self.path)
            except OSError:
                pass                                # kept for this session; the next start reads the old file


class RunRefused(ValueError):
    """A plain sentence for the person (the maker shows it as a Problem)."""


#: The engine flags the runner needs. An engine without them refuses the command (rc 2), which would be reported as the wrong thing: so they are looked for in the engine's own help first.
ENGINE_FLAGS = ("--report-file", "--project", "--preview", "--request-sha256")
OLD_ENGINE_WORDS = "This version of the Ryagram engine is too old to make compilations. Update the engine."
PAGE_GRACE_S = 60          # a plan waiting for Build is held open on the site only while the page has asked about it within this many seconds (the page asks every 10 s while it is open)
DRAFT_MAX_S = 6000         # 100 minutes: well before the site's 2 hours after which it marks a run stale and refuses `building` and `done`
HEARTBEAT_S = 600          # a long run says "still going" every 10 minutes, so the site's 2 hour stale rule never trips while the film is still being made here
RECOVER_MAX_AGE_S = 3 * 86400
OPEN_NAME = "request-open-run.json"
FILMS_NAME = "request-films.json"      # v17: which film file (its name only, inside the films folder) each finished request made on THIS computer; read by the Play-it-here door, never sent
FILMS_KEEP = 300
NOT_HERE_WORDS = "This film is not on this computer. A film plays only on the computer that made it."


def plain_film_name(v) -> bool:
    """A film file name as the app writes one: letters and the like, no folder part of any kind, ends in .mp4."""
    return isinstance(v, str) and 0 < len(v) <= 200 and v == Path(v).name and not any(c in v for c in "/:" + chr(92)) and v.lower().endswith(".mp4") and v not in (".mp4", "..mp4")
PLAN_KEEP = 3              # a request keeps this many Plan work folders (the newest); older ones are removed when a new Plan starts


def _norm(p) -> Path:
    """A folder as one comparable path: resolved (links, `..`) and case-folded on Windows."""
    try:
        q = Path(p).resolve()
    except (OSError, RuntimeError):
        q = Path(p)
    return Path(os.path.normcase(str(q)))


def plan_command(python, reqfile, wd, out, model, report_file, project_id, pairs, sha256, progress_file=None, no_hole_pass=False) -> list:
    """The engine's command line for a Plan. `sha256` is the SITE's own fingerprint of the request (the row's sha256): the engine refuses --report-file without it and uses it in every report. Every option carries its value as `--flag=value` and the request file comes after `--`, so no value (a path, a folder name) can ever be read as an option."""
    cmd = [str(python), "-m", "ryagram.local", "draft-request", f"--work-dir={wd}", f"--out={out}", f"--model={model}", f"--report-file={report_file}", f"--project={project_id}", f"--request-sha256={sha256}", "--preview"]
    cmd += [f"--folder={n}={path}" for n, path in pairs]
    if progress_file:
        cmd.append(f"{PROGRESS_FLAG}={progress_file}")
    if no_hole_pass is True:
        cmd.append(HOLE_FLAG)                                   # v19: a plain switch (no value); the caller passes True only when the person switched the second listen off and the engine's help lists the flag
    return cmd + ["--", str(reqfile)]


def build_own_files(edit_file, film) -> list:
    """The files a build reads or writes, none of which may be its progress file: the edit list, the film and the film's receipt (the engine's own refusal list)."""
    return [Path(edit_file), Path(film), Path(film).with_suffix(".receipt.json")]


def _is_one_of(path, files) -> bool:
    try:
        me = Path(path).resolve()
        return any(me == Path(f).resolve() for f in files)
    except (OSError, ValueError):
        return True                                             # cannot tell: no progress file rather than a risk to a film


def build_command(python, edit_file, work_dir, film, media, progress_file=None) -> list:
    """The engine's command line for a Build, written the same way as plan_command."""
    cmd = [str(python), "-m", "ryagram.local", "build-edit", f"--work-dir={work_dir}", f"--out={film}"]
    cmd += [f"--media={m}" for m in media]
    if progress_file and not _is_one_of(progress_file, build_own_files(edit_file, film)):
        cmd.append(f"{PROGRESS_FLAG}={progress_file}")          # never the film, its receipt or the edit list (the engine refuses those too; the app never passes --previous or --slide-pieces)
    return cmd + ["--", str(edit_file)]


# ---------------------------------------------------------------------------------------------------- v10: how many places were found, and the film's own name
# Both are for THIS computer's page only. The count is numbers and fixed sentences (never a file name, folder or word of the request); the film's name is never part of any report to the site (the
# report body can only hold the route's own keys).
FILM_PHRASE_MAX = 60
FILM_FALLBACK = "Compilation"
_DEVICE = re.compile(r"(con|prn|aux|nul|com[0-9\u00b9\u00b2\u00b3]|lpt[0-9\u00b9\u00b2\u00b3])", re.IGNORECASE)      # the names Windows keeps for devices
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_SHOWING = re.compile(r"Showing [0-9]+ of [0-9]+ places?, [0-9]+( min( [0-9]+ s)?| s) of [0-9]+( min( [0-9]+ s)?| s)")      # the engine's fixed preview line (compilation_cut.summary_line)


def film_phrase_part(phrase) -> str:
    """The phrase made into plain words for a file name: letters, digits and single spaces only (any language), at most FILM_PHRASE_MAX characters. Never a separator, a dot, a reserved character, an
    invisible mark or a trailing space. A Windows device name (NUL, CON, COM1 ...) gets a word in front; nothing usable left gives 'Compilation'."""
    if not isinstance(phrase, str):
        return FILM_FALLBACK
    s = unicodedata.normalize("NFC", phrase)
    s = re.sub("['\u2018\u2019\u02bc]", "", s)                       # don't -> dont
    s = "".join(ch if (ch.isalnum() or ch == " ") else " " for ch in s)
    s = " ".join(s.split())
    if not s:
        return FILM_FALLBACK
    if _DEVICE.fullmatch(s):
        s = "Film " + s
    return s[:FILM_PHRASE_MAX].rstrip() or FILM_FALLBACK


def film_file_name(phrase, day, taken) -> str:
    """'<phrase> <date>.mp4', or '<phrase> <date> (2).mp4', '(3)' ... when `taken(name)` says the name is in use. `day` is YYYY-MM-DD."""
    base = film_phrase_part(phrase) + " " + (day if isinstance(day, str) and _DAY.fullmatch(day) else time.strftime("%Y-%m-%d"))
    name, n = base + ".mp4", 2
    while taken(name) and n < 1000:
        name, n = f"{base} ({n}).mp4", n + 1
    if taken(name):
        raise RunRefused("There are too many films with this name in the films folder. Move some away, then try again.")
    return name


def film_taken(out_dir):
    """taken(name) for a films folder: the name is in use when a file has it (any letter case, as Windows sees it) or when one starts with its name and a dot (the receipt the engine keeps beside a film)."""
    try:
        names = [p.name.lower() for p in Path(out_dir).iterdir()]
    except OSError:
        names = []

    def taken(name):
        low = name.lower()
        stem = low[:-4] if low.endswith(".mp4") else low
        return any(n == low or n.startswith(stem + ".") for n in names)
    return taken


def _plain_count(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def showing_line(lines):
    """The engine's 'Showing 6 of 41 places, 28 s of 3 min 12 s' line, found among the lines it printed (the last one), or None. Only a line of exactly that fixed shape: nothing else is ever passed on."""
    if not isinstance(lines, (list, tuple)):
        return None
    got = None
    for x in lines:
        if isinstance(x, str) and len(x) <= 200 and _SHOWING.fullmatch(x.strip()):
            got = x.strip()
    return got


_SHOWING_PARTS = re.compile(r"Showing ([0-9]+) of ([0-9]+) places?, ([0-9]+(?: min(?: [0-9]+ s)?| s)) of ([0-9]+(?: min(?: [0-9]+ s)?| s))")


def showing_words(line):
    """The engine's fixed preview line in plain words, from its four numbers only: 'Showing 6 of 41 places, 28 s of 3 min 12 s' -> 'The short preview uses 6 of the 41 places, 28 s of the 3 min 12 s.'
    The preview is the first places of the draft, trimmed, at most 30 s; the second pair is the length of ALL the places the draft holds. '' when the line is not of that fixed shape."""
    line = showing_line([line])
    m = _SHOWING_PARTS.fullmatch(line) if line else None
    if not m:
        return ""
    n, total, secs, secs_total = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4)
    places = ("the 1 place" if total == 1 else f"all {total} places") if n == total else f"{n} of the {total} places"
    time_ = f"all {secs_total}" if secs == secs_total else f"{secs} of the {secs_total}"
    return f"The short preview uses {places}, {time_}."


def count_videos(edit):
    """How many different videos a draft's clips come from (by the file names in the draft, each once), or None when it cannot say."""
    clips = edit.get("clips") if isinstance(edit, dict) else None
    if not isinstance(clips, list):
        return None
    seen = {c["file_name"].replace("\\", "/").lower() for c in clips if isinstance(c, dict) and isinstance(c.get("file_name"), str) and c["file_name"].strip()}
    return len(seen) or None


def match_count_view(places, clips, videos, showing=None):
    """What the card says after Plan, in plain words, from numbers only. `places`: how many places say the phrase; `clips`: how many the draft holds (fewer when a film has a cap); `videos`: how many
    different videos the draft's clips come from. None when `places` is not a count. No places gives the existing closed words for 'your videos do not say it'."""
    p, c, v = _plain_count(places), _plain_count(clips) or None, _plain_count(videos) or None
    if p is None:
        return None
    s = lambda n, one, many: one if n == 1 else many      # noqa: E731
    if p == 0:
        words = words_for("not_said")[0]
    elif c is not None and c < p:
        held = "the first place" if c == 1 else f"the first {c} places"
        words = f"Found {p} places. The draft holds {held}" + (f", from {v} {s(v, 'video', 'videos')}." if v else ".")
    else:
        words = f"Found {p} {s(p, 'place', 'places')}" + ((" in 1 video" if v == 1 else f" across {v} videos") if v else "") + "."
    return {"places": p, "videos": v, "words": words, "shown": showing_words(showing) if p else ""}


# ---------------------------------------------------------------------------------------------------- AUTOPILOT 12-13: a SERIES Short request
# CONNECT's set_series_short_request saves a request whose "series" part says which Short to make (L-Ai connect-series-shorts-1213). Such a request is NEVER a phrase search: its phrase slot only holds
# a label (the topic, the typed phrase, "Signature phrases"). The app reads "series" first. A word counter runs the engine's own `word-counter` command on the person's library (Plan = --plan-only,
# Build = the Short); the other templates are said in words and not run from a request yet. The report of a word counter carries hits_confirmed (has a person played and ticked every hit).
SERIES_TEMPLATES = ("cooking", "history", "history-counter", "word-counter", "amv")
SERIES_NAMES = {"cooking": "cooking", "history": "history", "history-counter": "history counter", "word-counter": "word counter", "amv": "music video"}
TITLE_LOOKS = ("sunny", "history", "cooking", "counter", "science", "plain")
MAX_POLITICIANS = 6
HOOK_MAX = 90
NARRATION_MAX = 300
SERIES_PHRASE_MAX = 100
_DAYISH = re.compile(r"^(19[0-9]{2}|20[0-9]{2})(-(0[1-9]|1[0-2])(-(0[1-9]|[12][0-9]|3[01]))?)?$")      # 1900 to 2099, the engine's own years (CC1 12-14 LOW)
_PERSON_BAD = re.compile(r"[\x00-\x1f\x7f|=<>\\/:]")
SERIES_NOT_HERE = "The app cannot make a {name} Short from a request yet: only a word counter runs from here. Nothing was run."
SERIES_BAD = "This Short request could not be read: {why} Ask your AI to write it again."
SERIES_NO_ENGINE = "This version of the Ryagram engine cannot make a word counter Short. Update the engine."
SERIES_NO_LIBRARY = "A word counter needs your library, and this computer has no library index yet. Add footage to your library first."
SERIES_TITLE_LABEL = "Title card (open on the title card; off: the Short starts straight on the first clip)"
SERIES_HOOK_LABEL = "Hook caption (the title as words over the first 2 seconds)"
SERIES_PICK_CHANGED = "You picked another phrase since the plan was made. Press Plan again."
SERIES_SHARE_LOCKED = "Play and tick every clip in the hit list before you share this Short. The hit list is in the folder beside the film."
# AUTOPILOT 12-14 (Ryan): every word counter Short has ONE container that unifies its clips. The ids, words and rules are CONNECT's word_counter.container (connect-core/tools.ts at b8dea68b), which are the
# engine's (ryagram/local/word_counter.py at 4b16d850), no more and no fewer. With none, Plan shows the containers the person's library supports (the engine's list) and nothing is made until they pick.
CONTAINER_TERMS = {"obama-1": "first term", "obama-2": "second term", "trump-1": "first term", "trump-2": "second term", "biden-1": "term"}
CONTAINER_CAMPAIGNS = {"obama-2008": "2008 campaign", "obama-2012": "2012 campaign", "trump-2016": "2016 campaign", "trump-2020": "2020 campaign", "trump-2024": "2024 campaign", "biden-2020": "2020 campaign"}
CONTAINER_EVENT_SETS = {"state-of-the-union": "State of the Union addresses", "weekly-address": "Weekly Addresses", "rallies": "rallies", "troops": "speeches to the troops",
                        "press-conferences": "press conferences", "debates": "debates", "inaugural": "inaugural addresses"}
CONTAINER_FORMAT = re.compile(r"^(?:year:(?:19|20)[0-9]{2}|term:[a-z]+-[0-9]|campaign:[a-z]+-[0-9]{4}|events:[a-z-]+(?:/(?:19|20)[0-9]{2})?|speedrun:60)$")
# AUTOPILOT 12-14 (Ryan): a SPEED RUN is a container that is a time limit (engine 9013ac48: the fastest clean hits from all of one politician's footage, cut tight, under a minute), and the CONTEXT
# TAIL is a box (default off) that runs each clip on to the end of its sentence (at most 6 s). The words are the engine's; a speed run is never cut with the context tail.
SPEEDRUN = "speedrun:60"
SPEEDRUN_WORDS = "under a minute"
CONTEXT_TAIL_LABEL = "Context tail (each clip runs on to the end of its sentence, at most 6 s, so you hear what was said)"
_GENERIC = set("make sure promise promised going gonna want wanted need needed let tell told know think say said get got go come keep give take do done ever never always believe hope look".split())
_SMALL = set("a an the and or but of to in on at for with by from as is are was were be been it its this that these those i you he she we they me him her us them my your his our their so if then "
             "than not no do does did have has had will would can could just very there here what which who whom when where why how all any some uh um oh".split())
SERIES_TAIL_CHANGED = "You changed the context tail since the plan was made. Press Plan again."
SERIES_SPEED_TAIL = "A speed run is cut tight, so the context tail stays off."
SERIES_OLD_SPEED = "This version of the Ryagram engine cannot make a speed run. Update the engine."
SERIES_OLD_TAIL = "This version of the Ryagram engine has no context tail. Update the engine."


def generic_phrase(phrase) -> bool:
    """The engine's rule (word_counter.generic_phrase): every word of the phrase is a small word or one of the generic ones (make sure, I promise, we will): the context tail is suggested for it."""
    if not isinstance(phrase, str):
        return False
    ws = [t for t in (re.sub(r"[^a-z0-9']", "", x.lower().replace("\u2019", "'")).strip("'") for x in phrase.split()) if t]      # the engine's norm_phrase
    return bool(ws) and all(w in _SMALL or w in _GENERIC for w in ws)


CONTAINER_MAX = 40
CONTAINER_MAX_DAYS = 366
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SERIES_CONTAINER_CHANGED = "You picked another container since the plan was made. Press Plan again."
SERIES_CHOOSE_CONTAINER = "Pick what unifies the clips (one year, one term, one campaign or one kind of event), then press Plan again. Nothing was made."


def is_series(req) -> bool:
    """A request that carries a series part (whatever is in it): it is never run as a phrase search."""
    return isinstance(req, dict) and "series" in req


def _person_ok(p) -> bool:
    return isinstance(p, str) and 0 < len(p.strip()) <= 80 and not p.strip().startswith("-") and not _PERSON_BAD.search(p) and not _PATHISH.search(p) and not _LINKISH.search(p)


def _words_ok(s, limit) -> bool:
    return isinstance(s, str) and 0 < len(s.strip()) <= limit and not s.strip().startswith("-") and not re.search(r"[\x00-\x1f\x7f]", s) and not _PATHISH.search(s) and not _LINKISH.search(s)


def _day_bounds(s):
    """('YYYY-MM-DD' first day, last day) of a year, a month or a day; None when not one."""
    if not isinstance(s, str) or not _DAYISH.match(s):
        return None
    y, m, d = (s.split("-") + [None, None])[:3]
    if d:
        return s, s
    if m:
        return f"{y}-{m}-01", f"{y}-{m}-31"
    return f"{y}-01-01", f"{y}-12-31"


def _last_day(y: int, m: int) -> int:
    import calendar
    return calendar.monthrange(y, m)[1]


def _real_bounds(s):
    """('YYYY-MM-DD' first day, last day) with the month's real last day (CONNECT's dateBounds); None when not a date."""
    b = _day_bounds(s)
    if b is None:
        return None
    y, m, d = (s.split("-") + [None, None])[:3]
    if m and not d:
        return b[0], f"{y}-{m}-{_last_day(int(y), int(m)):02d}"
    if d:
        try:
            import datetime as _dt
            _dt.date.fromisoformat(s)
        except ValueError:
            return None
    return b


def container_must(spec, people) -> tuple:
    """(True, the words a title must contain) for one of the engine's containers, or (False, why) in words (CONNECT's containerMust). A term or a campaign belongs to ONE politician, by last name."""
    if not isinstance(spec, str) or len(spec) > CONTAINER_MAX or not CONTAINER_FORMAT.match(spec):
        return False, ("that is not a container. Write one of: year:2017, term:trump-1, campaign:trump-2020, events:weekly-address, events:rallies/2020 (event sets: "
                       + ", ".join(CONTAINER_EVENT_SETS) + ").")
    kind, rest = spec.split(":", 1)
    if kind == "speedrun":
        if len(people) != 1:
            return False, "a speed run is one politician."
        return True, SPEEDRUN_WORDS
    if kind == "year":
        return True, rest
    if kind in ("term", "campaign"):
        table = CONTAINER_TERMS if kind == "term" else CONTAINER_CAMPAIGNS
        if len(people) != 1:
            return False, f"a {kind} belongs to one politician: choose a year or an event set for more than one."
        who = (people[0].strip().split() or [""])[-1].lower()
        own = [k for k in table if k.startswith(who + "-")]
        if rest not in own:
            return False, f"{kind}:{rest} is not one of this politician's {kind}s ({', '.join(kind + ':' + k for k in own) or 'none known for them'})."
        return True, table[rest]
    name = rest.split("/", 1)[0]
    if name not in CONTAINER_EVENT_SETS:
        return False, f"'{name[:30]}' is not an event set: choose one of {', '.join(CONTAINER_EVENT_SETS)}."
    return True, CONTAINER_EVENT_SETS[name]


def container_open(w) -> bool:
    """A word counter request with no container yet (CONNECT's container_open): no container, and not a date range of its own (both ends, without signature)."""
    return isinstance(w, dict) and not (isinstance(w.get("container"), str) and CONTAINER_FORMAT.match(w["container"])) and \
        not (isinstance(w.get("date_from"), str) and isinstance(w.get("date_to"), str) and w.get("signature") is not True)


def series_problem(s) -> str | None:
    """None when a request's series part is one the app can read (the same rules CONNECT's tool writes by), else the reason in words."""
    if not isinstance(s, dict):
        return "the Short's settings are not a record."
    t = s.get("template")
    if t not in SERIES_TEMPLATES:
        return "the kind of Short is not one Ryagram makes."
    for k in ("title_card", "hook_caption"):
        if s.get(k) is not None and not isinstance(s.get(k), bool):
            return f"{k} is not yes or no."
    if s.get("hook") is not None and not _words_ok(s["hook"], HOOK_MAX):
        return f"the hook is not plain words of at most {HOOK_MAX} letters."
    if s.get("title_look") is not None and s["title_look"] not in TITLE_LOOKS:
        return "the title look is not one of " + ", ".join(TITLE_LOOKS) + "."
    if t != "word-counter":
        return None
    w = s.get("word_counter")
    if not isinstance(w, dict):
        return "a word counter needs the politician and a phrase (or signature phrases)."
    people = w.get("politician")
    if not isinstance(people, list) or not 1 <= len(people) <= MAX_POLITICIANS or not all(_person_ok(p) for p in people):
        return f"name 1 to {MAX_POLITICIANS} politicians, in plain words."
    if len({p.strip().lower() for p in people}) != len(people):
        return "each politician is named once."
    lo = hi = None
    for k in ("date_from", "date_to"):
        if w.get(k) is not None:
            b = _real_bounds(w[k])
            if b is None:
                return "a date is a year (2021), a month (2021-03) or a day (2021-03-06)."
            lo, hi = (b[0], hi) if k == "date_from" else (lo, b[1])
    if lo and hi and lo > hi:
        return "the date range ends before it starts."
    sig, phrase = w.get("signature") is True, w.get("phrase")
    must = None                                     # the container (AUTOPILOT 12-14, CONNECT's rules in the same order and words)
    if w.get("container") is not None:
        ok, must = container_must(w["container"], [p.strip() for p in people])
        if not ok:
            return must
        if w["container"] == SPEEDRUN and (lo or hi):
            return "a speed run reads all their public-domain footage: leave date_from and date_to out."
        if (lo or hi) and not sig:
            return "a container sets the dates itself: leave date_from and date_to out. They are only allowed with signature true, where they choose the footage read for the phrases."
    elif not sig and (lo or hi):
        if not (lo and hi):
            return "a date range with no container needs both date_from and date_to, and is at most a year. Or choose a container."
        import datetime as _dt
        if (_dt.date.fromisoformat(hi) - _dt.date.fromisoformat(lo)).days > CONTAINER_MAX_DAYS:
            return "a date range is a container only when it is at most a year. For longer, choose a term or a campaign (term:..., campaign:...) or an event set (events:...)."
        y0 = lo[:4]
        must = y0 if (lo, hi) == (f"{y0}-01-01", f"{y0}-12-31") else f"{_MONTHS[int(lo[5:7]) - 1]} {int(lo[8:])}, {y0}"
    hook = s.get("hook")
    if hook is not None and must is None:
        return "a custom title must contain the container's words, so the container comes first (or the title is left out)."
    if hook is not None and must.lower() not in hook.lower():
        return f"the title must name the container the clips come from: put '{must}' in it."
    if w.get("signature") is not None and not isinstance(w.get("signature"), bool):
        return "signature is not yes or no."
    if phrase is not None and not _words_ok(phrase, SERIES_PHRASE_MAX):
        return f"the phrase is not plain words of at most {SERIES_PHRASE_MAX} letters."
    if sig == (phrase is not None):
        return "give either a phrase to count or signature phrases, not both and not neither."
    if sig and len(people) != 1:
        return "signature phrases are found for one politician at a time."
    if w.get("add_narration") is not None and not _words_ok(w["add_narration"], NARRATION_MAX):
        return f"the narration is not plain words of at most {NARRATION_MAX} letters."
    if w.get("context_tail") is not None and not isinstance(w.get("context_tail"), bool):
        return "context_tail is not yes or no."
    if w.get("context_tail") is True and w.get("container") == SPEEDRUN:
        return "a speed run is cut tight: leave the context tail off."
    return None


def series_card(s) -> dict:
    """What the request list shows of a series part: plain words only (the problem, when it cannot be read)."""
    why = series_problem(s)
    if why:
        return {"template": "", "name": "Short", "problem": why}
    out = {"template": s["template"], "name": SERIES_NAMES[s["template"]], "title_card": s.get("title_card") is True, "hook_caption": s.get("hook_caption") is True}
    if s["template"] == "word-counter":
        w = s["word_counter"]
        out["politicians"] = [p.strip() for p in w["politician"]]
        out["phrase"] = w.get("phrase") or ""
        out["signature"] = w.get("signature") is True
        out["dates"] = " to ".join(x for x in (w.get("date_from") or "", w.get("date_to") or "") if x) if (w.get("date_from") or w.get("date_to")) else ""
        out["container"] = w.get("container") or ""
        out["container_open"] = container_open(w)
        out["narration"] = w.get("add_narration") is not None
        out["context_tail"] = w.get("context_tail") is True
        out["context_tail_suggested"] = generic_phrase(w.get("phrase"))
    return out


def word_counter_command(python, library, s, *, title_card: bool, hook_caption: bool, pick=None, plan_only: bool, films_dir=None, work_dir=None, container=None, context_tail=None) -> list:
    """The engine's command line for a word counter request (series part `s`, already checked by series_problem). Every option is written `--flag=value`, so no politician, phrase or path can ever be
    read as an option. Plan passes --plan-only; Build passes the films and work folders. With signature phrases the person's pick (1 to 5) is passed, the first one until they choose.
    The container is the request's own, else the one the person picked from the engine's list (`container`); with none, the engine lists the containers and makes nothing.
    The context tail is the person's choice on the card (`context_tail`), else the request's own; never with a speed run."""
    w = s["word_counter"]
    cmd = [str(python), "-m", "ryagram.local", "word-counter", f"--library={library}"]
    cmd += [f"--politician={p.strip()}" for p in w["politician"]]
    box = w.get("container") or container
    if box:
        cmd.append(f"--container={box}")
    if w.get("date_from"):
        cmd.append(f"--from={w['date_from']}")
    if w.get("date_to"):
        cmd.append(f"--to={w['date_to']}")
    if w.get("signature") is True:
        cmd += ["--signature", f"--pick={int(pick or 1)}"]
    else:
        cmd.append(f"--phrase={w['phrase'].strip()}")
    if s.get("hook"):
        cmd.append(f"--hook={s['hook'].strip()}")
    narration = w.get("add_narration")
    cmd.append("--title-card" if (title_card or narration) else "--no-title-card")      # a narration line is spoken over the title card, so the card is on with it
    cmd.append("--hook-caption" if hook_caption else "--no-hook-caption")
    if narration:
        cmd.append(f"--add-narration={narration.strip()}")
    if (context_tail if context_tail is not None else w.get("context_tail") is True) and box != SPEEDRUN:
        cmd.append("--context-tail")
    if plan_only:
        cmd.append("--plan-only")
    else:
        cmd += [f"--films-dir={films_dir}", f"--work-dir={work_dir}"]
    return cmd


_WC_SIG = re.compile(r"^\s*([1-5])\. \"(.{1,100})\": ([0-9]+) times in ([0-9]+) recordings")
_WC_PERSON = re.compile(r"^.{1,80}: '.{1,100}' ([0-9]+) time\(s\) in ([0-9]+) recording\(s\)$")
_WC_ABOUT = re.compile(r"^about ([0-9]+) s, ([0-9]+) of ([0-9]+) clips shown$")
_WC_MADE = re.compile(r"^made (.+\.mp4) \(([0-9]+) s\); hit list: ")
_WC_BOX = re.compile(r"^\s+(\S{1,40})\s+([0-9]+) hit\(s\) in ([0-9]+) recording\(s\), about ([0-9]+) s, (enough|too few for a Short): \"(.{1,140})\"$")
_WC_CHOOSE = "Nothing was made: choose a container."


def word_counter_containers(lines, people) -> list | None:
    """The engine's list of containers when none was named ([{spec, hits, recordings, seconds, enough, title}], tightest first, as the engine ordered them), or None when it did not print one.
    Only containers the request rules take (container_must) are kept; the titles are the person's own library's words, shown on this computer only, never sent."""
    lines = [x for x in (lines if isinstance(lines, (list, tuple)) else []) if isinstance(x, str)]
    if _WC_CHOOSE not in (x.strip() for x in lines):
        return None
    out = []
    for x in lines:
        m = _WC_BOX.match(x.rstrip())
        if m and container_must(m.group(1), people)[0] and len(out) < 40:
            out.append({"spec": m.group(1), "hits": int(m.group(2)), "recordings": int(m.group(3)), "seconds": int(m.group(4)), "enough": m.group(5) == "enough", "title": _text(m.group(6), 140)})
    return out


def word_counter_plan_view(lines) -> dict | None:
    """What a word counter Plan printed, as numbers and the signature phrases (the person's own library's words, shown on this computer only, never sent): {found, shown, seconds, recordings,
    suggestions}. None when the fixed 'about N s, X of Y clips shown' line is missing."""
    about, recordings, sugg = None, 0, []
    for x in lines if isinstance(lines, (list, tuple)) else []:
        if not isinstance(x, str):
            continue
        m = _WC_SIG.match(x)
        if m:
            sugg.append({"n": int(m.group(1)), "phrase": _text(m.group(2), 100), "count": int(m.group(3)), "recordings": int(m.group(4))})
            continue
        m = _WC_PERSON.match(x.strip())
        if m:
            recordings += int(m.group(2))
            continue
        m = _WC_ABOUT.match(x.strip())
        if m:
            about = m
    if not about:
        return None
    seconds, shown, found = int(about.group(1)), int(about.group(2)), int(about.group(3))
    s = lambda n, one, many: one if n == 1 else many      # noqa: E731
    words = (f"Found {found} {s(found, 'time', 'times')}" + (f" in {recordings} {s(recordings, 'recording', 'recordings')}" if recordings else "") + "." +
             (f" The Short shows {shown} of them, about {seconds} s." if shown < found else f" The Short shows {s(shown, 'it', 'all of them')}, about {seconds} s.")) if found else words_for("not_said")[0]
    return {"places": found, "shown": shown, "seconds": seconds, "recordings": recordings, "suggestions": sugg[:5], "words": words}


def word_counter_not_made(lines) -> str:
    """The engine's own 'Not made: ...' sentence (missing footage says where public-domain copies are kept), cut down and with any path left out; '' when there is none. Shown on this computer only."""
    for x in reversed(lines if isinstance(lines, (list, tuple)) else []):
        if isinstance(x, str) and x.startswith("Not made: "):
            t = _text(x[len("Not made: "):], 400)
            return "" if _PATHISH.search(t) else t
    return ""


def hits_confirmed_of(sidecar) -> bool:
    """True only when the Short's own record lists at least one hit and a person ticked every one heard (word-counter-confirm). Anything unreadable is False."""
    try:
        d = json.loads(Path(sidecar).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    hits = d.get("hits") if isinstance(d, dict) else None
    return isinstance(hits, list) and bool(hits) and all(isinstance(h, dict) and h.get("heard") is True for h in hits)


class _NoLocal:
    """Stands in when a runner was made without a local store: it holds no request, so a local id is simply not on the list."""

    def request_for(self, project_id):
        return None

    def recheck(self, project_id, sha):
        return "changed"

    def folders_dropped(self, project_id):
        return False

    def folders_over_cap(self, project_id):
        return False


class RequestRunner:
    """Plan and Build for one listed request, on this computer. `plan` runs `python -m ryagram.local draft-request ... --preview --report-file ... --project ... --request-sha256 ...`; `build` runs `build-edit` on the draft.
    Every report goes through report_run with the site's own fingerprint, and goes out from a background thread, never from the page's request (an offline report can take ~20 s to give up).
    Injected for tests: popen, kill, send, probe (the engine's help), clock.

    A run the site holds open (planned, waiting for Build) is held only while the person has the page open: the page asks about it every 10 s (`touch`); 60 s without that, or 100 minutes of
    waiting, closes it as `cancelled`. The one open run is also written to a small file here (project id and the site's fingerprint, nothing else); when the app starts, `recover` (called ONCE, by
    make_server, never by the page's questions) reports that run as `cancelled` and removes the file, so a restart never leaves the site refusing the next Plan as busy. It never touches a file that
    belongs to a run this process holds."""

    def __init__(self, airq, signin, folders: FolderMap, *, engine_dir, work_dir, out_dir, python=None, popen=subprocess.Popen, kill=None, poll_s: float = 0.4, send=None,
                 probe=None, clock=time.time, state_file=None, page_grace_s: float = PAGE_GRACE_S, draft_max_s: float = DRAFT_MAX_S, reap_s: float = 5.0, heartbeat_s: float = HEARTBEAT_S, sleep=None, today=None, settings=None, local=None,
                 library=None):
        self.airq, self.signin, self.folders = airq, signin, folders
        self.library = Path(library) if library else None  # AUTOPILOT 12-13: the library index a word counter reads (default: RYAGRAM_LIBRARY_DIR/library.db, else <work>/library/library.db)
        self._series_choice: dict = {}                      # AUTOPILOT 12-13: {project id: {title_card, hook_caption, pick}} the person changed on the card; in memory, never sent
        self.local = local                                  # CONNECT 12-03 (walk 5 A6): the requests written in this app (ryagram_local_requests.LocalRequests), or None
        self.settings = settings if settings is not None else RequestSettings()      # v19: the person's choices for Plan (an in-memory default when no file is given)
        self._today = today or (lambda: time.strftime("%Y-%m-%d"))       # the date in a film's name (injected for tests)
        self.engine_dir, self.work_dir, self.out_dir = Path(engine_dir), Path(work_dir), Path(out_dir)
        self.python = python or sys.executable
        self.popen, self.kill, self.poll_s, self._send = popen, kill, poll_s, send
        self._probe, self.clock, self._sleep = probe, clock, sleep
        self.state_file = Path(state_file) if state_file else None
        self.page_grace_s, self.draft_max_s, self.reap_s, self.heartbeat_s = page_grace_s, draft_max_s, reap_s, heartbeat_s
        self._lock = threading.Lock()
        self._threads: list = []
        self._engine_ok = False
        self._help: dict = {}           # the engine's help text per command, kept to see whether it lists --progress-file
        self._recovered = False         # recover() works once per process (at app start)
        self._tlock = threading.Lock()
        self._burnt: set = set()        # work folders of runs that were cancelled: a killed engine may still hold them, so the next Plan never reuses one
        self.last_seen = clock()
        self.job = None                 # the one run now (or last)
        self._flock = threading.Lock()  # v17: the file of finished films
        self.last_rep = None            # the last run's reporter, so a NEW plan can close it as cancelled

    # --- what the page shows
    def _src(self, project_id):
        """Who holds this request: the local store for an id made in this app (when there is one), else the site's list. A local id is never looked up at the site."""
        if _lr.is_local(project_id):
            return self.local if self.local is not None else _NoLocal()
        return self.airq

    def listing(self, project_id: str) -> dict:
        got = self._src(project_id).request_for(project_id)
        names = [f for f in (got[0].get("folders") or []) if isinstance(f, str)] if got else []
        return {"folders": [{"name": n, "chosen": c} for n, c in self.folders.chosen(project_id, names).items()]}

    def touch(self) -> None:
        """The page asked about the run: it is open."""
        self.last_seen = self.clock()

    def status(self) -> dict:
        j = self.job
        if not j:
            return {"state": "none"}
        out = {k: j[k] for k in ("kind", "state", "error_code", "words", "next", "matches", "clips", "film_seconds") if k in j}
        out["project_id"] = j["project_id"]
        out["reports_not_sent"] = j["rep"].failures
        if j["rep"].last_refusal and j["rep"].last_result in SERVER_REFUSALS:
            out["site_said"] = j["rep"].last_refusal         # a closed word, never the site's own text; the page shows `site_words`
            out["site_words"] = SITE_WORDS[j["rep"].last_refusal]
        elif j["rep"].last_result == "app_refused":
            out["app_said"] = "app_refused"                  # the app's own check refused the report: the site never saw it
            out["app_words"] = APP_WORDS
        if j.get("found") and j["state"] in ("drafted", "building", "built"):
            out["found"] = j["found"]                # how many places were found, in numbers and one fixed sentence; for this computer's page only
        if j["state"] in ("planning", "building") and j.get("progress"):
            out["progress"] = progress_view(j["progress"], j["kind"])        # for THIS computer's page only (it holds the file name); nothing in it is ever reported
        if j.get("auto_built") and j["state"] in ("building", "built"):
            out["auto_built"] = True                  # the card shows the list of matches for review after an automatic Build
        if self._auto_due(j):
            out["auto_due"] = True                    # this plan may be built by the page, once, because the switch was on when it became ready
        if j.get("series") is not None:
            out["series"] = True                      # AUTOPILOT 12-13: a word counter run
            if j["state"] == "built":
                out["hits_confirmed"] = j.get("hits_confirmed") is True      # the card keeps Share shut until every hit is played and ticked
        if j["state"] == "built":
            out["film"] = Path(j["film"]).name        # the name only; the page opens the folder through the maker's own open-folder
        return out

    def busy(self) -> bool:
        """A plan or build of a request is running now (the maker's own Plan and Build do not start meanwhile)."""
        j = self.job
        return bool(j and j.get("state") in ("planning", "building"))

    def _alive(self) -> list:
        with self._tlock:
            self._threads = [t for t in self._threads if t.is_alive()]      # a thread that has finished is forgotten, so the list cannot grow without end
            return list(self._threads)

    def _track(self, t) -> None:
        with self._tlock:
            self._threads = [x for x in self._threads if x.is_alive()] + [t]

    def join(self, timeout=30):
        end = time.time() + timeout
        while True:                                     # a thread may start another (the begin thread starts the watcher): wait until none is left
            alive = self._alive()
            if not alive or time.time() > end:
                return
            alive[0].join(max(0.01, end - time.time()))

    def _bg(self, fn, *a):
        t = threading.Thread(target=lambda: self._guard(fn, *a), daemon=True)
        self._track(t)
        t.start()

    @staticmethod
    def _guard(fn, *a):
        try:
            fn(*a)
        except Exception:  # noqa: BLE001  (a report that cannot go out must not take the thread, or the film, with it)
            pass

    # --- the one open run, on this computer (project id + the site's fingerprint, nothing else)
    def _save_open(self, project_id, sha):
        if not self.state_file:
            return
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(json.dumps({"project_id": project_id, "request_sha256": sha, "at": int(self.clock())}), encoding="utf-8")
        except OSError:
            pass

    def _clear_open(self, ok=True, project_id=None, sha=None):
        """Remove the open-run file. With a run named (project, fingerprint) it goes only when the file holds THAT run: an answer to one run never deletes the file that still holds another (older) one."""
        if ok and self.state_file:
            if project_id is not None:
                try:
                    d = json.loads(self.state_file.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    return
                if not isinstance(d, dict) or d.get("project_id") != project_id or d.get("request_sha256") != sha:
                    return
            try:
                self.state_file.unlink()
            except OSError:
                pass

    def _held(self, pid, sha) -> bool:
        """True when this process holds the run (project, fingerprint): its own job or its last reporter."""
        for j in (self.job, ):
            if j and j.get("project_id") == pid and j.get("sha") == sha:
                return True
        rep = self.last_rep
        return bool(rep is not None and rep.project_id == pid and rep.sha == sha)

    def recover(self) -> bool:
        """Close, as `cancelled`, the run an EARLIER session left open (the file above). It works once per process, at app start (make_server); the page's questions never call it. A file that belongs
        to a run this process holds is left alone. Off the page's thread; if the site cannot be reached the file is kept for the next start; dropped after 3 days. Returns whether a try began."""
        with self._lock:
            if self._recovered:
                return False
            if not self.state_file or not self.state_file.is_file() or self.busy():
                return False
            try:
                d = json.loads(self.state_file.read_text(encoding="utf-8"))
                pid, sha, at = d["project_id"], d["request_sha256"], d.get("at", 0)
                if not (isinstance(pid, str) and _UUID.match(pid) and isinstance(sha, str) and _SHA.match(sha)) or self.clock() - at > RECOVER_MAX_AGE_S:
                    raise ValueError("stale or unreadable")
            except (OSError, ValueError, KeyError, TypeError):
                self._recovered = True
                self._clear_open()
                return False
            if self._held(pid, sha):
                return False                            # this process's own open run: not an earlier session's
            self._recovered = True
        self._bg(self._close_left_open, pid, sha)
        return True

    def _close_left_open(self, pid, sha):
        """The start-up close, up to RETRY_TRIES tries. A report names the project and the fingerprint, never a run, so the site closes whichever run is open for them: before EACH try, if this process has
        itself started a run of that request meanwhile (the person pressed Plan while a try was waiting), the close stops and sends nothing more, and the file is left to that newer run (never cleared here).
        A server refusal is an answer: the file goes. No answer on every try: the file is kept for the next start."""
        nap = self._sleep or _nap
        for i in range(max(1, RETRY_TRIES)):
            if self._held(pid, sha):
                return
            res = report_run(self.signin, {"project_id": pid, "request_sha256": sha, "state": "cancelled"}, sha256=sha)
            if res != "offline":
                self._clear_open(True, pid, sha)
                return
            if i < RETRY_TRIES - 1:
                nap(RETRY_WAITS[min(i, len(RETRY_WAITS) - 1)] if RETRY_WAITS else 0)

    # --- the engine must know the flags
    def engine_problem(self):
        """The plain sentence when the engine is too old to make compilations, else None. Looked for in the engine's own help for `draft-request`, before anything runs or is reported. If the help
        cannot be read at all, nothing is claimed here (the run itself will say what went wrong)."""
        if self._engine_ok:
            return None
        try:
            rc, text = (self._probe or self._run_help)()
        except Exception:  # noqa: BLE001
            return None
        if rc != 0:
            return OLD_ENGINE_WORDS if "invalid choice" in text else None          # the command does not exist at all
        if any(f not in text for f in ENGINE_FLAGS):
            return OLD_ENGINE_WORDS
        self._engine_ok = True
        self._help["draft-request"] = text
        return None

    def _can_progress(self, sub: str) -> bool:
        """Does this engine's own help for `sub` list --progress-file? An older engine would refuse the whole command over an option it does not know, so the option is passed only when it is listed."""
        return self._can_flag(sub, PROGRESS_FLAG)

    def _can_flag(self, sub: str, flag: str) -> bool:
        """Does this engine's own help for `sub` list `flag`? (the same look for every optional flag; the help is read once and kept)"""
        if sub not in self._help:
            try:
                rc, text = (self._probe or (lambda: self._run_help(sub)))()
            except Exception:  # noqa: BLE001
                rc, text = 1, ""
            self._help[sub] = text if rc == 0 else ""
        return help_lists_flag(self._help[sub], flag)

    def hole_pass_view(self) -> dict:
        """What the card shows about the second listen to quiet stretches: nothing at all when this engine does not list --no-hole-pass (an older engine has no second listen: old words, no checkbox);
        otherwise the checkbox (default on, saved in the app's settings file) and, only while it is on, the one sentence that listening can take longer."""
        try:
            can = self._can_flag("draft-request", HOLE_FLAG)
        except Exception:  # noqa: BLE001
            can = False
        if not can:
            return {"available": False}
        on = self.settings.hole_pass
        return {"available": True, "on": on, "label": HOLE_LABEL, "note": HOLE_INTRO if on else ""}

    def set_hole_pass(self, on) -> dict:
        """The person's choice (a real yes or no only). It counts from the next Plan on; a Plan already running is not changed."""
        if on is not True and on is not False:
            raise RunRefused("Bad request.")
        self.settings.set_hole_pass(on)
        return self.hole_pass_view()

    @staticmethod
    def _is_song(req) -> bool:
        return isinstance(req, dict) and (req.get("song") is True or req.get("mode") == "song")

    def auto_build_view(self, project_id: str) -> dict:
        """The per-request switch "Build automatically when the plan is ready": only for a plain compilation request this computer holds (a song request, or one not on the list, has none). It is
        saved in the app's own settings file, never sent. The sentence says so only while the switch is on."""
        got = self._src(project_id).request_for(project_id)
        if not got or self._is_song(got[0]) or is_series(got[0]):
            return {"available": False}
        on = self.settings.auto_build(project_id)
        return {"available": True, "on": on, "label": AUTO_LABEL, "note": AUTO_NOTE if on else ""}

    def set_auto_build(self, project_id: str, on) -> dict:
        if on is not True and on is not False:
            raise RunRefused("Bad request.")
        got = self._src(project_id).request_for(project_id)
        if not got:
            raise RunRefused(AUTO_GONE)
        if self._is_song(got[0]):
            raise RunRefused(AUTO_SONG)
        self.settings.set_auto_build(project_id, on)
        return self.auto_build_view(project_id)

    def _auto_wanted(self, job, found) -> bool:
        """At the moment a plan becomes ready (the caller holds the lock): may THIS plan be built by itself? Only when the switch is on for this plain compilation request right now, the page is open
        (it asked within the grace time), the draft found at least one place, and Build's own folder check would pass. Decided once, here, for this plan: a switch turned on later never reaches back."""
        pid = job["project_id"]
        got = self._src(pid).request_for(pid)
        if not got or self._is_song(got[0]) or is_series(got[0]) or not self.settings.auto_build(pid):
            return False
        if not (isinstance(found, dict) and isinstance(found.get("places"), int) and found["places"] >= 1):
            return False
        if self.clock() - self.last_seen > self.page_grace_s:
            return False
        return not self._folder_problem(job["names"], self.folders.get(pid))

    def _auto_due(self, j) -> bool:
        """This plan is waiting for its one automatic Build: decided when the plan was made, not yet taken, and the switch is still on."""
        if not j or j.get("state") != "drafted" or not j.get("auto") or j.get("auto_taken") or j["rep"].final:
            return False
        pid = j["project_id"]
        got = self._src(pid).request_for(pid)
        return bool(got) and not self._is_song(got[0]) and self.settings.auto_build(pid)

    def auto_claim(self, project_id: str) -> None:
        """The page's one automatic Build for this plan. Refused unless the plan was made while the switch was on (see _auto_wanted) and has not been claimed; a claim is used up at once, so a plan gets at
        most one automatic Build whatever happens next."""
        with self._lock:
            j = self.job
            if not j or j["project_id"] != project_id or not self._auto_due(j):
                raise RunRefused(AUTO_REFUSED)
            j["auto_taken"] = True
            j["auto_built"] = True                       # this plan's Build was the automatic one: the card then shows the match list for review once the film is made

    def _run_help(self, sub="draft-request"):
        env = dict(os.environ, PYTHONPATH=str(self.engine_dir), PYTHONIOENCODING="utf-8", NO_PROXY="127.0.0.1,localhost")
        r = subprocess.run([self.python, "-m", "ryagram.local", sub, "--help"], cwd=str(self.engine_dir), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    # --- Plan
    def plan(self, project_id: str, model: str = "base") -> dict:
        src = self._src(project_id)
        cached, seen = src.request_for(project_id), "unknown"
        if cached and not self.busy():
            try:
                seen = src.recheck(project_id, cached[1])     # one more question to the site, off the lock: a request it no longer holds is never run from the cache
            except Exception:  # noqa: BLE001
                seen = "unknown"
        with self._lock:
            if self.job and self.job["state"] in ("planning", "building"):
                raise RunRefused("Something is already running here. Cancel it or wait for it to finish.")
            got = src.request_for(project_id)
            if not got:
                raise RunRefused("That request is not on this computer's list any more. Wait a moment for the list to refresh, then try again.")
            if seen == "changed":
                raise RunRefused("Your AI changed this request since the list was read. The list has been read again: check the folders it shows, then press Plan.")
            if is_series(got[0]):
                self._series_ready(got[0], project_id)  # AUTOPILOT 12-13: a series request is read first and is never a phrase search; a reason not to run is said in words, nothing is reported
            else:
                old = self.engine_problem()
                if old:
                    raise RunRefused(old)               # said before anything runs; nothing is reported to the site
            req, sha = got
            prev = self.last_rep                        # a run left open on the site (planned, never built) is closed before the next one starts
            rep = RunReporter(self.signin, project_id, sha, send=self._send, on_final=lambda ok, _p=project_id, _s=sha: self._clear_open(ok, _p, _s), clock=self.clock, sleep=self._sleep, on_open=None if _lr.is_local(project_id) else (lambda: self._save_open(project_id, sha)))      # a request made here holds nothing open on the site, so no open-run file
            self.last_rep = rep
            rep.older = prev                            # the run before it, until the site has answered its final report: a Plan that is refused or fails at once keeps it owed
            names = [n for n in (req.get("folders") or []) if isinstance(n, str)]
            have = self.folders.get(project_id)
            job = {"kind": "plan", "project_id": project_id, "rep": rep, "state": "planning", "sha": sha, "names": names, "cancelled": False, "phrase": req.get("phrase")}
            self.job = job
            self.touch()
            if is_series(req):
                return self._plan_series(job, req, prev, sha)
            bad = "request_invalid" if src.folders_dropped(project_id) else ("song_request" if req.get("song") is True or req.get("mode") == "song" else self._folder_problem(names, have))
            if bad:
                return self._fail(job, bad, prev, CAP_WORDS if bad == "request_invalid" and src.folders_over_cap(project_id) else None)
            wd = self._fresh_wd(sha)
            pd = self._fresh_plan(wd, sha)
            reqfile = pd / "request.json"
            reqfile.write_text(json.dumps(req, ensure_ascii=False), encoding="utf-8")
            job.update(wd=wd, pd=pd, draft=pd / "draft.json", preview=pd / "draft.preview.json", seen=0, report_file=pd / "report.jsonl", stdout=[])
            job["report_file"].unlink(missing_ok=True)
            job.update(progress_file=(pd / PROGRESS_NAME) if self._can_progress("draft-request") else None, ppos=0, progress=None)
            if job["progress_file"]:
                job["progress_file"].unlink(missing_ok=True)
            off = (not self.settings.hole_pass) and self._can_flag("draft-request", HOLE_FLAG)      # v19: --no-hole-pass only when switched off here and the engine's own help lists it
            cmd = plan_command(self.python, reqfile, wd, job["draft"], model, job["report_file"], project_id, [(n, have[n]) for n in names], sha, job["progress_file"], no_hole_pass=off)
            self._bg(self._begin, job, prev, "planning", {}, cmd)
        return {"started": True}

    def _begin(self, job, prev, first_state, counts, cmd):
        """Off the page's thread: close the earlier open run, tell the site this one has begun (before the long listening starts), then start the engine."""
        left = self._settle(prev if prev is not None else job["rep"].older)    # an earlier run still open on the site is closed first, and an earlier final report the site never answered is sent again (3 tries); until it is, the site holds that run open. Build has no `prev`: the owed chain is the one its Plan's reporter holds
        job["rep"].step(first_state, **counts)         # (the open-run file is written by the reporter, the moment the site first takes a report)
        job["rep"].older = None if job["rep"].opened else left      # the site has taken this run's opening: it has moved on from the older one; otherwise that one is still owed (for Build, the chain its Plan left on this reporter)
        if job["rep"].open_refused:
            self._refused_opening(job, left)            # the site said no to the opening (not open, busy, too many, an earlier run still open ...): the engine is not started, and nothing more is reported
            return
        if job["cancelled"]:                            # Cancel was pressed while the report was going out: the engine never starts
            job["rep"].cancel()
            return
        self._start(job, cmd)

    def _settle(self, prev):
        """Close the earlier run `prev` (cancelled, when it is still open) and send every earlier final report the site never answered, OLDEST first, 3 tries each. Returns the newest one still unanswered
        (its `older` chain holds the rest), or None: those are kept, and tried again by the next Plan, until the site answers them."""
        chain, r = [], prev
        while r is not None and r not in chain and len(chain) < 8:
            chain.append(r)
            r = r.older
        keep = []
        for r in reversed(chain):
            r.cancel()
            r.resend_final()
            if r.final and r.final_lost:
                keep.append(r)
        for i, r in enumerate(keep):
            r.older = keep[i - 1] if i else None
        return keep[-1] if keep else None

    def _refused_opening(self, job, left):
        """The site refused the OPENING report of this run (403 not_open, 409 busy or moved_past, 429 too_many, too_many_runs, too_many_tries, slow_down ...). Nothing is run and nothing more is reported (a
        later report could only be answered `not_running`, which would hide the real reason): the first refusal's own fixed words are shown, with 'Nothing was started on this computer.' before them. The
        open-run file is left alone (an earlier run may still be open there, and the next start closes it), and an earlier final report that is still undelivered is kept to be sent again by the next Plan."""
        with self._lock:
            if self.job is not job:
                return
            if not job["cancelled"]:
                job.update(state="failed", error_code=None)
                job["words"], job["next"] = NOT_STARTED_WORDS, ""
            self.last_rep = left                        # (the earlier final reports still unanswered, or None)

    def _fresh_wd(self, sha):
        """The engine's work folder: ONE for the app, `request-work` inside the app's work folder, the SAME for every Plan of every request. The engine keeps what it heard in it (ryagram-local/words-cache, keyed
        by the file's content), so a second Plan, or a Plan on a changed request, on the same videos does not listen again. Only what the engine WRITES per Plan (the draft, its preview, the progress and
        report files) goes in a folder of its own (`_fresh_plan`)."""
        wd = self.work_dir / "request-work"
        wd.mkdir(parents=True, exist_ok=True)
        return wd

    def _fresh_plan(self, wd, sha):
        """A folder that did not exist, `<work folder>/plans/<12 of the fingerprint>/<n>`, for this Plan's outputs: the engine refuses to write over an old draft or preview (that guard is deliberate), and an old file is never read by a
        later Plan. n only goes up (one more than the newest there is; a cancelled one is never reused). Older folders beyond the newest PLAN_KEEP are removed, see `_prune_old`."""
        root = wd / "plans" / sha[:12]
        root.mkdir(parents=True, exist_ok=True)
        try:
            k = max([int(p.name) for p in root.iterdir() if p.name.isdigit()] or [0]) + 1
        except OSError:
            k = 1
        while str(root / str(k)) in self._burnt or (root / str(k)).exists():
            k += 1
        pd = root / str(k)
        pd.mkdir()
        self._prune_old(pd)
        return pd

    def _prune_old(self, current):
        """Keep the newest PLAN_KEEP Plan folders (the new one included), remove the older ones. Only plain folders named by a number, directly inside `plans`, never the new one, never a link or junction, never
        anything that does not resolve to inside it. Nothing else in the work folder (the transcript cache, request-folders.json, the open-run file) is touched."""
        try:
            root = current.parent.resolve()
            found = [(int(p.name), p) for p in root.iterdir() if p.name.isdigit() and p.is_dir() and p != current.resolve()]
            for _n, p in sorted(found, key=lambda t: t[0])[:max(0, len(found) - (PLAN_KEEP - 1))]:
                if p.is_symlink() or (hasattr(p, "is_junction") and p.is_junction()) or p.parent != root or not p.resolve().is_relative_to(root):
                    continue
                shutil.rmtree(p, ignore_errors=True)
        except OSError:
            pass

    def _folder_problem(self, names, have):
        if not names or any("=" in n or n.startswith("-") for n in names):
            return "request_invalid"                    # a name with '=' or a leading '-' is never handed to the engine
        if any(n not in have for n in names):
            return "folder_not_chosen"                  # a name with no chosen folder: said in words, nothing is run
        if any(not Path(have[n]).is_dir() for n in names):
            return "folder_missing"
        real = [_norm(have[n]) for n in names]
        if any(i != j and (a == b or a.is_relative_to(b)) for i, a in enumerate(real) for j, b in enumerate(real)):
            return "folders_overlap"                    # two names that mean the same folder (or one inside the other): said in words, not left to the engine
        return None

    def _fail(self, job, code, prev=None, words=None):
        job.update(state="failed", error_code=code)
        job["words"], job["next"] = words or words_for(code)
        self._bg(self._fail_report, job, code, prev)
        return {"started": False, "error_code": code}

    def _fail_report(self, job, code, prev):
        """Off the page's thread: the earlier run is settled first (its unanswered final report is kept until the site answers it), then this run's own `failed`."""
        left = self._settle(prev) if prev is not None else None
        rep = job["rep"]
        if prev is not None:
            rep.older = left
        rep.fail(code)
        if prev is not None and rep.opened:
            rep.older = None                            # the site has taken a report of this run: it has moved on from the older one

    # --- Build
    # --- CONNECT 12-03 (Ryan's walk 4 finding 3): 'Start earlier' / 'End later' for ALL clips of the draft. The choice lives in memory with the draft (a new Plan is a new draft: back to today's
    # padding), is applied by build() to the draft's own edit list, and is what the Check-each-match clip is cut with, so what a person hears is what Build makes.
    def _probe_for(self, have):
        """A function (draft file name) -> that video's length in seconds or None, from ffprobe on the person's own file; used only to stop a longer end at the end of its file."""
        def probe(name):
            import ryagram_calibrate as C          # the same resolver and ffprobe the Check-each-match card uses
            f = C.resolve_source(name, have)
            return C.ffprobe_seconds(f) if f is not None else None
        return probe

    def _drafted_edit(self, project_id: str, states=("drafted",)):
        """The draft's edit list while this request is in one of `states` (default: waiting for Build), else None. The caller holds the lock."""
        j = self.job
        if not j or j["project_id"] != project_id or j["state"] not in states or not j.get("draft") or (j["state"] == "drafted" and j["rep"].final):
            return None
        try:
            return json.loads(Path(j["draft"]).read_text(encoding="utf-8"))["edit"]
        except Exception:  # noqa: BLE001
            return None

    def _pad_view_locked(self, edit) -> dict:
        bl, bt = _pad.baked(edit)
        lead, trail = (self.job.get("pad") or (bl, bt))
        return {"lead": lead, "trail": trail, "default_lead": bl, "default_trail": bt, "min": _pad.MIN_S, "max": _pad.MAX_S, "step": _pad.STEP_S}

    def pad_view(self, project_id: str):
        """{lead, trail, default_lead, default_trail, min, max, step} in seconds, or None when this request has no draft waiting for Build."""
        with self._lock:
            edit = self._drafted_edit(project_id)
            return None if edit is None else self._pad_view_locked(edit)

    def pad_choice(self, project_id: str):
        """(lead, trail, baked_lead, baked_trail) for the clip the Check-each-match card cuts (also after Build has started), or None without a draft."""
        with self._lock:
            edit = self._drafted_edit(project_id, ("drafted", "building", "built"))
            if edit is None:
                return None
            bl, bt = _pad.baked(edit)
            lead, trail = (self.job.get("pad") or (bl, bt))
            return lead, trail, bl, bt

    def set_pad(self, project_id: str, lead, trail) -> dict:
        with self._lock:
            edit = self._drafted_edit(project_id)
            if edit is None:
                raise RunRefused("Press Plan first for this request, and wait for it to say it is ready.")
            try:
                a, b = _pad.choice(lead, trail)
            except _pad.PaddingError as e:
                raise RunRefused(str(e)) from None
            self.job["pad"] = None if _pad.is_default(a, b, edit) else (a, b)
            return self._pad_view_locked(edit)

    def build(self, project_id: str) -> dict:
        with self._lock:
            j = self.job
            if not j or j["project_id"] != project_id or j["state"] != "drafted" or j["rep"].final:
                raise RunRefused("Press Plan first for this request, and wait for it to say it is ready.")
            if j.get("series") is not None:
                return self._build_series(j, project_id)
            try:
                edit = json.loads(Path(j["draft"]).read_text(encoding="utf-8"))["edit"]
            except Exception:  # noqa: BLE001
                return self._fail(j, "edit_failed")
            have = self.folders.get(project_id)
            bad = self._folder_problem(j["names"], have)
            if bad:
                return self._fail(j, bad)
            if j.get("pad"):                            # CONNECT 12-03: the person's overall padding, applied to the draft's own edit list: nothing is planned again
                try:
                    edit = _pad.apply(edit, j["pad"][0], j["pad"][1], self._probe_for(have))
                except (_pad.PaddingError, KeyError, TypeError, ValueError):  # noqa: BLE001
                    return self._fail(j, "edit_failed")
            (j["pd"] / "edit.json").write_text(json.dumps(edit, ensure_ascii=False), encoding="utf-8")
            self.out_dir.mkdir(parents=True, exist_ok=True)
            j.update(kind="build", state="building", film=self.out_dir / film_file_name(j.get("phrase"), self._today(), film_taken(self.out_dir)), stdout=[])        # a plain name from the phrase and the date; it stays on this computer
            j.update(progress_file=(j["pd"] / PROGRESS_NAME) if self._can_progress("build-edit") else None, ppos=0, progress=None)
            if j["progress_file"]:
                j["progress_file"].unlink(missing_ok=True)
            j["rep"].clear_progress()                   # the plan's numbers (videos) are not the build's (clips)
            cmd = build_command(self.python, j["pd"] / "edit.json", j["pd"] / "cut", j["film"], [have[n] for n in j["names"]], j["progress_file"])
            self.touch()
            self._bg(self._begin, j, None, "building", {k: j.get(k) for k in ("matches", "clips", "film_seconds")}, cmd)
        return {"started": True}

    # --- AUTOPILOT 12-13: a series Short request (a word counter runs here; the other templates are said in words)
    def _library(self) -> Path:
        if self.library is not None:
            return self.library
        d = os.environ.get("RYAGRAM_LIBRARY_DIR")
        return (Path(d) if d else self.work_dir / "library") / "library.db"

    def _series_of(self, project_id):
        got = self._src(project_id).request_for(project_id)
        return got[0].get("series") if got and is_series(got[0]) else None

    def _series_switches(self, project_id, s) -> tuple:
        """(title card, hook caption) for this request: the person's choice on the card, else the request's own; a narration line keeps the title card on."""
        ch = self._series_choice.get(project_id, {})
        narr = s.get("template") == "word-counter" and isinstance(s.get("word_counter"), dict) and s["word_counter"].get("add_narration") is not None
        tc = ch.get("title_card", s.get("title_card") is True)
        return (tc or narr), ch.get("hook_caption", s.get("hook_caption") is True)

    def _series_box(self, project_id, s):
        """The container this request will run with: its own, else the person's pick on the card (None: not picked yet)."""
        return s["word_counter"].get("container") or self._series_choice.get(project_id, {}).get("container")

    def _series_tail(self, project_id, s) -> bool:
        """The context tail as it will be used: the person's choice on the card, else the request's own; always off for a speed run."""
        on = self._series_choice.get(project_id, {}).get("context_tail", s["word_counter"].get("context_tail") is True)
        return bool(on) and self._series_box(project_id, s) != SPEEDRUN

    def series_view(self, project_id: str) -> dict:
        """What the card shows for a series request: its kind, the two switches (title card, hook caption) as they will be used, and for signature phrases the suggestions the last Plan found and the
        person's pick. {"available": False} for any other request."""
        s = self._series_of(project_id)
        if s is None:
            return {"available": False}
        card = series_card(s)
        if card.get("problem"):
            return {"available": True, **card}
        tc, hc = self._series_switches(project_id, s)
        view = {"available": True, **card, "title_card": tc, "hook_caption": hc, "title_label": SERIES_TITLE_LABEL, "hook_label": SERIES_HOOK_LABEL,
                "title_locked": card.get("narration") is True, "runs_here": s["template"] == "word-counter"}
        j = self.job
        mine = bool(j and j["project_id"] == project_id and j.get("series") is not None)
        if card.get("signature"):
            view["pick"] = self._series_choice.get(project_id, {}).get("pick", 1)
            view["suggestions"] = list(j.get("suggestions") or []) if mine else []
        if s["template"] == "word-counter" and card.get("container_open"):      # AUTOPILOT 12-14: no container in the request: the engine's list from the last Plan, and the person's pick
            view["container_choice"] = self._series_choice.get(project_id, {}).get("container")
            view["container_options"] = list(j.get("container_options") or []) if mine else []
            view["speedrun_offer"] = len(card["politicians"]) == 1            # a speed run is offered on its own (the engine does not list it): one politician only
        if s["template"] == "word-counter":                # AUTOPILOT 12-14: the context tail box (off by default), suggested for a generic phrase; never with a speed run
            speed = self._series_box(project_id, s) == SPEEDRUN
            view["speedrun"] = speed
            view["context_tail"] = self._series_tail(project_id, s)
            view["context_tail_label"] = CONTEXT_TAIL_LABEL
            view["context_tail_locked"] = speed
            view["context_tail_suggested"] = card["context_tail_suggested"] or bool(mine and j.get("tail_suggested"))
        return view

    def set_series_choice(self, project_id: str, key: str, value) -> dict:
        """The person's choice on the card: title_card or hook_caption (a real yes or no), or pick (1 to 5, signature phrases only). Kept in memory for this request; a pick counts from the next Plan."""
        s = self._series_of(project_id)
        if s is None or series_problem(s):
            raise RunRefused("That request is not a Short this computer can make.")
        if key in ("title_card", "hook_caption"):
            if value is not True and value is not False:
                raise RunRefused("Bad request.")
            if key == "title_card" and value is False and s.get("template") == "word-counter" and s["word_counter"].get("add_narration") is not None:
                raise RunRefused("A narration line is spoken over the title card, so the title card stays on.")
        elif key == "pick":
            if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5 or not (s.get("template") == "word-counter" and s["word_counter"].get("signature") is True):
                raise RunRefused("Bad request.")
        elif key == "container":           # one of the containers the last Plan listed for this request (never typed in), or a speed run (one politician), and only while the request names none
            j = self.job
            listed = {o["spec"] for o in ((j.get("container_options") or []) if j and j["project_id"] == project_id else []) if o.get("enough")}
            wc = s["word_counter"] if s.get("template") == "word-counter" else None
            if wc is not None and value == SPEEDRUN and container_open(wc) and len(wc["politician"]) == 1:
                if self._series_choice.get(project_id, {}).get("context_tail", wc.get("context_tail") is True):
                    raise RunRefused(SERIES_SPEED_TAIL + " Turn it off first.")
            elif not (wc is not None and container_open(wc)) or not isinstance(value, str) or value not in listed:
                raise RunRefused("Pick one of the containers Plan listed for this request.")
        elif key == "context_tail":
            if value is not True and value is not False or s.get("template") != "word-counter":
                raise RunRefused("Bad request.")
            if value is True and self._series_box(project_id, s) == SPEEDRUN:
                raise RunRefused(SERIES_SPEED_TAIL)
        else:
            raise RunRefused("Bad request.")
        j = self.job
        if j and j["project_id"] == project_id and j.get("state") == "building":
            raise RunRefused("The Short is being made now. Change this after it is done.")
        self._series_choice.setdefault(project_id, {})[key] = value
        return self.series_view(project_id)

    def _series_ready(self, req, project_id: str = "") -> None:
        """Raise RunRefused, in words, when this series request cannot be run here: it cannot be read, it is not a word counter, the engine has no word counter, or there is no library."""
        s = req.get("series")
        why = series_problem(s)
        if why:
            raise RunRefused(SERIES_BAD.format(why=why[0].upper() + why[1:]))
        if s["template"] != "word-counter":
            raise RunRefused(SERIES_NOT_HERE.format(name=SERIES_NAMES[s["template"]]))
        if not self._can_flag("word-counter", "--politician"):
            raise RunRefused(SERIES_NO_ENGINE)
        pid = project_id
        if self._series_box(pid, s) == SPEEDRUN and SPEEDRUN not in self._help.get("word-counter", ""):
            raise RunRefused(SERIES_OLD_SPEED)
        if self._series_tail(pid, s) and not self._can_flag("word-counter", "--context-tail"):
            raise RunRefused(SERIES_OLD_TAIL)
        if not self._library().is_file():
            raise RunRefused(SERIES_NO_LIBRARY)

    def _plan_series(self, job, req, prev, sha):
        """Plan for a word counter (the caller holds the lock): the engine's word-counter --plan-only, on the person's library. Nothing is made."""
        s = req["series"]
        wd = self._fresh_wd(sha)
        pd = self._fresh_plan(wd, sha)
        sig = s["word_counter"].get("signature") is True
        tc, hc = self._series_switches(job["project_id"], s)
        job.update(series=s, wd=wd, pd=pd, draft=None, report_file=None, progress_file=None, ppos=0, progress=None, seen=0, stdout=[], auto=False, auto_taken=False,
                   pick=self._series_choice.get(job["project_id"], {}).get("pick", 1) if sig else None)
        job["container"] = None if s["word_counter"].get("container") else self._series_choice.get(job["project_id"], {}).get("container")
        job["container_options"] = []
        job["context_tail"], job["tail_suggested"] = self._series_tail(job["project_id"], s), False
        cmd = word_counter_command(self.python, self._library(), s, title_card=tc, hook_caption=hc, pick=job["pick"], plan_only=True, container=job["container"],
                                   context_tail=job["context_tail"])
        self._bg(self._begin, job, prev, "planning", {}, cmd)
        return {"started": True}

    def _build_series(self, j, project_id):
        """Build for a word counter plan (the caller holds the lock): the Short is made into the films folder; the switches are the ones on the card now."""
        if j.get("pick") is not None and self._series_choice.get(project_id, {}).get("pick", 1) != j["pick"]:
            raise RunRefused(SERIES_PICK_CHANGED)
        if not j["series"]["word_counter"].get("container") and self._series_choice.get(project_id, {}).get("container") != j.get("container"):
            raise RunRefused(SERIES_CONTAINER_CHANGED)
        if self._series_tail(project_id, j["series"]) != bool(j.get("context_tail")):
            raise RunRefused(SERIES_TAIL_CHANGED)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        sw = self.work_dir / "series-work"
        sw.mkdir(parents=True, exist_ok=True)
        tc, hc = self._series_switches(project_id, j["series"])
        cmd = word_counter_command(self.python, self._library(), j["series"], title_card=tc, hook_caption=hc, pick=j.get("pick"), plan_only=False, films_dir=self.out_dir, work_dir=sw,
                                   container=j.get("container"), context_tail=bool(j.get("context_tail")))
        j.update(kind="build", state="building", film=None, stdout=[], progress_file=None, ppos=0, progress=None)
        j["rep"].clear_progress()
        self.touch()
        self._bg(self._begin, j, None, "building", {k: j.get(k) for k in ("matches", "clips")}, cmd)
        return {"started": True}

    def _series_finished(self, job, rc):
        """A word counter run has ended (not cancelled): its printed lines say what was found or made. The report carries counts only, and on `done` hits_confirmed."""
        rep = job["rep"]
        said = word_counter_not_made(job["stdout"])
        if job["kind"] == "plan":
            job["tail_suggested"] = rc == 0 and any(isinstance(x, str) and x.startswith("note: ") and "is a generic phrase: tick context tail" in x for x in job["stdout"])
            boxes = word_counter_containers(job["stdout"], [p.strip() for p in job["series"]["word_counter"]["politician"]]) if rc == 0 else None
            if boxes is not None:                  # AUTOPILOT 12-14: no container: the engine listed them and made nothing; the person picks one on the card, then Plan again
                sugg = (word_counter_plan_view(job["stdout"] + ["about 0 s, 0 of 0 clips shown"]) or {}).get("suggestions") or []
                job.update(state="choose", error_code=None, container_options=boxes, suggestions=sugg, matches=None, clips=None)
                job["words"], job["next"] = SERIES_CHOOSE_CONTAINER, ("" if any(b["enough"] for b in boxes) else "No container in your library has enough clips for a Short yet.")
                rep.cancel()                       # the run on Ryagram ends: nothing was made, and nothing about the library is sent
                return
            view = word_counter_plan_view(job["stdout"]) if rc == 0 else None
            if view is None or view["places"] == 0:
                code = "not_said" if (said or (view is not None)) else ("request_invalid" if rc == 2 else "crash")
                rep.fail(code)
                job.update(state="failed", error_code=code)
                job["words"], job["next"] = (said, "Nothing was made.") if said else words_for(code)
                return
            job.update(matches=view["places"], clips=view["shown"], suggestions=view["suggestions"])
            rep.step("matching", matches=view["places"], clips=view["shown"])
            with self._lock:
                kept = not job["cancelled"]
                if kept:
                    job["state"], job["drafted_at"] = "drafted", self.clock()
                    job["found"] = {"places": view["places"], "videos": view["recordings"] or None, "words": view["words"], "shown": ""}
                    job["words"], job["next"] = "Ready to build. Nothing has been made yet.", ("Press Build." if rep.local else "Press Build. Keep this page open: if you close it, the plan is closed on Ryagram.")
            if kept and not rep.local:
                threading.Thread(target=lambda: self._guard(self._reap, job), daemon=True).start()
            elif not kept:
                rep.cancel()
            return
        made = [m for m in (_WC_MADE.match(x) for x in job["stdout"] if isinstance(x, str)) if m]
        film = Path(made[-1].group(1)) if made else None
        if rc == 0 and film is not None and film.is_file() and plain_film_name(film.name) and _norm(film.parent) == _norm(self.out_dir):
            job["film"], job["film_seconds"] = film, float(made[-1].group(2))
            confirmed = hits_confirmed_of(film.with_suffix(".short.json"))
            rep.step("done", matches=job.get("matches"), clips=job.get("clips"), film_seconds=job["film_seconds"], hits_confirmed=confirmed)
            job.update(state="built", error_code=None, hits_confirmed=confirmed)
            self._remember_film(job["project_id"], film)
            job["words"], job["next"] = "Your Short is on this computer.", ("Every clip is ticked heard." if confirmed else SERIES_SHARE_LOCKED)
            return
        rep.fail("build_failed")
        job.update(state="failed", error_code="build_failed")
        job["words"], job["next"] = (said, "Nothing was made.") if said else words_for("build_failed")

    def _burn(self, job):
        if job.get("pd") is not None:
            self._burnt.add(str(job["pd"]))

    # --- Cancel (a plan, a build, or a plan that is waiting for Build)
    def cancel(self) -> dict:
        with self._lock:
            j = self.job
            if not j or j["state"] not in ("planning", "building", "drafted"):
                return {"state": "none"}
            was, proc = j["state"], j.get("proc")
            self._burn(j)
            j["cancelled"] = True
            j.update(state="cancelled", error_code=None)
            j["words"], j["next"] = CANCELLED_WORDS
        if proc is not None and proc.poll() is None:
            try:
                (self.kill or (lambda p: p.kill()))(proc)       # my own job, by its PID and its children, never by name
            except Exception:  # noqa: BLE001
                pass                                            # the watcher reports `cancelled` when the process is gone
        elif was == "drafted":
            self._bg(j["rep"].cancel)                           # nothing is running: close the open run on the site now
        # planning before the engine started: _begin sees `cancelled` and reports it; a running process: _watch does
        return self.status()

    # --- the process and its reports
    def _start(self, job, cmd):
        env = WC.child_env(self.engine_dir, self.work_dir)      # FACES 12-07: the one saved-words folder for every engine run
        job["proc"] = self.popen(cmd, cwd=str(self.engine_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        for stream in (job["proc"].stdout, job["proc"].stderr):
            if stream is not None:
                threading.Thread(target=lambda s=stream: [job["stdout"].append(x.rstrip("\n")[:500]) for x in s], daemon=True).start()
        if job["cancelled"]:                            # Cancel came in between the check and the start
            try:
                (self.kill or (lambda p: p.kill()))(job["proc"])
            except Exception:  # noqa: BLE001
                pass
        t = threading.Thread(target=lambda: self._guard(self._watch, job), daemon=True)
        self._track(t)
        t.start()

    def _drain(self, job):
        """Forward the lines the engine has written to its report file since last time (a plan only; a build is reported here, from its exit)."""
        if job["kind"] != "plan" or not job.get("report_file"):
            return                                      # a build is reported from its exit; a word counter plan has no report file (the app reports it)
        try:
            lines = Path(job["report_file"]).read_text(encoding="utf-8").splitlines()
        except OSError:
            return
        for raw in lines[job["seen"]:]:
            job["seen"] += 1
            try:
                line = json.loads(raw)
            except ValueError:
                continue
            if isinstance(line, dict) and line.get("state") != "planning":      # `planning` was sent when Plan was pressed
                job["rep"].forward(line)
                job.update(_clean_counts(line))                       # the page's counts are whole numbers within the caps too

    def _tail_progress(self, job, final: bool = False):
        """Read the lines the engine has added to its progress file since last time: the newest one is what the page shows, and its three numbers are what the next report carries."""
        pf = job.get("progress_file")
        if not pf:
            return
        try:
            with open(pf, "rb") as f:
                f.seek(job.get("ppos", 0))
                data = f.read(1 << 20)
        except OSError:
            return
        if final and data and not data.endswith(b"\n"):
            data += b"\n"
        cut = data.rfind(b"\n")
        if cut < 0:
            return
        job["ppos"] = job.get("ppos", 0) + cut + 1
        last = None
        for raw in data[:cut].splitlines():
            got = parse_progress_line(raw.decode("utf-8", "replace"))
            if got:
                last = got
        if last:
            job["progress"] = last
            job["rep"].set_progress(site_progress(last, job["kind"]))

    def _watch(self, job):
        proc = job["proc"]
        while proc.poll() is None:
            if not job["cancelled"]:
                self._drain(job)
                self._tail_progress(job)
                job["rep"].heartbeat(PROGRESS_GAP_S if job["rep"].progress_due() else self.heartbeat_s)          # still going (a long listen or build): so the site does not mark the run stale; new progress numbers go at most every 10 s
            time.sleep(self.poll_s)
        time.sleep(0.2)                                 # let the output readers finish
        rc, rep = proc.returncode, job["rep"]
        if job["cancelled"]:
            rep.cancel()                                # the state and the words were set when Cancel was pressed
            return
        self._tail_progress(job, final=True)
        self._drain(job)
        job["progress"] = None
        if job.get("series") is not None:
            self._series_finished(job, rc)
            return
        if job["kind"] == "plan":
            if rc == 0 and Path(job["draft"]).is_file():
                found = self._found_view(job)
                with self._lock:
                    kept = not job["cancelled"]
                    if kept:
                        job["state"], job["drafted_at"], job["found"] = "drafted", self.clock(), found
                        job["auto"], job["auto_taken"] = self._auto_wanted(job, found), False
                        job["words"], job["next"] = "Ready to build. The preview and the draft are on this computer; no film has been written yet.", ("Press Build." if rep.local else "Press Build. Keep this page open: if you close it, the plan is closed on Ryagram.")
                if kept:
                    sent = bool(rep._progress_sent)
                    rep.clear_progress()                # the plan is done: the video numbers are not left on the site while it waits for Build
                    if sent:
                        rep.heartbeat(0)
                    if not rep.local:                   # a plan made here is open nowhere else: it waits for Build as long as the app is open
                        threading.Thread(target=lambda: self._guard(self._reap, job), daemon=True).start()
                else:
                    rep.cancel()
                return
            code = rep.sent[-1]["error_code"] if rep.final and rep.sent[-1]["state"] == "failed" else ("request_invalid" if rc == 2 else "crash")
            rep.fail(code)                              # a run that ended with no failure line (a crash, a refused flag) still closes on the site
            job.update(state="failed", error_code=code)
            job["words"], job["next"] = words_for(code)
            return
        if rc == 0 and Path(job["film"]).is_file():
            built = [x for x in job["stdout"] if x.startswith("built ")]
            found = re.search(r"\(([0-9]+(?:\.[0-9]+)?) s\)", built[-1]) if built else None
            if found:
                job["film_seconds"] = round(float(found.group(1)), 2)
            rep.step("done", matches=job.get("matches"), clips=job.get("clips"), film_seconds=job.get("film_seconds"))
            job.update(state="built", error_code=None)
            self._remember_film(job["project_id"], job["film"])
            job["words"], job["next"] = "Your film is on this computer.", "Open the folder to see it. It was never sent anywhere."
            return
        rep.fail("build_failed")
        job.update(state="failed", error_code="build_failed")
        job["words"], job["next"] = words_for("build_failed")

    def _found_view(self, job):
        """How many places the draft found (the draft's own count, else the engine's report), in plain words: numbers and the engine's one fixed preview line, nothing from the draft's text."""
        try:
            d = json.loads(Path(job["draft"]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        edit = d.get("edit") if isinstance(d.get("edit"), dict) else {}
        places = clean_count(d.get("found"))
        if places is None:
            places = clean_count(job.get("matches"))
        shown = sum(1 for c in (edit.get("clips") or []) if isinstance(c, dict) and isinstance(c.get("file_name"), str)) if isinstance(edit.get("clips"), list) else 0
        return match_count_view(places, shown, count_videos(edit), showing_line(job.get("stdout") or []))

    def film_to_show(self, project_id: str) -> Path:
        """The finished film of this request, for the Open-the-folder door: only the film this run built, only once it is built."""
        with self._lock:
            j = self.job
            if not j or j["project_id"] != project_id or j["state"] != "built" or not j.get("film"):
                raise RunRefused("There is no finished film for this request on this computer yet. Build it first.")
            return Path(j["film"])

    # --- v17: Play it here. The page names only the request; the film is the one this app recorded when it built that request's film.
    def _read_films(self) -> dict:
        try:
            d = json.loads((self.work_dir / FILMS_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {k: v for k, v in d.items() if isinstance(k, str) and _UUID.match(k) and plain_film_name(v)} if isinstance(d, dict) else {}

    def _remember_film(self, project_id: str, film) -> None:
        name = Path(film).name
        if not (isinstance(project_id, str) and _UUID.match(project_id) and plain_film_name(name)):
            return
        with self._flock:
            d = self._read_films()
            d.pop(project_id.lower(), None)
            d[project_id.lower()] = name
            d = dict(list(d.items())[-FILMS_KEEP:])
            try:
                self.work_dir.mkdir(parents=True, exist_ok=True)
                tmp = self.work_dir / (FILMS_NAME + ".tmp")
                tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
                HELD.replace(tmp, self.work_dir / FILMS_NAME)
            except OSError:
                pass                                    # the film is still shown by this session's own run; only a later start would not know it

    def film_to_play(self, project_id: str) -> Path:
        """The film this app built for this request: the run it holds now, else the name it wrote down when that film was built. The path is inside the films folder as the app wrote it; the maker still checks it (film_inside) before anything is served."""
        if not (isinstance(project_id, str) and _UUID.match(project_id)):
            raise RunRefused(NOT_HERE_WORDS)
        with self._lock:
            j = self.job
            if j and j["project_id"].lower() == project_id.lower() and j["state"] == "built" and j.get("film"):
                return Path(j["film"])
        name = self._read_films().get(project_id.lower())
        if not name:
            raise RunRefused(NOT_HERE_WORDS)
        return self.out_dir / name

    def calibration_source(self, project_id: str):
        """What the Check-your-matches card needs from this request's draft, or None when this computer holds no draft for it: {sha, phrase, clips, have}. `clips` are the draft's clips as written
        (file name inside its folder, start and end in seconds); `have` is {folder name: directory} the person chose. This stays on this computer: nothing here is reported."""
        with self._lock:
            j = self.job
            if not j or j["project_id"] != project_id or j["state"] not in ("drafted", "building", "built") or not j.get("draft"):
                return None
            try:
                edit = json.loads(Path(j["draft"]).read_text(encoding="utf-8"))["edit"]
            except Exception:  # noqa: BLE001
                return None
            clips = [c for c in (edit.get("clips") or []) if isinstance(c, dict)] if isinstance(edit, dict) else []
            return {"sha": j["sha"], "phrase": j.get("phrase") or "", "clips": clips, "have": self.folders.get(project_id), "baked": _pad.baked(edit)}

    def _reap(self, job):
        """A plan waiting for Build stays open on the site only while the page is open (and for less than DRAFT_MAX_S); then it is closed as `cancelled`, in words, off the page's thread."""
        while True:
            time.sleep(self.reap_s)
            with self._lock:
                if self.job is not job or job["state"] != "drafted":
                    return
                gone, old = self.clock() - self.last_seen > self.page_grace_s, self.clock() - job["rep"].last_at > self.draft_max_s       # 100 minutes from the last report the site TOOK, not from when the draft was made
                if not (gone or old):
                    continue
                self._burn(job)
                job.update(state="cancelled", error_code=None, cancelled=True)
                job["words"] = "The plan was closed on Ryagram because " + ("the page was closed." if gone else "it waited too long for Build.")
                job["next"] = "Press Plan to start again."
            job["rep"].cancel()
            return
