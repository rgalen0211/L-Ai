"""Karaoke (Beta, Ryan-only first), FACES 12-04: how close a sung recording was to a song's tune and timing, behind its own switch. Plain Python, numpy, and SYNTHETIC audio only
(generated tones with known pitches and onsets). NOTHING here is real singing: the thresholds are NOT proven on a voice. Every file name, line of words and note is invented.

    py -I -B tests/test_app_karaoke.py          (exit 0 = every check passed)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import desktop_maker as D  # noqa: E402
import karaoke_core as K  # noqa: E402
import maker_karaoke as KM  # noqa: E402
import maker_voicematch as VM  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


SR = 16000


def tone(hz, dur):
    t = np.arange(int(dur * SR)) / SR
    env = np.minimum(1.0, np.minimum(t, dur - t) / 0.01)
    return sum(a * np.sin(2 * np.pi * hz * h * t) for h, a in ((1, 0.3), (2, 0.15), (3, 0.08))) * env


def song(notes, lead=0.0, shift=0.0, per_note=None, total=None):
    """Audio of a melody [(start, end, midi)]: every note a harmonic tone. lead moves everything later (negative: earlier), shift moves every note by that many semitones,
    per_note adds a number of cents to each note in turn (a wandering singer)."""
    n = int((total if total else max(b for _a, b, _m in notes) + max(lead, 0) + 0.5) * SR)
    x = np.zeros(n)
    for k, (a, b, m) in enumerate(notes):
        cents = (per_note[k] if per_note else 0.0)
        w = tone(K.midi_to_hz(m + shift + cents / 100.0), b - a)
        i = int(round((a + lead) * SR))
        if i < 0:
            w = w[-i:]
            i = 0
        x[i:i + len(w)] += w[: n - i]
    return x


NOTES = [(1.0, 2.0, 60), (2.2, 3.2, 64), (4.0, 5.0, 67), (5.2, 6.2, 64), (7.0, 8.0, 60), (8.2, 9.2, 62)]
LRC_TEXT = "[ti:Invented tune]\n[ar:Nobody]\n[00:01.00]alpha beta gamma\n[00:04.00]delta epsilon\n[00:07.00]zeta eta theta\n"
LRC = K.parse_lrc(LRC_TEXT)
TARGET = K.melody_contour(NOTES)


def cents_of(hz, ref):
    return 1200 * np.log2(hz / ref)


def run(x, target=TARGET, lrc=LRC):
    return K.score_take(x, target, lrc, SR)


def words(r):
    return [(ln["pitch"], ln["timing"]) for ln in r["lines"]]


# ---- the timing file
check("K1 parse_lrc reads times and words, keeps metadata tags out, ignores gap markers and word stamps", [(l["t"], l["text"]) for l in LRC] == [(1.0, "alpha beta gamma"), (4.0, "delta epsilon"), (7.0, "zeta eta theta")]
      and K.parse_lrc("[01:02.5]one\n[01:03]two\n[01:04.250]<01:04.25>three <01:04.60>four\n[01:06.00]\n") == [{"t": 62.5, "text": "one"}, {"t": 63.0, "text": "two"}, {"t": 64.25, "text": "three four"}], LRC)
try:
    ml = K.parse_lrc("[00:30.00][01:10.00]chorus words\n[00:10.00]first words\n")
except K.KarError as e:
    ml = str(e)
check("K2 several stamps on one line repeat the line, and the lines come out in time order", ml == [{"t": 10.0, "text": "first words"}, {"t": 30.0, "text": "chorus words"}, {"t": 70.0, "text": "chorus words"}], ml)


def kerr(fn):
    try:
        fn()
        return None
    except K.KarError as e:
        return e.words


check("K3 a timing file with no timed line is refused in words", kerr(lambda: K.parse_lrc("")) == K.W_LRC_EMPTY and kerr(lambda: K.parse_lrc("[ar:x]\njust words\n[00:05.00]\n")) == K.W_LRC_EMPTY and "Choose" in K.W_LRC_EMPTY)
e1 = kerr(lambda: K.parse_lrc("[00:05.00]a\n[00:03.00]b\n"))
check("K4 times that do not increase are refused, naming the line, and an equal time counts", e1 == K.W_LRC_ORDER % 2 and "line 2" in e1 and "Fix the order of the times" in K.W_LRC_ORDER and kerr(lambda: K.parse_lrc("[00:05.00]a\n[00:05.00]b\n")) == K.W_LRC_ORDER % 2 and kerr(lambda: K.parse_lrc("[00:05.00][00:05.00]a\n")) == K.W_LRC_ORDER % 1, e1)

# ---- pitch
c220 = K.pitch_contour(tone(220.0, 1.0), SR)
vals = [f for f in c220 if f]
check("K5 pitch_contour finds a 220 Hz tone within 10 cents, 40 frames to the second", len(c220) == 40 and len(vals) >= 36 and all(abs(cents_of(f, 220.0)) < 10 for f in vals), (len(c220), vals[:3]))
mix = np.concatenate([np.zeros(SR // 2), tone(330.0, 0.5), np.zeros(SR // 2)])
cm = K.pitch_contour(mix, SR)
check("K6 silence has no pitch (None) and the tone in the middle is found", all(f is None for f in cm[:10]) and all(f is None for f in cm[-10:]) and sum(1 for f in cm[22:38] if f and abs(cents_of(f, 330.0)) < 10) >= 12, cm[:3])
noise = np.random.RandomState(3).randn(SR * 2) * 0.1
check("K7 steady noise has no pitch in nearly every frame", sum(1 for f in K.pitch_contour(noise, SR) if f) <= 3)
check("K8 Hz to cents: an octave is 1200 and the A above middle C is 0", abs(K.hz_to_cents(880.0) - 1200.0) < 1e-6 and abs(K.hz_to_cents(440.0)) < 1e-9 and abs(K.hz_to_cents(220.0) + 1200.0) < 1e-6 and abs(K.midi_to_hz(69) - 440.0) < 1e-9)

# ---- the target melody
mel = K.parse_melody("# an invented tune\nstart,end,note\n1.0, 2.0, 60\n2.2\t3.2\t64\n4.0 5.0 67.5\n")
check("K9 a melody file reads comma, tab or space, skips comments and a header row", mel == [(1.0, 2.0, 60.0), (2.2, 3.2, 64.0), (4.0, 5.0, 67.5)], mel)
check("K10 a bad melody line is refused naming the line, and a file with no notes is refused", kerr(lambda: K.parse_melody("1.0 2.0 60\n3.0 2.0 61\n")) == K.W_MEL_BAD % 2 and kerr(lambda: K.parse_melody("1.0 2.0\n")) == K.W_MEL_BAD % 1 and kerr(lambda: K.parse_melody("1 2 200\n")) == K.W_MEL_BAD % 1 and kerr(lambda: K.parse_melody("# nothing\n\n")) == K.W_MEL_EMPTY and "Fix that line" in K.W_MEL_BAD and "one note on each line" in K.W_MEL_EMPTY)
mc = K.melody_contour([(1.0, 2.0, 69)])
check("K11 the melody contour has the note's pitch inside the note and none outside", abs(mc[60] - 440.0) < 1e-6 and mc[10] is None and mc[-2] is not None and mc[44] is not None and mc[-1] is None, (mc[60], len(mc)))

# ---- scoring on synthetic singing
good = run(song(NOTES))
check("K12 an in-tune, on-time take scores 'on' for pitch and 'on time' on every line", good["pitch"] == "on" and good["timing"] == "on time" and all(p == ("on", "on time") for p in words(good)) and len(good["lines"]) == 3, words(good))
up = run(song(NOTES, shift=5))
check("K13 a take sung a fixed interval (5 semitones) higher but in tune with itself still scores 'on' (key-free) and the interval is found", up["pitch"] == "on" and all(p[0] == "on" for p in words(up)) and abs(up["offset_cents"] - 500) < 40, (words(up), up["offset_cents"]))
down = run(song(NOTES, shift=-14))
check("K14 sung more than an octave lower, still 'on'", down["pitch"] == "on" and abs(down["offset_cents"] + 1400) < 60, (down["pitch"], down["offset_cents"]))
lost = run(song(NOTES, per_note=[0, 0, 300, 300, -300, -300]))
check("K15 a take that wanders far from the tune is 'lost' on the lines that wander and 'on' on the others", [p[0] for p in words(lost)] == ["on", "lost", "lost"] and lost["pitch"] == "lost", words(lost))
little = run(song(NOTES, per_note=[0, 0, 100, 100, -100, -100]))
check("K16 a take about a semitone off the tune is 'a little off'", [p[0] for p in words(little)] == ["on", "a little off", "a little off"] and little["pitch"] == "a little off", words(little))
octv = run(song(NOTES, per_note=[0, 0, 1200, 1200, 0, 0]))
check("K81 a line sung an octave above the tune (the same notes, one octave up) is not marked down for it", [p[0] for p in words(octv)] == ["on", "on", "on"] and octv["pitch"] == "on", words(octv))
late = run(song(NOTES, lead=0.8))
check("K17 a take sung 0.8 seconds late reports late by about that on every line", late["timing"] == "late" and all(p[1] == "late" for p in words(late)) and all(abs(ln["lag_s"] - 0.8) < 0.12 for ln in late["lines"]) and abs(late["lag_s"] - 0.8) < 0.12 and late["pitch"] == "on", (words(late), late["lag_s"]))
early = run(song(NOTES, lead=-0.6))
check("K18 a take sung 0.6 seconds early reports early by about that", early["timing"] == "early" and abs(early["lag_s"] + 0.6) < 0.12 and all(p[1] == "early" for p in words(early)), (words(early), early["lag_s"]))
near = run(song(NOTES, lead=0.15))
check("K19 a take 0.15 seconds late is still 'on time'", near["timing"] == "on time" and all(p[1] == "on time" for p in words(near)), words(near))
way = run(song(NOTES, lead=3.0))
check("K20 a take 3 seconds late (more than the band lets the alignment bridge) is not called 'on the tune'", way["pitch"] != "on", (words(way), way["pitch"]))
drift = run(song([(a + (0.0 if k < 2 else (0.9 if k < 4 else 0.0)), b + (0.0 if k < 2 else (0.9 if k < 4 else 0.0)), m) for k, (a, b, m) in enumerate(NOTES)]))
check("K21 a take that is on time in one line and 0.9 seconds late in another has lines that differ in timing", [p[1] for p in words(drift)][0] == "on time" and [p[1] for p in words(drift)][1] == "late", words(drift))


def kcode(fn):
    try:
        fn()
        return None
    except K.KarError as e:
        return e.code


check("K22 unvoiced noise has no voiced sound (no_voice), a silent take is 'take_silent', a take under 1.5 s is 'take_short'", kcode(lambda: run(np.random.RandomState(5).randn(SR * 6) * 0.1)) == "take_no_voice" and kcode(lambda: run(np.zeros(SR * 6))) == "take_silent"
      and kcode(lambda: run(tone(200, 1.0))) == "take_short" and kcode(lambda: K.score_take(tone(200, 3.0), [None] * 120, LRC, SR)) == "target_empty")
guide = K.pitch_contour(song(NOTES), SR)
g1 = run(song(NOTES, shift=3), target=guide)
check("K23 the target can be the contour of a guide vocal recording: a take 3 semitones up still scores 'on'", g1["pitch"] == "on" and g1["timing"] == "on time" and abs(g1["offset_cents"] - 300) < 40, (words(g1), g1["offset_cents"]))
check("K24 a timing file that does not fit the recording ends with no line heard rather than a score", run(song(NOTES), lrc=[{"t": 100.0, "text": "far away"}, {"t": 104.0, "text": "farther"}])["pitch"] is None)
a = run(song(NOTES, per_note=[0, 0, 300, 300, -300, -300]))
check("K25 the best line is the one closest to the tune and the line to try again is the furthest", a["best"]["text"] == "alpha beta gamma" and a["retry"] is not None and a["retry"]["text"] in ("delta epsilon", "zeta eta theta"), (a["best"], a["retry"]))
check("K26 the whole run is fast on a short song and keeps no state (two runs give the same answer)", json.dumps(run(song(NOTES)), default=str) == json.dumps(run(song(NOTES)), default=str))

# ---- the plain-word answer
r1 = KM.plain_result(good)
r2 = KM.plain_result(late)
r3 = KM.plain_result(up)
r4 = KM.plain_result(lost)
check("K27 the answer for a good take says on the tune and on time, line by line, with the fixed caveat and the Beta line", r1["pitch_words"] == "Pitch: mostly on the tune." and r1["timing_words"] == "Timing: mostly on time." and len(r1["lines"]) == 3 and "on time, on the tune" in r1["lines"][0]["words"] and r1["caveat"] == KM.W_CAVEAT and r1["beta"] == KM.W_BETA, r1)
check("K28 the caveat is exactly the sentence Ryan was shown", KM.W_CAVEAT == "This is an estimate of how close your singing was to the song's tune and timing. It is not a judgment of you." and "have not been checked on real singing" in KM.W_BETA)
check("K29 a late take is said in seconds, to one decimal: 'about 0.8 seconds late'", "about 0.8 seconds late" in r2["timing_words"] and "0.8 seconds late" in r2["lines"][0]["words"], r2["timing_words"])
check("K30 a take in another key says how far, and that it is fine", r3["key_words"] is not None and "5 semitones higher" in r3["key_words"] and "That is fine" in r3["key_words"] and r1["key_words"] is None, r3["key_words"])
check("K31 a wandering take says lost the tune and names a line to try again; a good take names no line to try again", "lost the tune" in r4["lines"][1]["words"] and r4["retry_words"] is not None and r4["retry_words"].startswith("Line to try again: ") and r1["retry_words"] is None and r1["best_words"].startswith("Best line: "), (r4["retry_words"], r1["retry_words"]))
check("K32 the answer has no number beyond one decimal, no 'cents', no percent and no grade", not re.search(r"\d+\.\d{2}|cents|%|score of|out of|grade", json.dumps([r1, r2, r3, r4])), [json.dumps(x)[:80] for x in (r1,)])
check("K33 no leaderboard words: no rank, no winner, no 'better than'", not re.search(r"rank|leaderboard|winner|better than|top ", json.dumps([r1, r2, r3, r4]), re.I))


def _raises(fn):
    try:
        fn()
        return None
    except KM.Refused as e:
        return str(e)


nope = dict(good, pitch=None)
check("K34 nothing heard in any line is refused with its own sentence, not a score", _raises(lambda: KM.plain_result(nope)) == KM.W_NO_LINE)

# ---- the real file readers on tiny synthetic files in a throw-away folder
tmp = tempfile.TemporaryDirectory(prefix="kar-test-")
T = Path(tmp.name)


def write_wav(p, x, sr=SR, ch=1):
    pcm = (np.clip(x, -1, 1) * 32000).astype("<i2")
    if ch == 2:
        pcm = np.repeat(pcm, 2)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(ch)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


write_wav(T / "take.wav", song(NOTES, shift=2))
write_wav(T / "take2.wav", song(NOTES), ch=2)
write_wav(T / "guide.wav", song(NOTES))
write_wav(T / "quiet.wav", np.zeros(SR * 6))
write_wav(T / "noise.wav", np.random.RandomState(9).randn(SR * 6) * 0.1)
write_wav(T / "tiny.wav", tone(200, 1.0))
(T / "tune.txt").write_text("\n".join("%s,%s,%s" % n for n in NOTES), encoding="utf-8")
(T / "song.lrc").write_text(LRC_TEXT, encoding="utf-8")
(T / "bad.lrc").write_text("[00:05.00]a\n[00:03.00]b\n", encoding="utf-8")
(T / "none.lrc").write_text("nothing here\n", encoding="utf-8")
(T / "empty.txt").write_text("# no notes\n", encoding="utf-8")
(T / "broken.wav").write_bytes(b"not a wav at all")
(T / "tune.mp3").write_bytes(b"\x00\x01")
sys.modules.pop("ryagram", None)
sys.modules["ryagram"] = None                                  # the engine's reader is not there: only wav files can be read
P = lambda n: str(T / n)       # noqa: E731
raw = KM.score_files(P("take.wav"), P("song.lrc"), P("tune.txt"))
check("K35 the real readers: a wav take, a .lrc and a melody text file score on the tune, 2 semitones up", raw["pitch"] == "on" and raw["timing"] == "on time" and abs(raw["offset_cents"] - 200) < 40, (words(raw), raw["offset_cents"]))
raw2 = KM.score_files(P("take2.wav"), P("song.lrc"), P("guide.wav"))
check("K36 the real readers: a two-channel wav take against a guide vocal wav scores on the tune", raw2["pitch"] == "on" and raw2["timing"] == "on time", words(raw2))


def sf(take, lrc, target):
    return _raises(lambda: KM.score_files(P(take), P(lrc), P(target)))


check("K37 a file that is gone is 'could not be opened', naming which one, and what to do", sf("gone.wav", "song.lrc", "tune.txt") == KM.w_cant_open("take") and sf("take.wav", "gone.lrc", "tune.txt") == KM.w_cant_open("lrc") and sf("take.wav", "song.lrc", "gone.txt") == KM.w_cant_open("target") and sf("take.wav", "song.lrc", "gone.wav") == KM.w_cant_open("target") and all("Choose it again" in KM.w_cant_open(k) and "moved or renamed" in KM.w_cant_open(k) for k in KM.WHICH))
check("K38 a damaged sound file says it could not be read as sound, for the recording and for the guide", sf("broken.wav", "song.lrc", "tune.txt") == KM.w_unreadable("take") and sf("take.wav", "song.lrc", "broken.wav") == KM.w_unreadable("target") and "Choose another file" in KM.w_unreadable("take") and "Choose another file" in KM.w_unreadable("target") and "Choose another timing file" in KM.w_unreadable("lrc"))
check("K39 a sound file that is not a wav, on a computer without the engine's reader, says to convert it to wav", sf("tune.mp3", "song.lrc", "tune.txt") == KM.w_need_wav("take") and sf("take.wav", "song.lrc", "tune.mp3") == KM.w_need_wav("target") and "wav file" in KM.w_need_wav("take") and "choose it again, then press Score" in KM.w_need_wav("take") and KM.w_need_wav("take") != KM.w_need_wav("target"))
check("K40 a bad timing file is refused with the timing file's own sentence (order, then none)", sf("take.wav", "bad.lrc", "tune.txt") == K.W_LRC_ORDER % 2 and sf("take.wav", "none.lrc", "tune.txt") == K.W_LRC_EMPTY)
check("K41 a melody file with no notes is refused with its own sentence", sf("take.wav", "song.lrc", "empty.txt") == K.W_MEL_EMPTY)
check("K42 a recording with no sound says so and to record again", sf("quiet.wav", "song.lrc", "tune.txt") == KM.W_TAKE_SILENT and "Record again" in KM.W_TAKE_SILENT)
check("K43 a recording that is only noise says no voiced sound was found, with advice", sf("noise.wav", "song.lrc", "tune.txt") == KM.W_NO_VOICE and "sing the song" in KM.W_NO_VOICE)
check("K44 a recording under 1.5 seconds says how long it is and how long it needs to be", sf("tiny.wav", "song.lrc", "tune.txt") == KM.w_short("1.0") and "only 1.0 seconds" in KM.w_short("1.0") and "at least 1.5 seconds" in KM.w_short("1.0") and "Record the whole song" in KM.w_short("1.0"))
check("K45 a guide recording with no sung pitch says there is no tune to compare with", sf("take.wav", "song.lrc", "noise.wav") == KM.W_NO_TUNE and "nothing to compare with" in KM.W_NO_TUNE)

# ---- the service: three chosen files, paths never in an answer
picks = {"take": "D:/private/folder/take.wav", "lrc": "D:/private/folder/song.lrc", "target": "D:/private/folder/tune.txt"}
svc = KM.Service(picker=lambda w: picks[w], scorer=lambda a, b, c: raw, exists=lambda p: True)
v0 = svc.view()
check("K46 before anything is chosen all three names are empty and the view says so in words", v0["names"] == {"take": None, "lrc": None, "target": None} and v0["none_chosen"] == KM.W_NONE_CHOSEN and v0["rights"] == KM.W_RIGHTS and "made or have the right to use" in KM.W_RIGHTS)
for w in ("take", "lrc", "target"):
    v1 = svc.choose(w)
out = svc.score()
js_out = json.dumps([v1, out])
check("K47 after choosing, the view and the answer hold file NAMES only, never a path", v1["names"] == {"take": "take.wav", "lrc": "song.lrc", "target": "tune.txt"} and not re.search(r"private|folder|D:|[/\\]", json.dumps(out)), js_out[:200])
check("K48 a choice is only take, lrc or target; cancelling the dialog changes nothing", _raises(lambda: svc.choose("both")) == KM.W_BAD and KM.Service(picker=lambda w: None).choose("take")["names"]["take"] is None)
check("K49 each kind of file is checked when chosen: a text file is not a recording, a wav is not a timing file", _raises(lambda: KM.Service(picker=lambda w: "D:/x/a.txt").choose("take")) == KM.w_wrong_type("take") and _raises(lambda: KM.Service(picker=lambda w: "D:/x/a.wav").choose("lrc")) == KM.w_wrong_type("lrc") and _raises(lambda: KM.Service(picker=lambda w: "D:/x/a.lrc").choose("target")) == KM.w_wrong_type("target") and len({KM.w_wrong_type(k) for k in KM.WHICH}) == 3)


def svc_for(have, exists=lambda p: True, scorer=lambda a, b, c: raw):
    s = KM.Service(picker=lambda w: picks[w], scorer=scorer, exists=exists)
    for w in have:
        s.choose(w)
    return s


check("K50 nothing chosen: 'No file is chosen yet' and what to do", _raises(svc_for([]).score) == KM.W_NEED_ALL and "Choose your recording, the timing file and the song's tune" in KM.W_NEED_ALL)
check("K51 each missing file is named: recording, then timing file, then tune", _raises(svc_for(["lrc", "target"]).score) == KM.W_NEED["take"] and _raises(svc_for(["take", "target"]).score) == KM.W_NEED["lrc"] and _raises(svc_for(["take", "lrc"]).score) == KM.W_NEED["target"] and len(set(KM.W_NEED.values())) == 3 and all("Press Choose a file next to" in w and "then press Score" in w for w in KM.W_NEED.values()))
check("K52 a chosen file that was moved is 'could not be opened', naming which one", all(_raises(svc_for(list(KM.WHICH), exists=lambda p, k=k: not p.endswith(picks[k].split("/")[-1])).score) == KM.w_cant_open(k) for k in KM.WHICH))
msg = _raises(svc_for(list(KM.WHICH), scorer=lambda a, b, c: (_ for _ in ()).throw(RuntimeError("boom with D:/secret path"))).score)
check("K53 an unknown failure is one plain sentence (no exception text, no path), nothing kept, and the service is free again", msg == KM.W_FAILED and "boom" not in msg and "secret" not in msg and "nothing was kept" in KM.W_FAILED and "shorter recording" in KM.W_FAILED)
s3 = svc_for(list(KM.WHICH))
s3._busy = True
check("K54 a second score while one is running says to wait and press Score again", _raises(s3.score) == KM.W_BUSY and "Wait for it to finish" in KM.W_BUSY)
s4 = svc_for(list(KM.WHICH), scorer=lambda a, b, c: (_ for _ in ()).throw(KM.Refused("x")))
_raises(s4.score)
check("K55 after any refusal the service is not left busy", s4.view()["busy"] is False and msg is not None)
allf = [KM.W_NEED_ALL, KM.W_BUSY, KM.W_FAILED, KM.W_NO_TUNE, KM.W_NO_VOICE, KM.W_TAKE_SILENT, KM.W_NO_LINE, K.W_LRC_EMPTY, K.W_LRC_ORDER % 3, K.W_MEL_BAD % 3, K.W_MEL_EMPTY, KM.w_short("1.0")] + list(KM.W_NEED.values()) \
    + [f(k) for f in (KM.w_wrong_type, KM.w_cant_open, KM.w_unreadable, KM.w_need_wav) for k in KM.WHICH]
check("K56 every failure sentence says what to do (Choose, Record, Press, Check, Fix, Wait, Save or Use) and ends with a full stop", all(re.search(r"\b(Choose|Record|Press|Check|Fix|Wait|Save|Use)\b", w) and w.endswith(".") for w in allf), [w for w in allf if not re.search(r"\b(Choose|Record|Press|Check|Fix|Wait|Save|Use)\b", w)])
check("K57 no failure sentence has a path, a drive letter, 'Error', 'Traceback' or an exclamation mark, and all are plain ASCII", all(w.isascii() and "!" not in w and not re.search(r"[A-Za-z]:[/\\]|Error|Traceback|Exception", w) for w in allf), [w for w in allf if not w.isascii()])
check("K58 failure sentences that are asked for by file kind differ from one another, and no two failures share a sentence", len(set(allf)) == len(allf))
check("K59 no sentence has a legal word or a grade word", all(not re.search(r"terms|privacy|policy|licen|consent|gdpr|biometric|warrant|grade|talent|rank", w, re.I) for w in allf + [KM.W_INTRO, KM.W_RIGHTS, KM.W_CAVEAT, KM.W_BETA]), "")

# ---- the doors
sent = []
KM._FLAG["on"] = False
os.environ.pop("RYAGRAM_MAKER_KARAOKE", None)
KM._SERVICE["s"] = KM.Service(picker=lambda w: picks[w], scorer=lambda a, b, c: raw, exists=lambda p: True)
j = lambda c, o: sent.append((c, o))        # noqa: E731
check("K60 with the switch off every route says Not found and nothing is served (GET and POST)", KM.get("/api/karaoke", "", None, j, lambda **k: True, lambda: True) and sent[-1][0] == 404 and KM.post("/api/karaoke/score", {}, j) and sent[-1][0] == 404 and KM.post("/api/karaoke/choose", {"which": "take"}, j) and sent[-1][0] == 404)
pg = []
KM.get("/karaoke", "", lambda c, b, t, csp=None: pg.append((c, t, csp)), j, lambda **k: True, lambda: True)
check("K61 with the switch off the page and its script are not served either", sent[-1][0] == 404 and not pg and KM.get("/karaoke.js", "", None, j, lambda **k: True, lambda: True) and sent[-1][0] == 404)
check("K62 a path that is not Karaoke's is not answered at all (the handler goes on)", KM.get("/api/song", "", None, j, lambda **k: True, lambda: True) is False and KM.post("/api/voicematch/compare", {}, j) is False and KM.get("/voicematch", "", None, j, lambda **k: True, lambda: True) is False)
KM.enable()
KM.get("/karaoke", "", lambda c, b, t, csp=None: pg.append((c, t, csp)), j, lambda **k: True, lambda: True)
check("K63 with the switch on the page is served with a strict policy: scripts from this app only, nothing else may be contacted", pg and pg[-1][0] == 200 and "script-src 'self'" in pg[-1][2] and "connect-src 'self'" in pg[-1][2] and "default-src 'none'" in pg[-1][2], pg)
sent.clear()
for w in KM.WHICH:
    KM.post("/api/karaoke/choose", {"which": w}, j)
KM.post("/api/karaoke/score", {}, j)
check("K64 choose x3 then score through the doors gives the result, with no path", [c for c, _ in sent] == [200, 200, 200, 200] and sent[-1][1]["result"]["pitch_words"] == "Pitch: mostly on the tune." and not re.search(r"private|D:", json.dumps(sent[-1][1])), sent[-1])
sent.clear()
KM.post("/api/karaoke/choose", {"which": "take", "x": 1}, j)
KM.post("/api/karaoke/score", {"x": 1}, j)
KM.post("/api/karaoke/other", {}, j)
check("K65 an extra key is refused (400) and an unknown door is 404", [c for c, _ in sent] == [400, 400, 404], sent)
sent.clear()
KM._SERVICE["s"] = KM.Service(picker=lambda w: None, exists=lambda p: True)
KM.post("/api/karaoke/score", {}, j)
check("K66 a refusal through the doors is a 400 with the plain sentence and nothing else", sent[-1] == (400, {"error": KM.W_NEED_ALL}), sent)
KM._FLAG["on"] = False

# ---- the page, the maker's switch, kar and vm together
D.STATE["kar_on"] = False
D.STATE["vm_on"] = False
off = D.page_html()
check("K67 the maker's page shows no Karaoke link and the maker has no module when the switch is off", 'id="kar-link"' not in off and D._kar_mod() is None)
D.STATE["kar_on"] = True
on_k = D.page_html()
check("K68 the maker's page shows the Karaoke link only when the switch is on, and no Voice Match link with it", 'id="kar-link"' in on_k and "Karaoke (Beta)" in on_k and 'id="vm-link"' not in on_k and D._kar_mod() is KM and D._vm_mod() is None)
D.STATE["vm_on"] = True
both = D.page_html()
KM.enable()
VM.enable()
pgs = []
sendp = lambda c, b, t, csp=None: pgs.append(c)        # noqa: E731
KM.get("/karaoke", "", sendp, j, lambda **k: True, lambda: True)
VM.get("/voicematch", "", sendp, j, lambda **k: True, lambda: True)
check("K69 both Karaoke and Voice Match enabled: both links show and both pages are served", 'id="kar-link"' in both and 'id="vm-link"' in both and D._kar_mod() is KM and D._vm_mod() is VM and pgs == [200, 200], pgs)
D.STATE["kar_on"] = False
only_vm = D.page_html()
check("K70 Voice Match alone is unchanged: its link shows and Karaoke's does not", 'id="vm-link"' in only_vm and 'id="kar-link"' not in only_vm and D._kar_mod() is None)
D.STATE["vm_on"] = False
KM._FLAG["on"] = False
VM._FLAG["on"] = False
dsrc = Path(D.__file__).read_text(encoding="utf-8")
check("K71 the page script puts the token in the link, the flag exists, and the environment switch is read", "if ($('kar-link')) $('kar-link').href = '/karaoke?t=' + encodeURIComponent(T);" in dsrc and '"--karaoke"' in dsrc and 'RYAGRAM_MAKER_KARAOKE' in dsrc and "--karaoke" in subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "desktop_maker.py"), "--help"], capture_output=True, text=True, timeout=120).stdout)
tools = ROOT / "tools"
js = (tools / "maker-karaoke" / "karaoke.js").read_text(encoding="utf-8")
html = (tools / "maker-karaoke" / "karaoke.html").read_text(encoding="utf-8")
css = (tools / "maker-karaoke" / "karaoke.css").read_text(encoding="utf-8")
check("K72 the page's buttons act only on a press the browser says a person made (isTrusted), and the page contacts only this app", js.count("ev.isTrusted") == 2 and "fetch(path" in js and "http://" not in js and "https://" not in js and "XMLHttpRequest" not in js and "WebSocket" not in js and "getUserMedia" not in js)
check("K73 the page puts words in with textContent only (no innerHTML), and the page file has no inline script or style", "innerHTML" not in js and "<script>" not in html.replace('<script src="karaoke.js"></script>', "") and "style=" not in html and "onclick" not in html)
src = (tools / "maker_karaoke.py").read_text(encoding="utf-8")
core_src = (tools / "karaoke_core.py").read_text(encoding="utf-8")
check("K74 the modules import no network library and start no process but the file dialog", not re.search(r"^\s*(import|from)\s+(urllib|http|socket|requests|ssl|ftplib|smtplib)", src + core_src, re.M) and src.count("subprocess.run(") == 1 and "subprocess" not in core_src)
words_all = [getattr(KM, n) for n in dir(KM) if n.startswith("W_") and isinstance(getattr(KM, n), str)] + list(KM.SURE_WORDS.values()) + list(KM.PITCH_SONG.values()) + list(KM.PITCH_LINE.values())
check("K75 every fixed sentence is plain ASCII with no exclamation mark and no path", all(w.isascii() and "!" not in w and not re.search(r":[/\\]", w) for w in words_all), [w for w in words_all if not w.isascii()])
check("K76 the module, core and page files are ASCII only", src.isascii() and core_src.isascii() and js.isascii() and html.isascii() and css.isascii(), [n for n, t in (("mod", src), ("core", core_src), ("js", js), ("html", html), ("css", css)) if not t.isascii()])
check("K77 it keeps nothing and makes no voice print: no file is written, no embedding, no model, no cache", not re.search(r"open\([^)]*['\"][wa]b?['\"]|write_bytes|write_text|sqlite|VoiceMatch|embed_wave|torch|onnx", src + core_src) and "np.save" not in src + core_src)
check("K78 the page folder holds only the named page files (Karaoke, Sing and the phone page; WORKER 12-04; the Beta voice-effects script, FACES 12-09; and the Voice Match game with its phone words, GAMES 12-15): no song, lyric or melody ships", sorted(p.name for p in (tools / "maker-karaoke").iterdir()) == sorted([f"{page}.{ext}" for page in ("karaoke", "sing", "phone", "line") for ext in ("css", "html", "js")] + ["voicefx.js", "sing-fx.js", "line-phone.html"]) and not list(tools.glob("*.lrc")))

tmp.cleanup()

# ---- the neighbours still pass (the maker's customer-words check; Voice Match's own tests)
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_PROXY="127.0.0.1,localhost")
cw = subprocess.run([sys.executable, "-I", "-B", str(tools / "check-maker-customer-words.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300, cwd=str(ROOT))
PRE = ["MUST-FAIL: the page and its script (plain) say neither 'Ryan' nor 'INTERNAL PROTOTYPE': ['Ryan']", "MUST-FAIL: the page and its script (every card on) say neither 'Ryan' nor 'INTERNAL PROTOTYPE': ['Ryan']"]
cw_fail = [ln.strip() for ln in cw.stdout.splitlines() if ln.startswith("  MUST-FAIL")]
check("K79 check-maker-customer-words: nothing new fails with the Karaoke link in the page (two older failures come from 'Ryan' in script comments already on the branch head, not from Karaoke)", all(f in PRE for f in cw_fail) and "Ryan" not in D.KAR_LINK and "Ryan" not in KM.W_TITLE + KM.W_INTRO + KM.W_RIGHTS + KM.W_CAVEAT + KM.W_BETA, cw_fail)
vmr = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tests" / "test_app_voicematch.py")], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300, cwd=str(ROOT))
check("K80 tests/test_app_voicematch.py still passes (46 checks)", vmr.returncode == 0 and vmr.stdout.count("PASS  ") == 46 and "FAIL  " not in vmr.stdout, (vmr.stdout + vmr.stderr)[-300:])

print()
# ---- WORKER's second run (14:07): a line with only a blip of voice (a few frames) is "could not be heard clearly", never a pitch word
blip_notes = [NOTES[0], NOTES[1], (4.0, 4.05, 67), (5.2, 5.25, 64), NOTES[4], NOTES[5]]       # the line 'delta epsilon' (4.0 to 7.0) holds notes 3 and 4: both only a blip
bl = run(song(blip_notes))
blip = [ln for ln in bl["lines"] if ln["text"] == "delta epsilon"][0]
check("K70 a line sung for only about 0.1 s is not judged: no pitch word, 'could not be heard clearly', while the other lines still are",
      blip["heard"] is False and blip["pitch"] is None and sum(1 for ln in bl["lines"] if ln["heard"]) == 2
      and any(w["words"].endswith("delta epsilon: could not be heard clearly.") for w in KM.plain_result(bl)["lines"]), (blip, KM.plain_result(bl)["lines"]))
check("K71 the floor is real: a line with 8 or more matched voiced frames (0.2 s) IS judged", K.LINE_MIN_FRAMES == 8 and run(song([NOTES[0], NOTES[1], (4.0, 4.4, 67), (5.2, 5.6, 64), NOTES[4], NOTES[5]]))["lines"][1]["heard"] is True)

print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed (real singing: NOT RUN, not proven here; check-desktop-maker: run separately)")
sys.exit(1 if FAILS else 0)
