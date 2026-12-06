"""Karaoke (Beta) Sing, in REAL Chrome against the REAL maker (WORKER 12-04). Invented words and a made-up tune only; nothing is requested from outside 127.0.0.1.

    py tools/check-maker-karaoke-sing-chrome.py <Ryagram checkout with ryagram/local> <scratch base folder on D:>

Starts the maker's own server in this process with the karaoke switch on (the file dialog replaced by stand-ins, the phone room on 127.0.0.1 only), opens Sing in
Chrome and plays it through: choose the timing file, the words show on the computer, Use my phone shows an address and a code, a SECOND Chrome page plays the
phone (types the code, chooses a recording, presses Send), the computer sees it arrive, Start counts in, Score shows the lines and tips, Done deletes the phone's
recording. The phone page must never show the words or the result."""
import re
import shutil
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ENGINE = Path(sys.argv[1]).resolve()
BASE = Path(sys.argv[2])
# GAMES 17:36: Chrome's throwaway profile goes where TEMP points, so TEMP is the given scratch base (a killed run leaves nothing on C:); and the library is an
# EMPTY folder, so nothing here can ever read the person's own videos (the 10:38 lesson). Both are set before the maker is imported.
import os  # noqa: E402
for _k in ("TEMP", "TMP", "TMPDIR"):
    os.environ[_k] = str(BASE)
tempfile.tempdir = None
_EMPTY_LIB = Path(tempfile.mkdtemp(prefix="empty-library-", dir=str(BASE)))
os.environ["RYAGRAM_LIBRARY_DIR"] = str(_EMPTY_LIB)
sys.path[:0] = [str(HERE), str(ENGINE)]
import desktop_maker as DM  # noqa: E402
import karaoke_coach as C  # noqa: E402
import karaoke_phone as P  # noqa: E402
import karaoke_sing as S  # noqa: E402
import maker_karaoke as KM  # noqa: E402

FAILED = []
SR = 16000
LRC = "[00:02.00]<00:02.00>paper <00:02.60>lantern <00:03.20>morning\n[00:04.00]copper kettle humming\n[00:06.00]window full of gulls\n[00:08.00]and the tide came walking\n"
WORDS = ["paper lantern morning", "copper kettle humming", "window full of gulls", "and the tide came walking"]


def check(ok, what):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        FAILED.append(what)


def tone(hz, dur, amp=0.3):
    t = np.arange(int(dur * SR)) / SR
    ph = 2 * np.pi * hz * t
    y = sum(a * np.sin(k * ph) for k, a in ((1, 1.0), (2, 0.5), (3, 0.25))) * amp / 1.75
    return y * np.minimum(1.0, np.minimum(t, dur - t) / 0.01)


def beep(hz):
    t = np.arange(int(C.BEEP_S * SR)) / SR
    return 0.3 * np.sin(2 * np.pi * hz * t)


def make_take(path, music_amp=0.0):
    """The stand-in take. music_amp > 0 lays a made-up three-note chord under the whole take: a song loud in the recording (no real music)."""
    x = np.zeros(int(14 * SR))
    pre = 1.3
    for b in range(C.COUNT_BEEPS):
        i = int((pre + b) * SR)
        x[i:i + int(C.BEEP_S * SR)] += beep(C.COUNT_HZ)
    g = pre + C.COUNT_BEEPS
    i = int(g * SR)
    x[i:i + int(C.BEEP_S * SR)] += beep(C.GO_HZ)
    for t, hz in ((2.0, 220), (4.0, 247), (6.0, 262), (8.0, 294)):
        y = tone(hz, 1.0)
        i = int((g + t) * SR)
        x[i:i + len(y)] += y
    if music_amp:
        t = np.arange(len(x)) / SR
        x = x + sum(music_amp * np.sin(2 * np.pi * hz * t) for hz in (130.8, 164.8, 196.0))
    a = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(a.tobytes())
    return path


tmp = Path(tempfile.mkdtemp(prefix="karaoke-sing-", dir=str(BASE)))
srv = None
try:
    (tmp / "recipes").mkdir()
    shutil.copy(ENGINE / "recipes" / "sam-first.json", tmp / "recipes" / "sam-first.json")
    lrcf = tmp / "invented.lrc"
    lrcf.write_text(LRC, encoding="utf-8")
    takef = make_take(tmp / "phone-take.wav")
    loudf = make_take(tmp / "loud-song-take.wav", music_amp=0.12)       # CC1 20:09 gap: a take with the song loud in it, chosen on this computer
    srv = DM.make_server(ENGINE, tmp / "recipes", tmp / "work", tmp / "films", port=0, token="tok", activity=False)
    port = srv.server_address[1]
    KM.enable()
    DM.STATE["kar_on"] = True          # what --karaoke sets at start
    picks = {"lrc": str(lrcf), "target": None, "take": None}
    svc = S.SingService(work_dir=tmp / "karaoke-work", picker=lambda w: picks[w],
                        room_factory=lambda work: P.Room(work, ip="127.0.0.1", allow_loopback=True).start())
    S._SERVICE["s"] = svc
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    outside = []
    with sync_playwright() as pw:
        chrome = os.environ.get("RYAGRAM_TEST_CHROME")          # CC1 18:44: the headless shell every other browser check uses; else the installed Chrome
        fake_mic = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={takef}"]   # the phone's microphone plays the stand-in take (12-06: microphone only)
        b = pw.chromium.launch(executable_path=chrome, args=fake_mic) if chrome else pw.chromium.launch(channel="chrome", args=fake_mic)
        ctx = b.new_context(viewport={"width": 1100, "height": 1500})
        errors = []
        ctx.on("page", lambda p: p.on("pageerror", lambda e: errors.append(str(e))))
        ctx.on("request", lambda r: outside.append(r.url) if not re.match(r"^(https?://127\.0\.0\.1:\d+/|data:|blob:)", r.url) else None)
        pc = ctx.new_page()
        pc.on("pageerror", lambda e: errors.append(str(e)))
        pc.goto(f"http://127.0.0.1:{port}/karaoke/sing?t=tok", wait_until="load")
        pc.wait_for_function("() => document.getElementById('s-title').textContent.length > 0", timeout=10000)
        check("Karaoke" in pc.inner_text("#s-title") and "Spotify" in pc.inner_text("#s-spotify"), "the Sing page loads with its title and the Spotify words")
        check(pc.locator("#b-start").is_disabled() and pc.locator("#b-score").is_disabled(), "Start and Score wait until a timing file is chosen")
        house = pc.evaluate("() => ({accent: getComputedStyle(document.documentElement).getPropertyValue('--accent').trim(), radius: getComputedStyle(document.getElementById('b-start')).borderTopLeftRadius})")
        check(house['accent'] == '#ff8a3d' and house['radius'].startswith('999'), "the Sing page is in the maker's house style (its sheet loaded): " + str(house))   # walk 12-05 item 5
        check(pc.inner_text("#b-score").strip() == "Sing first" and pc.inner_text("#b-lrc").strip() == "Choose a file",
              "walk 3 note 1: with nothing to score, Score reads 'Sing first' (greyed), and the timing row offers 'Choose a file'")
        pc.click("#b-lrc")
        pc.wait_for_function("() => document.getElementById('n-lrc').textContent.indexOf('invented.lrc') >= 0", timeout=8000)
        check(pc.locator("#b-start").is_enabled(), "after the timing file, Start can be pressed")
        check(pc.inner_text("#b-lrc").strip() == "Change" and pc.inner_text("#b-score").strip() == "Sing first" and pc.locator("#b-score").is_disabled(),
              "walk 3 notes 1 and 2: the chosen timing file's button reads 'Change' (no Remove: it is required), and Score still reads 'Sing first' with no take")
        lines_now = "() => fetch('/api/karaoke/sing', {headers: {'X-Maker-Token': sessionStorage.getItem('maker-token') || ''}}).then(r => r.json()).then(v => v.lines.map(l => [l.t, l.text]))"
        pc.fill("#part-from", "0:03"); pc.fill("#part-to", "0:05")
        pc.click("#b-part")
        pc.wait_for_function("() => document.getElementById('msg').textContent.length > 0", timeout=8000)
        check("at least 5 seconds" in pc.inner_text("#msg") and pc.locator("#part-note").is_hidden(), "walk 4 (a) MUST-FAIL: a part shorter than 5 seconds is refused in words on the page, and no part is set")
        pc.fill("#part-from", "0:03.5"); pc.fill("#part-to", "0:09")
        pc.click("#b-part")
        pc.wait_for_function("() => !document.getElementById('part-note').hidden", timeout=8000)
        got = pc.evaluate(lines_now)
        check(got == [[0.5, "copper kettle humming"], [2.5, "window full of gulls"], [4.5, "and the tide came walking"]] and "set your own song to 0:03.5" in pc.inner_text("#part-note") and pc.locator("#x-part").is_visible(),
              "walk 4 (a): 'Use this part' keeps only the part's lines, from 0, and the page says to set the song to the start time: " + str(got))
        pc.click("#x-part")
        pc.wait_for_function("() => document.getElementById('part-note').hidden", timeout=8000)
        check(len(pc.evaluate(lines_now)) == 4 and pc.locator("#x-part").is_hidden(), "walk 4 (a): 'Whole song' brings every line back")
        pc.click("#b-phone")
        pc.wait_for_function("() => /^[A-Z2-9]{6}$/.test(document.getElementById('p-code').textContent.trim())", timeout=8000)
        addr = pc.inner_text("#p-addr").strip()
        code = pc.inner_text("#p-code").strip()
        check(addr.startswith("https://127.0.0.1:") and addr.endswith("/k"), "Use my phone shows the room's HTTPS address (" + addr + ") and a 6-character code")
        if (ENGINE / "ryagram" / "games" / "qr.py").is_file():          # the QR is drawn by Game night's encoder when the engine has it
            try:
                pc.wait_for_function("() => { const q = document.getElementById('p-qr'); return q && !q.hidden && q.complete && q.naturalWidth > 0; }", timeout=5000)
                qr_ok = True
            except Exception:  # noqa: BLE001
                qr_ok = False
            check(qr_ok, "a QR code of the phone address shows beside it (WORKER 12-05)")
        else:
            print("  NOT RUN: the QR check needs an engine with ryagram/games/qr.py")
        check("not on mobile data" in pc.inner_text("#phone"), "the phone panel says the phone must be on this Wi-Fi, not mobile data")
        strict = b.new_context()                                         # a phone that has NOT yet accepted the computer's own certificate
        warned = False
        try:
            strict.new_page().goto(addr, wait_until="load", timeout=8000)
        except Exception as e:  # noqa: BLE001
            warned = "CERT" in str(e).upper()
        strict.close()
        check(warned, "MUST-FAIL: a phone that has not accepted the computer's certificate gets the browser's warning first (it is not trusted silently)")
        pctx = b.new_context(ignore_https_errors=True, permissions=["microphone"], viewport={"width": 390, "height": 844})   # the person accepted it once
        pctx.on("request", lambda r: outside.append(r.url) if not re.match(r"^(https?://127\.0\.0\.1:\d+/|data:|blob:)", r.url) else None)
        pctx.add_init_script("""(() => { window.__gum = []; const md = navigator.mediaDevices; if (!md) return; const g = md.getUserMedia.bind(md);
            md.getUserMedia = c => { window.__gum.push(JSON.parse(JSON.stringify(c))); return g(c); }; })();""")
        phone = pctx.new_page()
        phone.on("pageerror", lambda e: errors.append(str(e)))
        phone.goto(addr, wait_until="load")
        ptxt = phone.inner_text("body")
        check("microphone" in ptxt and not any(w in ptxt for w in WORDS), "the phone page loads and shows none of the song's words")
        st0 = phone.evaluate("() => ({secure: window.isSecureContext, files: document.querySelectorAll('input[type=file], [capture]').length})")
        check(st0["secure"] and st0["files"] == 0, "the phone page is a secure page (so the microphone is allowed) and has NO file input or camera capture: " + str(st0))
        gated = pc.locator("#start-why").count() > 0                   # FACES walk-3 fix: with the room open, Start waits until the phone says it is recording
        if gated:
            check(pc.locator("#b-start").is_disabled() and pc.inner_text("#start-why").strip() != "", "with the phone room open and the phone not recording, Start waits and says why: " + pc.inner_text("#start-why")[:80])
        phone.fill("#code", code.lower())
        t_rec = time.monotonic()
        phone.click("#rec")
        phone.wait_for_function("() => !document.getElementById('stop').hidden", timeout=8000)
        pc.wait_for_function("() => !document.getElementById('b-start').disabled", timeout=10000)
        if gated:
            check(True, "the phone's 'recording' report reached the computer (POST /k/status -> phone_live) and opened Start")
        pc.click("#b-start")
        pc.wait_for_function("() => document.getElementById('words').children.length > 0", timeout=8000)
        shown = pc.inner_text("#words")
        check(all(w in shown for w in WORDS), "Start shows the chosen file's words on the computer")
        # the colour wipe (walk 12-05 item 3): line 1 is word-tagged, so it has one span per word and the first word fills before the last
        pc.wait_for_function("() => { const li = document.getElementById('words').children[0]; return li && li.className === 'now' && parseFloat(li.children[0].style.getPropertyValue('--p') || '0') > 0; }", timeout=20000)
        wipe = pc.evaluate("() => { const ol = document.getElementById('words'); const s = ol.children[0].children; const cs = getComputedStyle(s[0]); "
                           "return {n: s.length, n2: ol.children[1].children.length, p: Array.from(s).map(x => parseFloat(x.style.getPropertyValue('--p') || '0')), "
                           "bg: cs.backgroundImage, clip: cs.webkitBackgroundClip || cs.backgroundClip}; }")
        check(wipe['n'] == 3 and wipe['n2'] == 1 and wipe['p'][0] > wipe['p'][2] and 'gradient' in wipe['bg'] and wipe['clip'] == 'text',
              "the colour wipe runs word by word on a word-tagged line (one piece on an untagged one): " + str(wipe)[:160])
        if pc.locator("#b-stop").is_visible():
            pc.click("#b-stop")
        phone.wait_for_timeout(max(0, int((14.5 - (time.monotonic() - t_rec)) * 1000)))   # the stand-in take is 14 s; the fake microphone plays it from the start
        phone.click("#stop")
        phone.wait_for_function("() => !document.getElementById('send').disabled", timeout=8000)
        gum = phone.evaluate("() => window.__gum")
        check(len(gum) == 1 and gum[0].get("audio") and not gum[0].get("video"), "Start recording asked for the MICROPHONE only (audio, no video): " + str(gum)[:120])
        phone.click("#send")
        phone.wait_for_function("() => { const t = document.getElementById('msg').textContent; return t.length > 0 && !/^Sending/.test(t); }", timeout=15000)
        check("Sent" in phone.inner_text("#msg"), "the phone sends the recording and says to look at the computer: " + phone.inner_text("#msg")[:80])
        pc.wait_for_function("() => /arriv|received|got/i.test(document.getElementById('p-state').textContent)", timeout=15000)
        check(True, "the computer's phone panel says the recording arrived: " + pc.inner_text("#p-state")[:80])
        check(pc.inner_text("#b-score").strip() == "Score" and pc.locator("#b-score").is_enabled(), "walk 3 note 1: once the phone's take arrived, the button reads 'Score' and can be pressed")
        pc.wait_for_function("() => !document.getElementById('b-score').disabled", timeout=8000)
        pc.click("#b-score")
        pc.wait_for_function("() => !document.getElementById('result').hidden && document.getElementById('result').textContent.length > 0", timeout=60000)
        res = pc.inner_text("#result")
        check(any(w in res for w in WORDS) and re.search(r"Line \d+|on time|late|early", res), "Score shows the lines with their timing: " + res[:120].replace("\n", " | "))
        check(not re.search(r"\b[A-Za-z]:[\\/]|karaoke-take-|\.part\b", res), "the result shows no file path or file name")
        check(pc.locator("#nudge-row").is_visible(), "the 'My song started' nudge is offered after a score")
        # Play my whole take / Play the best line (Ryan 12-06 11:30 item 2): the recording is fetched with the key and played on this computer
        pc.evaluate("() => { window.__plays = []; const f = HTMLMediaElement.prototype.play; HTMLMediaElement.prototype.play = function () { "
                    "window.__plays.push({t: this.currentTime, blob: String(this.src).startsWith('blob:')}); return f.apply(this, arguments).catch(() => {}); }; }")
        check(pc.locator("#b-play-take").is_visible(), "after a score the page offers Play my whole take")
        pc.click("#b-play-take")
        pc.wait_for_function("() => window.__plays.length >= 1", timeout=8000)
        plays = pc.evaluate("() => window.__plays")
        check(plays[0]["blob"] and plays[0]["t"] == 0, "Play my whole take plays the recording from its start, from a blob on this page: " + str(plays))
        if pc.locator("#b-play-best").count():
            pc.click("#b-play-best")
            pc.wait_for_function("() => window.__plays.length >= 2", timeout=8000)
            plays = pc.evaluate("() => window.__plays")
            check(plays[1]["blob"] and plays[1]["t"] > 1.0, "Play on the best line starts inside the recording, after the count-in (at %.1f s)" % plays[1]["t"])
        else:
            check("Best line" not in res, "no Play on the best line only when there is no best line")
        # the result timeline bar (Ryan 12-06 11:47): a segment per line, the best line orange, a click plays from that line, a playhead
        segs = pc.locator("#timeline .seg")
        check(segs.count() >= 2, "after a score one timeline bar shows a segment per line (%d)" % segs.count())
        check(pc.locator("#timeline .seg.best").count() == (1 if pc.locator("#b-play-best").count() else 0), "the bar marks the best line (and only it)")
        if pc.locator("#timeline .seg.best").count():
            bg = pc.eval_on_selector("#timeline .seg.best", "e => getComputedStyle(e).backgroundColor")
            check(bg.replace(" ", "") == "rgb(255,138,61)", "the best line's segment is orange: " + bg)
        seg = segs.nth(segs.count() - 1)
        want = float(seg.get_attribute("data-from"))
        n0 = pc.evaluate("() => window.__plays.length")
        seg.click()
        pc.wait_for_function("n => window.__plays.length > n", arg=n0, timeout=8000)
        got = pc.evaluate("() => window.__plays")[-1]
        check(got["blob"] and abs(got["t"] - want) < 0.05 and want > 1.0, "a click on the last line's segment plays the take from that line (%.2f s, wanted %.2f s)" % (got["t"], want))
        pc.wait_for_function("() => { const v = document.getElementById('playhead').style.getPropertyValue('--x'); return v && parseFloat(v) > 0; }", timeout=8000)
        check(pc.locator("#timeline").get_attribute("style") is None and segs.nth(0).get_attribute("style").startswith("--a:"),
              "the bar is placed with CSS variables only")
        pc.evaluate("() => { document.querySelectorAll('audio').forEach(a => a.pause()); }")
        check(C.W_BLEED not in res, "a clean take gets NO 'song was loud' note")
        phone.reload(wait_until="load")
        ptxt = phone.inner_text("body")
        check(not any(w in ptxt for w in WORDS) and "Line 1" not in ptxt, "after scoring, the phone page still shows no words and no result")
        taken = svc._room.take_path if svc._room else None
        pc.click("#b-done")
        pc.wait_for_function("() => document.getElementById('msg').textContent.length > 0", timeout=8000)
        check(taken is not None and not Path(taken).exists(), "Done deletes the phone's recording from the computer")
        check(takef.is_file(), "the original file the 'phone' chose is untouched (it is the person's own)")
        picks["take"] = str(loudf)                                       # CC1 20:09: play a loud-song take through the page too
        pc.wait_for_function("() => document.getElementById('b-done').hidden", timeout=8000)   # the phone take's Done has finished
        svc.choose("take")                                               # the server door for a chosen file stays (a coach feature later); the Sing page has no button for it
        pc.reload(wait_until="load")
        pc.wait_for_function("() => !document.getElementById('b-score').disabled", timeout=8000)
        pc.evaluate("() => { document.getElementById('msg').textContent = ''; }")
        pc.click("#b-score")
        pc.wait_for_function("() => (!document.getElementById('result').hidden && document.getElementById('result').textContent.length > 0)"
                             " || document.getElementById('msg').textContent.length > 0", timeout=60000)
        scored = pc.locator("#result").is_visible()
        res2 = pc.inner_text("#result") if scored else pc.inner_text("#msg")
        check((C.W_BLEED in res2) if scored else (res2.strip() == C.W_NO_VOICE_LOUD),        # this take drowns the voice: the page refuses, naming the loud song
              "a take with the song loud in it says the song was loud, on the page (" + ("score note" if scored else "refusal") + "): " + res2[-140:].replace("\n", " | "))
        pc.click("#b-done")
        pc.wait_for_function("() => document.getElementById('b-done').hidden", timeout=8000)
        check(loudf.is_file(), "Done after a take chosen on this computer leaves that file untouched (it is the person's own)")
        # this computer's microphone (Ryan 12-06 11:14 item 1): Chrome's fake microphone plays the stand-in take; Start records with the count-in inside
        check(pc.locator("#b-take").count() == 0 and "already made" not in pc.inner_text("body") and pc.locator("#use-mic").count() == 1,
              "the Sing page offers 'Use this computer's microphone' and no longer 'Score a recording you already made' (Ryan 12-06 11:30 item 4)")
        if pc.locator("#b-phone-off").is_visible():                      # with the phone room open, Start waits for a phone
            pc.click("#b-phone-off")
            pc.wait_for_function("() => !document.getElementById('b-phone').hidden", timeout=8000)
        pc.evaluate("() => { window.__pcgum = []; const md = navigator.mediaDevices; const g = md.getUserMedia.bind(md); "
                    "md.getUserMedia = c => { window.__pcgum.push(JSON.parse(JSON.stringify(c))); return g(c); }; }")
        pc.check("#use-mic")
        pc.click("#b-start")
        pc.wait_for_function("() => /Recording on this computer/.test(document.getElementById('msg').textContent)", timeout=8000)
        pc.wait_for_timeout(15000)                                       # the stand-in take is 14 s
        if pc.locator("#b-stop").is_visible():
            pc.click("#b-stop")
        pc.wait_for_function("() => { const t = document.getElementById('msg').textContent; return t.length > 0 && !/^(Recording|Saving)/.test(t); }", timeout=20000)
        mmsg = pc.inner_text("#msg")
        micf = sorted((tmp / "karaoke-work").glob("karaoke-mic-*"))
        check("Recorded" in mmsg and len(micf) == 1 and "Recorded on this computer" in pc.inner_text("#n-take") and "karaoke-mic" not in pc.inner_text("body"),
              "Stop sends the computer's recording; the page says it was recorded here (no file name): " + mmsg[:80] + " | " + str([f.name[:16] for f in micf]))
        gum2 = pc.evaluate("() => window.__pcgum")
        check(gum2 == [{"audio": {"echoCancellation": False, "noiseSuppression": False, "autoGainControl": False}, "video": False}],
              "MUST-FAIL: the computer's microphone is asked for audio only, with echo cancelling, noise suppression and auto gain OFF: " + str(gum2)[:160])
        pc.wait_for_function("() => !document.getElementById('b-score').disabled", timeout=8000)
        pc.evaluate("() => { document.getElementById('msg').textContent = ''; }")
        pc.click("#b-score")
        pc.wait_for_function("() => (!document.getElementById('result').hidden && document.getElementById('result').textContent.length > 0)"
                             " || document.getElementById('msg').textContent.length > 0", timeout=60000)
        mres = pc.inner_text("#result") if pc.locator("#result").is_visible() else ""
        check(any(w in mres for w in WORDS) and re.search(r"Line \d+|on time|late|early", mres), "the computer's recording is scored with its lines: " + (mres or pc.inner_text("#msg"))[:120].replace("\n", " | "))
        pc.click("#b-done")
        pc.wait_for_function("() => document.getElementById('b-done').hidden", timeout=8000)
        check(micf and not micf[0].exists() and not list((tmp / "karaoke-work").glob("karaoke-mic-*")), "Done deletes the computer's recording")
        pc.uncheck("#use-mic")
        # the guide tune (walk 12-05 item 4): hidden until a melody TEXT is the tune; unticked by default; its notes play only when ticked
        check(pc.locator("#guide-row").is_hidden(), "with no tune chosen, the guide box is not shown")
        melf = tmp / "invented-guide.txt"
        melf.write_text("start,end,note\n0.5,1.0,60\n1.0,1.5,64\n1.5,2.0,67\n", encoding="ascii")
        picks["target"] = str(melf)
        pc.click("#b-target")
        pc.wait_for_function("() => !document.getElementById('guide-row').hidden", timeout=8000)
        check(not pc.locator("#guide").is_checked() and "not part of the score" in pc.inner_text("#guide-row"), "a melody tune shows the guide box, UNticked, saying it is not part of the score")
        check(pc.inner_text("#b-target").strip() == "Change" and pc.locator("#x-target").is_visible() and pc.inner_text("#b-lrc").strip() == "Change",
              "walk 3 note 2: both chosen rows read 'Change'; only the optional tune also has 'Remove'")
        pc.evaluate("() => { window.__osc = 0; const B = window.BaseAudioContext || window.AudioContext; const f = B.prototype.createOscillator; "
                    "B.prototype.createOscillator = function () { window.__osc++; return f.apply(this, arguments); }; }")
        if pc.locator("#b-phone-off").is_visible():                      # the guide is heard on the computer: close the phone room so Start is not waiting for a phone
            pc.click("#b-phone-off")
            pc.wait_for_function("() => !document.getElementById('b-phone').hidden", timeout=8000)
        counts = []
        for tick in (False, True):
            if tick:
                pc.check("#guide")
            pc.evaluate("() => { window.__osc = 0; }")
            pc.click("#b-start")
            pc.wait_for_function("() => !document.getElementById('b-stop').hidden", timeout=8000)
            counts.append(pc.evaluate("() => window.__osc"))
            pc.click("#b-stop")
        beeps = C.COUNT_BEEPS + 1
        check(counts == [beeps, beeps + 3], f"the guide's notes play only when ticked (sounds made: unticked {counts[0]}, ticked {counts[1]}; count-in {beeps}, guide notes 3)")
        pc.screenshot(path=str(BASE / "karaoke-sing-chrome.png"), full_page=True)
        check(not errors, "no page errors" + (f": {errors[:2]}" if errors else ""))
        check(not outside, "nothing was requested from outside 127.0.0.1" + (f": {outside[:2]}" if outside else ""))
        b.close()
finally:
    S.close_all()
    if srv is not None:
        srv.shutdown()
        srv.server_close()
    shutil.rmtree(tmp, ignore_errors=True)
    check(not any(_EMPTY_LIB.iterdir()), "nothing was written into the stand-in library folder")
    shutil.rmtree(_EMPTY_LIB, ignore_errors=True)
print("RESULT: " + ("PASS" if not FAILED else f"FAIL ({len(FAILED)})"))
sys.exit(1 if FAILED else 0)
