"""Check your matches (FACES 11-28, app patch v11): after a Plan, the app lists the person's own matches and the PERSON presses Confirm or Reject on each.

What this module does, in plain words:
  * It lists the clips of the draft this computer already holds (and, mixed in, a repeat of an earlier clip and, if a public-domain pack sits next to the app, a few of its clips). The page is never told
    which row is which: a row is a clip, a phrase, and the person's answer.
  * A clip is played from the person's own file on this computer (cut on demand with ffmpeg into a small file in the work folder). Nothing is uploaded and no AI is asked.
  * An answer is taken only from a press on the page, only after the clip was fetched and has had time to play (the speed bump below), one answer per call. There is no call that answers for many rows.
    HONEST LIMIT: a program that drives a real browser, or a person who reads the clip aloud to an AI, looks the same to this app. The rules are a speed bump, not proof of a person.
  * Answers are kept in one file in the work folder. Nothing leaves this computer until the person ticks the opt-in and presses Send. The send carries only closed fields: counts, the repeat check's
    counts and, for a public-domain pack clip, its pack id and the answer. No text, no file name, no path, no clip time, no phrase.
  * Confirmed answers count toward a free render (CONFIRMS_NEEDED of them). The app only SHOWS that count; the site decides what it awards.

Every number and route marked PLACEHOLDER below is for Ryan's yes or for BUILDER to fix; none of them is live.
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path

import ryagram_local_requests as _lr    # CONNECT 12-03 (walk 5 A6): a request written in the app is never sent anywhere, its answers included
import ryagram_padding as _pad               # CONNECT 12-03: the clip window for the person's overall padding

CONFIRMS_NEEDED = 10                    # PLACEHOLDER (FOR RYAN'S YES): how many confirmed matches earn one free render. The app only shows it.
CALIBRATE_ROUTE = "/node/calibrate-answers"      # PLACEHOLDER: no such route exists on the site yet (BUILDER). The closed body is REPORT_KEYS below.
LOCAL_SCHEMA = "ryagram.calibrate-local/0"
REPORT_SCHEMA = "ryagram.calibrate-report/0"
ANSWERS = ("confirm", "reject")
MAX_OWN = 30                            # the most of the person's own matches listed at once
MIN_OWN_FOR_REPEATS = 6                 # a list shorter than this has no repeat check
MAX_REPEATS = 2
MAX_GOLD = 3
MIN_LISTEN_S = 1.5                      # a pack clip (its length is not known here): an answer is refused sooner than this after the clip was fetched. The person's own clips use their own length less the slack below
LISTEN_SLACK_S = 0.2                    # a player's end of clip can come a little before the length the file says
MIN_CLIP_S = 0.3
CLIP_PAD_S = 1.0                        # v18 (Ryan's walk 2): a check clip keeps this much before and after the draft's window (which is only about a second long); the start never goes below 0 and the end never past the file's end
MAX_CLIP_S = 12.0                       # a longer span is not a match worth listening to: it is cut short to this
KEEP_LISTS = 8                          # lists kept in the local file (the newest)
REPORT_KEYS = ("schema", "project_id", "request_sha256", "confirmed", "rejected", "total", "repeat_total", "repeat_agree", "gold", "opt_in")
GOLD_KEYS = ("gold_id", "answer")
COUNT_CAP = 200
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)
_SHA = re.compile(r"^[0-9a-f]{64}$")
GOLD_ID = re.compile(r"^pd-[0-9]{3}$")
VIDEO_EXTS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv", ".mpg", ".mpeg", ".flv", ".rmvb")
RESULTS = ("ok", "offline", "refused", "app_refused", "slow_down")

# ---- the words the person reads (all FOR RYAN'S YES; listed in FACES-APP-V11-1128.md)
W_TITLE = "Check your matches"
W_INTRO = "Play each clip, then press Confirm if it says the phrase, or Reject if it does not. Your answers stay on this computer and do not change this film."
W_HINT = "Confirm and Reject open after you play the clip."
W_OPTIN = "My answers may be used to improve Ryagram."
W_OPTIN_NOTE = "If you tick this and press Send, Ryagram receives how many you confirmed and rejected, and nothing about your videos, words, file names or folders. You can leave it unticked: everything above still works, and nothing is sent."
W_SEND = "Send my answers"
W_NEED_ALL = "Answer every clip to send."
W_NEED_TICK = "Tick the box above to send."
W_SENT = "Sent. Thank you."
W_COULD_NOT_PLAY = "This clip could not be played here."
W_LOCAL = "This one was written here: its answers stay on this computer."
W_NOTHING = "There are no matches to check yet."
SEND_WORDS = {"ok": W_SENT, "offline": "Ryagram could not be reached. Your answers are saved on this computer; press Send again later.",
              "refused": "Ryagram did not take the answers. They are saved on this computer.", "app_refused": "The answers could not be sent. They are saved on this computer.",
              "slow_down": "Ryagram asks you to wait a little. Your answers are saved on this computer; press Send again later."}


def progress_words(confirmed: int) -> str:
    n = max(0, int(confirmed))
    return f"Confirmed: {n}. A free render needs {CONFIRMS_NEEDED} confirmed clips."


class Refused(ValueError):
    """A refusal in plain words for the person (the page shows it)."""


def item_id(project_id: str, file_name: str, in_s, out_s) -> str:
    h = hashlib.sha256(f"{project_id}|{str(file_name).replace(chr(92), '/').lower()}|{round(float(in_s), 3)}|{round(float(out_s), 3)}".encode("utf-8")).hexdigest()
    return h[:16]


def resolve_source(file_name, have):
    """The video a draft clip came from, inside the folder the person chose, or None. `have` = {folder name: directory}. The first part of the draft's file name is the folder (its request name or the last
    part of the chosen directory); the rest is read inside that directory only: a `..`, a drive letter, a link that leads out, or a non-video file gives None."""
    if not isinstance(file_name, str) or not isinstance(have, dict):
        return None
    parts = [x for x in file_name.replace("\\", "/").split("/") if x]
    if not parts or any(p in (".", "..") or ":" in p for p in parts):
        return None
    cands = []
    if len(parts) >= 2:
        first = parts[0].lower()
        cands = [(Path(d), parts[1:]) for n, d in have.items() if first in (str(n).lower(), Path(str(d)).name.lower())]
    if not cands and len(have) == 1:
        cands = [(Path(next(iter(have.values()))), parts)]
    for root, rest in cands:
        try:
            r = root.resolve()
            f = r.joinpath(*rest).resolve()
        except (OSError, ValueError):
            continue
        if f.is_relative_to(r) and f.is_file() and f.suffix.lower() in VIDEO_EXTS:
            return f
    return None


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf") else None


def _span_of(c):
    """[first matched word's start, last matched word's end] in the file, from a draft clip's words, or None (CONNECT 12-03: the padding sliders never cut into the matched words)."""
    ws = [w for w in (c.get("words") or []) if isinstance(w, dict) and _num(w.get("s")) is not None and _num(w.get("e")) is not None]
    return [min(float(w["s"]) for w in ws), max(float(w["e"]) for w in ws)] if ws else None


def padded_window(a: float, b: float, pad: float = CLIP_PAD_S) -> tuple:
    """The window a check clip is cut from: the draft's [a, b] with `pad` seconds more on each side. The start is never below 0 (a phrase at the start of a file gets less before it, not a negative time)."""
    return round(max(0.0, a - pad), 3), round(b + pad, 3)


def ffprobe_seconds(path, ffprobe: str | None = None):
    """The length in seconds of a media file as ffprobe reads it, or None (no ffprobe, an unreadable file, no length). An argument list, no shell; never raises."""
    exe = ffprobe or shutil.which("ffprobe")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        v = float(r.stdout.strip().splitlines()[0])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None
    return v if v == v and 0 < v < 1e7 else None


def ffmpeg_frame(src: Path, at: float, dst: Path, ffmpeg: str | None = None) -> bool:
    """ONE small picture (a jpg, 320 wide) of src at `at` seconds, on this computer. An argument list, no shell; True when a file was written. .rmvb is read from the start, as in ffmpeg_cut."""
    exe = ffmpeg or shutil.which("ffmpeg")
    if not exe:
        return False
    at = max(0.0, float(at))
    pre = 0.0 if src.suffix.lower() == ".rmvb" else min(3.0, at)
    cmd = [exe, "-v", "error", "-y"]
    if pre:
        cmd += ["-ss", f"{at - pre:.3f}"]
    tmp = dst.with_name(dst.name + ".part.jpg")
    cmd += ["-i", str(src), "-ss", f"{(at if not pre else pre):.3f}", "-frames:v", "1", "-vf", "scale=320:-2", "-q:v", "6", str(tmp)]
    try:
        subprocess.run(cmd, capture_output=True, timeout=60, check=True, stdin=subprocess.DEVNULL)
        if tmp.is_file() and tmp.stat().st_size > 0:
            os.replace(tmp, dst)
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
    return False


def ffmpeg_cut(src: Path, start: float, end: float, dst: Path, ffmpeg: str | None = None) -> bool:
    """Cut [start, end] of src into a small playable mp4 at dst, on this computer. An argument list, no shell; True when a file was written. A coarse seek first (fast), then an exact one; .rmvb is read
    from the start (a coarse seek puts its sound off)."""
    exe = ffmpeg or shutil.which("ffmpeg")
    if not exe:
        return False
    dur = max(MIN_CLIP_S, min(end - start, MAX_CLIP_S))
    pre = 0.0 if src.suffix.lower() == ".rmvb" else min(3.0, max(0.0, start))
    cmd = [exe, "-v", "error", "-y"]
    if pre:
        cmd += ["-ss", f"{start - pre:.3f}"]
    cmd += ["-i", str(src), "-ss", f"{(start if not pre else pre):.3f}", "-t", f"{dur:.3f}", "-vf", "scale=-2:360", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-c:a", "aac", "-movflags", "+faststart", str(dst)]
    tmp = dst.with_name(dst.name + ".part.mp4")
    cmd[-1] = str(tmp)
    try:
        subprocess.run(cmd, capture_output=True, timeout=180, check=True, stdin=subprocess.DEVNULL)
        if tmp.is_file() and tmp.stat().st_size > 0:
            os.replace(tmp, dst)
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
    return False


def check_report(p) -> list:
    """Problems with a calibrate report, in words; [] means it may be sent. Exactly the closed keys; counts whole and in range; the pack ids and answers from their fixed lists; no string that is a path or an
    address; the opt-in must be true (nothing is sent without it)."""
    bad = []
    if not isinstance(p, dict) or set(p) != set(REPORT_KEYS):
        return ["The report has missing or extra fields."]
    if p["schema"] != REPORT_SCHEMA:
        bad.append("The schema is not known.")
    if not (isinstance(p["project_id"], str) and _UUID.match(p["project_id"])):
        bad.append("The request is not recognised.")
    if not (isinstance(p["request_sha256"], str) and _SHA.match(p["request_sha256"])):
        bad.append("The request fingerprint is not recognised.")
    for k in ("confirmed", "rejected", "total", "repeat_total", "repeat_agree"):
        v = p[k]
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= COUNT_CAP:
            bad.append(f"{k} is not a whole number in range.")
    if not bad and (p["confirmed"] + p["rejected"] > p["total"] or p["repeat_agree"] > p["repeat_total"]):
        bad.append("The counts do not add up.")
    g = p["gold"]
    if not isinstance(g, list) or len(g) > MAX_GOLD * 2:
        bad.append("The known-answer list is not a short list.")
    else:
        for row in g:
            if not (isinstance(row, dict) and set(row) == set(GOLD_KEYS) and isinstance(row["gold_id"], str) and GOLD_ID.match(row["gold_id"]) and row["answer"] in ANSWERS):
                bad.append("A known-answer row is not from the fixed lists.")
                break
    if p["opt_in"] is not True:
        bad.append("Nothing is sent without the opt-in.")
    return bad


def report_calibration(signin, payload) -> str:
    """Send one closed calibrate report through the app's own sign-in (the same `signin.api` the compilation report uses). One word of RESULTS; never raises. A report that fails check_report is not sent."""
    try:
        if check_report(payload):
            return "app_refused"
        status, obj = signin.api("POST", CALIBRATE_ROUTE, dict(payload))
        if status == 200 and isinstance(obj, dict) and obj.get("ok") is True:
            return "ok"
        if isinstance(status, int) and not isinstance(status, bool) and (status <= 0 or status >= 500):
            return "offline"
        if status == 429:
            return "slow_down"
        return "refused"
    except Exception:  # noqa: BLE001
        return "offline"


class Calibrate:
    """The matches list of each request on this computer, the person's answers, and the one send. Everything is under one lock; the file is written whole (a temp file, then a replace)."""

    def __init__(self, path, clips_dir, signin, *, clock=time.time, cutter=None, framer=None, gold_dir=None, seed=None, prober=None):
        self.path, self.clips_dir, self.signin = Path(path), Path(clips_dir), signin
        self.clock, self.gold_dir = clock, (Path(gold_dir) if gold_dir else None)
        self._cut = cutter or ffmpeg_cut
        self._frame = framer or ffmpeg_frame
        self._probe = prober or ffprobe_seconds       # v18: the length of a source file, so a clip's end is never past the file's end
        self._seed = seed
        self._lock = threading.Lock()
        self._heard: dict = {}              # (list key, item id) -> the time the clip was first fetched; in memory only, so a restart means playing it again
        self._data = self._read()

    # ---- the file
    def _read(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(d, dict) and d.get("schema") == LOCAL_SCHEMA and isinstance(d.get("lists"), dict):
                return d
        except (OSError, ValueError):
            pass
        return {"schema": LOCAL_SCHEMA, "lists": {}}

    def _save(self) -> None:
        lists = self._data["lists"]
        for k in sorted(lists, key=lambda k: lists[k].get("made", 0))[:-KEEP_LISTS]:
            del lists[k]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

    @staticmethod
    def key(project_id: str, sha: str) -> str:
        return f"{project_id}:{str(sha)[:12]}"

    # ---- the list
    def _gold_pack(self) -> list:
        """The public-domain pack beside the app (pack.json in gold_dir), as a list of {id, file, phrase}; [] when there is none. The pack carries no answer key: the site holds it."""
        if not self.gold_dir:
            return []
        try:
            rows = json.loads((self.gold_dir / "pack.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        out = []
        for r in rows if isinstance(rows, list) else []:
            if isinstance(r, dict) and isinstance(r.get("id"), str) and GOLD_ID.match(r["id"]) and isinstance(r.get("file"), str) and isinstance(r.get("phrase"), str) and r["phrase"].strip():
                f = (self.gold_dir / r["file"]).resolve()
                if f.is_file() and f.is_relative_to(self.gold_dir.resolve()):
                    out.append({"id": r["id"], "file": r["file"], "phrase": r["phrase"].strip()[:120]})
        return out

    def ensure(self, project_id: str, src: dict, have: dict) -> dict:
        """The list for this request (made once per request fingerprint, from the first Plan's draft), as the stored list. `src` = {sha, phrase, clips}. Own clips that cannot be found in the chosen
        folders are left out. A second Plan of the same request does not change the list and does not open a second one to send."""
        k = self.key(project_id, src["sha"])
        with self._lock:
            got = self._data["lists"].get(k)
            if got:
                if got.get("pad") != CLIP_PAD_S:           # v18: a list made before the padding gets it once (the row ids do not change)
                    for i in got.get("items") or []:
                        if i.get("kind") in ("own", "repeat"):
                            i["in_s"], i["out_s"] = padded_window(i["in_s"], i["out_s"])
                    got["pad"] = CLIP_PAD_S
                    self._save()
                return got
            seed = self._seed if self._seed is not None else secrets.randbits(48)
            rng = random.Random(seed)
            own, seen = [], set()
            for c in src.get("clips") or []:
                if not isinstance(c, dict):
                    continue
                a, b = _num(c.get("in_s")), _num(c.get("out_s"))
                if a is None or b is None or b - a < MIN_CLIP_S or a < 0:
                    continue
                iid = item_id(project_id, c.get("file_name", ""), a, b)
                if iid in seen or resolve_source(c.get("file_name"), have) is None:
                    continue
                seen.add(iid)
                pa, pb = padded_window(a, b)                 # the row id above is from the draft's own window; the clip that is cut and played is the padded one
                own.append({"id": iid, "kind": "own", "file_name": str(c["file_name"]), "in_s": pa, "out_s": pb, "phrase": str(src.get("phrase") or "")[:200], "draft_in": a, "draft_out": b, "span": _span_of(c)})
                if len(own) >= MAX_OWN:
                    break
            items = list(own)
            if len(own) >= MIN_OWN_FOR_REPEATS:
                for n, i in enumerate(sorted(rng.sample(range(len(own) - 3), MAX_REPEATS)), 1):
                    rep = {**own[i], "id": own[i]["id"] + f"~r{n}", "kind": "repeat", "of": own[i]["id"]}
                    items.insert(rng.randint(min(len(items), items.index(own[i]) + 3), len(items)), rep)
            if own:
                pack = self._gold_pack()
                for g in rng.sample(pack, min(MAX_GOLD, len(pack))):
                    items.insert(rng.randint(0, len(items)), {"id": "g-" + g["id"], "kind": "gold", "gold_id": g["id"], "file": g["file"], "phrase": g["phrase"]})
            for it in items:
                it["ref"] = hashlib.sha256(f"{seed}|{it['id']}".encode()).hexdigest()[:12]          # the page's name for a row: it says nothing about which kind of row it is
            got = {"seed": seed, "made": self.clock(), "phrase": str(src.get("phrase") or "")[:200], "items": items, "answers": {}, "unplayable": [], "opt_in": False, "sent": False, "pad": CLIP_PAD_S}
            self._data["lists"][k] = got
            self._save()
            return got

    @staticmethod
    def _own(lst) -> list:
        return [i for i in lst["items"] if i["kind"] == "own"]

    @staticmethod
    def _complete(lst) -> bool:
        ans, bad = lst["answers"], set(lst["unplayable"])
        rows = [i["id"] for i in lst["items"] if i["id"] not in bad]
        return bool(rows) and all(i in ans for i in rows)

    def view(self, project_id: str, sha: str) -> dict:
        """What the page may know: a row number, a phrase, the person's answer. Not which row is a repeat or a pack clip, no file name, no time."""
        with self._lock:
            lst = self._data["lists"].get(self.key(project_id, sha))
            if not lst or not self._own(lst):
                return {"available": False, "words": W_NOTHING}
            ans, bad = lst["answers"], set(lst["unplayable"])
            own = self._own(lst)
            conf = sum(1 for i in own if ans.get(i["id"]) == "confirm")
            rej = sum(1 for i in own if ans.get(i["id"]) == "reject")
            comp = self._complete(lst)
            return {"available": True, "title": W_TITLE, "intro": W_INTRO, "hint": W_HINT, "phrase": lst["phrase"],
                    "items": [{"n": n, "id": i["ref"], "phrase": i.get("phrase") or lst["phrase"], "answer": ans.get(i["id"]), "unplayable": i["id"] in bad} for n, i in enumerate(lst["items"], 1)],
                    "confirmed": conf, "rejected": rej, "needed": CONFIRMS_NEEDED, "progress_words": progress_words(conf), "complete": comp,
                    "opt_in": bool(lst["opt_in"]), "optin_words": W_OPTIN, "optin_note": W_OPTIN_NOTE, "sent": bool(lst["sent"]),
                    "can_send": bool(comp and lst["opt_in"] and not lst["sent"]),
                    "send_words": (W_SENT if lst["sent"] else (W_NEED_ALL if not comp else (W_NEED_TICK if not lst["opt_in"] else ""))), "send_label": W_SEND}

    def _item(self, lst, iid):
        for i in lst["items"]:
            if i["ref"] == iid:
                return i
        raise Refused("That clip is not in this list.")

    def clip(self, project_id: str, sha: str, iid, have: dict, pad=None) -> Path:
        """The playable file for one row, made on first use. Marks the moment it was fetched (the speed bump). A clip that cannot be made is marked unplayable and is not asked about.
        `pad` = (before, after, baked before, baked after) in seconds when the person's own padding applies (CONNECT 12-03, Ryan's walk 4 finding 3): the clip is then the film's own clip for that
        padding, so what is heard is what Build makes. Without it (or for a list made before this) the clip is the draft's window with 1.0 s more on each side, as v18 had it."""
        k = self.key(project_id, sha)
        with self._lock:
            lst = self._data["lists"].get(k)
            if not lst:
                raise Refused("Press Plan on this request first, so the matches are listed.")
            it = self._item(lst, iid)
            if lst["sent"]:
                raise Refused("These answers were already sent.")
            self.clips_dir.mkdir(parents=True, exist_ok=True)
            if it["kind"] == "gold":
                f = (self.gold_dir / it["file"]).resolve() if self.gold_dir else None
                if not f or not f.is_file() or not f.is_relative_to(self.gold_dir.resolve()):
                    raise Refused(W_COULD_NOT_PLAY)
            else:
                srcf = resolve_source(it["file_name"], have)
                prev_win = it.get("win")
                if pad is not None and "draft_in" in it and srcf is not None:
                    if it.get("fl") is None:
                        it["fl"] = self._probe(srcf)             # the file's length, asked once per row (a slider is moved many times)
                    c = {"in_s": it["draft_in"], "out_s": it["draft_out"], "words": ([{"s": it["span"][0], "e": it["span"][1]}] if it.get("span") else [])}
                    it["win"] = list(_pad.window(c, pad[0], pad[1], pad[2], pad[3], it.get("fl")))      # the window that is played; the answer's listening time follows it (in_s and out_s stay the v18 window)
                    tag = "|win%.3f-%.3f" % (it["win"][0], it["win"][1])
                    cut_a, cut_b = it["win"]
                    self._save()
                else:
                    it.pop("win", None)
                    if srcf is not None and not it.get("end_ok"):
                        fl = self._probe(srcf)                  # v18: never past the end of the file (a phrase near the end gets less after it); the window is cut short once and kept
                        if fl is not None:
                            if it["out_s"] > fl and fl - it["in_s"] >= MIN_CLIP_S:
                                it["out_s"] = round(fl, 3)
                            it["end_ok"] = True
                            self._save()
                    tag = "|pad" + str(CLIP_PAD_S)
                    cut_a, cut_b = it["in_s"], it["out_s"]
                dst = self.clips_dir / (hashlib.sha256((k + it["id"] + tag).encode()).hexdigest()[:24] + ".mp4")
                if not dst.is_file():
                    if srcf is None or not self._cut(srcf, cut_a, cut_b, dst):
                        if it["id"] not in lst["unplayable"]:
                            lst["unplayable"].append(it["id"])
                            self._save()
                        raise Refused(W_COULD_NOT_PLAY)
                f = dst
            if it.get("win") and it["win"] != prev_win:
                self._heard[(k, it["id"])] = self.clock()       # another window is another clip: it has to be played before an answer
            self._heard.setdefault((k, it["id"]), self.clock())
            return f

    def thumb(self, project_id: str, sha: str, iid, have: dict) -> Path:
        """ONE picture for a row (the first frame of the match), made on first use. It does NOT mark the clip as fetched, so it never starts the speed bump: only the clip itself does. A picture that cannot be made is
        simply not shown (the row keeps its plain Play button); it never marks the clip unplayable."""
        k = self.key(project_id, sha)
        with self._lock:
            lst = self._data["lists"].get(k)
            if not lst:
                raise Refused("Press Plan on this request first, so the matches are listed.")
            it = self._item(lst, iid)
            if lst["sent"]:
                raise Refused("These answers were already sent.")
            self.clips_dir.mkdir(parents=True, exist_ok=True)
            dst = self.clips_dir / (hashlib.sha256((k + it["id"] + "|thumb").encode()).hexdigest()[:24] + ".jpg")
            if dst.is_file():
                return dst
            if it["kind"] == "gold":
                srcf = (self.gold_dir / it["file"]).resolve() if self.gold_dir else None
                if not srcf or not srcf.is_file() or not srcf.is_relative_to(self.gold_dir.resolve()):
                    raise Refused(W_COULD_NOT_PLAY)
                at = 0.1
            else:
                srcf = resolve_source(it["file_name"], have)
                at = it["in_s"] + 0.2
            if srcf is None or not self._frame(srcf, at, dst):
                raise Refused(W_COULD_NOT_PLAY)
            return dst

    def answer(self, project_id: str, sha: str, iid, answer) -> dict:
        """One answer for one row. Refused unless the clip was fetched here and had time to play, and unless the list was not yet sent. The answer is only 'confirm' or 'reject'."""
        if answer not in ANSWERS:
            raise Refused("Bad request.")
        k = self.key(project_id, sha)
        with self._lock:
            lst = self._data["lists"].get(k)
            if not lst:
                raise Refused("Press Plan on this request first, so the matches are listed.")
            it = self._item(lst, iid)
            if lst["sent"]:
                raise Refused("These answers were already sent.")
            t0 = self._heard.get((k, it["id"]))
            win = it.get("win") or [it.get("in_s", 0), it.get("out_s", 0)]
            need = MIN_LISTEN_S if it["kind"] == "gold" else max(MIN_CLIP_S, min(win[1] - win[0], MAX_CLIP_S) - LISTEN_SLACK_S)
            if t0 is None or self.clock() - t0 < need:
                raise Refused("Play the clip to the end first.")
            lst["answers"][it["id"]] = answer
            self._save()
        return {"saved": True}

    def set_opt_in(self, project_id: str, sha: str, on) -> dict:
        if not isinstance(on, bool):
            raise Refused("Bad request.")
        if _lr.is_local(project_id):
            raise Refused(W_LOCAL)
        with self._lock:
            lst = self._data["lists"].get(self.key(project_id, sha))
            if not lst:
                raise Refused("Press Plan on this request first, so the matches are listed.")
            if lst["sent"]:
                raise Refused("These answers were already sent.")
            lst["opt_in"] = on
            self._save()
        return {"opt_in": on}

    def payload(self, project_id: str, sha_full: str, lst) -> dict:
        ans, bad = lst["answers"], set(lst["unplayable"])
        own = [i for i in self._own(lst) if i["id"] not in bad]
        reps = [i for i in lst["items"] if i["kind"] == "repeat" and i["id"] in ans and i["of"] in ans]
        return {"schema": REPORT_SCHEMA, "project_id": project_id, "request_sha256": sha_full,
                "confirmed": sum(1 for i in own if ans.get(i["id"]) == "confirm"), "rejected": sum(1 for i in own if ans.get(i["id"]) == "reject"), "total": len(own),
                "repeat_total": len(reps), "repeat_agree": sum(1 for i in reps if ans[i["id"]] == ans[i["of"]]),
                "gold": [{"gold_id": i["gold_id"], "answer": ans[i["id"]]} for i in lst["items"] if i["kind"] == "gold" and i["id"] in ans and i["id"] not in bad],
                "opt_in": bool(lst["opt_in"])}

    def send(self, project_id: str, sha_full: str) -> dict:
        """The one send: only when every playable row is answered, the opt-in is ticked and the list was not sent. The word is the closed result; a send the site took locks the answers."""
        if _lr.is_local(project_id):
            raise Refused(W_LOCAL)                      # a request written in this app: nothing about it leaves this computer
        k = self.key(project_id, sha_full)
        with self._lock:
            lst = self._data["lists"].get(k)
            if not lst:
                raise Refused("Press Plan on this request first, so the matches are listed.")
            if lst["sent"]:
                raise Refused("These answers were already sent.")
            if not self._complete(lst):
                raise Refused(W_NEED_ALL)
            if not lst["opt_in"]:
                raise Refused(W_NEED_TICK)
            body = self.payload(project_id, sha_full, lst)
        res = report_calibration(self.signin, body)
        if res == "ok":
            with self._lock:
                lst["sent"] = True
                self._save()
        return {"result": res, "words": SEND_WORDS[res], "sent": res == "ok"}
