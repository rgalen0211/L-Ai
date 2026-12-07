"""A SONG request your AI saved, on this computer (FACES 12-06; contract: CONNECT-SONG-REQUEST-APP-CONTRACT-1206).

The card for it is NOT the compilation card. The person chooses the real folder for each folder NAME and their OWN song file (never taken from the request); "See the plan" runs the engine's
`song-plan-request` (no film is written); "Build" runs `song-build-request` ONLY on the person's own press, for THAT plan (`--approve-plan <the plan's id>`), and only while the song and the
folders are still the ones the plan was made for. Nothing here talks to a site, and nothing about the song, the clips, the words or the plan is sent anywhere: the one thing it asks the site is the
same read the compilation Plan makes (is this request still the one the AI saved?), which carries no song and no choice. Stdlib only.

Exit codes of the plan command: 0 can be sung, 3 cannot (the plan says which words have no clip), 2 refused in words (stderr), 4 a network attempt was blocked (a bug: nothing was made)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

import maker_song as _ms                     # the song maker's own sound-file rule and sentence (AUDIO_EXTS, the file dialog)
import ryagram_words_cache as WC                  # FACES 12-07: where the saved-words folder is (never C:), and the environment of each engine run

PLAN_SCHEMA = "ryagram.request-song-plan/0"
_ID = re.compile(r"^[0-9a-f]{8,64}$")        # the engine's own rule for a plan id
_TAGS = re.compile(r"[<>]")
MAX_GAPS = 60

# ---- the words (every sentence the person can read from this module; listed for approval in wt-songcard-words.md)
W_NOT_SONG = "This request is not a song request."
W_GONE = "That request is not on this computer's list any more. Wait a moment for the list to refresh, then try again."
W_CHANGED = "Your AI changed this request since the list was read. The list has been read again: check the folders it shows, then press See the plan."
W_BUSY = "Something is already running here. Cancel it or wait for it to finish."
W_NEED_FOLDERS = "Choose where each folder is on this computer first."
W_FOLDER_GONE = "A folder you chose is not there any more. Choose it again."
W_NEED_SONG = "Choose your own song file first."
W_NEED_RIGHTS = "Tick that you have the right to use your song first."
W_NOT_SOUND = "That is not a sound file. Choose your song as mp3, wav, m4a, flac or ogg."
W_PLAN_FIRST = "See the plan first, and wait for it to say it is ready."
W_STALE = "You changed the song or a folder after the plan was made. See the plan again before you build."
W_PLANNING = "Listening to your videos to make the plan. No film is made yet."
W_PLANNED_TAIL = " No film has been made yet."
W_CANNOT = "The song cannot be sung from these files, so no film can be made."
W_REFUSED = "Ryagram could not use this song request:"
W_BUG = "Something went wrong, and nothing was made. Nothing left your computer."
W_BUILDING = "Building your film on this computer..."
W_BUILT = "Your film is built. It is in your films folder on this computer."
W_BUILD_FAILED = "The film could not be built. Nothing left your computer."
W_CANCELLED = "Stopped: you stopped it on this computer. Nothing was kept."
W_BIG_REFUSAL = "It was refused, and no reason was given."
W_LOCAL = "The song, your videos, the words and the plan stay on this computer. Nothing is sent."
W_ONLY_AFTER = "A film exists only after Ryagram says it is built."
W_YOURS = "The song always comes from you. Your AI cannot choose a file."


class SongRefused(ValueError):
    """A plain sentence for the person (the maker shows it as a Problem)."""


def is_song_request(req) -> bool:
    return isinstance(req, dict) and (req.get("song") is True or req.get("mode") == "song")


def quoted(phrase) -> str:
    """The request's phrase is the AI's words: it is only ever shown as quoted text."""
    return "\u201c" + _plain(phrase, 300) + "\u201d"


def _plain(v, limit) -> str:
    if not isinstance(v, str):
        return ""
    return re.sub(r"\s+", " ", _TAGS.sub("", "".join(c if c >= " " else " " for c in v))).strip()[:limit]


def plan_command(python, reqfile, wd, out, model, pairs, song) -> list:
    """song-plan-request, every option as --flag=value and the request file after `--`, so no value can read as an option."""
    cmd = [str(python), "-m", "ryagram.local", "song-plan-request", f"--work-dir={wd}", f"--out={out}", f"--model={model}", f"--song={song}"]
    cmd += [f"--folder={n}={p}" for n, p in pairs]
    return cmd + ["--", str(reqfile)]


def build_command(python, reqfile, wd, films, model, pairs, song, plan_id) -> list:
    """song-build-request, always with --approve-plan <the plan id the person pressed Build on>."""
    cmd = [str(python), "-m", "ryagram.local", "song-build-request", f"--work-dir={wd}", f"--films-dir={films}", f"--model={model}", f"--song={song}", f"--approve-plan={plan_id}"]
    cmd += [f"--folder={n}={p}" for n, p in pairs]
    return cmd + ["--", str(reqfile)]


def clean_plan(obj) -> dict | None:
    """The plan as the page shows it: numbers and short plain words only."""
    if not isinstance(obj, dict):
        return None
    secs = obj.get("seconds_estimate")
    gaps = [_plain(g, 40) for g in (obj.get("gaps") if isinstance(obj.get("gaps"), list) else [])[:MAX_GAPS] if isinstance(g, str)]
    pid = obj.get("plan_id")
    return {"can_build": obj.get("can_build") is True and isinstance(pid, str) and bool(_ID.match(pid)), "plan_id": pid if isinstance(pid, str) and _ID.match(pid) else None,
            "says": _plain(obj.get("says"), 600), "gaps": [g for g in gaps if g], "seconds": round(float(secs), 1) if isinstance(secs, (int, float)) and not isinstance(secs, bool) and 0 <= secs < 86400 else None,
            "clips": obj.get("clips") if isinstance(obj.get("clips"), int) and not isinstance(obj.get("clips"), bool) and 0 <= obj["clips"] < 100000 else None,
            "notes": [_plain(n, 300) for n in (obj.get("notes") if isinstance(obj.get("notes"), list) else [])[:6] if isinstance(n, str)],
            "heard": [h["name"] for h in WC.heard_notes(obj)]}      # FACES 12-07: names of videos already heard (an optional field of the engine's plan)


def last_words(text: str) -> str:
    """The engine's own words for a refusal (the last lines of its error output), cut down to plain text."""
    lines = [_plain(x, 300) for x in str(text or "").splitlines() if x.strip()]
    got = " ".join(l for l in lines[-2:] if l)
    return re.sub(r"^refused:\s*", "", got)[:400] or W_BIG_REFUSAL


class SongRunner:
    """One song request at a time: choices, See the plan, Build. Injected for tests: popen, kill, pick (the song file dialog), clock-free."""

    def __init__(self, airq, folders, *, engine_dir, work_dir, out_dir, python=None, popen=subprocess.Popen, kill=None, pick=None, poll_s: float = 0.2):
        self.airq, self.folders = airq, folders
        self.engine_dir, self.work_dir, self.out_dir = Path(engine_dir), Path(work_dir), Path(out_dir)
        self.python = python or sys.executable
        self.popen, self.kill, self.poll_s = popen, kill, poll_s
        self.pick = pick or _ms.pick_audio_file
        self._lock = threading.Lock()
        self._threads: list = []
        self._st: dict = {}           # project id -> {"song": Path|None, "rights": bool, "plan": {...}|None, "result": {...}|None}
        self.job = None
        self._n = 0

    # --- what the page shows
    def _state(self, pid) -> dict:
        return self._st.setdefault(pid, {"song": None, "rights": False, "plan": None, "result": None})

    def _req(self, pid):
        got = self.airq.request_for(pid)
        return got if got and is_song_request(got[0]) else None

    def _names(self, req) -> list:
        return [n for n in (req.get("folders") or []) if isinstance(n, str)]

    def _sig(self, pid, req, sha) -> str:
        """What a plan is made for: the request (its fingerprint), the song file (path, size, time) and each folder's path. Local only; never shown or sent."""
        st, have = self._state(pid), self.folders.get(pid)
        song = st["song"]
        try:
            ss = song.stat()
            sd = [str(song), ss.st_size, ss.st_mtime_ns]
        except (OSError, AttributeError):
            sd = [str(song)]
        return hashlib.sha256(json.dumps({"sha": sha, "song": sd, "folders": sorted((n, str(have.get(n))) for n in self._names(req))}, sort_keys=True).encode("utf-8")).hexdigest()

    def busy(self) -> bool:
        j = self.job
        return bool(j and j["state"] in ("planning", "building"))

    def view(self, pid: str) -> dict:
        with self._lock:
            got = self._req(pid)
            if not got:
                return {"song": False}
            req, sha = got
            st, have = self._state(pid), self.folders.get(pid)
            names = self._names(req)
            folders = [{"name": n, "chosen": n in have and Path(have[n]).is_dir()} for n in names]
            song = st["song"]
            plan, j = st["plan"], self.job
            mine = bool(j and j["project_id"] == pid)
            stale = bool(plan and plan["sig"] != self._sig(pid, req, sha))
            ready = all(f["chosen"] for f in folders) and song is not None and st["rights"]
            state = "needs"
            if mine and j["state"] in ("planning", "building"):
                state = j["state"]
            elif plan and stale:
                state = "stale"
            elif plan:
                state = "planned" if plan["can_build"] else "cannot"
            elif st["result"]:
                state = st["result"]["state"]
            elif ready:
                state = "ready"
            busy = self.busy()
            out = {"song": True, "line": quoted(req.get("phrase")), "folders": folders, "song_name": song.name if song else "", "song_chosen": song is not None, "rights": st["rights"], "state": state, "busy": busy,
                   "can_plan": ready and not busy, "can_build": bool(plan and plan["can_build"] and not stale and not busy), "words": "", "says": "", "gaps": [], "seconds": None, "notes": [], "heard": [], "heard_note": WC.HEARD_NOTE, "film": "",
                   "local_words": W_LOCAL, "only_after": W_ONLY_AFTER, "yours_words": W_YOURS}
            if state in ("planned", "cannot", "stale") and plan:
                out.update(says=plan["says"], gaps=plan["gaps"], seconds=plan["seconds"], notes=plan["notes"], heard=list(plan.get("heard") or []))
            if state == "stale":
                out["words"] = W_STALE
            elif state == "cannot":
                out["words"] = W_CANNOT
            elif state == "planned":
                out["words"] = W_PLANNED_TAIL.strip()
            elif state == "planning":
                out["words"] = W_PLANNING
            elif state == "building":
                out["words"] = W_BUILDING
            elif st["result"]:
                out["words"] = st["result"]["words"]
                out["film"] = st["result"].get("film", "")
            elif state == "needs":
                out["words"] = W_NEED_FOLDERS if not all(f["chosen"] for f in folders) else (W_NEED_SONG if song is None else W_NEED_RIGHTS)
            return out

    # --- the person's choices (a change makes an earlier plan stale: the plan carries what it was made for)
    def set_song(self, pid: str, path) -> dict:
        with self._lock:
            if not self._req(pid):
                raise SongRefused(W_NOT_SONG)
        p = Path(str(path))
        if p.suffix.lower() not in _ms.AUDIO_EXTS or not p.is_file():
            raise SongRefused(W_NOT_SOUND)
        with self._lock:
            st = self._state(pid)
            st["song"], st["rights"], st["result"] = p, False, None          # a new song needs its own tick
        return self.view(pid)

    def choose_song(self, pid: str) -> dict:
        """The person's own press: the operating system's file dialog. Nothing is chosen when it is closed."""
        got = self.pick()
        if not got:
            return self.view(pid)
        return self.set_song(pid, got)

    def set_rights(self, pid: str, ok) -> dict:
        with self._lock:
            if not self._req(pid):
                raise SongRefused(W_NOT_SONG)
            self._state(pid)["rights"] = ok is True
        return self.view(pid)

    # --- See the plan
    def plan(self, pid: str, model: str = "base") -> dict:
        cached = self.airq.request_for(pid)
        seen = "unknown"
        if cached and not self.busy():
            try:
                seen = self.airq.recheck(pid, cached[1])
            except Exception:  # noqa: BLE001
                seen = "unknown"
        with self._lock:
            if self.busy():
                raise SongRefused(W_BUSY)
            got = self.airq.request_for(pid)
            if not got:
                raise SongRefused(W_GONE)
            if not is_song_request(got[0]):
                raise SongRefused(W_NOT_SONG)
            if seen == "changed":
                raise SongRefused(W_CHANGED)
            req, sha = got
            st, have = self._state(pid), self.folders.get(pid)
            names = self._names(req)
            if not names or any(n not in have for n in names):
                raise SongRefused(W_NEED_FOLDERS)
            if any(not Path(have[n]).is_dir() for n in names):
                raise SongRefused(W_FOLDER_GONE)
            if st["song"] is None:
                raise SongRefused(W_NEED_SONG)
            if not st["rights"]:
                raise SongRefused(W_NEED_RIGHTS)
            self._n += 1
            root = self.work_dir / "song-request-plans"
            root.mkdir(parents=True, exist_ok=True)
            while (root / f"{sha[:12]}-{self._n}").exists():
                self._n += 1
            pd = root / f"{sha[:12]}-{self._n}"          # a folder that did not exist: the engine never writes over an older plan
            pd.mkdir()
            reqfile, out = pd / "request.json", pd / "plan.json"
            reqfile.write_text(json.dumps(req, ensure_ascii=False), encoding="utf-8")
            wd = self.work_dir / "song-request-work"
            wd.mkdir(parents=True, exist_ok=True)
            pairs = [(n, have[n]) for n in names]
            st["plan"], st["result"] = None, None
            job = {"kind": "plan", "project_id": pid, "state": "planning", "stdout": [], "stderr": [], "cancelled": False, "out": out, "sig": self._sig(pid, req, sha), "model": model,
                   "pairs": pairs, "song": st["song"], "reqfile": reqfile, "wd": wd}
            self.job = job
            self._start(job, plan_command(self.python, reqfile, wd, out, model, pairs, st["song"]))
        return {"started": True}

    # --- Build: only from the person's own press, only for the plan they were shown
    def build(self, pid: str) -> dict:
        with self._lock:
            if self.busy():
                raise SongRefused(W_BUSY)
            got = self._req(pid)
            if not got:
                raise SongRefused(W_NOT_SONG)
            req, sha = got
            st = self._state(pid)
            plan = st["plan"]
            if not plan or not plan["can_build"] or not plan["plan_id"]:
                raise SongRefused(W_PLAN_FIRST)
            if plan["sig"] != self._sig(pid, req, sha):
                raise SongRefused(W_STALE)
            if not st["rights"]:                                # the tick can be taken back after the plan: no Build without it
                raise SongRefused(W_NEED_RIGHTS)
            have = self.folders.get(pid)
            if any(n not in have or not Path(have[n]).is_dir() for n in self._names(req)):
                raise SongRefused(W_FOLDER_GONE)
            self.out_dir.mkdir(parents=True, exist_ok=True)
            job = {"kind": "build", "project_id": pid, "state": "building", "stdout": [], "stderr": [], "cancelled": False}
            self.job = job
            st["plan"] = None                                   # one press, one plan: another build needs its own plan
            cmd = build_command(self.python, plan["reqfile"], plan["wd"], self.out_dir, plan["model"], plan["pairs"], plan["song"], plan["plan_id"])
            self._start(job, cmd)
        return {"started": True}

    def cancel(self) -> dict:
        with self._lock:
            j = self.job
            if not j or j["state"] not in ("planning", "building"):
                return {"state": "none"}
            j["cancelled"] = True
            j["state"] = "cancelled"
            self._state(j["project_id"])["result"] = {"state": "cancelled", "words": W_CANCELLED}
            proc = j.get("proc")
        if proc is not None and proc.poll() is None:
            try:
                (self.kill or (lambda p: p.kill()))(proc)       # my own job, by its process, never by name
            except Exception:  # noqa: BLE001
                pass
        return {"state": "cancelled"}

    def join(self, timeout=60):
        for t in list(self._threads):
            t.join(timeout)

    # --- the process
    def _start(self, job, cmd):
        env = WC.child_env(self.engine_dir, self.work_dir)      # FACES 12-07: the one saved-words folder for every engine run
        job["proc"] = self.popen(cmd, cwd=str(self.engine_dir), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        readers = []
        for stream, into in ((job["proc"].stdout, job["stdout"]), (job["proc"].stderr, job["stderr"])):
            if stream is not None:
                r = threading.Thread(target=lambda s=stream, i=into: [i.append(x.rstrip("\n")[:500]) for x in s], daemon=True)
                r.start()
                readers.append(r)
        t = threading.Thread(target=lambda: self._watch(job, readers), daemon=True)
        self._threads = [x for x in self._threads if x.is_alive()] + [t]
        t.start()

    def _watch(self, job, readers):
        try:
            job["proc"].wait()
        except Exception:  # noqa: BLE001
            pass
        for r in readers:
            r.join(5)
        rc = job["proc"].returncode
        with self._lock:
            if job["cancelled"]:
                return
            pid, st = job["project_id"], self._state(job["project_id"])
            if job["kind"] == "plan":
                self._plan_done(job, rc, st, pid)
            else:
                self._build_done(job, rc, st)

    def _plan_done(self, job, rc, st, pid):
        if rc in (0, 3):
            try:
                plan = clean_plan(json.loads(Path(job["out"]).read_text(encoding="utf-8")))
            except (OSError, ValueError):
                plan = None
            if plan and (rc == 3 or plan["can_build"]):
                plan.update(sig=job["sig"], model=job["model"], pairs=job["pairs"], song=job["song"], reqfile=job["reqfile"], wd=job["wd"])
                if rc == 3:
                    plan["can_build"] = False                  # exit 3: it cannot be sung, whatever the file says
                st["plan"] = plan
                job["state"] = "planned" if plan["can_build"] else "cannot"
                return
        if rc == 2:
            st["result"] = {"state": "refused", "words": W_REFUSED + " " + last_words("\n".join(job["stderr"]))}
            job["state"] = "refused"
        else:
            st["result"] = {"state": "bug", "words": W_BUG}          # exit 4, a crash, or a plan that could not be read: nothing was made
            job["state"] = "bug"

    def _build_done(self, job, rc, st):
        built = [x for x in job["stdout"] if x.startswith("built ")]
        name = built[-1].split(" ", 2)[1] if built and len(built[-1].split(" ", 2)) > 1 else ""
        name = Path(name).name
        if rc == 0 and name.lower().endswith(".mp4") and (self.out_dir / name).is_file():
            st["result"] = {"state": "built", "words": W_BUILT, "film": name}
            job["state"] = "built"
            return
        if rc == 2:
            st["result"] = {"state": "failed", "words": W_BUILD_FAILED + " " + last_words("\n".join(job["stderr"]))}
        else:
            st["result"] = {"state": "failed", "words": W_BUILD_FAILED}
        job["state"] = "failed"
