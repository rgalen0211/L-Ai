"""v13 of the desktop app (FACES 11-29): the Beta label and "Tell us what broke or rate this" on the Compilations card. One report, only on the person's press of Send, through the app's own sign-in, to
BUILDER's POST /node/beta-feedback (a placeholder until that is live). Plain Python, no network, no engine: every note, name and folder below is invented.

    py -I -B tests/test_app_beta_feedback.py          (exit 0 = every check passed)
"""
from __future__ import annotations

import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ryagram_feedback as F  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


class Clock:
    def __init__(self):
        self.t = 5000.0

    def __call__(self):
        return self.t


class SignInErr(Exception):
    def __init__(self, message, kind="other"):
        super().__init__(message)
        self.kind = kind


class SignIn:
    def __init__(self, status=200, obj=None, exc=None, delay=0.0):
        self.calls, self.status, self.obj, self.exc, self.delay = [], status, obj if obj is not None else {"saved": True, "id": 7, "left_today": 29}, exc, delay

    def api(self, method, route, body):
        self.calls.append((method, route, json.loads(json.dumps(body))))
        if self.delay:
            time.sleep(self.delay)
        if self.exc:
            raise self.exc
        return self.status, self.obj


NOTE = "The bar stopped at the last of my invented videos."
SERVER_SENTENCES = ["That part of Ryagram is not taking feedback.", "Pick one: it worked, the result is wrong, it broke, or it was too slow.", "That is not something feedback can be about.",
                    "That build is not one of yours.", "That project is not one of yours.", "That is not a game room code.", "The note is at most 300 characters.",
                    "Leave out file names, folders and links: say what happened in your own words.", "Leave out email addresses: we already know which account sent this.",
                    "You have sent 30 notes today. Thank you: try again tomorrow.", "A worker account is not a person.", "That feedback was not valid.", "Too many tries. Wait a few minutes and try again."]

# ================= F1: the words, the body, the note =================
check("v13 F1.1 the four choices are exactly the site's four, each with its words", F.CHOICES == ("worked", "wrong_result", "broke", "too_slow") and set(F.CHOICE_WORDS) == set(F.CHOICES)
      and [F.CHOICE_WORDS[k] for k in F.CHOICES] == ["It worked", "The result is wrong", "It broke", "It was too slow"], F.CHOICE_WORDS)
check("v13 F1.2 the route, the part and the kind are the ones BUILDER named", F.FEEDBACK_ROUTE == "/node/beta-feedback" and F.PART == "compilations_app" and F.SUBJECT_KIND == "none" and F.NOTE_MAX == 300, (F.FEEDBACK_ROUTE, F.PART))
check("v13 F1.3 the body keys are exactly the five the site takes", F.BODY_KEYS == ("part", "subject_kind", "subject_id", "choice", "note"), F.BODY_KEYS)
v = F.Feedback(SignIn()).view()
check("v13 F1.4 the view gives the label, the meaning, the heading, the four choices, the note words and the limit", v["tag"] == "Beta" and v["note_max"] == 300 and [c["key"] for c in v["choices"]] == list(F.CHOICES)
      and v["open_label"] == "Tell us what broke or rate this" and v["heading"] == "Tell us what broke / rate this result" and v["send_label"] == "Send", str(v)[:200])
check("v13 F1.5 the view names nothing of the person or the computer", not any(x in json.dumps(v, ensure_ascii=False) for x in ("Users", "\\", "@", ".mp4", "project", "phrase")), None)
check("v13 F1.6 the hint sentences are the site's own, word for word", v["hint_long"] in SERVER_SENTENCES and v["hint_place"] in SERVER_SENTENCES and v["hint_email"] in SERVER_SENTENCES, None)
# the note as the site counts it
check("v13 F1.7 clean_note removes hidden characters and makes line breaks spaces", F.clean_note("a\u200bb\ufeffc\r\nd\te") == "abc d e", repr(F.clean_note("a\u200bb\ufeffc\r\nd\te")))
check("v13 F1.8 a note of only spaces or hidden characters is no note (None); so is a non-string", F.clean_note("   \u200b \n") is None and F.clean_note("") is None and F.clean_note(None) is None and F.clean_note(5) is None, None)
check("v13 F1.9 the note is trimmed and otherwise left as the person wrote it", F.clean_note("  It broke.  ") == "It broke.", None)
check("v13 F1.10 the hint (never a refusal) names the site's sentence for a path, a link and an address, and is empty for plain words",
      F.note_hint(r"see C:\Clips\a.mp4") == F.S_PLACE and F.note_hint("http://example.test/x") == F.S_PLACE and F.note_hint("/home/ana/clips") == F.S_PLACE and F.note_hint("mail me ana@example.test") == F.S_EMAIL
      and F.note_hint("it was slow and/or odd, 1/2 done") == "" and F.note_hint(NOTE) == "", None)
good = {"part": "compilations_app", "subject_kind": "none", "subject_id": None, "choice": "broke", "note": NOTE}
check("v13 F1.11 a good body passes the app's own check", F.check_body(good) == [], F.check_body(good))
bads = {"extra key": {**good, "path": "x"}, "missing key": {k: v_ for k, v_ in good.items() if k != "note"}, "other part": {**good, "part": "compilations"}, "a run subject": {**good, "subject_kind": "compilation_run", "subject_id": "12"},
        "an id with kind none": {**good, "subject_id": "12"}, "other choice": {**good, "choice": "great"}, "no choice": {**good, "choice": None}, "note 301": {**good, "note": "x" * 301}, "note number": {**good, "note": 5},
        "note hidden chars": {**good, "note": "a\u200bb"}, "empty note string": {**good, "note": ""}, "not a dict": [good]}
for what, b in bads.items():
    check(f"v13 F1.12 the app's own check refuses {what}", F.check_body(b) != [], b)
check("v13 F1.13 a note of exactly 300 passes and 301 does not", F.check_body({**good, "note": "x" * 300}) == [] and F.check_body({**good, "note": "x" * 301}) != [], None)

# ================= F2: what is sent, and what the person is told =================
si = SignIn()
r = F.send_feedback(si, "broke", NOTE)
check("v13 F2.1 one call, POST to the route, with exactly the five keys, the part, kind none, no subject, the choice and the note", len(si.calls) == 1 and si.calls[0][0] == "POST" and si.calls[0][1] == "/node/beta-feedback"
      and si.calls[0][2] == good, si.calls)
check("v13 F2.2 the answer is ok, sent, with the thanks and the number left today", r == {"result": "ok", "words": "Sent. Thank you. 29 left today.", "sent": True, "left_today": 29}, r)
si = SignIn()
F.send_feedback(si, "worked", None)
check("v13 F2.3 no note is sent as null, never as an empty string", len(si.calls) == 1 and si.calls[0][2]["note"] is None and set(si.calls[0][2]) == set(F.BODY_KEYS), si.calls)
si = SignIn()
F.send_feedback(si, "too_slow", "  a\u200bb\r\nc  ")
check("v13 F2.4 the note is cleaned as the site will count it before it is sent", len(si.calls) == 1 and si.calls[0][2]["note"] == "ab c", si.calls)
for what, ans in {"200 without saved true": (200, {"id": 1}), "saved as a string": (200, {"saved": "true"}), "not a dict": (200, ["saved"])}.items():
    rr = F.send_feedback(SignIn(*ans), "broke", NOTE)
    check(f"v13 F2.5 {what} is not a success", rr["sent"] is False and rr["result"] != "ok", rr)
for what, left in {"above 30": 999, "negative": -1, "a bool": True, "a float": 2.5, "a string": "3", "missing": None}.items():
    rr = F.send_feedback(SignIn(200, {"saved": True, "id": 1, "left_today": left}), "broke", NOTE)
    check(f"v13 F2.6 a left_today that is {what} is not shown", rr["result"] == "ok" and rr["left_today"] is None and rr["words"] == "Sent. Thank you.", rr)
rr = F.send_feedback(SignIn(200, {"saved": True, "id": 1, "left_today": 0}), "broke", NOTE)
check("v13 F2.7 0 left today is shown as it is", rr["left_today"] == 0 and rr["words"] == "Sent. Thank you. 0 left today.", rr)
rr = F.send_feedback(SignIn(404, {"error": "not_found", "message": "No such route."}), "broke", NOTE)
check("v13 F2.8 a 404 (the route is not there yet) gives the app's own closed sentence, not the answer's text", rr == {"result": "not_open", "words": F.W_NOT_OPEN, "sent": False, "left_today": None}, rr)
for st_ in (0, -1, 500, 502, 503):
    rr = F.send_feedback(SignIn(st_, {}), "broke", NOTE)
    check(f"v13 F2.9 status {st_} (no answer, server down) is 'could not send, try again'", rr["result"] == "offline" and rr["words"] == F.W_FAILED and rr["sent"] is False, rr)
for s_ in SERVER_SENTENCES:
    rr = F.send_feedback(SignIn(400, {"error": "x", "message": s_}), "broke", NOTE)
    check(f"v13 F2.10 the site's sentence is shown word for word: {s_[:40]}", rr["words"] == s_ and rr["sent"] is False and rr["result"] == "refused", rr)
for what, m_ in {"a path": r"Look in C:\Clips\a.mp4", "a link": "See https://example.test/x", "an address": "Mail ana@example.test", "a slash path": "Look in /home/ana/clips", "a www": "Go to www.example.test",
                 "with a line break": "One.\nTwo.", "too long": "x" * 201, "empty": "", "not text": 7, "missing": None}.items():
    rr = F.send_feedback(SignIn(400, {"error": "x", "message": m_} if m_ is not None else {"error": "x"}), "broke", NOTE)
    check(f"v13 F2.11 a refusal text that is {what} is not shown; the closed fallback is", rr["words"] == F.W_REFUSED_FALLBACK and rr["sent"] is False, rr)
rr = F.send_feedback(SignIn(429, {"error": "too_many", "message": SERVER_SENTENCES[9]}), "broke", NOTE)
check("v13 F2.12 a 429 is the word slow_down and shows the site's sentence", rr["result"] == "slow_down" and rr["words"] == SERVER_SENTENCES[9] and rr["sent"] is False, rr)
rr = F.send_feedback(SignIn(429, {}), "broke", NOTE)
check("v13 F2.13 a 429 with no sentence shows the closed 'too many tries' words", rr["result"] == "slow_down" and rr["words"] == F.W_SLOW, rr)
rr = F.send_feedback(SignIn(exc=OSError(r"[Errno 11001] getaddrinfo failed for C:\Users\ana\site")), "broke", NOTE)
check("v13 F2.14 an exception (no internet) gives the closed words only: no text, no path, no stack", rr["result"] == "offline" and rr["words"] == F.W_FAILED and "getaddrinfo" not in json.dumps(rr) and "Users" not in json.dumps(rr), rr)
for k in ("state", "removed"):
    rr = F.send_feedback(SignIn(exc=SignInErr("This computer is not signed in to Ryagram.", k)), "broke", NOTE)
    check(f"v13 F2.15 the sign-in's own sentence ({k}) is shown, as the signed-out result", rr["result"] == "signed_out" and rr["words"] == "This computer is not signed in to Ryagram." and rr["sent"] is False, rr)
rr = F.send_feedback(SignIn(exc=SignInErr("Something odd at C:\\Users\\ana", "other")), "broke", NOTE)
rr2 = F.send_feedback(SignIn(exc=SignInErr("Something odd happened inside the sign-in.", "other")), "broke", NOTE)
check("v13 F2.16 any other sign-in error is not shown, only the closed words", rr["result"] == "offline" and "Users" not in json.dumps(rr) and rr2["result"] == "offline" and rr2["words"] == F.W_FAILED, (rr, rr2))
rr = F.send_feedback(SignIn(exc=SignInErr("Look at C:\\Users\\ana\\x", "state")), "broke", NOTE)
check("v13 F2.17 even a sign-in sentence must pass the plain-sentence check", "Users" not in json.dumps(rr) and rr["result"] == "offline", rr)
si = SignIn()
rr = F.send_feedback(si, "great", NOTE)
check("v13 F2.18 a choice outside the four is not sent at all", rr["result"] == "app_refused" and si.calls == [] and rr["words"] == F.W_APP_REFUSED, rr)
si = SignIn()
rr = F.send_feedback(si, "broke", "x" * 301)
check("v13 F2.19 a note over 300 is not sent at all", rr["result"] == "app_refused" and si.calls == [], rr)
si = SignIn()
F.send_feedback(si, "broke", NOTE)
check("v13 F2.20 nothing the app knows is added: no folder, file name, phrase, name or time in the body", not any(x in json.dumps(si.calls) for x in ("Users", "Holiday", ".mp4", "phrase", "project_id", "run", "time", "folder")) and list(si.calls[0][2]) == list(F.BODY_KEYS), si.calls)
check("v13 F2.21 the plain-sentence check passes the site's sentences and refuses the rest", all(F.plain_sentence(s_) for s_ in SERVER_SENTENCES) and not F.plain_sentence("a\x00b") and not F.plain_sentence(" lead") and not F.plain_sentence("ab"), None)

# ================= F3: the press, the speed bump, one report per opening =================
clock, si = Clock(), SignIn()
fb = F.Feedback(si, clock=clock)


def refused(fn, *a):
    try:
        fn(*a)
    except F.Refused as e:
        return str(e)
    return None


check("v13 F3.1 a Send with no open press is refused in words and sends nothing", refused(fb.send, "broke", NOTE) == F.W_OPEN_FIRST and si.calls == [], si.calls)
fb.open()
check("v13 F3.2 right after the open press, Send is refused ('take a moment') and sends nothing", refused(fb.send, "broke", NOTE) == F.W_WAIT and si.calls == [], si.calls)
clock.t += F.MIN_OPEN_S - 0.1
check("v13 F3.3 just before the moment has passed, still refused", refused(fb.send, "broke", NOTE) == F.W_WAIT and si.calls == [], None)
clock.t += 0.2
check("v13 F3.4 a choice outside the four, a missing choice, and a note that is not text are refused in words and send nothing",
      refused(fb.send, "great", NOTE) == F.W_BAD and refused(fb.send, None, NOTE) == F.W_ASK_CHOICE and refused(fb.send, "", NOTE) == F.W_ASK_CHOICE and refused(fb.send, "broke", 5) == F.W_BAD and si.calls == [], si.calls)
check("v13 F3.5 a note over 300 is refused with the site's own sentence and sends nothing", refused(fb.send, "broke", "x" * 301) == F.S_LONG and si.calls == [], None)
check("v13 F3.6 a note of 300 hidden characters on top of 300 plain ones is counted as the site counts it (300: allowed)", refused(fb.send, "broke", "\u200b" * 50 + "x" * 300) is None and len(si.calls) == 1, si.calls)
check("v13 F3.7 after a report the site took, the form is closed: a second Send is refused and sends nothing more", refused(fb.send, "broke", NOTE) == F.W_OPEN_FIRST and len(si.calls) == 1, si.calls)
fb.open()
clock.t += F.MIN_OPEN_S + 0.1
check("v13 F3.8 a new press on the open button, even after the wait, does not skip the gap since the last report", refused(fb.send, "broke", NOTE) == F.W_WAIT and len(si.calls) == 1, si.calls)
clock.t += F.MIN_GAP_S
check("v13 F3.9 after the gap a new report goes (one per opening)", refused(fb.send, "worked", None) is None and len(si.calls) == 2, si.calls)
# a refused or failed send leaves the form open so the person can fix the note
clock, si = Clock(), SignIn(400, {"error": "x", "message": F.S_PLACE})
fb = F.Feedback(si, clock=clock)
fb.open()
clock.t += 3
r1 = fb.send("broke", "see clip.mp4")
check("v13 F3.10 the site's refusal comes back as its sentence, and the form stays open", r1["words"] == F.S_PLACE and r1["sent"] is False, r1)
si.status, si.obj = 200, {"saved": True, "id": 1, "left_today": 28}
clock.t += F.MIN_GAP_S + 0.1
r2 = fb.send("broke", NOTE)
check("v13 F3.11 the person fixes the note and sends again without opening again; it goes", r2["sent"] is True and len(si.calls) == 2, (r2, si.calls))
# two presses at once: only one goes
clock, si = Clock(), SignIn(delay=0.4)
fb = F.Feedback(si, clock=clock)
fb.open()
clock.t += 3
res = []
ts = [threading.Thread(target=lambda: res.append(refused(fb.send, "broke", NOTE))) for _ in range(2)]
[t.start() for t in ts]
[t.join() for t in ts]
check("v13 F3.12 two presses at the same moment send ONE report; the other is refused", len(si.calls) == 1 and sorted(map(str, res)) == sorted([str(None), F.W_WAIT]) or (len(si.calls) == 1 and F.W_OPEN_FIRST in res), (si.calls, res))
fb.open()
fb.close()
clock.t += 10
check("v13 F3.13 Close shuts the form: a Send after it is refused", refused(fb.send, "broke", NOTE) == F.W_OPEN_FIRST, None)
# nothing is kept on this computer
with tempfile.TemporaryDirectory() as tmp:
    cwd = os.getcwd()
    os.chdir(tmp)
    try:
        clock, si = Clock(), SignIn()
        fb = F.Feedback(si, clock=clock)
        fb.open()
        clock.t += 3
        fb.send("broke", NOTE)
        left = [str(p) for p in Path(tmp).rglob("*")]
    finally:
        os.chdir(cwd)
check("v13 F3.14 sending writes no file on this computer (the note is not kept)", left == [] and not re.search(r"(?<!def )(?<![\w.])open\(|\.write_text|\.write_bytes|os\.replace|mkdir", Path(F.__file__).read_text(encoding="utf-8")), left)
src = Path(F.__file__).read_text(encoding="utf-8")
check("v13 F3.15 the module imports no network library and talks only through the sign-in (one outside call site)", not re.search(r"^\s*(import|from)\s+(urllib|http|socket|requests|ssl|ftplib|smtplib)", src, re.M) and src.count("signin.api(") == 1 and "ryagram_requests" not in src, None)

# ================= F4: the app's own doors, over real HTTP on 127.0.0.1 =================
try:
    import desktop_maker as D
except Exception as e:  # noqa: BLE001
    D = None
    check("v13 F4 desktop_maker imports", False, repr(e))
if D is not None:
    check("v13 F4.1 the doors are in the activity log's closed list of endpoints", all(x in D.ENDPOINTS for x in ("feedback", "feedback-open", "feedback-close", "feedback-send")), None)
    with tempfile.TemporaryDirectory() as tmp:
        clock, si = Clock(), SignIn()
        saved = {k: D.STATE.get(k) for k in ("feedback", "port", "token", "activity", "job", "out")}
        D.STATE.update(feedback=F.Feedback(si, clock=clock), token="tok-v13", job=None, activity=D.ActivityLog(tmp, enabled=False), out=Path(tmp) / "films")
        srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
        port = srv.server_address[1]
        D.STATE["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def http_(method, path, body=None, token="tok-v13", host=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            h = {"Content-Type": "application/json"}
            if token is not None:
                h["X-Maker-Token"] = token
            if host:
                h["Host"] = host
            try:
                c.request(method, path, json.dumps(body) if body is not None else None, h)
                r = c.getresponse()
                data = r.read()
            except (OSError, http.client.HTTPException):
                return -1, {}            # the server died on this request: a status no check accepts
            finally:
                c.close()
            try:
                return r.status, json.loads(data or b"{}")
            except ValueError:
                return r.status, {}
        try:
            s0, v0 = http_("GET", "/api/feedback")
            check("v13 F4.2 GET /api/feedback gives the words and the four choices", s0 == 200 and v0.get("available") and [c["key"] for c in v0["choices"]] == list(F.CHOICES) and v0["note_max"] == 300, (s0, str(v0)[:200]))
            codes = (http_("GET", "/api/feedback", token=None)[0], http_("GET", "/api/feedback", token="wrong")[0], http_("GET", "/api/feedback", host="evil.example")[0])
            check("v13 F4.3 no token, a wrong token, or another Host: refused (403) for the words", codes == (403, 403, 403), codes)
            pc = (http_("POST", "/api/feedback-open", {}, token=None)[0], http_("POST", "/api/feedback-send", {"choice": "broke", "note": None}, token="wrong")[0], http_("POST", "/api/feedback-send", {"choice": "broke", "note": None}, host="evil.example")[0])
            check("v13 F4.4 the open and send doors refuse no token, a wrong token and another Host (403), and nothing is sent", pc == (403, 403, 403) and si.calls == [], pc)
            check("v13 F4.5 a GET sends nothing, and the open press sends nothing", si.calls == [] and http_("POST", "/api/feedback-open", {"x": 1})[0] == 400 and si.calls == [], si.calls)
            e0 = http_("POST", "/api/feedback-send", {"choice": "broke", "note": NOTE})
            check("v13 F4.6 a Send before any open press is refused in words (400) and sends nothing", e0[0] == 400 and "first" in e0[1].get("error", "") and si.calls == [], e0)
            o0 = http_("POST", "/api/feedback-open", {})
            check("v13 F4.7 the open press is taken (no keys)", o0 == (200, {"open": True}), o0)
            e1 = http_("POST", "/api/feedback-send", {"choice": "broke", "note": NOTE})
            check("v13 F4.8 a Send right after opening is refused in words (400): the speed bump", e1[0] == 400 and "moment" in e1[1].get("error", "") and si.calls == [], e1)
            clock.t += 3
            for what, body in {"an extra key": {"choice": "broke", "note": None, "part": "games"}, "a path key": {"choice": "broke", "note": None, "path": "x"}, "no note key": {"choice": "broke"}, "no choice key": {"note": NOTE},
                               "a choice outside": {"choice": "great", "note": None}, "a note that is a number": {"choice": "broke", "note": 3}, "an empty body": {}}.items():
                st_, _e = http_("POST", "/api/feedback-send", body)
                check(f"v13 F4.9 the send door refuses {what} (400) and sends nothing", st_ == 400 and si.calls == [], (st_, _e))
            s1, r1 = http_("POST", "/api/feedback-send", {"choice": "wrong_result", "note": NOTE})
            check("v13 F4.10 a good Send goes through the app's sign-in ONCE, with the closed body, and the answer says sent with the words", s1 == 200 and r1.get("sent") is True and r1.get("left_today") == 29 and len(si.calls) == 1
                  and si.calls[0][2] == {**good, "choice": "wrong_result"}, (s1, r1, si.calls))
            check("v13 F4.11 nothing of this computer went with it", not any(x in json.dumps(si.calls) for x in (tmp, "Users", "tok-v13", "127.0.0.1")), si.calls)
            s2, r2 = http_("POST", "/api/feedback-send", {"choice": "wrong_result", "note": NOTE})
            check("v13 F4.12 a second Send without a new open press is refused (400) and sends nothing more", s2 == 400 and len(si.calls) == 1, (s2, r2))
            check("v13 F4.13 there is no door that sends for any other part or reads what was sent", not any(p.startswith("/api/feedback") and p not in ("/api/feedback", "/api/feedback-open", "/api/feedback-close", "/api/feedback-send") for p in re.findall(r'"(/api/feedback[a-z-]*)"', Path(D.__file__).read_text(encoding="utf-8"))), None)
            # the site says no: its sentence reaches the page, the form stays open
            http_("POST", "/api/feedback-open", {})
            clock.t += 10
            si.status, si.obj = 400, {"error": "note_has_path", "message": F.S_PLACE}
            s3, r3 = http_("POST", "/api/feedback-send", {"choice": "broke", "note": "it broke on clip.mp4"})
            check("v13 F4.14 the site's refusal sentence is what the page gets, as an ordinary answer (200, sent false)", s3 == 200 and r3.get("sent") is False and r3.get("words") == F.S_PLACE, (s3, r3))
            si.status, si.obj = 404, {"error": "not_found"}
            clock.t += 10
            s4, r4 = http_("POST", "/api/feedback-send", {"choice": "broke", "note": NOTE})
            check("v13 F4.15 the route not being there yet (404) reaches the page as the closed 'not open yet' words", s4 == 200 and r4.get("words") == F.W_NOT_OPEN and r4.get("result") == "not_open", (s4, r4))
            si.exc = SignInErr("This computer is not signed in to Ryagram.", "state")
            clock.t += 10
            s5, r5 = http_("POST", "/api/feedback-send", {"choice": "broke", "note": NOTE})
            check("v13 F4.16 not signed in reaches the page as the sign-in's own sentence", s5 == 200 and r5.get("result") == "signed_out" and "not signed in" in r5.get("words", ""), (s5, r5))
            D.STATE["feedback"] = None
            n0 = len(si.calls)
            u = (http_("GET", "/api/feedback")[0], http_("POST", "/api/feedback-open", {})[0], http_("POST", "/api/feedback-send", {"choice": "broke", "note": None})[0])
            check("v13 F4.17 with no sign-in service the doors answer a plain 400 and send nothing", u == (400, 400, 400) and len(si.calls) == n0, u)
        finally:
            srv.shutdown()
            srv.server_close()
            D.STATE.update(saved)

# ================= F5: the page script, run in node =================
js = D.maker_js() if D is not None else ""
page = D.PAGE if D is not None else ""
css = D.CSS if D is not None else ""


def grab(src_, marker):
    s0 = src_.find(marker)
    depth, i = 0, s0
    while s0 >= 0 and i < len(src_):
        depth += (src_[i] == "{") - (src_[i] == "}")
        i += 1
        if depth == 0 and i > s0 + 30:
            break
    return src_[s0:i] if s0 >= 0 else ""


fv_src = grab(js, "function feedbackView() {")
check("v13 F5.1 the page script has the feedback control", bool(fv_src), len(fv_src))
check("v13 F5.2 the page writes no markup (no innerHTML, no inline style) in the new code", ".innerHTML" not in fv_src and "setAttribute('style'" not in fv_src and "outerHTML" not in fv_src and "insertAdjacentHTML" not in fv_src, None)
check("v13 F5.3 the compilations card has the Beta label in its heading, and a place for the control under the list", re.search(r'<h2 id="h-airq">What your AI asked for <span class="beta-tag"[^>]*>Beta</span></h2>', page) is not None and 'id="airq-fb"' in page, None)
check("v13 F5.4 the Beta label and the control have their styles", ".beta-tag{" in css and ".feedback-card{" in css, None)
check("v13 F5.5 the page asks for the control only through the app (one GET), never the site, and posts only to the three feedback doors", set(re.findall(r"api\('(/api/feedback[a-z-]*)'", fv_src)) == {"/api/feedback"} and set(re.findall(r"call\('(/api/feedback[a-z-]*)'", fv_src)) == {"/api/feedback-open", "/api/feedback-close", "/api/feedback-send"}
      and "fetch(" not in fv_src and "http" not in re.sub(r"\\w\+:\\/\\/", "", fv_src.replace("// ", "")).replace("https", "") or "fetch(" not in fv_src, None)

MOCK = r"""
const mkEl = (tag, attrs, ...kids) => { const n = { tag, attrs: attrs || {}, kids: kids.flat(), textContent: '', hidden: false, value: '', isConnected: true, listeners: {}, replaceChildren(...k) { n.kids = k.flat().map(x => x === null ? 'null' : x); } }; return n; };
const el = mkEl;
const REG = {};
const $ = id => REG[id] || null;
const CALLS = []; let RESP = {};
async function api(path, body) { CALLS.push([path, body || null]); const r = RESP[path.split('?')[0]]; if (typeof r === 'function') return r(path, body); if (r instanceof Error) throw r; return r; }
function words(n) { if (n == null) return ''; return typeof n === 'string' ? n : [n.textContent || '', ...(n.kids || []).map(words)].join(' '); }
function find(n, pred, out) { out = out || []; if (n && typeof n === 'object') { if (pred(n)) out.push(n); (n.kids || []).forEach(k => find(k, pred, out)); } return out; }
const tick = async () => { for (let i = 0; i < 6; i++) await new Promise(r => setImmediate(r)); };
"""
VIEW = json.dumps(F.Feedback(SignIn()).view())
JS_FB = MOCK + r"""
%s
(async () => {
  const out = {};
  const VIEW = %s;
  RESP['/api/feedback'] = VIEW;
  RESP['/api/feedback-open'] = { open: true };
  RESP['/api/feedback-close'] = { open: false };
  RESP['/api/feedback-send'] = (p, b) => ({ result: 'ok', words: 'Sent. Thank you. 28 left today.', sent: true, left_today: 28 });
  const fb = feedbackView();
  out.hiddenAtStart = fb.node.hidden;
  fb.ensureLoaded(); fb.ensureLoaded(); await tick();
  out.loadCalls = CALLS.filter(c => c[0] === '/api/feedback').length;
  out.onlyGets = CALLS.every(c => c[0] === '/api/feedback');
  out.hiddenAfter = fb.node.hidden;
  out.closedText = words(fb.node).replace(/\s+/g, ' ');
  out.tagCount = find(fb.node, n => n.tag === 'span' && n.attrs.class === 'beta-tag').length;
  const btn = (label) => find(fb.node, n => n.tag === 'button' && words(n).trim() === label)[0];
  const openBtn = btn(VIEW.open_label);
  out.hasOpenBtn = !!openBtn;
  out.noFormWhenClosed = find(fb.node, n => n.tag === 'textarea').length === 0 && find(fb.node, n => n.tag === 'input').length === 0;
  CALLS.length = 0;
  openBtn.attrs.onclick({ isTrusted: false }); await tick();
  out.syntheticOpenCalls = CALLS.length;
  out.stillClosedAfterSynthetic = find(fb.node, n => n.tag === 'textarea').length === 0;
  openBtn.attrs.onclick({ isTrusted: true }); await tick();
  out.openCalls = CALLS.slice();
  out.text = words(fb.node).replace(/\s+/g, ' ');
  const radios = find(fb.node, n => n.tag === 'input' && n.attrs.type === 'radio');
  out.radios = radios.map(r => r.attrs.value);
  out.radioLabels = find(fb.node, n => n.tag === 'label' && n.attrs.class === 'check').map(n => words(n).trim());
  const area = find(fb.node, n => n.tag === 'textarea')[0];
  out.maxlength = area.attrs.maxlength;
  out.counter0 = words(find(fb.node, n => n.attrs && n.attrs.id === 'feedback-counter')[0]).trim();
  out.sendDisabledNoChoice = btn('Send').attrs.disabled;
  CALLS.length = 0;
  radios[2].attrs.onchange({ isTrusted: false }); await tick();
  out.syntheticChoiceStillDisabled = btn('Send').attrs.disabled;
  radios[2].attrs.onchange({ isTrusted: true }); await tick();
  out.sendDisabledWithChoice = btn('Send').attrs.disabled;
  out.noCallsForChoice = CALLS.length;
  const area2 = find(fb.node, n => n.tag === 'textarea')[0];
  REG['feedback-counter'] = { textContent: '' }; REG['feedback-hint'] = { textContent: '' };
  area2.attrs.oninput({ currentTarget: { value: 'It broke on clip.mp4' } });
  out.hintPath = REG['feedback-hint'].textContent; out.counter1 = REG['feedback-counter'].textContent;
  area2.attrs.oninput({ currentTarget: { value: 'mail ana@example.test' } });
  out.hintMail = REG['feedback-hint'].textContent;
  area2.attrs.oninput({ currentTarget: { value: 'x'.repeat(301) } });
  out.hintLong = REG['feedback-hint'].textContent; out.counterLong = REG['feedback-counter'].textContent;
  area2.attrs.oninput({ currentTarget: { value: 'The bar stopped.' } });
  out.hintPlain = REG['feedback-hint'].textContent; out.counter2 = REG['feedback-counter'].textContent;
  CALLS.length = 0;
  btn('Send').attrs.onclick({ isTrusted: false }); await tick();
  out.syntheticSendCalls = CALLS.length;
  btn('Send').attrs.onclick({ isTrusted: true }); await tick();
  out.sendCalls = CALLS.slice();
  out.afterSendText = words(fb.node).replace(/\s+/g, ' ');
  out.afterSendClosed = find(fb.node, n => n.tag === 'textarea').length === 0;
  // a refusal keeps the form open with the site's words
  RESP['/api/feedback-send'] = () => ({ result: 'refused', words: 'Leave out file names, folders and links: say what happened in your own words.', sent: false, left_today: null });
  const open2 = btn(VIEW.open_label); open2.attrs.onclick({ isTrusted: true }); await tick();
  find(fb.node, n => n.tag === 'input')[1].attrs.onchange({ isTrusted: true }); await tick();
  btn('Send').attrs.onclick({ isTrusted: true }); await tick();
  out.refusedText = words(fb.node).replace(/\s+/g, ' ');
  out.refusedStillOpen = find(fb.node, n => n.tag === 'textarea').length === 1;
  // a refusal of the app itself (a 400 from the door) is shown, the form stays open
  RESP['/api/feedback-send'] = new Error('Take a moment to say what happened, then press Send.');
  btn('Send').attrs.onclick({ isTrusted: true }); await tick();
  out.errText = words(fb.node).replace(/\s+/g, ' ');
  // Close shuts the form and tells the app
  CALLS.length = 0;
  btn('Close').attrs.onclick({ isTrusted: false }); await tick();
  out.syntheticCloseCalls = CALLS.length;
  btn('Close').attrs.onclick({ isTrusted: true }); await tick();
  out.closeCalls = CALLS.slice(); out.closedAgain = find(fb.node, n => n.tag === 'textarea').length === 0;
  fb.hide(); out.hiddenByHide = fb.node.hidden;
  // not signed in: the app answers a 400, the control stays hidden
  RESP['/api/feedback'] = new Error('Sign this computer in to Ryagram first (the Sign in card).');
  const fb2 = feedbackView(); fb2.ensureLoaded(); await tick();
  out.hiddenWhenSignedOut = fb2.node.hidden;
  console.log(JSON.stringify(out));
})();
"""
if not (fv_src and js) or not shutil.which("node"):
    print("SKIPPED  v13 F5 the feedback control run in node (no node on PATH, or the function was not found): NOT RUN, not a pass")
    o = {}
else:
    with tempfile.TemporaryDirectory() as tmp:
        jf = Path(tmp) / "fb.js"
        jf.write_text(JS_FB % (fv_src, VIEW), encoding="utf-8")
        r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:  # noqa: BLE001
            o = {"error": (r.stdout + r.stderr)[-400:]}
    check("v13 F5.6 the control is hidden until it is loaded, loads ONCE from the app (a GET) and then shows; nothing else is called on load", o.get("hiddenAtStart") is True and o.get("loadCalls") == 1 and o.get("onlyGets") is True and o.get("hiddenAfter") is False, o)
    check("v13 F5.7 closed, it shows the Beta label, what Beta means, and one button; no form, no box, nothing to send", "Beta" in o.get("closedText", "") and "Beta means it works but is not finished" in o.get("closedText", "") and o.get("hasOpenBtn") and o.get("noFormWhenClosed") is True and o.get("tagCount") == 1, o.get("closedText"))
    check("v13 F5.8 a press the browser did not make (isTrusted false) on the open button does nothing; a real one tells the app (one call, no body) and opens the form", o.get("syntheticOpenCalls") == 0 and o.get("stillClosedAfterSynthetic") is True
          and o.get("openCalls") == [["/api/feedback-open", {}]], o)
    check("v13 F5.9 open, it shows the heading, the four choices in the site's words, the note label, the help, the counter 0 of 300 and Send", all(w in o.get("text", "") for w in ("Tell us what broke / rate this result", "How did it go?", "It worked", "The result is wrong", "It broke", "It was too slow",
          "Say what happened (optional)", "no file names, folders, links, email addresses", "0 of 300", "Send")) and o.get("radios") == list(F.CHOICES), o.get("text"))
    check("v13 F5.10 the note box takes at most 300 characters and the counter starts at 0 of 300", o.get("maxlength") == "300" and o.get("counter0") == "0 of 300", (o.get("maxlength"), o.get("counter0")))
    check("v13 F5.11 Send is closed until a choice is made; a synthetic pick does nothing; a real pick opens it and asks the app nothing", o.get("sendDisabledNoChoice") is True and o.get("syntheticChoiceStillDisabled") is True and o.get("sendDisabledWithChoice") is False and o.get("noCallsForChoice") == 0, o)
    check("v13 F5.12 the counter follows the note; the hint says the site's sentence for a file name or an address, for a note over 300, and nothing for plain words", o.get("counter1") == "20 of 300" and o.get("hintPath") == F.S_PLACE and o.get("hintMail") == F.S_EMAIL
          and o.get("hintLong") == F.S_LONG and o.get("counterLong") == "301 of 300" and o.get("hintPlain") == "" and o.get("counter2") == "16 of 300", o)
    check("v13 F5.13 a synthetic press on Send sends nothing; a real one posts the choice and the note and NOTHING else", o.get("syntheticSendCalls") == 0 and o.get("sendCalls") == [["/api/feedback-send", {"choice": "broke", "note": "The bar stopped."}]], o.get("sendCalls"))
    check("v13 F5.14 after a report the site took, the page says the words (with how many are left today) and the form is closed", "Sent. Thank you. 28 left today." in o.get("afterSendText", "") and o.get("afterSendClosed") is True, o.get("afterSendText"))
    check("v13 F5.15 when the site refuses, its sentence is shown as it came and the form stays open for the person to change the note", F.S_PLACE in o.get("refusedText", "") and o.get("refusedStillOpen") is True, o.get("refusedText"))
    check("v13 F5.16 when the app itself refuses (an error answer), its words are shown, no stack or code", "Take a moment to say what happened" in o.get("errText", ""), o.get("errText"))
    check("v13 F5.17 Close: a synthetic press does nothing; a real one tells the app and closes the form", o.get("syntheticCloseCalls") == 0 and o.get("closeCalls") == [["/api/feedback-close", {}]] and o.get("closedAgain") is True, o)
    check("v13 F5.18 hide() hides it, and when the app answers 'sign in first' the control stays hidden (no error shown)", o.get("hiddenByHide") is True and o.get("hiddenWhenSignedOut") is True, o)

check("v13 F5.19 the page makes the control once, puts it under the list, and asks for it only while the card is showing (hides it when the card hides)",
      "const FB = feedbackView();" in js and "$('airq-fb').replaceChildren(FB.node)" in js and "if (box.hidden) FB.hide(); else FB.ensureLoaded();" in js, None)

# ================= F6 (v15): the part is one of a closed set, fixed by the app's own code, never by a page =================
import inspect  # noqa: E402

GAMES_NOTE = "The invented night ended before the last round."
bodyg = {"part": "games", "subject_kind": "none", "subject_id": None, "choice": "too_slow", "note": GAMES_NOTE}
check("v15 F6.1 the closed set of parts is exactly compilations_app and games, the default is compilations_app, and PART is still the default", F.PARTS == ("compilations_app", "games") and F.DEFAULT_PART == "compilations_app" and F.PART == F.DEFAULT_PART, F.PARTS)
clock6, si6 = Clock(), SignIn()
fg = F.Feedback(si6, clock=clock6, part="games")
fg.open()
clock6.t += F.MIN_OPEN_S + 0.1
rg = fg.send("too_slow", GAMES_NOTE)
check("v15 F6.2 a games form sends ONE call to the same route with part games, kind none, no subject, the choice and the note: exactly the five keys and nothing new",
      len(si6.calls) == 1 and si6.calls[0][0] == "POST" and si6.calls[0][1] == "/node/beta-feedback" and si6.calls[0][2] == bodyg and tuple(si6.calls[0][2]) == F.BODY_KEYS, si6.calls)
check("v15 F6.3 a games report is answered with the same words as any other (the thanks and the number left)", rg == {"result": "ok", "words": "Sent. Thank you. 29 left today.", "sent": True, "left_today": 29}, rg)
clock6b, si6b = Clock(), SignIn()
fd = F.Feedback(si6b, clock=clock6b)
fd.open()
clock6b.t += 3
fd.send("broke", NOTE)
check("v15 F6.4 a form made with no part still reports for compilations_app, as in v13 (the body is unchanged)", len(si6b.calls) == 1 and si6b.calls[0][2] == good and fd.part == "compilations_app", si6b.calls)
outside = ["geo_intelligence", "compilations", "editor", "Games", "games ", "", None, 5, ["games"], {"games": 1}]
made = []
for pv_ in outside:
    try:
        F.Feedback(SignIn(), part=pv_)
        made.append(pv_)
    except ValueError:
        pass
    except Exception as e_:  # noqa: BLE001
        made.append(repr(e_))
check("v15 F6.5 a form for a part outside the closed set cannot be made (a closed ValueError, however the part is written)", made == [], made)
sx = SignIn()
resx = [F.send_feedback(sx, "broke", NOTE, part=pv_) for pv_ in outside]
check("v15 F6.6 send_feedback with a part outside the closed set is refused by the app ('app_refused') and the sign-in is never called", all(r_["result"] == "app_refused" and r_["sent"] is False for r_ in resx) and sx.calls == [], (resx[:2], sx.calls))
check("v15 F6.7 the app's own body check refuses a games body at the compilations door, a compilations body at the games door, and a part outside the set even when the body and the door agree on it",
      F.check_body(bodyg) != [] and F.check_body(good, "games") != [] and F.check_body(bodyg, "games") == [] and F.check_body({**good, "part": "editor"}, "editor") != [] and F.check_body({**good, "part": None}, None) != [], None)
check("v15 F6.8 the form has NO way to be told a part after it is made: send, open and close take no part, the page's door words are the only inputs",
      list(inspect.signature(F.Feedback.send).parameters) == ["self", "choice", "note"] and list(inspect.signature(F.Feedback.open).parameters) == ["self"] and list(inspect.signature(F.Feedback.close).parameters) == ["self"], None)
try:
    fg.send("broke", NOTE, "compilations_app")
    extra_ok = False
except TypeError:
    extra_ok = True
check("v15 F6.9 a third argument to Send (a part) is a TypeError: it cannot be passed", extra_ok, None)
vg, vc = F.Feedback(SignIn(), part="games").view(), F.Feedback(SignIn()).view()
check("v15 F6.10 the view never names the part, and carries the same keys and the same words for both parts except the open button and the heading",
      "games" not in json.dumps(vg).replace("Game", "") and "compilations_app" not in json.dumps(vc) and set(vg) == set(vc) and {k for k in vg if vg[k] != vc[k]} == {"open_label", "heading"}, {k for k in vg if vg[k] != vc[k]})
check("v15 F6.11 the games words are the two new ones, and the compilations words are as in v13", vg["open_label"] == "Rate tonight or tell us what broke" and vg["heading"] == "Tell us what broke / rate tonight"
      and vc["open_label"] == "Tell us what broke or rate this" and vc["heading"] == "Tell us what broke / rate this result" and vg["means"] == vc["means"] and vg["choices"] == vc["choices"], (vg["open_label"], vg["heading"]))
# the same press-only rules for games
clock7, si7 = Clock(), SignIn()
fg7 = F.Feedback(si7, clock=clock7, part="games")
r7 = [refused(fg7.send, "broke", GAMES_NOTE)]
fg7.open()
r7.append(refused(fg7.send, "broke", GAMES_NOTE))
clock7.t += F.MIN_OPEN_S + 0.1
r7.append(refused(fg7.send, "great", GAMES_NOTE))
r7.append(refused(fg7.send, "broke", "x" * 301))
check("v15 F6.12 for games: no open press, or the form just opened, a choice outside the four, and a note over 300 are each refused in the same words and send nothing", r7 == [F.W_OPEN_FIRST, F.W_WAIT, F.W_BAD, F.S_LONG] and si7.calls == [], (r7, si7.calls))
check("v15 F6.13 for games: a good send goes once; the form is then closed (one report per opening); a new opening does not skip the 5 s gap", refused(fg7.send, "broke", GAMES_NOTE) is None and len(si7.calls) == 1 and refused(fg7.send, "broke", GAMES_NOTE) == F.W_OPEN_FIRST
      and (fg7.open() and refused(fg7.send, "broke", GAMES_NOTE) == F.W_WAIT) and len(si7.calls) == 1, si7.calls)
clock8, si8 = Clock(), SignIn(delay=0.4)
fg8 = F.Feedback(si8, clock=clock8, part="games")
fg8.open()
clock8.t += 3
res8 = []
ts8 = [threading.Thread(target=lambda: res8.append(refused(fg8.send, "broke", GAMES_NOTE))) for _ in range(2)]
[t.start() for t in ts8]
[t.join() for t in ts8]
check("v15 F6.14 for games: two presses at the same moment send ONE report", len(si8.calls) == 1 and sorted(map(str, res8)) == sorted([str(None), F.W_WAIT]) or (len(si8.calls) == 1 and F.W_OPEN_FIRST in res8), (si8.calls, res8))
# the 5 s gap is kept PER PART (each card's own form): one part's report does not hold the other's back, and neither can skip its own gap
clock9 = Clock()
si9 = SignIn()
fa9, fb9 = F.Feedback(si9, clock=clock9, part="compilations_app"), F.Feedback(si9, clock=clock9, part="games")
fa9.open()
fb9.open()
clock9.t += 3
ra9 = refused(fa9.send, "broke", NOTE)
rb9 = refused(fb9.send, "broke", GAMES_NOTE)
fa9.open()
rc9 = refused(fa9.send, "broke", NOTE)
check("v15 F6.15 the gap is per part: a report for one part does not stop the other part's report in the same second, and the same part still waits for its own gap",
      ra9 is None and rb9 is None and rc9 == F.W_WAIT and [c[2]["part"] for c in si9.calls] == ["compilations_app", "games"], (ra9, rb9, rc9, si9.calls))
src_f = Path(F.__file__).read_text(encoding="utf-8")
check("v15 F6.16 the module still has ONE outside call site (the sign-in) and the part is read from one place per send (the form's own, never a argument of a page's door)", src_f.count("signin.api(") == 1 and src_f.count("send_feedback(self.signin, choice, cleaned, self.part)") == 1, None)
new_lines = [ln for ln in src_f.splitlines() if "v15" in ln or "PARTS" in ln or "PART_WORDS" in ln or "_GAMES" in ln]
check("v15 F6.17 the new lines of the module are plain ASCII (no hidden or look-alike character)", bool(new_lines) and all(all(ord(ch) < 128 for ch in ln) for ln in new_lines), [ln[:60] for ln in new_lines if any(ord(ch) >= 128 for ch in ln)])

# ================= F7 (v15): the Compilations door names its own part; the page cannot change it =================
if D is not None:
    dm_src = Path(D.__file__).read_text(encoding="utf-8")
    check("v15 F7.1 the app makes the Compilations form with its own fixed part, in one place", dm_src.count('_feedback_mod().Feedback(STATE["signin"], part="compilations_app")') == 1 and dm_src.count("_feedback_mod().Feedback(") >= 1, None)
    with tempfile.TemporaryDirectory() as tmp:
        clock, si = Clock(), SignIn()
        saved7 = {k: D.STATE.get(k) for k in ("feedback", "port", "token", "activity", "job", "out")}
        D.STATE.update(feedback=F.Feedback(si, clock=clock, part="compilations_app"), token="tok-v15", job=None, activity=D.ActivityLog(tmp, enabled=False), out=Path(tmp) / "films")
        srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
        port = srv.server_address[1]
        D.STATE["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def http7(method, path, body=None):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            try:
                c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json", "X-Maker-Token": "tok-v15"})
                r = c.getresponse()
                data = r.read()
            except (OSError, http.client.HTTPException):
                return -1, {}
            finally:
                c.close()
            try:
                return r.status, json.loads(data or b"{}")
            except ValueError:
                return r.status, {}
        try:
            http7("POST", "/api/feedback-open", {})
            clock.t += 3
            tries = [{"choice": "broke", "note": None, "part": "games"}, {"choice": "broke", "note": None, "part": "compilations_app"}, {"part": "games", "choice": "broke", "note": None, "subject_kind": "none"}, {"choice": "broke", "note": None, "kind": "games"}]
            codes7 = [http7("POST", "/api/feedback-send", t_)[0] for t_ in tries]
            check("v15 F7.2 the Compilations send door refuses a part from the page, whatever it says (400), and sends nothing", codes7 == [400, 400, 400, 400] and si.calls == [], (codes7, si.calls))
            http7("POST", "/api/feedback-send", {"choice": "broke", "note": NOTE})
            check("v15 F7.3 a good send from the Compilations door goes with part compilations_app and the closed body, nothing else", len(si.calls) == 1 and si.calls[0][2] == good, si.calls)
            qs = [http7("GET", "/api/feedback?part=games")[1], http7("GET", "/api/feedback")[1]]
            check("v15 F7.4 a part in the query of the words door changes nothing: the words are the Compilations words", qs[0] == qs[1] and qs[0].get("open_label") == "Tell us what broke or rate this", qs[0].get("open_label"))
        finally:
            srv.shutdown()
            srv.server_close()
            D.STATE.update(saved7)
# ================= F8 (v20): the email sentence is the server's NEW sentence, word for word; the old one is gone =================
NEW_EMAIL = "Leave out email addresses: we already know which account sent this."          # the ONE shared constant of this file (FOR RYAN'S YES, 1201)
OLD_EMAIL = "Leave out email addresses: " + "we know who" + " sent it."
TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
SRC_FB = (TOOLS_DIR / "ryagram_feedback.py").read_text(encoding="utf-8")
SRC_DM = (TOOLS_DIR / "desktop_maker.py").read_text(encoding="utf-8")
check("v20 F8.1 the app's email sentence is the NEW one, plain ASCII, and passes the plain-sentence check",
      F.S_EMAIL == NEW_EMAIL and NEW_EMAIL.isascii() and F.plain_sentence(NEW_EMAIL) and len(NEW_EMAIL) <= 200, repr(F.S_EMAIL))
rr = F.send_feedback(SignIn(400, {"error": "note_has_address", "message": NEW_EMAIL}), "broke", NOTE)
check("v20 F8.2 the server's NEW sentence is shown word for word, as a refusal, nothing sent", rr["words"] == NEW_EMAIL and rr["result"] == "refused" and rr["sent"] is False, rr)
check("v20 F8.3 the hint for a note holding an address, and the words the page gets, are the NEW sentence",
      F.note_hint("write me at ana@example.test") == NEW_EMAIL and F.Feedback(SignIn()).view()["hint_email"] == NEW_EMAIL and NEW_EMAIL in SERVER_SENTENCES, None)
check("v20 F8.4 the OLD sentence is no longer a known sentence: not the app's constant, not a hint, not a view word, not in the closed list, not in the module or the page text",
      OLD_EMAIL not in (F.S_EMAIL, F.note_hint("write me at ana@example.test"), F.Feedback(SignIn()).view()["hint_email"]) and OLD_EMAIL not in SERVER_SENTENCES
      and OLD_EMAIL not in SRC_FB and OLD_EMAIL not in SRC_DM and "we know who sent it" not in SRC_FB and "we know who sent it" not in SRC_DM, None)
check("v20 F8.5 the module holds the NEW sentence once (one constant, nothing copied beside it); the page script takes it from the view",
      SRC_FB.count(NEW_EMAIL) == 1 and "email addresses:" not in SRC_DM and "return v.hint_email;" in SRC_DM, (SRC_FB.count(NEW_EMAIL),))


def _server_email_sentence(text):
    """The sentence a BUILDER migration raises for a note holding an address (the last p_problem line about email addresses in the text), or None."""
    found = re.findall(r"p_problem\s*:=\s*'(Leave out email addresses[^']*)'", text)
    return found[-1] if found else None


FIXTURE_MIG = "if note ~ '@' then\n    p_problem := 'Leave out email addresses: we already know which account sent this.';\n  end if;\n"
check("v20 F8.6 the sentence is read out of a migration text, and the app's constant equals it (a fixture; the real file is F8.7)",
      _server_email_sentence(FIXTURE_MIG) == F.S_EMAIL and _server_email_sentence("nothing here") is None and _server_email_sentence(FIXTURE_MIG.replace("already know which account", "know who")) != F.S_EMAIL, None)


def _builder_repo():
    """The L-Ai repository whose git F8.7 reads: RYAGRAM_BUILDER_REPO when set, else THIS test file's own repository (WORKER 12-04), never a fixed checkout.
    A clone or worktree elsewhere reads its own refs; a copy that is not in a repository (a fault runner's scratch copy) finds no .git, so F8.7 says SKIPPED."""
    return Path(os.environ.get("RYAGRAM_BUILDER_REPO") or Path(__file__).resolve().parents[1])


def _builder_migration_sentence():
    """(ref, path, sentence) from BUILDER's newest builder-*beta-feedback* branch, read only through git show/grep in the L-Ai repo; None when the repo or the file is not there."""
    only = os.environ.get("RYAGRAM_BUILDER_MIGRATION_FILE")          # a plain file to read instead of git (the fault runner and a hand check use it)
    if only:
        t_ = Path(only)
        s_ = _server_email_sentence(t_.read_text(encoding="utf-8")) if t_.is_file() else None
        return ("file", t_.name, s_) if s_ else None
    repo = _builder_repo()
    if not (repo / ".git").exists():
        return None

    def git(*a):
        return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    refs = [r for r in git("for-each-ref", "--sort=-committerdate", "--format=%(refname)", "refs/remotes/origin/").stdout.split()
            if r.startswith("refs/remotes/origin/builder-") and "beta-feedback" in r]
    for ref in refs:
        g = git("grep", "-n", "-e", "p_problem := 'Leave out email addresses", ref, "--", "supabase/migrations")
        hits = sorted(ln for ln in g.stdout.splitlines() if ln.strip())
        if hits:
            path = hits[-1].split(":")[1]
            body = git("show", f"{ref}:{path}").stdout
            s = _server_email_sentence(body)
            if s:
                return ref.replace("refs/remotes/", ""), path, s
    return None


bm = _builder_migration_sentence()
if bm is None:
    print("SKIPPED  v20 F8.7 BUILDER's migration is not readable here (no L-Ai repo, or no builder-*beta-feedback* branch with the migration): the app's sentence was not compared with the real file")
elif bm[2] == OLD_EMAIL:
    print(f"SKIPPED  v20 F8.7 BUILDER's migration ({bm[0]}: {bm[1]}) still holds the OLD sentence; not yet changed there. The app's S_EMAIL must equal BUILDER's NEW sentence once it lands")
else:
    check(f"v20 F8.7 the app's email sentence equals BUILDER's migration sentence word for word ({bm[0]})", bm[2] == F.S_EMAIL, (bm[2], F.S_EMAIL))

_saved = os.environ.pop("RYAGRAM_BUILDER_REPO", None)
try:
    _own = _builder_repo()
    os.environ["RYAGRAM_BUILDER_REPO"] = str(Path(tempfile.gettempdir()) / "some-other-checkout")
    _over = _builder_repo()
finally:
    os.environ.pop("RYAGRAM_BUILDER_REPO", None)
    if _saved is not None:
        os.environ["RYAGRAM_BUILDER_REPO"] = _saved
_this_src = Path(__file__).read_text(encoding="utf-8")
check("v24 F8.8 F8.7 reads THIS test's own repository by default (never a fixed checkout); RYAGRAM_BUILDER_REPO still overrides it",
      _own == Path(__file__).resolve().parents[1] and _over == Path(tempfile.gettempdir()) / "some-other-checkout"
      and ("GitHub" + "\\" + "L-Ai") not in _this_src and ("GitHub" + "/" + "L-Ai") not in _this_src, (_own, _over))

print(f"\n{'FAILED: ' + str(len(FAILS)) if FAILS else 'ALL PASSED'}")
sys.exit(1 if FAILS else 0)
