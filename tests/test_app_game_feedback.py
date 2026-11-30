"""v15 of the desktop app (FACES 11-29): the Game night card's own Beta feedback control ("Rate tonight / Tell us what broke"), shown after End the night, reaching BUILDER's POST /node/beta-feedback with part
games. The part is fixed by the app behind the card's own door; the page never names or sends one. Plain Python and node, no network beyond 127.0.0.1, no engine, no real footage: every note and name below is
invented.

    py -I -B tests/test_app_game_feedback.py          (exit 0 = every check passed; exit 2 = a part was not run)
"""
from __future__ import annotations

import http.client
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ryagram_feedback as F  # noqa: E402

FAILS, NOT_RUN = [], []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


class Clock:
    def __init__(self):
        self.t = 9000.0

    def __call__(self):
        return self.t


class SignIn:
    def __init__(self):
        self.calls = []

    def api(self, method, route, body):
        self.calls.append((method, route, json.loads(json.dumps(body))))
        return 200, {"saved": True, "id": 3, "left_today": 27}


NOTE = "The invented trumpet round never started."
BODY_G = {"part": "games", "subject_kind": "none", "subject_id": None, "choice": "broke", "note": NOTE}
BODY_C = {**BODY_G, "part": "compilations_app"}
DOORS = ("/api/gamenight-feedback", "/api/gamenight-feedback-open", "/api/gamenight-feedback-close", "/api/gamenight-feedback-send")

try:
    import desktop_maker as D
except Exception as e:  # noqa: BLE001
    D = None
    check("v15 P0 desktop_maker imports", False, repr(e))

if D is not None:
    dm_src = Path(D.__file__).read_text(encoding="utf-8")
    # ================= P1: the four doors, over real HTTP on 127.0.0.1 =================
    check("v15 P1.1 the four Game night feedback doors are in the activity log's closed list of endpoints", all(x.replace("/api/", "") in D.ENDPOINTS for x in DOORS), None)
    with tempfile.TemporaryDirectory() as tmp:
        clock, si = Clock(), SignIn()
        saved = {k: D.STATE.get(k) for k in ("feedback", "feedback_games", "port", "token", "activity", "job", "out")}
        D.STATE.update(feedback=F.Feedback(si, clock=clock, part="compilations_app"), feedback_games=F.Feedback(si, clock=clock, part="games"), token="tok-v15g", job=None,
                       activity=D.ActivityLog(tmp, enabled=False), out=Path(tmp) / "films")
        srv = D.LocalServer(("127.0.0.1", 0), D.Handler)
        port = srv.server_address[1]
        D.STATE["port"] = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()

        def http_(method, path, body=None, token="tok-v15g", host=None):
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
                return -1, {}
            finally:
                c.close()
            try:
                return r.status, json.loads(data or b"{}")
            except ValueError:
                return r.status, {}
        try:
            s0, v0 = http_("GET", DOORS[0])
            check("v15 P1.2 GET /api/gamenight-feedback gives the Game night words and the four choices", s0 == 200 and v0.get("available") and v0.get("open_label") == "Rate tonight or tell us what broke"
                  and v0.get("heading") == "Tell us what broke / rate tonight" and [c["key"] for c in v0["choices"]] == list(F.CHOICES) and v0["note_max"] == 300 and "part" not in v0, (s0, str(v0)[:200]))
            codes = [http_("GET", DOORS[0], token=None)[0], http_("GET", DOORS[0], token="wrong")[0], http_("GET", DOORS[0], host="evil.example")[0]]
            for d_ in DOORS[1:]:
                codes += [http_("POST", d_, {}, token=None)[0], http_("POST", d_, {}, token="wrong")[0], http_("POST", d_, {}, host="evil.example")[0]]
            check("v15 P1.3 every door refuses no token, a wrong token and another Host (403), and nothing is sent", codes == [403] * len(codes) and si.calls == [], (codes, si.calls))
            check("v15 P1.4 open and close take no keys (400 with one, even a part), and a GET or an open sends nothing",
                  [http_("POST", DOORS[1], {"x": 1})[0], http_("POST", DOORS[1], {"part": "games"})[0], http_("POST", DOORS[2], {"x": 1})[0], http_("POST", DOORS[2], {"part": "games"})[0]] == [400] * 4 and si.calls == [], si.calls)
            e0 = http_("POST", DOORS[3], {"choice": "broke", "note": NOTE})
            check("v15 P1.5 a Send before any open press is refused in words (400) and sends nothing", e0[0] == 400 and "first" in e0[1].get("error", "") and si.calls == [], e0)
            check("v15 P1.6 the open press is taken (no keys)", http_("POST", DOORS[1], {}) == (200, {"open": True}), None)
            e1 = http_("POST", DOORS[3], {"choice": "broke", "note": NOTE})
            check("v15 P1.7 a Send right after opening is refused in words (400): the speed bump", e1[0] == 400 and "moment" in e1[1].get("error", "") and si.calls == [], e1)
            clock.t += 3
            tries = {"a part": {"choice": "broke", "note": None, "part": "games"}, "the other part": {"choice": "broke", "note": None, "part": "compilations_app"}, "a part outside the set": {"choice": "broke", "note": None, "part": "editor"},
                     "a kind": {"choice": "broke", "note": None, "subject_kind": "game_room"}, "a room code": {"choice": "broke", "note": None, "subject_id": "ABCDE"}, "a path key": {"choice": "broke", "note": None, "path": "x"},
                     "no note key": {"choice": "broke"}, "no choice key": {"note": NOTE}, "a choice outside": {"choice": "great", "note": None}, "a note that is a number": {"choice": "broke", "note": 3}, "an empty body": {}}
            for what, body in tries.items():
                st_, er_ = http_("POST", DOORS[3], body)
                check(f"v15 P1.8 the page cannot choose the part or the subject: the games send door refuses {what} (400) and sends nothing", st_ == 400 and si.calls == [], (st_, er_, si.calls))
            s1, r1 = http_("POST", DOORS[3] + "?part=compilations_app", {"choice": "broke", "note": NOTE})
            check("v15 P1.9 a part in the address of the send door changes nothing: any report that goes carries part games", all(c[2]["part"] == "games" for c in si.calls) and (s1 != 200 or len(si.calls) == 1), (s1, si.calls))
            if not si.calls:
                http_("POST", DOORS[3], {"choice": "broke", "note": NOTE})
            check("v15 P1.10 a good Send goes through the app's sign-in ONCE, to POST /node/beta-feedback, with exactly the five keys: part games, kind none, no subject, the choice and the note, and nothing new",
                  len(si.calls) == 1 and si.calls[0][0] == "POST" and si.calls[0][1] == "/node/beta-feedback" and si.calls[0][2] == BODY_G and tuple(si.calls[0][2]) == F.BODY_KEYS, si.calls)
            check("v15 P1.11 nothing of this computer or of the night went with it (no folder, no token, no address, no code, no video)", not any(x in json.dumps(si.calls) for x in (tmp, "Users", "tok-v15g", "127.0.0.1", "ABCDE", "video", "room")), si.calls)
            s2, r2 = http_("POST", DOORS[3], {"choice": "broke", "note": NOTE})
            check("v15 P1.12 a second Send without a new open press is refused (400) and sends nothing more", s2 == 400 and len(si.calls) == 1, (s2, r2))
            # the Compilations form is a different form with its own part: its report, in the same second, goes with part compilations_app
            http_("POST", "/api/feedback-open", {})
            clock.t += 3
            s3, r3 = http_("POST", "/api/feedback-send", {"choice": "broke", "note": NOTE})
            check("v15 P1.13 the Compilations door still sends part compilations_app, and its gap is its own (the games report just before did not hold it back)", s3 == 200 and len(si.calls) == 2 and si.calls[1][2] == BODY_C, (s3, si.calls))
            http_("POST", DOORS[1], {})
            clock.t += 3
            s4, r4 = http_("POST", DOORS[3], {"choice": "worked", "note": None})
            check("v15 P1.14 after its own 5 s gap and a new open press the games door sends again, still part games", s4 == 200 and len(si.calls) == 3 and si.calls[2][2] == {**BODY_G, "choice": "worked", "note": None}, (s4, si.calls))
            # one door never reaches the other form
            D.STATE["feedback_games"] = None
            n0 = len(si.calls)
            u = [http_("GET", DOORS[0])[0], http_("POST", DOORS[1], {})[0], http_("POST", DOORS[2], {})[0], http_("POST", DOORS[3], {"choice": "broke", "note": None})[0]]
            check("v15 P1.15 with no games form (not signed in) the four games doors answer a plain 400 and send nothing, and do not borrow the Compilations form", u == [400] * 4 and len(si.calls) == n0, (u, len(si.calls) - n0))
            D.STATE["feedback_games"] = F.Feedback(si, clock=clock, part="games")
            D.STATE["feedback"] = None
            http_("POST", DOORS[1], {})
            clock.t += 3
            s5 = http_("POST", DOORS[3], {"choice": "worked", "note": None})
            check("v15 P1.16 with no Compilations form the games door still works, and part games is what goes", s5[0] == 200 and si.calls[-1][2]["part"] == "games" and len(si.calls) == n0 + 1, (s5, si.calls[-1:]))
        finally:
            srv.shutdown()
            srv.server_close()
            D.STATE.update(saved)
    made = re.findall(r'_feedback_mod\(\)\.Feedback\(STATE\["signin"\], part="([a-z_]+)"\)', dm_src)
    check("v15 P1.17 the app makes exactly two feedback forms, each with its own fixed part from the closed set, and no other call makes one", sorted(made) == ["compilations_app", "games"] and all(x in F.PARTS for x in made)
          and dm_src.count("_feedback_mod().Feedback(") == 2, (made, dm_src.count("_feedback_mod().Feedback(")))
    check("v15 P1.18 the Game night feedback doors are exactly these four, and none is named for any other part", sorted(set(re.findall(r'"(/api/gamenight-feedback[a-z-]*)"', dm_src))) == sorted(DOORS), sorted(set(re.findall(r'"(/api/gamenight-feedback[a-z-]*)"', dm_src))))
    check("v15 P1.19 the page can send no part to the app, and the app has no setting for it: the games doors read only choice and note",
          dm_src.count('def gamenight_feedback_send(body: dict) -> dict:') == 1 and 'return _fb_call(_fb("feedback_games").send, body["choice"], body["note"])' in dm_src and "set(body) != {\"choice\", \"note\"}" in dm_src, None)

    # ================= P2: the page script, run in node =================
    js = D.maker_js()
    page = D.PAGE
    css = D.CSS

    def grab(src_, marker):
        s0 = src_.find(marker)
        depth, i = 0, (src_.find("{", s0) if s0 >= 0 else -1)
        while s0 >= 0 and i < len(src_):
            depth += (src_[i] == "{") - (src_[i] == "}")
            i += 1
            if depth == 0:
                break
        return src_[s0:i] if s0 >= 0 else ""
    orig = grab(js, "function feedbackView() {")
    copy = grab(js, "function gameNightFeedbackView() {")
    check("v15 P2.1 the page has the Game night control and the Compilations control, both", bool(orig) and bool(copy), (len(orig), len(copy)))
    expect = orig.replace("function feedbackView() {", "function gameNightFeedbackView() {", 1)
    for old, new in (("'/api/feedback-open'", "'/api/gamenight-feedback-open'"), ("'/api/feedback-close'", "'/api/gamenight-feedback-close'"), ("'/api/feedback-send'", "'/api/gamenight-feedback-send'"), ("api('/api/feedback')", "api('/api/gamenight-feedback')"),
                     ("'feedback-choice'", "'gn-feedback-choice'"), ("'feedback-note'", "'gn-feedback-note'"), ("'feedback-counter'", "'gn-feedback-counter'"), ("'feedback-hint'", "'gn-feedback-hint'")):
        expect = expect.replace(old, new)
    check("v15 P2.2 the Game night control is the Compilations control with ONLY its door and its element names changed (same words, same rules, press-only, nothing added)", bool(copy) and copy == expect, (len(copy), len(expect)))
    check("v15 P2.3 it asks the app only for its own four doors (one GET, three posts), never the site and never the Compilations doors, and never writes the word part",
          set(re.findall(r"api\('(/api/[a-z-]*)'", copy)) == {"/api/gamenight-feedback"} and set(re.findall(r"call\('(/api/[a-z-]*)'", copy)) == set(DOORS[1:]) and "/api/feedback" not in copy and "fetch(" not in copy
          and "part" not in copy.lower() and ".innerHTML" not in copy, None)
    ids_o, ids_c = set(re.findall(r"'((?:gn-)?feedback-(?:choice|note|counter|hint))'", orig)), set(re.findall(r"'((?:gn-)?feedback-(?:choice|note|counter|hint))'", copy))
    check("v15 P2.4 the two controls share no element name or id (so two on one page never clash)", len(ids_o) == 4 and len(ids_c) == 4 and not (ids_o & ids_c), (ids_o, ids_c))
    check("v15 P2.5 the card has a place for the control outside the part the card redraws, and the Compilations card is unchanged", '<div id="gn-body"></div><div id="gn-fb"></div>' in page and 'id="airq-fb"' in page, None)
    dg = grab(js, "function drawGameNight(v) {")
    check("v15 P2.6 the control is asked for only when the card says the night has ended, and hidden in every other state (also when the card is not ready)",
          "if (v.ready && v.state === 'ended') GFB.ensureLoaded(); else GFB.hide();" in dg and "GFB.hide(); return; }" in dg and "const GFB = gameNightFeedbackView();" in js and "$('gn-fb').replaceChildren(GFB.node)" in js, None)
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
setTimeout = () => 0; clearTimeout = () => {};
"""
    JS_GN = MOCK + r"""
@@FV@@
let gnTimer = null;
async function refreshGameNight() { /* the card's own timer is not run here */ }
REG['gn-body'] = mkEl('div'); REG['gn-msg'] = mkEl('p'); REG['gn-fb'] = mkEl('div');
const GFB = gameNightFeedbackView();
REG['gn-fb'].replaceChildren(GFB.node);
@@DG@@
(async () => {
  const out = {};
  const VIEW = @@VIEW@@;
  RESP['/api/gamenight-feedback'] = VIEW;
  RESP['/api/gamenight-feedback-open'] = { open: true };
  RESP['/api/gamenight-feedback-close'] = { open: false };
  RESP['/api/gamenight-feedback-send'] = (p, b) => ({ result: 'ok', words: 'Sent. Thank you. 26 left today.', sent: true, left_today: 26 });
  const gets = () => CALLS.filter(c => c[0] === '/api/gamenight-feedback').length;
  const st = async v => { drawGameNight(v); await tick(); };
  const hid = () => GFB.node.hidden;
  out.hiddenAtStart = hid();
  await st({ ready: true, state: 'idle', watch_ready: false, words: '' });
  out.idleHidden = hid(); out.idleCalls = CALLS.length;
  await st({ ready: true, state: 'starting', video: 'Made Up S01E01.mkv', words: '' });
  await st({ ready: true, state: 'running', video: 'Made Up S01E01.mkv', code: 'ABCDE', has_tv: true, mode: 'night', words: '' });
  out.runningHidden = hid(); out.runningCalls = CALLS.length;
  await st({ ready: true, state: 'ended', video: 'Made Up S01E01.mkv', words: 'The night ended.' });
  out.endedShown = !hid(); out.endedGets = gets();
  out.endedText = words(GFB.node).replace(/\s+/g, ' ');
  await st({ ready: true, state: 'ended', video: 'Made Up S01E01.mkv', words: 'The night ended.' });
  out.endedGetsAgain = gets();
  const btn = label => find(GFB.node, n => n.tag === 'button' && words(n).trim() === label)[0];
  CALLS.length = 0;
  btn(VIEW.open_label).attrs.onclick({ isTrusted: false }); await tick();
  out.syntheticCalls = CALLS.length;
  btn(VIEW.open_label).attrs.onclick({ isTrusted: true }); await tick();
  out.openCalls = CALLS.slice();
  const radios = find(GFB.node, n => n.tag === 'input' && n.attrs.type === 'radio');
  out.radioNames = radios.map(r => r.attrs.name);
  radios[2].attrs.onchange({ isTrusted: true }); await tick();
  const area = find(GFB.node, n => n.tag === 'textarea')[0];
  out.areaId = area.attrs.id;
  area.attrs.oninput({ currentTarget: { value: @@NOTE@@ } }); await tick();
  CALLS.length = 0;
  btn(VIEW.send_label).attrs.onclick({ isTrusted: false }); await tick();
  out.syntheticSend = CALLS.length;
  btn(VIEW.send_label).attrs.onclick({ isTrusted: true }); await tick();
  out.sendCalls = CALLS.slice();
  out.afterSend = words(GFB.node).replace(/\s+/g, ' ');
  await st({ ready: true, state: 'ending', video: 'Made Up S01E01.mkv', words: '' });
  out.endingHidden = hid();
  await st({ ready: true, state: 'ended', video: 'Made Up S01E01.mkv', words: 'The next night ended.' });
  out.getsAfterNextNight = gets();
  await st({ ready: false, why_not: 'No engine here.' });
  out.notReadyHidden = hid();
  await st({ ready: true, state: 'ended', video: 'Made Up S01E01.mkv', words: 'The night ended.' });
  await st({ ready: true, state: 'failed', video: 'Made Up S01E01.mkv', words: 'The game night could not start.', lines: [] });
  out.failedHidden = hid();
  console.log(JSON.stringify(out));
})();
"""
    VIEW_G = json.dumps(F.Feedback(SignIn(), part="games").view())
    if not (copy and dg) or not shutil.which("node"):
        NOT_RUN.append("P2 (no node, or the card's functions were not found)")
        print("NOT RUN  v15 P2 the Game night control run in node: not a pass", flush=True)
        o = {}
    else:
        with tempfile.TemporaryDirectory() as tmp2:
            jf = Path(tmp2) / "gn.js"
            jf.write_text(JS_GN.replace("@@FV@@", copy).replace("@@DG@@", dg).replace("@@VIEW@@", VIEW_G).replace("@@NOTE@@", json.dumps(NOTE)), encoding="utf-8")
            r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", timeout=60)
            try:
                o = json.loads(r.stdout.strip().splitlines()[-1])
            except Exception:  # noqa: BLE001
                o = {"error": (r.stdout + r.stderr)[-500:]}
        check("v15 P2.7 the control is hidden at start and while the night is idle, starting or running: nothing is asked of the app", o.get("hiddenAtStart") is True and o.get("idleHidden") is True and o.get("idleCalls") == 0
              and o.get("runningHidden") is True and o.get("runningCalls") == 0, o)
        check("v15 P2.8 when the card says the night has ended the control shows, asked for ONCE (one GET), with the Beta label and the Game night words and a single open button",
              o.get("endedShown") is True and o.get("endedGets") == 1 and o.get("endedGetsAgain") == 1 and "Beta" in o.get("endedText", "") and "Beta means it works but is not finished" in o.get("endedText", "")
              and "Rate tonight or tell us what broke" in o.get("endedText", ""), o)
        check("v15 P2.9 a press the browser did not make does nothing; a real press on the open button tells ONLY the Game night door (no body)", o.get("syntheticCalls") == 0 and o.get("openCalls") == [["/api/gamenight-feedback-open", {}]], o)
        check("v15 P2.10 the form uses its own element names, so the Compilations control's names are not reused", all(n == "gn-feedback-choice" for n in o.get("radioNames", [None])) and o.get("radioNames") and o.get("areaId") == "gn-feedback-note", o)
        check("v15 P2.11 a synthetic Send does nothing; a real Send posts the choice and the note to the Game night door and NOTHING else (no part, no kind, no code, no room)",
              o.get("syntheticSend") == 0 and o.get("sendCalls") == [["/api/gamenight-feedback-send", {"choice": "broke", "note": NOTE}]], o)
        check("v15 P2.12 after a report the site took, the words are shown with how many are left and the form is closed", "Sent. Thank you. 26 left today." in o.get("afterSend", ""), o.get("afterSend"))
        check("v15 P2.13 the control hides when a new night starts, is asked for again when the next night ends, and is hidden when the card is not ready or the night failed",
              o.get("endingHidden") is True and o.get("getsAfterNextNight") == 1 and o.get("notReadyHidden") is True and o.get("failedHidden") is True, o)

# ================= P3: hygiene =================
mine = Path(__file__).read_text(encoding="utf-8")
new_dm = [ln for ln in (dm_src.splitlines() if D is not None else []) if "v15" in ln or "gamenight_feedback" in ln or "GFB" in ln or "gn-feedback" in ln or "feedback_games" in ln]
check("v15 P3.1 plain ASCII in this test and in every new line of the app", all(ord(ch) < 128 for ch in mine) and bool(new_dm) and all(all(ord(ch) < 128 for ch in ln) for ln in new_dm), [ln[:60] for ln in new_dm if any(ord(ch) >= 128 for ch in ln)])

if FAILS:
    print(f"\n{len(FAILS)} FAILED: " + "; ".join(FAILS))
    sys.exit(1)
if NOT_RUN:
    print("\nall run checks passed; NOT RUN: " + ", ".join(NOT_RUN) + " (rc 2: not a pass)")
    sys.exit(2)
print("\nALL PASS")
