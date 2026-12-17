"""Voice Match game (Game night, Beta, GAMES 12-15, Ryan's typed task): the host picks a clip of a character, a player does the line into the phone's
microphone, and the computer scores how close the impression sounds (FACES' Voice Match scorer, tools/maker_voicematch.py) and plays the two back
one after the other. The host chooses the tone (Kind, or Roast and hype) on the computer's page only.

OFF BY DEFAULT, ITS OWN SWITCH: it needs the Karaoke switch AND its own (the maker flag --karaoke-line or RYAGRAM_MAKER_KARAOKE_LINE=1). With
either off no route exists and nothing shows.

WHAT STAYS WHERE. The character clip is the host's own file: it is read where it is and never copied, moved or changed. The phone is the microphone
only (never the camera); its recording comes to this computer's work folder through the same phone room as Karaoke Sing, is played and scored
here only, and is deleted on Done, on a new phone recording, when the phone room closes and when the app closes. Nothing is uploaded or sent;
the answer holds no path. The score is a rough estimate of how alike two recordings sound, never who is speaking. All words FOR RYAN'S YES."""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import karaoke_phone as P       # noqa: E402
import karaoke_tone as TONE     # noqa: E402
import maker_karaoke as MK      # noqa: E402
import maker_voicematch as VM   # noqa: E402

PAGE_DIR = HERE / "maker-karaoke"
ASSETS = {"/karaoke/line": ("line.html", "text/html; charset=utf-8"), "/karaoke/line.js": ("line.js", "text/javascript; charset=utf-8"),
          "/karaoke/line.css": ("line.css", "text/css; charset=utf-8")}
PHONE_PAGE = "line-phone.html"
LINE_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; media-src blob:; base-uri 'none'; "
            "form-action 'none'; frame-ancestors 'none'")
SCORE_FULL = 0.70                # provisional: the likeness that shows as 100 points (FACES' "close" band starts at 0.50, which shows as 71)
MAX_PLAY_BYTES = 200_000_000     # a character clip bigger than this is scored but not played back on the page
PLAY_TYPES = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aac": "audio/aac", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".flac": "audio/flac",
              ".webm": "audio/webm", ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".3gp": "audio/3gpp", ".mkv": "video/x-matroska", ".avi": "video/x-msvideo"}

# ---- the words (FOR RYAN'S YES)
W_TITLE = "Voice Match game (Beta)"
W_INTRO = ("Choose a short clip of a character saying one line. Each player listens, then does the line into their phone. "
           "The computer scores how close the impression sounds and plays the two back.")
W_RIGHTS = "Use a clip you made or have the right to use. It stays where it is on this computer: Ryagram only reads it."
W_STAYS = "Recordings stay on this computer. The phone is only the microphone, never the camera. Each recording is deleted when you press Done."
W_CLIP_LABEL = "Character clip"
W_CLIP_TIP = "Best: 3 to 15 seconds of one character speaking, with little music. Only the first minute is used."
W_NEED_CLIP = "The character clip is not chosen yet. Press Choose a clip, then press Score."
W_NEED_TAKE = "There is no recording of the line yet. Open the phone room, record the line on the phone and press Send, then press Score."
W_NO_TAKE_TO_PLAY = "There is no recording of the line to play yet."
W_NO_CLIP_TO_PLAY = "The character clip is not chosen yet, so there is nothing to play."
W_CLIP_TOO_BIG = "The character clip is too big to play here. It can still be scored. A shorter clip plays."
W_DONE = "Done. The recording of the line was deleted. The next player can go."
W_BAD = MK.W_BAD
W_BUSY = "A score is already being worked out. Wait for it, then press Score again."
W_FAILED = "The score stopped part way and nothing was kept. Press Score again. If it stops again, try a shorter clip."
W_CAVEAT = "This is a rough estimate of how alike two recordings sound. It cannot tell who is speaking, and it is not a test of anyone."
W_BETA = "Beta: the score is rough and has not been checked against listeners yet."
WHO_SWAP = (("Your recording", "Your recording of the line"), ("The reference clip", "The character clip"))


def w_score(points: int) -> str:
    return "Score: %d out of 100." % points


# ---- the tone (the host's choice): lines about the IMPRESSION only, never the person; tests check them against karaoke_tone.BANNED
LINES = {
    "close": ("Uncanny! For a second there the character was in the room.", "That impression lands. Take a bow!",
              "Spot on. The original had better watch out!", "Nailed it! Play that one again for the crowd!"),
    "some": ("Getting there. The character would squint, then nod.", "A fair impression. One more go and it clicks.",
             "Half way there, and the crowd is warming up.", "Not too shabby. Lean into it a little more!"),
    "not": ("That impression took a detour to a different character.", "Bold take! The crowd could not place it, but they enjoyed it.",
            "That was a brand new character. Try the original again!", "An original creation. Now try the one in the clip!"),
}


class Refused(ValueError):
    """A plain sentence for the person."""


def on() -> bool:
    """True only while the Karaoke switch AND this game's own switch are both on (the switch lives in maker_karaoke, which routes here)."""
    return MK._line_on()


def points(sim) -> int:
    """The likeness (a cosine) as 0 to 100 points: 0 at or below 0, 100 at SCORE_FULL or more."""
    try:
        s = float(sim)
    except (TypeError, ValueError):
        return 0
    if s != s:
        return 0
    return int(round(max(0.0, min(1.0, s / SCORE_FULL)) * 100))


def tone_words(tone, band: str, n: int) -> str | None:
    if TONE.clean_tone(tone) != "roast" or band not in LINES:
        return None
    return TONE.pick(LINES[band], n)


def _swap(words: str) -> str:
    for a, b in WHO_SWAP:
        words = words.replace(a, b)
    return words


class LineService:
    """The character clip (its path stays here), the phone room, the last score, and one score at a time."""

    def __init__(self, work_dir=None, picker=None, scorer=None, room_factory=None, exists=None, size=None):
        self._work = Path(work_dir) if work_dir else None
        self._picker = picker or VM.pick_sound_path
        self._scorer = scorer or VM.engine_score
        self._room_factory = room_factory or (lambda work: P.Room(work, page=PHONE_PAGE).start())
        self._exists = exists or os.path.isfile
        self._size = size or os.path.getsize
        self._lock = threading.Lock()
        self._clip = None
        self._room = None
        self._busy = False
        self._result = None
        self._rounds = 0

    def work_dir(self) -> Path:
        if self._work is None:
            work = None
            for name in ("desktop_maker", "__main__"):            # the running maker's own --work-dir
                st = getattr(sys.modules.get(name), "STATE", None)
                if isinstance(st, dict) and st.get("work"):
                    work = Path(st["work"])
                    break
            if work is None:
                import tempfile  # noqa: PLC0415
                work = Path(tempfile.gettempdir())
            self._work = work / "karaoke-line"
        return self._work

    def _take(self):
        room = self._room
        return str(room.take_path) if (room is not None and room.take_path) else None

    def view(self) -> dict:
        room = self._room.view() if self._room is not None else None
        take = self._take()
        res = self._result if (self._result is not None and self._result.get("_take") == take and take) else None
        return {"title": W_TITLE, "intro": W_INTRO, "rights": W_RIGHTS, "stays": W_STAYS, "clip_label": W_CLIP_LABEL, "clip_tip": W_CLIP_TIP,
                "clip": os.path.basename(self._clip) if self._clip else None, "none_chosen": VM.W_NONE_CHOSEN, "caveat": W_CAVEAT, "beta": W_BETA,
                "phone": room, "has_take": bool(take), "busy": self._busy,
                "result": ({k: v for k, v in res.items() if not k.startswith("_")} if res else None)}

    def choose_clip(self) -> dict:
        got = self._picker()
        if got and not str(got).lower().endswith(VM.SOUND_EXTS):
            raise Refused(_swap(VM.w_not_sound("ref")))
        if got:
            with self._lock:
                self._clip = str(got)
                self._result = None
        return self.view()

    def phone_open(self) -> dict:
        with self._lock:
            if self._room is None or self._room.state == "closed":
                try:
                    self._room = self._room_factory(self.work_dir())
                except P.Refused as e:
                    raise Refused(str(e)) from None
        return self.view()

    def phone_close(self) -> dict:
        with self._lock:
            room, self._room = self._room, None
            self._result = None
        if room is not None:
            room.close()
        return self.view()

    def done(self) -> dict:
        """This player is finished: the phone's recording is deleted (the character clip is the host's and stays chosen for the next player)."""
        if self._room is not None:
            self._room.discard()
        with self._lock:
            self._result = None
        v = self.view()
        v["msg"] = W_DONE
        return v

    def score(self, tone="kind") -> dict:
        with self._lock:
            if self._busy:
                raise Refused(W_BUSY)
            if not self._clip:
                raise Refused(W_NEED_CLIP)
            take = self._take()
            if not take:
                raise Refused(W_NEED_TAKE)
            if not self._exists(self._clip):
                raise Refused(_swap(VM.w_cant_open("ref")))
            if not self._exists(take):
                raise Refused(W_NEED_TAKE)
            self._busy = True
            clip = self._clip
        try:
            try:
                raw = self._scorer(take, clip)
                res = VM.plain_result(raw)
            except VM.Refused as e:
                raise Refused(_swap(str(e))) from None
            except Exception:  # noqa: BLE001
                raise Refused(W_FAILED) from None
        finally:
            with self._lock:
                self._busy = False
        pts = points(raw.get("similarity"))
        out = {"points": pts, "score_words": w_score(pts), "band": res["band"], "band_words": res["band_words"], "sure_words": res["sure_words"],
               "pitch_words": res["pitch_words"], "weak_words": res["weak_words"], "caveat": W_CAVEAT, "beta": W_BETA, "_take": take}
        with self._lock:
            tw = tone_words(tone, res["band"], self._rounds)
            self._rounds += 1
            if tw:
                out["tone"], out["tone_words"] = "roast", tw
            self._result = out
        return self.view()

    def audio(self, which: str):
        """The character clip or the phone's recording, for the computer's own page to play. Never sent to the phone."""
        if which == "mine":
            take = self._take()
            if not take or not self._exists(take):
                raise Refused(W_NO_TAKE_TO_PLAY)
            p = Path(take)
        elif which == "clip":
            if not self._clip or not self._exists(self._clip):
                raise Refused(W_NO_CLIP_TO_PLAY)
            p = Path(self._clip)
            if self._size(str(p)) > MAX_PLAY_BYTES:
                raise Refused(W_CLIP_TOO_BIG)
        else:
            raise Refused(W_BAD)
        return p.read_bytes(), PLAY_TYPES.get(p.suffix.lower(), "application/octet-stream")


_SERVICE = {"s": None}


def service() -> LineService:
    if _SERVICE["s"] is None:
        _SERVICE["s"] = LineService()
        import atexit  # noqa: PLC0415
        atexit.register(close_all)              # the app closing also closes the room and deletes the phone's recording
    return _SERVICE["s"]


def close_all() -> None:
    s = _SERVICE["s"]
    if s is not None:
        s.phone_close()


# ---------------------------------------------------------------------------------------------- the doors (maker_karaoke calls these)
def handles(path: str) -> bool:
    return path in ASSETS or path.startswith("/api/karaoke/line")


def get(path: str, query: str, send, send_json, auth, host_ok) -> bool:
    if not handles(path):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    if path in ASSETS:
        if path == "/karaoke/line" and not auth(query_ok=True):
            return True
        if path != "/karaoke/line" and not host_ok():
            send_json(403, {"error": "no"})
            return True
        name, ctype = ASSETS[path]
        send(200, (PAGE_DIR / name).read_bytes(), ctype, LINE_CSP)
        return True
    if not auth():
        return True
    s = service()
    if path == "/api/karaoke/line":
        send_json(200, s.view())
    elif path in ("/api/karaoke/line/audio-mine", "/api/karaoke/line/audio-clip"):
        try:
            data, ctype = s.audio("mine" if path.endswith("mine") else "clip")
        except Refused as e:
            send_json(404, {"error": str(e)})
            return True
        send(200, data, ctype, "default-src 'none'")
    else:
        send_json(404, {"error": "Not found."})
    return True


def post(path: str, body: dict, send_json) -> bool:
    if not path.startswith("/api/karaoke/line"):
        return False
    if not on():
        send_json(404, {"error": "Not found."})
        return True
    s = service()
    try:
        if path == "/api/karaoke/line/clip" and not body:
            send_json(200, s.choose_clip())
        elif path == "/api/karaoke/line/phone" and set(body) == {"open"} and isinstance(body["open"], bool):
            send_json(200, s.phone_open() if body["open"] else s.phone_close())
        elif path == "/api/karaoke/line/score" and set(body) <= {"tone"} and isinstance(body.get("tone", "kind"), str) and len(body.get("tone", "")) <= 12:
            send_json(200, s.score(body.get("tone", "kind")))
        elif path == "/api/karaoke/line/done" and not body:
            send_json(200, s.done())
        elif path in ("/api/karaoke/line/clip", "/api/karaoke/line/phone", "/api/karaoke/line/score", "/api/karaoke/line/done"):
            raise Refused(W_BAD)
        else:
            send_json(404, {"error": "Not found."})
    except Refused as e:
        send_json(400, {"error": str(e)})
    return True
