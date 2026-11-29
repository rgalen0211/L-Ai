"""GAME NIGHT from the desktop app (GAMES 11-29, release row G-2; Ryan 11-28 13:05 "Games playable with real clips via the desktop app local-file path"; CONNECT and
FACES 15:31/15:32: one new module, desktop_maker.py keeps only the routes, the button and the End button).

The person picks ONE video on this computer with the app's own file picker. This module starts the engine's one-video game night in its own process:

    python -m ryagram.games.room_server --wifi --video <that file> --from-library      (in the app's --engine folder, ryagram/games/one_video.py)

with the two game-room switches on for THAT child only. The engine finds the video's lines (its subtitles, or the library's own transcript of it, read only), cuts
the clips on this computer, serves the TV page on 127.0.0.1 and the phone page on the home Wi-Fi, uploads nothing and deletes the night's folder when the night ends.
This module only starts it, reads the lines it prints (the code, the phone address, the Wi-Fi and firewall words), opens the TV page in this computer's browser on the
person's press, and ends it:

    End the night  -> the room's OWN End the night (POST /api/host/end on 127.0.0.1 with its host key), so the room shows the final scores, then closes itself and deletes
                      its folder (about a minute later). Only if the child is still running END_WAIT_S later is it stopped, by ITS OWN PID only (never by name), and the
                      folder it named is reported in words (this module deletes nothing).

The host key in the TV address never goes to the page: the page gets the code, the phone address and the lines with the key hidden. Stdlib only.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

VIDEO_TYPES = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".wmv", ".mpg", ".mpeg", ".ts", ".m2ts")
SUB_TYPES = (".srt", ".vtt")  # GEO 11-29: the watch-along also runs from the episode's subtitle file alone (room_server --watch-along --subs)
MAX_LINES = 60
END_WAIT_S = 90
CLOSE_WAIT_S = 80             # GEO 11-29: closing the app waits this long for the room to close itself (its 60 s score screen, then it deletes its clips)
START_WAIT_S = 600            # the engine may transcribe nothing, but reading a big file's subtitle track can take a while
NOT_READY = ("This copy of the Ryagram engine has no one-video game night yet (it needs ryagram/games/one_video.py, Ryagram games-one-video-1128 or later). "
             "Game night comes with a later version of the app.")

NOT_READY_WATCH = ("This copy of the Ryagram engine has no watch-along yet (it needs ryagram/games/watch_along.py, Ryagram games-s1-watch-1129 or later). "
                   "Watch along comes with a later version of the app.")
MODES = ("night", "watch")    # GAMES 11-29: "night" = clips from the video on the TV; "watch" = S1 watch-along (the episode plays in your own streaming app)

_TV = re.compile(r"^TV: +(http://127\.0\.0\.1:\d+)/tv\?key=([A-Za-z0-9_\-]+)")
_PHONE = re.compile(r"^Phone: +(http://127\.0\.0\.1:\d+/phone) +code ([A-Z]+)")
_WIFI = re.compile(r"(http://(?!127\.)(?:\d{1,3}\.){3}\d{1,3}:\d+/phone)")        # the home Wi-Fi address, never 127.0.0.1
_FOLDER = re.compile(r"^Nothing is kept: .*?: (.+)$")
_KEY = re.compile(r"key=[A-Za-z0-9_\-]+")


class Refused(ValueError):
    """a plain-words reason, shown as it is"""


def _kill_tree(pid: int) -> None:
    """Stop ONE process and its children, by its own PID (never by name)."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"], capture_output=True, timeout=30)
    else:
        try:
            os.kill(int(pid), 9)
        except OSError:
            pass


class GameNight:
    """One game night at a time. `popen`, `opener`, `kill`, `browser` and `sleep` are injectable for the tests."""

    def __init__(self, engine_dir, *, python=None, popen=subprocess.Popen, opener=urllib.request.urlopen, kill=_kill_tree, browser=webbrowser.open,
                 sleep=time.sleep, end_wait_s: float = END_WAIT_S, close_wait_s: float = CLOSE_WAIT_S, note_file=None, say=print):
        self.engine = Path(engine_dir) if engine_dir else None
        self.close_wait_s = close_wait_s
        self.note_file = Path(note_file) if note_file else None    # GEO 11-29: a folder left when the app closed mid-night is named here, and shown next time
        self._say = say
        self.python = python or sys.executable
        self._popen, self._open, self._kill, self._browser, self._sleep = popen, opener, kill, browser, sleep
        self.end_wait_s = end_wait_s
        self._mu = threading.Lock()
        self._reset()

    def _reset(self):
        self.proc = None
        self.state = "idle"           # idle, starting, running, ending, ended, failed
        self.mode = "night"
        self.video = ""
        self.lines = []
        self.base = None              # http://127.0.0.1:<port> of the TV listener
        self._key = None              # the room's host key: never sent to the page
        self.code = ""
        self.phone = ""
        self.folder = ""
        self.rc = None
        self.words = ""

    # ------------------------------------------------------------ what the page may know
    def ready(self, mode: str = "night"):
        """None when this engine can run that mode, else the words saying why not."""
        if self.engine is None or not (self.engine / "ryagram" / "games" / "one_video.py").is_file():
            return NOT_READY
        if mode == "watch" and not (self.engine / "ryagram" / "games" / "watch_along.py").is_file():
            return NOT_READY_WATCH
        return None

    def left_before(self) -> list:
        """The folders nights left when the app closed during them, those still there (one line each in the note; GEO 11-29: a line is dropped once its folder
        is gone, so two nights cut short in a row are both named)."""
        if not self.note_file or not self.note_file.is_file():
            return []
        try:
            folders = [x.strip() for x in self.note_file.read_text(encoding="utf-8").splitlines() if x.strip()]
        except OSError:
            return []
        still = [f for f in dict.fromkeys(folders) if Path(f).exists()]
        if still != folders:
            try:
                self.note_file.write_text("".join(f + "\n" for f in still), encoding="utf-8")      # lines whose folder is gone are dropped (this module deletes nothing)
            except OSError:
                pass
        return still

    def view(self) -> dict:
        before = self.left_before()
        with self._mu:
            return {"ready": self.ready() is None, "why_not": self.ready() or "", "watch_ready": self.ready("watch") is None, "mode": self.mode,
                    "state": self.state, "video": self.video, "code": self.code,
                    "phone": self.phone, "has_tv": bool(self.base and self._key), "lines": list(self.lines[-MAX_LINES:]), "words": self.words,
                    "folder_left": self.folder if self.state == "ended" and self.words.startswith("The night's folder") else "",
                    "left_before": (("The last game night was still on when the app closed, and its clips were left here: " if len(before) == 1 else
                                     "Game nights were still on when the app closed, and their clips were left here: ") + "; ".join(before) + ". You can delete "
                                    + ("that folder." if len(before) == 1 else "those folders.") if before else "")}

    # ------------------------------------------------------------ start
    def start(self, video, mode: str = "night") -> dict:
        if mode not in MODES:
            raise Refused("Pick Game night or Watch along.")
        why = self.ready(mode)
        if why:
            raise Refused(why)
        p = Path(str(video or ""))
        if not str(video or "").strip() or not p.is_file():
            raise Refused("Pick a video file on this computer first." if mode == "night" else "Pick your copy of the episode, or its subtitle file, first.")
        subs = p.suffix.lower() in SUB_TYPES
        if subs and mode != "watch":
            raise Refused("A game night needs the video itself (its clips play on the TV). A subtitle file alone works for Watch along.")
        if not subs and p.suffix.lower() not in VIDEO_TYPES:
            raise Refused(f"That is not a file this game reads ({', '.join(VIDEO_TYPES + (SUB_TYPES if mode == 'watch' else ()))}).")
        with self._mu:
            if self.state in ("starting", "running", "ending"):
                raise Refused("A game night is already on. End it first.")
            self._reset()
            self.state, self.video, self.mode = "starting", p.name, mode
            env = {**os.environ, "RYAGRAM_GAME_ROOM": "1", "RYAGRAM_GAME_ROOM_WIFI": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
            try:
                argv = [self.python, "-u", "-m", "ryagram.games.room_server", "--wifi"] + (["--watch-along"] if mode == "watch" else []) + (
                    ["--subs", str(p.resolve())] if subs else ["--video", str(p.resolve()), "--from-library"])
                self.proc = self._popen(argv,
                                        cwd=str(self.engine), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, encoding="utf-8", errors="replace", creationflags=flags)
            except OSError as e:
                self.state, self.words = "failed", f"The game night could not start ({type(e).__name__})."
                raise Refused(self.words) from None
        threading.Thread(target=self._read, daemon=True).start()
        return self.view()

    def _read(self):
        proc = self.proc
        for raw in proc.stdout:
            line = raw.rstrip("\r\n")
            with self._mu:
                m = _TV.match(line)
                if m:
                    self.base, self._key = m.group(1), m.group(2)
                    self.state = "running"
                m = _PHONE.match(line)
                if m:
                    self.code = m.group(2)
                    self.phone = self.phone or m.group(1)    # a home Wi-Fi address already seen stays
                m = _WIFI.search(line)
                if m:
                    self.phone = m.group(1)                  # the home Wi-Fi address wins over the 127.0.0.1 one
                m = _FOLDER.match(line)
                if m:
                    self.folder = m.group(1).strip()
                shown = _KEY.sub("key=(hidden)", line)[:300]
                if shown.strip():
                    self.lines.append(shown)
                    del self.lines[:-200]
        rc = proc.wait()
        with self._mu:
            self.rc = rc
            if self.state == "starting":
                self.state = "failed"
                self.words = "The game night did not start. The lines below say why."
            elif self.state != "ended":          # it closed itself (End the night, or the room's own hours)
                self.state = "ended"
                # GEO 11-29 (low): "deleted" only when the folder the room named is really gone; otherwise it is named
                if self.folder and Path(self.folder).exists():
                    self.words = f"The night's folder was not deleted: {self.folder}. It holds tonight's clips; you can delete it."
                else:
                    self.words = "The game night has closed. Its clips are deleted."

    # ------------------------------------------------------------ the file picker (videos, and for the watch-along subtitle files too)
    def pick(self, mode: str = "night", runner=subprocess.run) -> list:
        """The operating system's own file dialog in its own process (tkinter must own its thread), offering the files this mode reads."""
        if mode not in MODES:
            raise Refused("Pick Game night or Watch along.")
        vids = " ".join("*" + e for e in VIDEO_TYPES)
        types = [("Video files", vids)] + ([("Subtitle files", " ".join("*" + e for e in SUB_TYPES))] if mode == "watch" else [])
        code = ("import json, tkinter as tk\nfrom tkinter import filedialog\nr = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
                f"res = filedialog.askopenfilename(title={('Pick the episode or its subtitle file' if mode == 'watch' else 'Pick the video for tonight')!r}, filetypes={types!r})\n"
                "print(json.dumps([res] if res else []))")
        r = runner([self.python, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=600)
        try:
            import json
            got = json.loads((r.stdout or "").strip().splitlines()[-1])
            return [str(x) for x in got if isinstance(x, str)][:1]
        except Exception:                            # noqa: BLE001  the dialog was closed or failed: nothing picked
            return []

    # ------------------------------------------------------------ the TV page
    def open_tv(self) -> dict:
        with self._mu:
            if self.state != "running" or not (self.base and self._key):
                raise Refused("There is no game night on right now.")
            url = f"{self.base}/tv?key={self._key}"
        self._browser(url)
        return {"opened": True}

    # ------------------------------------------------------------ end
    def end(self) -> dict:
        with self._mu:
            if self.state not in ("starting", "running"):
                raise Refused("There is no game night on right now.")
            base, key, proc = self.base, self._key, self.proc
            self.state = "ending"
            self.words = "Ending the night: the TV shows the final scores, then the room closes and deletes its clips (about a minute)."
        if base and key:
            try:
                req = urllib.request.Request(f"{base}/api/host/end", data=b'{"key": "' + key.encode("ascii") + b'"}', method="POST",
                                             headers={"X-Ryagram-Room": "1", "Content-Type": "application/json"})
                with self._open(req, timeout=15) as r:
                    r.read()
            except Exception:                        # noqa: BLE001  the room did not answer: the fallback below stops it
                pass
        threading.Thread(target=self._wait_or_stop, args=(proc,), daemon=True).start()
        return self.view()

    def _wait_or_stop(self, proc):
        waited = 0.0
        while proc.poll() is None and waited < self.end_wait_s:
            self._sleep(0.5)
            waited += 0.5
        if proc.poll() is None:
            self._kill(proc.pid)                     # its own PID only
            try:
                proc.wait(timeout=30)
            except Exception:                        # noqa: BLE001
                pass
            with self._mu:
                self.state = "ended"
                left = self.folder if self.folder and Path(self.folder).exists() else ""
                self.words = (f"The night's folder was not deleted because the room had to be stopped: {left}. It holds tonight's clips; you can delete it."
                              if left else "The game night was stopped. Its clips are deleted.")

    def close(self) -> None:
        """The app is closing during a night (GEO 11-29): the room's own End, then WAIT for the room to close itself and delete its clips (up to CLOSE_WAIT_S;
        the window says so). Only a room still running after that is stopped, by its own PID, and the folder it named is written to the note file, so the
        app names it the next time it opens."""
        proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        try:
            if self.state in ("starting", "running"):
                self.end()
        except Refused:
            pass
        self._say("Ending tonight's game night: the room shows the final scores, then deletes its clips. This takes about a minute; please wait.")
        waited = 0.0
        while proc.poll() is None and waited < self.close_wait_s:
            self._sleep(0.5)
            waited += 0.5
        if proc.poll() is None:
            self._kill(proc.pid)                     # its own PID only
        folder = self.folder
        if folder and Path(folder).exists():
            self._say(f"Tonight's clips were left in {folder}. You can delete that folder.")
            if self.note_file:
                try:
                    self.note_file.parent.mkdir(parents=True, exist_ok=True)
                    with self.note_file.open("a", encoding="utf-8") as f:          # one line per folder (GEO 11-29): an earlier night's line stays
                        f.write(folder + "\n")
                except OSError:
                    pass
