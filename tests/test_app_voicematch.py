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
            return np.array([1.0, f / 1000.0, 0.2, 0.1])

        def close(self):
            self.closed = True

    @staticmethod
    def read_audio(path, a, b, stream):
        if path.endswith("bad.wav"):
            raise OSError("no")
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
for nm, a, b, words in (("a clip under 1.5 s", "D:/x/short.wav", "D:/x/same.wav", VM.W_SHORT), ("an unreadable file", "D:/x/bad.wav", "D:/x/same.wav", VM.W_UNREADABLE)):
    try:
        VM.engine_score(a, b, engine=E)
        got = "no refusal"
    except VM.Refused as e:
        got = str(e)
    check("VM8 %s is refused in its own sentence" % nm, got == words, got)


def _raises(fn):
    try:
        fn()
        return None
    except VM.Refused as e:
        return str(e)


sys.modules.pop("ryagram", None)
sys.modules["ryagram"] = None                                  # an import of ryagram.voicematch now fails the way a missing engine does
check("VM9 no engine kit: one plain sentence about the model, nothing else is done", _raises(lambda: VM.engine_score("D:/x/mine.wav", "D:/x/same.wav")) == VM.W_NO_MODEL)
del sys.modules["ryagram"]


class NoModel(StandIn):
    class VoiceMatch(StandIn.VoiceMatch):
        def embed_wave(self, w):
            raise RuntimeError("model file missing")


check("VM10 a model file that is not there (the engine raises while embedding) is the same plain sentence", _raises(lambda: VM.engine_score("D:/x/mine.wav", "D:/x/same.wav", engine=NoModel)) == VM.W_NO_MODEL)

# ---- the service: two chosen files, paths never in an answer
picked = iter(["D:/private/folder/mine.wav", "D:/private/folder/same.wav"])
svc = VM.Service(picker=lambda: next(picked), scorer=lambda a, b: VM.engine_score(a, b, engine=E))
v0 = svc.view()
check("VM11 before anything is chosen both names are empty and the answer says so in words", v0["mine"] is None and v0["ref"] is None and v0["none_chosen"] == VM.W_NONE_CHOSEN and v0["rights"] == VM.W_RIGHTS)
check("VM12 Compare before both files are chosen is refused in words", _raises(svc.compare) == VM.W_NEED_BOTH)
svc.choose("mine")
v1 = svc.choose("ref")
check("VM13 after choosing, the view holds the file NAMES only, never a path", v1["mine"] == "mine.wav" and v1["ref"] == "same.wav" and "private" not in json.dumps(v1) and "folder" not in json.dumps(v1) and "D:" not in json.dumps(v1), v1)
out = svc.compare()
check("VM14 Compare answers with the plain-word result and still no path", out["result"]["band"] == "close" and "private" not in json.dumps(out) and "D:" not in json.dumps(out) and out["busy"] is False, out)
check("VM15 a choice is only 'mine' or 'ref'; a file that is not sound or video is refused", _raises(lambda: svc.choose("both")) == "Bad request." and _raises(lambda: VM.Service(picker=lambda: "D:/x/notes.txt").choose("mine")) == VM.W_UNREADABLE)
check("VM16 cancelling the file dialog changes nothing", VM.Service(picker=lambda: None).choose("mine")["mine"] is None)
s2 = VM.Service(picker=lambda: "D:/x/mine.wav", scorer=lambda a, b: (_ for _ in ()).throw(RuntimeError("boom with D:/secret path")))
s2.choose("mine"); s2.choose("ref")
msg = _raises(s2.compare)
check("VM17 a failure inside the measurement is one plain sentence (no exception text, no path) and the service is free again", msg == VM.W_FAILED and "boom" not in msg and s2.view()["busy"] is False, msg)
s3 = VM.Service(picker=lambda: "D:/x/mine.wav", scorer=lambda a, b: None)
s3.choose("mine"); s3.choose("ref")
s3._busy = True
check("VM18 a second comparison while one is running is refused", _raises(s3.compare) == VM.W_BUSY)

# ---- the doors
sent = []
VM._FLAG["on"] = False
os.environ.pop("RYAGRAM_MAKER_VOICEMATCH", None)
VM._SERVICE["s"] = VM.Service(picker=lambda: "D:/x/mine.wav", scorer=lambda a, b: VM.engine_score(a, b, engine=E))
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
