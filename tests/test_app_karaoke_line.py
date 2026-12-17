"""Voice Match game (Game night, Beta, GAMES 12-15): a character clip, a player does the line into the phone, a score and replay of theirs vs the original,
the host's tone. What is proven here: the switches (Karaoke AND its own; off = no route and no Game night link), the clip never copied or changed,
the phone's recording kept ONLY in the app's work folder and deleted on Done / room close / app close, a stale score never shown for a new phone
recording, no path in any answer, the tone lines (about the impression only), the real phone room on 127.0.0.1 serving the game's own words with
the same microphone-only script, and the page (ASCII, media-src blob:, trusted clicks only, the tone chosen on the computer only). The scorer is a
stand-in (FACES' maker_voicematch.engine_score needs the voice model file); the plain words come from FACES' real plain_result. No dialog can open.
    py -I -B tests/test_app_karaoke_line.py"""
import http.client
import json
import os
import re
import ssl
import sys
import tempfile
import types
from pathlib import Path

os.environ["RYAGRAM_NO_DIALOGS"] = "1"
_tk = types.ModuleType("tkinter")
_tk.Tk = lambda *a, **k: (_ for _ in ()).throw(AssertionError("a real dialog"))
sys.modules["tkinter"] = _tk

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
for _k in ("RYAGRAM_MAKER_KARAOKE", "RYAGRAM_MAKER_KARAOKE_LINE"):
    os.environ.pop(_k, None)
import maker_karaoke as MK  # noqa: E402
import karaoke_phone as P  # noqa: E402
import karaoke_tone as TONE  # noqa: E402
import maker_voicematch as VM  # noqa: E402

ok = True
counts = {"ok": 0, "fail": 0}


def check(what, cond):
    global ok
    print(("  ok   " if cond else "  FAIL ") + what)
    ok = ok and bool(cond)
    counts["ok" if cond else "fail"] += 1


def refused(fn, words=None):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        return words is None or str(e) == words
    return False


tmp = tempfile.TemporaryDirectory(prefix="vmgame-")
T = Path(tmp.name)
HOST = T / "host-files"           # the host's own folder: the character clip lives here
WORK = T / "work"                 # the app's work folder
HOST.mkdir()
CLIP = HOST / "character-line.wav"
CLIP.write_bytes(b"RIFF\x24\x00\x00\x00WAVEfmt the host's clip stand-in")
CLIP_BYTES = CLIP.read_bytes()


def grab():
    out = {}

    def send(code, body, ctype, csp=None):
        out.update(code=code, body=body, ctype=ctype, csp=csp)

    def send_json(code, obj):
        out.update(code=code, json=obj)
    return out, send, send_json


AUTH = lambda **k: True     # noqa: E731
HOST_OK = lambda: True      # noqa: E731

# ================================================================================================== A the switches
print("A switches")
out, send, sj = grab()
MK.get("/karaoke/line", "", send, sj, AUTH, HOST_OK)
check("A1 Karaoke off: the game's page is 404", out.get("code") == 404 and "karaoke_line" not in sys.modules)
MK.enable()
out, send, sj = grab()
MK.get("/karaoke/line", "", send, sj, AUTH, HOST_OK)
check("A2 Karaoke on but the game's own switch off: still 404 and the module is not even imported", out.get("code") == 404 and "karaoke_line" not in sys.modules)
out, send, sj = grab()
MK.post("/api/karaoke/line/score", {}, sj)
check("A3 the game's API is 404 while its switch is off", out.get("code") == 404 and "karaoke_line" not in sys.modules)
os.environ["RYAGRAM_MAKER_KARAOKE_LINE"] = "1"
out, send, sj = grab()
MK.get("/karaoke/line", "", send, sj, AUTH, HOST_OK)
check("A4 both switches on: the page is served with media-src blob: (Play needs it) and no outside source",
      out.get("code") == 200 and b"line.js" in out.get("body", b"") and "media-src blob:" in (out.get("csp") or "") and "http" not in (out.get("csp") or ""))
import karaoke_line as L  # noqa: E402
out, send, sj = grab()
MK.get("/karaoke/line.js", "", send, sj, AUTH, lambda: False)
check("A5 the script needs this computer's own page (host check)", out.get("code") == 403)
out, send, sj = grab()
MK.get("/karaoke/linex", "", send, sj, AUTH, HOST_OK)
check("A6 a look-alike path is 404, not another page", out.get("code") == 404)
os.environ.pop("RYAGRAM_MAKER_KARAOKE_LINE")
check("A7 the switch can be turned off again (env gone, flag never set): no route", not L.on())
MK.enable_line()
check("A8 the maker flag turns it on", L.on())
dm = (ROOT / "tools" / "desktop_maker.py").read_text(encoding="utf-8")
check("A9 Game night shows the link only when BOTH switches are on, with the token on the link",
      '(LINE_LINK if (STATE.get("kar_on") and STATE.get("line_on")) else "")' in dm and "$('line-link').href = '/karaoke/line?t=' + encodeURIComponent(T)" in dm
      and 'ap.add_argument("--karaoke-line", action="store_true"' in dm and "off by default" in dm.split('"--karaoke-line"', 1)[1].split("\n", 1)[0])
check("A10 the line switch is turned on only inside the Karaoke switch's block",
      re.search(r'maker_karaoke\.enable\(\)\n\s+if a\.karaoke_line or os\.environ\.get\("RYAGRAM_MAKER_KARAOKE_LINE"\) == "1":', dm.replace("\r\n", "\n")) is not None)
mab = (ROOT / "tools" / "make_app_bundle.py").read_text(encoding="utf-8")
check("A11 a build cannot bake the game on: --karaoke-line is not an allowed start switch", "--karaoke-line" not in mab.split("MAKER_EXTRA_ALLOWED", 1)[1].split("\n", 1)[0])
sys.path.insert(0, str(ROOT / "tools"))
import make_app_bundle as MAB  # noqa: E402
tools_k, _ = MAB.runtime_for(("--karaoke",)) if hasattr(MAB, "runtime_for") else (None, None)


# ================================================================================================== B the game (stand-in room and scorer)
print("B the game")


class FakeRoom:
    def __init__(self, work):
        self.work = Path(work)
        self.state, self.take_path, self.discarded, self.closed = "waiting", None, 0, 0

    def put(self, name, data=b"RIFF....WAVE take"):
        self.work.mkdir(parents=True, exist_ok=True)
        old = self.take_path
        p = self.work / name
        p.write_bytes(data)
        self.take_path = p
        self.state = "received"
        if old is not None and old != p:
            Path(old).unlink(missing_ok=True)

    def view(self):
        return {"state": self.state, "address": "https://127.0.0.1:1/k", "code": "ABC234", "qr": None, "received_mb": 0.1 if self.take_path else None, "phone_live": None}

    def discard(self):
        self.discarded += 1
        if self.take_path:
            Path(self.take_path).unlink(missing_ok=True)
        self.take_path, self.state = None, "waiting"

    def close(self):
        self.closed += 1
        if self.take_path:
            Path(self.take_path).unlink(missing_ok=True)
        self.take_path, self.state = None, "closed"


rooms, calls, picks = [], [], {"v": None}
RAW = {"similarity": 0.55, "dur_mine": 5.0, "dur_ref": 6.0, "f0_mine": 220.0, "f0_ref": 196.0, "windows": [(0, 4, 0.6), (2, 6, 0.3), (4, 8, 0.58)]}
scorer_box = {"fn": lambda mine, ref: (calls.append((mine, ref)), dict(RAW))[1]}
svc = L.LineService(work_dir=WORK, picker=lambda: picks["v"], scorer=lambda m, r: scorer_box["fn"](m, r),
                    room_factory=lambda work: (rooms.append(FakeRoom(work)), rooms[-1])[1])
v = svc.view()
check("B1 the first view: title, intro, rights, nothing chosen, no phone, no result", v["title"] == L.W_TITLE and v["clip"] is None and v["phone"] is None and v["result"] is None and not v["has_take"])
check("B2 Score with nothing chosen says to choose the clip first", refused(lambda: svc.score(), L.W_NEED_CLIP))
picks["v"] = str(HOST / "notes.txt")
check("B3 a clip that is not sound or video is refused in words naming the character clip", refused(lambda: svc.choose_clip(), "The character clip is not a sound or video file that Voice Match can read. Choose a file such as wav, mp3, m4a or mp4."))
picks["v"] = None
check("B4 closing the dialog keeps nothing", svc.choose_clip()["clip"] is None)
picks["v"] = str(CLIP)
v = svc.choose_clip()
check("B5 the clip is shown by NAME only, never its folder", v["clip"] == "character-line.wav" and str(HOST) not in json.dumps(v))
check("B6 Score with a clip and no recording says to record the line on the phone", refused(lambda: svc.score(), L.W_NEED_TAKE))
v = svc.phone_open()
check("B7 Use my phone opens a room in the app's own work folder (karaoke-line)", len(rooms) == 1 and rooms[0].work == WORK and v["phone"]["state"] == "waiting")
svc.phone_open()
check("B8 a second press does not open a second room", len(rooms) == 1)
rooms[0].put("take-1.wav")
v = svc.score()
r = v["result"]
check("B9 the scorer gets the PLAYER's recording as 'mine' and the character clip as the reference", calls[-1] == (str(rooms[0].take_path), str(CLIP)))
check("B10 the score: 0.55 shows as 79 out of 100, FACES' band words (close), sure and pitch words", r["points"] == 79 and r["score_words"] == "Score: 79 out of 100."
      and r["band_words"] == VM.BAND_WORDS["close"] and r["sure_words"] == VM.SURE_WORDS["mid"] and r["pitch_words"] == "Your voice sits about 2 semitones higher than the reference.")
check("B11 the caveat and Beta words travel with the score", r["caveat"] == L.W_CAVEAT and r["beta"] == L.W_BETA)
check("B12 no path and nothing private in the answer (no work folder, no host folder, no take name)", all(s not in json.dumps(v) for s in (json.dumps(str(WORK))[1:-1], json.dumps(str(HOST))[1:-1], T.name, "take-1", '"_take"')))
check("B13 Kind (the default) adds no tone line", "tone_words" not in r)
check("B14 the clip file is untouched by a score", CLIP.read_bytes() == CLIP_BYTES and sorted(p.name for p in HOST.iterdir()) == ["character-line.wav"])
v = svc.score("roast")
check("B15 Roast and hype adds ONE line from the band's table beside the plain words (the facts unchanged)", v["result"]["tone_words"] in L.LINES["close"] and v["result"]["band_words"] == VM.BAND_WORDS["close"])
t1 = v["result"]["tone_words"]
t2 = svc.score("roast")["result"]["tone_words"]
check("B16 the next round gets the next line (a fixed rotation, no randomness)", t1 != t2 and t2 in L.LINES["close"])
check("B17 an unknown tone is Kind", "tone_words" not in svc.score("mean")["result"])
rooms[0].put("take-2.wav")
v = svc.view()
check("B18 a NEW phone recording hides the old score (never a score for someone else's line)", v["result"] is None and v["has_take"] and not (WORK / "take-1.wav").exists())
scorer_box["fn"] = lambda m, r: (_ for _ in ()).throw(VM.Refused(VM.w_short("ref", 0.9)))
check("B19 the scorer's words come through, naming the character clip", refused(lambda: svc.score(), "The character clip is only 0.9 seconds long, and Voice Match needs at least 1.5 seconds. Use a longer clip: 8 seconds or more gives a surer answer."))
scorer_box["fn"] = lambda m, r: (_ for _ in ()).throw(VM.Refused(VM.w_mixed("mine")))
check("B20 the player's recording is named as theirs", refused(lambda: svc.score(), "Your recording of the line seems to have more than one voice in it, because the voice changes partway through. Use a clip with only one person speaking, then press Compare again."))
scorer_box["fn"] = lambda m, r: (_ for _ in ()).throw(VM.Refused(VM.W_NO_MODEL))
check("B21 no voice model: FACES' plain sentence", refused(lambda: svc.score(), VM.W_NO_MODEL))
scorer_box["fn"] = lambda m, r: (_ for _ in ()).throw(RuntimeError("boom C:/secret/path"))
check("B22 anything else: one plain sentence, no exception text", refused(lambda: svc.score(), L.W_FAILED))
check("B23 a failure never leaves the game busy", svc.view()["busy"] is False)
scorer_box["fn"] = lambda m, r: (calls.append((m, r)), dict(RAW, similarity=0.1))[1]
r = svc.score("roast")["result"]
check("B24 a far-off line: low score, FACES' 'not much alike', a roast line about the impression", r["points"] == 14 and r["band"] == "not" and r["tone_words"] in L.LINES["not"])
gate = {"go": None}


def slow(m, r):
    check("B25 a second Score while one is running is refused, not queued", refused(lambda: svc.score(), L.W_BUSY))
    return dict(RAW)


scorer_box["fn"] = slow
svc.score()
# ---- replay
data, ctype = svc.audio("mine")
check("B26 Play mine plays the phone's recording (bytes and type)", data == (WORK / "take-2.wav").read_bytes() and ctype == "audio/wav")
data, ctype = svc.audio("clip")
check("B27 Play the original plays the host's clip as it is", data == CLIP_BYTES and ctype == "audio/wav")
check("B28 a third kind of audio is refused", refused(lambda: svc.audio("../x"), L.W_BAD))
big = L.LineService(work_dir=WORK, picker=lambda: str(CLIP), size=lambda p: L.MAX_PLAY_BYTES + 1)
big.choose_clip()
check("B29 a clip too big to play says so (it can still be scored)", refused(lambda: big.audio("clip"), L.W_CLIP_TOO_BIG))
# ---- Done and close
v = svc.done()
check("B30 Done deletes the phone's recording, hides the score and says so", rooms[0].discarded == 1 and not (WORK / "take-2.wav").exists() and v["result"] is None and v["msg"] == L.W_DONE)
check("B31 the character clip stays chosen for the next player, and untouched", v["clip"] == "character-line.wav" and CLIP.read_bytes() == CLIP_BYTES)
check("B32 Play mine after Done says there is nothing to play", refused(lambda: svc.audio("mine"), L.W_NO_TAKE_TO_PLAY))
rooms[0].put("take-3.wav")
svc.score()
L._SERVICE["s"] = svc
L.close_all()
check("B33 the app closing closes the room and deletes the recording", rooms[0].closed == 1 and not (WORK / "take-3.wav").exists() and svc.view()["phone"] is None and svc.view()["result"] is None)
check("B34 nothing of the game is left in the work folder", [p for p in WORK.rglob("*") if p.is_file()] == [])
check("B35 points: 0 and below are 0, SCORE_FULL and above are 100, bad numbers are 0",
      [L.points(x) for x in (-0.3, 0.0, 0.35, 0.7, 0.95, float("nan"), None, "x")] == [0, 0, 50, 100, 100, 0, 0, 0])

# ================================================================================================== C the tone lines
print("C tone")
lines = [s for tb in L.LINES.values() for s in tb]
bad = [s for s in lines for w in TONE.BANNED if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", s.lower())]
check("C1 every roast line is about the impression, never the person (karaoke_tone.BANNED)", not bad)
check("C2 every band has lines, all ASCII and short", set(L.LINES) == {"close", "some", "not"} and all(s.isascii() and len(s) <= 90 for s in lines))
check("C3 MUST-FAIL: the banned check catches a line about the person", any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", "your voice is awful".lower()) for w in TONE.BANNED))

# ================================================================================================== D the API doors
print("D doors")
L._SERVICE["s"] = svc
out, send, sj = grab()
MK.post("/api/karaoke/line/score", {"tone": "roast", "x": 1}, sj)
check("D1 an unknown key is refused", out.get("code") == 400 and out["json"]["error"] == L.W_BAD)
out, send, sj = grab()
MK.post("/api/karaoke/line/clip", {"path": "C:/x.wav"}, sj)
check("D2 MUST-FAIL: the page cannot name a file (only the dialog can choose one)", out.get("code") == 400)
out, send, sj = grab()
MK.post("/api/karaoke/line/phone", {"open": "yes"}, sj)
check("D3 the phone switch must be true or false", out.get("code") == 400)
out, send, sj = grab()
MK.get("/api/karaoke/line/audio-mine", "", send, sj, AUTH, HOST_OK)
check("D4 no recording: Play mine is a 404 with words", out.get("code") == 404 and out["json"]["error"] == L.W_NO_TAKE_TO_PLAY)
out, send, sj = grab()
MK.get("/api/karaoke/line/audio-clip", "", send, sj, AUTH, HOST_OK)
check("D5 the clip is served for this page only, with a no-script policy", out.get("code") == 200 and out["body"] == CLIP_BYTES and out["csp"] == "default-src 'none'")
out, send, sj = grab()
MK.get("/api/karaoke/line/audio-clip", "", send, sj, lambda **k: False, HOST_OK)
check("D6 MUST-FAIL: without the token nothing is served", "body" not in out)
out, send, sj = grab()
MK.get("/api/karaoke/line", "", send, sj, AUTH, HOST_OK)
check("D7 the view is served", out.get("code") == 200 and out["json"]["title"] == L.W_TITLE)

# ================================================================================================== E the real phone room on 127.0.0.1
print("E phone room")
check("E1 an unknown phone page is refused", refused(lambda: P.Room(T / "w-bad", page="../x.html")))
room = P.Room(T / "w-room", ip="127.0.0.1", allow_loopback=True, page=L.PHONE_PAGE).start()


def req(m, path, body=None, h=None, rm=None):
    rm = rm or room
    try:
        c = http.client.HTTPSConnection("127.0.0.1", rm.port, timeout=5, context=ssl.create_default_context(cafile=str(rm.cert_path)))
        hh = {"Host": rm.host}
        hh.update(h or {})
        c.request(m, path, body=body, headers=hh)
        x = c.getresponse()
        b = x.read()
        c.close()
        return x.status, b
    except (OSError, http.client.HTTPException) as e:
        return None, repr(e).encode()


st, body = req("GET", "/k")
check("E2 the game's room serves the game's own phone words", st == 200 and b"Do the line" in body and b"count-in" not in body and b"Voice Match game microphone" in body)
check("E3 the same microphone-only script and style as Sing", b'src="phone.js"' in body and req("GET", "/phone.js")[0] == 200 and b"never the camera" in body)
sing_room = P.Room(T / "w-sing", ip="127.0.0.1", allow_loopback=True).start()
st2, body2 = req("GET", "/k", rm=sing_room)
check("E4 the Sing room still serves the Sing words (default page unchanged)", st2 == 200 and b"count-in" in body2 and b"Do the line" not in body2)
sing_room.close()
WAVB = b"RIFF\x24\x00\x00\x00WAVEfmt stand-in"
st, _ = req("POST", "/k/take", WAVB, {"X-Ryagram-Code": room.code, "Content-Type": "audio/wav"})
check("E5 a recording sent from the phone lands in the room's work folder", st == 200 and room.take_path is not None and Path(room.take_path).parent == T / "w-room")
real = L.LineService(work_dir=T / "w-room", picker=lambda: str(CLIP), scorer=lambda m, r: dict(RAW), room_factory=lambda w: room)
real.choose_clip()
real.phone_open()
v = real.score("roast")
check("E6 scored from the phone's real recording", v["result"]["points"] == 79 and v["has_take"])
took = Path(room.take_path)
real.done()
check("E7 Done deletes the phone's real recording", not took.exists())
real.phone_close()
check("E8 closing the room shuts it", room.state == "closed")

# ================================================================================================== F the page
print("F page")
PG = ROOT / "tools" / "maker-karaoke"
html, js, css, ph = ((PG / n).read_text(encoding="utf-8") for n in ("line.html", "line.js", "line.css", "line-phone.html"))
check("F1 the page's own policy allows blob: media (Play) and nothing from outside", "media-src blob:" in html and "http:" not in html and "https:" not in html)
check("F2 every page file is ASCII with no control characters", all(all(31 < ord(c) < 127 or c in "\r\n" for c in s) for s in (html, js, css, ph)))
check("F3 the script builds no HTML from strings", "innerHTML" not in js and "insertAdjacentHTML" not in js and "outerHTML" not in js)
check("F4 every button acts only on a trusted click", "if (!ev.isTrusted) return;" in js and js.count("addEventListener('click'") == 1)
check("F5 the tone is chosen on the computer's page only (the phone page has no tone)", "tone-roast" in html and "tone" not in ph.lower().replace("stone", ""))
check("F6 the replay plays the original, mine, and both one after the other", "play(['clip', 'mine'])" in js and "play(['mine'])" in js and "play(['clip'])" in js)
check("F7 the page fetches only its own API (no outside address)", not re.search(r"https?://", js) and set(re.findall(r"'(/api/[a-z/\-]+)", js)) <= {"/api/karaoke/line", "/api/karaoke/line/audio-", "/api/karaoke/line/clip", "/api/karaoke/line/phone", "/api/karaoke/line/score", "/api/karaoke/line/done"})
check("F8 the phone page never asks for the camera", "video" not in ph.lower() or "never the camera" in ph)
check("F9 every id the script uses exists on the page", all(("id=\"%s\"" % i) in html for i in set(re.findall(r"\$\('([a-z0-9\-]+)'\)", js))))
src = (ROOT / "tools" / "karaoke_line.py").read_text(encoding="utf-8")
check("F10 the module imports no network library and starts no process", not re.search(r"^\s*(import|from)\s+(urllib|http|socket|requests|ssl|subprocess)", src, re.M))
check("F12 a hidden button stays hidden (the button style cannot show Use my phone while the room is open)", "[hidden] { display: none !important; }" in css)
check("F11 the bundle carries the game with Karaoke, and the scorer with it", "\"karaoke_line.py\", \"karaoke_sing.py\", \"karaoke_tone.py\")" in mab and "if not (vm or kar):" in mab)

print("%d ok, %d FAIL" % (counts["ok"], counts["fail"]))
print("ALL OK" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
