"""Voice Match (Beta, Ryan-only first), FACES 12-04: how alike two recordings sound, behind its own switch. Plain Python and a stand-in for the engine's voice model (the real model
file is NOT here: the real measurement is NOT PROVEN by this file). Every file name, number and sound below is invented.

    py -I -B tests/test_app_voicematch.py          (exit 0 = every check passed)
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import desktop_maker as D  # noqa: E402
import maker_voicematch as VM  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


SR = 16000


class StandIn:
    """Stands in for ryagram.voicematch: a 'voice' is the tone's frequency; the embedding is a 4-number vector made from it; f0 is that frequency."""
    SR = SR

    class VoiceMatch:
        def __init__(self, cache=None):
            self.closed = False

        def embed_wave(self, w):
            f = float(np.mean(w[:200])) if len(w) else 0.0
            return np.array([1.0 if f < 500 else 0.0, 1.0 if f >= 500 else 0.0, 0.1, 0.1])

        def close(self):
            self.closed = True

    @staticmethod
    def read_audio(path, a, b, stream):
        if path.endswith("bad.wav"):
            raise OSError("no")
        if path.endswith("missing.wav"):
            raise FileNotFoundError("gone")
        if path.endswith("empty.wav"):
            return np.zeros(0, dtype="float32")
        if path.endswith("silent.wav"):
            return np.zeros(int(12 * SR), dtype="float32")
        if path.endswith("mixed.wav"):
            return np.concatenate([np.full(int(6 * SR), 200.0, dtype="float32"), np.full(int(6 * SR), 900.0, dtype="float32")])
        n, hz = {"short.wav": (int(1.0 * SR), 200), "mine.wav": (int(12 * SR), 200), "same.wav": (int(12 * SR), 200), "other.wav": (int(12 * SR), 900), "tiny.wav": (int(20 * SR), 200)}.get(os.path.basename(path), (int(12 * SR), 200))
        return np.full(n, float(hz), dtype="float32")

    @staticmethod
    def f0_median(w):
        return float(w[0]) if len(w) else None


E = StandIn

# ---- the bands, how sure, the pitch gap and the weakest stretch, in plain words
base = {"similarity": 0.6, "dur_mine": 20.0, "dur_ref": 12.0, "f0_mine": 200.0, "f0_ref": 200.0, "windows": [(0, 4, 0.6), (4, 8, 0.6), (8, 12, 0.6)]}
r = VM.plain_result(base)
check("VM1 a score of 0.5 or more reads 'close', 0.25 to 0.5 'somewhat alike', below 0.25 'not much alike'", r["band"] == "close" and VM.plain_result({**base, "similarity": 0.4})["band"] == "some" and VM.plain_result({**base, "similarity": 0.1})["band"] == "not" and VM.plain_result({**base, "similarity": 0.5})["band"] == "close" and VM.plain_result({**base, "similarity": 0.25})["band"] == "some", r)
check("VM2 how sure follows the SHORTER recording: 8 s or more fairly sure, 4 s or more somewhat, shorter not very sure (the words say it could be off either way)", r["sure"] == "high" and VM.plain_result({**base, "dur_ref": 5.0})["sure"] == "mid" and VM.plain_result({**base, "dur_mine": 2.0})["sure"] == "low" and "off in either direction" in VM.SURE_WORDS["low"], r)
st = VM.plain_result({**base, "f0_mine": 400.0})["pitch_words"]
check("VM3 the pitch gap is said in whole semitones, higher or lower, and 'about the same height' under one semitone", "12 semitones higher" in st and "lower" in VM.plain_result({**base, "f0_mine": 100.0})["pitch_words"] and "same height" in VM.plain_result({**base, "f0_mine": 205.0})["pitch_words"] and "1 semitone " in VM.plain_result({**base, "f0_mine": 212.0})["pitch_words"] and VM.plain_result({**base, "f0_mine": None})["pitch_words"] is None, st)
wk = VM.plain_result({**base, "similarity": 0.5, "windows": [(0, 4, 0.55), (4, 8, 0.15), (8, 12, 0.55)]})["weak_words"]
check("VM4 the stretch that differs most is named by minutes and seconds only when it is clearly lower than the rest and there are at least three stretches", wk is not None and "0:04 to 0:08" in wk and VM.plain_result(base)["weak_words"] is None and VM.plain_result({**base, "windows": [(0, 4, 0.1), (4, 8, 0.5)]})["weak_words"] is None, wk)
check("VM5 every answer carries the one-sentence caveat (an estimate, cannot tell who is speaking, not a test of anyone) and the Beta line", r["caveat"] == VM.W_CAVEAT and "cannot tell who is speaking" in r["caveat"] and "not a test of anyone" in r["caveat"] and r["beta"] == VM.W_BETA, r)

# ---- the measurement with a stand-in model
res = VM.engine_score("D:/x/mine.wav", "D:/x/same.wav", engine=E)
check("VM6 two recordings of the same stand-in voice score about 1 and the pitch is equal", res["similarity"] > 0.99 and abs(res["f0_mine"] - res["f0_ref"]) < 1e-6 and res["dur_mine"] == 12.0 and len(res["windows"]) == 5, res)
res2 = VM.engine_score("D:/x/mine.wav", "D:/x/other.wav", engine=E)
check("VM7 a different stand-in voice scores lower than the same one", res2["similarity"] < res["similarity"] - 0.05, (res["similarity"], res2["similarity"]))


def _raises(fn):
    try:
        fn()
        return None
    except VM.Refused as e:
        return str(e)


sys.modules.pop("ryagram", None)
sys.modules["ryagram"] = None                                  # an import of ryagram.voicematch now fails the way a missing engine does
class NoModel(StandIn):
    class VoiceMatch(StandIn.VoiceMatch):
        def embed_wave(self, w):
            raise RuntimeError("model file missing")


check("VM10 a model file that is not there (the engine raises while embedding) is the same plain sentence", _raises(lambda: VM.engine_score("D:/x/mine.wav", "D:/x/same.wav", engine=NoModel)) == VM.W_NO_MODEL)

# ---- the service: two chosen files, paths never in an answer
picked = iter(["D:/private/folder/mine.wav", "D:/private/folder/same.wav"])
svc = VM.Service(picker=lambda: next(picked), scorer=lambda a, b: VM.engine_score(a, b, engine=E), exists=lambda p: True)
v0 = svc.view()
check("VM11 before anything is chosen both names are empty and the answer says so in words", v0["mine"] is None and v0["ref"] is None and v0["none_chosen"] == VM.W_NONE_CHOSEN and v0["rights"] == VM.W_RIGHTS)
svc.choose("mine")
v1 = svc.choose("ref")
check("VM13 after choosing, the view holds the file NAMES only, never a path", v1["mine"] == "mine.wav" and v1["ref"] == "same.wav" and "private" not in json.dumps(v1) and "folder" not in json.dumps(v1) and "D:" not in json.dumps(v1), v1)
out = svc.compare()
check("VM14 Compare answers with the plain-word result and still no path", out["result"]["band"] == "close" and "private" not in json.dumps(out) and "D:" not in json.dumps(out) and out["busy"] is False, out)
check("VM15 a choice is only 'mine' or 'ref'", _raises(lambda: svc.choose("both")) == VM.W_BAD)
check("VM16 cancelling the file dialog changes nothing", VM.Service(picker=lambda: None).choose("mine")["mine"] is None)
s2 = VM.Service(picker=lambda: "D:/x/mine.wav", scorer=lambda a, b: (_ for _ in ()).throw(RuntimeError("boom with D:/secret path")), exists=lambda p: True)
s2.choose("mine"); s2.choose("ref")
msg = _raises(s2.compare)
check("VM17 a failure inside the measurement is one plain sentence (no exception text, no path) and the service is free again", msg == VM.W_FAILED and "boom" not in msg and s2.view()["busy"] is False, msg)
s3 = VM.Service(picker=lambda: "D:/x/mine.wav", scorer=lambda a, b: None, exists=lambda p: True)
s3.choose("mine"); s3.choose("ref")
s3._busy = True
check("VM18 a second comparison while one is running is refused", _raises(s3.compare) == VM.W_BUSY)


# ---- every failure says what happened and what to do, one check per message (CC1 dispatch 3, 12-04)
def refused_with(a, b, engine=E):
    return _raises(lambda: VM.engine_score(a, b, engine=engine))


def service_for(mine, ref, picks, exists=lambda p: True):
    it = iter(picks)
    sv = VM.Service(picker=lambda: next(it), scorer=lambda a, b: VM.engine_score(a, b, engine=E), exists=exists)
    if mine:
        sv.choose("mine")
    if ref:
        sv.choose("ref")
    return sv


F = "D:/x/"
check("FM1 nothing chosen: 'Neither file is chosen yet', and what to do", _raises(VM.Service(picker=lambda: None, exists=lambda p: True).compare) == VM.W_NEED_BOTH and "Choose your recording and a reference clip" in VM.W_NEED_BOTH)
check("FM2 only your recording chosen: the reference clip is named as the missing one", _raises(service_for(True, False, [F + "mine.wav"]).compare) == VM.W_NEED_REF and "reference clip is not chosen" in VM.W_NEED_REF)
check("FM3 only the reference chosen: your recording is named as the missing one", _raises(service_for(False, True, [F + "same.wav"]).compare) == VM.W_NEED_MINE and "Your recording is not chosen" in VM.W_NEED_MINE)
check("FM4 a file that is not sound or video is refused at once, naming which one, and says which kinds work", _raises(lambda: VM.Service(picker=lambda: F + "notes.txt").choose("mine")) == VM.w_not_sound("mine") and _raises(lambda: VM.Service(picker=lambda: F + "notes.txt").choose("ref")) == VM.w_not_sound("ref") and "wav, mp3, m4a or mp4" in VM.w_not_sound("ref") and VM.w_not_sound("mine") != VM.w_not_sound("ref"))
check("FM5 a file that was moved or renamed after it was chosen: 'could not be opened', which one, choose it again", _raises(service_for(True, True, [F + "mine.wav", F + "same.wav"], exists=lambda p: p.endswith("same.wav")).compare) == VM.w_cant_open("mine") and _raises(service_for(True, True, [F + "mine.wav", F + "same.wav"], exists=lambda p: p.endswith("mine.wav")).compare) == VM.w_cant_open("ref") and refused_with(F + "missing.wav", F + "same.wav") == VM.w_cant_open("mine"))
check("FM6 a file that cannot be read as sound (damaged, no audio track), each of the two named", refused_with(F + "bad.wav", F + "same.wav") == VM.w_unreadable("mine") and refused_with(F + "mine.wav", F + "bad.wav") == VM.w_unreadable("ref") and refused_with(F + "empty.wav", F + "same.wav") == VM.w_unreadable("mine"))
check("FM7 a recording with no sound in it (silence), each of the two named", refused_with(F + "silent.wav", F + "same.wav") == VM.w_silent("mine") and refused_with(F + "mine.wav", F + "silent.wav") == VM.w_silent("ref"))
check("FM8 a clip that is too short says how long it is and how long it needs to be, each of the two named", refused_with(F + "short.wav", F + "same.wav") == VM.w_short("mine", 1.0) and "only 1.0 seconds" in VM.w_short("mine", 1.0) and "at least 1.5 seconds" in VM.w_short("mine", 1.0) and refused_with(F + "mine.wav", F + "short.wav") == VM.w_short("ref", 1.0))
check("FM9 no voice model: says it is not on this computer, that nothing is wrong with the recordings, and to add it", refused_with(F + "mine.wav", F + "same.wav", NoModel) == VM.W_NO_MODEL and "Nothing is wrong with your recordings" in VM.W_NO_MODEL and "Add the model file" in VM.W_NO_MODEL)
sys.modules["ryagram"] = None
check("FM10 no engine kit at all gives the same model sentence", _raises(lambda: VM.engine_score(F + "mine.wav", F + "same.wav")) == VM.W_NO_MODEL)
del sys.modules["ryagram"]
check("FM11 two voices in YOUR recording (the voice changes partway): says so and to use one speaker", refused_with(F + "mixed.wav", F + "same.wav") == VM.w_mixed("mine") and "only one person speaking" in VM.w_mixed("mine"))
check("FM12 two voices in the REFERENCE clip, named as the reference", refused_with(F + "mine.wav", F + "mixed.wav") == VM.w_mixed("ref") and VM.w_mixed("ref") != VM.w_mixed("mine"))
check("FM13 a clean one-voice recording is NOT called mixed, and fewer than 4 windows are never called mixed", refused_with(F + "mine.wav", F + "same.wav") is None and VM._mixed([np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])]) is False and VM._mixed([np.array([1.0, 0.0])] * 4 + [np.array([0.0, 1.0])] * 4) is True)
b2 = VM.Service(picker=lambda: F + "mine.wav", scorer=lambda a, b: None, exists=lambda p: True)
b2.choose("mine"); b2.choose("ref"); b2._busy = True
check("FM14 a comparison already running: says to wait and press Compare again", _raises(b2.compare) == VM.W_BUSY and "Wait for it to finish" in VM.W_BUSY)
check("FM15 an unknown failure inside the measurement: nothing kept, press Compare again, then try shorter clips; no exception text", msg == VM.W_FAILED and "Press Compare again" in VM.W_FAILED and "shorter clips" in VM.W_FAILED and "nothing was kept" in VM.W_FAILED)
allf = [VM.W_NEED_BOTH, VM.W_NEED_MINE, VM.W_NEED_REF, VM.W_NO_MODEL, VM.W_BUSY, VM.W_FAILED] + [f(w) for f in (VM.w_not_sound, VM.w_cant_open, VM.w_unreadable, VM.w_silent, VM.w_mixed) for w in ("mine", "ref")] + [VM.w_short(w, 1.0) for w in ("mine", "ref")]
check("FM16 every failure sentence says what to do (Choose, Use, Press, Add or Wait) and ends with a full stop", all(re.search(r"\b(Choose|Use|Press|Add|Wait)\b", w) and w.endswith(".") for w in allf), [w for w in allf if not re.search(r"\b(Choose|Use|Press|Add|Wait)\b", w)])
check("FM17 no failure sentence has a path, a drive letter, 'Error', 'Traceback' or an exclamation mark, and all are plain ASCII", all(w.isascii() and "!" not in w and not re.search(r"[A-Za-z]:[/\\]|Error|Traceback|Exception", w) for w in allf), allf[:2])
check("FM18 the sentences are all different from one another (a wrong one is never mistaken for another)", len(set(allf)) == len(allf))

# ---- the doors
sent = []
VM._FLAG["on"] = False
os.environ.pop("RYAGRAM_MAKER_VOICEMATCH", None)
VM._SERVICE["s"] = VM.Service(picker=lambda: "D:/x/mine.wav", scorer=lambda a, b: VM.engine_score(a, b, engine=E), exists=lambda p: True)
j = lambda c, o: sent.append((c, o))        # noqa: E731
check("VM19 with the switch off every route says Not found and nothing is served", VM.get("/api/voicematch", "", None, j, lambda **k: True, lambda: True) and sent[-1][0] == 404 and VM.post("/api/voicematch/compare", {}, j) and sent[-1][0] == 404)
check("VM20 a path that is not Voice Match's is not answered at all (the handler goes on)", VM.get("/api/song", "", None, j, lambda **k: True, lambda: True) is False and VM.post("/api/other", {}, j) is False)
VM.enable()
pages = []
send = lambda c, b, t, csp=None: pages.append((c, t, csp))        # noqa: E731
VM.get("/voicematch", "", send, j, lambda **k: True, lambda: True)
check("VM21 with the switch on the page is served with a strict policy: scripts from this app only, nothing else may be contacted", pages and pages[-1][0] == 200 and "script-src 'self'" in pages[-1][2] and "connect-src 'self'" in pages[-1][2] and "default-src 'none'" in pages[-1][2], pages)
sent.clear()
VM.post("/api/voicematch/choose", {"which": "mine"}, j)
VM.post("/api/voicematch/choose", {"which": "ref"}, j)
VM.post("/api/voicematch/compare", {}, j)
check("VM22 choose, choose, compare through the doors gives the result", [c for c, _ in sent] == [200, 200, 200] and sent[-1][1]["result"]["band"] == "close", sent)
sent.clear()
VM.post("/api/voicematch/choose", {"which": "mine", "x": 1}, j)
VM.post("/api/voicematch/compare", {"x": 1}, j)
VM.post("/api/voicematch/other", {}, j)
check("VM23 an extra key is refused (400) and an unknown door is 404", [c for c, _ in sent] == [400, 400, 404], sent)

# ---- the page and the maker's switch
D.STATE["vm_on"] = False
off = D.page_html()
D.STATE["vm_on"] = True
on = D.page_html()
D.STATE["vm_on"] = False
check("VM24 the maker's page shows the Voice Match link only when the switch is on", 'id="vm-link"' not in off and 'id="vm-link"' in on and "Voice Match (Beta)" in on)
check("VM25 the page script puts the token in the link", "if ($('vm-link')) $('vm-link').href = '/voicematch?t=' + encodeURIComponent(T);" in Path(D.__file__).read_text(encoding="utf-8"))
tools = Path(__file__).resolve().parent.parent / "tools"
js = (tools / "maker-voicematch" / "voicematch.js").read_text(encoding="utf-8")
html = (tools / "maker-voicematch" / "voicematch.html").read_text(encoding="utf-8")
check("VM26 the page's buttons act only on a press the browser says a person made (isTrusted), and the page contacts only this app", js.count("ev.isTrusted") == 3 and "fetch(path" in js and "http://" not in js and "https://" not in js and "XMLHttpRequest" not in js and "WebSocket" not in js)
check("VM27 the page puts words in with textContent only (no innerHTML), and the page file has no inline script or style", "innerHTML" not in js and "<script>" not in html.replace('<script src="voicematch.js"></script>', "") and "style=" not in html and "onclick" not in html)
src = (tools / "maker_voicematch.py").read_text(encoding="utf-8")
check("VM28 the module imports no network library and starts no process but the file dialog", not re.search(r"^\s*(import|from)\s+(urllib|http|socket|requests|ssl|ftplib|smtplib)", src, re.M) and src.count("subprocess.run(") == 1)
words = [getattr(VM, n) for n in dir(VM) if n.startswith("W_")] + list(VM.BAND_WORDS.values()) + list(VM.SURE_WORDS.values())
check("VM29 every sentence is plain ASCII, has no exclamation mark, no path and no legal word", all(w.isascii() and "!" not in w and not re.search(r"terms|privacy|policy|licen|consent|gdpr|biometric|warrant|:[/\\]", w, re.I) for w in words), [w for w in words if not w.isascii()])
check("VM30 the module and page files are ASCII only", src.isascii() and js.isascii() and html.isascii() and (tools / "maker-voicematch" / "voicematch.css").read_text(encoding="utf-8").isascii())
check("VM31 it keeps nothing: the engine is told a throw-away cache name and closed after every comparison", "voicematch-nocache" in src and "vm.close()" in src)

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed (the real model: NOT RUN, not proven here)")
sys.exit(1 if FAILS else 0)
