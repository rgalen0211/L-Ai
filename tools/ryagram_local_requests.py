"""NEW COMPILATION, WRITTEN IN THE APP (CONNECT 12-03, Ryan's walk 5 finding A6). Standard library only.

DESIGN (read first):
 1. Today a request reaches the app only from the person's AI, through the Ryagram site (set_compilation_request); the app READS them (ryagram_requests.AiRequests). The site has no route the app can use
    to create one, and none is added. So a request the person writes in the app is a LOCAL request: made and kept on this computer only, in one small file in the app's work folder. Nothing here sends it.
 2. It has the same shape as a read one (the closed request: schema, phrase, search, folders, song False, clean_cuts False, rules [], texts [], note ""), so RequestRunner plans it, the person checks each
    match, and Build makes it, with the same code as an AI-written one: the same folder-name memory (the person points each name at a real folder once), cancel, open the folder, play it here.
 3. Its id is made from its own fingerprint (sha256 of the request) as an id-shaped text whose first group is zeros and whose version digit is 0. The engine only takes an id-shaped --project, and every
    door of the app checks that shape. A site project id is a random version-4 id (its version digit is 4), so a local id can never equal one: is_local() tells them apart, and a site row that carries a
    local-looking id is dropped as it is read.
 4. The same limits the connector enforces (supabase/functions/connect-core/tools.ts set_compilation_request): phrase 1 to 200 characters and no place on a computer; folder names 1 to 80 characters with
    no / \\ : * ? " < > | or control character, never "." or ".."; the app's own cap of 8 folders (the connector allows 10, the engine 8). Beyond the connector: no "=" and no leading "-" in a name (a name is
    never handed to the engine as an option) and no link in a name. A song is refused: this box has no song, and a request that says song is not accepted (the engine refuses songs here too).
 5. Nothing about a local request leaves the computer: RunReporter does not send a report for a local id (it keeps its steps in memory only, for the page), report_run refuses one if anything asks, the
    Check-each-match answers of a local request are never offered for sending, and the live list never shows one.
 6. Stored: the request fields only. No path is stored (a place in the words, or a folder name that is a place, is refused; a hand-edited file is checked again when it is read). The file is written to a
    temporary name and then moved over the old one, so a crash leaves the old file whole. At most MAX_KEPT are kept (the newest); saving the same request again changes nothing but its place in the list.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from pathlib import Path

import maker_checklist as _mc          # the folder-name rule (the connector's NAME_PATTERN) lives there

FILE_NAME = "local-requests.json"
FILE_SCHEMA = "ryagram.app-local-requests/0"
REQUEST_SCHEMA = "ryagram.compilation-request/0"
PHRASE_MAX = 200                # the connector's phrase maxLength
MAX_FOLDERS = 8                 # the engine's cap and the app's (ryagram_requests.MAX_FOLDERS: a test keeps the two equal); the connector allows 10
MAX_KEPT = 20                   # the most local requests kept (the list the page shows holds 20, like the site's)
SEARCHES = ("every", "words")
KEYS = ("phrase", "folders", "search")          # the closed body of the save door: nothing else is read (no song, no note, no path)
_TAGS = re.compile(r"[<>]")
_CTRL = re.compile(r"[\x00-\x1f\x7f]+")
# a place on a computer: the connector's own PLACE rule plus the app's own path check (copied; tests keep them equal to ryagram_requests' and the connector's)
_PLACE = re.compile(r"[A-Za-z]:[\\/]|\\\\|(^|\s)/[A-Za-z]|\.\.[\\/]")
_PATHISH = re.compile(r"([A-Za-z]:[\\/])|(^|\s)/(Users|home|mnt|var|etc)/|\\\\|https?://|file://", re.IGNORECASE)
_LINKISH = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://|\bwww\.|\b[A-Za-z0-9-]+\.(com|org|net|gov|edu|io|co|us|uk)\b", re.IGNORECASE)
_LOCAL_ID = re.compile(r"^00000000-[0-9a-f]{4}-0[0-9a-f]{3}-[0-9a-f]{4}-[0-9a-f]{12}$")

W_PHRASE_NONE = "Write the words to look for."
W_PHRASE_LONG = f"The words can be {PHRASE_MAX} letters at most."
W_PLACE = "Write words, not a place on this computer."
W_FOLDERS_NONE = "Name at least one folder."
W_FOLDERS_MANY = f"One compilation holds at most {MAX_FOLDERS} folders."
W_FOLDER_BAD = "A folder name is a short name, not a place: no slashes, colons or other marks."
W_BAD = "Bad request."
W_NOT_SAVED = "This could not be saved on this computer."
W_SAVED = "Saved. Choose where each folder is, then press Plan."
W_SAVED_DROPPED = f"Saved. The oldest one made here was removed: {MAX_KEPT} are kept."


class LocalRefused(ValueError):
    """A plain sentence for the person (the maker shows it as a Problem)."""


def is_local(pid) -> bool:
    """True for an id this module made. A site project id (a random version-4 id) never has this shape."""
    return isinstance(pid, str) and _LOCAL_ID.match(pid) is not None


def fingerprint(req: dict) -> str:
    return hashlib.sha256(json.dumps(req, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def id_for(sha: str) -> str:
    """The local id of a request: zeros, four hex, a version digit 0, three hex, four hex, twelve hex, all from the fingerprint."""
    return f"00000000-{sha[0:4]}-0{sha[4:7]}-{sha[7:11]}-{sha[11:23]}"


def _text(v) -> str:
    return _TAGS.sub("", _CTRL.sub(" ", v)).strip()


def make(body) -> dict:
    """The closed request for a body {phrase, folders, search}, or a LocalRefused with the sentence for the person. Nothing is read from the body beyond those three keys."""
    if not isinstance(body, dict) or set(body) != set(KEYS):
        raise LocalRefused(W_BAD)
    phrase, folders, search = body["phrase"], body["folders"], body["search"]
    if not isinstance(phrase, str) or not isinstance(folders, list) or search not in SEARCHES:
        raise LocalRefused(W_BAD)
    phrase = _text(phrase)
    if not phrase:
        raise LocalRefused(W_PHRASE_NONE)
    if len(phrase) > PHRASE_MAX:
        raise LocalRefused(W_PHRASE_LONG)
    if _PLACE.search(phrase) or _PATHISH.search(phrase):
        raise LocalRefused(W_PLACE)
    names = []
    for f in folders:
        if not isinstance(f, str):
            raise LocalRefused(W_BAD)
        f = f.strip()
        if not f:
            continue                                    # a blank line is not a folder
        if (not _mc.NAME.match(f) or f in (".", "..") or f.startswith("-") or "=" in f or _PATHISH.search(f) or _LINKISH.search(f)):
            raise LocalRefused(W_FOLDER_BAD)
        if f not in names:
            names.append(f)                             # the same name twice is one folder (the connector does the same)
    if not names:
        raise LocalRefused(W_FOLDERS_NONE)
    if len(names) > MAX_FOLDERS:
        raise LocalRefused(W_FOLDERS_MANY)
    return {"schema": REQUEST_SCHEMA, "phrase": phrase, "search": search, "folders": names, "song": False, "clean_cuts": False, "rules": [], "texts": [], "note": ""}


def _valid(req) -> dict | None:
    """A request read back from the file: it must be exactly what make() would have made from its own words (so a hand-edited file cannot bring in a song, a path, a ninth folder or another key)."""
    if not isinstance(req, dict) or not isinstance(req.get("phrase"), str) or not isinstance(req.get("folders"), list) or req.get("search") not in SEARCHES:
        return None
    try:
        got = make({"phrase": req["phrase"], "folders": req["folders"], "search": req["search"]})
    except LocalRefused:
        return None
    return got if got == req else None


class LocalRequests:
    """The requests written in this app, newest last, kept in one file (default: memory only). It answers the questions RequestRunner asks of AiRequests (request_for, recheck, folders_dropped,
    folders_over_cap) for local ids only."""

    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self._lock = threading.Lock()
        self._rows: list = []                           # [{"id", "sha", "request"}], oldest first
        try:
            data = json.loads(self.path.read_text(encoding="utf-8")) if self.path and self.path.is_file() else {}
        except (OSError, ValueError):
            data = {}
        if isinstance(data, dict) and data.get("schema") == FILE_SCHEMA and isinstance(data.get("requests"), list):
            for r in data["requests"]:
                req = _valid(r)
                if req is None:
                    continue
                row = self._row(req)
                self._rows = [x for x in self._rows if x["id"] != row["id"]] + [row]
            self._rows = self._rows[-MAX_KEPT:]

    @staticmethod
    def _row(req: dict) -> dict:
        sha = fingerprint(req)
        return {"id": id_for(sha), "sha": sha, "request": req}

    def _write(self, rows) -> None:
        """The file is made whole at a temporary name, then moved over the old one: a crash leaves the old file as it was. OSError reaches the caller (nothing was changed)."""
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps({"schema": FILE_SCHEMA, "requests": [r["request"] for r in rows]}, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def save(self, body) -> dict:
        """Keep the request the body describes. Returns {"saved": True, "project_id", "words"}; raises LocalRefused with the sentence for the person (nothing is changed then)."""
        req = make(body)
        row = self._row(req)
        with self._lock:
            same = [x for x in self._rows if x["id"] == row["id"]]
            if same and same[0]["request"] != req:
                raise LocalRefused(W_NOT_SAVED)         # two requests can not share an id (a fingerprint clash); never overwrite
            rows = [x for x in self._rows if x["id"] != row["id"]] + [row]
            dropped = len(rows) > MAX_KEPT
            rows = rows[-MAX_KEPT:]
            try:
                self._write(rows)
            except OSError:
                raise LocalRefused(W_NOT_SAVED) from None
            self._rows = rows
        return {"saved": True, "project_id": row["id"], "words": W_SAVED_DROPPED if dropped else W_SAVED}

    def listing(self) -> list:
        """The rows the page shows, newest first, in the same plain fields as a request read from the site (never a path)."""
        with self._lock:
            return [{"project_id": r["id"], "title": "", "phrase": r["request"]["phrase"], "mode": "phrase", "search": r["request"]["search"], "note": "", "updated_at": "",
                     "folders": list(r["request"]["folders"]), "sha256": r["sha"], "local": True} for r in reversed(self._rows)]

    def request_for(self, project_id):
        """(request, sha256) for a local id, or None."""
        with self._lock:
            for r in self._rows:
                if r["id"] == project_id:
                    return json.loads(json.dumps(r["request"])), r["sha"]
        return None

    def recheck(self, project_id, sha) -> str:
        got = self.request_for(project_id)
        return "current" if got and got[1] == sha else "changed"

    def folders_dropped(self, project_id) -> bool:
        return False                                    # a local request was checked as it was saved: nothing is cleaned away from it

    def folders_over_cap(self, project_id) -> bool:
        return False
