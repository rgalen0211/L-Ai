"""Karaoke SING (Beta, Ryan-only first), WORKER 12-04: solo play, the phone as the microphone, the count-in, timing with or without a tune, and coaching. Plain Python,
numpy and SYNTHETIC audio only (generated tones with known pitches, onsets, wobbles and fades). NOTHING here is real singing: the thresholds are NOT proven on a voice.
Every line of words, note and file name is invented. The phone room runs for real on 127.0.0.1 only.

    py -I -B tests/test_app_karaoke_sing.py          (exit 0 = every check passed)
"""
from __future__ import annotations

import http.client
import ssl
import json
import os
import re
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
tools = ROOT / "tools"
sys.path.insert(0, str(tools))
import karaoke_coach as C  # noqa: E402
import karaoke_core as K  # noqa: E402
import karaoke_phone as P  # noqa: E402
import karaoke_sing as S  # noqa: E402
import maker_karaoke as KM  # noqa: E402

FAILS = []
SR = 16000


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


def tone(hz, dur, amp=0.3, vib=0.0, rate=5.5, fade=False, slide=0.0, shake=0.0, seed=1):
    t = np.arange(int(dur * SR)) / SR
    cents = vib * np.sin(2 * np.pi * rate * t) + slide * t / dur
    if shake:
        rng = np.random.default_rng(seed)
        w = np.convolve(rng.normal(0, 1, len(t)), np.ones(800) / 800, "same")
        cents = cents + w / max(1e-9, np.abs(w).max()) * shake
    f = hz * 2 ** (cents / 1200)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = sum(a * np.sin(k * ph) for k, a in ((1, 1.0), (2, 0.5), (3, 0.25))) * amp / 1.75
    env = np.minimum(1.0, np.minimum(t, dur - t) / 0.01)
    y = y * env
    if fade:
        y = y * np.linspace(1.0, 0.12, len(y))
    return y


def beep(hz):
    t = np.arange(int(C.BEEP_S * SR)) / SR
    return 0.3 * np.sin(2 * np.pi * hz * t)


def take(parts, pre=1.3, total=24.0, count=3, go=True):
    """A recording: `pre` seconds, then the count-in beeps one a second, then Go; `parts` = [(song time, samples)]."""
    x = np.zeros(int(total * SR))
    first = pre + (C.COUNT_BEEPS - count)
    for b in range(count):
        i = int((first + b) * SR)
        x[i:i + int(C.BEEP_S * SR)] += beep(C.COUNT_HZ)
    g = pre + C.COUNT_BEEPS
    if go:
        i = int(g * SR)
        x[i:i + int(C.BEEP_S * SR)] += beep(C.GO_HZ)
    for t, y in parts:
        i = int((g + t) * SR)
        x[i:i + len(y)] += y
    return x, g


LRC = ("[00:02.00] paper lantern morning\n[00:04.00] copper kettle humming\n[00:06.00] seven sleepy pigeons\n"
       "[00:08.00] marble staircase evening\n[00:10.00] velvet ribbon river\n[00:12.00] tin roof thunder whistle\n")
LINES = K.parse_lrc(LRC)


def coach_of(x):
    g = C.find_go(x, SR)
    y = C.from_go(x, SR, g)
    c = K.pitch_contour(y, SR)
    on = C.line_onsets(c, LINES)
    lags = [o.get("lag_s") for o in on]
    return C.coach(c, C.frame_rms(y, SR, len(c)), LINES, lags), on, g


# ================================================================================================== the count-in
x, g = take([(2.0, tone(220, 1.0))])
check("S01 the Go beep is found where it was played (recording started 1.3 s before the count)", C.find_go(x, SR) is not None and abs(C.find_go(x, SR) - g) <= 0.03, (C.find_go(x, SR), g))
x2, g2 = take([(2.0, tone(220, 1.0))], pre=7.9)
check("S02 ... and when the recording started much earlier", C.find_go(x2, SR) is not None and abs(C.find_go(x2, SR) - g2) <= 0.03)
lone = np.zeros(6 * SR)
lone[SR:2 * SR] = tone(1320, 1.0)
check("S03 MUST-FAIL: a high note sung alone is not taken as Go", C.find_go(lone, SR) is None)
x3, _ = take([(2.0, tone(220, 1.0))], count=1)
check("S04 MUST-FAIL: Go after only one count beep is not trusted (two are needed)", C.find_go(x3, SR) is None)
x4, _ = take([(2.0, tone(220, 1.0))], go=False)
check("S05 MUST-FAIL: count beeps with no Go: nothing is found", C.find_go(x4, SR) is None)
y = C.from_go(x, SR, C.find_go(x, SR))
check("S06 from Go on, the Go beep itself is silenced (it is not singing)", float(np.max(np.abs(y[: int(C.AFTER_GO_SKIP_S * SR)]))) == 0.0 and len(y) < len(x))

# ================================================================================================== timing with no tune
x, _ = take([(2.0, tone(220, 1.0)), (4.6, tone(247, 0.7)), (5.6, tone(262, 1.0))])
co, on, _ = coach_of(x)
check("S07 a line sung on time has a lag near 0", on[0]["heard"] and abs(on[0].get("lag_s", 9)) <= 0.06, on[0])
check("S08 a line sung 0.6 s late is measured as late", on[1]["heard"] and abs(on[1].get("lag_s", 9) - 0.6) <= 0.06, on[1])
check("S09 a line sung 0.4 s early is measured as early", on[2]["heard"] and abs(on[2].get("lag_s", 9) + 0.4) <= 0.06, on[2])
check("S10 a line nobody sang is not heard", on[4]["heard"] is False, on[4])
xj, _ = take([(2.0, tone(220, 2.6))])
_, onj, _ = coach_of(xj)
check("S11 singing straight through a line's time is 'joined' (no made-up start)", onj[1].get("joined") is True and "lag_s" not in onj[1], onj[1])

# ================================================================================================== coaching
steady = [(2.0, tone(220, 1.2)), (4.0, tone(247, 1.2)), (6.0, tone(262, 1.2)), (8.0, tone(294, 1.2)), (10.0, tone(330, 1.2)), (12.0, tone(349, 1.2))]
co, _, _ = coach_of(take(steady)[0])
check("S12 six steady, on-time, held notes: no tip about the singing, and the steady words", all(t["words"].startswith("No clear") for t in []) and not co["tips"] and co["steady_words"] == "Your long notes were steady.", co["tips"])
check("S13 ... and a best line is named", co["best"] in range(1, 7))
var = list(steady)
var[1] = (4.0, tone(247, 1.2, shake=160, seed=3))
co, _, _ = coach_of(take(var)[0])
check("S14 an IRREGULAR shake on a long note gives the wobble tip for that line", any(t["kind"] == "wobble" and t["n"] == 2 for t in co["tips"]), co["tips"])
var = list(steady)
var[2] = (6.0, tone(262, 1.2, vib=70, rate=5.5))
co, _, _ = coach_of(take(var)[0])
def music(x, amp, seed=4):
    """A stand-in song under the singing: a made-up three-note chord the whole way through (no real music)."""
    t = np.arange(len(x)) / SR
    return x + sum(amp * np.sin(2 * np.pi * hz * t) for hz in (130.8, 164.8, 196.0))


co_clean, _, _ = coach_of(take(steady)[0])
co_loud, _, _ = coach_of(music(take(steady)[0], 0.12))
co_soft, _, _ = coach_of(music(take(steady)[0], 0.006))
check("S62 MUST-FAIL: a song loud in the recording is said (bleed words), with what to do", co_loud["bleed_words"] == C.W_BLEED and co_loud["bleed"] >= C.BLEED_SHARE, co_loud.get("bleed"))
check("S63 a clean take and a take with the song far in the background get NO bleed words", co_clean["bleed_words"] is None and co_soft["bleed_words"] is None, (co_clean.get("bleed"), co_soft.get("bleed")))
check("S64 a take too short to judge says nothing about bleed (None, not a guess)", C.bleed_share(np.full(5, np.nan), np.zeros(5), LINES) is None)
check("S15 a REGULAR vibrato is praised, never a wobble tip", not any(t["kind"] == "wobble" for t in co["tips"]) and co["vibrato_words"] == "Nice vibrato on line 3.", (co["tips"], co["vibrato_words"]))
var = list(steady)
var[3] = (8.0, tone(294, 1.2, slide=-140))
co, _, _ = coach_of(take(var)[0])
check("S16 a note that slides down while held gives the slide tip, saying down", any(t["kind"] == "drift" and t["n"] == 4 and "down" in t["words"] for t in co["tips"]), co["tips"])
var = list(steady)
var[4] = (10.0, tone(330, 1.4, fade=True))
co, _, _ = coach_of(take(var)[0])
check("S17 a line that fades gives the fade tip", any(t["kind"] == "fade" and t["n"] == 5 for t in co["tips"]), co["tips"])
var = list(steady)
var[5] = (12.0, np.concatenate([tone(349, 0.6), np.zeros(int(0.55 * SR)), tone(349, 0.6)]))
co, _, _ = coach_of(take(var)[0])
check("S18 a break inside a line gives the break tip", any(t["kind"] == "break" and t["n"] == 6 for t in co["tips"]), co["tips"])
var = list(steady)
var[1] = (4.0, tone(247 * 2 ** (50 / 1200), 1.2))
co, _, _ = coach_of(take(var)[0])
check("S19 one line held half way between two notes of the singer's own scale gives the between-notes tip", any(t["kind"] == "between" and t["n"] == 2 for t in co["tips"]), co["tips"])
sharp = [(t, tone(hz * 2 ** (30 / 1200), 1.2)) for (t, _), hz in zip(steady, (220, 247, 262, 294, 330, 349))]
co, _, _ = coach_of(take(sharp)[0])
check("S20 the whole song a little sharp is NOT punished (the scale is the singer's own)", not any(t["kind"] == "between" for t in co["tips"]), co["tips"])
bad = [(2.0, tone(220, 1.2, shake=160, seed=5)), (4.6, tone(247, 1.2)), (6.0, tone(262, 1.4, fade=True)), (8.0, tone(294, 1.2, slide=-150)), (10.7, tone(330, 1.2)), (12.0, tone(349, 1.2, shake=160, seed=9))]
co, _, _ = coach_of(take(bad)[0])
check("S21 many faults: at most three tips, the strongest first", 1 <= len(co["tips"]) <= C.MAX_TIPS and co["tips"] == sorted(co["tips"], key=lambda t: -t["weight"]), co["tips"])
allw = [t["words"] for t in co["tips"]] + [C.W_GO_MISSING, C.W_BLEED, C.W_NO_VOICE_LOUD]
check("S22 every tip names its line, says what to do, is plain ASCII and has no grade word", all(re.match(r"^Line \d+", t["words"]) for t in co["tips"]) and all(w.isascii() and not re.search(r"grade|talent|rank|bad singer|terrible|score of", w, re.I) for w in allw))

# ================================================================================================== the whole answer (wav files, no ffmpeg)
tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TEMP") or None)
tdir = Path(tmp.name)


def wav(path, x):
    a = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(a.tobytes())
    return str(path)


lrcf = tdir / "invented.lrc"
lrcf.write_text(LRC, encoding="utf-8")
tk = wav(tdir / "take.wav", take([(2.0, tone(220, 1.0)), (4.6, tone(247, 1.0)), (6.0, tone(262, 1.0)), (8.0, tone(294, 1.0))])[0])
r = S.score_take(tk, LRC, None)
check("S23 no tune: timing and tips, and it says pitch was not compared", r["pitch_words"] == S.W_TIMING_ONLY and r["go_words"] == S.W_GO_FOUND and r["tips"], r)
check("S24 the late line is named in the line-by-line words", any("copper kettle humming: 0.6 seconds late" in ln["words"] for ln in r["lines"]), r["lines"])
r2 = S.score_take(tk, LRC, None, nudge_s=0.6)
check("S25 the nudge (my song started 0.6 s late) moves every line 0.6 s earlier", any("copper kettle humming: on time" in ln["words"] for ln in r2["lines"]) and any("paper lantern morning: 0.6 seconds early" in ln["words"] for ln in r2["lines"]), r2["lines"])
mel = tdir / "tune.txt"
mel.write_text("2.0 3.0 57\n4.0 5.0 59\n6.0 7.0 60\n8.0 9.0 62\n", encoding="utf-8")
try:
    rt = S.score_take(wav(tdir / "take2.wav", take([(2.0, tone(220, 1.0)), (4.0, tone(247, 1.0)), (6.0, tone(262, 1.0)), (8.0, tone(294, 1.0))])[0]), LRC, str(mel))
    check("S26 with a tune: FACES' pitch words come back, with timing and tips", rt["pitch_words"] == "Pitch: mostly on the tune." and rt["timing_words"] == "Timing: mostly on time.", (rt["pitch_words"], rt["timing_words"]))
except KM.Refused as e:
    check("S26 with a tune: FACES' pitch words come back, with timing and tips", False, str(e))
ng = wav(tdir / "nogo.wav", take([(2.0, tone(220, 1.0)), (4.0, tone(247, 1.0))], go=False)[0])
check("S27 no count-in heard: it still scores and says the timing is rough, with what to do", S.score_take(ng, LRC, None)["go_words"] == C.W_GO_MISSING)
sil = wav(tdir / "silent.wav", np.zeros(5 * SR))


def refused(fn, words=None):
    try:
        fn()
        return False
    except KM.Refused as e:
        return words is None or str(e) == words


check("S28 MUST-FAIL: a silent recording is refused in words", refused(lambda: S.score_take(sil, LRC, None), KM.W_TAKE_SILENT))
drowned = take([(2.0, tone(220, 1.0)), (4.0, tone(247, 1.0)), (6.0, tone(262, 1.0)), (8.0, tone(294, 1.0))], total=14.0)[0]
drowned = wav(tdir / "drowned.wav", music(drowned, 0.12))
check("S65 MUST-FAIL: a take where the song drowns the voice is refused with the LOUD SONG words, not 'speech or noise'",
      refused(lambda: S.score_take(drowned, LRC, None), C.W_NO_VOICE_LOUD))
hiss = wav(tdir / "hiss.wav", np.random.default_rng(3).normal(0.0, 0.05, 14 * SR))
check("S66 a take that is only noise (no song, no count-in) still gets the plain no-singing words", refused(lambda: S.score_take(hiss, LRC, None), KM.W_NO_VOICE))
check("S29 MUST-FAIL: a timing file with no timed lines is refused in words", refused(lambda: S.score_take(tk, "just words, no times\n", None)))
m4a = tdir / "take.m4a"
m4a.write_bytes(b"not really audio")
old_ff = os.environ.pop("FFMPEG_PATH", None)
S_ff = S.ffmpeg_path
S.ffmpeg_path = lambda: None
check("S30 a phone file with no ffmpeg and no engine reader is refused with what to do", refused(lambda: S.read_sound_any(str(m4a)), S.W_NEED_FFMPEG) or refused(lambda: S.read_sound_any(str(m4a))))
S.ffmpeg_path = S_ff
if old_ff is not None:
    os.environ["FFMPEG_PATH"] = old_ff

# ================================================================================================== the phone room (127.0.0.1 only)
room = P.Room(tdir / "work", ip="127.0.0.1", allow_loopback=True).start()
TRUST = ssl.create_default_context(cafile=str(room.cert_path))            # hostname check ON: the certificate must name 127.0.0.1


def req(m, path, body=None, h=None, host=None):
    try:
        return _req(m, path, body, h, host)
    except (OSError, http.client.HTTPException) as e:           # a dropped or stalled answer is a FAIL of that check, never a crash of the file
        return None, repr(e).encode(), {}


def _req(m, path, body=None, h=None, host=None):
    c = http.client.HTTPSConnection("127.0.0.1", room.port, timeout=5, context=ssl.create_default_context(cafile=str(room.cert_path)))      # HTTPS; trusts ONLY the current room's own certificate
    hh = {"Host": host or room.host}
    hh.update(h or {})
    c.request(m, path, body=body, headers=hh)
    x = c.getresponse()
    b = x.read()
    hd = dict(x.getheaders())
    c.close()
    return x.status, b, hd


st, body, hd = req("GET", "/k")
check("S31 the phone page is served with a strict policy and no caching", st == 200 and "script-src 'self'" in hd.get("Content-Security-Policy", "") and hd.get("Cache-Control") == "no-store")
served = b"".join(req("GET", a)[1] for a in ("/k", "/phone.js", "/phone.css"))
check("S32 LYRICS RULE: nothing the phone can fetch holds any line of the timing file", not any(ln["text"].encode() in served for ln in LINES) and b"[00:" not in served)
check("S33 every other path is 404 (no words, no result, no file names for the phone)", all(req("GET", pth)[0] == 404 for pth in ("/api/karaoke/sing", "/lines", "/karaoke/sing", "/k/take", "/../tools/karaoke_sing.py", "/sing.js", "/karaoke.js", "/k.js")))
check("S33b the phone page loads only its own two files, and both are served", all(req("GET", a)[0] == 200 for a in ("/phone.js", "/phone.css")) and b'src="phone.js"' in req("GET", "/k")[1])
check("S34 MUST-FAIL: another Host name is refused", req("GET", "/k", host="evil.example:80")[0] == 403)
WAVB, M4AB = b"RIFF\x24\x00\x00\x00WAVEfmt stand-in", b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00stand-in"
st, _, _ = req("POST", "/k/take", WAVB, {"X-Ryagram-Code": room.code, "Content-Type": "audio/wav"})
first = room.take_path
check("S35 the right code and a sound type: the recording arrives in the work folder", st == 200 and room.state == "received" and first is not None and first.is_file() and first.parent == tdir / "work")
check("S36 MUST-FAIL: a type that is not sound is refused", req("POST", "/k/take", b"<html>", {"X-Ryagram-Code": room.code, "Content-Type": "text/html"})[0] == 415)
check("S36d MUST-FAIL: a real sound body sent as a type that is not sound (text/html) is still refused: the type and the content must BOTH pass", req("POST", "/k/take", WAVB, {"X-Ryagram-Code": room.code, "Content-Type": "text/html"})[0] == 415 and room.take_path == first)
st, body, _ = req("POST", "/k/take", b"<html><script>x</script></html>", {"X-Ryagram-Code": room.code, "Content-Type": "audio/wav"})
check("S36b MUST-FAIL (GAMES 15:36): a body that is not sound is refused by its CONTENT even when it claims audio/wav, and nothing is kept", st == 415 and room.take_path == first and not any((tdir / "work").glob("*.part")), (st, body))
st, body, _ = req("POST", "/k/take", b"x" * (8 << 20), {"X-Ryagram-Code": "AAAAAA", "Content-Type": "audio/wav"})      # 8 MB: far more than a socket buffer, so an unread body breaks the send
check("S36c a refused body is read to the end, so the phone gets the words (not a broken connection)", st == 403 and b"code is not right" in body, (st, body))
room.tries = 0
try:
    c = http.client.HTTPSConnection("127.0.0.1", room.port, timeout=5, context=ssl.create_default_context(cafile=str(room.cert_path)))      # HTTPS; trusts ONLY the current room's own certificate
    c.putrequest("POST", "/k/take", skip_host=True)
    c.putheader("Host", room.host)
    c.putheader("X-Ryagram-Code", room.code)
    c.putheader("Content-Type", "audio/wav")
    c.putheader("Content-Length", str(P.MAX_TAKE_BYTES + 1))
    c.endheaders()
    big = c.getresponse().status
    c.close()
except (OSError, http.client.HTTPException):
    big = None
check("S37 MUST-FAIL: a recording over the size limit is refused before it is read", big == 413)
st, _, _ = req("POST", "/k/take", M4AB, {"X-Ryagram-Code": room.code.lower(), "Content-Type": ""})
check("S38 a second recording (an m4a sent with NO type, as iOS can) replaces the first, is named by its content, and the first is deleted (the code is not case-sensitive)", st == 200 and not first.exists() and room.take_path.suffix == ".m4a")
check("S38b the content check knows the phone formats (wav, m4a, mov, 3gp, ogg, webm, flac, amr, caf, mp3, aac) and refuses text", [P.sniff(h) for h in (WAVB, M4AB, b"\x00\x00\x00\x14ftypqt  ", b"\x00\x00\x00\x14ftyp3gp4", b"OggS\x00", b"\x1aE\xdf\xa3", b"fLaC", b"#!AMR\n", b"caff\x00", b"ID3\x04", b"\xff\xf1\x50", b"\xff\xfb\x90")] == [".wav", ".m4a", ".mov", ".3gp", ".ogg", ".webm", ".flac", ".amr", ".caf", ".mp3", ".aac", ".mp3"] and P.sniff(b"<!doctype html>") is None)
room.discard()
check("S39 Done: the recording is deleted and the room waits for the next one", room.take_path is None and room.state == "waiting" and not any((tdir / "work").glob("karaoke-take-*")))
# ---- POST /k/status (FACES 12-06 11:15): the phone says what it is doing; the room keeps the latest in memory only
def sreq(body, code=None):
    return req("POST", "/k/status", body, {"X-Ryagram-Code": room.code if code is None else code, "Content-Type": "application/json"})


def live_now():
    v = room.view()["phone_live"]
    return None if v is None else {k: v[k] for k in ("s", "lvl", "why")}


on_disk = sorted(str(f) for f in (tdir / "work").rglob("*"))
check("S126 before the phone has ever reported, the computer's view has phone_live None", "phone_live" in room.view() and room.view()["phone_live"] is None)
st, body, _ = sreq(b'{"s":"joined"}')
v = room.view()["phone_live"]
check("S127 a known state is kept with no level and no reason, and age_s is fresh; the answer carries nothing but ok", st == 200 and body == b'{"ok": true}' and v is not None
      and (v["s"], v["lvl"], v["why"]) == ("joined", None, None) and 0 <= v["age_s"] < 2, (st, body, v))
check("S128 every state the phone page sends is accepted", all(sreq(('{"s":"%s"}' % x).encode())[0] == 200 and (live_now() or {}).get("s") == x for x in P.STATUS_STATES))
st, _, _ = sreq(b'{"s":"recording","lvl":0.42}')
check("S129 the voice level is kept as a number 0..1", st == 200 and live_now() == {"s": "recording", "lvl": 0.42, "why": None})
st, _, _ = sreq(b'{"s":"blocked","why":"denied"}')
check("S130 the reason is kept, and the level from an earlier report is not carried over", st == 200 and live_now() == {"s": "blocked", "lvl": None, "why": "denied"})
time.sleep(0.6)
check("S130b age_s counts the seconds since the last report", (room.view()["phone_live"] or {}).get("age_s", 0) >= 0.5)
kept = live_now()
bads = [b'{"s":"dancing"}', b'{"s":"recording","lvl":1.5}', b'{"s":"recording","lvl":-0.1}', b'{"s":"recording","lvl":true}', b'{"s":"recording","lvl":NaN}',
        b'{"s":"recording","lvl":"0.5"}', b'{"s":"blocked","why":"other"}', b'{"s":"joined","extra":1}', b'{"lvl":0.5}', b'["joined"]', b'not json', b'{"s":["joined"]}',
        b'{"s":"joined","why":null,"lvl":null,"x":0}', b'\xff\xfe{"s":"joined"}']
got = [sreq(b)[0] for b in bads]
check("S131 MUST-FAIL: an unknown state, a level outside 0..1 (or not a number), an unknown reason, an extra field or a body that is not JSON is a 400, and nothing is kept", got == [400] * len(bads) and live_now() == kept, got)
st, _, _ = sreq(b'{"s":"joined","why":"denied"' + b" " * 200 + b"}")
check("S132 MUST-FAIL: a body over 200 bytes is refused (even if it is good JSON), and nothing is kept", st == 400 and live_now() == kept, st)
st, body, _ = sreq(b'{"s":"joined"}', code="AAAAAA")
check("S133 MUST-FAIL: a wrong code is a 403 with the usual words, and nothing is kept", st == 403 and b"code is not right" in body and live_now() == kept, (st, body))
room.tries = 0
check("S133b GET /k/status is not a page (404)", req("GET", "/k/status")[0] == 404)
st, _, _ = sreq(b'{"s":"blocked","why":"denied","br":"chrome-ios"}')
b1 = (room.view()["phone_live"] or {}).get("br")
sreq(b'{"s":"joined"}')
b2 = (room.view()["phone_live"] or {}).get("br")
check("S138 the phone may say its browser (one fixed word), so the computer can name it in the blocked words; a later report keeps it", st == 200 and b1 == "chrome-ios" and b2 == "chrome-ios", (st, b1, b2))
got_br = [sreq(x)[0] for x in (b'{"s":"joined","br":"Mozilla/5.0 (iPhone)"}', b'{"s":"joined","br":5}', b'{"s":"joined","br":"CHROME-IOS"}')]
check("S139 MUST-FAIL: a browser that is not one of the fixed words (a user-agent text, a number, other spelling) is a 400 and nothing is kept", got_br == [400, 400, 400]
      and (room.view()["phone_live"] or {}).get("br") == "chrome-ios", got_br)
st, _, _ = req("POST", "/k/take", WAVB, {"X-Ryagram-Code": room.code, "Content-Type": "audio/wav"})
check("S134 a good recording (/k/take) sets the phone's state to sent", st == 200 and live_now() == {"s": "sent", "lvl": None, "why": None})
room.discard()
check("S135 Done (the take is discarded) clears the phone's state: the next take starts from nothing heard", room.view()["phone_live"] is None)
check("S136 nothing about the phone's state is written to disk (the work folder is as it was)", sorted(str(f) for f in (tdir / "work").rglob("*")) == on_disk)
req("POST", "/k/take", WAVB, {"X-Ryagram-Code": room.code, "Content-Type": "audio/wav"})
for _ in range(P.MAX_TRIES):
    req("POST", "/k/take", b"x", {"X-Ryagram-Code": "AAAAAA", "Content-Type": "audio/wav"})
time.sleep(0.5)
check("S40 MUST-FAIL: five wrong codes close the room and delete the recording", room.state == "closed" and room.take_path is None and not any((tdir / "work").glob("karaoke-take-*")))
check("S137 a closed room forgets the phone's state (the take above had set it to sent) and refuses a new one", room.view()["phone_live"] is None and room.set_status(b'{"s":"joined"}') is False and room._live is None)
check("S41 the code alphabet has no look-alike characters, and codes differ", not set("0O1IL") & set(P.CODE_ALPHABET) and len({P.new_code() for _ in range(50)}) == 50)
check("S42 only home-network addresses are used (never a public or loopback one)", P.is_home_address("192.168.1.20") and P.is_home_address("10.0.0.5") and not P.is_home_address("8.8.8.8")
      and not P.is_home_address("127.0.0.1") and not P.is_home_address("169.254.1.1"))
clock = [0.0]
r_old = P.Room(tdir / "work2", ip="127.0.0.1", allow_loopback=True, ttl_s=10, clock=lambda: clock[0]).start()
clock[0] = 11.0
check("S43 the room closes itself after its time", r_old.view()["state"] == "closed")

# ================================================================================================== the service and its doors
picks = {"lrc": str(lrcf), "target": None, "take": tk}
svc = S.SingService(work_dir=tdir / "w3", picker=lambda w: picks[w], room_factory=lambda work: P.Room(work, ip="127.0.0.1", allow_loopback=True).start())
S._SERVICE["s"] = svc
sent = []
j = lambda c, o: sent.append((c, o))        # noqa: E731
KM._FLAG["on"] = False
os.environ.pop("RYAGRAM_MAKER_KARAOKE", None)
pg = []
KM.get("/karaoke/sing", "t=x", lambda c, b, t, csp=None: pg.append(c), j, lambda **k: True, lambda: True)
check("S44 with the switch off, Sing's page and every Sing door say Not found", not pg and sent[-1][0] == 404 and KM.post("/api/karaoke/sing/score", {}, j) and sent[-1][0] == 404
      and KM.get("/api/karaoke/sing", "", None, j, lambda **k: True, lambda: True) and sent[-1][0] == 404)
KM.enable()
KM.get("/karaoke/sing", "", lambda c, b, t, csp=None: pg.append((c, csp)), j, lambda **k: True, lambda: True)
check("S45 with the switch on, the page is served with the strict policy", pg and pg[-1][0] == 200 and "connect-src 'self'" in pg[-1][1])
denied = []
KM.get("/api/karaoke/sing", "", None, j, lambda **k: denied.append(1) or False, lambda: True)
check("S46 the Sing doors ask for the app's own key (auth) like every other door", denied == [1])
sent.clear()
KM.post("/api/karaoke/sing/score", {}, j)
check("S47 Score with nothing chosen says to choose the timing file", sent[-1] == (400, {"error": S.W_NEED_LRC}), sent[-1])
KM.post("/api/karaoke/sing/choose", {"which": "lrc"}, j)
v = sent[-1][1]
check("S48 the computer's page gets the words of the CHOSEN timing file (and only that one)", sent[-1][0] == 200 and [ln["text"] for ln in v["lines"]] == [ln["text"] for ln in LINES])
check("S90 the page's lines carry the wipe times: each has an end after its start (the next line's start here), and a words list or none", all(ln["end"] > ln["t"] and "words" in ln for ln in v["lines"]) and [ln["end"] for ln in v["lines"][:-1]] == [ln["t"] for ln in v["lines"][1:]], v["lines"])
KM.post("/api/karaoke/sing/score", {}, j)
check("S49 Score with no recording says how to get one", sent[-1] == (400, {"error": S.W_NEED_TAKE}), sent[-1])
KM.post("/api/karaoke/sing/phone", {"open": True}, j)
ph = sent[-1][1]["phone"]
check("S50 Use my phone: the address and the code are shown on the computer", ph["state"] == "waiting" and ph["address"].startswith("https://127.0.0.1:") and len(ph["code"]) == 6)
rm = svc._room
c = http.client.HTTPSConnection("127.0.0.1", rm.port, timeout=5, context=ssl.create_default_context(cafile=str(rm.cert_path)))
try:                                   # crash-safe: a room that is not HTTPS, or a certificate for another address (F39, F40), must FAIL S51, not stop the test
    c.request("POST", "/k/take", body=open(tk, "rb").read(), headers={"Host": rm.host, "X-Ryagram-Code": rm.code, "Content-Type": "audio/wav"})
    c.getresponse().read()
except (ssl.SSLError, OSError, http.client.HTTPException) as e:
    print("note: the phone upload before S51 did not get through: " + type(e).__name__)
finally:
    c.close()
KM.post("/api/karaoke/sing/score", {"nudge_s": 0}, j)
check("S51 the phone's recording is scored through the doors, with tips and no path in the answer", sent[-1][0] == 200 and sent[-1][1]["result"]["tips"] and not re.search(r"\b[A-Za-z]:(?:\\\\|/(?!/))|work[/\\]|karaoke-take|w3", json.dumps(sent[-1][1])), str(sent[-1])[:300])
for bad in ({"nudge_s": True}, {"nudge_s": 9}, {"nudge_s": "nan"}, {"nudge_s": 0, "x": 1}):
    KM.post("/api/karaoke/sing/score", bad, j)
    if sent[-1][0] != 400:
        break
check("S52 MUST-FAIL: a nudge that is not a number in range, or an extra key, is refused", sent[-1][0] == 400, sent[-1])
taken = rm.take_path
KM.post("/api/karaoke/sing/done", {}, j)
check("S53 Done deletes the phone's recording (and says so)", sent[-1][0] == 200 and sent[-1][1]["msg"] == S.W_DONE and taken is not None and not taken.exists() and rm.take_path is None)   # crash-safe: no upload (F39/F40) FAILS here
KM.post("/api/karaoke/sing/choose", {"which": "take"}, j)
KM.post("/api/karaoke/sing/done", {}, j)
check("S54 a recording the person chose on this computer is theirs: Done leaves it on disk", Path(tk).is_file())
KM.post("/api/karaoke/sing/phone", {"open": False}, j)
check("S55 closing the phone room shuts it", rm.state == "closed" and sent[-1][1]["phone"] is None)
KM.post("/api/karaoke/sing/other", {}, j)
nf = sent[-1][0]
KM.post("/api/karaoke/sing/choose", {"which": "lrc", "x": 1}, j)
check("S56 an unknown Sing door is 404 and an extra key is 400", nf == 404 and sent[-1][0] == 400)
check("S57 the older Karaoke doors still answer (Sing did not take them over)", KM.get("/api/karaoke", "", None, j, lambda **k: True, lambda: True) and sent[-1][0] == 200 and "intro" in sent[-1][1])

# ================================================================================================== iPhone-style recordings (WORKER 12-05, Ryan's walk)
# Ryan's iPhone sent a QuickTime video with NO sound track (the Record button opened the camera; iOS records silently when the browser
# may not use the microphone). These files are INVENTED: ffmpeg's own tone and grey picture, no voice. Needs ffmpeg (the app ships one).
ff = P.ffmpeg_path()
if not ff:
    print("SKIPPED: S70-S75 iPhone-style files need ffmpeg (FFMPEG_PATH or on PATH); NOT RUN")
    FAILS.append("S70-S75 NOT RUN (no ffmpeg)")
else:
    import subprocess  # noqa: E402
    ios = tdir / "ios"
    ios.mkdir()
    TONE = ["-f", "lavfi", "-i", "sine=frequency=262:duration=3:sample_rate=44100"]
    PIC = ["-f", "lavfi", "-i", "color=c=gray:s=160x120:d=3:r=30"]
    for name, args in (("aac.m4a", TONE + ["-c:a", "aac"]), ("with-sound.mov", PIC + TONE + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "-f", "mov"]),
                       ("no-sound.mov", PIC + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-f", "mov"])):
        subprocess.run([ff, "-nostdin", "-v", "error", "-y", *args, str(ios / name)], check=True)
    room = P.Room(tdir / "work3", ip="127.0.0.1", allow_loopback=True).start()
    kept = {}
    for name in ("aac.m4a", "with-sound.mov"):
        st, _, _ = req("POST", "/k/take", (ios / name).read_bytes(), {"X-Ryagram-Code": room.code, "Content-Type": ""})
        kept[name] = (st, room.take_path)
    check("S70 an AAC .m4a (Voice Memos, Safari recorder) arrives from the phone and is kept", kept["aac.m4a"][0] == 200)
    check("S71 an iPhone camera video WITH sound (.mov, h264 + AAC) arrives and is kept", kept["with-sound.mov"][0] == 200 and room.take_path is not None and room.take_path.suffix == ".mov")
    a, sr = S.read_sound_any(str(ios / "aac.m4a"))
    b, _ = S.read_sound_any(str(ios / "with-sound.mov"))
    check("S72 Score reads both: about 3 s of sound each", abs(len(a) / sr - 3.0) < 0.2 and abs(len(b) / sr - 3.0) < 0.2, (len(a), len(b)))
    before = room.take_path
    st, body, _ = req("POST", "/k/take", (ios / "no-sound.mov").read_bytes(), {"X-Ryagram-Code": room.code, "Content-Type": "video/quicktime"})
    check("S73 MUST-FAIL: a video with NO sound track is refused at the phone in words that say why (the microphone), and nothing is kept",
          st == 422 and P.W_NO_SOUND_TRACK.encode() in body and room.take_path == before and len(list((tdir / "work3").glob("karaoke-take-*"))) == 1, (st, body[:80]))
    check("S74 MUST-FAIL: Score on such a video says it has no sound (the microphone), not 'damaged'", refused(lambda: S.read_sound_any(str(ios / "no-sound.mov")), S.W_NO_SOUND_TRACK))
    check("S75 a file ffmpeg cannot list is never called silent (has_sound is None, so the old checks decide)", P.has_sound(tdir / "work3" / "nothing-here.mov", ff) is None
          and P.has_sound(ios / "aac.m4a", ff) is True and P.has_sound(ios / "no-sound.mov", ff) is False)
    room.close()

# ================================================================================================== QR code and Wi-Fi hint (WORKER 12-05, Ryan's walk: a typed address got a space, the phone was on 5G)
import types  # noqa: E402
fake_games = types.ModuleType("ryagram.games")
fake_games.qr = types.SimpleNamespace(svg=lambda text: "<svg data-text='%s'></svg>" % text)
saved = {k: sys.modules.get(k) for k in ("ryagram", "ryagram.games")}
sys.modules["ryagram"] = types.ModuleType("ryagram")
sys.modules["ryagram"].games = fake_games
sys.modules["ryagram.games"] = fake_games
qroom = P.Room(tdir / "work4", ip="127.0.0.1", allow_loopback=True).start()
v = qroom.view()
import base64  # noqa: E402
svg_txt = base64.b64decode(v["qr"].split(",", 1)[1]).decode() if v.get("qr") else ""
check("S76 the computer's view carries a QR image of the phone address (an SVG data image), and the code is NOT in it",
      v["qr"].startswith("data:image/svg+xml;base64,") and qroom.address in svg_txt and qroom.code not in svg_txt, v.get("qr", "")[:40])
qroom.close()
check("S77 a closed room shows no QR", qroom.view()["qr"] is None)
for k, mod in saved.items():
    if mod is None:
        sys.modules.pop(k, None)
    else:
        sys.modules[k] = mod
check("S78 with no QR encoder in the engine, the view still works and has no QR (the page shows the address only)",
      ("ryagram.games" in sys.modules or P.qr_image("http://192.168.1.20:5000/k") is None))
eng = os.environ.get("RYAGRAM_ENGINE")
if eng and (Path(eng) / "ryagram" / "games" / "qr.py").is_file():
    sys.path.insert(0, eng)
    real = P.qr_image("http://192.168.1.20:51234/k")
    check("S79 with Game night's real encoder (RYAGRAM_ENGINE) the QR is a real SVG", bool(real) and b"<svg" in base64.b64decode(real.split(",", 1)[1]))
else:
    print("NOT RUN: S79 needs RYAGRAM_ENGINE with ryagram/games/qr.py (S76-S78 cover the wiring)")
sing_html = (tools / "maker-karaoke" / "sing.html").read_text(encoding="ascii")
phone_js = (tools / "maker-karaoke" / "phone.js").read_text(encoding="ascii")
check("S80 the computer says the phone must be on this home Wi-Fi, not mobile data, and has the QR place",
      "not on mobile data" in sing_html and 'id="p-qr"' in sing_html)
kar_html = (tools / "maker-karaoke" / "karaoke.html").read_text(encoding="ascii")
house = '@import url("/maker.css");'
kar_css = (tools / "maker-karaoke" / "karaoke.css").read_text(encoding="ascii")
sing_css0 = (tools / "maker-karaoke" / "sing.css").read_text(encoding="ascii")
check("S82 both Karaoke pages take the maker's house style first (walk 12-05 item 5), and every button there is a styled one",
      all(c.startswith(house) and c.count("@import") == 1 and 'rel="stylesheet" href="' + n + '.css"' in h for c, h, n in ((kar_css, kar_html, "karaoke"), (sing_css0, sing_html, "sing")))
      and all(('class="button ' in b or 'class="link"' in b) for b in re.findall(r"<button[^>]*>", kar_html + sing_html))
      and 'id="kar-sing" class="button primary"' in kar_html)

# ---- the colour wipe (walk 12-05 item 3): word tags give each word its start; otherwise the line wipes over its own time. Invented words only.
WIPE_LRC = ("[ti:invented]\n[00:02.00]<00:02.00>Lanterns <00:02.80>drift <00:03.60>over <00:04.40>water <00:05.20>\n"
            "[00:06.00]Copper bells at morning\n[00:09.00]<00:09.00>Paper <00:08.50>boats\n[00:12.00]Last line here\n[00:14.50]\n")
wl = S.lrc_display(WIPE_LRC, K.parse_lrc(WIPE_LRC))
check("S83 word tags give each word its start time, the closing tag ends the line, and the words join back to the line",
      [w["t"] for w in (wl[0]["words"] or [])] == [2.0, 2.8, 3.6, 4.4] and wl[0]["end"] == 5.2 and "".join(w["w"] for w in wl[0]["words"]) == wl[0]["text"] == "Lanterns drift over water", wl[0])
check("S84 a line with no word tags wipes smoothly from its start to the next line's start (no words list)", wl[1]["words"] is None and wl[1]["t"] == 6.0 and wl[1]["end"] == 9.0, wl[1])
check("S85 MUST-FAIL: word tags out of order are not trusted: that line falls back to the smooth line wipe", wl[2]["words"] is None and wl[2]["end"] == 12.0, wl[2])
check("S86 a gap marker (a time with no words) ends the last line there, not later", wl[3]["end"] == 14.5 and wl[3]["words"] is None, wl[3])
wl2 = S.lrc_display("[00:01.00]Only line\n", K.parse_lrc("[00:01.00]Only line\n"))
check("S87 a last line with nothing after it wipes over LAST_LINE_S", wl2[0]["end"] == 1.0 + S.LAST_LINE_S, wl2)
check("S88 the score still reads the words without the tags (the wipe is display only)", [ln["text"] for ln in K.parse_lrc(WIPE_LRC)] == [ln["text"] for ln in wl])
sing_js = (tools / "maker-karaoke" / "sing.js").read_text(encoding="ascii")
sing_css = (tools / "maker-karaoke" / "sing.css").read_text(encoding="ascii")
check("S89 the page wipes each word (or the whole line) by its own time on every frame, through --p and the .wipe style",
      "paint(cur, now);" in sing_js and "s.style.setProperty('--p'" in sing_js and "(now - pt.t) / span" in sing_js and ".words li.now .wipe" in sing_css and "var(--p" in sing_css)

# ---- the guide tune (walk 12-05 item 4): a melody text tune may be played quietly on the computer; off by default; never part of the score
import inspect  # noqa: E402
gmel = tdir / "invented-guide.txt"
gmel.write_text("start,end,note\n1.0,1.5,60\n1.5,2.0,64\n2.0,3.0,67\n", encoding="ascii")
gwav = tdir / "invented-guide.wav"
gwav.write_bytes(gmel.read_bytes())          # note-like content under a sound name: only the NAME may decide (so F35 is seen)
gpick = {"lrc": str(lrcf), "target": str(gmel), "take": None}
gsvc = S.SingService(work_dir=tdir / "wg", picker=lambda w: gpick[w], room_factory=lambda work: None)
gv = gsvc.choose("target")
check("S91 a melody text tune gives the page its notes for the guide, with the guide words, and a quiet volume", gv["guide"] == [[1.0, 1.5, 60.0], [1.5, 2.0, 64.0], [2.0, 3.0, 67.0]]
      and gv["guide_words"] == S.W_GUIDE and "not part of the score" in S.W_GUIDE and 0 < gv["guide_gain"] <= 0.1, gv.get("guide"))
gpick["target"] = str(gwav)
check("S92 MUST-FAIL: a recording as the tune gives NO guide (only a melody text is played)", gsvc.choose("target")["guide"] is None)
gpick["target"] = str(gmel)
gsvc.choose("target")
check("S93 MUST-FAIL: removing the tune removes the guide", gsvc.clear("target")["guide"] is None)
check("S94 the score never sees the guide: Score's code has no guide in it",
      all("guide" not in inspect.getsource(f) for f in (S.score_take, S.words, S.SingService.score)))
sing_js = (tools / "maker-karaoke" / "sing.js").read_text(encoding="ascii").replace("\r\n", "\n")
sing_html = (tools / "maker-karaoke" / "sing.html").read_text(encoding="ascii")
check("S95 the guide is OFF unless ticked: the box starts unticked and hidden, and the page plays it only when it is ticked",
      'id="guide-row" hidden' in sing_html and '<input type="checkbox" id="guide">' in sing_html and "checked" not in sing_html
      and "if (!V.guide || !$('guide').checked) return;" in sing_js and "playGuide(audio, go);" in sing_js)
check("S96 Stop stops the guide too", "function stopWords() {\n    stopGuide();" in sing_js)
check("S81 the phone drops spaces typed with the code before it checks or sends it", "replace(/\\s+/g, '')" in phone_js and "'X-Ryagram-Code': code()" in phone_js)

# ================================================================================================== the rules in the files
src = "".join((tools / f).read_text(encoding="ascii") for f in ("karaoke_sing.py", "karaoke_phone.py", "karaoke_coach.py"))
pages = "".join((tools / "maker-karaoke" / f).read_text(encoding="ascii") for f in ("sing.html", "sing.js", "phone.html", "phone.js"))
check("S58 no music service, lyrics site or outside address is contacted (no such import, no outside URL)", not re.search(r"urllib\.request|requests|spotify\.com|api\.|musixmatch|genius|lyrics\.", src + pages, re.I)
      and not re.search(r"https?://(?!127\.0\.0\.1)", pages))
check("S59 no voice print: nothing here makes an embedding (Karaoke is not Voice Match)", "voicematch" not in src.lower().replace("ryagram.voicematch", "") and "embed" not in src.lower())
check("S60 the page says plainly that Ryagram does not connect to Spotify, and to use only what the person has the right to use", "does not connect to Spotify" in S.W_SPOTIFY and S.W_SPOTIFY in json.dumps(svc.view()) and KM.W_RIGHTS == svc.view()["rights"])
check("S61 the pages have no inline script or style and no 'Ryan'", "<script>" not in pages and "style=" not in pages and "Ryan" not in pages)


# ================================================================================================== HTTPS room and microphone only (Ryan 12-06 09:3x; WORKER worker-karaoke-https-1206)
import datetime as _dt          # noqa: E402
import socket                   # noqa: E402
import karaoke_tls as TLS       # noqa: E402

tls_tmp = tdir / "tls-checks"


def tls_ok(port, cafile, name="127.0.0.1"):
    """True when a client that trusts ONLY cafile completes a TLS handshake with the room, checking that the certificate names `name`."""
    try:
        cx = ssl.create_default_context(cafile=str(cafile))
        with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
            with cx.wrap_socket(raw, server_hostname=name):
                return True
    except (ssl.SSLError, OSError, ValueError):
        return False


r2 = P.Room(tls_tmp / "work", ip="127.0.0.1", allow_loopback=True).start()
check("S97 the room speaks HTTPS: its address is https, and a client trusting only the room's own certificate connects by the IP address",
      r2.address.startswith("https://127.0.0.1:") and tls_ok(r2.port, r2.cert_path))
plain_ok = True
try:
    pc = http.client.HTTPConnection("127.0.0.1", r2.port, timeout=5)
    pc.request("GET", "/k", headers={"Host": r2.host})
    plain_ok = pc.getresponse().status == 200
except (OSError, http.client.HTTPException):
    plain_ok = False
check("S98 MUST-FAIL: plain http gets no page from the room (only https is spoken)", not plain_ok)
check("S99 MUST-FAIL: the same certificate does NOT pass for another address (the name check is real)", not tls_ok(r2.port, r2.cert_path, name="127.0.0.2"))
info = TLS._cert_info(r2.cert_path) or {}
check("S100 the certificate names exactly the room's address and is not a CA, and is valid from before now",
      tuple(info.get("subjectAltName", ())) == (("IP Address", "127.0.0.1"),) and info.get("version") == 3
      and ssl.cert_time_to_seconds(info["notBefore"]) < time.time() < ssl.cert_time_to_seconds(info["notAfter"]))
key_text = (r2.tls_dir / TLS.KEY_NAME).read_bytes()
pc2 = http.client.HTTPSConnection("127.0.0.1", r2.port, timeout=5, context=ssl.create_default_context(cafile=str(r2.cert_path)))
served_tls = []
for pth in ("/tls/room-key.pem", "/room-key.pem", "/k/../tls/room-key.pem", "/room-cert.pem"):
    try:                               # crash-safe: a certificate for another address (F40) FAILS S101, not stops the test
        pc2.request("GET", pth, headers={"Host": r2.host})
        rr = pc2.getresponse()
        served_tls.append((rr.status, rr.read()))
    except (ssl.SSLError, OSError, http.client.HTTPException):
        served_tls.append((None, b""))
key_body = b"".join(key_text.splitlines()[1:-1])
check("S101 the private key is never served (every such path is 404) and no served byte holds it",
      all(s == 404 for s, _ in served_tls) and not any(key_body[:40] in b for _, b in served_tls))
r2.close()

kdir = tls_tmp / "renew"
c1, k1 = TLS.ensure(kdir, "192.168.1.20")
key1 = k1.read_bytes()
c2, k2 = TLS.ensure(kdir, "192.168.1.31")
info2 = TLS._cert_info(c2) or {}
check("S102 a new home address gets a new certificate for that address, made with the SAME key (one key per install)",
      tuple(info2.get("subjectAltName", ())) == (("IP Address", "192.168.1.31"),) and k2.read_bytes() == key1)
old_now = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=500)
c3, k3 = TLS.ensure(tls_tmp / "old", "127.0.0.1", now=old_now)


def one_tls_server(cert, key):
    """Serves ONE TLS handshake with the given certificate; returns the port."""
    import threading
    ctx = TLS.server_context(cert, key)
    ls = socket.socket()
    ls.bind(("127.0.0.1", 0))
    ls.listen(1)

    def go():
        try:
            c, _ = ls.accept()
            c.settimeout(5)
            try:
                ctx.wrap_socket(c, server_side=True).close()
            except (ssl.SSLError, OSError):
                c.close()
        finally:
            ls.close()
    threading.Thread(target=go, daemon=True).start()
    return ls.getsockname()[1]


check("S103 MUST-FAIL: an expired certificate is refused by a real TLS client that trusts it otherwise", not tls_ok(one_tls_server(c3, k3), c3))
c4, _ = TLS.ensure(tls_tmp / "old", "127.0.0.1")
check("S104 ...and ensure() replaces an expired certificate at once: a real TLS client that trusts it connects again",
      tls_ok(one_tls_server(c4, k3), c4))
_near = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=397 - 10)          # made 387 days ago: 10 days left, under the 30-day renew line
c5, k5 = TLS.ensure(tls_tmp / "near", "127.0.0.1", now=_near)
_end5 = (TLS._cert_info(c5) or {}).get("notAfter")
c6, _ = TLS.ensure(tls_tmp / "near", "127.0.0.1")
_end6 = (TLS._cert_info(c6) or {}).get("notAfter")
check("S104b a certificate with only 10 days left is renewed before it runs out (new end date over 300 days away)",
      bool(_end5 and _end6) and ssl.cert_time_to_seconds(_end6) - time.time() > 300 * 86400 > ssl.cert_time_to_seconds(_end5) - time.time())
other = TLS.new_key()
(tls_tmp / "mismatch").mkdir(parents=True, exist_ok=True)
(tls_tmp / "mismatch" / "cert.pem").write_text(TLS.cert_pem(other, "127.0.0.1"), encoding="ascii")
mismatch_refused = False
try:
    TLS.server_context(tls_tmp / "mismatch" / "cert.pem", k1)
except ssl.SSLError:
    mismatch_refused = True
check("S105 MUST-FAIL: a certificate with a key that does not match is refused by the ssl module (the room would not start)", mismatch_refused)
check("S106 a key file this module did not write is not used: a new key is made", TLS._read_key(tls_tmp / "missing.pem") is None)

phone_html = (tools / "maker-karaoke" / "phone.html").read_text(encoding="ascii")
phone_js2 = (tools / "maker-karaoke" / "phone.js").read_text(encoding="ascii")
check("S107 MICROPHONE ONLY: the phone page has no file input and no capture attribute (no camera fallback, on any phone)",
      'type="file"' not in phone_html and "capture" not in phone_html and "capture" not in phone_js2)
check("S111 the room speaks TLS 1.2 or newer only", TLS.server_context(c4, k3).minimum_version >= ssl.TLSVersion.TLSv1_2)
check("S110 the phone page has the ids the room's Chrome check drives (FACES' page): rec, stop, send, code, msg",
      all(f'id="{i}"' in phone_html for i in ("rec", "stop", "send", "code", "msg")))

kar_js = (tools / "maker-karaoke" / "karaoke.js").read_text(encoding="ascii")
kar_html = (tools / "maker-karaoke" / "karaoke.html").read_text(encoding="ascii")
check("S112 walk 3 note 1, karaoke page: Score starts as 'Sing first' and reads 'Score' only when the take, timing file and tune are all chosen",
      'id="kar-go" class="button primary" disabled>Sing first<' in kar_html and "scorable ? 'Score' : (v.names.take ? 'Choose the files first' : 'Sing first')" in kar_js)
check("S113 walk 3 note 2, karaoke page: every chosen row's button reads 'Change'",
      "$('kar-' + k + '-btn').textContent = v.names[k] ? 'Change' : 'Choose a file'" in kar_js)
# ================================================================================================== PART OF THE SONG (walk 4 item a, Ryan 12-06 10:59; invented words only)
cut = S.part_lrc(LRC, 5.0, 11.0)
cut_lines = K.parse_lrc(cut)
check("S114 part_lrc keeps only the lines that start inside the part, moved so the part starts at 0, and ends the last one at the part's end",
      [(ln["t"], ln["text"]) for ln in cut_lines] == [(1.0, "seven sleepy pigeons"), (3.0, "marble staircase evening"), (5.0, "velvet ribbon river")]
      and S.lrc_display(cut, cut_lines)[-1]["end"] == 6.0 and "paper lantern" not in cut and "tin roof" not in cut, cut)
# the singer starts the song at 5.5 s when Go sounds: song lines at 6, 8, 10 are part times 0.5, 2.5, 4.5; the second is sung 0.6 s late
ptk = wav(tdir / "part-take.wav", take([(0.5, tone(262, 1.0)), (3.1, tone(294, 1.0)), (4.5, tone(330, 1.0))], total=16.0)[0])
rp = S.score_take(ptk, LRC, None, part=(5.5, 11.5))
said = " | ".join(ln["words"] for ln in rp["lines"])
check("S115 a take of only the part is scored against only the part's lines: the late line is named, lines outside the part are not",
      len(rp["lines"]) == 3 and "marble staircase evening: 0.6 seconds late" in said and "seven sleepy pigeons: on time" in said
      and "paper lantern" not in said and "tin roof" not in said, said)
rw = S.score_take(ptk, LRC, None)
said_w = " | ".join(ln["words"] for ln in rw["lines"])
check("S116 MUST-FAIL: the same take scored as the WHOLE song does not give the part's answer (the part really moves the lines)",
      "marble staircase evening: 0.6 seconds late" not in said_w and len(rw["lines"]) == 6, said_w)
pmel = tdir / "part-tune.txt"
pmel.write_text("6.0 7.0 60\n8.0 9.0 62\n10.0 11.0 64\n", encoding="utf-8")
rpt = S.score_take(wav(tdir / "part-take-tuned.wav", take([(0.5, tone(262, 1.0)), (2.5, tone(294, 1.0)), (4.5, tone(330, 1.0))], total=16.0)[0]), LRC, str(pmel), part=(5.5, 11.5))
check("S117 with a tune, the tune is cut to the same part: pitch and timing come back on the tune and on time",
      rpt["pitch_words"] == "Pitch: mostly on the tune." and rpt["timing_words"] == "Timing: mostly on time.", (rpt["pitch_words"], rpt["timing_words"]))
ppick = {"lrc": str(lrcf), "take": str(ptk), "target": str(pmel)}
psvc = S.SingService(work_dir=tdir / "wp", picker=lambda w: ppick[w], room_factory=lambda work: None)
check("S118 MUST-FAIL: a part before any timing file is refused in words", refused(lambda: psvc.set_part("0:05", "0:11"), S.W_NEED_LRC))
psvc.choose("lrc")
check("S119 MUST-FAIL: a part that is not minutes:seconds, too short, ends first, or holds no line is refused in words, and nothing changes",
      refused(lambda: psvc.set_part("abc", "0:11"), S.W_PART_BAD) and refused(lambda: psvc.set_part("0:05", "1:75"), S.W_PART_BAD)
      and refused(lambda: psvc.set_part("0:05", "0:09"), S.W_PART_ORDER) and refused(lambda: psvc.set_part("0:11", "0:05"), S.W_PART_ORDER)
      and refused(lambda: psvc.set_part("1:00", "2:00"), S.W_PART_EMPTY) and psvc.view()["part"] is None and len(psvc.view()["lines"]) == 6)
pv = psvc.set_part("0:05.5", "0:11.5")
check("S120 a part is shown on the page: only its lines, from 0, and the words say to set the song to the start time and press play at Go",
      [ln["text"] for ln in pv["lines"]] == ["seven sleepy pigeons", "marble staircase evening", "velvet ribbon river"] and pv["lines"][0]["t"] == 0.5
      and pv["part"]["from"] == "0:05.5" and pv["part"]["to"] == "0:11.5" and "set your own song to 0:05.5" in pv["part"]["note"], pv["part"])
psvc.choose("target")
check("S121 the guide tune on the page is cut to the part as well (it plays from the part's start)", psvc.view()["guide"] == [[0.5, 1.5, 60.0], [2.5, 3.5, 62.0], [4.5, 5.5, 64.0]], psvc.view()["guide"])
psvc.choose("take")
rs = psvc.score(0.0)["result"]
check("S122 Score on the page uses the part (the service passes it to the scorer)", len(rs["lines"]) == 3 and not any("paper lantern" in ln["words"] or "tin roof" in ln["words"] for ln in rs["lines"]), [ln["words"] for ln in rs["lines"]])
check("S123 the whole song again: empty times clear the part", psvc.set_part("", "")["part"] is None and len(psvc.view()["lines"]) == 6)
psvc.set_part("0:05", "0:11")
psvc.choose("lrc")
check("S124 choosing a timing file again starts as the whole song (an old part never sticks to a new file)", psvc.view()["part"] is None)
sent = []
S._SERVICE["s"], _keep = psvc, S._SERVICE["s"]
S.post("/api/karaoke/sing/part", {"from": "0:05", "to": "0:11", "x": 1}, lambda c, j: sent.append(c))
S.post("/api/karaoke/sing/part", {"from": 5, "to": 11}, lambda c, j: sent.append(c))
S.post("/api/karaoke/sing/part", {"from": "0:05", "to": "0:11"}, lambda c, j: sent.append(c))
S._SERVICE["s"] = _keep
check("S125 the part route takes exactly two short texts: an extra field or numbers are refused (400), a good part is taken (200)", sent == [400, 400, 200], sent)

# ================================================================================================== this computer's microphone (Ryan 12-06 11:14 item 1)
import io  # noqa: E402

mdir = tdir / "wm"
mpick = {"lrc": str(lrcf), "target": None, "take": str(tk)}
msvc = S.SingService(work_dir=mdir, picker=lambda w: mpick[w], room_factory=lambda work: None)
S._SERVICE["s"], _keep = msvc, S._SERVICE["s"]
msent, closed = [], []
mj = lambda c, o: msent.append((c, o))        # noqa: E731
TAKEB = Path(tk).read_bytes()


class NoRead(io.BytesIO):
    """A body that must not be read (a wrong size is refused before reading)."""
    def read(self, *a):
        raise AssertionError("read")


def mic(body, ctype="audio/wav", n=None, stream=None):
    closed.clear()
    try:
        KM.post_take(len(body) if n is None else n, ctype, stream or io.BytesIO(body), mj, lambda: closed.append(1))
    except AssertionError:
        msent.append(("read", None))
    return msent[-1]


def mic_files():
    return sorted(f.name for f in mdir.glob("karaoke-mic-*")) if mdir.is_dir() else []


KM.post("/api/karaoke/sing/choose", {"which": "lrc"}, mj)
c_, o_ = mic(TAKEB)
mf = msvc._mic_file
check("S140 a recording from this computer's microphone arrives in the karaoke work folder, named by its content, and the page says where it came from",
      c_ == 200 and o_["has_take"] and o_["names"]["take"] == S.W_MIC_NAME and mf and Path(mf).is_file() and Path(mf).parent == mdir and Path(mf).suffix == ".wav", (c_, o_ and o_.get("names")))
check("S140b nothing in the answer shows a path or a file name", not re.search(r"\b[A-Za-z]:(?:\\\\|/(?!/))|karaoke-mic|wm[/\\]", json.dumps(o_)))
KM.post("/api/karaoke/sing/score", {}, mj)
check("S141 the microphone recording is scored like the phone's", msent[-1][0] == 200 and msent[-1][1]["result"]["tips"], msent[-1][0])
r0 = mic(b"", n=0, stream=NoRead())
r1 = mic(b"", n=P.MAX_TAKE_BYTES + 1, stream=NoRead())
check("S142 MUST-FAIL: an empty or too-long recording is refused in words BEFORE anything is read, the connection is closed, and the take is kept",
      r0 == (400, {"error": S.W_MIC_SIZE}) and r1 == (400, {"error": S.W_MIC_SIZE}) and closed == [1] and msvc._mic_file == mf and Path(mf).is_file(), (r0, r1))
r2 = mic(b"<html><script>x</script></html>")
check("S143 MUST-FAIL: a body that is not sound is refused by its CONTENT (even as audio/wav), nothing new is kept, no part file is left",
      r2 == (400, {"error": S.W_MIC_NOT_SOUND}) and msvc._mic_file == mf and mic_files() == [Path(mf).name], (r2, mic_files()))
r3 = mic(TAKEB, ctype="text/html")
check("S144 MUST-FAIL: real sound sent as a type that is not sound is refused (the type and the content must BOTH pass)", r3 == (400, {"error": S.W_MIC_NOT_SOUND}) and msvc._mic_file == mf, r3)
r4 = mic(TAKEB[:1000], n=len(TAKEB))
check("S145 a body that stops short is refused and nothing is kept", r4 == (400, {"error": S.W_MIC_SIZE}) and msvc._mic_file == mf and mic_files() == [Path(mf).name], (r4, mic_files()))
mic(TAKEB)
mf2 = msvc._mic_file
check("S146 a second microphone recording replaces the first, and the first is deleted", mf2 != mf and not Path(mf).exists() and mic_files() == [Path(mf2).name], mic_files())
KM.post("/api/karaoke/sing/done", {}, mj)
check("S147 Done deletes the microphone recording", msent[-1][0] == 200 and not Path(mf2).exists() and msvc._mic_file is None and msvc.view()["names"]["take"] is None and mic_files() == [])
mic(TAKEB)
mf3 = msvc._mic_file
KM.post("/api/karaoke/sing/choose", {"which": "take"}, mj)
check("S148 choosing a recording on this computer instead deletes the microphone recording; the chosen file is the person's and is untouched",
      not Path(mf3).exists() and Path(tk).is_file() and msent[-1][1]["names"]["take"] == Path(tk).name and mic_files() == [])
KM.post("/api/karaoke/sing/done", {}, mj)
check("S148b Done after a chosen file leaves that file alone", Path(tk).is_file())
mic(TAKEB)
mf4 = msvc._mic_file
KM.post("/api/karaoke/sing/clear", {"which": "take"}, mj)
check("S149 removing the take deletes the microphone recording", not Path(mf4).exists() and msvc._mic_file is None and mic_files() == [])
mic(TAKEB)
mf5 = msvc._mic_file
S.close_all()
check("S150 the app closing deletes the microphone recording", not Path(mf5).exists() and msvc._mic_file is None and msvc._take_file is None and mic_files() == [])
KM._FLAG["on"] = False
r6 = mic(b"", n=len(TAKEB), stream=NoRead())
KM.enable()
check("S151 MUST-FAIL: with the Karaoke switch off, the microphone door says Not found and reads nothing", r6[0] == 404 and closed == [1], r6)
dm = (tools / "desktop_maker.py").read_text(encoding="utf-8")
i_post = dm.index("    def do_POST(self):")
i_auth, i_take, i_json = dm.index("if not self._auth():", i_post), dm.index('"/api/karaoke/sing/take"', i_post), dm.index("json.loads(self.rfile.read(n)", i_post)
check("S152 in the maker, the microphone door is behind the app's own key and comes before the JSON reader (a raw body is never parsed as JSON)", i_post < i_auth < i_take < i_json)
S._SERVICE["s"] = _keep
sjs = (tools / "maker-karaoke" / "sing.js").read_text(encoding="ascii")
shtml = (tools / "maker-karaoke" / "sing.html").read_text(encoding="ascii")
check("S153 MUST-FAIL: the Sing page asks this computer's microphone for audio only, with echo cancelling, noise suppression and auto gain OFF (the count-in must be heard)",
      "const MIC_ASK = { audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false }, video: false };" in sjs and "getUserMedia(MIC_ASK)" in sjs
      and sjs.count("getUserMedia(") == 1 and "MIC_ASK.video" not in sjs)
check("S154 MUST-FAIL: the recorder starts BEFORE the count-in is scheduled, and Stop (or the words ending) stops it",
      0 <= sjs.find("mic = rec; rec.start(1000);") < sjs.find("    start();                                   // the count-in") and "    if (mic && mic.state !== 'inactive') mic.stop();\n" in sjs.replace(chr(13), ""))
check("S155 MUST-FAIL (Ryan 12-06 11:30 item 4): the Sing page has NO 'score a recording you already made' (a coach feature later) and offers 'Use this computer's microphone'; the recording goes only to the app's own door",
      "already made" not in shtml and "already made" not in sjs and 'id="b-take"' not in shtml and "which: 'take'" not in sjs and "Use this computer's microphone" in shtml and "fetch('/api/karaoke/sing/take'" in sjs and sjs.count("fetch(") == 3)
# ---- Play best line / Play my whole take (Ryan 12-06 11:30 item 2)
sp = S.play_spots([{"t": 1.0}, {"t": 4.0}], [0.2, None], 1, 3.0, 0.5)
check("S180 the best line plays from Go + nudge + its time + how late it was sung, to the next line, with 0.3 s either side", sp == {"best": {"from_s": 4.4, "to_s": 8.0}}, sp)
sp2 = S.play_spots([{"t": 1.0}, {"t": 30.0}], [0.0, 0.0], 1, None, 0.0)
check("S181 with no Go the recording's own 0:00 is used, and a long gap is cut to 8 s; no best line gives no spot",
      sp2 == {"best": {"from_s": 0.7, "to_s": 9.3}} and S.play_spots([{"t": 1.0}], [0.0], None, 2.0, 0.0) == {"best": None}, sp2)
ppick = {"lrc": str(lrcf), "target": None, "take": str(tk)}
pls = S.SingService(work_dir=tdir / "wplay", picker=lambda w: ppick[w], room_factory=lambda work: None)
S._SERVICE["s"], _keep3 = pls, S._SERVICE["s"]
got = []
S.get("/api/karaoke/sing/take-audio", "", lambda c, b, t, csp=None: got.append((c, b, t)), lambda c, o: got.append((c, o)), lambda **k: True, lambda: True)
none_yet = got[-1]
pls.choose("lrc")
pls.choose("take")
r_play = pls.score(0.0)["result"]
S.get("/api/karaoke/sing/take-audio", "", lambda c, b, t, csp=None: got.append((c, b, t)), lambda c, o: got.append((c, o)), lambda **k: True, lambda: True)
check("S182 the score says where to play, and the computer's page gets the CURRENT take (and only with a take: before, the words say to sing first)",
      none_yet == (400, {"error": S.W_NO_TAKE_TO_PLAY}) and "play" in r_play and got[-1][0] == 200 and got[-1][1] == Path(tk).read_bytes() and got[-1][2] == "audio/wav", (none_yet, r_play.get("play")))
den2 = []
S.get("/api/karaoke/sing/take-audio", "", lambda c, b, t, csp=None: den2.append(c), lambda c, o: den2.append(c), lambda **k: den2.append("asked") or False, lambda: True)
check("S183 MUST-FAIL: the take is served only with the app's own key", den2 == ["asked"])
pls.done()
S.get("/api/karaoke/sing/take-audio", "", lambda c, b, t, csp=None: got.append((c, b, t)), lambda c, o: got.append((c, o)), lambda **k: True, lambda: True)
check("S184 after Done there is nothing to play (and the person's chosen file is untouched)", got[-1] == (400, {"error": S.W_NO_TAKE_TO_PLAY}) and Path(tk).is_file())
S._SERVICE["s"] = _keep3
# ---- the game-night tone (Ryan 12-06 11:30 item 3; FACES' karaoke_tone, wired here)
import karaoke_tone as TONE  # noqa: E402
import make_app_bundle as MAB  # noqa: E402
tsv = S.SingService(work_dir=tdir / "wtone", picker=lambda w: ppick[w], room_factory=lambda work: None)
tsv.choose("lrc")
tsv.choose("take")
r_kind = tsv.score(0.0)["result"]
r_bad = tsv.score(0.0, "shout")["result"]
r_roast = tsv.score(0.0, "roast")["result"]
plain = lambda r: {k: v for k, v in r.items() if not k.startswith("tone")} | {"lines": [{k: v for k, v in row.items() if k != "tone_words"} for row in r["lines"]]}   # noqa: E731
check("S186 Kind (the default, and any unknown tone) gives today's words with no tone lines", "tone" not in r_kind and not any("tone_words" in row for row in r_kind["lines"]) and r_bad == r_kind)
check("S187 Roast and hype ADDS a line under each line and an opening and closing line, and the plain words are exactly the Kind words",
      r_roast.get("tone") == "roast" and r_roast.get("tone_open") and r_roast.get("tone_close") and all(row.get("tone_words") for row in r_roast["lines"]) and plain(r_roast) == r_kind)
got_t = []
S._SERVICE["s"], _keep4 = tsv, S._SERVICE["s"]
S.post("/api/karaoke/sing/score", {"tone": "roast"}, lambda c, o: got_t.append((c, o)))
S.post("/api/karaoke/sing/score", {"tone": 5}, lambda c, o: got_t.append((c, o)))
S.post("/api/karaoke/sing/score", {"tone": "roast", "x": 1}, lambda c, o: got_t.append((c, o)))
S._SERVICE["s"] = _keep4
check("S188 the Score door takes the tone (a short text); a number or an extra field is refused", [c for c, _o in got_t] == [200, 400, 400] and got_t[0][1]["result"].get("tone") == "roast", [c for c, _o in got_t])
# ---- the result timeline bar (Ryan 12-06 11:47)
tl = S.timeline([{"t": 1.0}, {"t": 4.0}, {"t": 6.0}], [0.2, None, 0.0], [True, False, True], 1, 3.0, 0.0, 20.0)
check("S190 the timeline has a segment per line in the recording's time (Go + line + lag, to where the next line was sung, at most 8 s), the best line marked",
      tl == {"total_s": 20.0, "lines": [{"n": 1, "from_s": 4.2, "to_s": 7.0, "heard": True, "best": True}, {"n": 2, "from_s": 7.0, "to_s": 9.0, "heard": False, "best": False},
                                        {"n": 3, "from_s": 9.0, "to_s": 14.0, "heard": True, "best": False}]}, tl)
tl2 = S.timeline([{"t": 1.0}, {"t": 6.0}], [0.0, 0.0], [True, True], None, 3.0, 0.0, 8.0)
check("S191 segments are clipped to the recording, a line after its end is kept as an empty slot at the end (one entry per line, so the page's labels stay matched), and no best line marks none",
      tl2 == {"total_s": 8.0, "lines": [{"n": 1, "from_s": 4.0, "to_s": 8.0, "heard": True, "best": False}, {"n": 2, "from_s": 8.0, "to_s": 8.0, "heard": True, "best": False}]}, tl2)
tlr = r_kind.get("play") or {}
check("S192 a real score carries the timeline in result.play (total_s + lines, beside best): the recording's length, one segment per line, at most one best line, in order",
      abs(tlr.get("total_s", 0) - (lambda w: w.getnframes() / w.getframerate())(wave.open(str(tk)))) < 0.05 and len(tlr.get("lines", [])) == len(LINES) and sum(sg["best"] for sg in tlr["lines"]) <= 1
      and [sg["from_s"] for sg in tlr["lines"]] == sorted(sg["from_s"] for sg in tlr["lines"]), (tlr.get("total_s"), len(tlr.get("lines", []))))
check("S193 result.play keeps its 'best' spot and adds total_s and lines, each line with from_s, to_s, heard and best (the shape the page's bar reads)",
      set(tlr) == {"best", "total_s", "lines"} and all(set(sg) == {"n", "from_s", "to_s", "heard", "best"} for sg in tlr["lines"]), sorted(tlr))
check("S189 MUST-FAIL: karaoke_tone.py ships in the app with the other karaoke files (without it the installed karaoke would not start)", "karaoke_tone.py" in MAB.KARAOKE_TOOLS)
check("S185 the page plays the take from a blob fetched with the key, has 'Play my whole take' and a Play on the best line, and lets go of the blob on a new score or Done",
      "fetch(PLAY_URL[playSrc], { headers: { 'X-Maker-Token': T } })" in sjs and "take: '/api/karaoke/sing/take-audio'" in sjs and "Play my whole take" in sjs and "playTake(r.play.best.from_s, r.play.best.to_s)" in sjs
      and "    forgetTake();" in sjs and "if (!v.has_take) forgetTake();" in sjs)

tmp.cleanup()
print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed (real singing and a real phone: NOT RUN, not proven here)")
sys.exit(1 if FAILS else 0)
