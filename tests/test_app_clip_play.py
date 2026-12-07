"""v18 of the desktop app (FACES 11-30, Ryan's walk 2, item c): in "Check your matches"

  (1) playing the clip in the video player itself (its own play control, or a click on the video) opens Confirm and Reject, the same as the row's Play button always did: ONE meaning of "the clip was
      played", counted only from the browser's own (trusted) events, only after a person's press started the play, only for real forward play of the loaded clip;
  (2) a check clip keeps about 1 s before and after the draft's window (the start never below 0, the end never past the end of the file).

Plain Python plus node for the page script; no network, no engine, no real footage: every video is a few invented bytes, every phrase and folder name below is invented.

    py -I -B tests/test_app_clip_play.py          (exit 0 = every check passed; a fault planted by tools/app_v18_mutants.py must turn a named line into FAIL)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import ryagram_calibrate as C  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  <- " + str(detail)[:300].encode("ascii", "backslashreplace").decode()))
    if not ok:
        FAILS.append(name)


PID = "11111111-2222-3333-4444-555555555555"
SHA = "ab" * 32
PHRASE = "green teapot"
NAMES = ["Garden Tapes", "Picnic Reels"]
FILES = ("Teapot_Morning_3.mp4", "Teapot_Evening_9.mp4")


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class SignIn:
    def status(self):
        return {"state": "signed_in"}

    def api(self, method, route, body):
        return 200, {"ok": True}


def world(tmp, clips):
    have, root = {}, Path(tmp) / "Users" / "Ana"
    for nm in NAMES:
        d = root / ("Stuff_" + nm.replace(" ", "_"))
        d.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            (d / f).write_bytes(b"not a real video " + f.encode())
        have[nm] = str(d)
    return have, {"sha": SHA, "phrase": PHRASE, "clips": [{"id": f"c{i}", "file_name": f"{NAMES[0]}/{FILES[0]}", "in_s": a, "out_s": b} for i, (a, b) in enumerate(clips)]}


CUTS = []


def fake_cut(src, start, end, dst):
    CUTS.append((round(start, 3), round(end, 3)))
    Path(dst).write_bytes(b"CUT")
    return True


def cal_for(tmp, clips, probe=None, clock=None):
    clock = clock or Clock()
    cal = C.Calibrate(Path(tmp) / "work" / "calibrate-answers.json", Path(tmp) / "work" / "calibrate-clips", SignIn(), clock=clock, cutter=fake_cut, seed=5, prober=probe or (lambda p: None))
    have, src = world(tmp, clips)
    return cal, clock, have, src


def refused(fn, *a):
    try:
        fn(*a)
    except C.Refused as e:
        return str(e)
    return None


# ================= P1: the padding of a check clip (app side) =================
check("v18 P1 the padding is 1 s on each side", C.CLIP_PAD_S == 1.0, C.CLIP_PAD_S)
check("v18 P1 a window in the middle of a file gets 1 s before and 1 s after", C.padded_window(10.0, 11.2) == (9.0, 12.2), C.padded_window(10.0, 11.2))
check("v18 P1 a phrase near the file's start gets what there is before it, never a negative start", C.padded_window(0.4, 1.5) == (0.0, 2.5) and C.padded_window(0.0, 1.0) == (0.0, 2.0) and C.padded_window(0.99, 2.0)[0] == 0.0, [C.padded_window(0.4, 1.5), C.padded_window(0.0, 1.0)])
with tempfile.TemporaryDirectory() as tmp:
    cal, clock, have, src = cal_for(tmp, [(10.0, 11.0), (0.4, 1.4), (30.0, 31.0)])
    lst = cal.ensure(PID, src, have)
    own = [i for i in lst["items"] if i["kind"] == "own"]
    got = sorted((i["in_s"], i["out_s"]) for i in own)
    check("v18 P1 the list holds the padded windows: 9.0-12.0, 0.0-2.4 (start at the file's start), 29.0-32.0", got == [(0.0, 2.4), (9.0, 12.0), (29.0, 32.0)], got)
    check("v18 P1 no stored start is negative", all(i["in_s"] >= 0 for i in lst["items"] if "in_s" in i), None)
    ids = sorted(i["id"] for i in own)
    cal2, _c2, have2, src2 = cal_for(Path(tmp) / "x", [(10.0, 11.0), (0.4, 1.4), (30.0, 31.0)])
    check("v18 P1 the row ids come from the draft's own window, so they do not change with the padding", ids == sorted(C.item_id(PID, f"{NAMES[0]}/{FILES[0]}", a, b) for a, b in [(10.0, 11.0), (0.4, 1.4), (30.0, 31.0)]), ids)
    CUTS.clear()
    it = [i for i in cal.view(PID, SHA)["items"]][0]
    cal.clip(PID, SHA, it["id"], have)
    want = {(9.0, 12.0), (0.0, 2.4), (29.0, 32.0)}
    check("v18 P1 the cutter is asked for the padded window (a stored start/end the cutter sees)", len(CUTS) == 1 and CUTS[0] in want, CUTS)
    a_, b_ = CUTS[0]
    check("v18 P1 the cut is 1 s longer on each side of the draft's window (3 s for a 1 s window), or 2.4 s at the file's start", round(b_ - a_, 3) in (3.0, 2.4), CUTS)
    import hashlib
    k_ = cal.key(PID, SHA)
    real_id = [i for i in cal._data["lists"][k_]["items"] if i["ref"] == it["id"]][0]["id"]
    old_name = hashlib.sha256((k_ + real_id).encode()).hexdigest()[:24] + ".mp4"
    (Path(tmp) / "work" / "calibrate-clips" / old_name).write_bytes(b"OLD UNPADDED CLIP")
    served = cal.clip(PID, SHA, it["id"], have)
    check("v18 P1 an unpadded clip left by the v17 app (under its old name) is not served: the padded clip has a new name", served.name != old_name and served.read_bytes() == b"CUT", served.name)

# the end of the file: a probe says the file is 31.4 s long
with tempfile.TemporaryDirectory() as tmp:
    cal, clock, have, src = cal_for(tmp, [(30.0, 31.0)], probe=lambda p: 31.4)
    cal.ensure(PID, src, have)
    CUTS.clear()
    it = cal.view(PID, SHA)["items"][0]
    cal.clip(PID, SHA, it["id"], have)
    check("v18 P1 a phrase near a file's end: the clip ends at the file's end (31.4), never past it", CUTS == [(29.0, 31.4)], CUTS)
    clock.t += 2.0
    check("v18 P1 ... and its listening time is that shorter clip's (2.4 s less 0.2 s): refused at 2.0 s, taken at 2.3 s", refused(cal.answer, PID, SHA, it["id"], "confirm") is not None, None)
    clock.t += 0.3
    check("v18 P1 ... taken at 2.3 s", refused(cal.answer, PID, SHA, it["id"], "confirm") is None, None)
with tempfile.TemporaryDirectory() as tmp:
    cal, clock, have, src = cal_for(tmp, [(30.0, 31.0)], probe=lambda p: 100.0)
    cal.ensure(PID, src, have)
    CUTS.clear()
    cal.clip(PID, SHA, cal.view(PID, SHA)["items"][0]["id"], have)
    check("v18 P1 a file longer than the window leaves the end at the draft's end plus 1 s", CUTS == [(29.0, 32.0)], CUTS)
with tempfile.TemporaryDirectory() as tmp:
    cal, clock, have, src = cal_for(tmp, [(30.0, 31.0)], probe=lambda p: 29.1)
    cal.ensure(PID, src, have)
    CUTS.clear()
    cal.clip(PID, SHA, cal.view(PID, SHA)["items"][0]["id"], have)
    check("v18 P1 a file that ends before the window starts is not shortened to a sliver (the cutter says no in the real run)", CUTS == [(29.0, 32.0)], CUTS)

# a list made before v18 (no pad mark) is padded once, with the same row ids
with tempfile.TemporaryDirectory() as tmp:
    cal, clock, have, src = cal_for(tmp, [(10.0, 11.0), (0.5, 1.5)])
    lst = cal.ensure(PID, src, have)
    ids = [i["id"] for i in lst["items"]]
    for n, i in enumerate(lst["items"]):
        i["in_s"], i["out_s"] = [(10.0, 11.0), (0.5, 1.5)][n % 2]
    lst.pop("pad", None)
    cal._save()
    cal_b = C.Calibrate(Path(tmp) / "work" / "calibrate-answers.json", Path(tmp) / "work" / "calibrate-clips", SignIn(), clock=Clock(), cutter=fake_cut, prober=lambda p: None)
    l2 = cal_b.ensure(PID, src, have)
    wins = sorted((i["in_s"], i["out_s"]) for i in l2["items"] if i["kind"] in ("own", "repeat"))
    check("v18 P1 a list kept from an older app gets the padding once (10.0-11.0 becomes 9.0-12.0, 0.5-1.5 becomes 0.0-2.5), the ids stay", [i["id"] for i in l2["items"]] == ids and wins[0] == (0.0, 2.5) and wins[-1] == (9.0, 12.0) and l2.get("pad") == C.CLIP_PAD_S, wins)
    l3 = cal_b.ensure(PID, src, have)
    check("v18 P1 and a second ensure does not pad it again", sorted((i["in_s"], i["out_s"]) for i in l3["items"] if i["kind"] in ("own", "repeat")) == wins, None)

# ffprobe_seconds never raises
check("v18 P1 with no ffprobe, or one that cannot be run, the probe says None and never raises", C.ffprobe_seconds(Path("nothing.mp4"), ffprobe="no-such-program-xyz") is None, None)

# ================= P2: the 2 s floor and 'answer only after the clip played' still stand =================
with tempfile.TemporaryDirectory() as tmp:
    cal, clock, have, src = cal_for(tmp, [(10.0, 11.0)])
    cal.ensure(PID, src, have)
    it = cal.view(PID, SHA)["items"][0]
    check("v18 P2 an answer before the clip was fetched (never played) is refused", "Play the clip" in (refused(cal.answer, PID, SHA, it["id"], "confirm") or ""), None)
    cal.clip(PID, SHA, it["id"], have)
    check("v18 P2 an answer right after the fetch is refused", refused(cal.answer, PID, SHA, it["id"], "confirm") is not None, None)
    clock.t += 2.0
    check("v18 P2 an answer 2 s after the fetch is still refused, for a 3 s clip (the 2 s floor is a floor, not the clip's length)", refused(cal.answer, PID, SHA, it["id"], "confirm") is not None, None)
    clock.t += 0.9
    check("v18 P2 an answer once the 3 s clip (less 0.2 s) has had time to play is taken", refused(cal.answer, PID, SHA, it["id"], "confirm") is None, None)
    check("v18 P2 one answer per call: the door takes only confirm or reject", refused(cal.answer, PID, SHA, it["id"], "yes") is not None, None)
    cal3 = C.Calibrate(Path(tmp) / "work" / "calibrate-answers.json", Path(tmp) / "work" / "calibrate-clips", SignIn(), clock=clock, cutter=fake_cut, prober=lambda p: None)
    clock.t += 500
    check("v18 P2 after a restart a clip not fetched since is refused again", refused(cal3.answer, PID, SHA, it["id"], "reject") is not None, None)

# ================= P3: the page script, in node =================
D = None
try:
    import desktop_maker as D  # noqa: E402
except Exception as e:  # noqa: BLE001
    print("SKIPPED  v18 P3 the desktop maker module did not import (" + type(e).__name__ + "): NOT RUN, not a pass")
js = D.maker_js() if D is not None else ""
css = D.CSS if D is not None else ""


def grab(src, marker):
    s0 = src.find(marker)
    depth, i = 0, s0
    while s0 >= 0 and i < len(src):
        depth += (src[i] == "{") - (src[i] == "}")
        i += 1
        if depth == 0 and i > s0 + 30:
            break
    return src[s0:i] if s0 >= 0 else ""


cv_src = grab(js, "function calibrateView(x) {")
check("v18 P3 the page script has the matches card", bool(cv_src), len(cv_src))
check("v18 P3 the card holds its video without preloading it (a fetch is a play, not a page load), with its own controls", "preload: 'none'" in cv_src and "controls: true" in cv_src, None)
check("v18 P3 no markup is written by the new code (no innerHTML, no inline style)", ".innerHTML" not in cv_src and "setAttribute('style'" not in cv_src and "cssText" not in cv_src, None)
check("v18 P3 the page's own words do not call the Play button the way to unlock: the hint and the intro say to play the clip", "press the Play button" not in js.lower() and "Confirm and Reject open after you play the clip." in (Path(C.__file__).read_text(encoding="utf-8")), None)
check("v18 P3 the current row has a look (a class, no new words)", ".calibrate-row.current" in css, None)

MOCK = r"""
const handlers = {};
let NOW = 0; const performance = { now: () => NOW };
const mkEl = (tag, attrs, ...kids) => { const n = { tag, attrs: attrs || {}, kids: kids.flat(), textContent: '', hidden: false, value: 0, isConnected: true, listeners: {}, checked: !!(attrs && attrs.checked), play() { n.played = (n.played || 0) + 1; return Promise.resolve(); },
  addEventListener(k, f) { n.listeners[k] = f; }, replaceChildren(...k) { n.kids = k.flat().map(x => x === null ? 'null' : x); } };
  Object.defineProperty(n, 'disabled', { get() { return n.attrs.disabled; }, set(v) { n.attrs.disabled = v; } }); return n; };
const el = mkEl;
const T = 'tok';
const CALLS = []; let RESP = {};
async function api(path, body) { CALLS.push([path, body || null]); const r = RESP[path.split('?')[0]]; if (typeof r === 'function') return r(path, body); if (r instanceof Error) throw r; return r; }
function words(n) { if (n == null) return ''; return typeof n === 'string' ? n : [n.textContent || '', ...(n.kids || []).map(words)].join(' '); }
function find(n, pred, out) { out = out || []; if (n && typeof n === 'object') { if (pred(n)) out.push(n); (n.kids || []).forEach(k => find(k, pred, out)); } return out; }
const tick = async () => { for (let i = 0; i < 6; i++) await new Promise(r => setImmediate(r)); };
"""
VIEW = {"available": True, "title": "Check your matches", "intro": "INTRO", "hint": "HINT", "phrase": "green teapot", "confirmed": 0, "rejected": 0, "needed": 10, "progress_words": "Confirmed: 0.", "complete": False,
        "opt_in": False, "optin_words": "WORDS", "optin_note": "NOTE", "sent": False, "can_send": False, "send_words": "Answer every clip to send.", "send_label": "Send my answers",
        "items": [{"n": 1, "id": "aaaaaaaaaaaa", "phrase": "green teapot", "answer": None, "unplayable": False}, {"n": 2, "id": "bbbbbbbbbbbb", "phrase": "green teapot", "answer": None, "unplayable": False}]}

JS = MOCK + r"""
%s
(async () => {
  const out = {};
  RESP['/api/calibrate'] = %s;
  const mk = async () => { const cv = calibrateView({ project_id: 'p-1' }); cv.ensureLoaded(); await tick(); const player = find(cv.node, n => n.tag === 'video')[0]; return { cv, player }; };
  const rowBtn = (cv, i, label) => find(find(cv.node, n => n.tag === 'li')[i], n => n.tag === 'button' && words(n).trim() === label)[0];
  const closed = (cv, i) => rowBtn(cv, i, 'Confirm').attrs.disabled === true && rowBtn(cv, i, 'Reject').attrs.disabled === true;
  const open = (cv, i) => !rowBtn(cv, i, 'Confirm').attrs.disabled && !rowBtn(cv, i, 'Reject').attrs.disabled;
  const T_ = { isTrusted: true }, S_ = { isTrusted: false };
  // a real run of playback by the browser: `ev` is the event object the browser would send
  async function run(player, ev, secs, step, opts) {
    opts = opts || {};
    NOW = 1000; player.duration = opts.duration === undefined ? 3 : opts.duration; player.paused = !!opts.paused; player.currentTime = 0; player.seeking = false;
    player.listeners.play(ev); if (!opts.noPlaying) player.listeners.playing(ev);
    let t = 0;
    while (t + 1e-9 < secs) { const d = Math.min(step, secs - t); t += d; NOW += (d / (opts.rate || 1)) * 1000; player.currentTime = t; player.listeners.timeupdate(ev); }
    if (opts.end) player.listeners.ended(ev);
    await tick();
  }
  const setNav = v => Object.defineProperty(globalThis, 'navigator', { value: v, configurable: true, writable: true });
  setNav({});

  // 1. the player already holds the first clip not answered, and fetched nothing yet
  { const { cv, player } = await mk();
    out.preSrc = player.src || ''; out.preAttr = player.attrs.preload; out.preCalls = CALLS.filter(c => c[0].startsWith('/api/calibrate-clip')).length;
    out.currentRow = find(cv.node, n => n.tag === 'li').map(r => /current/.test(r.attrs.class));
    out.closedAtStart = closed(cv, 0) && closed(cv, 1); }

  // 2. the video's own play control (a trusted play event, no row Play press) plays the clip to its end: that row opens, the other does not
  { const { cv, player } = await mk();
    await run(player, T_, 3, 0.25, { end: true });
    out.ownControlOpens = open(cv, 0); out.ownControlOtherClosed = closed(cv, 1); }

  // 3. the old route: the row's Play button (a trusted press), then the same playback
  { const { cv, player } = await mk();
    rowBtn(cv, 1, 'Play').attrs.onclick(T_);
    out.playButtonSrc = player.src || ''; out.playButtonPlayed = player.played || 0;
    setNav({ userActivation: { isActive: false } });                  // the press alone carries it (the browser's activation has run out)
    await run(player, T_, 3, 0.25, { end: true });
    setNav({});
    out.playButtonOpensRow2 = open(cv, 1); out.playButtonRow1Closed = closed(cv, 0); }

  // 4. a script's events (isTrusted false) do not open anything: the whole run, the end alone, a play with no press
  { const { cv, player } = await mk();
    await run(player, S_, 3, 0.25, { end: true });
    out.scriptRunClosed = closed(cv, 0);
    player.listeners.ended(S_); await tick();
    out.scriptEndedClosed = closed(cv, 0);
    player.listeners.timeupdate(S_); await tick();
    out.scriptTimeupdateClosed = closed(cv, 0); }
  // 4a. the browser's play, then a script's updates and end: nothing opens; the browser's own end after real play of most of the clip does
  { const { cv, player } = await mk();
    await run(player, T_, 0, 0.25, { end: false });
    for (const t of [1, 2, 3]) { NOW += 1000; player.currentTime = t; player.listeners.timeupdate(S_); }
    player.listeners.ended(S_); await tick();
    out.scriptUpdatesClosed = closed(cv, 0); }
  { const { cv, player } = await mk();
    await run(player, T_, 2.5, 0.25, { end: false });              // 2.5 s of 3 s: not enough by the updates alone
    out.beforeEndClosed = closed(cv, 0);
    player.listeners.ended(S_); await tick();
    out.scriptEndAfterPlayClosed = closed(cv, 0);
    player.listeners.ended(T_); await tick();
    out.browserEndOpens = open(cv, 0); }
  // 4b. a press on Play made by a script (isTrusted false) does not start or load anything
  { const { cv, player } = await mk();
    const before = player.played || 0;
    rowBtn(cv, 1, 'Play').attrs.onclick(S_);
    out.scriptPressPlayed = (player.played || 0) - before; out.scriptPressSrcKept = /item=aaaaaaaaaaaa/.test(player.src || ''); }

  // 5. a play of zero seconds, a paused element, a zero-length element, a jump to the end
  { const { cv, player } = await mk();
    await run(player, T_, 0, 0.25, { end: true });
    out.zeroSecondsClosed = closed(cv, 0); }
  { const { cv, player } = await mk();
    await run(player, T_, 3, 0.25, { end: true, paused: true });
    out.pausedClosed = closed(cv, 0); }
  { const { cv, player } = await mk();
    await run(player, T_, 3, 0.25, { end: true, duration: 0 });
    out.zeroLengthClosed = closed(cv, 0); }
  { const { cv, player } = await mk();
    await run(player, T_, 0.5, 0.25, { end: false });
    out.halfSecondClosed = closed(cv, 0);
    // a seek to near the end (a trusted jump), then the end: the jump is not play
    player.listeners.seeking(T_); player.currentTime = 2.9; player.seeking = true; player.listeners.timeupdate(T_); player.seeking = false; player.listeners.ended(T_); await tick();
    out.seekToEndClosed = closed(cv, 0); }
  { const { cv, player } = await mk();
    await run(player, T_, 0.9, 0.3, { end: false });             // 0.9 s of a 3 s clip: more than 0.8 s, but not the clip
    out.partialClosed = closed(cv, 0);
    player.currentTime = 3; player.listeners.ended(T_); await tick();      // and the browser's end event after a jump to the end
    out.partialThenEndClosed = closed(cv, 0); }
  // 6. a play that no person's press started (the browser's user activation is not active) opens nothing; one that a press started does
  { const { cv, player } = await mk();
    setNav({ userActivation: { isActive: false } });
    await run(player, T_, 3, 0.25, { end: true });
    out.noActivationClosed = closed(cv, 0);
    setNav({ userActivation: { isActive: true } });
    await run(player, T_, 3, 0.25, { end: true });
    out.withActivationOpens = open(cv, 0);
    setNav({}); }
  // 7. faster than real time counts as real time: a 3 s clip run through in 1.5 s (rate 2) is not enough
  { const { cv, player } = await mk();
    await run(player, T_, 3, 0.25, { end: true, rate: 2 });
    out.fastClosed = closed(cv, 0); }
  // 8. a clip that never reaches its end (a stall: a jump of 2 s between two updates) is not credited for the jump
  { const { cv, player } = await mk();
    NOW = 0; player.duration = 3; player.paused = false; player.currentTime = 0; player.listeners.play(T_);
    NOW += 250; player.currentTime = 0.25; player.listeners.timeupdate(T_);
    NOW += 3000; player.currentTime = 2.75; player.listeners.timeupdate(T_);
    NOW += 250; player.currentTime = 3; player.listeners.timeupdate(T_); player.listeners.ended(T_); await tick();
    out.jumpClosed = closed(cv, 0); }
  // 9. a clip answered moves the player on to the next clip not answered
  { RESP['/api/calibrate-answer'] = (p, b) => ({ ...%s, items: %s.items.map(i => i.id === b.item ? { ...i, answer: b.answer } : i) });
    const { cv, player } = await mk();
    await run(player, T_, 3, 0.25, { end: true });
    CALLS.length = 0;
    rowBtn(cv, 0, 'Confirm').attrs.onclick(T_); await tick();
    out.afterAnswerSrc = player.src || '';
    out.afterAnswerRow2Closed = closed(cv, 1);
    out.answerCalls = CALLS.filter(c => c[0] === '/api/calibrate-answer').length; }
  // 9b. the credit of one clip does not count for the next, and a new clip needs its own press
  { const { cv, player } = await mk();
    await run(player, T_, 3, 0.25, { end: true });
    rowBtn(cv, 1, 'Play').attrs.onclick(T_);
    NOW = 0; player.duration = 3; player.paused = false; player.currentTime = 0; player.listeners.play(T_);
    NOW += 250; player.currentTime = 0.25; player.listeners.timeupdate(T_);
    out.creditNotCarried = closed(cv, 1) && open(cv, 0); }
  { RESP['/api/calibrate-answer'] = (p, b) => ({ ...%s, items: %s.items.map(i => i.id === b.item ? { ...i, answer: b.answer } : i) });
    const { cv, player } = await mk();
    await run(player, T_, 3, 0.25, { end: true });
    rowBtn(cv, 0, 'Confirm').attrs.onclick(T_); await tick();
    setNav({ userActivation: { isActive: false } });
    await run(player, T_, 3, 0.25, { end: true });
    setNav({});
    out.newClipNeedsPress = closed(cv, 1); }
  // 9c. a click on the picture of a clip that is not loaded yet starts it (the browser's own click only); one the browser did not make, or on a loaded clip, does nothing here
  { const { cv, player } = await mk();
    player.paused = true; player.readyState = 0;
    player.listeners.click(S_); out.scriptClickPlays = player.played || 0;
    player.listeners.click(T_); out.realClickPlays = player.played || 0;
    player.readyState = 4; player.listeners.click(T_); out.loadedClickPlays = player.played || 0; }
  // 10. a press that is not the browser's on Confirm sends nothing, and Confirm stays closed before any play
  { const { cv, player } = await mk();
    CALLS.length = 0;
    rowBtn(cv, 0, 'Confirm').attrs.onclick(S_); await tick();
    out.syntheticConfirmCalls = CALLS.length; out.closedBeforePlay = closed(cv, 0); }
  console.log(JSON.stringify(out));
})();
"""
VJ = json.dumps(VIEW)
o = {}
if not cv_src or not js or not shutil.which("node"):
    print("SKIPPED  v18 P3 the matches card run in node (no node on PATH, or the function was not found): NOT RUN, not a pass")
else:
    with tempfile.TemporaryDirectory() as tmp:
        jf = Path(tmp) / "clip.js"
        jf.write_text(JS % (cv_src, VJ, VJ, VJ, VJ, VJ), encoding="utf-8")
        r = subprocess.run(["node", str(jf)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:  # noqa: BLE001
            o = {"error": (r.stdout + r.stderr)[-500:]}
    check("v18 P3 node ran the card (no error)", "error" not in o, o.get("error"))
    check("v18 P3 the video already holds the first clip not answered, nothing was fetched yet, and that row is marked current", "item=aaaaaaaaaaaa" in o.get("preSrc", "") and o.get("preAttr") == "none" and o.get("preCalls") == 0 and o.get("currentRow") == [True, False] and o.get("closedAtStart") is True, o)
    check("v18 P3 the video's OWN play control, played to the end, opens Confirm and Reject of that clip (and no other row's)", o.get("ownControlOpens") is True and o.get("ownControlOtherClosed") is True, o)
    check("v18 P3 the row's Play button still works: it loads that row's clip, plays it, and the same playback opens that row", "item=bbbbbbbbbbbb" in o.get("playButtonSrc", "") and o.get("playButtonPlayed") == 1 and o.get("playButtonOpensRow2") is True and o.get("playButtonRow1Closed") is True, o)
    check("v18 P3 events a script made (isTrusted false) open nothing: not a whole run, not an end, not an update", o.get("scriptRunClosed") is True and o.get("scriptEndedClosed") is True and o.get("scriptTimeupdateClosed") is True, o)
    check("v18 P3 a script's updates and end after the browser's own play open nothing", o.get("scriptUpdatesClosed") is True, o)
    check("v18 P3 the browser's own end event after real play of most of the clip opens the row (a script's end event does not)", o.get("beforeEndClosed") is True and o.get("scriptEndAfterPlayClosed") is True and o.get("browserEndOpens") is True, o)
    check("v18 P3 a press on Play that a script made does nothing", o.get("scriptPressPlayed") == 0 and o.get("scriptPressSrcKept") is True, o)
    check("v18 P3 a play of 0 s (the end event with no forward time) does not open", o.get("zeroSecondsClosed") is True, o)
    check("v18 P3 a paused element does not open, even with its end event", o.get("pausedClosed") is True, o)
    check("v18 P3 a zero-length element does not open", o.get("zeroLengthClosed") is True, o)
    check("v18 P3 half a second of play does not open; a jump to the end after it is not play", o.get("halfSecondClosed") is True and o.get("seekToEndClosed") is True, o)
    check("v18 P3 0.9 s of a 3 s clip (more than 0.8 s, not the clip) does not open", o.get("partialClosed") is True and o.get("partialThenEndClosed") is True, o)
    check("v18 P3 a play that no press started (the browser's user activation not active) does not open; the same play with the activation does", o.get("noActivationClosed") is True and o.get("withActivationOpens") is True, o)
    check("v18 P3 play faster than real time counts as real time: a 3 s clip played in 1.5 s does not open", o.get("fastClosed") is True, o)
    check("v18 P3 a jump of seconds between two updates is not credited as play", o.get("jumpClosed") is True, o)
    check("v18 P3 an answered clip moves the player on to the next clip not answered, and that row is still closed", "item=bbbbbbbbbbbb" in o.get("afterAnswerSrc", "") and o.get("afterAnswerRow2Closed") is True and o.get("answerCalls") == 1, o)
    check("v18 P3 the credit of one clip does not count for the next clip", o.get("creditNotCarried") is True, o)
    check("v18 P3 a new clip needs its own press: once the first was answered, a play the browser's activation did not start opens nothing", o.get("newClipNeedsPress") is True, o)
    check("v18 P3 a click on the video's picture starts a clip that is not loaded yet; a script's click does not, and a loaded clip is left to the browser's own control", o.get("scriptClickPlays") == 0 and o.get("realClickPlays") == 1 and o.get("loadedClickPlays") == 1, o)
    check("v18 P3 Confirm is closed before any play, and a press the browser did not make sends nothing", o.get("closedBeforePlay") is True and o.get("syntheticConfirmCalls") == 0, o)

print()
print("FAILED: " + ", ".join(FAILS) if FAILS else "all checks passed")
sys.exit(1 if FAILS else 0)
